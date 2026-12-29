"""MDA FabricCare V4: create a leakage-resistant YOLO dataset.

Run from your MDA-ai project root:
    python training/build_v4_grouped_fixed.py

Input files are NEVER changed or deleted. Output folder is created only when absent.
Existing YOLO labels are reused, and manually reviewed labels are preferred for the
corresponding curated images. This script cannot establish visual label correctness.
"""

from __future__ import annotations

import hashlib
import math
import random
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit("Install PyYAML: python -m pip install pyyaml") from exc

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "data" / "laundry_symbols"
REVIEW_IMAGES = ROOT / "data" / "care_label_review" / "images"
REVIEW_LABELS = ROOT / "data" / "care_label_review" / "cleaned" / "labels"
if not REVIEW_LABELS.is_dir():
    REVIEW_LABELS = ROOT / "data" / "care_label_review" / "cleaned"
OUT = ROOT / "data" / "unified_v4_grouped_fixed"
SEED = 2026
TRAIN_RATIO, VALID_RATIO = 0.70, 0.15
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


@dataclass(frozen=True)
class Sample:
    img: Path
    label: Path
    group: str
    source: str  # legacy or reviewed


def source_group(filename: str) -> str:
    """Group Roboflow variants of the same original (e.g. 100_jpg.rf.abcd.jpg)."""
    stem = Path(filename).stem
    stem = re.sub(r"\.rf\.[^.]+$", "", stem, flags=re.IGNORECASE)
    return stem.lower()


def class_count() -> tuple[int, list[str]]:
    yaml_file = OLD / "data.yaml"
    if not yaml_file.is_file():
        raise SystemExit(f"Missing {yaml_file}")
    config = yaml.safe_load(yaml_file.read_text(encoding="utf-8-sig"))
    names = config["names"]
    if isinstance(names, dict):
        names = [v for _, v in sorted(names.items(), key=lambda item: int(item[0]))]
    names = [str(x).strip() for x in names]
    n = len(names)
    if n == 0 or len(set(names)) != n:
        raise SystemExit("data.yaml has invalid/duplicate names")
    return n, names


def normalize_label(path: Path, nclasses: int) -> tuple[bool, str, str, int]:
    """Validate YOLO detect/segment rows; convert polygons to enclosing boxes.

    Returns (valid, reason, normalized_txt, polygon_row_count).
    Original annotation files are never modified.
    """
    if not path.is_file():
        return False, "missing TXT", "", 0
    content = path.read_text(encoding="utf-8-sig").strip()
    if not content:
        return False, "empty TXT (verify background before admitting)", "", 0
    converted = []
    polygon_lines = 0
    for lineno, line in enumerate(content.splitlines(), start=1):
        parts = line.split()
        if len(parts) != 5 and not (len(parts) >= 7 and len(parts) % 2 == 1):
            return False, f"line {lineno}: expected 5 fields or polygon coordinates; got {len(parts)}", "", 0
        try:
            c = int(parts[0])
            v = [float(z) for z in parts[1:]]
        except ValueError:
            return False, f"line {lineno}: nonnumeric class/coordinate", "", 0
        if not 0 <= c < nclasses:
            return False, f"line {lineno}: class ID out of range", "", 0
        if not all(math.isfinite(z) and 0 <= z <= 1 for z in v):
            return False, f"line {lineno}: coordinates not finite or outside 0..1", "", 0
        if len(parts) == 5:
            x, y, w, h = v
            if w <= 0 or h <= 0 or x - w / 2 < -0.002 or x + w / 2 > 1.002 or y - h / 2 < -0.002 or y + h / 2 > 1.002:
                return False, f"line {lineno}: invalid detection box", "", 0
            converted.append(line.strip())
        else:
            xs, ys = v[0::2], v[1::2]
            xmin, xmax = min(xs), max(xs)
            ymin, ymax = min(ys), max(ys)
            w, h = xmax - xmin, ymax - ymin
            if w <= 0 or h <= 0:
                return False, f"line {lineno}: zero-area polygon", "", 0
            x, y = (xmin + xmax) / 2, (ymin + ymax) / 2
            converted.append(f"{c} {x:.8f} {y:.8f} {w:.8f} {h:.8f}")
            polygon_lines += 1
    return True, "", "\n".join(converted) + "\n", polygon_lines


def check_label(path: Path, nclasses: int) -> tuple[bool, str]:
    ok, why, _, _ = normalize_label(path, nclasses)
    return ok, why


def collect_old(nclasses: int) -> tuple[list[Sample], list[str]]:
    result, problems = [], []
    for split in ("train", "valid", "test"):
        img_dir = OLD / split / "images"
        label_dir = OLD / split / "labels"
        if not img_dir.is_dir() or not label_dir.is_dir():
            problems.append(f"Legacy split missing images or labels: {split}")
            continue
        for img in sorted(img_dir.iterdir()):
            if not img.is_file() or img.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            txt = label_dir / f"{img.stem}.txt"
            valid, why = check_label(txt, nclasses)
            if valid:
                result.append(Sample(img, txt, source_group(img.name), "legacy"))
            else:
                problems.append(f"Legacy {split}/{img.name}: {why}")
    return result, problems


def collect_reviewed(nclasses: int) -> tuple[list[Sample], list[str]]:
    result, problems = [], []
    if not REVIEW_IMAGES.is_dir() or not REVIEW_LABELS.is_dir():
        raise SystemExit(f"Missing reviewed images/labels: {REVIEW_IMAGES} | {REVIEW_LABELS}")
    for img in sorted(REVIEW_IMAGES.iterdir()):
        if not img.is_file() or img.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        txt = REVIEW_LABELS / f"{img.stem}.txt"
        valid, why = check_label(txt, nclasses)
        if valid:
            result.append(Sample(img, txt, source_group(img.name), "reviewed"))
        else:
            problems.append(f"Reviewed {img.name}: {why}")
    return result, problems


def main() -> None:
    print("MDA FabricCare: leakage-safe V4 dataset builder")
    if OUT.exists():
        raise SystemExit(f"Output already exists: {OUT}\nRename/move it before rerunning; nothing changed.")
    nclasses, names = class_count()
    legacy, legacy_problems = collect_old(nclasses)
    reviewed, review_problems = collect_reviewed(nclasses)
    if not legacy:
        raise SystemExit("No valid legacy detection images. Nothing changed.")
    if not reviewed:
        raise SystemExit("No valid manually reviewed images. Nothing changed.")
    print(f"YOLO classes: {nclasses}")
    print(f"Legacy annotated images: {len(legacy)}")
    print(f"Reviewed annotated images: {len(reviewed)}")
    print(f"Problems skipped: {len(legacy_problems)} legacy, {len(review_problems)} reviewed")
    for p in (review_problems + legacy_problems)[:12]:
        print("  -", p)

    # Group augmented variants by source filename. ALSO join source-name groups
    # that contain a byte-identical image, so differently named exact copies
    # cannot end up in separate train / valid / test splits.
    samples = legacy + reviewed
    parents = {sample.group: sample.group for sample in samples}

    def find(g: str) -> str:
        while parents[g] != g:
            parents[g] = parents[parents[g]]
            g = parents[g]
        return g

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parents[max(ra, rb)] = min(ra, rb)

    first_group_for_hash: dict[str, str] = {}
    hashes: dict[Path, str] = {}
    for sample in samples:
        digest = hashlib.sha256(sample.img.read_bytes()).hexdigest()
        hashes[sample.img] = digest
        prior = first_group_for_hash.setdefault(digest, sample.group)
        union(prior, sample.group)

    group_samples: dict[str, list[Sample]] = defaultdict(list)
    for sample in samples:
        group_samples[find(sample.group)].append(sample)
    groups = sorted(group_samples)
    if len(groups) < 12:
        raise SystemExit("Too few independent original-image groups for a reliable split. Nothing changed.")

    rng = random.Random(SEED)
    rng.shuffle(groups)
    n = len(groups)
    ntrain = max(1, int(n * TRAIN_RATIO))
    nvalid = max(1, int(n * VALID_RATIO))
    if ntrain + nvalid >= n:
        nvalid = max(1, n - ntrain - 1)
    split_groups = {
        "train": set(groups[:ntrain]),
        "valid": set(groups[ntrain:ntrain + nvalid]),
        "test": set(groups[ntrain + nvalid:]),
    }
    assert not (split_groups["train"] & split_groups["valid"])
    assert not (split_groups["train"] & split_groups["test"])
    assert not (split_groups["valid"] & split_groups["test"])

    # Check for byte-identical input duplicates; keep first copy in same group.
    seen_hashes: set[str] = set()
    jobs: list[tuple[str, Sample, str]] = []
    duplicate_files = 0
    for split in ("train", "valid", "test"):
        for group in sorted(split_groups[split]):
            # Prefer manually reviewed images before historic augmentations.
            samples = sorted(group_samples[group], key=lambda s: (s.source != "reviewed", str(s.img)))
            for sample in samples:
                digest = hashes[sample.img]
                if digest in seen_hashes:
                    duplicate_files += 1
                    continue
                seen_hashes.add(digest)
                # Prefix avoids collisions between legacy/reviewed images.
                new_stem = f"{sample.source}_{sample.img.stem}"
                jobs.append((split, sample, new_stem))

    # Do not create an empty evaluation split after deduplication.
    if any(not any(s == split for s, _, _ in jobs) for split in ("train", "valid", "test")):
        raise SystemExit("Dataset split would be empty after duplicate removal. Nothing changed.")

    # No input is deleted. Write to a fresh output directory.
    OUT.mkdir(parents=True, exist_ok=False)
    copied = Counter()
    polygons_converted = 0
    for split, sample, stem in jobs:
        img_target = OUT / split / "images" / f"{stem}{sample.img.suffix.lower()}"
        txt_target = OUT / split / "labels" / f"{stem}.txt"
        img_target.parent.mkdir(parents=True, exist_ok=True)
        txt_target.parent.mkdir(parents=True, exist_ok=True)
        if img_target.exists() or txt_target.exists():
            raise SystemExit(f"Collision within new output: {stem}")
        ok, why, converted_txt, polygon_count = normalize_label(sample.label, nclasses)
        if not ok:
            raise SystemExit(f"Unexpected invalid annotation {sample.label}: {why}")
        shutil.copy2(sample.img, img_target)
        txt_target.write_text(converted_txt, encoding="utf-8")
        polygons_converted += polygon_count
        copied[split] += 1

    config = {
        "path": OUT.resolve().as_posix(),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "nc": nclasses,
        "names": names,
    }
    (OUT / "data.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (OUT / "README_AUDIT.txt").write_text(
        "Grouped by source filename with .rf.<hash> removed.\n"
        "All versions of the same source go to one split.\n"
        "Original datasets were not modified.\n"
        "Training labels may still contain mistakes; visually verify before training.\n"
        f"Class count: {nclasses}\n"
        f"Original-image groups: {n}\n"
        f"Train/valid/test image counts: {copied['train']}/{copied['valid']}/{copied['test']}\n"
        f"Byte-identical duplicates skipped: {duplicate_files}\n"
        f"Polygon annotations converted to detection boxes: {polygons_converted}\n"
        "Problems skipped:\n" + "\n".join(review_problems + legacy_problems),
        encoding="utf-8"
    )
    print("\nDONE: created", OUT)
    print("Original-image groups:", n)
    print("Train/valid/test groups:", *(len(split_groups[s]) for s in ("train", "valid", "test")))
    print("Train/valid/test images:", *(copied[s] for s in ("train", "valid", "test")))
    print("Byte-identical duplicates skipped:", duplicate_files)
    print("Polygon rows converted to detection boxes:", polygons_converted)
    print("NOTICE: same-photo visual duplicates with different names are not detected.")
    print("NOTICE: V2 may have trained on the NEW V4 test images; do NOT compare their test scores as independent.")
    print("NOTICE: human review of symbol locations/classes is still needed.")
    print("NO files in existing input directories were changed.")


if __name__ == "__main__":
    main()

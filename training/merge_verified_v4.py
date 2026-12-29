"""Merge reviewed Care Labels YOLO annotations into unified_v4/train safely.

Run from the MDA-ai project root:
    python training/merge_verified_v4.py

It never changes the source dataset or unified_v4 validation/test splits.
"""
from collections import Counter
from pathlib import Path
import hashlib
import re
import shutil
import sys

try:
    import yaml
except ImportError:
    sys.exit("Missing PyYAML. Install with: python -m pip install pyyaml")

ROOT = Path(__file__).resolve().parents[1]
SRC_IMAGES = ROOT / "data" / "care_label_review" / "images"
SRC_LABELS = ROOT / "data" / "care_label_review" / "cleaned"
DST = ROOT / "data" / "unified_v4"
CFG = DST / "data.yaml"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
PREFIX = "care_v4_"


def source_key(filename_stem):
    # Roboflow names often look like name_jpg.rf.012345...;
    # remove the augmentation suffix to identify a source family.
    return re.sub(r"\.rf\.[^.]+$", "", filename_stem).casefold()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


for folder in (SRC_IMAGES, SRC_LABELS, DST / "train" / "images", DST / "train" / "labels",
               DST / "valid" / "images", DST / "test" / "images"):
    if not folder.is_dir():
        sys.exit(f"Missing folder: {folder}")
if not CFG.exists():
    sys.exit(f"Missing data.yaml: {CFG}")

config = yaml.safe_load(CFG.read_text(encoding="utf-8-sig"))
classes = config.get("names", [])
if isinstance(classes, dict):
    # YOLO mapping indices in order 0..N-1
    classes = [classes.get(i, classes.get(str(i))) for i in range(len(classes))]
if not isinstance(classes, list) or len(classes) != 49 or any(not name for name in classes):
    sys.exit("Expected 49 ordered classes in unified_v4/data.yaml. Check its names before merging.")

images = sorted(p for p in SRC_IMAGES.iterdir() if p.is_file() and p.suffix.lower() in EXTS)
if not images:
    sys.exit(f"No images found in {SRC_IMAGES}")

# Other splits must not gain source-family or byte-for-byte image duplicates.
heldout = [p for split in ("valid", "test") for p in (DST / split / "images").iterdir()
           if p.is_file() and p.suffix.lower() in EXTS]
heldout_families = {source_key(p.stem) for p in heldout}
heldout_hashes = {sha256(p) for p in heldout}

issues = []
blocked = []
ready = []
existing = []
for image in images:
    ann = SRC_LABELS / (image.stem + ".txt")
    if not ann.is_file():
        issues.append((image.name, "missing TXT"))
        continue

    try:
        lines = [l.strip() for l in ann.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
        if not lines:
            raise ValueError("empty TXT: check whether genuinely background-only")
        for line_no, line in enumerate(lines, start=1):
            parts = line.split()
            if len(parts) != 5:
                raise ValueError(f"line {line_no}: expected 5 columns, got {len(parts)}")
            raw_class = float(parts[0])
            cid = int(raw_class)
            if raw_class != cid or not (0 <= cid < 49):
                raise ValueError(f"line {line_no}: class ID {parts[0]} outside 0..48")
            x, y, w, h = (float(v) for v in parts[1:])
            if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                raise ValueError(f"line {line_no}: invalid normalized box")
            if x - w / 2 < -0.002 or x + w / 2 > 1.002 or y - h / 2 < -0.002 or y + h / 2 > 1.002:
                raise ValueError(f"line {line_no}: box extends outside image")
    except (ValueError, UnicodeError) as exc:
        issues.append((image.name, str(exc)))
        continue

    if source_key(image.stem) in heldout_families or sha256(image) in heldout_hashes:
        blocked.append((image.name, "matches validation/test by source name or image hash"))
        continue

    out_img = DST / "train" / "images" / (PREFIX + image.name)
    out_label = DST / "train" / "labels" / (PREFIX + image.stem + ".txt")
    if out_img.exists() or out_label.exists():
        existing.append(image.name)
        continue
    ready.append((image, ann, out_img, out_label))

print(f"Source images: {len(images)}")
print(f"Ready for merging: {len(ready)}")
print(f"Skipped already merged: {len(existing)}")
print(f"Excluded to protect valid/test: {len(blocked)}")
print(f"Invalid/missing labels: {len(issues)}")
if blocked:
    print("\nExcluded examples:")
    for name, why in blocked[:10]:
        print(f" - {name}: {why}")
if issues:
    print("\nLabel issues:")
    for name, why in issues[:15]:
        print(f" - {name}: {why}")

# Refuse to silently merge a partially incorrect dataset.
if issues:
    sys.exit("\nNothing copied. Fix missing/invalid TXT files and run again.")

if not ready:
    print("\nNo new verified pairs to add.")
    sys.exit(0)

print("\nCopying verified pairs into unified_v4/train ...")
for image, ann, out_img, out_label in ready:
    shutil.copy2(image, out_img)
    shutil.copy2(ann, out_label)
print(f"DONE: Added {len(ready)} image + TXT pairs to unified_v4/train.")
print("Left all source files and unified_v4/valid, unified_v4/test unchanged.")
print("NOTE: Check class semantic correctness and near-duplicates visually before training.")

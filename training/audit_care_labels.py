"""MDA FabricCare — Audit Roboflow multi-label image dataset.

Save to MDA-ai/training/audit_care_labels.py, then run:
    python training/audit_care_labels.py
"""
from pathlib import Path
from collections import defaultdict
import re
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "care_labels_classification"
SPLITS = ("train", "valid", "test")


def original_name(filename: str) -> str:
    # Roboflow names such as: 100_jpg.rf.0123...abcd.jpg
    return re.sub(r"\.rf\.[0-9a-z]+(?=\.(?:jpg|jpeg|png|webp)$)",
                  "", str(filename), flags=re.IGNORECASE)


def main():
    if not DATA.is_dir():
        raise SystemExit(f"Dataset folder not found: {DATA}")
    grouped_sources = {}
    print("\nMDA FabricCare — Dataset Quality Audit")
    print("Data folder:", DATA)
    print("=" * 58)

    for split in SPLITS:
        folder = DATA / split
        csv_file = folder / "_classes.csv"
        if not csv_file.is_file():
            print(f"\n{split.upper()}: Missing {csv_file}")
            continue
        df = pd.read_csv(csv_file, skipinitialspace=True)
        if "filename" not in df.columns:
            print(f"{split.upper()}: CSV missing filename column")
            continue

        class_cols = [col for col in df.columns if col != "filename"]
        # Each unique source contributes once per class, regardless of augmented copies.
        df["source_name"] = df["filename"].map(original_name)
        df[class_cols] = df[class_cols].apply(pd.to_numeric, errors="coerce").fillna(0)
        sources = df.groupby("source_name")[class_cols].max()
        grouped_sources[split] = set(sources.index)
        counts = (sources > 0).sum().sort_values()
        missing_files = [name for name in df["filename"] if not (folder / name).is_file()]
        print(f"\n{split.upper()}")
        print(f"  Images: {len(df)}")
        print(f"  Unique original sources: {len(sources)}")
        print(f"  Classes listed: {len(class_cols)}")
        print(f"  Classes with positive samples: {int((counts > 0).sum())}")
        print(f"  CSV image entries without files: {len(missing_files)}")
        print("  Fewest original sources per class (nonzero):")
        for cls, n in counts[counts > 0].head(10).items():
            print(f"    {cls}: {int(n)}")
        print("  Classes with zero positive original sources:")
        print("   ", ", ".join(counts[counts == 0].index.tolist()) or "None")

    print("\nCROSS-SPLIT OVERLAP (by Roboflow source filename)")
    for i, first in enumerate(SPLITS):
        for second in SPLITS[i + 1:]:
            if first in grouped_sources and second in grouped_sources:
                overlap = grouped_sources[first] & grouped_sources[second]
                print(f"  {first} vs {second}: {len(overlap)} source names overlap")
                if overlap:
                    print("    Examples:", ", ".join(sorted(overlap)[:3]))
    print("\nNote: filename checks cannot detect renamed or visually similar duplicates.")
    print("Audit finished. No files were changed.\n")


if __name__ == "__main__":
    main()

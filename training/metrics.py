"""Summarize archived validation results using the Python standard library."""
import csv
from pathlib import Path
for file in sorted((Path(__file__).resolve().parents[1]/"experiments").glob("*/results.csv")):
    with file.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, skipinitialspace=True))
    for metric in ["metrics/mAP50(B)", "metrics/mAP50-95(B)"]:
        best = max(rows, key=lambda row: float(row[metric]))
        print(file.parent.name, metric, best[metric], "epoch", best["epoch"])

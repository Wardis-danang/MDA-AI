"""Reconstructed from archived Ultralytics run settings. Run from repository root."""
from pathlib import Path
import argparse
import yaml

ROOT = Path(__file__).resolve().parents[1]
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["yolo", "initial", "fast"])
    parser.add_argument("--device", default="0")
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--data", type=Path, default=ROOT/"data/unified_v4_grouped_fixed/data.yaml")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT/"experiments"/args.stage/"args.yaml").read_text())
    source = args.weights or cfg["model"]
    if args.stage == "fast" and not args.weights:
        source = ROOT/"runs/fabriccare_rtdetr_test/weights/best.pt"
    if not args.data.is_file():
        parser.error(f"Missing dataset descriptor: {args.data}")
    if isinstance(source, Path) and not source.is_file():
        parser.error(f"Missing checkpoint: {source}. Train the initial stage first or pass --weights.")
    from ultralytics import RTDETR, YOLO
    model = (YOLO if args.stage == "yolo" else RTDETR)(str(source))
    keys = "epochs patience batch imgsz workers optimizer seed deterministic amp fliplr mosaic close_mosaic name".split()
    model.train(data=str(args.data.resolve()), project=str(ROOT/"runs"), device=args.device,
                **{k:cfg[k] for k in keys})
    print("Best checkpoint:", model.trainer.best)
if __name__ == "__main__":
    main()

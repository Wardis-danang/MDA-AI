# MDA FabricCare

Avon (1133564), Dinislam (1133540) and Musa (1133541)

FabricCare detects laundry symbols on garment tags with RT-DETR, optionally brightens dark photos with Zero-DCE, and lets users review the proposed care instructions. The web workspace includes a wardrobe, wash planner, stain guidance and machine copilot. Check predictions against the printed tag before using them.

## What can be reproduced

This repository contains the MDA FabricCare application, dataset preparation tools, training scripts, and experimental results. The RT-DETR-L model has been successfully retrained using the reconstructed combined Laundry Symbols and Care Labels dataset. The original validation results are preserved in the experiments/ directory. The reconstructed dataset and retrained checkpoint may differ from those used in the original research report.

## Trained Model Download

Download the retrained best.pt checkpoint from: https://github.com/Wardis-danang/MDA-AI/releases

Place the downloaded checkpoint in: models/best.pt

Restart the application after adding the model.

## Install and run

Use Python 3.12 or 3.13. In Windows PowerShell at the repository root:

\~\~\~powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
\~\~\~

On Linux/macOS activate with source .venv/bin/activate. Open http://127.0.0.1:8000 and check http://127.0.0.1:8000/api/health. Without detector weights choose Review manually, add symbols and confirm a garment. For automatic scanning, place a trusted 49-class RT-DETR checkpoint at models/best.pt before startup, upload a label and choose Scan label. Epoch99.pth is only for low-light enhancement. Optional OCR requires Tesseract. See [application guide](APP_GUIDE.md) and [mobile setup](mobile/README.md). Use a trusted local network only.

## Code layout

* backend/ contains the FastAPI server, detector, enhancement, OCR, advice and local wardrobe.
* frontend/ serves the web UI. mobile/ contains the Expo client.
* models/ holds local checkpoints. reference/ contains the Zero-DCE research code and attribution.
* training/ contains the dataset builder, earlier audit/merge utilities, launcher and metrics reader.
* experiments/ contains the three original CSV logs and settings with local save paths removed. tests/ contains API and logic tests. The scanner test uses a mock detector.

## Dataset preparation

1. Download [Laundry Symbols v2](https://universe.roboflow.com/my-workspace-eptin/laundrycare-symbols/dataset/2) in YOLO detection format. Put data.yaml and train, valid and test folders under data/laundry\_symbols/. Each split needs images/ and labels/.
2. Download [Care Labels v1 by Justin Leung](https://universe.roboflow.com/justin-leung-eyz6k/care-labels/dataset/1) in classification CSV format under data/care\_labels\_classification/. Both source pages were recorded as CC BY 4.0. We filtered images and reviewed symbol annotations. For the optional audit install pandas and run python training/audit\_care\_labels.py.
3. Image-level CSV labels do not locate symbols. Place selected clear photos in data/care\_label\_review/images/ and reviewed YOLO boxes in data/care\_label\_review/cleaned/labels/. For each photo provide a matching stem.txt with one row per symbol (zero-based class ID, normalized center x, center y, width, height). Use the Laundry Symbols data.yaml class order. Review visually for missing and duplicate boxes.
4. Run python training/build\_v4\_grouped\_fixed.py once. It groups variants by filename to reduce overlap and writes data/unified\_v4\_grouped\_fixed/data.yaml. Inspect the split and visually check for duplicates. The recorded run used 4,668 training and 904 validation images across 49 classes. The older merge and overlap scripts are for reference only. If you already have the original grouped dataset, skip preparation and check the paths in its YAML.

## Training and evaluation

The recorded environment used Windows, Python 3.13.7, Ultralytics 8.4.216 and an RTX 4050 Laptop GPU with 6 GB VRAM. Use a CUDA-capable PyTorch build for device 0. The first run downloads pretrained weights. Run from the root in an activated environment.

\~\~\~powershell
python training/train.py yolo
python training/train.py initial
python training/train.py fast
Copy-Item runs/fabriccare\_rtdetr\_fast/weights/best.pt models/best.pt
python training/metrics.py
\~\~\~

YOLOv8n is an independent baseline. The initial stage trains RT-DETR-L for 10 epochs at batch 2. The fast stage starts from the initial best checkpoint for 20 more epochs at batch 4, with flipping and mosaic disabled. All stages use 640 px. Pass --device cpu if needed. For an existing initial checkpoint use python training/train.py fast --weights PATH. If run names receive numeric suffixes use the actual printed paths. Restart the server after copying weights.

The metrics script reads the archived CSV files without a GPU. New results are written under runs/. Compare validation peaks separately.

|Run|Peak mAP50|Peak mAP50–95|
|-|-:|-:|
|YOLOv8n|0.43503 (40)|0.25065 (41)|
|Initial RT-DETR|0.34683 (7)|0.18855 (10)|
|Fine-tuned RT-DETR|0.50029 (12)|0.28867 (17)|

Parentheses show epochs. These are detection metrics on validation data, not test-set accuracy. The two peaks may come from different checkpoints.

## Credits

Zero-DCE by Guo et al., CVPR 2020, is included for academic, non-commercial use. See [upstream documentation](reference/Zero-DCE-README.md). Detection uses [Ultralytics RT-DETR](https://docs.ultralytics.com/models/rtdetr/). Respect upstream licenses. Keep datasets, private photos, local databases and credentials out of version control.


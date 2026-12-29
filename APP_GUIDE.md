## Scanner workflow

- Choose/capture an image.
- Scan label calls POST /api/scan. RT-DETR loads the actual local checkpoint once,
  uses image size 640 and a default confidence threshold of 0.25.
- The numbered bounding boxes correspond to the results list with confidence and raw class names.
- Care meanings are mapped by class name, never assumed numeric class order. All 49
  names from the prior Care Labels Classification header are covered. Any genuinely
  different name is shown as unrecognized rather than assigned a guessed meaning.
- Review, remove mistaken detections, add missing symbols, enter a garment name and
  optionally color group/notes. Confirm against the printed label before saving.
  Manual review is available even with no checkpoint or no detections.
- My Wardrobe stores only confirmed symbols and garment metadata in local SQLite
  (storage/wardrobe.sqlite3). It does not store scanned label photos by default.
- Wash Planner checks selected garments for known conflicts such as do-not-wash,
  hand-wash-only, color group mismatch, the lowest recorded temperature ceiling,
  and the most restrictive recorded cycle. Missing information remains unresolved.
  It does **not** guarantee laundry compatibility. Check actual fabric, color fastness,
  garment construction and the entire printed label.
- Care Guide is a searchable catalog of the known training classes.

Zero-DCE is optional: use the Zero-DCE + RT-DETR scan method only if the original is too dark.
It may change the predicted symbols and resize input to a maximum side of 1024 pixels.
Optional OCR is described below; it extracts text candidates, not verified fabric composition.

## API

- GET /api/health — model load state and device.
- GET /api/symbols — supported label meanings.
- POST /api/scan — multipart file, confidence (0.05–0.95), enhance_dark (boolean).
  Returns the scanned image, normalized boxes, class names and scores.
- POST /api/enhance — original Zero-DCE / brightness ×2 endpoint, retained for compatibility.
- GET /api/wardrobe — confirmed garments.
- POST /api/wardrobe — name, color, symbols, notes and confirmed=true.
- DELETE /api/wardrobe/{id} — remove item.
- POST /api/compatibility — JSON ids array to compare existing garments.
- http://127.0.0.1:8000/docs — interactive API documentation.

## Mobile

The core Expo application uses MDA branding, the same scanner API and shared
local wardrobe/planner. Follow mobile/README.md for a physical phone. Its default
backend is local; no external old server is configured. Start with the verified API
and check the web frontend before phone testing.

## Testing and limitations

The original seven automated API tests also passed in the development environment using Python and
FastAPI. The scanner result serialization test uses a mock detector at its model
boundary; no mock or fabricated predictions exist in the actual running app.
Missing-checkpoint behavior, validation, local database, manual review gate and
compatibility checks were exercised. JavaScript syntax and Python compilation passed.
Browser visual/interaction checks could not be completed because the installed
Chromium executable was absent. Native Expo dependency installation, GPU inference
with your exact checkpoint, and physical-device camera/network tests remain to be
checked locally. The prior training run's best validation mAP50 was ~50%, not 90%;
do not assume model confidence represents actual accuracy.

Single-user prototype: does not implement authentication or per-user separation.
Keep it local or on a trusted private LAN for testing. Do not expose to public internet.
Load only trusted checkpoint files.

## Attribution

The original Zero-DCE network, checkpoint and reference scripts are preserved as
supplied. Zero-DCE: Chunle Guo et al., Zero-Reference Deep Curve Estimation for
Low-Light Image Enhancement, CVPR 2020. See reference/Zero-DCE-README.md for original
attribution and usage limits (academic/non-commercial).
RT-DETR integration uses the Ultralytics Python API:
https://docs.ultralytics.com/models/rtdetr/

## V3: original dark template + proposal features

This edition restores the original dark-and-neon web template while adding the
proposal's advanced tools. See PROPOSAL_IMPLEMENTATION.md for feature coverage.
The native Expo app retains its core scanner, wardrobe, planner and guide, now in
the dark theme; the Guide links to the responsive web workspace for advanced tools.

### OCR setup (optional)

Install Tesseract OCR on Windows using a trusted installation source. The server
checks PATH, MDA_TESSERACT, then C:\Program Files\Tesseract-OCR\tesseract.exe.
For a custom installation, before running the backend:

```powershell
$env:MDA_TESSERACT = "C:\Program Files\Tesseract-OCR\tesseract.exe"
& $env:MDA_TESSERACT --list-langs
```

English requires eng.traineddata; Traditional Chinese requires chi_tra.traineddata
from Tesseract's language data. Place language data in your installation's tessdata
directory. Select the installed language in the scanner. Missing OCR or missing
language data does not prevent model inference or manual text entry. OCR does not
translate arbitrary text; extracted snippets and material candidates need review.
For a centered tag, try "Focus on the center"; for other placements take a close-up.
Raw OCR output can be edited before saving.

### Privacy & validation

Wardrobe now optionally stores a small user-selected garment thumbnail and
confirmed text locally in SQLite. Scanned label images are not persisted by default.
Stain reference photos stay in the browser; machine panel photos are sent to the
local OCR API. Do not expose this single-user demo to a public network.

18 automated API/unit tests passed in the development environment, including actual
English OCR on the supplied cotton-label image, missing OCR handling, editing,
group suggestions, machine warnings, text prohibitions and conservative stain
guidance. English OCR recognized a material candidate in the centered example but
missed/misspelled other text; review is necessary. Traditional Chinese language
data was not installed here. Real GPU inference requires your checkpoint.
JavaScript syntax and static IDs were checked; a local browser binary was absent, so
full rendered UI and native-device testing remain to be done.

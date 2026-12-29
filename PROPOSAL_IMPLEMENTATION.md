# MDA FabricCare — proposal implementation

The original dark/neon Lumina web template has been retained: top navigation, large
typographic hero, radial green glow, upload panel on the left, preview/metrics on the
right, and a lower explanatory section. Only project-specific branding, copy, and
functional UI have changed.

| Proposal pages | Implemented in MDA V3 web prototype | Remaining |
|---|---|---|
| 4–5 | RT-DETR symbol detection; optional Zero-DCE; Tesseract OCR English and Traditional Chinese if installed; material percent and text cue candidates | Actual accuracy evaluation; broader multilingual translation; Japanese; no material prediction from image |
| 6 | Digital wardrobe with optional garment thumbnail, material, type, color, exact printed text, confirmed symbols, search and edit | User accounts and cloud sync |
| 7 | Reviewed load compatibility and suggested candidate groups | More complete fiber/dye/washer-dependent rule validation |
| 8 | Rule-based warnings for prohibited wash, temperature, agitation, mixing colors, bleach and tumble-dry conflict | Expert-labeled quantitative risk evaluation — not a learned predictive risk classifier |
| 9 | Stain Rescue: optional local reference photo, user-confirmed stain type, garment context, conservative steps | Trained visual stain recognition and expert-reviewed treatments |
| 10 | Machine Copilot: optional panel text OCR, program meaning, explicit temperature/agitation/drying/bleach inputs and warning checks | Appliance-specific validated program mappings; no IoT control (proposal describes interpretation only) |
| 11–12 | FastAPI, PyTorch/Ultralytics, optional local OCR, SQLite, deterministic rules and templated English explanations, existing vanilla JS and React Native | PostgreSQL/Next.js and LLM were proposed, not required by this local prototype; no external generative recommendation service |
| 14 | Unit/API regression tests, including an actual English OCR run and missing-model handling | Independent detector/OCR benchmarks, UX study, expert-labeled unsafe recommendation rate — 0% was a target, not a result |
| 15–16 | All main web workflows through advanced decision support; native core client preserved | Native parity for the advanced tools, production deployment |

The new friendly messages are deterministic, contextual English templates. They do
not assert safety or fabricate a model confidence. Confirmed care data governs the
rules; unsupported classes and missing inputs are surfaced for review. OCR and
ordinary printed text may be imperfect; only a small list of explicit confirmed
negative phrases is added to machine constraints. Read all printed instructions
before acting. No recommendation can guarantee garment safety.

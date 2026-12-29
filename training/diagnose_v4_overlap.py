"""Diagnose why care_label_review images are excluded from unified_v4.
Read-only. Run from MDA-ai root: python training/diagnose_v4_overlap.py
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import re

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data' / 'care_label_review' / 'images'
LAB = ROOT / 'data' / 'care_label_review' / 'cleaned' / 'labels'
if not LAB.exists():
    LAB = LAB.parent
DST = ROOT / 'data' / 'unified_v4'
EXT = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}

def source_key(stem):
    return re.sub(r'\.rf\.[^.]+$', '', stem).casefold()

def sha256(path):
    obj = hashlib.sha256()
    with path.open('rb') as fh:
        for data in iter(lambda: fh.read(1024 * 1024), b''):
            obj.update(data)
    return obj.hexdigest()

refs = []
for split in ('train', 'valid', 'test'):
    folder = DST / split / 'images'
    if folder.exists():
        refs += [(split, p) for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXT]

by_name, by_hash = defaultdict(list), defaultdict(list)
print('Indexing reference images...', flush=True)
for split, p in refs:
    by_name[source_key(p.stem)].append((split, p))
    by_hash[sha256(p)].append((split, p))

images = sorted(p for p in SRC.iterdir() if p.is_file() and p.suffix.lower() in EXT) if SRC.exists() else []
rows = []
for image in images:
    fam = by_name.get(source_key(image.stem), [])
    hashes = by_hash.get(sha256(image), [])
    matches = fam + [x for x in hashes if x not in fam]
    heldout = [(s, p) for s, p in matches if s in ('valid', 'test')]
    label = LAB / (image.stem + '.txt')
    if not label.exists():
        label_status = 'missing'
    elif not label.read_text(encoding='utf-8-sig').strip():
        label_status = 'empty'
    else:
        label_status = 'nonempty'
    rows.append({
        'image': image.name,
        'heldout_same_source_name': bool([x for x in fam if x[0] in ('valid', 'test')]),
        'heldout_identical_file_hash': bool([x for x in hashes if x[0] in ('valid', 'test')]),
        'already_in_train_same_source_name': bool([x for x in fam if x[0] == 'train']),
        'label_status': label_status,
        'example_match': str(heldout[0][1].relative_to(ROOT)) if heldout else '',
    })

report = ROOT / 'data' / 'care_label_review' / 'overlap_diagnosis.csv'
report.parent.mkdir(parents=True, exist_ok=True)
with report.open('w', newline='', encoding='utf-8-sig') as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ['image'])
    writer.writeheader()
    writer.writerows(rows)

print('\nSource images:', len(rows))
print('Matches held-out by source NAME:', sum(r['heldout_same_source_name'] for r in rows))
print('Matches held-out by IDENTICAL HASH:', sum(r['heldout_identical_file_hash'] for r in rows))
print('Source names already present in TRAIN:', sum(r['already_in_train_same_source_name'] for r in rows))
print('Empty annotation files:', sum(r['label_status'] == 'empty' for r in rows))
print('Missing annotation files:', sum(r['label_status'] == 'missing' for r in rows))
print('\nExample held-out matches:')
for r in [r for r in rows if r['example_match']][:5]:
    print(f" - {r['image']} => {r['example_match']}")
print('\nReport:', report)
print('Read-only: no images or labels were changed.')

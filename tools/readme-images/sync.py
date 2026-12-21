"""Copy the current captures and renders into their places in this repository.

Run capture.js, render.js, then this script from any directory. Historical
engine captures are retained. Copies for the marketing library are made by the
maintainer's private repository (tools/campaign/sync-library.py). Python standard library.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / 'out'
records = {}
for directory in [OUT / 'captures', OUT / 'extras', OUT / 'conversion', OUT / 'copy-review']:
    record_path = directory / 'capture-record.json'
    if not record_path.exists():
        continue
    record = json.loads(record_path.read_text())
    if record.get('errors'):
        raise SystemExit('Capture contains browser errors: ' + str(record_path))
    for entry in record['images']:
        source = directory / entry['file']
        if not source.is_file():
            raise SystemExit('Missing capture: ' + str(source))
        previous = records.get(entry['file'])
        if previous and previous['source'].stat().st_mtime > source.stat().st_mtime:
            continue
        records[entry['file']] = {**entry, 'source': source}
if not records:
    raise SystemExit('Run capture.js first')

copied = []


def copy(source, relative):
    destination = ROOT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    copied.append(relative)


for name, entry in sorted(records.items()):
    if name in ['twin-model.jpg', 'fleet-cards.jpg']:
        continue
    copy(entry['source'], 'docs/img/' + name)
for source, name in [('twin-model', 'twin'), ('needs-you', 'needs-you'), ('fleet-cards', 'fleet-cards')]:
    copy(records[source + '.jpg']['source'], 'tools/readme-images/img/' + name + '.jpg')
if '--sources' in sys.argv:
    print('Copied current source captures; render.js can now use them')
    raise SystemExit(0)
# The product page pictures (frontend/img/) and the link-preview card (frontend/img/social-card.png) come from
# tools/marketing-images (python3 tools/marketing-images/export.py), so this script no longer writes them.
boards = {'b-problem': 'silent-docks', 'b-confirm': 'confirm-print', 'b-arch': 'how-it-connects',
          'b-features': 'whats-in-it', 'b-numbers': 'by-the-numbers'}
for source, name in boards.items():
    copy(OUT / (source + '.jpg'), 'docs/img/explainer-' + name + '.jpg')
print('Copied', len(copied), 'files from', len(records), 'capture records')

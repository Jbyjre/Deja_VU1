"""Starts backend/app.py for the marketing pictures (lib.js does this). NAMES can
rename a practice printer in memory for a picture."""
import os
import runpy
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)

NAMES = {}

import mock_printers

for spec in mock_printers._FLEET_SPEC:
    spec["name"] = NAMES.get(spec["id"], spec["name"])

runpy.run_path(os.path.join(BACKEND, "app.py"), run_name="__main__")

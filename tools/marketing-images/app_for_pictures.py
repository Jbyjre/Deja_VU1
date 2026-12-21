"""Starts the app for the marketing pictures.

The three practice printers are named the way an owner would name them, so no picture says "Demo printer 1".
Nothing in the app changes: this script renames them in memory and then runs backend/app.py as usual.
Used by lib.js; run it by hand the same way as the app (PORT=8796 python3 tools/marketing-images/app_for_pictures.py).
"""
import os
import runpy
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)

NAMES = {"u1-workshop": "Workshop U1", "u1-studio": "Office U1", "u1-garage": "Garage U1"}

import mock_moonraker_part1  # noqa: E402

for spec in mock_moonraker_part1._FLEET_SPEC:
    spec["name"] = NAMES.get(spec["id"], spec["name"])

runpy.run_path(os.path.join(BACKEND, "app.py"), run_name="__main__")

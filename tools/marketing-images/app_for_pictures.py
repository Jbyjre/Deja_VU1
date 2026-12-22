"""Starts the app for the marketing pictures.

The three practice printers already carry names (Lenny, Big Bertha, Walter), so this only starts backend/app.py as usual. It stays a
file of its own because the pictures may want another name one day: NAMES changes one in memory, never in the app.
Used by lib.js; run it by hand the same way as the app (PORT=8796 python3 tools/marketing-images/app_for_pictures.py).
"""
import os
import runpy
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)

NAMES = {}

import mock_moonraker_part1  # noqa: E402

for spec in mock_moonraker_part1._FLEET_SPEC:
    spec["name"] = NAMES.get(spec["id"], spec["name"])

runpy.run_path(os.path.join(BACKEND, "app.py"), run_name="__main__")

"""The Calibrate sheet in a real browser on demo data (tools/calibrate-check.js):
a heater tuning, a vibration run, a copy of the head offsets, and everything
held on a printing printer. Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "calibrate-check.js")


def _browser_ready():
    node = shutil.which("node")
    if not node:
        return False
    try:
        done = subprocess.run([node, TOOL, "--probe"], capture_output=True, timeout=60, cwd=ROOT)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


@unittest.skipUnless(_browser_ready(), "Node, Playwright for Node and a Chromium are needed")
class TestTheCalibrateCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All calibrate checks passed", self.out)

    def test_a_heater_tuning_was_run_and_kept(self):
        self.assertIn("PASS  desktop: the run ends done", self.out)
        self.assertIn("PASS  desktop: the numbers are kept against the head with their date",
                      self.out)
        self.assertIn("PASS  desktop: a second run cannot start while one goes", self.out)

    def test_the_vibration_run_needs_the_plate_ticked_clear(self):
        self.assertIn(
            'PASS  desktop: the vibration run is off until "The plate is clear" is ticked',
            self.out)
        self.assertIn("PASS  desktop: both axes end up in words", self.out)

    def test_what_was_kept_is_read_in_the_other_looks(self):
        for label in ("dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: the kept tuning is still there", self.out)
            self.assertIn(f"PASS  {label}: the kept offsets copy is still there", self.out)

    def test_a_printing_printer_holds_every_run(self):
        self.assertIn("PASS  phone printing: tuning a heater is held while it prints", self.out)
        self.assertIn("PASS  phone printing: nothing was sent to the printer", self.out)

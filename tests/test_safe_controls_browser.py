"""
The safe controls in a real browser (tools/safe-controls-check.js), on demo data: the bed suggestion and its source, nothing sent until Set bed is
pressed, the plate choice, the lock line on a printing and a paused printer, the printer's own buttons waiting during a print, light, dark and a phone.
It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "safe-controls-check.js")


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
class TestTheSafeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All safe controls checks passed", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: pressing Set bed sends exactly the suggested 63",
                          self.out)
            self.assertIn(f"PASS  {label}: a running print says which controls are locked",
                          self.out)
            self.assertIn(
                f"PASS  {label}: nothing was sent to the printer by showing the suggestion",
                self.out)

    def test_a_print_locks_the_printers_own_buttons(self):
        self.assertIn("PASS  desktop: Motors off waits while a print runs", self.out)

    def test_a_paused_print_keeps_extruding_open(self):
        self.assertIn("PASS  desktop: a paused print keeps extruding open and moving shut",
                      self.out)

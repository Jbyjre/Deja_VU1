"""
The Slicer's calibration prints in a real browser (tools/calibration-check.js): the card and its five tests, the printer's own command list deciding
the "printer lists it" line, the tower on the plate and a second model refused in words, a slice with the stand-in engine that carries the tuning
command before its first layer, the person's own settings left alone, the result worked out from the printed tower and kept in the head's
filament numbers, stopping the test, and the phone's width.

The engine is a stand-in (tools/stand-in-engine.py) and nothing leaves the machine. It needs Node, Playwright for Node and a Chromium, so it is
skipped where they are missing (GitHub's Python jobs).
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "calibration-check.js")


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
class TestCalibrationInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("the card lists five tests", "the tower is the one object on the plate",
                     "the stand-in engine slices the tower",
                     "the tuning command is in the file before the first layer",
                     "Keep it writes pressure advance", "at 390 px the card fits"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

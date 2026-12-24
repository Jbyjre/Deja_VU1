"""The Slicer's print order card in a real browser (tools/order-check.js), with a
stand-in engine (tools/stand-in-engine.py). Skipped without Node, Playwright
and Chromium."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "order-check.js")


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
class TestPrintOrderInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("the switch sets the engine's print sequence",
                     "the typed numbers go to the engine as printer settings",
                     "two objects too close are named",
                     "a tall object printed before another is named",
                     "Tallest last puts the tall one at the end",
                     "the plate saved for the slice lists the objects in the order set",
                     "with the switch off the plate keeps its own order",
                     "at 390 px the card fits"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

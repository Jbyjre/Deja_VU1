"""
The Slicer's Colours by height and blends card in a real browser (tools/slicer-colours-check.js): a change typed in millimetres or layers, a head
change refused in words while two heads print, the plan saved with the plate and read back from the sliced file by the server, a blend with its
predicted colour given to an object, the prime tower's place, walls and Beam interlocking, Snapmaker's bonding advice, and the phone's width.

The engine is a stand-in (tools/stand-in-engine.py) and nothing leaves the machine. It needs Node, Playwright for Node and a Chromium, so it is
skipped where they are missing (GitHub's Python jobs).
"""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "slicer-colours-check.js")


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
class TestColoursByHeightInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("a typed height and \"Switch to T2\" make a head change at 4 mm",
                     "Slice plate waits and says why",
                     "the server finds the pause and the head change in the file",
                     "the blend shows the colour it should read as",
                     "the blend travels with the plate", "a typed X moves the tower on the plate",
                     "the head that bonds with both others is named", "at 390 px the card fits"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

"""The Slicer's painting and projects with several plates in a real browser
(tools/slicer-paint-check.js), with a stand-in engine
(tools/stand-in-engine.py). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "slicer-paint-check.js")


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
class TestSlicerPainting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("a drag on the model paints part of it", "Shift and a drag erases",
                     "Finer triangles splits each triangle in four",
                     "Turn supports on for this object turns them on",
                     "its triangles carry the colours and the supports", "the painted plate slices",
                     "that file opens again on two plates with the same names",
                     "a project with three plates opens on three plates",
                     "390-dark: the support panel fits too"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

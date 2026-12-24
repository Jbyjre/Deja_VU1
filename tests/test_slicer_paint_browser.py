"""
The Slicer's painting and its projects with several plates, in a real browser (tools/slicer-paint-check.js): colours painted with a brush
and a fill, erasing, undo and redo, finer triangles, support painting with its warning and its button, the painted model saved as a 3MF
that carries the paint and sliced, a second plate with a name and an object on it, the whole project saved with both plates and opened
again, a project with three plates from another slicer, and the panels at 1366 and 390 px in light and dark.

The engine is a stand-in (tools/stand-in-engine.py) and nothing leaves the machine. It needs Node, Playwright for Node and a Chromium, so it is
skipped where they are missing (GitHub's Python jobs).
"""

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

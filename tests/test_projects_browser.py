"""
The Projects part of Files in a real browser (tools/projects-check.js): a stand-in slicer folder with three projects (a three-plate
MakerWorld project, an Elegoo one and a five-colour one) and one G-code file in the library. Before the person says yes the slicer's
folder is not listed; after it the list shows every project with what the file says about itself, search, sort and the source
filter work, Open sets a project up for the U1 and puts it on the Slicer's plate, a project saved again in its slicer shows as changed,
the grid view stays chosen, and the text is readable in light and dark at 1366 and 390 px. It needs Node, Playwright for Node and a
Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "projects-check.js")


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
class TestTheProjectsPart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=400, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All projects checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

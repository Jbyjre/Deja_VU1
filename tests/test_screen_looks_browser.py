"""
Settings, Look, The printer's screen, in a real browser (tools/screen-looks-check.js): the eight layouts, and the box for what a
person's own AI wrote. A messy answer is shown with its fixes listed in words, the printer's own drawing arrives, the message back to
the AI and the instructions reach the clipboard, a clean look has no notes, a text with no look in it changes nothing, and nothing
scrolls sideways at 1366 and 390 px. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "screen-looks-check.js")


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
class TestTheLookMakerPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=400, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All screen look checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

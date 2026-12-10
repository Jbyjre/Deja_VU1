"""
The printers' pictures and the wall in a real browser (tools/farm-cams-check.js), on demo data: every card showing a picture of its own that says it is
not a photo, each head with the spool it holds, pictures asked for one at a time and at a gentle pace, none while the list is not on screen, a press on a
picture opening that printer, Cards, Wall and Live pictures remembered across a reload, a picture that stops coming dimmed with its reason and its age,
and nothing running off a phone's screen. Light, dark and a phone. It needs Node, Playwright for Node and a Chromium, so it is skipped where they
are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "farm-cams-check.js")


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
class TestThePrintersWall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])

    def test_it_ran_every_part_of_the_check(self):
        passed = [line for line in self.out.splitlines() if line.startswith("PASS")]
        self.assertGreaterEqual(len(passed), 60, self.out[-1500:])

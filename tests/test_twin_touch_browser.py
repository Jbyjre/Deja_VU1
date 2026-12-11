"""
Touching the twin in a real browser (tools/twin-touch-check.js), on demo data: a head, a spool, the bed and the chamber pressed with a real
pointer and reached with the keyboard, the card beside the part with a ring on it and nothing floating over it, no sheet opened by a press that picked
a part, the readings following the printer while a typed target is left alone, a target the printer would not take explained and not sent, what each
control sends, a dropped link and a print in progress switching controls off in words, Escape returning the keyboard to the tag, a part that
disappears taking its card with it. Light, dark and a phone. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "twin-touch-check.js")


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
class TestTouchingTheTwin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])

    def test_it_ran_every_part_of_the_check(self):
        passed = [line for line in self.out.splitlines() if line.startswith("PASS")]
        self.assertGreaterEqual(len(passed), 80, self.out[-1500:])

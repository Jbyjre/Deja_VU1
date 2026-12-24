"""
The screens around a print that stopped, in a real browser (tools/print-care-check.js), on demo data: the black box, Print only the rest, sounds
and radio, and the card for your own AI app. Light, dark and a phone. It needs Node, Playwright for Node and a Chromium, so it is skipped
where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "print-care-check.js")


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
class PrintCareScreens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All good", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            for words in ("the rest is saved as a new file", "nothing is said in quiet hours",
                          "a station name is shown as plain text",
                          "other AI apps are off until switched on"):
                self.assertIn(f"PASS  {label}: {words}", self.out)



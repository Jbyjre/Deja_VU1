"""
"What the printer said lately" in a real browser (tools/announce-check.js), with the route that feeds it answered by the check: an update waiting, a
throttled processor, an update's progress, an announcement with a link, a power device and a problem, a link that is not https left out, a hostile line
shown as text, a live notice making the list ask again; light, dark and a phone. Skipped without Node, Playwright for Node and a Chromium.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "announce-check.js")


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
class TestWhatThePrinterSaidLately(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All announcement checks passed", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: only the https link is offered", self.out)
            self.assertIn(f"PASS  {label}: a hostile line is shown as text, never as markup",
                          self.out)
            self.assertIn(f"PASS  {label}: a printer_notice event makes the list ask again",
                          self.out)

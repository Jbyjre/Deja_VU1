"""
The connection orb (COCKPIT.4) in a real browser (tools/linkorb-check.js), against the Moonraker stand-in run as its own process: a measured
delay and never a guessed one, the details with the printer's address and Halt, drag, arrow keys, a place that is remembered and kept inside
the window, Reconnecting with the reason in words and Try again now when the printer goes away, no delay for practice printers or demo data, the
phone's bottom dock left clear, Halt's colour and readable words in light and dark. It needs Node, Playwright for Node and a Chromium, so it
is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "linkorb-check.js")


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
class TestTheConnectionOrb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All connection orb checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

    def test_it_was_walked_on_a_computer_in_light_and_dark_and_on_a_phone(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: the orb shows a measured delay", self.out)

    def test_a_lost_printer_and_a_practice_printer_were_both_checked(self):
        self.assertIn("PASS  and shows no delay it cannot have measured", self.out)
        self.assertIn("PASS  demo data: the orb says so and shows no delay", self.out)

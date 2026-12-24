"""Printing a colour on another head from Confirm Print, in a real browser on demo
data (tools/head-swap-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "head-swap-check.js")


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
class TestTheHeadSwap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All head swap checks passed", self.out)

    def test_both_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: the list names what every head holds", self.out)
            self.assertIn(f"PASS  {label}: every control sits inside the dialog", self.out)

    def test_closing_without_starting_puts_the_map_back_and_a_start_keeps_it(self):
        self.assertIn(
            "PASS  flow: closing without starting sends back the map the printer held when it "
            "opened",
            self.out)
        self.assertIn("PASS  flow: a started print puts nothing back", self.out)

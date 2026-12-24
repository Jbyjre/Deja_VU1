"""The G-code console and the printer's own buttons in a real browser, on demo
data (tools/console-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "console-check.js")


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
class TestTheConsole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All console and macro checks passed", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop"):
            self.assertIn(f"PASS  {label}: a refused command is in the log, in words", self.out)
        self.assertIn("PASS  phone: the console stays out of the phone, as before", self.out)
        self.assertIn("PASS  phone: only a macro whose description says reset asks first", self.out)

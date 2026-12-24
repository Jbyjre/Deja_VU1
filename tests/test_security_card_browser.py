"""Settings, Security in a real browser (tools/security-check.js), at 1366 and 390
px, light and dark. Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "security-check.js")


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
class TestTheSecurityCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=500, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All security checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

    def test_all_four_looks_were_walked(self):
        for label in ("desktop", "phone", "dark desktop", "dark phone"):
            self.assertIn(
                f"PASS  {label}: pressing a row does not move the screen under the pointer",
                self.out)

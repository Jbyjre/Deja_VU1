"""
Settings, Security in a real browser (tools/security-check.js): the three choices and what the server holds after each, the readouts, the
paired devices, the list of what other devices did (seeded through the real server with a Host label standing in for another device),
the restart notice, Unpair all and Clear, a press with the real mouse that must not move the screen under the pointer, contrast measured
against the room's own gradient, a readable text column and no sideways scroll at 1366 and 390 px in light and dark. It needs Node,
Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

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

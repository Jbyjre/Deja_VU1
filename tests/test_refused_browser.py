"""Switches, sliders and lists that go back when their change was refused
(tools/refused-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOOL = os.path.join(ROOT, "tools", "refused-check.js")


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
class TestRefusedChanges(unittest.TestCase):
    def test_a_refused_change_is_said_and_taken_back(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out[-4000:])


if __name__ == "__main__":
    unittest.main()

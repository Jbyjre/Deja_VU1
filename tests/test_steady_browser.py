"""Buttons that stay where they are while a screen updates, so no press is lost
(tools/steady-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOOL = os.path.join(ROOT, "tools", "steady-check.js")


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
class TestSteadyButtons(unittest.TestCase):
    def test_no_button_is_rebuilt_under_a_press(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out[-4000:])


if __name__ == "__main__":
    unittest.main()

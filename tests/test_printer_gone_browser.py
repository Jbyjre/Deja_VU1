"""A printer that is switched off while its screens are open, and comes back
(tools/printer-gone-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOOL = os.path.join(ROOT, "tools", "printer-gone-check.js")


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
class TestAPrinterThatGoesOff(unittest.TestCase):
    def test_the_screens_say_so_and_pick_up_again(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=400, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out[-4000:])
        self.assertIn("one printer: the screen picks up when it is back", out)
        self.assertIn("two printers: the screen picks up when it is back", out)


if __name__ == "__main__":
    unittest.main()

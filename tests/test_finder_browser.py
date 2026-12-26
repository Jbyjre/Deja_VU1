"""Every entry of "Find anything" goes somewhere or says why not
(tools/finder-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOOL = os.path.join(ROOT, "tools", "finder-check.js")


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
class TestFindAnything(unittest.TestCase):
    def test_no_entry_is_dead(self):
        done = subprocess.run(["node", TOOL, "--printer"], capture_output=True, timeout=900,
                              cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out[-4000:])


if __name__ == "__main__":
    unittest.main()

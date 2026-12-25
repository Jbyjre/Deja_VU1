"""Every stop of every tour lights up something (tools/tour-check.js), on a
computer and on a phone. Skipped without Node, Playwright and Chromium.
"""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "tour-check.js")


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
class TestToursInABrowser(unittest.TestCase):

    def test_every_stop_points_at_something_on_the_screen(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "The check failed:\n" + out[-3000:])
        self.assertIn("PASSED", out)


if __name__ == "__main__":
    unittest.main()

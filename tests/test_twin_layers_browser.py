"""
The layer slider in a real browser (tools/twin-layers-check.js), on demo data: it appears with the file's layer count, says where the printer is, shows
an earlier layer when dragged and says the printer is further on, moves a layer with an arrow key, hands the view back at the end of the slider and with
Back to live, stays inside the window, and a file with supports and a prime tower draws them. Light, dark and a phone. It needs Node, Playwright for
Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "twin-layers-check.js")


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
class TestTheLayerSlider(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])

    def test_it_ran_every_part_of_the_check(self):
        passed = [line for line in self.out.splitlines() if line.startswith("PASS")]
        self.assertGreaterEqual(len(passed), 35, self.out[-1500:])
        self.assertTrue(any("prime tower" in line for line in passed), self.out[-1500:])


if __name__ == "__main__":
    unittest.main()

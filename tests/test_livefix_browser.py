"""Faults found while running on a real U1 (22 November 2026), one scenario each,
in a real browser with tests/fake_moonraker.py as the printer
(tools/livefix-check.js). Skipped without Node, Playwright and Chromium.

    resume   a U1 that still holds a halted print shows the Saved print card; Discard asks twice and sends the printer's own command
    bed      after a print ended on the bed, Confirm Print shows where it sat; until the bed is ticked the button says Print anyway
    dirty    a pause for a dirty bed shows the printer's words and what to do
    errcard  the explain button opens the explanation, also while the tile repaints under the mouse
    looks    switching to Workbench and back to Glass leaves the Printer screen drawn
    phone    at 390 px the buttons are at least 32 px high
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "livefix-check.js")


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
class TestTheLiveRunPageFaults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_scenario_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertNotIn("FAIL", self.out)

    def test_each_scenario_ran_and_checked_something(self):
        for name in ("resume", "bed", "dirty", "errcard", "looks", "phone"):
            self.assertRegex(self.out, r"ok   %s: " % name)


if __name__ == "__main__":
    unittest.main()

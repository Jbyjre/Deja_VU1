"""
The app under its own page policy, in a real browser (tools/csp-check.js): every place and every part of every screen opens at
1366 and 390 px with the Content-Security-Policy enforced and no script is refused, the live link opens, a plugin's pane (its own
frame with its own policy) runs its script, and an inline script and an inline handler written into the page are both refused. It
needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "csp-check.js")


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
class TestThePagePolicyInABrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=500, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_the_app_passes_its_own_policy(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("The app passes its own page policy.", self.out)
        self.assertNotIn("violation at", self.out)

    def test_both_widths_were_walked_and_the_probes_were_refused(self):
        # 21 since the Printer screen place joined the sidebar (18 December 2026)
        self.assertIn("1366px: 21 places", self.out)
        self.assertIn("390px: 21 places", self.out)
        self.assertEqual(self.out.count("probe: 2 refused, 0 ran, 0 problem(s)"), 2,
                         self.out[-1500:])

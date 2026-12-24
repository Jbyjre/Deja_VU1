"""The Head care sheet and the Farm desk's heads card in a real browser, on demo
data (tools/heads-check.js). Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "heads-check.js")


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
class TestTheHeadCareCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All head care checks passed", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: a pogo job done 130 days ago is Due soon", self.out)
            self.assertIn(f"PASS  {label}: a steel pin job done 95 days ago is Overdue", self.out)
            self.assertIn(f"PASS  {label}: the limit is saved and said in words", self.out)

    def test_the_twin_says_which_heads_need_care(self):
        self.assertIn("the twin's tags say care due soon on T0 and care overdue on T1", self.out)

    def test_no_day_in_the_future_can_be_chosen(self):
        self.assertIn("PASS  desktop: the day field cannot go past today", self.out)

    def test_the_desk_ranks_heads_by_tool_changes(self):
        self.assertIn("PASS  desktop: the desk lists heads with the most tool changes first",
                      self.out)

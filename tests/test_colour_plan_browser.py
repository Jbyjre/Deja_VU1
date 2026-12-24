"""
The Files panel "Colours on the U1's heads" in a real browser (tools/colour-plan-check.js): a five-colour project is uploaded the way a
person's drop does it, and the panel says that five colours share four heads and, for each colour that has to print as another one, how
different the two look, in words. Choosing another head changes the lines at once and "Group alike colours" brings the suggestion back.
At 1366 and 390 px. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "colour-plan-check.js")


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
class TestTheColourPlanPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=300, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All colour plan checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

    def test_it_checked_the_cost_in_words_at_both_widths(self):
        for width in ("desktop", "phone"):
            for line in (
                "it says five colours need to share four heads",
                "the suggested grouping says what sharing costs (blue and navy: a visible "
                "difference)",
                "choosing another head updates the cost at once (white onto red: a big difference)",
                "\"Group alike colours\" brings the suggested grouping and its cost back",
                "no sideways scroll",
            ):
                self.assertIn(f"{width}: {line}", self.out)

    def test_the_text_is_readable_in_light_and_dark(self):
        """In dark the head cards and filament rows were pale tiles under light text (contrast 1.1 and 2.5)."""
        for label in ("desktop", "phone", "dark desktop"):
            self.assertIn(
                f"{label}: the head cards, the filament rows and the cost lines are readable",
                self.out)


if __name__ == "__main__":
    unittest.main()

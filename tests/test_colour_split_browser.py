"""
"Every colour, more than four heads" in Files, in a real browser (tools/colour-split-check.js): a six-band tower can only be printed with
hand swaps and says how often the print stops and which spool goes where; three animals split into two jobs and say why no hand swap
helps. The sentences match the server's plan, the hand-swap copy and the job files are saved, and the copy shows its pauses with
"Slice with the pauses". At 1366 px light, 390 px and 1366 px dark. It needs Node, Playwright for Node and a Chromium, so it is skipped
where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "colour-split-check.js")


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
class TestMoreColoursThanHeads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=300, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All colour split checks passed", self.out)
        self.assertNotIn("FAIL", self.out)

    def test_both_ways_were_checked_at_every_width(self):
        for label in ("desktop", "phone", "dark desktop"):
            for line in ("each swap reads the same as the server's plan",
                         "the copy shows \"Hand swaps in this copy\"",
                         "each job says which objects it prints and in how many colours",
                         "hand swaps are dimmed and say why (five colours at one height)",
                         "the ways, the dimmed way and the lists are readable",
                         "no sideways scroll"):
                self.assertIn(f"{label}: {line}", self.out)

    def test_the_copies_were_saved(self):
        self.assertIn(
            "desktop: \"Save the hand-swap copy\" saves it and names it (tower (hand swaps).3mf)",
            self.out)
        self.assertIn("desktop: \"Save 2 job files\" saves both", self.out)


if __name__ == "__main__":
    unittest.main()

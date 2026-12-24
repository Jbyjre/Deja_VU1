"""
The Bed mesh card in a real browser (tools/mesh-check.js), on demo data: what the mesh says in words and the one thing to do, the layer height
remembered, Keep it, the guided measure (the box that must be ticked, its steps, its end, the new mesh kept and compared with the one before),
View and Forget in two steps, the card refusing to measure while a print runs, the twin painting the mesh the right way round and the button that
makes its case see-through. Light, dark and a phone. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "mesh-check.js")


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
class TestTheBedMeshCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All bed mesh checks passed", self.out)

    def test_both_computer_looks_and_the_phone_were_walked(self):
        for label in ("desktop", "dark desktop", "phone"):
            self.assertIn(f"PASS  {label}: the measure runs to the end", self.out)
            self.assertIn(f"PASS  {label}: Forget asks first and nothing is lost yet", self.out)
            self.assertIn(
                f"PASS  {label}: ticking the twin box paints the printer's mesh on the twin",
                self.out)

    def test_the_mesh_is_painted_the_right_way_round(self):
        self.assertIn(
            "the lowest corner paints blue at the front left and the highest warm at the back right "
            "of the plate",
            self.out,
        )

    def test_a_print_stops_the_card_from_measuring(self):
        self.assertIn("PASS  desktop: Start stays off while a print runs, even with the box ticked",
                      self.out)

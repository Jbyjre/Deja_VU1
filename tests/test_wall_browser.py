"""
The Printers screen's camera pictures and wall of cameras (COCKPIT.2) in a real browser (tools/wall-check.js), against a Moonraker stand-in
run as its own process and demo data: a picture area on every card, a real picture at its own shape and a drawn demo picture called a demo
picture, one press opening that printer, the Wall's layout with its progress bars, the choice remembered, a steady pace with at most three
pictures on their way, nothing asked for while the pictures are off, another screen is open or the page is the recording, the server's own
words when a camera cannot start, a switched-off Camera module named, one column on a phone and readable words in light and dark. It needs
Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "wall-check.js")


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
class TestTheCameraWall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All wall checks passed", self.out)

    def test_pictures_are_honest(self):
        self.assertIn("called a demo picture and not a photo", self.out)
        self.assertIn("shows the server's own words in its tile", self.out)
        self.assertIn("a switched-off Camera module is named in every tile", self.out)

    def test_it_asks_for_pictures_only_when_it_should(self):
        for part in ("nothing is asked for", "no picture is asked for", "never more than three pictures"):
            self.assertIn(part, self.out)

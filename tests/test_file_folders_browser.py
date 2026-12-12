"""
Library folders in a real browser (tools/folders-check.js): a folder made from the bar, a file put in it from its own panel, a
second folder made there, a folder's files and counts, an empty folder in words, a taken name refused in words, a rename and a
delete that asks first, every file keeping its name on the shelf, Escape and the focus, and the bar fitting at 1366 and 390 px in
light and dark. A second check (tools/folders-demo-check.js) plays the same folders from the recording on the online demo, with no
server behind the page. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "folders-check.js")
DEMO_TOOL = os.path.join(ROOT, "tools", "folders-demo-check.js")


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
class TestLibraryFolders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=400, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertGreaterEqual(self.out.count("PASS"), 41, self.out[-3000:])

    def test_the_online_demo_plays_the_folders_too(self):
        done = subprocess.run(["node", DEMO_TOOL], capture_output=True, timeout=300, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out[-3000:])
        self.assertGreaterEqual(out.count("PASS"), 14, out[-3000:])


if __name__ == "__main__":
    unittest.main()

"""Library folders in a real browser (tools/folders-check.js), and the same from
the online demo's recording (tools/folders-demo-check.js). Skipped without
Node, Playwright and Chromium."""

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

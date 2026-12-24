"""The first-run setup in a real browser (tools/setup-walk.js), on an empty data
folder with a stand-in printer. Skipped without Node, Playwright and Chromium.

It checks that one press connects a found printer, that Continue connects a
typed address, that a bad one is explained and can be skipped, that replaying setup doesn't add the printer twice, that a
phone gets four steps, and that a browser blocking saved settings doesn't bring
setup back on every reload. `node tools/setup-walk.js --shots <folder>` takes
pictures.
"""

import os
import shutil
import subprocess
import unittest
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frontend_parts import read_frontend

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "setup-walk.js")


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
class TestSetupWalk(unittest.TestCase):

    def test_the_setup_screens_pass_in_a_real_browser(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "The setup walk failed:\n" + out[-3000:])
        self.assertIn("PASSED", out)
        self.assertIn("One press on a found printer adds it, once", out)
        self.assertIn("A phone sees four steps ending with the Home Screen step", out)


class SetupSource(unittest.TestCase):
    """Source checks that run everywhere, without a browser (spacing in these
    tests does not matter)."""

    def read(self, *parts):
        if len(parts) == 2 and parts[0] == "frontend":
            return read_frontend(parts[1])     # a split file comes back whole (frontend_parts.py)
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def test_the_shared_store_falls_back_when_the_browser_blocks_saved_settings(self):
        source = self.read("frontend", "app.js")
        start = source.index("const store = (() => {")
        block = source[start:start + 1500]
        for needle in ("localStorage", "sessionStorage", "remove(key)"):
            self.assertIn(needle, block)

    def test_the_setup_screens_keep_their_flag_through_the_shared_store(self):
        source = self.read("frontend", "launchpad.js")
        # a direct localStorage call would skip the fallback
        self.assertNotIn("localStorage", source)
        self.assertIn("PHONE_STEPS", source)
        self.assertIn("Home Screen", source)


if __name__ == "__main__":
    unittest.main()

"""A Slicer plan from the assistant in a real browser (tools/plan-check.js), with
a stand-in engine (tools/stand-in-engine.py): the steps run and tick, a step
that fails stops the plan, and nothing starts a print. Skipped without Node,
Playwright and Chromium, except the source check at the end."""
import glob
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from frontend_parts import flat

ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "plan-check.js")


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
class TestASlicerPlanInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("the card lists every step in words", "every step is ticked",
                     "three brackets are on the plate", "the settings are what the plan said",
                     "the stand-in engine sliced it", "Confirm Print is open for that file",
                     "no request started a print", "a message sent from the Slicer carries that",
                     "and nothing about the plate is sent from another screen",
                     "the G-code is waiting in the queue, not started",
                     "a missing file stops the plan at that step and the next never runs",
                     "without an engine it stops at Slice", "Stop during a slice cancels it",
                     "the engine's job is really cancelled", "at 390 px the card fits the screen"):
            self.assertIn(line, self.out)


class TestEveryQueueButtonSendsTheKeyTheServerReads(unittest.TestCase):
    """The route reads `filename`. The Slicer's own "Add to the queue" sent `file`
    and always failed (found on 10 December 2026)."""

    def test_no_script_posts_a_queue_add_with_another_key(self):
        found = 0
        for path in glob.glob(os.path.join(ROOT, "frontend", "*.js")):
            with open(path, encoding="utf-8") as handle:
                text = flat(handle.read())
            for call in re.finditer(r"/api/queue/add'[^;]*", text):
                found += 1
                self.assertIn("filename", call.group(0),
                              f"{os.path.basename(path)}: {call.group(0)[:120]}")
        self.assertGreaterEqual(
            found, 3,
            "the Files queue buttons, the Slicer's menu and the plan's last step all post it")


if __name__ == "__main__":
    unittest.main()

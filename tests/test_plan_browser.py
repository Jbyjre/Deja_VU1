"""
A Slicer plan from the assistant in a real browser (tools/plan-check.js): the card lists the steps in words, one press runs them in the Slicer (clear, three
models, arrange, orient, settings, slice with the stand-in engine, Confirm Print), each step ticks, the plate and the settings are what the plan said, Confirm
Print opens and nothing starts a print, a plan ending in the queue leaves the G-code waiting there, a step that cannot work stops the plan with its reason and
the later steps never run, Stop ends a slice for real, a missing engine is said in words, a message sent from the Slicer carries the plate, and the phone's width.

The engine is a stand-in (tools/stand-in-engine.py) and no AI is asked. It needs Node, Playwright for Node and a Chromium, so the browser part is skipped where
they are missing (GitHub's Python jobs). The source check at the end needs none of them.
"""
import glob
import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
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
    """The route reads `filename`. The Slicer's own "Add to the queue" sent `file` and always failed (found on 10 December 2026)."""

    def test_no_script_posts_a_queue_add_with_another_key(self):
        found = 0
        for path in glob.glob(os.path.join(ROOT, "frontend", "*.js")):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            for call in re.finditer(r"/api/queue/add'[^;\n]*", text):
                found += 1
                self.assertIn("filename", call.group(0),
                              f"{os.path.basename(path)}: {call.group(0)[:120]}")
        self.assertGreaterEqual(
            found, 3,
            "the Files queue buttons, the Slicer's menu and the plan's last step all post it")


if __name__ == "__main__":
    unittest.main()

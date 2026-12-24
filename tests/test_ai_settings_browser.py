"""
The AI settings card in a real browser (tools/ai-settings-check.js): a row for print watch and one for making parts, each choosing a connected AI and a model
that the server keeps, "Same as chat" clearing both, the three hint levels taking the shortcuts, the rule writer and the glow away or bringing them back, the
choice surviving a reload, the jump buttons opening the other settings, and the card fitting at 1366 and 390 px.

Two stand-in local AIs are connected and no AI is asked. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing
(GitHub's Python jobs).
"""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "ai-settings-check.js")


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
class TestTheAISettingsInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_card(self):
        for line in ("the AI settings card is the first of the set-up cards",
                     "a row for print watch and one for making parts",
                     "choosing an AI for making parts reaches the server",
                     "a typed model name is kept",
                     "print watch can have its own AI, and the watch card agrees",
                     "the rule writer is gone when only warnings get a hint",
                     "\"None\" leaves no shortcut and no rule writer",
                     "the choice survives a reload", "the jump buttons open the other settings",
                     "390-light: the card fits the window"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

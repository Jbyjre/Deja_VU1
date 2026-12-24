"""The Parts card on the AI screen in a real browser (tools/parts-check.js), with
a stand-in local AI whose chat route the check answers. Skipped without Node,
Playwright and Chromium."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "parts-check.js")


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
class TestThePartsCardInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual(self.code, 0, self.out[-4000:])
        self.assertIn("0 failed", self.out)

    def test_it_walked_the_whole_journey(self):
        for line in ("three versions, newest first", "the weight is volume times PLA's density",
                     "the 3D view drew the model", "PETG changes the weight by its density",
                     "Build on this version moves the mark to version 1",
                     "every file of every version is still in the library",
                     "a model with a missing face says so",
                     "the request names the part, version and file", "and the card travels with it",
                     "Open in Slicer puts version 1 on the plate",
                     "the chat card names the version and what the check found",
                     "See it in 3D brings that version up in the Parts card",
                     "Rename changes the part's name",
                     "Forget takes the part off the list and leaves all three files in the library",
                     "a library model becomes version 1 of a new part",
                     "at 390 px the card fits the screen", "text on the card reads in dark mode"):
            self.assertIn(line, self.out)


if __name__ == "__main__":
    unittest.main()

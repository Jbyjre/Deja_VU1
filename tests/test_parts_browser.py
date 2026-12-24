"""
The Parts card on the AI screen in a real browser (tools/parts-check.js): the parts and their versions (newest first), the size, volume, weight and shell
of each, the 3D view drawing the model, the weight following the material, going back to an earlier version without deleting anything, a model with a gap
named in words, a change asked for on the card reaching the assistant with the part and version named, Open in Slicer, Download, Rename, Forget (the files
stay), starting a part from a library model, the chat's model card with See it in 3D, and the phone's width and dark mode.

A stand-in local AI is marked as connected so the AI screen shows the card, and the assistant's chat route is answered by the check: no AI is asked and
nothing leaves the machine. It needs Node, Playwright for Node and a Chromium, so it is skipped where they are missing (GitHub's Python jobs).
"""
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

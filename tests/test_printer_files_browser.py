"""
The On the printer part of Files (tools/printer-files-check.js) in a real browser, against the Moonraker stand-in run as its own process:
the list and the pictures a slicer leaves inside, search and sort that are remembered, the grid, choosing files, a rename that a taken name
cannot spoil, a delete that asks first, the file being printed held back, Print opening Confirm Print, Download saving the file, a practice
printer and no printer saying so in words, and readable text in light and dark at 1366 and 390 px. It needs Node, Playwright for Node and a
Chromium, so it is skipped where they are missing.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "printer-files-check.js")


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
class TestThePrintersFilesInABrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All printer files checks passed", self.out)

    def test_it_was_walked_in_light_dark_and_on_a_phone(self):
        for text in ("PASS  desktop: the list shows the five files",
                     "PASS  dark desktop: the list shows the five files",
                     "PASS  phone: the list shows"):
            self.assertIn(text, self.out)

    def test_the_parts_that_could_lose_a_file_were_checked(self):
        for text in ("PASS  a name the printer already holds is refused in words",
                     "PASS  nothing was replaced on the printer",
                     "PASS  Keep them leaves every file",
                     "PASS  the file being printed shows \"Printing now\"",
                     "PASS  the server will not delete it either",
                     "PASS  the file is still on the printer"):
            self.assertIn(text, self.out)

    def test_print_download_and_the_empty_states_were_checked(self):
        for text in ("PASS  Print copies the file and opens Confirm Print",
                     "PASS  Download saves the file itself",
                     "PASS  no printer: the part says so and invents no files",
                     "PASS  practice printer: the part says it holds no files, in words"):
            self.assertIn(text, self.out)


if __name__ == "__main__":
    unittest.main()

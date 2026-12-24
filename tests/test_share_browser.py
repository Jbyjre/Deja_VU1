"""Send to phone in a real browser (tools/share-check.js), from the QR code to the
download on another device. Skipped without Node, Playwright and Chromium."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "share-check.js")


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
class TestSendToPhoneInABrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All share checks passed", self.out)

    def test_it_was_walked_in_light_dark_and_on_a_phone(self):
        for text in ("PASS  desktop: the sheet shows the link",
                     "PASS  dark desktop: the sheet shows the link",
                     "PASS  phone: the sheet shows the link"):
            self.assertIn(text, self.out)

    def test_the_link_was_proved_from_the_phone_side(self):
        for text in (
                "PASS  the link gives the phone the file, byte for byte",
                "PASS  the sheet says when the phone has opened the link",
                "PASS  after Stop sharing the phone is told the link has ended, in words",
                "PASS  the page keeps the key nowhere: not in its address, not in what it saves",
                "PASS  the list of open links holds no key",
                "PASS  no network address: the sheet says so in words and shows no link"):
            self.assertIn(text, self.out)


if __name__ == "__main__":
    unittest.main()

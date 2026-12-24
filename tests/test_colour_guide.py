"""
The colour checker window's guidance and report text (frontend/colour-guide.js, frontend/colour-report.js): which reading may be a reference,
what the window says to do next, the brightness answers in words and the report that blanks the Wi-Fi name and password. Both files are
plain decisions with no page behind them, so they run in Node; this test runs tests/colour_guide_check.js and fails on any line that does
not start with "ok".
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestColourGuide(unittest.TestCase):
    def test_every_check_passes(self):
        proc = subprocess.run(["node", os.path.join(HERE, "colour_guide_check.js")],
                              capture_output=True,
                              text=True,
                              timeout=60)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok", "FAIL"))]
        self.assertGreaterEqual(len(lines), 30, proc.stdout + proc.stderr)
        failed = [ln for ln in lines if ln.startswith("FAIL")]
        self.assertEqual(failed, [], "\n".join(failed))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()

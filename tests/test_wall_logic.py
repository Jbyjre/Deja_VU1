"""
The Printers screen's camera pictures (frontend/wall-logic.js): when a picture is asked for and how often, never more than three at a
time, never for a tile that is off screen or a printer that is not answering, and the words around a picture (live, old, demo, off, the
camera module switched off, the server's own words when a camera cannot start). The file is plain decisions with no page behind it, so it
runs in Node; this test runs tests/wall_logic_check.js and fails on any line that does not start with "ok".
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestWallLogic(unittest.TestCase):
    def test_every_check_passes(self):
        proc = subprocess.run(["node", os.path.join(HERE, "wall_logic_check.js")], capture_output=True, text=True, timeout=60)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok", "FAIL"))]
        self.assertGreaterEqual(len(lines), 30, proc.stdout + proc.stderr)
        failed = [ln for ln in lines if ln.startswith("FAIL")]
        self.assertEqual(failed, [], "\n".join(failed))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()

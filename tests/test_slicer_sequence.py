"""The Slicer's print order (frontend/slicer-sequence.js): the gap between two
outlines, and the engine's two clearance checks when it prints one object at a
time (side to side, and height). Runs tests/slicer_sequence_check.js in Node
and fails on any line that doesn't start with "ok"."""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestSlicerSequence(unittest.TestCase):
    def test_every_check_passes(self):
        proc = subprocess.run(["node", os.path.join(HERE, "slicer_sequence_check.js")],
                              capture_output=True,
                              text=True,
                              timeout=120)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok", "FAIL"))]
        self.assertGreaterEqual(len(lines), 14, proc.stdout + proc.stderr)
        failed = [ln for ln in lines if ln.startswith("FAIL")]
        self.assertEqual(failed, [], "\n".join(failed))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()

"""The Slicer's plate model (frontend/slicer-model.js), cutting (slicer-cut.js)
and painting (slicer-paintcore.js). Cut parts have to be closed solids that add
up to the model's volume, and paint codes have to match Snapmaker Orca's. Runs
tests/slicer_model_check.js, slicer_cut_check.js and slicer_paint_check.js in
Node and fails on any line that doesn't start with "ok".
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestSlicerModel(unittest.TestCase):
    def test_every_check_passes(self):
        for script, at_least in (("slicer_model_check.js", 30), ("slicer_cut_check.js", 20),
                                 ("slicer_paint_check.js", 20)):
            with self.subTest(script=script):
                proc = subprocess.run(["node", os.path.join(HERE, script)],
                                      capture_output=True,
                                      text=True,
                                      timeout=180)
                lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok", "FAIL"))]
                self.assertGreaterEqual(len(lines), at_least, proc.stdout + proc.stderr)
                failed = [ln for ln in lines if ln.startswith("FAIL")]
                self.assertEqual(failed, [], "\n".join(failed))
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()

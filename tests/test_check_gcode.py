"""The standalone G-code checker (tools/check-gcode.py) and the GitHub Action that runs it."""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))

import sample_files  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "check_gcode", os.path.join(ROOT, "tools", "check-gcode.py")
)
check_gcode = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_gcode)


class Checker(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def write(self, name, data):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def run_main(self, *argv, **env):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ,
                             env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_gcode.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_a_good_file_is_clear_with_its_figures(self):
        path = self.write("two.gcode", sample_files.build("two_benchies_two_colours.gcode"))
        code, out, _err = self.run_main(path, GITHUB_ACTIONS="false")
        self.assertEqual(code, 0, out)
        self.assertIn(": clear", out)
        self.assertIn("240 head changes, no prime tower", out)
        self.assertIn("T0 ", out)

    def test_a_blocked_file_fails_and_becomes_annotations_on_github(self):
        path = self.write("bad.gcode", sample_files.build("unsafe_example_purge_past_bed.gcode"))
        code, out, _err = self.run_main(path, GITHUB_ACTIONS="true")
        self.assertEqual(code, 1)
        self.assertIn(": blocked", out)
        self.assertRegex(out, r"::error file=.*bad\.gcode,line=\d+::Extrudes at ")

    def test_sliced_plates_inside_a_3mf_are_checked_one_by_one(self):
        path = os.path.join(self.folder, "plates.gcode.3mf")
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Metadata/plate_2.gcode",
                             sample_files.build("unsafe_example_purge_past_bed.gcode"))
            archive.writestr("Metadata/plate_1.gcode", sample_files.build("3dbenchy_pla.gcode"))
        code, out, _err = self.run_main(path, "--json")
        self.assertEqual(code, 1)
        reports = json.loads(out)
        self.assertEqual([r["file"].rsplit(" ", 1)[1] for r in reports], ["1", "2"])
        self.assertEqual(reports[0]["errors"], [])
        self.assertTrue(reports[1]["errors"])

    def test_strict_fails_on_a_warning(self):
        path = self.write(
            "warn.gcode",
            b"PRINT_START\nM109 S220\nG1 Z0.2\nSET_EXTRUDER_ROTATION_DISTANCE EXTRUDER=extruder DISTANCE=4.6\nG1 X10 E1\n"
        )
        self.assertEqual(self.run_main(path)[0], 0)
        self.assertEqual(self.run_main(path, "--strict")[0], 1)

    def test_patterns_reach_into_folders_and_nothing_matched_is_an_error(self):
        self.write(os.path.join("prints", "a", "one.gcode"),
                   sample_files.build("3dbenchy_pla.gcode"))
        code, out, _err = self.run_main("--patterns", os.path.join(self.folder, "**", "*.gcode"))
        self.assertEqual(code, 0, out)
        self.assertIn("one.gcode: clear", out)
        self.assertEqual(self.run_main("--patterns", os.path.join(self.folder, "*.nothing"))[0], 2)

    def test_a_file_that_cannot_be_read_says_so_and_the_rest_still_run(self):
        good = self.write("ok.gcode", sample_files.build("3dbenchy_pla.gcode"))
        broken = self.write("broken.gcode.3mf", b"not a zip")
        code, out, err = self.run_main(broken, good)
        self.assertEqual(code, 2)
        self.assertIn("could not be read", err)
        self.assertIn("ok.gcode: clear", out)

    def test_the_action_passes_patterns_through_the_environment(self):
        with open(os.path.join(ROOT, "action.yml"), encoding="utf-8") as handle:
            action = handle.read()
        self.assertIn("CHECK_PATTERNS: ${{ inputs.files }}", action)
        self.assertIn('python3 "$CHECK_SCRIPT" --patterns "$CHECK_PATTERNS"', action)
        run_block = action.split("run: |", 1)[1]
        # no input is pasted into the shell script itself
        self.assertNotIn("${{", run_block)


if __name__ == "__main__":
    unittest.main()

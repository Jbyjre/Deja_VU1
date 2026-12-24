"""Tests for backend/gcode_tools.py - the G-code reader, pre-flight check and editor."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "backend"))


import gcode_tools  # noqa: E402
import sample_files  # noqa: E402

BASIC = """; filament_type = PLA;PETG
; filament_colour = #F26A1B;#1C1C1E
; estimated printing time (normal mode) = 1h 30m 0s
PRINT_START
G90
M83
G1 X10 Y10 Z0.2 F3000
G1 X50 Y10 E200.0
T1
G1 X50 Y50 E200.0
"""


class TestMetadata(unittest.TestCase):
    def test_reads_slicer_comments(self):
        meta = gcode_tools.parse_metadata(BASIC)
        self.assertEqual(meta["filament_types"], ["PLA", "PETG"])
        self.assertEqual(meta["filament_colours"], ["#F26A1B", "#1C1C1E"])
        self.assertAlmostEqual(meta["estimated_hours"], 1.5)

    def test_duration_formats(self):
        self.assertAlmostEqual(gcode_tools._duration_to_hours("2d 1h"), 49.0)
        self.assertAlmostEqual(gcode_tools._duration_to_hours("3600"), 1.0)

    def test_thumbnail_extraction(self):
        text = sample_files.calibration_cube()
        self.assertTrue(
            gcode_tools.extract_thumbnail(text).startswith("data:image/png;base64,iVBOR"))
        self.assertIsNone(gcode_tools.extract_thumbnail(BASIC))


class TestAnalysis(unittest.TestCase):
    def test_counts_filament_per_tool_and_bounds(self):
        result = gcode_tools.analyze(BASIC)
        self.assertEqual(result["tools_used"], ["T0", "T1"])
        self.assertEqual(result["filament_mm"], {"T0": 200.0, "T1": 200.0})
        self.assertEqual(result["bounds"]["max"][:2], [50.0, 50.0])
        self.assertIn('assumes 1.75 mm filament',result['filament_grams_source'])
        self.assertIn('PLA if material is unknown',result['filament_grams_source'])
        # PETG is denser than PLA, so T1's 2 mm weighs more than T0's.
        self.assertGreater(result["filament_grams_by_tool"]["T1"],
                           result["filament_grams_by_tool"]["T0"])

    def test_relative_and_absolute_extrusion(self):
        text = "PRINT_START\nM82\nG1 X1 Y1 Z0.2\nG1 X20 E5\nG1 X40 E8\nG92 E0\nG1 X60 E1\n"
        self.assertEqual(gcode_tools.analyze(text)["filament_mm"]["T0"], 9.0)

    def test_clean_file_is_clear(self):
        result = gcode_tools.analyze(sample_files.calibration_cube())
        self.assertEqual(result["preflight"]["verdict"], "clear")
        self.assertEqual(result["layers"], 50)
        self.assertGreater(len(result["toolpath"]["segments"]), 100)

    def test_toolpath_is_capped(self):
        lines = ["PRINT_START", "G1 Z0.2"
                 ] + [f"G1 X{i % 200} Y{i % 100} E0.01" for i in range(70000)]
        result = gcode_tools.analyze("\n".join(lines))
        self.assertTrue(result["toolpath"]["downsampled"])
        self.assertEqual(len(result["toolpath"]["segments"]), gcode_tools.MAX_SEGMENTS)


class TestColourChanges(unittest.TestCase):
    HEAD = "; filament_type = PLA;PLA\nPRINT_START\nM83\nM109 S220\nG1 Z0.2\n"

    def test_head_changes_and_prime_tower_are_counted_from_the_file(self):
        text = (self.HEAD + ";TYPE:Outer wall\nT0\nG1 X20 E2\n"
                ";TYPE:Prime tower\nT1\nG1 X40 E1\n;TYPE:Outer wall\nG1 X60 E2\n"
                "T0\n;TYPE:Prime tower\nG1 X80 E1\n;TYPE:Outer wall\nG1 X90 E2\n")
        changes = gcode_tools.analyze(text)["colour_changes"]
        self.assertEqual(changes["head_changes"], 2)
        # 2 of 8 mm went into the tower
        self.assertAlmostEqual(changes["tower_share"], 25.0, delta=0.1)
        self.assertGreater(changes["tower_grams"], 0)

    def test_one_head_has_nothing_to_report(self):
        self.assertIsNone(
            gcode_tools.analyze(self.HEAD + "T0\nG1 X20 E2\nT0\nG1 X40 E2\n")["colour_changes"])

    def test_a_selection_that_prints_nothing_is_no_change_and_unretracting_is_no_plastic(self):
        text = (
            self.HEAD + "T0\nG1 X20 E2\nT1\nT0\nG1 E-1\nG1 E1\n;TYPE:Prime tower\nG1 E-1\nG1 E1\n"
        )
        self.assertIsNone(gcode_tools.analyze(text)["colour_changes"])

    def test_two_heads_without_a_tower_say_so(self):
        changes = gcode_tools.analyze(
            sample_files.build("two_benchies_two_colours.gcode").decode())["colour_changes"]
        self.assertEqual((changes["head_changes"], changes["tower_grams"], changes["tower_share"]),
                         (240, 0, 0.0))


class TestPreflight(unittest.TestCase):
    def codes(self, text):
        pre = gcode_tools.preflight(text)
        return (
            {f["code"] for f in pre["errors"]},
            {f["code"] for f in pre["warnings"]},
            pre["verdict"],
        )

    def test_out_of_bounds_extrusion_blocks(self):
        errors, _, verdict = self.codes(sample_files.unsafe_example())
        self.assertIn("out_of_bounds", errors)
        self.assertEqual(verdict, "blocked")

    def test_below_bed_blocks(self):
        errors, _, _ = self.codes("PRINT_START\nG1 X10 Y10 Z-0.3\nG1 X20 E1\n")
        self.assertIn("below_bed", errors)

    def test_unknown_toolhead_and_hot_nozzle_block(self):
        errors, _, _ = self.codes("PRINT_START\nT5\nM104 S320\nG1 X10 Y10 Z0.2 E1\n")
        self.assertIn("unknown_tool", errors)
        self.assertIn("nozzle_too_hot", errors)

    def test_add_on_toolheads_say_how_to_fix_them(self):
        # multiACE numbers its extra slots T4-T15 (T = unit * 4 + slot) and
        # its post-processor rewrites them before printing - a raw one is
        # still refused, but the message says what to run.
        pre = gcode_tools.preflight("PRINT_START\nT6\nG1 X10 Y10 Z0.2 E1\n")
        msg = next(f["message"] for f in pre["errors"] if f["code"] == "unknown_tool")
        self.assertIn("post-processor", msg)
        self.assertNotIn("post-processor", next(f["message"] for f in gcode_tools.preflight(
            "PRINT_START\nT42\nG1 X10 Y10 Z0.2 E1\n")["errors"] if f["code"] == "unknown_tool"))
        # After multiACE's rewrite the file only asks for T0-T3 plus its swap macro.
        errors, _, _ = self.codes(
            "PRINT_START\nT2\nACE_SWAP_HEAD HEAD=2 ACE=1\nG1 X10 Y10 Z0.2 E1\n")
        self.assertNotIn("unknown_tool", errors)

    def test_no_extrusion_blocks(self):
        errors, _, _ = self.codes("PRINT_START\nG1 X10 Y10\n")
        self.assertIn("no_extrusion", errors)

    def test_warnings(self):
        text = "G1 X10 Y10 Z0.2\nG1 X20 E1\n"          # no homing, no heat, no PRINT_START
        _, warnings, verdict = self.codes(text)
        self.assertEqual(verdict, "check")
        self.assertTrue({"move_before_home", "cold_extrusion", "no_print_start"} <= warnings)

    def test_travel_below_printed_part_is_a_collision_risk(self):
        text = "PRINT_START\nM83\nG1 X10 Y10 Z0.2\n" + "".join(
            f"G1 Z{z:.1f}\nG1 X30 E1\nG1 X10 E1\n" for z in (0.4, 0.6, 0.8, 1.0, 1.2)) + \
            "G1 Z0.3\nG0 X80 Y80\n"
        _, warnings, _ = self.codes(text)
        self.assertIn("low_travel", warnings)

    def test_repeats_are_counted_not_listed(self):
        text = "PRINT_START\nM83\nG1 Z0.2\n" + "\n".join(f"G1 X{300 + i} Y10 E1" for i in range(9))
        pre = gcode_tools.preflight(text)
        oob = [e for e in pre["errors"] if e["code"] == "out_of_bounds"]
        self.assertEqual(len(oob), 5)
        self.assertEqual(oob[0]["more_like_this"], 4)


class TestEdits(unittest.TestCase):
    TEXT = "M104 S210 ; nozzle\nG1 X10 F3000\nG1 X20\n"

    def test_set_value_keeps_the_comment(self):
        out = gcode_tools.apply_edit(self.TEXT,
                                     {"kind": "set_value", "line": 1, "param": "S", "value": 215})
        self.assertEqual(out.splitlines()[0], "M104 S215 ; nozzle")

    def test_set_value_never_touches_the_command_word(self):
        with self.assertRaises(ValueError):
            gcode_tools.apply_edit("M104 S210",
                                   {"kind": "set_value", "line": 1, "param": "M", "value": 1})

    def test_set_value_is_validated(self):
        for edit in ({"kind": "set_value", "line": 1, "param": "S", "value": 400},
                     {"kind": "set_value", "line": 2, "param": "F", "value": 0},
                     {"kind": "set_value", "line": 3, "param": "Y", "value": 5},
                     {"kind": "set_value", "line": 9, "param": "S", "value": 5}):
            with self.assertRaises(ValueError):
                gcode_tools.apply_edit(self.TEXT, edit)

    def test_comment_out(self):
        out = gcode_tools.apply_edit(self.TEXT, {"kind": "comment_out", "line": 2})
        self.assertTrue(out.splitlines()[1].startswith("; G1 X10 F3000"))
        with self.assertRaises(ValueError):
            gcode_tools.apply_edit(out, {"kind": "comment_out", "line": 2})

    def test_insert_validates_the_command(self):
        out = gcode_tools.apply_edit(self.TEXT,
                                     {"kind": "insert", "after_line": 1, "command": "M106 S128"})
        self.assertTrue(out.splitlines()[1].startswith("M106 S128"))
        ok = gcode_tools.apply_edit(self.TEXT, {"kind": "insert", "after_line": 1,
                                                "command": "SET_PRINT_STATS_INFO CURRENT_LAYER=2"})
        self.assertIn("SET_PRINT_STATS_INFO", ok)
        for bad in ("M112", "hello world", "T7", "M104 S999", "G1 X1\nG1 X2", "FIRMWARE_RESTART"):
            with self.assertRaises(ValueError):
                gcode_tools.apply_edit(self.TEXT,
                                       {"kind": "insert", "after_line": 1, "command": bad})

    def test_view_and_search(self):
        view = gcode_tools.view_lines(self.TEXT, 1, 1)
        self.assertEqual(view["lines"], [{"n": 2, "text": "G1 X10 F3000"}])
        self.assertEqual(gcode_tools.view_lines(self.TEXT, query="g1")["matches"], 2)


if __name__ == "__main__":
    unittest.main()


class TestReadLikeKlipper(unittest.TestCase):
    """
    The pre-flight check reads each line the way Klipper will
    (klippy/gcode.py's tokeniser, virtual_sdcard's "\\n"-only line split,
    gcode_move's relative-E rule, the U1's gcode_arcs.py). Every file here
    carries a move Klipper would run outside the bed; each one used to be
    passed as safe, or read differently from how the printer reads it.
    """
    START = "G28\nM104 S210\nG90\nM83\n"

    def errors(self, body):
        found = gcode_tools.analyze(self.START + body + "\nG1 X100 Y100 Z0.3 E1\n",
                                    want_toolpath=False)
        return {e["code"] for e in found["preflight"]["errors"]}

    def test_words_run_together(self):
        self.assertIn("out_of_bounds", self.errors("G1X300Y100Z0.3E5"))

    def test_lowercase(self):
        self.assertIn("out_of_bounds", self.errors("g1 x300 y100 z0.3 e5"))

    def test_line_numbers_and_checksums(self):
        self.assertIn("out_of_bounds", self.errors("N120 G1 X300 Y100 Z0.3 E5*71"))

    def test_relative_moves_make_extrusion_relative_too(self):
        # M82 (absolute E) but G91: Klipper extrudes E5 here; this used to
        # be read as E going back from 1 to 5 - absolute - i.e. a retraction.
        found = gcode_tools.analyze(
            "G28\nM104 S210\nM82\nG90\nG1 X100 Y100 Z0.3 E10\nG91\nG1 X200 E5\n",
            want_toolpath=False)
        self.assertIn("out_of_bounds", {e["code"] for e in found["preflight"]["errors"]})

    def test_an_arc_that_bulges_past_the_bed(self):
        # Both ends are on the bed; the half-circle between them is not.
        # Centre (250, 130), radius 30: counter-clockwise (G3) from below the
        # centre to above it sweeps out to X280; clockwise (G2) stays at X220.
        self.assertIn("out_of_bounds", self.errors("G1 X250 Y100 Z0.3\nG3 X250 Y160 I0 J30 E4"))
        self.assertNotIn("out_of_bounds", self.errors("G1 X250 Y100 Z0.3\nG2 X250 Y160 I0 J30 E4"))

    def test_arcs_the_u1_refuses(self):
        self.assertIn("arc_radius", self.errors("G2 X110 Y110 R10 E1"))
        self.assertIn("arc_no_centre", self.errors("G2 X110 Y110 E1"))
        self.assertIn("arc_relative", self.errors("G91\nG2 X10 Y10 I5 J0 E1\nG90"))

    def test_a_line_break_klipper_doesnt_split_on(self):
        self.assertIn("line_break", self.errors("G1 X100 Y100 E1\rG1 X300 Y100 E5"))
        self.assertIn("line_break", self.errors("G1 X100 Y100 E1 G1 X300 E5"))

    def test_crlf_files_are_fine(self):
        text = (self.START + "G1 X100 Y100 Z0.3 E1\nG1 X120 Y100 E1\n").replace("\n", "\r\n")
        self.assertEqual(gcode_tools.analyze(text, want_toolpath=False)["preflight"]["errors"], [])

    def test_numbers_klipper_cant_read_stop_the_print(self):
        self.assertIn("unreadable_move", self.errors("G1 X10) Y100 E1"))
        self.assertIn("unreadable_move", self.errors("G1 X1.2.3 E1"))

    def test_mid_print_stops_and_heat_limits(self):
        self.assertIn("forbidden", self.errors("M112"))
        self.assertIn("forbidden", self.errors("FIRMWARE_RESTART"))
        self.assertIn("nozzle_too_hot",
                      self.errors("SET_HEATER_TEMPERATURE HEATER=extruder1 TARGET=350"))
        self.assertIn("bed_too_hot", self.errors("M190 S140"))
        def warned(line):
            found = gcode_tools.analyze(self.START + line + "\n", want_toolpath=False)
            return {w["code"] for w in found["preflight"]["warnings"]}
        # above Snapmaker's rating for the U1's bed
        self.assertIn("bed_over_u1", warned("M140 S110"))
        self.assertNotIn("bed_over_u1", warned("M140 S100"))

    def test_hostile_input_never_crashes(self):
        cases = ["", "\n" * 5000, ";" * 100000, "\x00\x01\x02" * 1000, "G1 " + "X" * 50000,
                 "G1 X" + "9" * 400 + " E1", "G1 X1e999 E1", "G1 Xnan Ynan E1", "G1 X-inf E1",
                 "G2 X0 Y0 I0.000001 J0 E1", "G3 X1 Y1 I1e308 J1e308 E1", "T" + "9" * 50,
                 "M104 S" + "1" * 400, "G92 E" + "9" * 400, "﻿G28\nG1 X1 E1", "N N N G1",
                 "*/*/*", "G" * 10000]
        for body in cases:
            with self.subTest(body=body[:30]):
                result = gcode_tools.analyze(body, want_toolpath=True)
                self.assertIn(result["preflight"]["verdict"], ("blocked", "check", "clear"))

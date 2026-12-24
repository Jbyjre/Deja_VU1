"""
Calibration prints (backend/calibration.py and the places that use it): the five tests' numbers worked out from Klipper's documented forms, the
tuning command placed before a sliced file's first layer, the towers as closed solids, the result worked out from a reading, the slice request's
calibration part checked, the profile's pressure advance and printer-setting allowlist, the printer's command names, the routes, and a slice job
run by a stand-in engine that must refuse to save a file without its tuning command.

Nothing here needs a printer, the real engine or a browser.
"""

import os
import struct
import sys
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import calibration  # noqa: E402
import file_library  # noqa: E402
import printer_extras  # noqa: E402
import slicer_bridge  # noqa: E402
import slicer_profiles  # noqa: E402

from test_api import APITestCase  # noqa: E402
from test_slicer_bridge import SlicerBridgeTest  # noqa: E402


class TestTheTests(unittest.TestCase):
    def test_every_test_is_described_in_full(self):
        self.assertEqual(sorted(calibration.ORDER), sorted(calibration.TESTS))
        for test_id, spec in calibration.TESTS.items():
            for key in ("title", "what", "needs", "model", "saves", "params", "look_for"):
                self.assertIn(key, spec, test_id)
            self.assertIn("TUNING_TOWER", spec["needs"])
            for p in spec["params"]:
                self.assertLessEqual(p["min"], p["max"])

    def test_needs_name_only_commands_the_printers_help_lists(self):
        # Klipper's gcode/help lists only commands registered with a description; M104, M221, G10 and G11 never appear in it
        for spec in calibration.TESTS.values():
            for name in spec["needs"]:
                self.assertNotIn(name, ("M104", "M221", "G10", "G11"))

    def test_defaults_complete_a_test_and_the_temperature_must_be_given(self):
        p = calibration.normalise("pressure_advance", {})
        self.assertEqual((p["start"], p["factor"]), (0, 0.005))
        with self.assertRaisesRegex(ValueError, "Give the top temperature"):
            calibration.normalise("temperature", {})
        self.assertEqual(calibration.normalise("temperature", {"start": 230})["bands"], 7)

    def test_values_outside_their_range_are_refused_in_words(self):
        with self.assertRaisesRegex(ValueError, "must be between"):
            calibration.normalise("temperature", {"start": 900})
        with self.assertRaisesRegex(ValueError, "needs a number"):
            calibration.normalise("temperature", {"start": "hot"})
        with self.assertRaisesRegex(ValueError, "whole number"):
            calibration.normalise("temperature", {"start": 230.5})
        with self.assertRaisesRegex(ValueError, "below the lowest"):
            calibration.normalise("temperature", {"start": 180, "step": 10, "bands": 12})
        with self.assertRaisesRegex(ValueError, "does not exist"):
            calibration.normalise("nonsense", {})
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                calibration.normalise("pressure_advance", {"start": bad})

    def test_bands_count_down_from_the_start_and_fill_the_height(self):
        rows = calibration.bands("temperature",
                                 {"start": 230, "step": 5, "bands": 3, "band_height": 8})
        self.assertEqual([r["value"] for r in rows], [230, 225, 220])
        self.assertEqual([(r["from"], r["to"]) for r in rows], [(0, 8), (8, 16), (16, 24)])
        self.assertEqual(calibration.plan("temperature", {"start": 230, "bands": 3})["height"], 24)

    def test_the_command_lines_are_klippers_forms(self):
        self.assertEqual(
            calibration.tower_command("temperature", {"start": 230, "step": 5, "band_height": 8}),
            "TUNING_TOWER COMMAND=M104 PARAMETER=S START=230 STEP_DELTA=-5 STEP_HEIGHT=8")
        self.assertEqual(
            calibration.tower_command("flow", {}),
            "TUNING_TOWER COMMAND=M221 PARAMETER=S START=106 STEP_DELTA=-2 STEP_HEIGHT=8")
        self.assertEqual(
            calibration.tower_command("pressure_advance", {}),
            "TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START=0 FACTOR=0.005")
        self.assertTrue(
            calibration.tower_command("retraction", {}).startswith(
                "TUNING_TOWER COMMAND=SET_RETRACTION PARAMETER=RETRACT_LENGTH START=0 FACTOR="))
        self.assertTrue(
            calibration.tower_command(
                "ringing",
                {}).startswith("TUNING_TOWER COMMAND=SET_VELOCITY_LIMIT PARAMETER=ACCEL START="))

    def test_pressure_advance_sets_the_speed_limits_klipper_documents_first(self):
        block = calibration.lines("pressure_advance", {})
        self.assertEqual(block["required"][0],
                         "SET_VELOCITY_LIMIT SQUARE_CORNER_VELOCITY=1 ACCEL=500")
        self.assertEqual(block["optional"], [])

    def test_ringing_asks_before_using_commands_a_printer_may_lack(self):
        block = calibration.lines("ringing", {})
        self.assertIn("SET_PRESSURE_ADVANCE ADVANCE=0", block["required"])
        self.assertEqual([c for c, _ in block["optional"]],
                         ["SET_INPUT_SHAPER", "SET_VELOCITY_LIMIT"])

    def test_the_slice_hints_stay_inside_what_the_slicer_accepts(self):
        for test_id in calibration.TESTS:
            params = {"start": 230} if test_id == "temperature" else {}
            hints = calibration.slice_hints(test_id, calibration.normalise(test_id, params))
            # raises when a number is out of range
            slicer_profiles.material_options(dict(hints["filament"]))
            slicer_profiles.machine_options(dict(hints["machine"]))
            import process_settings
            for key in hints["process"]:
                self.assertIn(key, process_settings.OPTIONS, key)

    def test_a_printer_that_lists_the_command_is_ok_and_an_unasked_one_claims_nothing(self):
        self.assertEqual(calibration.check_commands("pressure_advance", None)["state"], "unknown")
        needs = calibration.TESTS["pressure_advance"]["needs"]
        self.assertEqual(
            calibration.check_commands("pressure_advance", [n.lower() for n in needs])["state"],
            "ok")
        miss = calibration.check_commands("pressure_advance",
                                          ["G28", "SET_PRESSURE_ADVANCE", "SET_VELOCITY_LIMIT"])
        self.assertEqual((miss["state"], miss["missing"]), ("missing", ["TUNING_TOWER"]))


class TestResults(unittest.TestCase):
    def test_a_temperature_band_gives_its_temperature(self):
        r = calibration.result("temperature", {"start": 230, "step": 5}, {"band": 3})
        self.assertEqual((r["value"], r["save"]), (220, {"nozzle_temperature": 220}))

    def test_flow_scales_the_present_ratio(self):
        # 106, 104, 102, 100 %
        r = calibration.result("flow", {}, {"band": 4}, current=0.98)
        self.assertAlmostEqual(r["save"]["filament_flow_ratio"], 0.98)
        r = calibration.result("flow", {}, {"band": 1}, current=0.98)
        self.assertAlmostEqual(r["save"]["filament_flow_ratio"], 1.0388)
        with self.assertRaisesRegex(ValueError, "present flow ratio"):
            calibration.result("flow", {}, {"band": 1})

    def test_height_tests_are_start_plus_height_times_factor(self):
        r = calibration.result("pressure_advance", {}, {"height": 12.9})
        self.assertEqual(r["save"], {"pressure_advance": 0.0645})
        r = calibration.result("retraction", {"start": 0, "factor": 0.05}, {"height": 10})
        self.assertEqual(r["save"], {"filament_retraction_length": 0.5})

    def test_ringing_is_speed_times_waves_over_distance_and_saves_nothing(self):
        r = calibration.result("ringing", {}, {"speed": 100, "waves": 6, "distance": 12.14})
        self.assertAlmostEqual(r["value"], 49.4)
        self.assertIsNone(r["save"])

    def test_readings_outside_the_tower_are_refused(self):
        with self.assertRaisesRegex(ValueError, "band number"):
            calibration.result("temperature", {"start": 230, "bands": 3}, {"band": 9})
        with self.assertRaisesRegex(ValueError, "Give the height"):
            calibration.result("pressure_advance", {}, {})
        with self.assertRaisesRegex(ValueError, "height must be between"):
            calibration.result("pressure_advance", {}, {"height": 500})
        with self.assertRaisesRegex(ValueError, "Give the outer wall speed"):
            calibration.result("ringing", {}, {"waves": 3, "distance": 10})

    def test_a_saved_number_the_profile_accepts(self):
        for test_id, params, reading in (
            ("temperature", {"start": 230}, {"band": 2}),
            ("pressure_advance", {}, {"height": 20}),
            ("retraction", {}, {"height": 20}),
        ):
            saved = calibration.result(test_id, params, reading)["save"]
            self.assertTrue(slicer_profiles.material_options(dict(saved)))


class TestTheSliceRequest(unittest.TestCase):
    def test_an_ordinary_slice_has_no_calibration(self):
        self.assertIsNone(calibration.spec_from(None))
        self.assertIsNone(calibration.spec_from({}))

    def test_the_part_is_checked_and_the_command_names_cleaned(self):
        spec = calibration.spec_from({
            "test": "pressure_advance", "params": {},
            "known": ["tuning_tower", "G28", "bad name!", "TUNING_TOWER"]
        })
        self.assertEqual(spec["known"], ["G28", "TUNING_TOWER"])
        self.assertIsNone(
            calibration.spec_from({"test": "pressure_advance", "known": None})["known"])
        for bad in ("text", ["x"], {"test": "nonsense"}, {"test": "temperature"},
                    {"test": "pressure_advance", "known": "x"}):
            with self.assertRaises(ValueError):
                calibration.spec_from(bad)


class TestPlacingTheLines(unittest.TestCase):
    FILE = "; header\nG28\n;LAYER_CHANGE\n;Z:0.3\nG1 X1 Y1 E1\n;LAYER_CHANGE\n;Z:0.6\n"

    def test_the_lines_go_before_the_first_layer_only(self):
        text, report = calibration.apply_to_gcode(
            self.FILE, "pressure_advance", {}, known=["TUNING_TOWER"]
        )
        lines = text.splitlines()
        first = lines.index(";LAYER_CHANGE")
        self.assertEqual(lines.count(";LAYER_CHANGE"), 2)
        self.assertEqual(
            lines.count(
                "TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START=0 FACTOR=0.005"),
            1)
        self.assertLess(
            lines.index(
                "TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START=0 FACTOR=0.005"),
            first)
        self.assertGreater(lines.index("G28"), -1)
        self.assertLess(lines.index("G28"),
                        lines.index("SET_VELOCITY_LIMIT SQUARE_CORNER_VELOCITY=1 ACCEL=500"))
        self.assertEqual(report["skipped"], [])

    def test_a_marker_inside_a_comment_is_not_a_layer(self):
        text, _ = calibration.apply_to_gcode("; see ;LAYER_CHANGE below\nG28\n;LAYER_CHANGE\n",
                                             "pressure_advance", {})
        self.assertLess(text.index("TUNING_TOWER"), text.rindex(";LAYER_CHANGE"))
        self.assertGreater(text.index("TUNING_TOWER"), text.index("G28"))

    def test_no_marker_means_no_file(self):
        with self.assertRaisesRegex(ValueError, "no layer markers"):
            calibration.apply_to_gcode("G28\nG1 X1\n", "pressure_advance", {})
        with self.assertRaisesRegex(ValueError, "no layer markers"):
            calibration.apply_to_gcode("G28 ; x;LAYER_CHANGE\n", "pressure_advance", {})

    def test_line_endings_are_kept(self):
        text, _ = calibration.apply_to_gcode(
            self.FILE.replace("\n", "\r\n"), "pressure_advance", {}
        )
        self.assertNotIn("\n", text.replace("\r\n", ""))

    def test_an_optional_line_needs_the_printer_to_list_its_command(self):
        listed, report = calibration.apply_to_gcode(
            self.FILE,
            "ringing", {},
            known=["TUNING_TOWER", "SET_INPUT_SHAPER", "SET_VELOCITY_LIMIT"])
        self.assertIn("SET_INPUT_SHAPER SHAPER_FREQ_X=0 SHAPER_FREQ_Y=0", listed)
        self.assertEqual(report["skipped"], [])
        left_out, report = calibration.apply_to_gcode(
            self.FILE, "ringing", {}, known=["TUNING_TOWER"]
        )
        self.assertNotIn("SET_INPUT_SHAPER", left_out.replace("; ", ""))
        self.assertEqual([s["command"] for s in report["skipped"]],
                         ["SET_INPUT_SHAPER", "SET_VELOCITY_LIMIT"])
        unasked, report = calibration.apply_to_gcode(self.FILE, "ringing", {}, known=None)
        self.assertEqual(len(report["skipped"]), 2)
        self.assertIn("not available", report["skipped"][0]["why"])
        self.assertIn("TUNING_TOWER", unasked)


class TestTheTowers(unittest.TestCase):
    def triangles(self, stl):
        n = struct.unpack("<I", stl[80:84])[0]
        self.assertEqual(len(stl), 84 + 50 * n)
        out = []
        for i in range(n):
            floats = struct.unpack("<12f", stl[84 + 50 * i:84 + 50 * i + 48])
            out.append((floats[3:6], floats[6:9], floats[9:12]))
        return out

    def test_every_tower_is_a_closed_outward_solid_on_the_plate(self):
        for test_id in calibration.TESTS:
            params = {"start": 230} if test_id == "temperature" else {}
            tris = self.triangles(calibration.model_stl(test_id, params))
            edges = {}
            volume = 0.0
            for a, b, c in tris:
                for p, q in ((a, b), (b, c), (c, a)):
                    key = (tuple(round(v, 4) for v in p), tuple(round(v, 4) for v in q))
                    edges[key] = edges.get(key, 0) + 1
                volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] *
                           (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
            for (p, q), count in edges.items():
                self.assertEqual(count, edges.get((q, p), 0), f"{test_id}: an edge has no partner")
            self.assertGreater(volume, 100, test_id)
            xs, ys, zs = zip(*[v for t in tris for v in t])
            self.assertAlmostEqual(min(zs), 0, places=3, msg=test_id)
            self.assertLessEqual(max(xs) - min(xs), 270)
            self.assertLessEqual(max(ys) - min(ys), 270)
            self.assertAlmostEqual(max(zs) - min(zs),
                                   calibration.plan(test_id, params)["height"],
                                   delta=1.0,
                                   msg=test_id)

    def test_the_same_values_make_the_same_file(self):
        self.assertEqual(calibration.model_stl("pressure_advance", {}),
                         calibration.model_stl("pressure_advance", {}))
        self.assertNotEqual(calibration.model_stl("pressure_advance", {}),
                            calibration.model_stl("pressure_advance", {"height": 30}))
        self.assertTrue(
            calibration.model_name("pressure_advance",
                                   {}).startswith("calibration-pressure-advance-"))

    def test_the_catalog_is_what_the_panel_draws(self):
        rows = calibration.catalog()
        self.assertEqual([r["id"] for r in rows], list(calibration.ORDER))
        for row in rows:
            self.assertTrue(row["params"] and row["title"] and row["what"])


class TestTheProfile(unittest.TestCase):
    def test_pressure_advance_turns_the_engines_switch_on_or_off(self):
        on = slicer_profiles.material_options({"pressure_advance": 0.04})
        self.assertEqual((on["pressure_advance"], on["enable_pressure_advance"]), (["0.04"], ["1"]))
        off = slicer_profiles.material_options({"pressure_advance": 0})
        self.assertEqual(off["enable_pressure_advance"], ["0"])
        with self.assertRaises(ValueError):
            slicer_profiles.material_options({"pressure_advance": 3})
        self.assertNotIn("enable_pressure_advance",
                         slicer_profiles.material_options({"nozzle_temperature": 220}))

    def test_only_listed_printer_settings_pass_and_they_must_be_true_or_false(self):
        self.assertEqual(slicer_profiles.machine_options({"use_firmware_retraction": True}),
                         {"use_firmware_retraction": "1"})
        self.assertEqual(slicer_profiles.machine_options(None), {})
        for bad in ({"gcode_flavor": "x"}, {"use_firmware_retraction": "yes"}, ["x"]):
            with self.assertRaises(ValueError):
                slicer_profiles.machine_options(bad)

    def test_clearance_numbers_pass_as_finite_millimetres_in_range_and_never_as_switches(self):
        got = slicer_profiles.machine_options({
            "extruder_clearance_radius": 35, "extruder_clearance_height_to_lid": "120.5",
            "extruder_clearance_height_to_rod": 0
        })
        self.assertEqual(
            got, {
                "extruder_clearance_radius": "35", "extruder_clearance_height_to_lid": "120.5",
                "extruder_clearance_height_to_rod": "0"
            })
        for bad in (True, None, "", "tall", float("nan"), float("inf"), -1, 400.5, [30]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                slicer_profiles.machine_options({"extruder_clearance_radius": bad})
        with self.assertRaises(ValueError):
            # a switch still has to be true or false
            slicer_profiles.machine_options({"use_firmware_retraction": 1})
        self.assertEqual(slicer_profiles.machine_options({"extruder_clearance_radius": 400}),
                         {"extruder_clearance_radius": "400"})

    def test_clearance_numbers_are_read_as_millimetres_and_only_when_stated(self):
        got = slicer_profiles.clearance_of({
            "extruder_clearance_radius": ["65"], "extruder_clearance_height_to_lid": "140",
            "printable_height": 270, "other": 1
        })
        self.assertEqual(
            got, {
                "extruder_clearance_radius": 65.0, "extruder_clearance_height_to_lid": 140.0,
                "printable_height": 270.0
            })
        self.assertEqual(slicer_profiles.clearance_of(None), {})
        self.assertEqual(slicer_profiles.clearance_of({"extruder_clearance_radius": "nan"}), {})
        self.assertEqual(slicer_profiles.clearance_of({"extruder_clearance_radius": "x"}), {})

    def test_the_limits_the_browser_reads_include_the_new_numbers(self):
        self.assertIn("pressure_advance", slicer_profiles.FILAMENT_NUMBERS)
        self.assertIn("filament_retraction_length", slicer_profiles.FILAMENT_NUMBERS)


class TestThePrintersCommandNames(unittest.TestCase):
    REPLY = {
        "TUNING_TOWER": "Tool to adjust a parameter at each Z height", "SET_RETRACTION": "x",
        "g28": "x"
    }

    def test_names_are_listed_in_full_not_cut_at_the_console_cap(self):
        many = {f"CMD_{i:04d}": "x" for i in range(900)}
        many["ZZ_LAST"] = "x"
        self.assertIn("ZZ_LAST", printer_extras.help_names(many))
        self.assertLessEqual(len(printer_extras.help_from(many)), 400)

    def test_an_unreadable_reply_gives_none_and_names_come_back_upper_case(self):
        self.assertEqual(printer_extras.help_names(None), [])
        self.assertEqual(printer_extras.help_names(self.REPLY),
                         ["G28", "SET_RETRACTION", "TUNING_TOWER"])

    def test_the_demo_printer_lists_the_tower_command_and_not_every_command(self):
        names = printer_extras.demo_help([])["names"]
        self.assertIn("TUNING_TOWER", names)
        self.assertNotIn("SET_RETRACTION", names)


class TestTheRoutes(APITestCase):
    def test_the_list_of_tests(self):
        status, body = self.get("/api/slicer/calibration")
        self.assertEqual(status, 200)
        self.assertEqual([t["id"] for t in body["tests"]], list(calibration.ORDER))

    def test_plan_model_and_result(self):
        status, plan = self.post(
            "/api/slicer/calibration/plan", {
                "test": "pressure_advance", "params": {},
                "known": ["TUNING_TOWER", "SET_PRESSURE_ADVANCE", "SET_VELOCITY_LIMIT"]
            })
        self.assertEqual(status, 200)
        self.assertEqual(plan["printer"]["state"], "ok")
        self.assertIn("TUNING_TOWER", plan["command"])
        status, body = self.post("/api/slicer/calibration/plan",
                                 {"test": "temperature", "params": {}})
        self.assertEqual((status, body["error"]), (400, "Give the top temperature"))
        status, made = self.post("/api/slicer/calibration/model",
                                 {"test": "pressure_advance", "params": {}, "nozzle": 0.4})
        self.assertEqual(status, 200)
        self.assertTrue(file_library.describe(made["file"]))
        self.assertEqual(file_library.describe(made["file"])["origin"], "calibration")
        status, res = self.post(
            "/api/slicer/calibration/result",
            {"test": "pressure_advance", "params": {}, "reading": {"height": 12.9}})
        self.assertEqual((status, res["save"]), (200, {"pressure_advance": 0.0645}))
        status, _ = self.post("/api/slicer/calibration/nonsense", {})
        self.assertIn(status, (400, 404))
        file_library.delete(made["file"])


class TestASliceWithATuningTower(SlicerBridgeTest):
    GCODE = "; fake\nG28\n;LAYER_CHANGE\n;Z:0.3\nG1 X1 Y1 E1\n;LAYER_CHANGE\n;Z:0.6\nG1 X2 Y2 E1\n"

    def spec(self, known=("TUNING_TOWER",)):
        return calibration.spec_from({
            "test": "pressure_advance", "params": {}, "known": list(known)
        })

    def test_the_saved_file_carries_the_command_and_the_report_says_so(self):
        self.configure()
        slicer_bridge.check()
        os.environ["FAKE_ORCA_GCODE"] = self.GCODE
        report = slicer_bridge.slice_model("spur_gear_24t.stl", calibration_spec=self.spec())
        self.assertEqual(report["calibration"]["test"], "pressure_advance")
        name = report["files"][0]["name"]
        text = file_library.read_text(name)
        self.assertLess(text.index("TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE"),
                        text.index(";LAYER_CHANGE"))

    def test_a_file_without_layer_markers_is_never_saved(self):
        self.configure()
        slicer_bridge.check()
        os.environ["FAKE_ORCA_GCODE"] = "G28\nG1 X1 Y1 E1\nG1 X2 Y2 E1\n"
        before = self.library_names()
        with self.assertRaises(slicer_bridge.SliceFailed):
            slicer_bridge.slice_model("spur_gear_24t.stl", calibration_spec=self.spec())
        self.assertEqual(self.library_names(), before)

    def test_an_ordinary_slice_is_left_alone(self):
        self.configure()
        slicer_bridge.check()
        os.environ["FAKE_ORCA_GCODE"] = self.GCODE
        report = slicer_bridge.slice_model("spur_gear_24t.stl")
        self.assertNotIn("calibration", report)
        name = report["files"][0]["name"]
        self.assertNotIn("TUNING_TOWER", file_library.read_text(name))


if __name__ == "__main__":
    unittest.main()

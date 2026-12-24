"""
How the calibration helpers read what a printer says: heater tuning replies, a vibration run, the shaper now in use, the
printer's configuration and the card's reading. The sample lines are the shapes the printer's published software prints; nothing here ran on a real U1.
    python3 -m unittest tests.test_calibrate_read
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))

import calibrate_read as cr  # noqa: E402

PID_REPLY = [
    "// PID parameters: pid_Kp=22.865 pid_Ki=1.292 pid_Kd=101.178\n"
    "// The SAVE_CONFIG command will update the printer config file"
]
SHAPER_REPLY = [
    "// Fitted shaper 'zv' frequency = 55.8 Hz (vibrations = 4.2%, smoothing ~= 0.062)",
    "// Fitted shaper 'mzv' frequency = 53.4 Hz (vibrations = 1.7%, smoothing ~= 0.121)",
    "// Recommended shaper_type_x = mzv, shaper_freq_x = 53.4 Hz",
    "// Selected shaper_type_x = mzv, shaper_freq_x = 53.4 Hz",
    "// Fitted shaper 'mzv' frequency = 80.0 Hz (vibrations = 0.9%, smoothing ~= 0.050)",
    "// Recommended shaper_type_y = mzv, shaper_freq_y = 80.0 Hz",
    "// Input shaper y frequency out of range, using default: 47.5 Hz",
    "// Selected shaper_type_y = mzv, shaper_freq_y = 47.5 Hz",
]


class TestReadingWhatThePrinterSays(unittest.TestCase):
    def test_pid_numbers_are_read_from_the_last_pid_line(self):
        self.assertEqual(cr.parse_pid(PID_REPLY), {"kp": 22.865, "ki": 1.292, "kd": 101.178})
        two = PID_REPLY + ["// PID parameters: pid_Kp=1.5 pid_Ki=0.5 pid_Kd=3"]
        self.assertEqual(cr.parse_pid(two), {"kp": 1.5, "ki": 0.5, "kd": 3.0})

    def test_no_pid_line_is_none_never_zero(self):
        self.assertIsNone(cr.parse_pid(["// Starting PID calibration", "ok"]))
        self.assertIsNone(cr.parse_pid([]))
        self.assertIsNone(cr.parse_pid(None))

    def test_the_printers_error_lines_are_found_in_order(self):
        said = ["// fine", "!! Heater extruder not heating at expected rate", "!! Second one"]
        self.assertEqual(cr.errors_in(said),
                         ["Heater extruder not heating at expected rate", "Second one"])
        self.assertEqual(cr.errors_in(["// nothing wrong"]), [])

    def test_a_vibration_run_gives_each_axis_its_fits_and_its_pick(self):
        axes = cr.parse_shaper(SHAPER_REPLY)
        self.assertEqual(sorted(axes), ["x", "y"])
        x = axes["x"]
        self.assertEqual(x["recommended"], {"type": "mzv", "freq": 53.4})
        self.assertEqual(x["selected"], {"type": "mzv", "freq": 53.4})
        self.assertEqual([f["type"] for f in x["fits"]], ["zv", "mzv"])
        self.assertFalse(x["default_used"])
        self.assertEqual(x["fit_for_selected"]["vibrations"], 1.7)

    def test_a_default_the_printer_swapped_in_is_said_and_carries_no_fit(self):
        y = cr.parse_shaper(SHAPER_REPLY)["y"]
        self.assertTrue(y["default_used"])
        self.assertEqual(y["recommended"], {"type": "mzv", "freq": 80.0})
        self.assertEqual(y["selected"], {"type": "mzv", "freq": 47.5})
        # the fit was for 80 Hz, not the default in use
        self.assertIsNone(y["fit_for_selected"])

    def test_nothing_said_is_no_axes(self):
        self.assertEqual(cr.parse_shaper(["// ok"]), {})

    def test_the_shaper_in_use_comes_from_the_bare_command(self):
        said = [
            "// shaper_type_x:mzv shaper_freq_x:54.000 damping_ratio_x:0.100000\n"
            "// shaper_type_y:ei shaper_freq_y:47.500 damping_ratio_y:0.100000"
        ]
        now = cr.parse_shaper_state(said)
        self.assertEqual(now["x"], {"type": "mzv", "freq": 54.0, "damping": 0.1})
        self.assertEqual(now["y"]["type"], "ei")
        self.assertIsNone(cr.parse_shaper_state(["// nothing"]))


class TestTheConfiguration(unittest.TestCase):
    SETTINGS = {
        "extruder": {
            "max_temp": 300.0,
            "min_temp": 0.0,
            "control": "pid",
            "ignore_pid_json": False,
            "allow_pid_calibrate": True,
        },
        "extruder1": {"max_temp": 300.0, "control": "pid", "ignore_pid_json": True},
        "heater_bed": {"max_temp": 120.0, "control": "watermark"},
        "resonance_tester": {"accel_chip": "lis2dw"},
        "input_shaper": {},
    }

    def test_only_the_facts_the_helpers_need_are_kept(self):
        facts = cr.settings_facts(self.SETTINGS)
        self.assertTrue(facts["read"])
        self.assertEqual(facts["heaters"]["extruder"]["max_temp"], 300.0)
        self.assertEqual(facts["heaters"]["heater_bed"]["control"], "watermark")
        self.assertTrue(facts["has_tester"])
        self.assertEqual(facts["accel_chip"], "lis2dw")
        self.assertTrue(facts["has_shaper"])
        self.assertEqual(sorted(facts),
                         ["accel_chip", "has_shaper", "has_tester", "heaters", "read"])

    def test_a_missing_configuration_claims_nothing(self):
        facts = cr.settings_facts(None)
        self.assertFalse(facts["read"])
        self.assertEqual(facts["heaters"], {})
        reading = cr.build_reading({"T0": "extruder"}, {}, facts, {"PID_CALIBRATE"}, True)
        self.assertIsNone(reading["shaper"]["has_tester"])      # unread is not "no accelerometer"

    def test_a_printer_with_no_accelerometer_section_says_so_once_the_configuration_was_read(self):
        facts = cr.settings_facts({"extruder": {"max_temp": 300}})
        self.assertTrue(facts["read"])
        self.assertFalse(facts["has_tester"])

    def test_whether_the_printer_keeps_a_result_itself(self):
        facts = cr.settings_facts(self.SETTINGS)["heaters"]
        self.assertIs(cr.pid_kept(facts["extruder"]), True)
        # its saved file is switched off: the result would wait for SAVE_CONFIG
        self.assertIs(cr.pid_kept(facts["extruder1"]), False)
        # no ignore_pid_json: the printer does not say
        self.assertIs(cr.pid_kept(facts["heater_bed"]), None)
        self.assertIsNone(cr.pid_kept(None))


class TestTheCardsReading(unittest.TestCase):
    def reading(self, **over):
        status = {
            "extruder": {
                "temperature": 25.0,
                "target": 0.0,
                "extruder_offset": [0, 0, 0],
                "pressure_advance": 0.04,
                "smooth_time": 0.04,
            },
            "extruder1": {
                "temperature": 26.0,
                "target": 0.0,
                "extruder_offset": [0.12, -0.34, 0.05],
                "pressure_advance": None,
            },
            "heater_bed": {"temperature": 23.0, "target": 0.0},
            "machine_state_manager": {"main_state": 0},
            "extruder_offset_calibration": {"calibration_step": "idle"},
            "configfile": {"save_config_pending": False, "save_config_pending_items": {}},
        }
        status.update(over)
        facts = cr.settings_facts(TestTheConfiguration.SETTINGS)
        return cr.build_reading({"T0": "extruder", "T1": "extruder1"}, status, facts,
                                {"PID_CALIBRATE", "SHAPER_CALIBRATE"}, True)

    def test_each_head_carries_its_own_figures(self):
        reading = self.reading()
        self.assertTrue(reading["u1"])
        t0, t1 = reading["heads"]
        self.assertEqual((t0["head"], t0["heater"], t0["offset"], t0["pressure_advance"]),
                         ("T0", "extruder", [0.0, 0.0, 0.0], 0.04))
        self.assertEqual(t1["offset"], [0.12, -0.34, 0.05])
        self.assertIsNone(t1["pressure_advance"])                  # not reported: never 0
        self.assertEqual(reading["bed"]["heater"], "heater_bed")
        self.assertEqual(
            reading["commands"],
            {"PID_CALIBRATE": True, "SHAPER_CALIBRATE": True, "SET_INPUT_SHAPER": False})

    def test_a_command_list_that_could_not_be_read_claims_nothing(self):
        facts = cr.settings_facts(TestTheConfiguration.SETTINGS)
        self.assertIsNone(cr.build_reading({"T0": "extruder"}, {}, facts, None, True)["commands"])

    def test_the_printers_own_calibration_states_are_named_in_words(self):
        busy = self.reading(machine_state_manager={"main_state": 5})
        self.assertEqual((busy["busy"], busy["main_state_words"]),
                         (True, "calibrating the vibration compensation"))
        idle = self.reading()
        self.assertEqual((idle["busy"], idle["main_state_words"]), (False, "idle"))
        printing = self.reading(machine_state_manager={"main_state": 1})
        self.assertFalse(printing["busy"])                         # printing is not a calibration
        unknown = self.reading(machine_state_manager={})
        self.assertIsNone(unknown["busy"])

    def test_values_waiting_for_a_save_are_seen(self):
        waiting = self.reading(
            configfile={
                "save_config_pending": True, "save_config_pending_items": {
                    "extruder": {"pid_Kp": 20.1, "pid_Ki": 1.1, "pid_Kd": 99.9}
                }
            })
        self.assertTrue(waiting["save_pending"])
        self.assertEqual(waiting["heads"][0]["pid_pending"], {"kp": 20.1, "ki": 1.1, "kd": 99.9})
        self.assertIsNone(waiting["heads"][1]["pid_pending"])

    def test_a_printer_without_the_objects_leaves_the_fields_empty(self):
        facts = cr.settings_facts(None)
        reading = cr.build_reading({"T0": "extruder"}, {"extruder": {}}, facts, set(), False)
        self.assertFalse(reading["u1"])
        row = reading["heads"][0]
        self.assertIsNone(row["offset"])
        self.assertIsNone(row["pressure_advance"])
        self.assertIsNone(reading["main_state"])
        self.assertIsNone(reading["bed"])


class TestComparingOffsets(unittest.TestCase):
    def test_a_move_is_reported_in_millimetres_with_the_largest_one(self):
        older = {"T0": [0, 0, 0], "T1": [0.10, -0.20, 0.00]}
        newer = {"T0": [0, 0, 0], "T1": [0.13, -0.20, -0.04]}
        got = cr.compare_offsets(older, newer)
        self.assertTrue(got["changed"])
        self.assertEqual(got["largest"], {"head": "T1", "axis": "Z", "mm": -0.04})
        rows = {r["head"]: r for r in got["heads"]}
        self.assertFalse(rows["T0"]["moved"])
        self.assertEqual(rows["T1"]["delta"], [0.03, 0.0, -0.04])

    def test_the_same_figures_are_no_change(self):
        same = {"T0": [0.1, 0.2, 0.3]}
        got = cr.compare_offsets(same, dict(same))
        self.assertEqual((got["changed"], got["largest"]), (False, None))

    def test_only_heads_in_both_copies_are_compared(self):
        got = cr.compare_offsets({"T0": [0, 0, 0]}, {"T1": [1, 1, 1]})
        self.assertEqual((got["heads"], got["largest"]), ([], None))
        self.assertEqual(cr.compare_offsets(None, {"T0": [0, 0, 0]})["heads"], [])

    def test_there_is_no_threshold_of_our_own(self):
        got = cr.compare_offsets({"T0": [0, 0, 0]}, {"T0": [0.001, 0, 0]})
        self.assertTrue(got["changed"])


if __name__ == "__main__":
    unittest.main()

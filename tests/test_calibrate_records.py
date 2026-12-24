"""
The records the calibration helpers keep for each printer: heater tunings, vibration compensation and copies of the head offsets.
    python3 -m unittest tests.test_calibrate_records
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))

import calibrate_records as cr  # noqa: E402

PID = "u1-garage"
AXES = {
    "x": {
        "recommended": {"type": "mzv", "freq": 53.4},
        "selected": {"type": "mzv", "freq": 53.4},
        "fit_for_selected": {"vibrations": 1.7, "smoothing": 0.121},
    },
    "y": {"selected": {"type": "mzv", "freq": 47.5}, "default_used": True},
}


class Base(unittest.TestCase):
    def setUp(self):
        cr.reset()
        self.addCleanup(cr.reset)


class TestHeaterTunings(Base):
    def test_a_tuning_is_kept_with_its_figures_and_date(self):
        row = cr.add_pid(PID,
                         True,
                         "extruder",
                         "Head 0",
                         200, {"kp": 22.865432, "ki": 1.29, "kd": 101.1},
                         True,
                         130,
                         now=1_700_000_000)
        self.assertEqual((row["heater"], row["label"], row["target_c"], row["at"]),
                         ("extruder", "Head 0", 200.0, 1_700_000_000))
        self.assertEqual(row["values"], {"kp": 22.8654, "ki": 1.29, "kd": 101.1})
        self.assertEqual((row["kept"], row["seconds"], row["demo"]), (True, 130, True))
        self.assertEqual(cr.listing(PID, True)["pid"][0]["id"], row["id"])

    def test_numbers_the_printer_did_not_give_stay_empty(self):
        row = cr.add_pid(PID, True, "heater_bed", "Bed", 60, None, None)
        self.assertIsNone(row["values"])
        self.assertIsNone(row["kept"])
        self.assertIsNone(row["seconds"])

    def test_real_and_demo_records_never_mix(self):
        cr.add_pid(PID, True, "extruder", "Head 0", 200, None, True)
        cr.add_pid(PID, False, "extruder", "Head 0", 210, None, True)
        self.assertEqual([r["target_c"] for r in cr.listing(PID, True)["pid"]], [200.0])
        self.assertEqual([r["target_c"] for r in cr.listing(PID, False)["pid"]], [210.0])

    def test_the_newest_come_first_and_only_the_limit_is_kept(self):
        for i in range(cr.MAX_KEPT["pid"] + 5):
            cr.add_pid(PID, True, "extruder", "Head 0", 200, None, True, now=1_700_000_000 + i)
        rows = cr.listing(PID, True)["pid"]
        self.assertEqual(len(rows), cr.MAX_KEPT["pid"])
        self.assertEqual(rows[0]["at"], 1_700_000_000 + cr.MAX_KEPT["pid"] + 4)
        self.assertTrue(all(rows[i]["at"] >= rows[i + 1]["at"] for i in range(len(rows) - 1)))


class TestVibrationCompensation(Base):
    def test_a_run_keeps_what_was_recommended_and_what_the_printer_used(self):
        got = cr.add_shaper(PID, True, "calibrated", AXES, 300, now=1_700_000_000)
        self.assertTrue(got["new"])
        x, y = got["entry"]["axes"]["x"], got["entry"]["axes"]["y"]
        self.assertEqual(
            (x["recommended"]["freq"], x["selected"]["freq"], x["vibrations"], x["smoothing"]),
            (53.4, 53.4, 1.7, 0.121))
        self.assertTrue(y["default_used"])
        self.assertNotIn("recommended", y)

    def test_reading_the_same_shaper_again_only_moves_its_seen_date(self):
        now = {
            "x": {"now": {"type": "mzv", "freq": 54.0}},
            "y": {"now": {"type": "mzv", "freq": 47.5}}
        }
        first = cr.add_shaper(PID, True, "read", now, now=1_700_000_000)
        again = cr.add_shaper(PID, True, "read", now, now=1_700_000_500)
        self.assertEqual((first["new"], again["new"]), (True, False))
        rows = cr.listing(PID, True)["shaper"]
        self.assertEqual((len(rows), rows[0]["at"], rows[0]["seen_at"]),
                         (1, 1_700_000_000, 1_700_000_500))

    def test_a_changed_shaper_is_a_new_record(self):
        cr.add_shaper(PID, True, "read", {"x": {"now": {"type": "mzv", "freq": 54.0}}})
        got = cr.add_shaper(PID, True, "read", {"x": {"now": {"type": "ei", "freq": 60.0}}})
        self.assertTrue(got["new"])
        self.assertEqual(len(cr.listing(PID, True)["shaper"]), 2)

    def test_nothing_to_keep_is_refused_in_words(self):
        with self.assertRaisesRegex(ValueError, "no values|gave no values"):
            cr.add_shaper(PID, True, "read", {})
        with self.assertRaisesRegex(ValueError, "Unknown source"):
            cr.add_shaper(PID, True, "guessed", AXES)


class TestHeadOffsets(Base):
    def test_a_copy_holds_each_heads_three_numbers(self):
        got = cr.keep_offsets(
            PID,
            True, {"T0": [0, 0, 0], "T1": [0.12, -0.34, 0.05], "T9": [1, 1, 1], "T2": [1, 2]},
            now=1_700_000_000)
        self.assertTrue(got["new"])
        self.assertEqual(got["entry"]["heads"], {"T0": [0.0, 0.0, 0.0], "T1": [0.12, -0.34, 0.05]})

    def test_the_same_numbers_twice_are_one_copy(self):
        one = cr.keep_offsets(PID, True, {"T0": [0, 0, 0]}, now=1_700_000_000)
        two = cr.keep_offsets(PID, True, {"T0": [0, 0, 0]}, now=1_700_000_900)
        self.assertEqual((one["new"], two["new"], two["entry"]["id"]),
                         (True, False, one["entry"]["id"]))

    def test_each_copy_shows_how_far_it_moved_from_the_one_before(self):
        cr.keep_offsets(PID, True, {"T1": [0.10, 0.00, 0.00]}, now=1_700_000_000)
        cr.keep_offsets(PID, True, {"T1": [0.10, 0.00, 0.08]}, now=1_700_000_100)
        rows = cr.listing(PID, True)["offsets"]
        # the oldest has nothing before it
        self.assertIsNone(rows[1]["change"])
        self.assertEqual(rows[0]["change"]["largest"], {"head": "T1", "axis": "Z", "mm": 0.08})

    def test_a_printer_that_reports_no_offsets_has_nothing_to_keep(self):
        with self.assertRaisesRegex(ValueError, "no head offsets"):
            cr.keep_offsets(PID, True, {})


class TestForgetting(Base):
    def test_forgetting_removes_the_record_only(self):
        row = cr.add_pid(PID, True, "extruder", "Head 0", 200, None, True)
        self.assertEqual(cr.forget(PID, "pid", row["id"], True)["removed"], row["id"])
        self.assertEqual(cr.listing(PID, True)["pid"], [])
        with self.assertRaisesRegex(ValueError, "not in the list"):
            cr.forget(PID, "pid", row["id"], True)
        with self.assertRaisesRegex(ValueError, "Unknown kind"):
            cr.forget(PID, "mesh", row["id"], True)

    def test_a_demo_printers_records_go_with_it(self):
        cr.add_pid(PID, True, "extruder", "Head 0", 200, None, True)
        cr.forget_printer(PID)
        self.assertEqual(cr.listing(PID, True)["pid"], [])

    def test_a_demo_record_cannot_be_forgotten_as_a_real_one(self):
        row = cr.add_pid(PID, True, "extruder", "Head 0", 200, None, True)
        with self.assertRaisesRegex(ValueError, "not in the list"):
            cr.forget(PID, "pid", row["id"], False)


if __name__ == "__main__":
    unittest.main()

"""
The calibration helpers: tuning a heater, calibrating the vibration compensation, keeping the head offsets. First the job runner on
practice printers, then over HTTP, then against tests/fake_moonraker.py, which prints the replies the printer's published software prints.
Nothing here ran on a real U1.
    python3 -m unittest tests.test_calibrate_jobs
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import calibrate_jobs  # noqa: E402
import calibrate_records  # noqa: E402
import mock_calibrate  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402
import printer_control  # noqa: E402
import watch_only  # noqa: E402
from test_api import APITestCase  # noqa: E402
from test_real_printer import RealPrinterAPI, wait_for  # noqa: E402

PID = "u1-garage"             # the practice printer that is idle
SETTINGS = {
    "extruder": {
        "max_temp": 300.0,
        "min_temp": 0.0,
        "control": "pid",
        "ignore_pid_json": False,
        "allow_pid_calibrate": True,
    },
    "extruder1": {
        "max_temp": 300.0,
        "control": "pid",
        "ignore_pid_json": False,
        "allow_pid_calibrate": False,
    },
    "extruder2": {
        "max_temp": 250.0,
        "control": "pid",
        "ignore_pid_json": True,
        "allow_pid_calibrate": True,
    },
    "extruder3": {"max_temp": 300.0, "control": "pid", "ignore_pid_json": False},
    "heater_bed": {"max_temp": 120.0, "control": "pid", "ignore_pid_json": False},
    "resonance_tester": {"accel_chip": "lis2dw"},
    "input_shaper": {},
}


def reset_everything():
    mock_moonraker.reset_all()
    calibrate_records.reset()
    calibrate_jobs.reset()
    modules.reset_state()


class Simulated(unittest.TestCase):
    def setUp(self):
        reset_everything()
        saved = (mock_calibrate.SIM_SECONDS, printer_control.run_pid, printer_control.run_shaper)
        mock_calibrate.SIM_SECONDS = 0

        def restore():
            mock_calibrate.SIM_SECONDS, printer_control.run_pid, printer_control.run_shaper = saved
            reset_everything()
        self.addCleanup(restore)
        selection = mock_moonraker.selection_only(PID)
        selection.__enter__()
        self.addCleanup(selection.__exit__, None, None, None)

    def job(self):
        return calibrate_jobs.status(PID)["job"]

    def finish(self, timeout=10):
        self.assertTrue(wait_for(lambda: self.job()["state"] != "running", timeout), self.job())
        return self.job()

    def steps(self, job):
        return {s["key"]: s["state"] for s in job["steps"]}

    def test_a_heater_tuning_ends_with_a_kept_record(self):
        got = calibrate_jobs.start_pid("extruder", 200)
        self.assertEqual((got["job"]["state"], got["job"]["label"], got["job"]["can_stop"]),
                         ("running", "Head 0", False))
        job = self.finish()
        self.assertEqual((job["state"], job["demo"]), ("done", True), job)
        self.assertEqual(self.steps(job),
                         {"check": "done", "tune": "done", "read": "done", "keep": "done"})
        rows = calibrate_records.listing(PID, True)["pid"]
        self.assertEqual((len(rows), rows[0]["heater"], rows[0]["target_c"]),
                         (1, "extruder", 200.0))
        self.assertTrue(all(rows[0]["values"][k] > 0 for k in ("kp", "ki", "kd")))
        self.assertEqual(job["entry_id"], rows[0]["id"])

    def test_the_bed_can_be_tuned_too(self):
        calibrate_jobs.start_pid("heater_bed", 60)
        job = self.finish()
        self.assertEqual((job["state"], job["label"]), ("done", "Bed"))

    def test_bad_requests_are_refused_in_words_and_start_nothing(self):
        for heater, target, words in (
            ("extruder", 10, "Target temperature"),
            ("extruder", 999, "Target temperature"),
            ("heater_bed", 200, "Target temperature"),
            ("extruder", "hot", "Target temperature"),
            ("fan", 200, "does not report a heater"),
            (None, 200, "does not report a heater"),
        ):
            with self.assertRaisesRegex(ValueError, words, msg=str((heater, target))):
                calibrate_jobs.start_pid(heater, target)
        self.assertIsNone(self.job())

    def test_the_vibration_run_needs_the_plate_confirmed_clear(self):
        for bad in (False, None, "yes", 1):
            with self.assertRaisesRegex(ValueError, "plate is clear"):
                calibrate_jobs.start_shaper(bad)
        self.assertIsNone(self.job())

    def test_a_vibration_run_keeps_the_shaper_the_printer_ended_with(self):
        calibrate_jobs.start_shaper(True)
        job = self.finish()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(self.steps(job),
                         {"check": "done", "shake": "done", "read": "done", "keep": "done"})
        row = calibrate_records.listing(PID, True)["shaper"][0]
        self.assertEqual(row["source"], "calibrated")
        for letter in ("x", "y"):
            axis = row["axes"][letter]
            self.assertEqual(axis["selected"], axis["now"])
            self.assertGreater(axis["selected"]["freq"], 0)

    def test_nothing_runs_while_a_print_runs(self):
        with mock_moonraker.use_printer("u1-workshop"):
            with self.assertRaisesRegex(ValueError, "waits until the print finishes"):
                calibrate_jobs.start_pid("extruder", 200)
            with self.assertRaisesRegex(ValueError, "waits until the print finishes"):
                calibrate_jobs.start_shaper(True)

    def test_one_run_at_a_time_and_only_halt_and_restart_get_through(self):
        mock_calibrate.SIM_SECONDS = 0.6
        calibrate_jobs.start_pid("extruder", 200)
        self.assertTrue(calibrate_jobs.running(PID))
        with self.assertRaisesRegex(ValueError, "only thing that stops it"):
            calibrate_jobs.start_pid("heater_bed", 60)
        with self.assertRaisesRegex(ValueError, "only thing that stops it"):
            calibrate_jobs.start_shaper(True)
        with self.assertRaisesRegex(ValueError, "tuning a heater"):
            calibrate_jobs.refuse_if_running(PID)
        for route in ("/api/printer/control/jog", "/api/printer/control/gcode",
                      "/api/printer/control/temperature", "/api/printer/control/start"):
            with self.assertRaisesRegex(ValueError, "Halt on the Printer screen", msg=route):
                calibrate_jobs.refuse_control(route, PID)
        for route in ("/api/printer/control/estop", "/api/printer/control/restart"):
            calibrate_jobs.refuse_control(route, PID)           # allowed: the way out of a run
        with self.assertRaisesRegex(ValueError, "starting a print"):
            printer_control._start_locked("anything.gcode", True)
        self.finish()
        calibrate_jobs.refuse_if_running(PID)                   # free again

    def test_a_run_has_no_stop(self):
        mock_calibrate.SIM_SECONDS = 0.3
        calibrate_jobs.start_shaper(True)
        self.assertFalse(self.job()["can_stop"])
        self.assertFalse(hasattr(calibrate_jobs, "stop"))
        self.finish()

    def test_a_refusal_from_the_printer_is_shown_in_its_words_and_keeps_nothing(self):
        def refuse(plan):
            raise RuntimeError("Heater extruder not heating at expected rate")
        printer_control.run_pid = refuse
        calibrate_jobs.start_pid("extruder", 200)
        job = self.finish()
        self.assertEqual(job["state"], "failed")
        self.assertIn("not heating at expected rate", job["message"])
        self.assertEqual(self.steps(job),
                         {"check": "done", "tune": "failed", "read": "skipped", "keep": "skipped"})
        self.assertEqual(calibrate_records.listing(PID, True)["pid"], [])
        # a failed run does not block the next
        calibrate_jobs.start_pid("extruder", 200)
        self.finish()

    def test_reading_the_shaper_in_use_keeps_it_once(self):
        first = calibrate_jobs.read_shaper()
        again = calibrate_jobs.read_shaper()
        self.assertEqual((first["new"], again["new"]), (True, False))
        self.assertEqual(sorted(first["now"]), ["x", "y"])
        self.assertEqual(len(calibrate_records.listing(PID, True)["shaper"]), 1)

    def test_the_status_of_a_printer_with_no_run_is_none(self):
        self.assertEqual(calibrate_jobs.status(PID), {"job": None})
        self.assertFalse(calibrate_jobs.running(PID))


class OverHttp(APITestCase):
    def setUp(self):
        super().setUp()
        reset_everything()
        saved = mock_calibrate.SIM_SECONDS
        mock_calibrate.SIM_SECONDS = 0

        def restore():
            mock_calibrate.SIM_SECONDS = saved
            reset_everything()
        self.addCleanup(restore)
        self.q = "?demo=1&printer=" + PID

    def test_with_no_printer_and_no_demo_the_routes_give_no_figures(self):
        for path in ("/api/printer/calibrate", "/api/printer/calibrate/job"):
            self.assertEqual(self.get(path), (200, {"connected": False, "demo": False}), path)
        for path in ("/api/printer/calibrate/keep-offsets", "/api/printer/calibrate/forget",
                     "/api/printer/control/pid-tune", "/api/printer/control/shaper-tune",
                     "/api/printer/control/shaper-read"):
            status, body = self.post(path, {"clear": True})
            self.assertEqual((status, body), (409, {"connected": False, "demo": False}), path)

    def test_the_card_reads_the_printers_heaters_offsets_and_guide(self):
        status, body = self.get("/api/printer/calibrate" + self.q)
        self.assertEqual((status, body["demo"], body["problem"]), (200, True, None))
        reading = body["reading"]
        self.assertTrue(reading["u1"])
        self.assertEqual([h["head"] for h in reading["heads"]], ["T0", "T1", "T2", "T3"])
        self.assertEqual(reading["bed"]["heater"], "heater_bed")
        self.assertTrue(all(h["offset"] and len(h["offset"]) == 3 for h in reading["heads"]))
        self.assertEqual(body["records"]["pid"], [])
        self.assertIsNone(body["job"])
        self.assertIn("forum.snapmaker.com", body["guide"]["url"])
        self.assertTrue(body["guide"]["text"]["offsets"]["when"])

    def test_a_demo_run_then_the_record_then_forgetting_it(self):
        status, body = self.post("/api/printer/control/pid-tune" + self.q,
                                 {"heater": "extruder", "target": 200})
        self.assertEqual((status, body["job"]["state"]), (200, "running"), body)
        self.assertTrue(
            wait_for(
                lambda: (
                    self.get("/api/printer/calibrate/job" + self.q)[1]["job"]["state"] == "done"
                ),
                15,
            )
        )
        body = self.get("/api/printer/calibrate" + self.q)[1]
        self.assertEqual(len(body["records"]["pid"]), 1)
        record = body["records"]["pid"][0]
        status, gone = self.post("/api/printer/calibrate/forget" + self.q,
                                 {"kind": "pid", "id": record["id"]})
        self.assertEqual((status, gone["removed"]), (200, record["id"]))
        status, body = self.post("/api/printer/calibrate/forget" + self.q,
                                 {"kind": "pid", "id": record["id"]})
        self.assertEqual(status, 400)
        self.assertIn("not in the list", body["error"])

    def test_a_vibration_run_over_http_and_reading_the_shaper(self):
        status, body = self.post("/api/printer/control/shaper-tune" + self.q, {"clear": False})
        self.assertEqual(status, 400)
        self.assertIn("plate is clear", body["error"])
        status, body = self.post("/api/printer/control/shaper-tune" + self.q, {"clear": True})
        self.assertEqual((status, body["job"]["kind"]), (200, "shaper"))
        self.assertTrue(
            wait_for(
                lambda: (
                    self.get("/api/printer/calibrate/job" + self.q)[1]["job"]["state"] == "done"
                ),
                15,
            )
        )
        status, read = self.post("/api/printer/control/shaper-read" + self.q, {})
        self.assertEqual(status, 200, read)
        # the run already left that shaper as the newest record
        self.assertFalse(read["new"])
        self.assertEqual(sorted(read["now"]), ["x", "y"])

    def test_keeping_the_head_offsets_and_seeing_nothing_changed_since(self):
        status, kept = self.post("/api/printer/calibrate/keep-offsets" + self.q, {})
        self.assertEqual((status, kept["new"]), (200, True), kept)
        status, again = self.post("/api/printer/calibrate/keep-offsets" + self.q, {})
        self.assertEqual((status, again["new"], again["id"]), (200, False, kept["id"]))
        body = self.get("/api/printer/calibrate" + self.q)[1]
        self.assertEqual(len(body["records"]["offsets"]), 1)
        self.assertFalse(body["offsets_since_kept"]["changed"])
        with mock_moonraker.use_printer(PID):
            mock_calibrate.drift_offsets(mock_moonraker._current(), "T1", "X", 0.05)
        body = self.get("/api/printer/calibrate" + self.q)[1]
        self.assertTrue(body["offsets_since_kept"]["changed"])
        self.assertEqual(body["offsets_since_kept"]["largest"],
                         {"head": "T1", "axis": "X", "mm": 0.05})

    def test_while_a_run_goes_other_controls_are_refused_in_words(self):
        mock_calibrate.SIM_SECONDS = 0.8
        self.assertEqual(
            self.post(
                "/api/printer/control/pid-tune" + self.q, {"heater": "extruder", "target": 200}
            )[0],
            200,
        )
        status, body = self.post("/api/printer/control/jog" + self.q,
                                 {"axis": "X", "distance": 1, "speed": 10})
        self.assertEqual(status, 400)
        self.assertIn("Halt on the Printer screen", body["error"])
        status, body = self.post("/api/printer/control/shaper-tune" + self.q, {"clear": True})
        self.assertEqual(status, 400)
        self.assertTrue(
            wait_for(
                lambda: (
                    self.get("/api/printer/calibrate/job" + self.q)[1]["job"]["state"] == "done"
                ),
                15,
            )
        )
        status, body = self.post("/api/printer/control/jog" + self.q,
                                 {"axis": "X", "distance": 1, "speed": 10})
        self.assertNotIn("Halt on the Printer screen", str(body))

    def test_the_module_switch_is_enforced(self):
        modules.set_enabled("printer_control", False)
        for path in ("/api/printer/calibrate", "/api/printer/calibrate/job"):
            self.assertEqual(self.get(path + self.q)[0], 403, path)
        for path in ("/api/printer/calibrate/keep-offsets", "/api/printer/calibrate/forget",
                     "/api/printer/control/pid-tune", "/api/printer/control/shaper-tune",
                     "/api/printer/control/shaper-read"):
            self.assertEqual(self.post(path + self.q, {"clear": True})[0], 403, path)


class ReadingTheReplies(unittest.TestCase):
    """`calibrate_jobs._heard`: the live lines may trail the command's answer, and the printer's own store is complete."""

    FULL = [
        "// Fitted shaper 'mzv' frequency = 53.4 Hz (vibrations = 1.7%, smoothing ~= 0.121)",
        "// Recommended shaper_type_x = mzv, shaper_freq_x = 53.4 Hz",
        "// Selected shaper_type_x = mzv, shaper_freq_x = 53.4 Hz",
        "// Fitted shaper 'mzv' frequency = 40.8 Hz (vibrations = 1.7%, smoothing ~= 0.121)",
        "// Recommended shaper_type_y = mzv, shaper_freq_y = 40.8 Hz",
        "// Selected shaper_type_y = mzv, shaper_freq_y = 40.8 Hz"
    ]

    class Heard:
        """A listener whose lines grow by one on every look until all are in (`stall` stops it growing at that many)."""

        def __init__(self, lines, start=1, stall=None):
            self.lines, self.n, self.stall = lines, start, stall

        def snapshot(self):
            now = list(self.lines[:self.n])
            if self.stall is None or self.n < self.stall:
                self.n = min(len(self.lines), self.n + 1)
            return now

    def setUp(self):
        saved = (mock_moonraker.responses_after, calibrate_jobs.SETTLE_QUIET,
                 calibrate_jobs.SETTLE_MAX)
        self.asked = []
        mock_moonraker.responses_after = lambda command: (self.asked.append(command), self.stored)[
            1
        ]
        calibrate_jobs.SETTLE_QUIET, calibrate_jobs.SETTLE_MAX = 0.2, 2.0
        self.stored = []

        def restore():
            mock_moonraker.responses_after, calibrate_jobs.SETTLE_QUIET, calibrate_jobs.SETTLE_MAX = saved
        self.addCleanup(restore)

    def test_lines_that_keep_arriving_are_waited_for_and_the_store_is_not_read(self):
        got = calibrate_jobs._heard(self.Heard(self.FULL), "SHAPER_CALIBRATE",
                                    calibrate_jobs._has_shaper_run)
        self.assertEqual(got, self.FULL)
        self.assertEqual(self.asked, [])

    def test_lines_that_stop_short_are_completed_from_the_printers_own_store(self):
        self.stored = list(self.FULL)
        got = calibrate_jobs._heard(self.Heard(self.FULL, start=1, stall=1), "SHAPER_CALIBRATE",
                                    calibrate_jobs._has_shaper_run)
        self.assertEqual(got, self.FULL)
        self.assertEqual(self.asked, ["SHAPER_CALIBRATE"])

    def test_nothing_heard_reads_the_store(self):
        self.stored = list(self.FULL)
        got = calibrate_jobs._heard(self.Heard(self.FULL, start=0, stall=0), "SHAPER_CALIBRATE",
                                    calibrate_jobs._has_shaper_run)
        self.assertEqual(got, self.FULL)

    def test_the_fuller_of_the_two_is_used_when_neither_is_complete(self):
        live = self.FULL[:4]
        self.stored = self.FULL[:2]
        got = calibrate_jobs._heard(self.Heard(live, start=4, stall=4), "SHAPER_CALIBRATE",
                                    calibrate_jobs._has_shaper_run)
        self.assertEqual(got, live)

    def test_an_error_line_ends_the_wait_at_once(self):
        lines = ["!! Heater extruder not heating at expected rate"]
        began = time.monotonic()
        got = calibrate_jobs._heard(self.Heard(lines), "PID_CALIBRATE", calibrate_jobs._has_pid)
        self.assertEqual(got, lines)
        self.assertLess(time.monotonic() - began, 0.15)
        self.assertEqual(self.asked, [])

    def test_both_axes_must_be_in_before_a_shaper_state_counts_as_read(self):
        one = ["// shaper_type_x:mzv shaper_freq_x:53.400 damping_ratio_x:0.100000"]
        both = one + ["// shaper_type_y:mzv shaper_freq_y:40.800 damping_ratio_y:0.100000"]
        self.assertFalse(calibrate_jobs._has_shaper_state(one))
        self.assertTrue(calibrate_jobs._has_shaper_state(both))
        self.assertFalse(calibrate_jobs._has_pid(["// nothing yet"]))
        self.assertFalse(calibrate_jobs._has_shaper_run(self.FULL[:3]))


class OnARealPrinter(RealPrinterAPI):
    def prepare_fake(self):
        fake = self.fake
        fake.objects = sorted(
            set(fake.objects)
            | {"configfile", "machine_state_manager", "extruder_offset_calibration"})
        fake.status["configfile"] = {
            "settings": SETTINGS, "save_config_pending": False, "save_config_pending_items": {}
        }
        fake.status["machine_state_manager"] = {"main_state": 0}
        fake.status["extruder_offset_calibration"] = {"calibration_step": "idle"}
        for i, name in enumerate(("extruder", "extruder1", "extruder2", "extruder3")):
            fake.status[name].update({
                "extruder_offset": [0.1 * i, -0.2 * i, 0.01 * i],
                "pressure_advance": 0.04 + 0.01 * i, "smooth_time": 0.04
            })
        fake.gcode_help.update({
            "PID_CALIBRATE": "Run PID calibration test",
            "SHAPER_CALIBRATE": "Run shaper calibration",
            "SET_INPUT_SHAPER": "Set cartesian parameters for input shaper"
        })

    def setUp(self):
        super().setUp()
        calibrate_records.reset()
        calibrate_jobs.reset()
        self.addCleanup(calibrate_records.reset)
        self.addCleanup(calibrate_jobs.reset)
        self.addCleanup(watch_only.reset)
        self.q = "?printer=" + self.pid

    def job(self):
        return self.request("/api/printer/calibrate/job" + self.q)[1]["job"]

    def wait_done(self, timeout=20):
        self.assertTrue(
            wait_for(lambda: (self.job() or {}).get("state") not in (None, "running"), timeout),
            self.job())
        return self.job()

    def card(self):
        status, body = self.request("/api/printer/calibrate" + self.q)
        self.assertEqual(status, 200, body)
        return body

    def test_the_card_reads_each_head_from_the_printer_and_nothing_else(self):
        body = self.card()
        self.assertFalse(body["demo"])
        reading = body["reading"]
        self.assertTrue(reading["u1"])
        self.assertEqual(
            {k: v for k, v in reading["commands"].items()},
            {"PID_CALIBRATE": True, "SHAPER_CALIBRATE": True, "SET_INPUT_SHAPER": True})
        heads = {h["head"]: h for h in reading["heads"]}
        self.assertEqual(heads["T1"]["offset"], [0.1, -0.2, 0.01])
        self.assertEqual(heads["T2"]["pressure_advance"], 0.06)
        self.assertEqual((heads["T0"]["pid_allowed"], heads["T1"]["pid_allowed"]), (True, False))
        self.assertEqual((heads["T0"]["pid_kept"], heads["T2"]["pid_kept"]), (True, False))
        self.assertEqual(reading["bed"]["max_temp"], 120.0)
        self.assertEqual(reading["shaper"], {"has_tester": True, "accel_chip": "lis2dw"})
        self.assertEqual((reading["main_state"], reading["busy"], reading["offset_step"]),
                         (0, False, "idle"))

    def test_a_heater_tuning_sends_klippers_own_command_and_keeps_the_numbers_it_printed(self):
        status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                    {"heater": "extruder", "target": 200})
        self.assertEqual((status, body["job"]["state"]), (200, "running"), body)
        job = self.wait_done()
        self.assertEqual(job["state"], "done", job)
        self.assertIn("PID_CALIBRATE HEATER=extruder TARGET=200", self.fake.scripts)
        self.assertFalse(job["demo"])
        record = self.card()["records"]["pid"][0]
        self.assertEqual(record["values"], {"kp": 22.865, "ki": 1.292, "kd": 101.178})
        self.assertEqual((record["heater"], record["target_c"], record["kept"], record["demo"]),
                         ("extruder", 200.0, True, False))
        self.assertNotIn("SAVE_CONFIG", " ".join(self.fake.scripts))

    def test_the_bed_is_tuned_at_its_own_target(self):
        self.request("/api/printer/control/pid-tune" + self.q,
                     {"heater": "heater_bed", "target": 60})
        self.assertEqual(self.wait_done()["state"], "done")
        self.assertIn("PID_CALIBRATE HEATER=heater_bed TARGET=60", self.fake.scripts)

    def test_numbers_are_still_read_when_the_live_link_missed_the_replies(self):
        self.fake.mute_responses = True
        self.request("/api/printer/control/pid-tune" + self.q,
                     {"heater": "extruder", "target": 190})
        self.assertEqual(self.wait_done()["state"], "done")
        # from the printer's own store
        self.assertEqual(self.card()["records"]["pid"][0]["values"]["kp"], 22.865)

    def test_a_tuning_the_printer_refuses_is_shown_as_refused_and_keeps_nothing(self):
        self.fake.gcode_errors["PID_CALIBRATE"] = "Heater extruder not heating at expected rate"
        self.request("/api/printer/control/pid-tune" + self.q,
                     {"heater": "extruder", "target": 200})
        job = self.wait_done()
        self.assertEqual(job["state"], "failed")
        self.assertIn("not heating at expected rate", job["message"])
        self.assertEqual(self.card()["records"]["pid"], [])

    def test_what_the_printers_own_configuration_forbids_is_refused_before_anything_is_sent(self):
        for heater, target, words in (
            ("extruder1", 200, "does not allow tuning"),
            ("extruder2", 280, "Target temperature"),
            ("heater_bed", 130, "Target temperature"),
            ("extruder", 20, "Target temperature"),
        ):
            status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                        {"heater": heater, "target": target})
            self.assertEqual(status, 400, (heater, body))
            self.assertIn(words, body["error"])
        self.assertFalse([s for s in self.fake.scripts if s.startswith("PID_CALIBRATE")])

    def test_a_printer_that_does_not_list_the_command_is_not_asked_to_run_it(self):
        del self.fake.gcode_help["PID_CALIBRATE"]
        status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                    {"heater": "extruder", "target": 200})
        self.assertEqual(status, 400)
        self.assertIn("does not list PID_CALIBRATE", body["error"])

    def test_a_vibration_run_sends_the_printers_own_command_and_keeps_what_the_printer_ended_with(
            self):
        status, body = self.request("/api/printer/control/shaper-tune" + self.q, {"clear": True})
        self.assertEqual((status, body["job"]["state"]), (200, "running"), body)
        job = self.wait_done()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(self.fake.scripts[-2:], ["SHAPER_CALIBRATE", "SET_INPUT_SHAPER"])
        row = self.card()["records"]["shaper"][0]
        self.assertEqual(row["source"], "calibrated")
        self.assertEqual(
            (row["axes"]["x"]["selected"]["freq"], row["axes"]["y"]["selected"]["freq"]),
            (53.4, 40.8))
        self.assertEqual(row["axes"]["x"]["now"], row["axes"]["x"]["selected"])
        self.assertEqual(row["axes"]["x"]["vibrations"], 1.7)

    def test_a_vibration_run_waits_for_replies_that_trail_the_command_on_the_live_link(self):
        # The replies travel on the live link, the command's own answer on another connection: the answer can come first. The release
        # run on 11 December 2026 read only the first line of the run and kept a record with no selected shaper.
        self.fake.response_lag = 0.8
        self.request("/api/printer/control/shaper-tune" + self.q, {"clear": True})
        self.assertEqual(self.wait_done()["state"], "done")
        row = self.card()["records"]["shaper"][0]
        self.assertEqual(
            (row["axes"]["x"]["selected"]["freq"], row["axes"]["y"]["selected"]["freq"]),
            (53.4, 40.8))

    def test_a_printer_with_no_accelerometer_in_its_configuration_is_told_so(self):
        printer = mock_moonraker.real_printer(self.pid)
        facts = dict(printer._calibration_facts())
        facts["has_tester"] = False
        with printer.lock:
            printer._calib_facts = facts
        status, body = self.request("/api/printer/control/shaper-tune" + self.q, {"clear": True})
        self.assertEqual(status, 400)
        self.assertIn("no vibration tester", body["error"])
        self.assertNotIn("SHAPER_CALIBRATE", self.fake.scripts)

    def test_a_print_in_progress_refuses_every_run(self):
        self.printing()
        for path, body in (("/api/printer/control/pid-tune", {"heater": "extruder", "target": 200}),
                           ("/api/printer/control/shaper-tune", {"clear": True})):
            status, answer = self.request(path + self.q, body)
            self.assertEqual(status, 400, path)
            self.assertIn("waits until the print finishes", answer["error"])
        self.assertEqual([
            s for s in self.fake.scripts if s.split(" ")[0] in ("PID_CALIBRATE", "SHAPER_CALIBRATE")
        ], [])

    def test_a_calibration_started_on_the_printers_own_screen_is_waited_for(self):
        self.fake.set("machine_state_manager", main_state=5)
        status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                    {"heater": "extruder", "target": 200})
        self.assertEqual(status, 400)
        self.assertIn("calibrating the vibration compensation", body["error"])
        self.assertIn("started on its own screen", body["error"])
        self.assertTrue(self.card()["reading"]["busy"])

    def test_watch_only_blocks_a_run_but_not_keeping_what_the_printer_reports(self):
        watch_only.set_on(True)
        status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                    {"heater": "extruder", "target": 200})
        self.assertEqual((status, body.get("watch_only")), (409, True))
        status, kept = self.request("/api/printer/calibrate/keep-offsets" + self.q, {})
        self.assertEqual((status, kept["new"]), (200, True), kept)
        self.assertEqual(self.fake.scripts, [])

    def test_a_head_offset_that_moved_since_the_copy_is_shown_in_millimetres(self):
        self.request("/api/printer/calibrate/keep-offsets" + self.q, {})
        self.fake.set("extruder1", extruder_offset=[0.15, -0.2, 0.01])
        self.assertTrue(
            wait_for(lambda: (self.card()["offsets_since_kept"] or {}).get("changed"), 6))
        since = self.card()["offsets_since_kept"]
        self.assertEqual(since["largest"], {"head": "T1", "axis": "X", "mm": 0.05})

    def test_reading_the_shaper_in_use_asks_with_the_bare_command_and_changes_nothing(self):
        status, body = self.request("/api/printer/control/shaper-read" + self.q, {})
        self.assertEqual((status, body["new"]), (200, True), body)
        self.assertEqual(self.fake.scripts, ["SET_INPUT_SHAPER"])
        self.assertEqual(body["now"]["x"]["freq"], 54.0)

    def test_a_printer_that_is_not_a_u1_is_not_offered_these_runs(self):
        saved = mock_moonraker.printer_reading
        self.addCleanup(setattr, mock_moonraker, "printer_reading", saved)

        def other(kind):
            reading = saved(kind)
            if kind == "calibration":
                reading = dict(reading, u1=False)
            return reading
        mock_moonraker.printer_reading = other
        status, body = self.request("/api/printer/control/pid-tune" + self.q,
                                    {"heater": "extruder", "target": 200})
        self.assertEqual(status, 400)
        self.assertIn("not a U1", body["error"])
        status, body = self.request("/api/printer/calibrate/keep-offsets" + self.q, {})
        self.assertEqual(status, 400)
        self.assertIn("Snapmaker U1 only", body["error"])


if __name__ == "__main__":
    unittest.main()

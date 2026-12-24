"""
The guided bed measure: clear, heat, settle, probe, keep, with Stop until the probe begins; then the same thing against a real
printer's client (tests/fake_moonraker.py follows Klipper's BED_MESH_CALIBRATE: the new mesh is the active `default` profile).
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).
    python3 -m unittest tests.test_mesh_measure
"""
import itertools
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import app_part1  # noqa: E402
import mesh_history  # noqa: E402
import mesh_measure  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402
import printer_control  # noqa: E402
import watch_only  # noqa: E402
from test_api import APITestCase  # noqa: E402
from test_real_printer import RealPrinterAPI, wait_for  # noqa: E402

PID = "u1-garage"             # the demo printer that is idle


def ramp(*values):
    """A stand-in for the bed's temperature: each reading is the next value, then the last one for ever."""
    queue = itertools.chain(values, itertools.repeat(values[-1]))
    return lambda: float(next(queue))


class Simulated(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        mesh_history.reset()
        mesh_measure.reset()
        saved = (mesh_measure.POLL_SECONDS, mesh_measure.SECONDS_PER_MINUTE,
                 mesh_measure.HEAT_LIMIT_S, mesh_measure._bed_now, printer_control.bed_mesh)
        mesh_measure.POLL_SECONDS, mesh_measure.SECONDS_PER_MINUTE = 0.01, 0.05

        def restore():
            (mesh_measure.POLL_SECONDS, mesh_measure.SECONDS_PER_MINUTE, mesh_measure.HEAT_LIMIT_S,
             mesh_measure._bed_now, printer_control.bed_mesh) = saved
            mesh_measure.reset()
            mesh_history.reset()
            mock_moonraker.reset_all()
        self.addCleanup(restore)
        selection = mock_moonraker.selection_only(PID)
        selection.__enter__()
        self.addCleanup(selection.__exit__, None, None, None)

    def job(self):
        return mesh_measure.status(PID)["job"]

    def finish(self, timeout=10):
        self.assertTrue(wait_for(lambda: self.job()["state"] != "running", timeout), self.job())
        return self.job()

    def step_states(self, job):
        return {s["key"]: s["state"] for s in job["steps"]}

    def bed_target(self):
        return mock_moonraker.get_printer_state()["bed_target"]

    def test_it_needs_the_bed_confirmed_clear(self):
        for bad in (False, None, "yes", 1):
            with self.assertRaisesRegex(ValueError, "bed is clear"):
                mesh_measure.start(bad)
        self.assertIsNone(self.job())

    def test_it_refuses_while_a_print_runs(self):
        with mock_moonraker.use_printer("u1-workshop"):
            with self.assertRaisesRegex(ValueError, "waits until the print finishes"):
                mesh_measure.start(True)

    def test_bad_numbers_are_refused_in_words(self):
        for args, word in (
            ((True, 500), "between"),
            ((True, "hot"), "number"),
            ((True, 60, 99), "Settle time"),
            ((True, 60, "x"), "number"),
            ((True, -5), "between"),
        ):
            with self.assertRaisesRegex(ValueError, word, msg=args):
                mesh_measure.start(*args)

    def test_a_measure_without_heating_ends_with_a_kept_mesh(self):
        started = mesh_measure.start(True)["job"]
        self.assertEqual(started["state"], "running")
        job = self.finish()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(self.step_states(job), {
            "clear": "done", "heat": "skipped", "settle": "skipped", "probe": "done", "keep": "done"
        })
        kept = mesh_history.listing(PID, demo=True)["entries"]
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0]["source"], kept[0]["id"]), ("measured", job["entry_id"]))
        self.assertEqual(mock_moonraker.get_printer_state()["tuning"]["mesh_profile"], "default")

    def test_two_measures_can_be_compared(self):
        for _ in range(2):
            mesh_measure.start(True)
            self.assertEqual(self.finish()["state"], "done")
        entries = mesh_history.listing(PID, demo=True)["entries"]
        self.assertEqual(len(entries), 2)
        self.assertTrue(entries[0]["change"]["comparable"])
        self.assertGreater(entries[0]["change"]["abs_max"], 0)

    def test_heating_waits_for_the_bed_then_settles_probes_and_turns_the_heater_off(self):
        mesh_measure._bed_now = ramp(20, 40, 58, 59.5, 60)
        mesh_measure.start(True, 60, 1)
        job = self.finish()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(
            self.step_states(job),
            {"clear": "done", "heat": "done", "settle": "done", "probe": "done", "keep": "done"})
        entry = mesh_history.listing(PID, demo=True)["entries"][0]
        self.assertEqual((entry["bed_c"], entry["settle_min"]), (60.0, 1.0))
        self.assertEqual(self.bed_target(), 0.0)
        lines = [
            row.get("detail") or row.get("command") or str(row)
            for row in printer_control.get_console_log(50)
        ]
        self.assertTrue(any("60" in line for line in lines), lines)

    def test_the_heater_can_be_left_on(self):
        mesh_measure._bed_now = ramp(60)
        mesh_measure.start(True, 60, 0, False)
        self.assertEqual(self.finish()["state"], "done")
        self.assertEqual(self.bed_target(), 60.0)

    def test_stop_while_heating_ends_it_and_turns_the_heater_off(self):
        mesh_measure._bed_now = ramp(25)
        mesh_measure.start(True, 60, 5)
        self.assertTrue(wait_for(lambda: self.step_states(self.job())["heat"] == "doing"))
        self.assertTrue(wait_for(lambda: self.bed_target() == 60.0))
        self.assertTrue(mesh_measure.stop()["job"]["stopping"])
        job = self.finish()
        self.assertEqual(job["state"], "stopped")
        self.assertIn("Nothing was measured", job["message"])
        self.assertEqual(self.step_states(job)["probe"], "skipped")
        self.assertEqual(self.bed_target(), 0.0)
        self.assertEqual(mesh_history.listing(PID, demo=True)["entries"], [])

    def test_stop_is_refused_once_the_probe_has_begun(self):
        entered, gate = threading.Event(), threading.Event()
        original = printer_control.bed_mesh

        def slow():
            entered.set()
            gate.wait(10)
            return original()
        printer_control.bed_mesh = slow
        mesh_measure.start(True)
        self.assertTrue(entered.wait(5))
        self.assertFalse(self.job()["can_stop"])
        with self.assertRaisesRegex(ValueError, "runs that to the end"):
            mesh_measure.stop()
        gate.set()
        self.assertEqual(self.finish()["state"], "done")

    def test_stop_with_nothing_running_says_so(self):
        with self.assertRaisesRegex(ValueError, "No bed measure is running"):
            mesh_measure.stop()
        mesh_measure.start(True)
        self.finish()
        with self.assertRaisesRegex(ValueError, "No bed measure is running"):
            mesh_measure.stop()

    def test_a_probe_the_printer_refuses_is_shown_in_its_words_and_the_heater_goes_off(self):
        def refuse():
            raise ValueError("Move out of range: that would go past the edge of the printer")
        printer_control.bed_mesh = refuse
        mesh_measure._bed_now = ramp(60)
        mesh_measure.start(True, 60, 0)
        job = self.finish()
        self.assertEqual(job["state"], "failed")
        self.assertIn("Move out of range", job["message"])
        self.assertEqual(self.step_states(job)["probe"], "failed")
        self.assertEqual(self.step_states(job)["keep"], "skipped")
        self.assertEqual(self.bed_target(), 0.0)

    def test_a_bed_that_never_warms_is_given_up_on(self):
        mesh_measure.HEAT_LIMIT_S = 0.2
        mesh_measure._bed_now = ramp(25)
        mesh_measure.start(True, 60, 0)
        job = self.finish()
        self.assertEqual(job["state"], "failed")
        self.assertIn("did not reach 60 °C", job["message"])
        self.assertEqual(self.bed_target(), 0.0)

    def test_one_at_a_time_and_no_print_starts_meanwhile(self):
        mesh_measure._bed_now = ramp(25)
        mesh_measure.start(True, 60, 5)
        with self.assertRaisesRegex(ValueError, "already running"):
            mesh_measure.start(True)
        with self.assertRaisesRegex(ValueError, "being measured"):
            printer_control._start_locked("anything.gcode", True)
        mesh_measure.stop()
        self.finish()
        self.assertFalse(mesh_measure.running(PID))

    def test_the_older_probe_and_load_buttons_wait_while_a_measure_runs(self):
        mesh_measure._bed_now = ramp(25)
        mesh_measure.start(True, 60, 5)
        for path, body in (("/api/printer/control/bed-mesh", {}),
                           ("/api/printer/control/mesh-profile", {"action": "clear"})):
            with self.assertRaisesRegex(ValueError, "being measured"):
                app_part1._CONTROL_ACTIONS[path](body)
        mesh_measure.stop()
        self.finish()
        app_part1._CONTROL_ACTIONS["/api/printer/control/mesh-profile"]({"action": "clear"})

    def test_a_printer_with_no_mesh_in_its_configuration_is_told_so(self):
        mock_moonraker.get_printer_state()
        printer = mock_moonraker._current()
        with printer.lock:
            printer.live.setdefault("tuning", mock_moonraker._demo_tuning())["bed_mesh"] = False
        with self.assertRaisesRegex(ValueError, "no bed mesh set up"):
            mesh_measure.start(True)


class OverHttp(APITestCase):
    def setUp(self):
        super().setUp()
        mock_moonraker.reset_all()
        mesh_history.reset()
        mesh_measure.reset()
        modules.reset_state()
        self.addCleanup(mesh_history.reset)
        self.addCleanup(mesh_measure.reset)
        self.addCleanup(modules.reset_state)

    def test_with_no_printer_and_no_demo_the_routes_give_no_figures(self):
        for path in ("/api/printer/mesh/history", "/api/printer/mesh/measure"):
            self.assertEqual(self.get(path), (200, {"connected": False, "demo": False}), path)
        for path in ("/api/printer/mesh/keep", "/api/printer/mesh/forget",
                     "/api/printer/control/mesh-measure"):
            status, body = self.post(path, {"clear": True})
            self.assertEqual((status, body), (409, {"connected": False, "demo": False}), path)

    def test_the_demo_walks_through_measure_history_keep_and_forget(self):
        q = "?demo=1&printer=" + PID
        status, body = self.get("/api/printer/mesh/history" + q)
        self.assertEqual((status, body["demo"], body["entries"], body["advice"]["kind"]),
                         (200, True, [], "measure"))
        status, body = self.post("/api/printer/control/mesh-measure" + q, {"clear": False})
        self.assertEqual(status, 400)
        self.assertIn("bed is clear", body["error"])
        status, body = self.post("/api/printer/control/mesh-measure" + q, {"clear": True})
        self.assertEqual((status, body["job"]["state"]), (200, "running"))
        self.assertTrue(
            wait_for(lambda: self.get("/api/printer/mesh/measure" + q)[1]["job"]["state"] == "done",
                     15))
        status, body = self.get("/api/printer/mesh/history" + q + "&layer=0.2")
        self.assertEqual(len(body["entries"]), 1)
        entry = body["entries"][0]
        self.assertEqual((entry["source"], body["current_kept"]), ("measured", entry["id"]))
        self.assertTrue(entry["analysis"]["words"])
        self.assertIn(body["advice"]["kind"], ("fine", "again", "tilt"))
        self.assertEqual(body["current"]["kept_id"], entry["id"])
        # The printer's own re-probe is seen and kept on a press; the same mesh twice is one record.
        with mock_moonraker.use_printer(PID):
            printer_control.bed_mesh()
        status, kept = self.post("/api/printer/mesh/keep" + q, {})
        self.assertEqual((status, kept["new"]), (200, True))
        status, kept_again = self.post("/api/printer/mesh/keep" + q, {})
        self.assertEqual((status, kept_again["new"], kept_again["id"]), (200, False, kept["id"]))
        status, body = self.post("/api/printer/mesh/forget" + q, {"id": kept["id"]})
        self.assertEqual((status, body["removed"]), (200, kept["id"]))
        status, body = self.post("/api/printer/mesh/forget" + q, {"id": kept["id"]})
        self.assertEqual(status, 400)
        self.assertIn("not in the list", body["error"])

    def test_a_printer_with_no_mesh_loaded_has_nothing_to_keep(self):
        status, body = self.post("/api/printer/mesh/keep?demo=1&printer=" + PID, {})
        self.assertEqual(status, 400)
        self.assertIn("no bed mesh", body["error"])

    def test_the_module_switch_is_enforced(self):
        modules.set_enabled("printer_control", False)
        q = "?demo=1&printer=" + PID
        for path in ("/api/printer/mesh/history", "/api/printer/mesh/measure"):
            self.assertEqual(self.get(path + q)[0], 403, path)
        for path in ("/api/printer/mesh/keep", "/api/printer/mesh/forget",
                     "/api/printer/control/mesh-measure", "/api/printer/control/mesh-measure-stop"):
            self.assertEqual(self.post(path + q, {"clear": True})[0], 403, path)


class OnARealPrinter(RealPrinterAPI):
    def prepare_fake(self):
        self.fake.objects = sorted(set(self.fake.objects) | {"bed_mesh"})
        self.fake.status["bed_mesh"] = {
            "profile_name": "", "probed_matrix": [[]], "mesh_min": [0.0, 0.0],
            "mesh_max": [0.0, 0.0], "profiles": {}
        }

    def setUp(self):
        super().setUp()
        mesh_history.reset()
        mesh_measure.reset()
        saved = mesh_measure.POLL_SECONDS
        mesh_measure.POLL_SECONDS = 0.05

        def restore():
            mesh_measure.POLL_SECONDS = saved
            mesh_measure.reset()
            mesh_history.reset()
            watch_only.reset()
        self.addCleanup(restore)
        self.q = "?printer=" + self.pid

    def measure_state(self):
        return self.request("/api/printer/mesh/measure" + self.q)[1]["job"]

    def wait_done(self):
        self.assertTrue(
            wait_for(
                lambda: (self.measure_state() or {}).get("state") not in (None, "running"), 20
            ),
            self.measure_state(),
        )
        return self.measure_state()

    def test_a_measure_probes_with_klippers_own_command_keeps_the_mesh_and_compares_the_next(self):
        status, body = self.request("/api/printer/control/mesh-measure" + self.q, {"clear": True})
        self.assertEqual((status, body["job"]["state"]), (200, "running"), body)
        job = self.wait_done()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(self.fake.scripts[-1], "BED_MESH_CALIBRATE")
        self.assertFalse(job["demo"])
        status, history = self.request("/api/printer/mesh/history" + self.q)
        self.assertEqual((status, len(history["entries"]), history["demo"]), (200, 1, False))
        first = history["entries"][0]
        self.assertEqual((first["source"], first["analysis"]["rows"], first["analysis"]["cols"]),
                         ("measured", 5, 5))
        self.assertEqual(history["current_kept"], first["id"])
        self.assertEqual(first["mesh_min"], [20.0, 20.0])
        self.request("/api/printer/control/mesh-measure" + self.q, {"clear": True})
        self.wait_done()
        history = self.request("/api/printer/mesh/history" + self.q)[1]
        self.assertEqual(len(history["entries"]), 2)
        self.assertTrue(history["entries"][0]["change"]["comparable"])
        self.assertGreater(history["entries"][0]["change"]["abs_max"], 0)

    def test_heating_sends_the_bed_target_waits_and_turns_it_off_after(self):
        status, _ = self.request("/api/printer/control/mesh-measure" + self.q,
                                 {"clear": True, "bed_c": 60, "settle_min": 0})
        self.assertEqual(status, 200)
        on = "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=60.0"
        self.assertTrue(wait_for(lambda: on in self.fake.scripts, 10), self.fake.scripts)
        # the bed has not reached it yet
        self.assertEqual(self.measure_state()["state"], "running")
        self.fake.set("heater_bed", temperature=60.0)
        job = self.wait_done()
        self.assertEqual(job["state"], "done", job)
        self.assertLess(self.fake.scripts.index(on), self.fake.scripts.index("BED_MESH_CALIBRATE"))
        self.assertEqual(self.fake.scripts[-1],
                         "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=0.0")

    def test_a_probe_the_printer_refuses_is_shown_as_refused(self):
        self.fake.gcode_errors["BED_MESH_CALIBRATE"] = "Probe triggered prior to movement"
        self.request("/api/printer/control/mesh-measure" + self.q, {"clear": True})
        job = self.wait_done()
        self.assertEqual(job["state"], "failed")
        self.assertIn("Probe triggered prior to movement", job["message"])
        self.assertEqual(self.request("/api/printer/mesh/history" + self.q)[1]["entries"], [])

    def test_a_print_in_progress_refuses_a_measure(self):
        self.printing()
        status, body = self.request("/api/printer/control/mesh-measure" + self.q, {"clear": True})
        self.assertEqual(status, 400)
        self.assertIn("waits until the print finishes", body["error"])
        self.assertNotIn("BED_MESH_CALIBRATE", self.fake.scripts)

    def test_watch_only_blocks_a_measure_but_not_keeping_what_the_printer_reports(self):
        self.fake._calibrate_mesh()
        watch_only.set_on(True)
        status, body = self.request("/api/printer/control/mesh-measure" + self.q, {"clear": True})
        self.assertEqual((status, body.get("watch_only")), (409, True))
        status, kept = self.request("/api/printer/mesh/keep" + self.q, {})
        self.assertEqual((status, kept["new"]), (200, True))
        history = self.request("/api/printer/mesh/history" + self.q)[1]
        self.assertEqual((history["entries"][0]["source"], history["current_kept"]),
                         ("kept", kept["id"]))
        self.assertEqual(history["current"]["kept_id"], kept["id"])

    def test_a_printer_that_has_no_mesh_object_says_so_instead_of_failing(self):
        self.fake.objects = [o for o in self.fake.objects if o != "bed_mesh"]
        printer = mock_moonraker.real_printer(self.pid)
        with printer.lock:
            printer._extras = {**printer._extras, "bed_mesh": False}
        history = self.request("/api/printer/mesh/history" + self.q)[1]
        self.assertEqual(history["entries"], [])
        self.assertIn("no bed mesh", history["problem"])


if __name__ == "__main__":
    unittest.main()

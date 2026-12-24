"""
The first-layer check end to end: the routes, a practice printer, and a stand-in real printer with a camera.

The stand-in serves JPEG pictures of a drawn plate (tests/fixtures/camera/layer_*.jpg, made from layer_picture.draw), so the
setup, the check by itself after the first layer, the pause and the logbook entry all run as on a printer. No real camera,
plate or U1 is used.
"""

import os
import sys
import unittest
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, HERE)

import backup  # noqa: E402
import file_library  # noqa: E402
import layer_check  # noqa: E402
import layer_picture  # noqa: E402
import layer_watch  # noqa: E402
import logbook  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402
import sample_files  # noqa: E402
import watch_only  # noqa: E402
from test_layer_check import TWO_BENCHIES, sliced_setup_shapes  # noqa: E402
from test_real_printer import RealPrinterAPI, wait_for  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures", "camera")
SETUP_PRINT = "Deja_Vu1_camera_setup_plate.gcode"


def jpeg(name):
    with open(os.path.join(FIXTURES, name + ".jpg"), "rb") as f:
        return f.read()


class Practice(RealPrinterAPI):
    """The practice printers: no camera, so the picture is drawn from the file's own first layer."""

    def setUp(self):
        super().setUp()
        layer_watch.reset()
        self.addCleanup(layer_watch.reset)
        for pid in ("u1-workshop", "u1-studio", "u1-garage"):
            layer_watch.forget_printer(pid)

    def status(self):
        code, body = self.request("/api/layercheck?demo=1&printer=u1-workshop")
        self.assertEqual(code, 200, body)
        return body

    def run_check(self, body=None):
        code, out = self.request("/api/layercheck/run?demo=1&printer=u1-workshop", body or {})
        self.assertEqual(code, 200, out)
        return out

    def test_a_practice_printer_can_check_at_any_layer_and_says_it_is_drawn(self):
        body = self.status()
        self.assertEqual((body["practice"], body["calibrated"], body["can_check"]),
                         (True, True, True), body)
        self.assertIsNone(body["last"])
        good = self.run_check()
        self.assertEqual(good["last"]["verdict"], "ok", good["last"])
        self.assertTrue(good["last"]["practice"])
        self.assertEqual(good["last"]["size"], [960, 540])
        self.assertTrue(good["dots"])
        swapped = self.run_check({"fault": "swap"})
        self.assertEqual(swapped["last"]["verdict"], "look")
        self.assertEqual(swapped["last"]["headline"],
                         "T0 and T1 look swapped. Check which spool is in which head.")
        self.assertEqual([r["words"] for r in swapped["last"]["heads"]],
                         ["T0 shows the colour meant for T1.", "T1 shows the colour meant for T0."])
        self.assertEqual([r["verdict"] for r in swapped["history"]], ["ok"])

    def test_the_picture_that_was_checked_is_served_as_a_png(self):
        self.run_check()
        with urlopen(self.base + "/api/layercheck/picture?demo=1&printer=u1-workshop",
                     timeout=15) as r:
            self.assertEqual(r.headers.get("Content-Type"), "image/png")
            self.assertTrue(r.read(8).startswith(b"\x89PNG"))
        code, body = self.request("/api/layercheck/picture?demo=1&printer=u1-workshop&kind=setup")
        self.assertEqual(code, 404, body)

    def test_an_idle_practice_printer_says_to_start_a_print(self):
        code, body = self.request("/api/layercheck?demo=1&printer=u1-garage")
        self.assertEqual(code, 200)
        self.assertFalse(body["can_check"])
        self.assertEqual(body["reason"], "Start a print: the check looks at its first layer.")
        code, body = self.request("/api/layercheck/run?demo=1&printer=u1-garage", {})
        self.assertEqual(code, 400, body)

    def test_without_a_printer_or_demo_data_nothing_is_answered(self):
        for pid in ("u1-workshop",):
            self.assertEqual(
                self.request("/api/layercheck?printer=" + pid)[1],
                {"connected": False, "demo": False})
            code, body = self.request("/api/layercheck/run?printer=" + pid, {})
            self.assertEqual((code, body), (409, {"connected": False, "demo": False}))

    def test_switched_off_means_403_and_the_history_stays(self):
        self.run_check()
        modules.set_enabled("layer_check", False)
        self.addCleanup(modules.reset_state)
        for path, body in (("/api/layercheck?demo=1", None), ("/api/layercheck/run?demo=1", {}),
                           ("/api/layercheck/picture?demo=1", None)):
            code, answer = self.request(path + "&printer=u1-workshop", body)
            self.assertEqual(code, 403, (path, answer))
        modules.set_enabled("layer_check", True)
        self.assertEqual(self.status()["last"]["verdict"], "ok")

    def test_a_demo_check_never_pauses_and_keeps_at_most_twenty_results(self):
        self.request("/api/layercheck/settings?demo=1&printer=u1-workshop",
                     {"auto": True, "pause": True})
        with mock_moonraker.use_printer("u1-workshop"):
            before = mock_moonraker.get_printer_state()["state"]
        layer_watch.run("u1-workshop", auto=True, fault="swap", sleep=lambda s: None)
        with mock_moonraker.use_printer("u1-workshop"):
            self.assertEqual(mock_moonraker.get_printer_state()["state"], before)
        for _ in range(layer_watch.KEPT + 3):
            layer_watch.run("u1-workshop", sleep=lambda s: None)
        self.assertEqual(len(layer_watch.load("u1-workshop")["results"]), layer_watch.KEPT)


class OnARealPrinter(RealPrinterAPI):
    """A stand-in U1 with a camera: set it up once from the four shapes, then each print is looked at after layer one."""

    def prepare_fake(self):
        # A stock U1's camera: camera.start_monitor, then the picture at the address it names.
        self.fake.camera_url = self.fake.url + "/webcam/snapshot.jpg"
        self.fake.webcam_picture = jpeg("layer_setup")

    def setUp(self):
        super().setUp()
        # the pictures are two seconds apart on a printer
        gap, layer_watch.FRAME_GAP_S = layer_watch.FRAME_GAP_S, 0.1
        self.addCleanup(setattr, layer_watch, "FRAME_GAP_S", gap)
        # and the wait for the head to move off is longer
        wait, layer_watch.WAIT_CLEAR_S = layer_watch.WAIT_CLEAR_S, 0.5
        self.addCleanup(setattr, layer_watch, "WAIT_CLEAR_S", wait)
        layer_watch.reset()
        layer_watch.forget_printer(self.pid)
        logbook.reset()
        self.addCleanup(logbook.reset)
        self.addCleanup(layer_watch.reset)
        modules.set_enabled("camera", True)
        file_library.save(TWO_BENCHIES, sample_files.build(TWO_BENCHIES))
        file_library.save(SETUP_PRINT, "\n".join(sliced_setup_shapes()[0]).encode())

    def status(self):
        code, body = self.request("/api/layercheck?printer=" + self.pid)
        self.assertEqual(code, 200, body)
        return body

    def post(self, verb, body=None, want=200):
        code, out = self.request(f"/api/layercheck/{verb}?printer={self.pid}", body or {})
        self.assertEqual(code, want, out)
        return out

    def u1_metadata(self):
        """What the U1's own Moonraker reports about the file: the colour of each filament and the grams used."""
        self.fake.metadata[TWO_BENCHIES] = {
            "filament_colour": "#F26A1B;#1C1C1E", "filament_weight": [2.0, 1.5]
        }

    def printing(self, name, layer):
        # the printer holds the file it prints
        self.fake.files[name] = file_library.read_bytes(name)
        self.fake.begin_print(name, info={"total_layer": 240, "current_layer": layer})
        self.assertTrue(
            wait_for(lambda: (self.status()["file"], self.status()["layer"]) == (name, layer)))
        # off the plate's parts, as at a tool change
        self.head(10.0, 260.0)

    def head(self, x, y, z=0.4):
        """Puts the stand-in's print head there and waits until the app has read it."""
        self.fake.set("motion_report", live_position=[x, y, z, 0.0])
        self.assertTrue(wait_for(lambda: layer_watch._head_at(self.pid) == (x, y, z)))

    def calibrate(self):
        self.printing(SETUP_PRINT, 3)
        out = self.post("setup-picture")
        self.assertTrue(out["setup_picture"])
        self.assertEqual(out["setup_size"], [640, 360])
        bed = layer_watch.load(self.pid)["setup"]["bed"]
        points = [list(layer_check.project(layer_picture.camera(), x, y)) for x, y in bed]
        out = self.post("corners", {"points": points})
        self.assertTrue(out["calibrated"])

    def test_it_asks_for_the_camera_setup_first(self):
        self.printing(TWO_BENCHIES, 3)
        body = self.status()
        self.assertEqual((body["practice"], body["calibrated"], body["can_check"]),
                         (False, False, False))
        self.assertEqual(body["reason"], "Set up the camera once first.")
        self.assertIn("Set up the camera", self.post("run", want=400)["error"])

    def test_the_setup_takes_only_the_setup_shapes_and_four_points_that_make_sense(self):
        self.assertIn("Print the setup shapes first", self.post("setup-picture", want=400)["error"])
        self.printing(TWO_BENCHIES, 3)
        self.assertIn("not the setup shapes", self.post("setup-picture", want=400)["error"])
        self.printing(SETUP_PRINT, 1)
        self.assertIn("first layer is done", self.post("setup-picture", want=400)["error"])
        self.printing(SETUP_PRINT, 3)
        self.post("setup-picture")
        crossed = [[0.2, 0.2], [0.8, 0.8], [0.8, 0.2], [0.2, 0.8]]
        self.assertTrue(self.post("corners", {"points": crossed}, want=400)["error"])
        self.assertTrue(self.post("corners", {"points": [[0.1, 0.1]]}, want=400)["error"])
        self.assertFalse(self.status()["calibrated"])

    def test_after_setup_a_good_first_layer_looks_right(self):
        self.u1_metadata()
        self.calibrate()
        self.fake.webcam_picture = jpeg("layer_ok")
        self.printing(TWO_BENCHIES, 3)
        out = self.post("run")
        self.assertEqual(out["last"]["verdict"], "ok", out["last"])
        self.assertFalse(out["last"]["practice"])
        self.assertEqual(out["last"]["size"], [640, 360])
        with urlopen(Request(f"{self.base}/api/layercheck/picture?printer={self.pid}"),
                     timeout=15) as r:
            self.assertEqual(r.headers.get("Content-Type"), "image/jpeg")
        self.assertEqual(logbook.entries(self.pid)["entries"], [])

    def test_it_looks_by_itself_pauses_writes_it_down_and_tells_the_page(self):
        self.calibrate()
        self.post("settings", {"auto": True, "pause": True})
        self.fake.webcam_picture = jpeg("layer_swap")
        self.printing(TWO_BENCHIES, 2)
        events = []
        worker = layer_watch.watch(self.pid, layer_watch._state(self.pid), publish=events.append)
        self.assertIsNotNone(worker)
        worker.join(30)
        result = layer_watch.load(self.pid)["results"][0]
        self.assertEqual((result["verdict"], result["auto"], result["paused"]),
                         ("look", True, True), result)
        self.assertTrue(wait_for(lambda: self.fake.status["print_stats"]["state"] == "paused"))
        self.assertEqual([e["type"] for e in events], ["layer_check"])
        self.assertIn("look swapped", events[0]["headline"])
        written = [
            e for e in logbook.entries(self.pid)["entries"] if "first layer" in e.get("tags", [])
        ]
        self.assertEqual(len(written), 1, written)
        # once per print
        self.assertIsNone(layer_watch.watch(self.pid, layer_watch._state(self.pid)))

        # Watch-only mode holds the pause back: the result says so and the print carries on.
        watch_only.set_on(True)
        self.addCleanup(watch_only.set_on, False)
        self.printing(TWO_BENCHIES, 2)
        self.assertTrue(wait_for(lambda: layer_watch._state(self.pid).get("state") == "printing"))
        layer_watch._done.pop(self.pid, None)
        layer_watch.watch(self.pid, layer_watch._state(self.pid)).join(30)
        held = layer_watch.load(self.pid)["results"][0]
        self.assertEqual((held["paused"], self.fake.status["print_stats"]["state"]),
                         (False, "printing"), held)
        self.assertIn("Watch-only", held["pause_problem"])

    def test_colours_come_from_the_file_when_the_printer_reports_none(self):
        self.calibrate()
        self.fake.webcam_picture = jpeg("layer_swap")
        self.printing(TWO_BENCHIES, 3)
        out = self.post("run")
        self.assertEqual(out["last"]["verdict"], "look", out["last"])
        self.assertEqual([r["expected"].upper() for r in out["last"]["heads"]],
                         ["#F26A1B", "#1C1C1E"])

    def test_without_the_pause_choice_it_only_says_so(self):
        self.calibrate()
        self.fake.webcam_picture = jpeg("layer_swap")
        self.printing(TWO_BENCHIES, 2)
        # resting over both parts: nothing is called wrong
        self.head(128.0, 135.0)
        layer_watch.watch(self.pid, layer_watch._state(self.pid)).join(30)
        hidden = layer_watch.load(self.pid)["results"][0]
        self.assertEqual((hidden["verdict"], [r["verdict"] for r in hidden["heads"]]),
                         ("cannot_tell", ["hidden"] * 2))
        # not again on the same layer
        self.assertIsNone(layer_watch.watch(self.pid, layer_watch._state(self.pid)))
        # the next layer, the head out of the way
        self.printing(TWO_BENCHIES, 3)
        layer_watch.watch(self.pid, layer_watch._state(self.pid)).join(30)
        result = layer_watch.load(self.pid)["results"][0]
        self.assertEqual((result["verdict"], result["paused"]), ("look", False))
        self.assertEqual(self.fake.status["print_stats"]["state"], "printing")

    def test_printing_the_setup_shapes_keeps_the_picture_by_itself(self):
        self.printing(SETUP_PRINT, 2)
        worker = layer_watch.watch(self.pid, layer_watch._state(self.pid))
        self.assertIsNotNone(worker)
        worker.join(30)
        self.assertTrue(self.status()["setup_picture"])

    def test_too_late_and_no_camera_are_said_in_words(self):
        self.calibrate()
        self.printing(TWO_BENCHIES, layer_watch.LAST_LAYER + 5)
        self.assertIn("covered by now", self.status()["reason"])
        self.printing(TWO_BENCHIES, 3)
        # lifted and parked, as a pause leaves it
        self.head(10.0, 260.0, z=10.4)
        self.assertIn("lifted", self.post("run", want=400)["error"])
        self.head(10.0, 260.0)
        modules.set_enabled("camera", False)
        self.addCleanup(modules.reset_state)
        off = self.status()
        self.assertIn("camera bridge", off["reason"])
        # With the camera bridge off, a kept camera picture is not shown either.
        self.assertFalse(off["setup_picture"])
        self.assertEqual(
            self.request("/api/layercheck/picture?kind=setup&printer=" + self.pid)[0], 404)

    def test_forgetting_the_setup_removes_its_picture(self):
        self.calibrate()
        out = self.post("forget")
        self.assertFalse(out["calibrated"])
        self.assertFalse(out["setup_picture"])
        self.assertIsNone(out["setup_size"])

    def test_the_setup_shapes_are_added_to_files_once(self):
        first = self.post("setup-model")["name"]
        self.assertEqual(self.post("setup-model")["name"], first)
        self.assertEqual(file_library.read_bytes(first), layer_check.setup_stl())


class Wiring(unittest.TestCase):
    def test_the_live_feed_looks_only_at_real_printers(self):
        with open(os.path.join(HERE, "..", "backend", "live_feed.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertRegex(source, r"if not simulated:\s*\n\s*layer_watch\.watch\(")

    def test_the_pictures_stay_out_of_backups(self):
        self.assertIn("layer_pictures", backup._EXCLUDED)


if __name__ == "__main__":
    unittest.main()

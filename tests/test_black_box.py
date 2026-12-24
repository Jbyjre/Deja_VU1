"""The black box: what it keeps, when it writes a recording, what it says about it, and what it never does."""
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DEJAVU_DATA_DIR", tempfile.mkdtemp(prefix="dejavu-box-"))

import black_box  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402

PID = "u1-workshop"
JPEG = b"\xff\xd8 a picture \xff\xd9"


def state(word="printing", head="T1", **more):
    heads = {
        f"T{n}": {
            "temperature": 220.0, "target_temperature": 220.0, "swaps": 5, "swap_retries": 0,
            "swap_errors": 0
        } for n in range(4)
    }
    out = {
        "state": word, "state_message": "", "current_file": "cup.gcode", "progress": 0.4,
        "active_toolhead": head, "toolheads": heads, "bed_temperature": 60.0, "bed_target": 60.0,
        "chamber_temperature": 30.0, "toolhead_position": [1.0, 2.0, 20.0],
        "layer": {"current": 100, "total": 250}, "problems": [], "link_lost": False
    }
    out.update(more)
    return out


class _Now:
    """Runs a thread's work on the spot, so a test never waits."""

    def __init__(self, target=None, args=(), daemon=None, name=None):
        self.run = lambda: target(*args)

    def start(self):
        self.run()


class Watching(unittest.TestCase):
    def setUp(self):
        black_box.forget_printer(PID)
        self.told = []
        self.now = time.time() - 1000
        for patch in (mock.patch.object(black_box.threading, "Thread", _Now),
                      mock.patch.object(black_box.time, "time", lambda: self.now),
                      mock.patch.object(mock_moonraker,
                                        "camera_snapshot",
                                        return_value=(JPEG, "image/jpeg"))):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(black_box.forget_printer, PID)

    def run_for(self, seconds, *args, **more):
        for _ in range(int(seconds * 2)):
            self.now += 0.5
            black_box.watch(PID, state(*args, **more), self.told.append, now=self.now)

    def records(self):
        return black_box.status(PID)["records"]

    def test_a_print_that_ends_well_leaves_nothing(self):
        self.run_for(120)
        self.run_for(30, "complete")
        self.assertEqual((self.records(), self.told), ([], []))
        self.assertIsNone(black_box.status(PID)["recording"])

    def test_a_failure_keeps_the_seconds_before_and_after(self):
        self.run_for(200)
        self.run_for(25, "error")
        rec = black_box.record(PID, self.records()[0]["id"])
        self.assertEqual((rec["kind"], rec["head"], rec["layer"], rec["z"], rec["file"]),
                         ("failed", "T1", 100, 20.0, "cup.gcode"))
        times = [f["t"] for f in rec["frames"]]
        self.assertLess(times[0], -40)
        self.assertGreater(times[-1], 15)
        self.assertGreaterEqual(times[0], -45.5)
        self.assertLessEqual(len(times), 24)
        self.assertLessEqual(len(rec["readings"]), 70)
        self.assertEqual(self.told[0]["type"], "black_box")
        self.assertEqual(black_box.frame(PID, rec["id"], 0), (JPEG, "image/jpeg"))

    def test_a_pause_with_a_code_is_one_recording(self):
        self.run_for(60)
        self.run_for(2, "paused")
        self.run_for(30,
                     "paused",
                     problems=[{"code": "0003-0523-0000-0004", "title": "Filament ran out"}])
        rows = self.records()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["kind"], rows[0]["words"]), ("problem", "Filament ran out"))

    def test_the_same_code_does_not_record_again(self):
        self.run_for(60)
        bad = [{"code": "X-1", "title": "Something"}]
        self.run_for(200, problems=bad)
        self.assertEqual(len(self.records()), 1)

    def test_a_cancel_is_kept_and_not_held_against_a_head(self):
        self.run_for(60)
        self.run_for(25, "ready")
        self.assertEqual(self.records()[0]["kind"], "cancelled")
        self.assertEqual(black_box.status(PID)["stops"], 0)

    def test_a_long_pause_stops_the_pictures(self):
        self.run_for(60)
        self.run_for(25, "paused")
        with mock.patch.object(mock_moonraker,
                               "camera_snapshot",
                               side_effect=AssertionError("no picture is needed")) as eye:
            self.run_for(120, "paused")
            self.assertFalse(eye.called)

    def test_a_camera_that_does_not_answer_still_leaves_the_readings(self):
        with mock.patch.object(mock_moonraker, "camera_snapshot", side_effect=OSError("no camera")):
            self.run_for(60)
            self.run_for(25, "error")
        rec = black_box.record(PID, self.records()[0]["id"])
        self.assertEqual(rec["frames"], [])
        self.assertGreater(len(rec["readings"]), 40)

    def test_switched_off_it_keeps_nothing(self):
        black_box.set_options(PID, on=False)
        self.run_for(60)
        self.run_for(25, "error")
        self.assertEqual(self.records(), [])

    def test_the_module_switch_stops_it_too(self):
        real = modules.is_enabled
        with mock.patch.object(modules, "is_enabled", lambda m: False
                               if m == "black_box" else real(m)):
            self.run_for(60)
            self.run_for(25, "error")
        self.assertEqual(self.records(), [])

    def test_no_pictures_when_the_camera_is_switched_off(self):
        real = modules.is_enabled
        with mock.patch.object(modules, "is_enabled", lambda m: False
                               if m == "camera" else real(m)):
            self.run_for(60)
            self.run_for(25, "error")
        self.assertEqual(self.records()[0]["pictures"], 0)

    def test_the_oldest_goes_and_a_kept_one_stays(self):
        for n in range(black_box.KEPT + 3):
            self.run_for(30)
            self.run_for(25, "error")
            if n == 0:
                black_box.keep(PID, self.records()[0]["id"])
                first = self.records()[0]["id"]
        rows = self.records()
        self.assertEqual(len(rows), black_box.KEPT + 1)
        self.assertIn(first, [r["id"] for r in rows])
        self.assertEqual(black_box.status(PID)["stops"], black_box.KEPT + 3)

    def test_saving_by_hand_does_not_count_as_a_stop(self):
        with self.assertRaises(ValueError):
            black_box.save_now(PID)
        self.run_for(30)
        self.assertEqual(black_box.save_now(PID)["kind"], "asked")
        self.assertEqual(black_box.status(PID)["stops"], 0)

    def test_the_head_that_stops_most_prints(self):
        for head in ("T2", "T2", "T0", "T2"):
            self.run_for(30, head=head)
            self.run_for(25, "error", head=head)
        got = black_box.status(PID)
        self.assertEqual(got["by_head"], {"T0": 1, "T2": 3})
        self.assertEqual(got["pattern"], {"head": "T2", "count": 3, "of": 4})

    def test_a_printer_never_reached_is_left_alone(self):
        self.run_for(60, never_connected=True)
        self.assertIsNone(black_box.status(PID)["recording"])


class TheWords(unittest.TestCase):
    def signs(self, *rows):
        readings = [{"t": t, **black_box.reading(s)} for t, s in rows]
        return " ".join(black_box.signs({"readings": readings}))

    def test_a_steady_print_says_nothing(self):
        self.assertEqual(self.signs((-30, state()), (-1, state())), "")

    def test_a_cold_head_and_bed(self):
        cold = state(bed_temperature=48.0)
        cold["toolheads"]["T1"]["temperature"] = 187.0
        said = self.signs((-30, state()), (-1, cold), (1, state("error")))
        self.assertIn("T1 was 33 °C below its target.", said)
        self.assertIn("The bed was 12 °C below its target.", said)

    def test_a_head_change_just_before(self):
        self.assertIn("changed from T0 to T1 4 s before",
                      self.signs((-30, state(head="T0")), (-4, state()), (-1, state())))
        self.assertNotIn("changed",
                         self.signs((-40, state(head="T0")), (-30, state()), (-1, state())))
        self.assertIn("during a head change", self.signs((-30, state()), (-1, state(head=None))))

    def test_repeated_and_failed_head_changes(self):
        after = state("error")
        after["toolheads"]["T3"]["swap_retries"] = 2
        self.assertIn("2 repeated head changes on T3", self.signs((-30, state()), (2, after)))

    def test_the_link_and_the_first_layers(self):
        said = self.signs((-30, state(link_lost=True)),
                          (-1, state(layer={"current": 1, "total": 250})))
        self.assertIn("connection to the printer dropped", said)
        self.assertIn("first layers", said)


class Example(unittest.TestCase):
    def setUp(self):
        black_box.forget_printer(PID)
        self.addCleanup(black_box.forget_printer, PID)

    def test_a_practice_printer_shows_a_drawn_one(self):
        rec = black_box.example(PID)
        full = black_box.detail(PID, rec["id"])
        self.assertTrue(full["practice"])
        self.assertEqual(len(full["drawn"]), len(full["frames"]))
        self.assertTrue(full["drawn"][0].startswith("<svg"))
        self.assertIn("repeated head change", " ".join(full["signs"]))
        json.dumps(full)

    def test_never_on_a_real_printer(self):
        with mock.patch.object(mock_moonraker, "is_real",
                               return_value=True), self.assertRaises(ValueError):
            black_box.example(PID)

    def test_the_page_to_share_needs_nothing_else_and_escapes(self):
        rec = black_box.example(PID)
        path = os.path.join(black_box._folder(PID, rec["id"]), "record.json")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        data["words"] = data["file"] = "</script><script>alert(1)</script>"
        data["readings"][0]["head"] = "</script><script>alert(2)</script>"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        name, page = black_box.share_page(PID, rec["id"])
        page = page.decode()
        self.assertTrue(name.endswith(".html"))
        self.assertEqual(page.count("<script>"), 1)
        self.assertNotRegex(page, r"https?://(?!www\.w3\.org)")
        self.assertIn("The pictures are drawn", page)

    def test_ids_cannot_leave_the_folder(self):
        for bad in ("", "..", "../..", "20260101-000000/../..", "x", 7):
            with self.assertRaises(ValueError):
                black_box.delete(PID, bad)
        self.assertIsNone(black_box._ID.fullmatch("20260101-000000\n"))


if __name__ == "__main__":
    unittest.main()

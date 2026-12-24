"""
The printer's screen from the computer (backend/screen_remote.py and onprinter/dvscreen/remote.py): Deja Vu1 asks the
screen for a look or for its picture by writing one small file through Moonraker, and the screen copies what it shows
into Moonraker's read-only logs folder while someone watches.

Checked here: a file already there at start-up switches nothing; a new ask switches the look and says so on the screen;
watching starts and ends on the printer's own clock; the copied picture is the screen's own frame; a note whose beat stops
is no longer called live; the routes send the ask through Moonraker's upload and read the answers back from the logs
root; a demo printer sends nothing anywhere; watch-only mode sends nothing. Everything ran against tests/fake_moonraker.py
and a made-up screen.
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "onprinter"))
sys.path.insert(0, HERE)

import mock_moonraker              # noqa: E402
import screen_remote               # noqa: E402
import watch_only                  # noqa: E402
from dvscreen import canvas, remote, settings, sim, ui   # noqa: E402
from test_real_printer import RealPrinterAPI   # noqa: E402

PNG_START = b"\x89PNG\r\n\x1a\n"


def _ask(folder, when, **ask):
    path = os.path.join(folder, remote.ASK_FILE)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(ask, fh)
    os.utime(path, (when, when))
    return path


class PrinterSideCase(unittest.TestCase):
    def setUp(self):
        self.config = tempfile.mkdtemp(prefix="dvremote-config-")
        self.logs = tempfile.mkdtemp(prefix="dvremote-logs-")
        for d in (self.config, self.logs):
            self.addCleanup(shutil.rmtree, d, True)

    def app(self, look="enhanced"):
        st = settings.Settings(None)
        st.set("look", look)
        st.set("welcomed", True)
        app = ui.App(sim.FakeClient(), st, custom_looks=self.config, run_async=False)
        app.update(dict(sim.DEMO))
        return app

    def test_an_ask_already_there_at_start_up_switches_nothing_and_a_new_one_does(self):
        _ask(self.config, 1000.0, id="old", look="dots", live_for=0)
        asks = remote.Remote(self.config, self.logs)
        self.assertIsNone(asks.poll(1001.0))
        # the same file read again is still not news
        self.assertIsNone(asks.poll(1010.0))
        _ask(self.config, 1020.0, id="new", look="timer", live_for=60)
        self.assertEqual(asks.poll(1021.0), "timer")
        self.assertIsNone(asks.poll(1030.0))                     # acted on once
        _ask(self.config, 1040.0, id="new", look="dots", live_for=60)
        # the same id twice is not a second ask
        self.assertIsNone(asks.poll(1041.0))

    def test_watching_runs_on_the_printers_clock_and_is_capped(self):
        asks = remote.Remote(self.config, self.logs)
        asks.poll(500.0)
        _ask(self.config, 1000.0, id="a", live_for=180)
        asks.poll(1001.0)
        self.assertTrue(asks.live(1170.0))
        self.assertFalse(asks.live(1181.0))
        _ask(self.config, 2000.0, id="b", live_for=99999)
        asks.poll(2001.0)
        self.assertFalse(asks.live(2000.0 + remote.LIVE_MAX_S + 1))
        _ask(self.config, 3000.0, id="c", live_for=0)            # Stop watching
        asks.poll(3001.0)
        self.assertFalse(asks.live(3001.0))

    def test_a_watch_asked_for_just_before_a_restart_still_counts(self):
        _ask(self.config, 1000.0, id="a", live_for=180)
        asks = remote.Remote(self.config, self.logs)
        asks.poll(1005.0)
        self.assertTrue(asks.live(1100.0))

    def test_a_broken_or_huge_ask_is_ignored(self):
        asks = remote.Remote(self.config, self.logs)
        asks.poll(1.0)
        path = os.path.join(self.config, remote.ASK_FILE)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        os.utime(path, (10.0, 10.0))
        self.assertIsNone(asks.poll(20.0))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "x", "look": "dots", "pad": "a" * remote.ASK_MAX_BYTES}))
        os.utime(path, (30.0, 30.0))
        self.assertIsNone(asks.poll(40.0))
        self.assertFalse(asks.live(40.0))

    def test_the_copied_picture_is_the_screens_own_frame_and_the_note_beats(self):
        app = self.app()
        cv = canvas.Canvas(app.w, app.h)
        app.render(cv)
        asks = remote.Remote(self.config, self.logs)
        asks.poll(1.0)
        _ask(self.config, 100.0, id="w", live_for=60)
        asks.poll(101.0)
        self.assertTrue(asks.wants_frame(101.0))
        self.assertTrue(asks.write_frame(cv, 101.0))
        self.assertFalse(asks.wants_frame(101.5))               # at most one copy every FRAME_GAP_S
        with open(os.path.join(self.logs, remote.PICTURE), "rb") as fh:
            self.assertEqual(fh.read(), cv.png_bytes())
        self.assertTrue(asks.write_note(101.0, remote.info(app, False), force=True))
        self.assertFalse(asks.write_note(102.0, remote.info(app, False)))   # the beat waits BEAT_S
        self.assertTrue(asks.write_note(105.0, remote.info(app, False)))
        with open(os.path.join(self.logs, remote.NOTE), encoding="utf-8") as fh:
            note = json.load(fh)
        self.assertEqual(note["beat"], 2)
        self.assertEqual(note["look"], "enhanced")
        self.assertIn({"key": "dots", "label": app.looks["dots"]["label"]}, note["looks"])
        # no one watching: nothing is written
        self.assertFalse(asks.write_note(200.0, remote.info(app, False)))

    def test_the_picture_copy_matches_the_old_slow_way_pixel_for_pixel(self):
        cv = canvas.Canvas(7, 3, "bgrx")
        cv.buf = bytearray(range(7 * 3 * 4))
        import struct
        import zlib
        raw = bytearray()
        for y in range(3):
            raw.append(0)
            for x in range(7):
                i = (y * 7 + x) * 4
                raw += bytes((cv.buf[i + 2], cv.buf[i + 1], cv.buf[i]))
        data = cv.png_bytes()
        start = data.index(b"IDAT") + 4
        length = struct.unpack(">I", data[start - 8:start - 4])[0]
        self.assertEqual(zlib.decompress(data[start:start + length]), bytes(raw))

    def test_use_look_switches_says_so_and_clears_the_same_look_waiting_on_the_screen(self):
        app = self.app()
        app.look_inbox = ["dots"]
        app.overlay, app.overlay_arg = "new_look", "dots"
        self.assertTrue(remote.use_look(app, "dots"))
        self.assertEqual(app.settings.get("look"), "dots")
        self.assertEqual(app.look_inbox, [])
        self.assertIsNone(app.overlay)
        self.assertIn("switched to", app.toast[0])
        self.assertFalse(remote.use_look(app, "custom-nothing-here"))
        self.assertEqual(app.settings.get("look"), "dots")
        self.assertTrue(app.toast[2])

    def test_the_logs_folder_comes_from_moonraker_when_it_says(self):
        self.assertEqual(
            remote.logs_folder("/x/printer_data/config/dejavu1",
                               [{"name": "gcodes", "path": "/g"}, {"name": "logs", "path": "/l"}]),
            "/l")
        self.assertEqual(remote.logs_folder("/x/printer_data/config/dejavu1", []),
                         "/x/printer_data/config/logs")


class DatabaseCase(unittest.TestCase):
    """A stock U1 refuses uploads to its config root, so the computer's asks and looks reach the screen through
    Moonraker's database; the screen reads them on a thread of its own (db_step is that thread's one step)."""

    class Client:
        def __init__(self):
            self.kept = {}
            self.down = False

        def db_get(self, namespace, key):
            if self.down:
                return None, None
            if key in self.kept.get(namespace, {}):
                return True, self.kept[namespace][key]
            return False, None

    def setUp(self):
        self.config = tempfile.mkdtemp(prefix="dvremote-config-")
        self.logs = tempfile.mkdtemp(prefix="dvremote-logs-")
        for d in (self.config, self.logs):
            self.addCleanup(shutil.rmtree, d, True)
        self.looks = os.path.join(self.config, "looks")
        self.client = self.Client()
        self.asks = remote.Remote(self.config, self.logs)
        self.asks.attach(self.client, self.looks, start=False)

    def ask(self, **fields):
        self.client.kept.setdefault("dejavu1", {})["remote"] = fields

    def test_an_ask_waiting_at_start_up_is_not_news_and_a_new_id_switches_once(self):
        self.ask(id="old", look="dots", live_for=60)
        self.asks.db_step(100.0)
        self.assertIsNone(self.asks.poll(100.0))
        self.assertFalse(self.asks.live(101.0))
        self.ask(id="new", look="timer", live_for=60)
        self.asks.db_step(110.0)
        self.assertEqual(self.asks.poll(110.0), "timer")
        # counted on the printer's clock from when it was seen
        self.assertTrue(self.asks.live(169.0))
        self.assertFalse(self.asks.live(171.0))
        self.asks.db_step(120.0)
        # the same id read again is not a second ask
        self.assertIsNone(self.asks.poll(120.0))

    def test_nothing_kept_yet_then_a_first_ask_counts(self):
        self.asks.db_step(10.0)
        self.assertIsNone(self.asks.poll(10.0))
        self.ask(id="a", live_for=99999)
        self.asks.db_step(20.0)
        self.asks.poll(20.0)
        self.assertTrue(self.asks.live(20.0 + remote.LIVE_MAX_S - 1))
        self.assertFalse(self.asks.live(20.0 + remote.LIVE_MAX_S + 1))
        self.ask(id="b", live_for=0)                              # Stop watching
        self.asks.db_step(30.0)
        self.asks.poll(30.0)
        self.assertFalse(self.asks.live(30.0))

    def test_a_silent_moonraker_keeps_what_was_read_and_a_strange_answer_is_ignored(self):
        self.asks.db_step(10.0)
        self.asks.poll(10.0)
        self.client.down = True
        self.asks.db_step(20.0)
        self.assertIsNone(self.asks.poll(20.0))
        self.client.down = False
        self.client.kept["dejavu1"] = {"remote": ["not", "an", "ask"]}
        self.asks.db_step(30.0)
        self.assertIsNone(self.asks.poll(30.0))
        self.ask(id="z", look="x" * 81, live_for="soon")
        self.asks.db_step(40.0)
        # a look name too long to be one switches nothing
        self.assertIsNone(self.asks.poll(40.0))
        self.assertFalse(self.asks.live(40.0))

    def test_a_client_without_a_database_changes_nothing(self):
        asks = remote.Remote(self.config, self.logs)
        asks.attach(sim.FakeClient(), self.looks, start=False)
        asks.db_step(1.0)
        self.assertIsNone(asks.poll(1.0))
        self.assertFalse(os.path.exists(self.looks))

    def test_kept_looks_are_copied_checked_and_removed_when_the_computer_forgets_them(self):
        good = json.dumps({"name": "Garage", "bg": "#101010"})
        self.client.kept["dejavu1"] = {"looks": {
            "garage.json": good,
            "../escape.json": good,                    # a path is never a look name
            "broken.json": "{not json",
            "huge.json": json.dumps({"pad": "a" * remote.LOOK_MAX_BYTES}),
            "notes.txt": good,
        }}
        self.asks.db_step(100.0)
        self.assertEqual(sorted(n for n in os.listdir(self.looks) if not n.startswith(".")),
                         ["garage.json"])
        with open(os.path.join(self.looks, "garage.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), good)
        self.assertFalse(os.path.exists(os.path.join(self.config, "escape.json")))
        with open(os.path.join(self.looks, "mine.json"), "w", encoding="utf-8") as fh:
            fh.write(good)                              # a look put there by hand is never removed
        self.client.kept["dejavu1"]["looks"] = {}
        self.asks.db_step(105.0)
        # looks are read every 10 s
        self.assertTrue(os.path.exists(os.path.join(self.looks, "garage.json")))
        self.asks.db_step(111.0)
        self.assertEqual(sorted(n for n in os.listdir(self.looks) if not n.startswith(".")),
                         ["mine.json"])

    def test_the_screens_own_client_reads_moonrakers_database_over_the_wire(self):
        import fake_moonraker
        from dvscreen import moon
        fake = fake_moonraker.FakeMoonraker()
        self.addCleanup(fake.close)
        client = moon.Moonraker(fake.url)
        self.assertEqual(client.db_get("dejavu1", "remote"), (False, None))
        fake.database.setdefault("dejavu1",
                                 {})["remote"] = {"id": "x", "look": "dots", "live_for": 30}
        self.assertEqual(client.db_get("dejavu1", "remote"),
                         (True, {"id": "x", "look": "dots", "live_for": 30}))
        self.assertEqual(
            moon.Moonraker("http://127.0.0.1:9").db_get("dejavu1", "remote"), (None, None))

    def test_the_screen_starts_reading_the_database(self):
        with open(os.path.join(os.path.dirname(HERE), "onprinter", "dvscreen", "__main__.py"),
                  encoding="utf-8") as fh:
            self.assertIn("asks.attach(client", fh.read())
        self.assertTrue(
            hasattr(__import__("dvscreen.moon", fromlist=["Moonraker"]).Moonraker, "db_get"))


class NoteCase(unittest.TestCase):
    def tearDown(self):
        screen_remote._seen.clear()

    def test_a_note_seen_once_is_checking_and_a_moving_beat_is_live_and_a_stopped_one_is_not(self):
        clock = {"t": 100.0}
        with mock.patch.object(screen_remote.time, "monotonic", lambda: clock["t"]):
            first = screen_remote.read_note("p",
                                            json.dumps({"beat": 4, "live_left_s": 100}).encode())
            self.assertEqual((first["live"], first["checking"]), (False, True))
            clock["t"] = 103.0
            moved = screen_remote.read_note("p",
                                            json.dumps({"beat": 5, "live_left_s": 97}).encode())
            self.assertEqual((moved["live"], moved["checking"]), (True, False))
            clock["t"] = 103.0 + screen_remote.BEAT_STALE_S + 1
            stopped = screen_remote.read_note("p",
                                              json.dumps({"beat": 5, "live_left_s": 97}).encode())
            self.assertFalse(stopped["live"])
            self.assertFalse(stopped["checking"])
        self.assertEqual(screen_remote.read_note("p", b"not json"), {
            "seen": False, "live": False, "checking": False, "looks": screen_remote.builtin_looks()
        })

    def test_the_ask_has_a_new_id_each_time_and_a_capped_time(self):
        a, b = (json.loads(screen_remote.ask_body("dots", 99999)) for _ in range(2))
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual((a["look"], a["live_for"]), ("dots", screen_remote.MAX_WATCH_S))
        self.assertNotIn("look", json.loads(screen_remote.ask_body(None, 0)))

    def test_a_look_name_that_isnt_one_is_refused(self):
        self.assertEqual(screen_remote.check_look("dots"), "dots")
        self.assertEqual(screen_remote.check_look("custom-garage"), "custom-garage")
        for bad in ("", "../x", "custom-../x", "x" * 100, None):
            with self.assertRaises(ValueError):
                screen_remote.check_look(bad)


class RoutesCase(RealPrinterAPI):
    def setUp(self):
        super().setUp()
        screen_remote._seen.clear()
        watch_only.reset()
        self.addCleanup(watch_only.reset)

    def test_watch_and_use_go_through_moonrakers_database_and_answers_come_from_the_logs_folder(
            self):
        status, body = self.request("/api/screen-remote/ask?printer=" + self.pid,
                                    {"look": "dots", "seconds": 180})
        self.assertEqual(status, 200, body)
        self.assertEqual((body["look"], body["watch_s"]), ("dots", 180))
        ask = self.fake.database["dejavu1"]["remote"]
        self.assertEqual((ask["look"], ask["live_for"]), ("dots", 180))
        # A stock U1 refuses uploads to its settings folder: nothing went there (the 19 December 2026 409 "Bad Request").
        self.assertEqual(self.fake.config_files, {})
        status, state = self.request("/api/screen-remote?printer=" + self.pid)
        self.assertEqual((status, state["seen"], state["live"]), (200, False, False))
        status, _ = self.request("/api/screen-remote/picture?printer=" + self.pid)
        self.assertEqual(status, 404)
        self.fake.logs_files["dejavu1-screen.json"] = json.dumps({
            "beat": 1, "live_left_s": 170, "look": "dots",
            "looks": [{"key": "dots", "label": "Dots"}]
        }).encode()
        self.fake.logs_files["dejavu1-screen.png"] = PNG_START + b"rest"
        self.assertTrue(self.request("/api/screen-remote?printer=" + self.pid)[1]["checking"])
        self.fake.logs_files["dejavu1-screen.json"] = json.dumps({
            "beat": 2, "live_left_s": 167, "look": "dots"
        }).encode()
        state = self.request("/api/screen-remote?printer=" + self.pid)[1]
        self.assertEqual((state["live"], state["look"]), (True, "dots"))
        status, picture = self.request("/api/screen-remote/picture?printer=" + self.pid)
        self.assertEqual((status, picture), (200, PNG_START + b"rest"))

    def test_bring_it_back_leaves_a_fresh_id_for_the_watcher_on_the_printer(self):
        status, body = self.request("/api/screen-remote/back?printer=" + self.pid, {})
        self.assertEqual((status, body.get("asked")), (200, True))
        first = self.fake.database["dejavu1"]["back"]["id"]
        self.request("/api/screen-remote/back?printer=" + self.pid, {})
        self.assertNotEqual(self.fake.database["dejavu1"]["back"]["id"], first)
        self.assertEqual(self.fake.config_files, {})

    def test_a_made_up_look_name_is_refused_before_anything_is_sent(self):
        status, body = self.request("/api/screen-remote/ask?printer=" + self.pid,
                                    {"look": "../../etc"})
        self.assertEqual(status, 400, body)
        self.assertNotIn("dejavu1", self.fake.database)

    def test_the_connection_log_comes_from_the_logs_folder_newest_first(self):
        status, body = self.request("/api/screen-remote/network-log?printer=" + self.pid)
        self.assertEqual((status, body["found"], body["lines"]), (200, False, []))
        self.fake.logs_files["dejavu1-network.log"] = (
            b"2026-12-19 09:00:00 On Wi-Fi at 192.168.1.5.\n\n"
            b"2026-12-19 09:05:00 Wi-Fi dropped (the service says SCANNING).\n")
        status, body = self.request("/api/screen-remote/network-log?printer=" + self.pid)
        self.assertEqual(status, 200, body)
        self.assertEqual([r["words"] for r in body["lines"]],
                         ["Wi-Fi dropped (the service says SCANNING).", "On Wi-Fi at 192.168.1.5."])
        self.assertEqual(body["lines"][0]["at"], "2026-12-19 09:05:00")

    def test_watch_only_sends_nothing(self):
        watch_only.set_on(True)
        status, _ = self.request("/api/screen-remote/ask?printer=" + self.pid, {"seconds": 180})
        self.assertNotEqual(status, 200)
        self.assertEqual(self.fake.database, {})


class DemoCase(unittest.TestCase):
    def test_a_demo_printer_gets_the_screens_own_drawing_and_nothing_is_sent(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)
        self.assertEqual(mock_moonraker.screen_remote_ask("timer", 180)["demo"], True)
        state = mock_moonraker.screen_remote_state()
        self.assertEqual((state["demo"], state["look"], state["live"]), (True, "timer", True))
        self.assertTrue(mock_moonraker.screen_remote_picture().startswith(PNG_START))
        mock_moonraker.screen_remote_ask(None, 0)
        self.assertFalse(mock_moonraker.screen_remote_state()["live"])


class WholeLoopCase(unittest.TestCase):
    """The screen's real main loop, with a stand-in framebuffer and printer: a watch asked for before it started copies
    the frame it shows, a new ask switches its look, and the copy stops when the watch ends."""

    def test_the_main_loop_answers_a_watch_and_a_look(self):
        from dvscreen import __main__ as main
        work = tempfile.mkdtemp(prefix="dvremote-loop-")
        self.addCleanup(shutil.rmtree, work, True)
        config, logs = os.path.join(work, "config", "dejavu1"), os.path.join(work, "config", "logs")
        os.makedirs(config)
        flag = os.path.join(work, "use-stock")
        shown = []

        class FB:
            w, h, order = 480, 320, "bgrx"

            def __init__(self, _path):
                pass

            def show(self, cv):
                shown.append(bytes(cv.buf[:16]))

            def close(self):
                pass

        class Light:
            def power(self, _on):
                pass

            def level(self, _v):
                pass

        class Client(sim.FakeClient):
            def __init__(self, *_a, **_k):
                super().__init__()

            def roots(self):
                return [{"name": "logs", "path": logs}]

        class Poller:
            def __init__(self, *_a, **_k):
                import threading
                self.stop_flag, self.kick, self.fast, self.asleep = (
                    threading.Event(),
                    threading.Event(),
                    False,
                    False,
                )

            def start(self):
                pass

        loops = {"n": 0}
        real_sleep = __import__("time").sleep

        def step(_s):
            loops["n"] += 1
            if loops["n"] == 3:
                _ask(config, __import__("time").time(), id="two", look="timer", live_for=60)
            if loops["n"] >= 12:
                with open(flag, "w") as fh:
                    fh.write("test\n")
            real_sleep(0.01)

        def no_touch(*_a, **_k):
            raise OSError("no touch screen here")

        _ask(config, __import__("time").time(), id="one", live_for=60)
        with mock.patch.object(main, "STOCK_FLAG", flag), mock.patch.object(
            main, "HEARTBEAT", ""
        ), mock.patch.object(main, "claim_screen", lambda: open(os.devnull)), mock.patch.object(
            main, "stop_with_parent", lambda: False
        ), mock.patch.object(main.device, "Framebuffer", FB), mock.patch.object(
            main.device, "Touch", no_touch
        ), mock.patch.object(main.device, "Backlight", Light), mock.patch.object(
            main.moon, "Moonraker", Client
        ), mock.patch.object(main.moon, "Poller", Poller), mock.patch.object(
            main.time, "sleep", step
        ), mock.patch.object(remote, "POLL_S", 0.0), mock.patch.object(
            remote, "FRAME_GAP_S", 0.0
        ), mock.patch.object(remote, "BEAT_S", 0.0), mock.patch.dict(
            os.environ, {"DEJAVU_PARENT": ""}
        ):
            code = main.run(config)
        self.assertEqual(code, 3)
        with open(os.path.join(logs, remote.PICTURE), "rb") as fh:
            self.assertTrue(fh.read().startswith(PNG_START))
        with open(os.path.join(logs, remote.NOTE), encoding="utf-8") as fh:
            note = json.load(fh)
        self.assertEqual(note["look"], "timer")
        self.assertGreater(note["beat"], 1)
        with open(os.path.join(config, "screen.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["look"], "timer")
        self.assertTrue(shown)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class NetworkLogCase(unittest.TestCase):
    def test_lines_are_read_newest_first_capped_and_cut(self):
        raw = "".join("2026-12-19 10:%02d:00 line %d\n" % (i % 60, i)
                      for i in range(300)) + "no stamp here\n" + "x" * 900
        got = screen_remote.read_network_log(raw.encode())
        self.assertEqual(len(got["lines"]), screen_remote.MAX_LOG_LINES)
        self.assertEqual(got["lines"][0], {"at": None, "words": "x" * screen_remote.MAX_LOG_WORDS})
        self.assertEqual(got["lines"][1], {"at": None, "words": "no stamp here"})
        self.assertEqual(got["lines"][2]["words"], "line 299")
        self.assertEqual(screen_remote.read_network_log(None), {"found": False, "lines": []})
        self.assertEqual(
            screen_remote.read_network_log(b"\xff\xfe bad bytes")["lines"][0]["at"], None)

    def test_a_demo_printer_gets_a_labelled_log(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)
        got = mock_moonraker.screen_network_log()
        self.assertTrue(got["demo"])
        self.assertTrue(got["lines"] and all(r["at"] for r in got["lines"]))


class PageCase(unittest.TestCase):
    """The card in the Printer screen place, run in Node with a tiny stand-in page."""

    RUNNER = r"""
const fs = require('fs'), vm = require('vm');
const calls = [];
const nodes = {};
const handlers = {};
const node = id => nodes[id] || (nodes[id] = {
  id, hidden: id === 'ps-live-img', dataset: {}, textContent: '', innerHTML: '', attrs: {},
  addEventListener(n, f) { handlers[id + ':' + n] = f; }, setAttribute(k, v) { this.attrs[k] = v; },
  scrollIntoView() {}
});
const listeners = {};
let note = { seen: true, live: false, checking: true, look: 'enhanced', looks: [{ key: 'enhanced', label: 'Enhanced' }, { key: 'dots', label: 'Dots' }], frames: 1 };
const ctx = {
  calls, nodes, console, Object, Math, String, encodeURIComponent, Date,
  setTimeout: () => 0, clearTimeout() {},
  getJSON: async url => { calls.push('GET ' + url); return note; },
  postJSON: async (url, body) => { calls.push('POST ' + url + ' ' + JSON.stringify(body)); return { ok: true, body: { asked: true } }; },
  api: p => p, esc: s => String(s).replace(/</g, '&lt;'), demoOn: false, toast: m => calls.push('TOAST ' + m),
  I18n: { t: (s, v) => s.replace(/\{(\w+)\}/g, (m, k) => (v && k in v ? v[k] : m)) },
  document: {
    visibilityState: 'visible', body: { dataset: { tab: 'screen' } },
    documentElement: { classList: { contains: () => false } },
    getElementById: id => node(id), addEventListener() {}
  }
};
ctx.window = { addEventListener: (n, f) => { (listeners[n] = listeners[n] || []).push(f); }, I18n: ctx.I18n };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[process.argv.length - 1], 'utf8'), ctx);
const tick = () => new Promise(r => setImmediate(r));
(async () => {
  const out = { atStart: calls.slice() };
  await handlers['ps-live-watch:click']();
  await tick(); await tick();
  out.afterWatch = calls.slice();
  out.sayChecking = nodes['ps-live-say'].textContent;
  out.pressed = nodes['ps-live-watch'].attrs['aria-pressed'];
  out.picture = nodes['ps-live-img'].src || '';
  out.list = nodes['ps-look-list'].innerHTML;
  note = Object.assign({}, note, { live: true, checking: false, picture_age_s: 4, frames: 2 });
  await ctx.ScreenRemote.wire(); await tick();
  calls.length = 0;
  await handlers['ps-look-list:click']({ target: { closest: () => ({ dataset: { psLook: 'dots' } }) } });
  await tick(); await tick();
  out.afterPick = calls.slice();
  await handlers['ps-live-watch:click']();
  await tick();
  out.afterStop = calls.slice(-1);
  out.sayStopped = nodes['ps-live-say'].textContent;
  console.log(JSON.stringify(out));
})();
"""

    def test_nothing_is_asked_until_watch_and_a_pick_asks_for_that_look(self):
        import subprocess
        script = os.path.join(os.path.dirname(HERE), "frontend", "screen-remote.js")
        with open(script, encoding="utf-8") as fh:
            source = fh.read()
        got = subprocess.run([
            "node", "-e",
            self.RUNNER.replace("ctx.ScreenRemote.wire()", "Promise.resolve()"), "--", script
        ],
                             stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,
                             universal_newlines=True,
                             timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr)
        out = json.loads(got.stdout.strip().splitlines()[-1])
        # Opening the place reads the connection log once (a file read, nothing asked of the screen) and whether this
        # computer can play videos on the printer (its own tools, nothing asked of the printer), and lists the looks (a read of
        # the screen's last note); the screen is asked for nothing until Watch
        self.assertEqual(out["atStart"], [
            "GET /api/screen-remote/network-log", "GET /api/screen-video", "GET /api/screen-remote"
        ])
        self.assertEqual(out["afterWatch"][3:5],
                         ['POST /api/screen-remote/ask {"seconds":180}', "GET /api/screen-remote"])
        self.assertEqual(out["sayChecking"], "Asking the printer\u2019s screen\u2026")
        self.assertEqual(out["pressed"], "true")
        self.assertEqual(out["picture"], "/api/screen-remote/picture?n=1")
        self.assertIn('data-ps-look="dots"', out["list"])
        self.assertIn('aria-pressed="true"', out["list"])
        self.assertIn('POST /api/screen-remote/ask {"look":"dots","seconds":180}', out["afterPick"])
        # The printer keeps only the newest ask, so one sent right after a pick still names the look
        self.assertEqual(out["afterStop"],
                         ['POST /api/screen-remote/ask {"look":"dots","seconds":0}'])
        self.assertIn("Not watching", out["sayStopped"])
        # no inline handlers in markup the script builds
        self.assertNotRegex(source, r"\son[a-z]+=")
        self.assertNotIn("innerHTML = `${", source.replace(" ", ""))

    def test_the_card_sits_in_the_printer_screen_place_with_no_inline_handlers(self):
        with open(os.path.join(os.path.dirname(HERE), "frontend", "index.html"),
                  encoding="utf-8") as fh:
            page = fh.read()
        panel = page[page.index('<section id="tab-screen"'):page.index('<section id="tab-studio"')]
        for needed in ('id="ps-live"', 'id="ps-live-watch"', 'id="ps-live-img"',
                       'id="ps-look-list"', 'id="ps-live-say"'):
            self.assertIn(needed, panel)
        self.assertLess(panel.index('id="ps-live"'),
                        panel.index("How to get Snapmaker's screen back"))
        self.assertLess(page.index('src="screen-setup.js"'), page.index('src="screen-remote.js"'))
        self.assertNotRegex(panel, r"\son[a-z]+=")


if __name__ == "__main__":
    unittest.main()

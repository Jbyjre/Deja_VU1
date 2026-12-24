"""The printer's screen stays on the printer: a surprise inside a page, a button, the touch panel, the reading thread or
the connection to Moonraker is written down in plain words and the screen carries on, instead of the program ending and the
printer falling back to Snapmaker's screen."""

import http.server
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))
sys.path.insert(0, HERE)

from dvscreen import canvas, loop as loop_mod, moon, remote, safety, settings, sim, ui, watch  # noqa: E402

STATUS = {
    "print_stats": {"state": "standby"}, "heater_bed": {"temperature": 30.0, "target": 0},
    "extruder": {"temperature": 30.0, "target": 0},
    "toolhead": {"extruder": "extruder", "homed_axes": "xyz"}, "webhooks": {"state": "ready"}
}


def idle():
    return next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle")


class Panel:
    """A stand-in for the touch panel."""

    def __init__(self):
        self.queue = []
        self.broken = False

    def wait(self, _timeout):
        if self.broken:
            raise OSError("the touch panel went away")
        return bool(self.queue)

    def events(self):
        got, self.queue = self.queue, []
        return got


class Screen:
    """A stand-in for the screen device."""

    def __init__(self):
        self.shown = 0
        self.broken = False

    def show(self, _cv):
        if self.broken:
            raise OSError("the screen device went away")
        self.shown += 1


class Light:
    def power(self, _on):
        pass

    def level(self, _v):
        pass


class Quiet:
    """A client that answers nothing; the reader thread asks it and gets silence."""
    needs_key = False
    problem = "unreachable"
    detail = ""

    def query(self):
        return {}


class Silent(Quiet):
    """A client whose answer never comes (until the test lets go), so the reader thread leaves the screen's state alone."""

    def __init__(self):
        self.release = threading.Event()

    def query(self):
        self.release.wait(30)
        return {}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.trouble = safety.Trouble(os.path.join(self.tmp, safety.TROUBLE_FILE))
        self.st = settings.Settings(None)
        # the first-start hello would cover the pages
        self.st.set("welcomed", True)
        self.app = ui.App(sim.FakeClient(), self.st, run_async=False)
        self.app.trouble = self.trouble
        self.app.update(idle())
        self.fb, self.panel, self.client = Screen(), Panel(), Silent()
        self.asks = remote.Remote(self.tmp, self.tmp)
        self.flag = os.path.join(self.tmp, "use-stock")
        self.loop = loop_mod.Loop(self.app,
                                  self.st,
                                  self.fb,
                                  canvas.Canvas(480, 320),
                                  self.panel,
                                  Light(),
                                  self.client,
                                  self.asks,
                                  watch.Heartbeat(None),
                                  watch.CornerHold(480, 320),
                                  self.trouble,
                                  self.flag,
                                  nap=lambda _s: None)
        self.addCleanup(self.stop_reader)

    def stop_reader(self):
        self.client.release.set()
        self.loop.poller.stop_flag.set()
        self.loop.poller.kick.set()

    def press(self, x, y, now=1.0):
        self.loop.one_touch("down", x, y, now)
        self.loop.one_touch("up", x, y, now)


class TroubleNotes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = os.path.join(self.tmp, safety.TROUBLE_FILE)

    def lines(self):
        with open(self.path, encoding="utf-8") as fh:
            return fh.read().count("\n")

    def test_a_surprise_is_written_in_one_plain_line_with_where_it_happened(self):
        t = safety.Trouble(self.path)
        try:
            {}["bed"]
        except KeyError as exc:
            said = t.note("drawing the screen", exc)
        self.assertIn("KeyError", said)
        self.assertIn("test_screen_safety.py", said)
        with open(self.path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("drawing the screen: KeyError", lines[0])

    def test_the_same_surprise_over_and_over_is_written_once_a_minute(self):
        clock = {"t": 1000.0}
        t = safety.Trouble(self.path, clock=lambda: clock["t"])
        for _ in range(50):
            t.note("drawing the screen", words="KeyError: 'bed'")
            clock["t"] += 0.1
        self.assertEqual(self.lines(), 1)
        self.assertEqual((t.count, t.repeats), (50, 49))
        clock["t"] += safety.SAME_QUIET_S
        t.note("drawing the screen", words="KeyError: 'bed'")
        self.assertEqual(self.lines(), 2)

    def test_the_file_never_grows_past_its_limit_and_keeps_the_newest_lines(self):
        t = safety.Trouble(self.path)
        for i in range(2000):
            t.note("job %d" % i, words="x" * 80)
        size = os.path.getsize(self.path)
        self.assertLess(size, safety.LOG_MAX + 200)
        with open(self.path, encoding="utf-8") as fh:
            self.assertIn("job 1999", fh.read())

    def test_a_folder_that_cannot_be_written_never_raises(self):
        t = safety.Trouble(os.path.join(self.tmp, "no", "such", "folder", "x.log"))
        t.note("drawing the screen", words="KeyError: 'bed'")
        self.assertEqual(t.last(), ("drawing the screen", "KeyError: 'bed'"))

    def test_attempt_gives_back_the_answer_or_the_surprise_never_an_error(self):
        t = safety.Trouble()
        self.assertEqual(safety.attempt(t, "adding", lambda a, b: a + b, 2, 3), (True, 5))
        self.assertEqual(safety.attempt(t, "dividing", lambda: 1 / 0), (False, None))
        self.assertIn("ZeroDivisionError", t.last()[1])

    def test_a_thread_that_meets_a_surprise_says_so_instead_of_ending_unseen(self):
        t = safety.Trouble()
        done = threading.Event()

        def job():
            done.set()
            raise RuntimeError("boom")
        th = threading.Thread(target=safety.shielded(t, "a background job", job))
        th.start()
        th.join(5)
        self.assertTrue(done.is_set())
        self.assertIn("RuntimeError: boom", t.last()[1])


class ThePageIsDroppedNotTheScreen(Base):
    def test_a_page_that_cannot_be_drawn_sends_the_screen_home_and_says_so(self):
        self.app.page = "files"
        with mock.patch.object(self.app, "page_files", side_effect=KeyError("bed")):
            self.assertTrue(self.loop.paint())
        self.assertEqual(self.app.page, "home")
        self.assertIn("hit a problem", self.app.toast[0])
        # shown as a problem, not as good news
        self.assertTrue(self.app.toast[2])
        self.assertEqual(self.fb.shown, 1)
        self.assertIn("drawing the screen", self.trouble.last()[0])

    def test_when_home_fails_too_a_plain_page_with_two_buttons_is_drawn(self):
        with mock.patch.object(self.app, "page_home", side_effect=TypeError("None")):
            self.assertTrue(self.loop.paint())
        actions = [h[4] for h in self.app.hits]
        self.assertEqual(sorted(actions), ["retry", "snapmaker_yes"])
        self.assertFalse(self.app.dirty)

    def test_try_again_draws_the_screen_again_and_the_other_button_asks_for_snapmakers(self):
        with mock.patch.object(self.app, "page_home", side_effect=TypeError("None")):
            self.loop.paint()
        retry = next(h for h in self.app.hits if h[4] == "retry")
        shown = self.fb.shown
        self.press(retry[0] + 5, retry[1] + 5)
        self.assertTrue(self.app.dirty)
        # home draws again now that nothing breaks it
        self.assertTrue(self.loop.paint())
        self.assertEqual(self.fb.shown, shown + 1)
        self.assertEqual(self.app.hits and "retry" in [h[4] for h in self.app.hits], False)
        with mock.patch.object(self.app, "page_home", side_effect=TypeError("None")):
            self.loop.paint()
            ask = next(h for h in self.app.hits if h[4] == "snapmaker_yes")
            self.press(ask[0] + 5, ask[1] + 5)
        self.assertEqual(self.app.exit_code, 3)

    def test_the_problem_page_fits_the_screen_and_shows_what_went_wrong(self):
        cv = canvas.Canvas(480, 320)
        self.app.render_trouble(cv, "KeyError: 'bed' (ui_stock_pages.py:120)")
        for x, y, w, h, _a, _b in self.app.hits:
            self.assertTrue(0 <= x and x + w <= 480 and 0 <= y and y + h <= 320)
        self.assertEqual(len(self.app.hits), 2)

    def test_a_button_that_fails_is_skipped_with_a_note_and_the_screen_goes_on(self):
        self.app.render(canvas.Canvas(480, 320))
        x, y, w, h, action, arg = self.app.hits[0]
        with mock.patch.object(self.app, "act", side_effect=ValueError("bad button")):
            self.panel.queue = [("down", x + 2, y + 2), ("up", x + 2, y + 2)]
            self.assertIsNone(self.loop.step())
        self.assertIn("button hit a problem", self.app.toast[0])
        self.assertIn("handling a touch", [n[1] for n in self.trouble.recent])

    def test_a_surprise_in_the_clock_or_the_computers_asks_does_not_stop_a_pass(self):
        with mock.patch.object(self.app, "tick", side_effect=RuntimeError("tick")), \
                mock.patch.object(self.asks, "poll", side_effect=OSError("asks")):
            self.assertIsNone(self.loop.step())
        wheres = [n[1] for n in self.trouble.recent]
        self.assertIn("the screen's clock", wheres)
        self.assertIn("the computer's asks", wheres)


class OnlyAScreenThatCannotDrawEndsItself(Base):
    def test_a_screen_device_that_refuses_every_picture_ends_the_screen_for_a_fresh_copy(self):
        self.fb.broken = True
        code = None
        for _ in range(safety.PASSES_BEFORE_STOP + 5):
            self.app.dirty = True
            code = self.loop.step()
            if code is not None:
                break
        self.assertEqual(code, safety.CRASH_EXIT)

    def test_one_good_picture_sets_the_count_back_to_nothing(self):
        self.fb.broken = True
        for _ in range(safety.PASSES_BEFORE_STOP - 2):
            self.app.dirty = True
            self.assertIsNone(self.loop.step())
        self.fb.broken = False
        self.app.dirty = True
        self.assertIsNone(self.loop.step())
        self.assertEqual(self.loop.streaks["draw"].n, 0)

    def test_a_touch_panel_that_stays_broken_ends_the_screen_but_a_blip_does_not(self):
        self.panel.broken = True
        for _ in range(safety.PASSES_BEFORE_STOP - 1):
            self.assertIsNone(self.loop.step())
        self.panel.broken = False
        self.assertIsNone(self.loop.step())
        self.panel.broken = True
        code = None
        for _ in range(safety.PASSES_BEFORE_STOP + 2):
            code = self.loop.step()
            if code is not None:
                break
        self.assertEqual(code, safety.CRASH_EXIT)


class EndingOnPurpose(Base):
    def test_snapmakers_screen_asked_for_from_a_phone_or_the_computer_ends_with_3(self):
        with open(self.flag, "w") as fh:
            fh.write("asked\n")
        self.assertEqual(self.loop.step(), 3)

    def test_a_stop_signal_and_a_gone_keeper_end_the_screen_quietly(self):
        self.loop.stop_code = 0
        self.assertEqual(self.loop.step(), 0)
        self.loop.stop_code = None
        self.loop.gone = lambda: True
        self.assertEqual(self.loop.step(), 0)

    def test_the_button_for_snapmakers_screen_ends_with_3(self):
        self.app.exit_code = 3
        self.assertEqual(self.loop.step(), 3)


class TheReaderIsKeptAlive(Base):
    def test_a_reader_thread_that_ended_is_replaced_and_it_is_written_down(self):
        old = self.loop.poller
        old.stop_flag.set()
        old.kick.set()
        self.client.release.set()
        old.join(5)
        self.assertFalse(old.is_alive())
        self.loop.keep_reader_alive()
        self.assertIsNot(self.loop.poller, old)
        self.assertTrue(self.loop.poller.is_alive())
        self.assertIn("printer reader", self.trouble.last()[0])

    def test_a_reader_that_went_quiet_is_replaced_and_keeps_its_last_reading(self):
        old = self.loop.poller
        old.good = ({"connected": True}, 1.0)
        old.beat -= safety.PASSES_BEFORE_STOP * 10 + loop_mod.POLLER_STALL_S
        self.loop.keep_reader_alive()
        self.assertIsNot(self.loop.poller, old)
        self.assertEqual(self.loop.poller.good, old.good)
        self.assertTrue(old.stop_flag.is_set())

    def test_a_healthy_reader_is_left_alone(self):
        old = self.loop.poller
        self.loop.keep_reader_alive()
        self.assertIs(self.loop.poller, old)


class ThePollerSurvives(unittest.TestCase):
    def poller(self, client, **kw):
        p = moon.Poller(client, **kw)
        p.interval = lambda: 0.01
        self.addCleanup(lambda: (p.stop_flag.set(), p.kick.set()))
        return p

    def wait_for(self, check, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return True
            time.sleep(0.01)
        return False

    def test_an_answer_the_screen_cannot_make_sense_of_is_told_in_words_not_a_dead_thread(self):
        class Odd(Quiet):
            def query(self):
                # a string where the printer always sends an object
                return {"print_stats": "oops"}
        t = safety.Trouble()
        p = self.poller(Odd(), trouble=t)
        got = p.step()
        self.assertEqual((got["connected"], got["why"]), (False, "reading"))
        self.assertIn("reading the printer's answer", t.last()[0])

    def test_a_screen_that_cannot_take_a_reading_in_does_not_stop_the_reader(self):
        t = safety.Trouble()

        def broken(_new):
            raise RuntimeError("the page broke")

        class Fine(Quiet):
            def query(self):
                return STATUS
        p = self.poller(Fine(), on_change=broken, trouble=t)
        self.assertTrue(p.step()["connected"])
        self.assertIn("taking in a new reading", t.last()[0])

    def test_the_thread_itself_goes_on_after_an_unexpected_error_in_a_pass(self):
        class Flaky(Quiet):
            calls = 0

            def query(self):
                Flaky.calls += 1
                if Flaky.calls == 1:
                    raise RuntimeError("boom")
                return STATUS
        t = safety.Trouble()
        p = self.poller(Flaky(), trouble=t)
        p.start()
        self.assertTrue(self.wait_for(lambda: p.state.get("connected")))
        self.assertTrue(p.is_alive())
        self.assertIn("RuntimeError: boom", t.last()[1])


class TheConnectionSaysWhatIsWrong(unittest.TestCase):
    def serve(self, handler_body):
        """A one-answer server on a spare port; handler_body(sock) writes the raw reply."""
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        self.addCleanup(srv.close)

        def run():
            while True:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    return
                try:
                    conn.recv(65536)
                    handler_body(conn)
                except OSError:
                    pass
                finally:
                    conn.close()
        threading.Thread(target=run, daemon=True).start()
        return "http://127.0.0.1:%d" % srv.getsockname()[1]

    def test_nothing_listening_is_unreachable(self):
        spare = socket.socket()
        spare.bind(("127.0.0.1", 0))
        port = spare.getsockname()[1]
        spare.close()
        c = moon.Moonraker("http://127.0.0.1:%d" % port, timeout=1.0)
        self.assertEqual(c.query(), {})
        self.assertEqual(c.problem, "unreachable")

    def test_klipper_not_connected_to_moonraker_is_its_own_reason(self):
        body = b'{"error": {"code": 503, "message": "Klippy Host not connected"}}'
        base = self.serve(lambda s: s.sendall(
            b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\n"
            b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body))
        c = moon.Moonraker(base, timeout=2.0)
        self.assertEqual(c.query(), {})
        self.assertEqual((c.problem, c.needs_key, c.detail), ("klipper", False, "HTTP 503"))

    def test_a_printer_that_wants_a_key_is_its_own_reason(self):
        base = self.serve(lambda s: s.sendall(
            b"HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"))
        c = moon.Moonraker(base, timeout=2.0)
        self.assertEqual(c.query(), {})
        self.assertEqual((c.problem, c.needs_key), ("key", True))

    def test_an_answer_that_is_not_json_is_a_reply_problem(self):
        base = self.serve(lambda s: s.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\nConnection: close\r\n\r\n<html>"))
        c = moon.Moonraker(base, timeout=2.0)
        self.assertEqual(c.query(), {})
        self.assertEqual(c.problem, "reply")

    def test_an_answer_cut_off_half_way_does_not_raise_and_does_not_end_the_reader(self):
        base = self.serve(lambda s: s.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\nConnection: close\r\n\r\n{\"res"))
        c = moon.Moonraker(base, timeout=2.0)
        # http.client.IncompleteRead is not an OSError
        self.assertEqual(c.query(), {})
        self.assertIn(c.problem, ("unreachable", "reply"))
        p = moon.Poller(c)
        self.assertFalse(p.step()["connected"])

    def test_the_reason_reaches_the_screens_state_once_the_grace_is_over(self):
        base = self.serve(lambda s: s.sendall(
            b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"))
        p = moon.Poller(moon.Moonraker(base, timeout=2.0))
        got = p.step()
        self.assertEqual((got["connected"], got["why"], got["detail"]),
                         (False, "klipper", "HTTP 503"))

    def test_a_working_stand_in_printer_clears_the_reason(self):
        import fake_moonraker
        fake = fake_moonraker.FakeMoonraker()
        self.addCleanup(fake.close)
        c = moon.Moonraker(fake.url)
        self.assertTrue(c.query())
        self.assertEqual((c.problem, c.detail), ("", ""))
        fake.klippy_state = "disconnected"
        self.assertEqual(c.query(), {})
        self.assertEqual(c.problem, "klipper")
        fake.klippy_state = "ready"
        self.assertTrue(c.query())
        self.assertEqual(c.problem, "")


class TheProgramWritesDownAFailedStart(unittest.TestCase):
    def test_a_missing_screen_device_ends_the_start_with_a_line_in_the_trouble_file(self):
        from dvscreen import __main__ as program
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        with open(os.path.join(tmp, "screen.json"), "w") as fh:
            fh.write('{"fb": "/nonexistent/fb9"}')
        null = open(os.devnull)
        self.addCleanup(null.close)
        with mock.patch.object(program, "claim_screen",
                               lambda: null), mock.patch.object(program.traceback, "print_exc"):
            self.assertEqual(program.main(["--config", tmp]), 1)
        with open(os.path.join(tmp, safety.TROUBLE_FILE), encoding="utf-8") as fh:
            self.assertIn("starting up", fh.read())


if __name__ == "__main__":
    unittest.main()

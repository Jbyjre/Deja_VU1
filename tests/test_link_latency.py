"""
How fast the printer answers, and "try again now".

The delay shown on the connection orb is measured, never guessed: the time a WebSocket ping takes to come back as a pong, and the time a
quick question to the printer takes. A simulated printer has no network link and shows no delay. Nothing here reaches a real printer;
`fake_moonraker.py` stands in for Moonraker.
"""
import json
import os
import sys
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)
import mock_moonraker                      # noqa: E402
import moonraker_client as mc              # noqa: E402
from test_moonraker_client import WireTest, wait_for   # noqa: E402
from test_security import Served                       # noqa: E402


class TheMiddleOfRecentTimes(unittest.TestCase):
    def client(self):
        return mc.MoonrakerPrinter("p1", "Test U1", "http://127.0.0.1:9")

    def test_nothing_timed_says_none_not_zero(self):
        self.assertIsNone(self.client().latency())

    def test_the_middle_of_an_odd_and_an_even_number_of_samples(self):
        p = self.client()
        for ms in (30, 10, 20):
            p._note_rtt(ms)
        got = p.latency()
        self.assertEqual((got["ms"], got["best_ms"], got["worst_ms"], got["samples"]),
                         (20, 10, 30, 3))
        p._note_rtt(100)
        self.assertEqual(p.latency()["ms"], 25)                     # 20 and 30

    def test_one_slow_answer_does_not_move_the_middle(self):
        p = self.client()
        for ms in (12, 14, 13, 15, 12, 2000):
            p._note_rtt(ms)
        self.assertLess(p.latency()["ms"], 20)
        self.assertEqual(p.latency()["worst_ms"], 2000)

    def test_old_samples_age_out(self):
        p = self.client()
        p._note_rtt(500)
        self.assertEqual(p.latency()["samples"], 1)
        self.assertIsNone(p.latency(now=time.monotonic() + p.RTT_WINDOW + 1))

    def test_impossible_figures_are_dropped(self):
        p = self.client()
        for bad in (None, -5, 60000, 10 ** 9):
            p._note_rtt(bad)
        self.assertIsNone(p.latency())

    def test_only_quick_questions_are_counted(self):
        self.assertIn("printer.objects.query", mc.MoonrakerPrinter.RTT_METHODS)
        for slow in ("printer.gcode.script", "server.files.list", "server.history.list",
                     "server.files.metadata"):
            self.assertNotIn(slow, mc.MoonrakerPrinter.RTT_METHODS)

    def test_the_wait_before_the_next_try_ends_at_once_for_try_again_now(self):
        p = self.client()
        began = time.monotonic()
        threading.Timer(0.3, p.retry_now).start()
        self.assertFalse(p._pause(10.0))
        self.assertLess(time.monotonic() - began, 3.0)
        # one press is used up by one wait
        self.assertFalse(p._retry_now.is_set())

    def test_stopping_ends_the_wait_too(self):
        p = self.client()
        threading.Timer(0.3, p._stop.set).start()
        began = time.monotonic()
        self.assertTrue(p._pause(10.0))
        self.assertLess(time.monotonic() - began, 3.0)


class PongsAreTimedOnlyWhenAsked(unittest.TestCase):
    """The frames are real WebSocket frames fed to the real reader."""

    def reader(self, *frames):
        import io
        import moonraker_client_part1 as part1
        import websocket as ws
        data = b"".join(ws.encode_frame(payload, opcode) for payload, opcode in frames)
        return part1.WebSocketClient(None, io.BytesIO(data)), ws

    def test_a_pong_after_our_ping_is_one_sample(self):
        import websocket as ws
        conn, _ = self.reader((b"dv", ws.OP_PONG), (b"{}", ws.OP_TEXT))
        got = []
        conn.on_rtt = got.append
        conn._ping_sent = time.monotonic() - 0.05
        self.assertEqual(conn.receive()[1], "{}")
        self.assertEqual(len(got), 1)
        self.assertTrue(40 <= got[0] < 5000, got)
        self.assertIsNone(conn._ping_sent)

    def test_a_pong_nobody_asked_for_is_not_counted(self):
        import websocket as ws
        conn, _ = self.reader((b"dv", ws.OP_PONG), (b"{}", ws.OP_TEXT))
        got = []
        conn.on_rtt = got.append
        conn.receive()
        self.assertEqual(got, [])

    def test_a_pong_with_someone_elses_words_is_not_counted(self):
        import websocket as ws
        conn, _ = self.reader((b"other", ws.OP_PONG), (b"{}", ws.OP_TEXT))
        got = []
        conn.on_rtt = got.append
        conn._ping_sent = time.monotonic()
        conn.receive()
        self.assertEqual(got, [])

    def test_ping_remembers_when_it_was_sent(self):
        import io
        import moonraker_client_part1 as part1
        sent = io.BytesIO()
        fake_socket = mock.Mock()
        fake_socket.sendall = sent.write
        conn = part1.WebSocketClient(fake_socket, io.BytesIO(b""))
        self.assertIsNone(conn._ping_sent)
        conn.ping()
        self.assertIsNotNone(conn._ping_sent)


class LatencyOverTheWire(WireTest):
    def test_a_real_connection_has_a_measured_delay_in_its_state_and_report(self):
        self.wait_connected()
        self.assertTrue(wait_for(lambda: self.printer.latency() is not None),
                        "the printer was never timed")
        state = self.printer.snapshot()
        self.assertGreaterEqual(state["latency"]["ms"], 0)
        self.assertLess(state["latency"]["ms"], 5000)
        self.assertTrue(state["connected_at"])
        report = self.printer.diagnostics()
        self.assertEqual(report["latency"]["samples"], state["latency"]["samples"])
        json.dumps(state), json.dumps(report)                        # the page can read both

    def test_a_pong_is_timed(self):
        self.wait_connected()
        self.assertTrue(wait_for(lambda: self.printer._ws is not None))
        before = self.printer.latency()["samples"] if self.printer.latency() else 0
        # A ping a few times: the stand-in answers each with a pong, and each pong is one more sample.
        for _ in range(3):
            self.printer._ws.ping()
            time.sleep(0.15)
        self.assertTrue(
            wait_for(lambda: (self.printer.latency() or {}).get("samples", 0) >= before + 1))

    def test_a_broken_listener_never_ends_the_link(self):
        self.wait_connected()
        conn = self.printer._ws
        conn.on_rtt = mock.Mock(side_effect=RuntimeError("boom"))
        conn.ping()
        time.sleep(0.4)
        self.assertTrue(self.printer.is_connected())

    def test_try_again_now_on_a_live_link_says_it_is_up(self):
        self.wait_connected()
        self.assertTrue(self.printer.retry_now())
        self.assertFalse(self.printer._retry_now.is_set())

    def test_try_again_now_gets_a_printer_that_came_back_in_sooner(self):
        self.wait_connected()
        self.fake.close()                                            # the printer goes away
        self.assertTrue(wait_for(lambda: not self.printer.is_connected(), 8.0))
        self.assertFalse(self.printer.retry_now())                   # not up: the wait is cut short
        self.assertTrue(self.printer._retry_now.is_set() or self.printer._wake.is_set())


class RetryRoute(Served):
    """POST /api/printers/retry over HTTP: the orb's Try again now."""

    def test_a_practice_printer_has_no_link_to_retry(self):
        for printer in ("", "no-such-printer", mock_moonraker.simulated_printer_ids()[0]):
            status, body, _ = self.call("/api/printers/retry?demo=1", {"printer": printer})
            self.assertEqual(status, 400, printer)
            self.assertIn("no network link", body["error"])

    def test_a_real_printer_is_told_to_try_again(self):
        with mock.patch.object(mock_moonraker, "retry_link", return_value=False) as retry:
            status, body, _ = self.call("/api/printers/retry", {"printer": "p1"})
        retry.assert_called_once_with("p1")
        self.assertEqual((status, body),
                         (200, {"printer": "p1", "connected": False, "retrying": True}))
        with mock.patch.object(mock_moonraker, "retry_link", return_value=True):
            self.assertEqual(
                self.call("/api/printers/retry", {"printer": "p1"})[1]["retrying"], False)


class TheInterface(unittest.TestCase):
    def test_a_printer_that_is_not_real_has_no_link_to_retry(self):
        self.assertIsNone(mock_moonraker.retry_link("no-such-printer"))
        for sim in mock_moonraker.simulated_printer_ids()[:2]:
            self.assertIsNone(mock_moonraker.retry_link(sim))
        self.assertIsNone(mock_moonraker.diagnostics("no-such-printer"))


if __name__ == "__main__":
    unittest.main()

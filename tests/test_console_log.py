"""
What the Console sends and what it shows.

  MotionWhilePrinting   the Console will not send a command that moves the head, homes or probes it, or changes how the print's moves
                        are read while a print is running or paused (the buttons already refuse the same things); heating, fans,
                        speed and flow stay open, and the emergency stop is never held back
  TheLogTheViewReads    the entries the page draws: the kinds a real printer's log holds (a typed command, a printer reply, an
                        action) and a longer log than before

Nothing here reaches a real printer: the simulated farm and the Moonraker stand-in (tests/fake_moonraker.py) stand in for it.
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)
import mock_moonraker                      # noqa: E402
import printer_control                     # noqa: E402
from test_moonraker_client import WireTest   # noqa: E402
from test_security import Served           # noqa: E402


class MotionWhilePrinting(unittest.TestCase):
    PRINTING = {"state": "printing"}

    def test_motion_is_refused_while_printing_and_paused_with_the_command_named(self):
        for command in ("G28", "g1 x10 y10", "G0 Z5", "N7 G90", "G91", "G92 E0", "M84",
                        "BED_MESH_CALIBRATE", "T2", "QUAD_GANTRY_LEVEL"):
            for state in ("printing", "paused"):
                why = printer_control.motion_refusal(command, {"state": state})
                self.assertIsNotNone(why, (command, state))
                self.assertTrue(why.startswith("Not while a print is running or paused"), why)
                self.assertIn(
                    command.split()[-1] if command.startswith("N7") else command.split()[0].upper(),
                    why.upper())

    def test_nothing_is_refused_when_the_printer_is_idle_or_unknown(self):
        for state in ({"state": "ready"}, {"state": "complete"}, {"state": "error"}, {}, None):
            self.assertIsNone(printer_control.motion_refusal("G28", state), state)

    def test_tuning_reading_and_the_emergency_stop_stay_open_mid_print(self):
        for command in ("M105", "M114", "M104 S210", "M140 S60", "M106 S128", "M107", "M220 S90",
                        "M221 S95", "SET_PRESSURE_ADVANCE ADVANCE=0.04", "M117 Hello", "G4 P100",
                        "GET_POSITION", "STATUS", "QUERY_ENDSTOPS", "M112", "SET_LED LED=x RED=1"):
            self.assertIsNone(printer_control.motion_refusal(command, self.PRINTING), command)

    def test_a_comment_is_not_a_command(self):
        self.assertIsNone(printer_control.motion_refusal("; G28 would home", self.PRINTING))
        self.assertIsNone(printer_control.motion_refusal("M105 ; and then G28", self.PRINTING))

    def test_send_gcode_raises_the_refusal_before_anything_is_sent(self):
        with mock.patch.object(mock_moonraker, "get_printer_state", return_value=self.PRINTING), \
                mock.patch.object(mock_moonraker, "run_gcode") as run:
            with self.assertRaisesRegex(ValueError, "Not while a print is running"):
                printer_control.send_gcode("G28")
            run.assert_not_called()
            printer_control.send_gcode("M105")
            run.assert_called_once_with("M105")

    def test_the_words_are_a_whole_sentence_with_a_way_out(self):
        why = printer_control.motion_refusal("G28", self.PRINTING)
        self.assertIn("Pause or cancel the print first", why)
        self.assertIn("Halt", why)


class OverHttp(Served):
    """The same thing through the real server and the simulated farm."""

    def states(self):
        out = {}
        for printer_id in mock_moonraker.simulated_printer_ids():
            body = self.call(f"/api/printer?demo=1&printer={printer_id}")[1]
            out[printer_id] = body.get("state")
        return out

    def send(self, printer_id, command):
        return self.call(f"/api/printer/control/gcode?demo=1&printer={printer_id}",
                         {"command": command})

    def test_a_printing_printer_turns_a_move_away_in_words_and_an_idle_one_takes_it(self):
        states = self.states()
        printing = [i for i, s in states.items() if s in ("printing", "paused")]
        idle = [i for i, s in states.items() if s in ("ready", "complete")]
        if not printing:
            self.skipTest(f"no simulated printer is printing ({states})")
        status, body, _ = self.send(printing[0], "G28")
        self.assertEqual(status, 400)
        self.assertIn("Not while a print is running", body["error"])
        self.assertEqual(self.send(printing[0], "M105")[0], 200)
        self.assertEqual(self.send(printing[0], "M104 S200")[0], 200)
        if idle:
            self.assertEqual(self.send(idle[0], "G28")[0], 200)


class TheLogTheViewReads(WireTest):
    def test_a_real_printers_log_holds_the_kinds_the_view_draws(self):
        self.wait_connected()
        self.printer.run_gcode("M105")
        self.printer._notification("notify_gcode_response", ["// Klipper state: Ready"])
        self.printer._notification("notify_gcode_response", ["!! Move out of range"])
        self.printer._notification("notify_gcode_response", ["ok T0:210.0 /210.0"])
        self.printer._log_command("pause", "Print paused")
        log = self.printer.get_console_log(80)                               # newest first
        shapes = [(e["kind"], e["detail"]) for e in log]
        for expected in (("gcode", "M105"), ("response", "// Klipper state: Ready"),
                         ("response", "!! Move out of range"), ("response", "ok T0:210.0 /210.0"),
                         ("pause", "Print paused")):
            self.assertIn(expected, shapes)
        self.assertTrue(all(isinstance(e.get("time"), str) and len(e["time"]) >= 19 for e in log))
        order = [e["time"] for e in log]
        self.assertEqual(order, sorted(order, reverse=True))

    def test_a_long_reply_is_cut_not_dropped(self):
        self.wait_connected()
        self.printer._notification("notify_gcode_response", ["!! " + "x" * 1000])
        newest = self.printer.get_console_log(1)[0]
        self.assertTrue(newest["detail"].startswith("!! xxx"))
        self.assertLessEqual(len(newest["detail"]), 300)


class TheRouteGivesALongerLog(Served):
    def test_it_returns_up_to_eighty_lines_not_thirty(self):
        for n in range(45):
            self.call("/api/printer/control/gcode?demo=1", {"command": f"M117 line {n}"})
        status, body, _ = self.call("/api/printer/control/console?demo=1")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(body["log"]), 45)
        self.assertLessEqual(len(body["log"]), 80)
        self.assertEqual(body["log"][0]["detail"], "M117 line 44")           # newest first


class TheSuggestionListStaysWhileYouType(unittest.TestCase):
    """The list closes 150 ms after the box loses the keyboard so a press on a suggestion can land first. Clicking away and straight
    back must not close it under what is being typed (found by tools/console-check.js on 12 December 2026)."""

    def test_the_delayed_close_asks_whether_the_box_has_the_keyboard_again(self):
        with open(os.path.join(os.path.dirname(HERE), "frontend", "console-view.js"),
                  encoding="utf-8") as f:
            source = f.read()
        blur = [line for line in source.splitlines() if "addEventListener('blur'" in line]
        self.assertEqual(len(blur), 1)
        self.assertIn("document.activeElement !== input", blur[0])
        self.assertNotIn("setTimeout(close, 150)", source)


if __name__ == "__main__":
    unittest.main()

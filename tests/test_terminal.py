"""Deja Vu1 in a terminal: what it draws, what each key and command sends, and what it refuses."""
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import terminal  # noqa: E402

FLEET = [{
    "id": "a1", "name": "Workshop", "state": "printing", "progress": 0.5,
    "current_file": "cup.gcode", "remaining_hours": 1.5
}, {"id": "b2", "name": "Garage", "state": "ready"}]
STATE = {
    "state": "printing", "current_file": "cup\x1b[31m\x07.gcode", "progress": 0.5,
    "layer": {"current": 10, "total": 20}, "active_toolhead": "T1", "bed_temperature": 60.0,
    "bed_target": 60.0, "chamber_temperature": 33.0, "problems": [], "toolheads": {
        f"T{n}": {
            "temperature": 200.0, "target_temperature": 220.0, "status": "docked",
            "filament_color_hex": "#ff0000", "filament_color_name": "Red"
        } for n in range(4)
    }
}
FILES = {
    "files": [{
        "name": "cup.gcode", "kind": "gcode",
        "summary": {"estimated_hours": 2, "filament_grams": 30.4, "tools_used": ["T0"]}
    }, {"name": "cup.stl", "kind": "stl", "summary": {}}]
}
CLEAR = {
    "filename": "cup.gcode", "verdict": "confirm", "blocking": [], "warnings": [], "filament": [],
    "estimated_hours": 2, "filament_grams": 30
}


class FakeLink:
    def __init__(self, **answers):
        self.printer, self.demo, self.sent = "a1", False, []
        self.answers = {
            "/api/files": FILES, "/api/printer": STATE, "/api/print/confirm": CLEAR,
            "/api/printer/mesh": {"probed": [[0.0, 0.1], [0.2, 0.3]]}, **answers
        }
        self.rows = FLEET

    def printers(self):
        return self.rows

    choose = terminal.Link.choose

    def ask(self, path, body=None, timeout=20, **params):
        if body is not None:
            self.sent.append((path, body))
        answer = self.answers.get(path, {})
        if isinstance(answer, Exception):
            raise answer
        return answer


def screen(link=None, colour=False):
    s = terminal.Screen(link or FakeLink(), terminal.Ink(colour))
    s.rows, s.state = s.link.printers(), STATE
    return s


class Drawing(unittest.TestCase):
    def test_every_view_fits_every_size(self):
        for colour in (False, True):
            s = screen(colour=colour)
            for view, key in (("heads", "h"), ("mesh", "m"), ("files", "f"), ("camera", "v"),
                              ("console", "g")):
                s.view = "heads"
                s.press(key)
                self.assertEqual(s.view, view)
                for cols, rows in ((40, 12), (80, 24), (200, 60)):
                    lines = s.lines(cols, rows)
                    self.assertEqual(len(lines), rows, view)
                    self.assertEqual({terminal.width(line) for line in lines}, {cols}, view)

    def test_it_says_what_the_printer_says(self):
        text = "\n".join(screen().lines(110, 30))
        for words in ("Workshop", "Garage", "50%", "layer 10 of 20", "1 h 30 min left",
                      "on the carriage", "Bed 60° of 60°", "p pause"):
            self.assertIn(words, text)

    def test_a_file_name_cannot_steer_the_terminal(self):
        for colour in (False, True):
            text = "".join(screen(colour=colour).lines(110, 30))
            self.assertNotIn("\x07", text)
            self.assertNotIn("\x1b[31m", text)

    def test_no_colour_codes_without_colour(self):
        self.assertNotIn("\x1b", "".join(screen().lines(110, 30)))

    def test_the_camera_picture_is_drawn_with_blocks(self):
        class Picture:
            width, height = 32, 18

            def pixel(self, x, y):
                return x * 8 % 256, y, 200
        s = screen(colour=True)
        s.view, s.picture = "camera", Picture()
        lines = s.lines(80, 30)
        self.assertGreater("".join(lines).count("▀"), 300)
        self.assertEqual({terminal.width(line) for line in lines}, {80})

    def test_no_printer_says_what_to_do(self):
        link = FakeLink()
        link.rows = []
        s = screen(link)
        self.assertIn("Add a printer", "\n".join(s.lines(80, 20)))
        for key in "pcrvmgfh1":
            s.view = "heads"
            s.press(key)
            s.lines(80, 20)


class KeysPressed(unittest.TestCase):
    def test_pause_goes_out_at_once_and_cancel_asks(self):
        s = screen()
        s.press("p")
        self.assertEqual(s.link.sent, [("/api/printer/control/pause", {})])
        s.press("c")
        self.assertIn("Cancel the print on Workshop?", "\n".join(s.lines(100, 30)))
        s.press("x")
        self.assertEqual(len(s.link.sent), 1)
        s.press("c")
        s.press("y")
        self.assertEqual(s.link.sent[-1], ("/api/printer/control/cancel", {}))

    def test_a_file_is_checked_before_it_can_start(self):
        s = screen()
        s.press("f")
        self.assertEqual([f["name"] for f in s.files], ["cup.gcode"])
        s.press("enter")
        self.assertEqual(s.link.sent, [])
        s.press("enter")
        self.assertEqual(s.link.sent, [])
        s.press("y")
        self.assertEqual(s.link.sent,
                         [("/api/printer/control/start",
                           {"filename": "cup.gcode", "confirmed": True, "bed_clear": True})])

    def test_a_blocked_file_never_starts(self):
        s = screen(
            FakeLink(
                **{"/api/print/confirm": dict(CLEAR, verdict="blocked", blocking=["Too big"])}))
        for key in ("f", "enter", "enter", "y"):
            s.press(key)
        self.assertEqual(s.link.sent, [])

    def test_a_refusal_is_shown(self):
        s = screen(FakeLink(**{"/api/printer/control/pause": terminal.Refused("Watch-only is on")}))
        s.press("p")
        self.assertIn("Watch-only is on", "\n".join(s.lines(100, 30)))

    def test_g_code_is_typed_and_sent(self):
        s = screen()
        for key in ["g"] + list("G28q") + ["backspace", "enter", "esc"]:
            self.assertTrue(s.press(key))
        self.assertEqual(s.link.sent, [("/api/printer/control/gcode", {"command": "G28"})])
        self.assertFalse(s.press("q"))


class Commands(unittest.TestCase):
    def run_it(self, *args, link=None):
        words, options = terminal._options(args)
        said = []
        code = terminal.command(
            link or FakeLink(), words, options, say=said.append, ink=terminal.Ink(False)
        )
        return code, "\n".join(said)

    def test_status_and_files(self):
        code, said = self.run_it("status")
        self.assertEqual(code, 0)
        self.assertIn("Workshop", said)
        self.assertEqual(json.loads(self.run_it("status", "--json")[1])[1]["id"], "b2")
        self.assertIn("2 h 0 min, 30 g, T0", self.run_it("files")[1])

    def test_a_problem_shows_in_the_exit_code(self):
        link = FakeLink()
        link.rows = [dict(FLEET[0], problem={"title": "Filament ran out", "code": "x"})]
        self.assertEqual(self.run_it("status", link=link)[0], 1)

    def test_print_needs_every_yes(self):
        with mock.patch.object(sys.stdin, "isatty", return_value=False, create=True):
            link = FakeLink()
            for args in (("print", "cup.gcode"), ("print", "cup.gcode", "--yes")):
                with self.assertRaises(terminal.Refused):
                    self.run_it(*args, link=link)
            self.assertEqual(link.sent, [])
            self.assertEqual(
                self.run_it("print", "cup.gcode", "--yes", "--bed-clear", link=link)[0], 0)
            self.assertEqual(link.sent[0][0], "/api/printer/control/start")
            with self.assertRaises(terminal.Refused):
                self.run_it("cancel")

    def test_the_printer_is_picked_by_number_or_name(self):
        for wanted, found in (("2", "b2"), ("gar", "b2"), ("Workshop", "a1")):
            link = FakeLink()
            link.choose(wanted)
            self.assertEqual(link.printer, found)
        with self.assertRaisesRegex(terminal.Refused, "Workshop, Garage"):
            FakeLink().choose("attic")

    def test_the_rest_of_a_print(self):
        answer = {"name": "cup from layer 5.gcode", "layer": 5, "height": 10.0, "good_height": 1.0}
        link = FakeLink(**{"/api/files/finish": answer})
        self.assertEqual(self.run_it("rest", "cup.gcode", "--height", "42.5", link=link)[0], 0)
        self.assertEqual(link.sent, [("/api/files/finish", {"name": "cup.gcode", "height": 42.5})])
        with self.assertRaises(ValueError):
            self.run_it("rest", "cup.gcode")

    def test_wait_gives_a_new_print_a_moment(self):
        link, seen = FakeLink(), ["ready", "printing", "printing", "ready"]
        link.printers = lambda: [dict(FLEET[0], state=seen.pop(0) if len(seen) > 1 else seen[0])]
        with mock.patch.object(terminal.time, "sleep"):
            self.assertEqual(self.run_it("wait", link=link)[0], 0)
        self.assertEqual(seen, ["ready"])

    def test_unknown_words_are_refused_not_ignored(self):
        for args in (["--yess"], ["--printer"]):
            with self.assertRaises(ValueError):
                terminal._options(args)
        with self.assertRaises(ValueError):
            self.run_it("dance")

    def test_exit_codes(self):
        with mock.patch.object(
            terminal.Link,
            "raw",
            side_effect=terminal.Refused("Deja Vu1 does not answer on this computer"),
        ), mock.patch.object(sys, "stderr"):
            self.assertEqual(terminal.main(["status"]), 1)
            self.assertEqual(terminal.main(["--what"]), 2)


if __name__ == "__main__":
    unittest.main()

"""The file's commands against the commands the printer lists (backend/firmware_commands.py).

The rules are pure and run on hand-made lists. The real client is run against tests/fake_moonraker.py, which answers the `gcode` object the way
Klipper's status table does (a command table, a `help` entry on some). The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import file_library  # noqa: E402
import firmware_commands as fc  # noqa: E402
import gcode_tools  # noqa: E402
import mock_moonraker  # noqa: E402
import print_gate  # noqa: E402
from test_real_printer import RealPrinterAPI  # noqa: E402

HEADER = "; filament_type = PLA\n; layer_height = 0.2\n"

FILE = (
    HEADER + "M104 S200\nPRINT_START EXTRUDER=200 BED=60\nG28\nT0\nG1 X10 Y10 E1 F1200\n"
             "TIMELAPSE_START ; the hook\nG1 X20 Y20 E2\nM600\n"
             "; DEFECT_DETECTION_START is only a comment\nG1 X30 Y20 E3\nTIMELAPSE_START\n"
             "M117 5 percent\nM117 Layer two\n"
)

PRINTER_LISTS = ["G1", "G28", "T0", "M104", "M117", "M73", "PRINT_START"]


def commands_of(text):
    return gcode_tools.analyze(text, want_toolpath=False)["commands"]


class TestWhatTheAnalysisSees(unittest.TestCase):
    def test_every_command_word_is_counted_with_its_first_line(self):
        words = commands_of(FILE)
        self.assertEqual(words["M104"], {"count": 1, "line": 3})
        self.assertEqual(words["PRINT_START"], {"count": 1, "line": 4})
        self.assertEqual(words["TIMELAPSE_START"], {"count": 2, "line": 8})
        self.assertEqual(words["G1"]["count"], 3)

    def test_a_comment_is_not_a_command_and_a_trailing_comment_is_cut(self):
        words = commands_of(FILE)
        self.assertNotIn("DEFECT_DETECTION_START", words)
        self.assertNotIn("THE", words)
        self.assertNotIn("FILAMENT_TYPE", words)

    def test_words_are_upper_case_as_the_printer_reads_them(self):
        words = commands_of(HEADER + "print_start\n")
        self.assertIn("PRINT_START", words)

    def test_a_file_that_calls_thousands_of_different_words_is_capped_and_says_so(self):
        text = HEADER + "".join(f"CMD_{n}\n" for n in range(gcode_tools.MAX_COMMAND_NAMES + 50))
        result = gcode_tools.analyze(text, want_toolpath=False)
        self.assertEqual(len(result["commands"]), gcode_tools.MAX_COMMAND_NAMES)
        self.assertTrue(result["commands_capped"])
        self.assertFalse(gcode_tools.analyze(FILE, want_toolpath=False)["commands_capped"])


class TestReadingThePrintersList(unittest.TestCase):
    def test_the_status_table_becomes_upper_case_names(self):
        names = fc.listed_names({"commands": {"g1": {}, "Print_Start": {"help": "x"}, "M104": {}}})
        self.assertEqual(names, {"G1", "PRINT_START", "M104"})

    def test_no_table_an_empty_table_and_nonsense_all_read_as_no_list(self):
        for status in (None, {}, {"commands": None}, {"commands": {}}, {"commands": []},
                       {"commands": "G1"}, "G1", 7):
            self.assertIsNone(fc.listed_names(status), status)

    def test_a_message_command_with_a_number_first_is_the_message_command(self):
        self.assertEqual(fc.normalise("M117 5"), "M117")
        self.assertEqual(fc.normalise("m118 12 done"), "M118")
        self.assertEqual(fc.normalise("M117"), "M117")
        self.assertEqual(fc.normalise("M1170"), "M1170")


class TestTheCheck(unittest.TestCase):
    def run_check(self, text=FILE, listed=PRINTER_LISTS, **kw):
        names = None if listed is None else set(listed)
        return fc.check(commands_of(text), names, **kw)

    def test_the_commands_the_printer_lacks_are_named_in_file_order(self):
        result = self.run_check()
        self.assertEqual(result["state"], "checked")
        self.assertEqual([row["command"] for row in result["missing"]], ["TIMELAPSE_START", "M600"])
        self.assertEqual(result["missing_total"], 2)
        self.assertEqual(result["listed"], len(PRINTER_LISTS))
        self.assertEqual(result["missing"][0],
                         {"command": "TIMELAPSE_START", "count": 2, "line": 8})

    def test_a_command_the_printer_lists_is_not_reported_even_when_the_file_has_it_many_times(self):
        result = self.run_check()
        self.assertNotIn("G1", [row["command"] for row in result["missing"]])
        self.assertNotIn("PRINT_START", [row["command"] for row in result["missing"]])

    def test_a_message_with_a_number_first_is_found_by_its_handler(self):
        result = self.run_check(HEADER + "M117 5 percent\n", listed=["G1", "M117"])
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["words"], [])

    def test_the_words_say_what_happens_and_name_each_command_with_where(self):
        words = " ".join(self.run_check()["words"])
        self.assertIn("TIMELAPSE_START (2 times, first at line 8)", words)
        self.assertIn("\"Unknown command\" note", words)
        self.assertIn("carries on with the next line", words)

    def test_a_missing_pause_gets_its_own_sentence_and_says_the_print_does_not_stop(self):
        words = self.run_check()["words"]
        pause = [w for w in words if "stop" in w]
        self.assertEqual(len(pause), 1)
        self.assertIn("M600 (line 10)", pause[0])
        self.assertIn("the print does not stop there", pause[0])
        other = [w for w in words if "TIMELAPSE_START" in w]
        self.assertEqual(len(other), 1)
        self.assertNotIn("M600", other[0])

    def test_one_missing_command_and_several_are_each_a_whole_sentence(self):
        one = self.run_check(HEADER + "FOO\nG1 X1 E1\n", listed=["G1"])["words"]
        self.assertEqual(len(one), 1)
        self.assertIn("does not list FOO (line 3)", one[0])
        self.assertIn("whatever this one should have done", one[0])
        several = self.run_check(HEADER + "FOO\nBAR\nG1 X1 E1\n", listed=["G1"])["words"]
        self.assertIn("does not list these commands: FOO (line 3), BAR (line 4)", several[0])
        self.assertIn("whatever they should have done", several[0])
        pauses = self.run_check(HEADER + "M600\nPAUSE\nG1 X1 E1\n", listed=["G1"])["words"]
        self.assertIn("does not list those commands", pauses[0])

    def test_a_long_list_is_cut_and_the_rest_counted(self):
        text = HEADER + "".join(f"CMD_{n}\n" for n in range(fc.MAX_SHOWN + 3)) + "G1 X1 E1\n"
        result = self.run_check(text, listed=["G1"])
        self.assertEqual(result["missing_total"], fc.MAX_SHOWN + 3)
        self.assertIn(" and 3 more.", result["words"][0])
        text = HEADER + "".join(f"CMD_{n}\n" for n in range(fc.MAX_SHOWN + 1)) + "G1 X1 E1\n"
        self.assertIn(" and 1 more.", self.run_check(text, listed=["G1"])["words"][0])

    def test_a_file_that_uses_only_listed_commands_says_nothing(self):
        result = self.run_check(HEADER + "G28\nG1 X1 E1\n", listed=["G1", "G28"])
        self.assertEqual((result["state"], result["missing"], result["words"]), ("checked", [], []))

    def test_no_list_from_a_real_printer_is_cannot_tell_and_never_a_guess(self):
        result = self.run_check(listed=None)
        self.assertEqual(result["state"], "cannot_tell")
        self.assertEqual(result["missing"], [])
        self.assertIn("did not give a list", result["words"][0])

    def test_an_error_state_is_cannot_tell_because_the_printer_lists_only_a_few_commands(self):
        result = self.run_check(error=True)
        self.assertEqual(result["state"], "cannot_tell")
        self.assertIn("reporting an error", result["why"])
        self.assertEqual(result["missing"], [])

    def test_a_practice_printer_has_no_firmware_to_ask_so_nothing_is_said(self):
        result = self.run_check(real=False)
        self.assertEqual((result["state"], result["words"], result["missing"]),
                         ("practice", [], []))

    def test_a_file_with_no_commands_has_nothing_to_check(self):
        self.assertEqual(fc.check({}, set(PRINTER_LISTS))["state"], "none")
        self.assertEqual(fc.check(None, None)["state"], "none")

    def test_a_capped_word_list_says_the_comparison_may_be_short(self):
        words = fc.check({"FOO": {"count": 1, "line": 1}}, {"G1"}, capped=True)["words"]
        self.assertIn("may be short", words[-1])

    def test_hostile_rows_are_skipped_not_trusted(self):
        result = fc.check(
            {"FOO": "x", "": {"count": 1, "line": 1}, "BAR": {"count": "many", "line": None}},
            {"G1"})
        self.assertEqual([row["command"] for row in result["missing"]], ["BAR"])
        self.assertEqual(result["missing"][0]["count"], 1)


class TheGateOnAPracticePrinter(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        file_library.reset()
        file_library.add_samples()
        self.addCleanup(mock_moonraker.reset_all)
        self.addCleanup(file_library.reset)

    def test_a_practice_printer_says_nothing_about_commands(self):
        with mock_moonraker.use_printer("u1-garage"):
            gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["commands"]["state"], "practice")
        self.assertEqual(gate["commands"]["words"], [])
        self.assertFalse([w for w in gate["warnings"] + gate["info"] if "Unknown command" in w])
        self.assertFalse([
            w for w in gate["warnings"] + gate["info"] if "commands" in w and "list" in w
        ])


class OnARealStandInPrinter(RealPrinterAPI):
    def prepare_fake(self):
        self.fake.set("gcode",
                      commands={
                          name: ({"help": "x"} if name == "G28" else {}) for name in PRINTER_LISTS
                      })

    def save(self, name, text=FILE):
        file_library.save(name, text.encode(), origin="upload")

    def test_the_real_client_reads_the_printers_own_table(self):
        printer = mock_moonraker.real_printer(self.pid)
        self.assertEqual(printer.command_names(), set(PRINTER_LISTS))
        self.assertIn(("GET", "/printer/objects/query"), self.fake.requests)

    def test_a_second_read_inside_the_keep_time_does_not_ask_again(self):
        printer = mock_moonraker.real_printer(self.pid)
        printer.command_names()
        asked = len(self.fake.requests)
        self.assertEqual(printer.command_names(), set(PRINTER_LISTS))
        self.assertEqual(len(self.fake.requests), asked)

    def test_the_gate_warns_with_the_commands_named_and_never_blocks_on_them(self):
        self.save("with_hooks.gcode")
        with mock_moonraker.use_printer(self.pid):
            gate = print_gate.summary("with_hooks.gcode")
        self.assertEqual(gate["commands"]["state"], "checked")
        self.assertEqual([row["command"] for row in gate["commands"]["missing"]],
                         ["TIMELAPSE_START", "M600"])
        warned = [w for w in gate["warnings"] if "TIMELAPSE_START" in w or "M600" in w]
        self.assertEqual(len(warned), 2, gate["warnings"])
        self.assertFalse([b for b in gate["blocking"] if "TIMELAPSE_START" in b or "M600" in b])

    def test_a_printer_that_lists_everything_the_file_calls_adds_no_warning(self):
        self.save("plain.gcode", HEADER + "M104 S200\nG28\nG1 X10 Y10 E1 F1200\n")
        with mock_moonraker.use_printer(self.pid):
            gate = print_gate.summary("plain.gcode")
        self.assertEqual(gate["commands"]["state"], "checked")
        self.assertEqual(gate["commands"]["missing"], [])
        self.assertFalse([w for w in gate["warnings"] if "does not list" in w])

    def test_a_printer_without_a_command_table_is_cannot_tell_in_the_notes(self):
        self.fake.status.pop("gcode", None)
        self.save("with_hooks.gcode")
        printer = mock_moonraker.real_printer(self.pid)
        printer._command_names = (0.0, None)
        with mock_moonraker.use_printer(self.pid):
            gate = print_gate.summary("with_hooks.gcode")
        self.assertEqual(gate["commands"]["state"], "cannot_tell")
        self.assertTrue([i for i in gate["info"] if "did not give a list" in i], gate["info"])
        self.assertFalse([w for w in gate["warnings"] if "does not list" in w])

    def test_a_printer_in_an_error_state_is_not_asked_and_the_notes_do_not_repeat_the_error(self):
        self.save("with_hooks.gcode")
        state = dict(mock_moonraker.real_printer(self.pid).snapshot(),
                     state="error",
                     state_message="Lost communication with MCU")
        asked = len(self.fake.requests)
        with mock_moonraker.use_printer(self.pid):
            gate = print_gate.summary("with_hooks.gcode", printer_state=state)
        self.assertEqual(gate["commands"]["state"], "cannot_tell")
        self.assertNotIn(("GET", "/printer/objects/query"), self.fake.requests[asked:])
        self.assertFalse([i for i in gate["info"] if "reporting an error" in i])
        self.assertTrue([b for b in gate["blocking"] if "reporting an error" in b])

    def test_the_gate_over_http_carries_the_check(self):
        self.save("with_hooks.gcode")
        status, body = self.request("/api/print/confirm?file=with_hooks.gcode&printer=" + self.pid)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["commands"]["state"], "checked")
        self.assertEqual(body["commands"]["missing_total"], 2)


if __name__ == "__main__":
    unittest.main()

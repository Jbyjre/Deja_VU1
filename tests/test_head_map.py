"""
Which head prints which colour for one print (COLOUR.2): the pure rules, the practice printers, and a stand-in printer that follows the
firmware's published behaviour (one slot per command, refused during a print, cleared when a print ends). Nothing here ran on a real U1.
    python3 -m unittest tests.test_head_map
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import control_safety  # noqa: E402
import head_map  # noqa: E402
import mock_moonraker  # noqa: E402
import moonraker_client as mc  # noqa: E402
from fake_moonraker import FakeMoonraker  # noqa: E402
from test_real_printer import RealPrinterAPI  # noqa: E402


class TestPureRules(unittest.TestCase):
    def test_a_table_is_trusted_only_when_every_slot_points_at_a_real_head(self):
        self.assertEqual(head_map.table_from([0, 1, 2, 3] + [0] * 28), [0, 1, 2, 3])
        self.assertEqual(head_map.table_from([3, 1, 2, 0]), [3, 1, 2, 0])
        for bad in (None, "0123", [0, 1, 2], [0, 1, 2, 4], [0, 1, 2, -1], [0, 1, 2, True], [0, 1, 2, "3"], [0, 1, 2, 3.0]):
            self.assertIsNone(head_map.table_from(bad), bad)

    def test_sending_a_colour_to_a_head_swaps_with_whoever_had_it_so_each_head_stays_used_once(self):
        self.assertEqual(head_map.target({"colour": "T0", "head": "T2"}, [0, 1, 2, 3]), [2, 1, 0, 3])
        self.assertEqual(head_map.target({"colour": "T1", "head": "T3"}, [2, 1, 0, 3]), [2, 3, 0, 1])
        self.assertEqual(head_map.target({"colour": "T2", "head": "T2"}, [0, 1, 2, 3]), [0, 1, 2, 3])
        for now in ([0, 1, 2, 3], [2, 1, 0, 3], [3, 2, 1, 0]):
            for colour in head_map.HEADS:
                for head in head_map.HEADS:
                    self.assertTrue(head_map.is_valid(head_map.target({"colour": colour, "head": head}, now)))

    def test_reset_gives_every_colour_its_own_head(self):
        self.assertEqual(head_map.target({"reset": True}, [3, 2, 1, 0]), [0, 1, 2, 3])

    def test_a_request_that_does_not_name_two_real_heads_is_refused_in_words(self):
        for body in (None, [], {}, {"colour": "T0"}, {"head": "T1"}, {"colour": "T4", "head": "T0"}, {"colour": "T0", "head": 1},
                     {"colour": 0, "head": "T1"}):
            with self.assertRaises(ValueError, msg=body):
                head_map.target(body, [0, 1, 2, 3])

    def test_only_the_slots_that_differ_are_sent_in_slot_order(self):
        self.assertEqual(head_map.changes([0, 1, 2, 3], [2, 1, 0, 3]), [(0, 2), (2, 0)])
        self.assertEqual(head_map.changes([2, 1, 0, 3], [2, 1, 0, 3]), [])
        self.assertEqual(head_map.changes([3, 2, 1, 0], [0, 1, 2, 3]), [(0, 0), (1, 1), (2, 2), (3, 3)])

    def test_state_fields_keep_the_older_shape_of_the_map_and_add_the_whole_table(self):
        self.assertEqual(head_map.state_fields([0, 1, 2, 3]), {"head_map_table": [0, 1, 2, 3]})
        self.assertEqual(head_map.state_fields([2, 1, 0, 3]),
                         {"head_map_table": [2, 1, 0, 3], "extruder_map": {"T0": "T2", "T2": "T0"}})
        self.assertEqual(head_map.state_fields(None), {})

    def test_the_words_say_what_prints_where(self):
        self.assertEqual(head_map.words([0, 1, 2, 3]), "Every colour prints on its own head")
        self.assertEqual(head_map.words([2, 1, 0, 3]), "T0's colour prints on T2; T2's colour prints on T0")

    def test_the_map_is_refused_in_words_when_it_cannot_change(self):
        base = {"state": "ready", "head_map_table": [0, 1, 2, 3]}
        self.assertIsNone(head_map.refusal(base))
        self.assertIsNone(head_map.refusal(dict(base, state="complete")))
        self.assertIn("busy with a print", head_map.refusal(dict(base, state="printing")))
        self.assertIn("busy with a print", head_map.refusal(dict(base, state="paused")))
        self.assertIn("error", head_map.refusal(dict(base, state="error")))
        self.assertIn("not answering", head_map.refusal(dict(base, link_lost=True)))
        self.assertIn("not answering", head_map.refusal(None))
        self.assertIn("did not report its head map", head_map.refusal({"state": "ready"}))


class TestPracticePrinters(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)

    def test_an_idle_practice_printer_takes_a_swap_and_shows_it_in_its_state(self):
        with mock_moonraker.selection_only("u1-garage"):
            self.assertEqual(mock_moonraker.get_printer_state()["head_map_table"], [0, 1, 2, 3])
            self.assertNotIn("extruder_map", mock_moonraker.get_printer_state())
            got = mock_moonraker.set_head_map({"colour": "T0", "head": "T2"})
            self.assertEqual(got["head_map_table"], [2, 1, 0, 3])
            self.assertTrue(got["changed"] and got["verified"])
            state = mock_moonraker.get_printer_state()
            self.assertEqual(state["extruder_map"], {"T0": "T2", "T2": "T0"})
            back = mock_moonraker.set_head_map({"reset": True})
            self.assertEqual(back["head_map_table"], [0, 1, 2, 3])
            self.assertNotIn("extruder_map", mock_moonraker.get_printer_state())

    def test_a_running_or_paused_print_refuses_a_swap_and_nothing_changes(self):
        for printer in ("u1-workshop", "u1-studio"):
            with mock_moonraker.selection_only(printer):
                with self.assertRaises(ValueError) as caught:
                    mock_moonraker.set_head_map({"colour": "T0", "head": "T1"})
                self.assertIn("busy with a print", str(caught.exception))
                self.assertEqual(mock_moonraker.get_printer_state()["head_map_table"], [0, 1, 2, 3])

    def test_a_print_started_after_a_swap_runs_on_the_swapped_head_and_the_map_clears_when_it_ends(self):
        with mock_moonraker.selection_only("u1-garage"):
            mock_moonraker.upload_file("two.gcode", 10)
            mock_moonraker.set_head_map({"colour": "T0", "head": "T2"})
            state = mock_moonraker.start_print("two.gcode", {"estimated_hours": 0.5, "layers": 20,
                                                            "required_filament": [{"toolhead": "T0", "grams": 5}]})
            self.assertEqual(state["active_toolhead"], "T2")
            self.assertEqual(state["toolheads"]["T2"]["status"], "active")
            mock_moonraker.set_time_scale(600)
            event = None
            for _ in range(200):
                event = mock_moonraker.advance(1.0)
                if event:
                    break
            self.assertEqual(event["type"], "print_finished")
            done = mock_moonraker.get_printer_state()
            self.assertEqual(done["head_map_table"], [0, 1, 2, 3])
            self.assertNotIn("extruder_map", done)

    def test_a_cancelled_print_gives_the_map_back_too(self):
        with mock_moonraker.selection_only("u1-garage"):
            mock_moonraker.upload_file("two.gcode", 10)
            mock_moonraker.set_head_map({"colour": "T1", "head": "T3"})
            mock_moonraker.start_print("two.gcode", {"required_filament": [{"toolhead": "T1", "grams": 5}]})
            mock_moonraker.cancel_print()
            self.assertEqual(mock_moonraker.get_printer_state()["head_map_table"], [0, 1, 2, 3])

    def test_the_gate_checks_the_head_the_colour_will_really_print_on(self):
        import print_gate
        with mock_moonraker.selection_only("u1-garage"):
            state = mock_moonraker.get_printer_state()
            mock_moonraker.set_head_map({"colour": "T0", "head": "T1"})
            swapped = mock_moonraker.get_printer_state()
        rows, _, _ = print_gate._filament_match([{"toolhead": "T0", "expected_color_hex": None, "expected_material": None, "grams": 1}],
                                                swapped)
        self.assertEqual(rows[0]["prints_on"], "T1")
        rows, _, _ = print_gate._filament_match([{"toolhead": "T0", "expected_color_hex": None, "expected_material": None, "grams": 1}],
                                                state)
        self.assertNotIn("prints_on", rows[0])

    def test_a_lost_link_refuses_the_swap(self):
        with mock_moonraker.selection_only("u1-garage"):
            printer = mock_moonraker._current()
            printer.link_lost_at = "2026-12-11T10:00:00"
            printer.last_seen = printer.live
            with self.assertRaises(Exception):
                mock_moonraker.set_head_map({"colour": "T0", "head": "T1"})


class OnAStandInPrinter(unittest.TestCase):
    def setUp(self):
        self.fake = FakeMoonraker()
        self.addCleanup(self.fake.close)
        self.printer = mc.MoonrakerPrinter("heads-test", "Bench", self.fake.url)
        self.printer.start()
        self.addCleanup(self.printer.stop)
        deadline = time.monotonic() + 5
        while not self.printer.is_connected() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.printer.is_connected())

    def table(self):
        return self.fake.status["print_task_config"]["extruder_map_table"][:4]

    def maps(self):
        return [s for s in self.fake.scripts if s.startswith("SET_PRINT_EXTRUDER_MAP")]

    def test_the_printer_reports_the_whole_table_and_the_changed_entries(self):
        state = self.printer._fresh_state()
        self.assertEqual(state["head_map_table"], [0, 1, 2, 3])
        self.assertNotIn("extruder_map", state)
        self.fake.set("print_task_config", extruder_map_table=[1, 0, 2, 3] + [0] * 28)
        state = self.printer._fresh_state()
        self.assertEqual(state["head_map_table"], [1, 0, 2, 3])
        self.assertEqual(state["extruder_map"], {"T0": "T1", "T1": "T0"})

    def test_a_table_pointing_outside_the_heads_is_not_reported(self):
        self.fake.set("print_task_config", extruder_map_table=[9, 1, 2, 3] + [0] * 28)
        self.assertNotIn("head_map_table", self.printer._fresh_state())

    def test_a_swap_sends_only_the_slots_that_change_and_reads_the_table_back(self):
        got = self.printer.set_head_map({"colour": "T0", "head": "T2"})
        self.assertEqual(self.maps(), ["SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=0 MAP_EXTRUDER=2",
                                       "SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=2 MAP_EXTRUDER=0"])
        self.assertEqual(self.table(), [2, 1, 0, 3])
        self.assertEqual(got["head_map_table"], [2, 1, 0, 3])
        self.assertTrue(got["verified"] and got["changed"])
        self.assertNotIn("FORCE", " ".join(self.maps()))

    def test_asking_for_what_is_already_set_sends_nothing(self):
        got = self.printer.set_head_map({"colour": "T1", "head": "T1"})
        self.assertEqual(self.maps(), [])
        self.assertFalse(got["changed"])

    def test_reset_puts_each_colour_back_on_its_own_head(self):
        self.fake.set("print_task_config", extruder_map_table=[3, 2, 1, 0] + [0] * 28)
        self.printer.set_head_map({"reset": True})
        self.assertEqual(self.table(), [0, 1, 2, 3])

    def test_a_print_in_progress_refuses_before_any_command_is_sent(self):
        self.fake.files["a.gcode"] = b"G28\n"
        self.fake.begin_print("a.gcode")
        deadline = time.monotonic() + 3
        while self.printer.snapshot()["state"] != "printing" and time.monotonic() < deadline:
            time.sleep(0.05)
        with self.assertRaisesRegex(ValueError, "busy with a print"):
            self.printer.set_head_map({"colour": "T0", "head": "T1"})
        self.assertEqual(self.maps(), [])

    def test_the_firmware_itself_refuses_a_change_during_a_print_in_its_own_words(self):
        self.fake.set("print_stats", state="printing")
        status, message = self.fake._run_gcode("SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=0 MAP_EXTRUDER=1")
        self.assertEqual(status, 400)
        self.assertIn("not allowed to set extruder map during printing", message)
        self.assertEqual(self.table(), [0, 1, 2, 3])

    def test_a_slot_the_printer_refuses_leaves_the_heads_as_they_were(self):
        self.fake.gcode_errors["SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=2"] = "invalid extruder index"
        with self.assertRaises(ValueError) as caught:
            self.printer.set_head_map({"colour": "T0", "head": "T2"})
        self.assertIn("The heads are as they were", str(caught.exception))
        self.assertEqual(self.table(), [0, 1, 2, 3])

    def test_a_printer_that_does_not_report_a_table_is_refused_in_words(self):
        self.fake.set("print_task_config", extruder_map_table=None)
        with self.assertRaisesRegex(ValueError, "did not report its head map"):
            self.printer.set_head_map({"colour": "T0", "head": "T1"})
        self.assertEqual(self.maps(), [])

    def test_the_map_is_cleared_by_the_printer_when_a_print_ends_fails_or_is_cancelled(self):
        for ending in ("complete", "cancelled", "error"):
            self.fake.set("print_task_config", extruder_map_table=[2, 1, 0, 3] + [0] * 28)
            self.fake.set("print_stats", state=ending)
            self.assertEqual(self.table(), [0, 1, 2, 3], ending)

    def test_a_change_the_printer_does_not_confirm_is_reported(self):
        saved = mc.MoonrakerPrinter._await
        self.addCleanup(lambda: setattr(mc.MoonrakerPrinter, "_await", saved))
        mc.MoonrakerPrinter._await = lambda self, done, seconds: self._fresh_state()
        # The stand-in answers at once, so make it forget the change before the read-back.
        real_run = self.fake._run_gcode

        def forgetful(script):
            out = real_run(script)
            if script.startswith("SET_PRINT_EXTRUDER_MAP"):
                self.fake.set("print_task_config", extruder_map_table=[0, 1, 2, 3] + [0] * 28)
            return out
        self.fake._run_gcode = forgetful
        with self.assertRaisesRegex(ValueError, "did not confirm"):
            self.printer.set_head_map({"colour": "T0", "head": "T2"})


class OverHttp(RealPrinterAPI):
    def setUp(self):
        super().setUp()
        control_safety.reset()
        self.addCleanup(control_safety.reset)
        self.q = "?printer=" + self.pid

    def test_the_route_swaps_two_heads_and_the_next_state_shows_it(self):
        status, body = self.request("/api/printer/control/head-map" + self.q, {"colour": "T0", "head": "T3"})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["head_map_table"], [3, 1, 2, 0])
        self.assertEqual(body["confirmed_state"]["extruder_map"], {"T0": "T3", "T3": "T0"})
        status, body = self.request("/api/printer/control/head-map" + self.q, {"reset": True})
        self.assertEqual(status, 200, body)
        self.assertEqual(self.fake.status["print_task_config"]["extruder_map_table"][:4], [0, 1, 2, 3])

    def test_the_route_refuses_in_words_during_a_print_and_for_a_bad_request(self):
        status, body = self.request("/api/printer/control/head-map" + self.q, {"colour": "T7", "head": "T0"})
        self.assertEqual(status, 400, body)
        self.assertIn("colour must be one of", body["error"])
        self.printing()
        self.assertTrue(self.wait_state("printing"))
        status, body = self.request("/api/printer/control/head-map" + self.q, {"colour": "T0", "head": "T1"})
        self.assertEqual(status, 400, body)
        self.assertIn("busy with a print", body["error"])

    def wait_state(self, name):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if mock_moonraker.real_printer(self.pid).snapshot().get("state") == name:
                return True
            time.sleep(0.05)
        return False


if __name__ == "__main__":
    unittest.main()

"""Print anyway: Confirm Print advises, the person decides. Only the printer's own refusals stop a start."""

import os
import sys
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))

import file_library     # noqa: E402
import maintenance      # noqa: E402
import mock_moonraker   # noqa: E402
import print_gate       # noqa: E402
import print_queue      # noqa: E402
import printer_control  # noqa: E402


class PrintAnywayCase(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        file_library.reset()
        file_library.add_samples()
        maintenance.reset_log()
        print_queue.reset()
        self.addCleanup(print_queue.reset)
        self.addCleanup(mock_moonraker.reset_all)
        self.addCleanup(file_library.reset)

    def test_wrong_colour_can_be_printed_past_with_one_tap(self):
        with mock_moonraker.use_printer("u1-garage"):
            mock_moonraker.load_filament("T0", 1)          # white, where the file wants orange
            gate = print_gate.summary("3dbenchy_pla.gcode")
            self.assertEqual(gate["verdict"], "blocked")
            self.assertTrue(gate["can_override"])
            self.assertEqual(gate["hard"], [])
            with self.assertRaises(printer_control.PrintBlocked):
                printer_control.start_print("3dbenchy_pla.gcode", confirmed=True)
            state = printer_control.start_print("3dbenchy_pla.gcode", confirmed=True, override=True)
        self.assertEqual(state["state"], "printing")

    def test_override_needs_the_confirm_press_too(self):
        with mock_moonraker.use_printer("u1-garage"):
            mock_moonraker.load_filament("T0", 1)
            with self.assertRaises(printer_control.PrintBlocked):
                printer_control.start_print("3dbenchy_pla.gcode", override=True)

    def test_preflight_problems_are_advice_too(self):
        mock_moonraker.cancel_print()
        gate = print_gate.summary("unsafe_example_purge_past_bed.gcode")
        self.assertTrue(gate["can_override"])
        state = printer_control.start_print("unsafe_example_purge_past_bed.gcode",
                                            confirmed=True,
                                            override=True)
        self.assertEqual(state["state"], "printing")

    def test_a_busy_printer_is_never_printed_past(self):
        # the default demo printer is printing
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertTrue(gate["hard"])
        self.assertFalse(gate["can_override"])
        with self.assertRaises(printer_control.PrintBlocked):
            printer_control.start_print("3dbenchy_pla.gcode", confirmed=True, override=True)

    def test_the_bed_tick_is_a_reminder_not_a_lock(self):
        mock_moonraker.cancel_print()
        printer_id = mock_moonraker.selected_printer_id()
        print_queue.print_ended(printer_id, "calibration_cube.gcode")
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertTrue(gate.get("bed_check"))
        with self.assertRaises(printer_control.PrintBlocked):
            printer_control.start_print("3dbenchy_pla.gcode", confirmed=True)
        state = printer_control.start_print("3dbenchy_pla.gcode", confirmed=True, override=True)
        self.assertEqual(state["state"], "printing")

    def test_a_person_can_start_a_held_queue_item_anyway_but_automation_never_does(self):
        mock_moonraker.cancel_print()
        printer_id = mock_moonraker.selected_printer_id()
        print_queue.print_ended(printer_id, "calibration_cube.gcode")
        print_queue.add("3dbenchy_pla.gcode")
        got = print_queue.start_next(printer_id, confirmed=True, automatic=True, override=True)
        self.assertIn("held", got)
        got = print_queue.start_next(printer_id, confirmed=True, override=True)
        self.assertIn("started", got, got)


if __name__ == "__main__":
    unittest.main()

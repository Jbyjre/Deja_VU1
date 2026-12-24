"""Tests for backend/print_gate.py and the start-print interlock in printer_control.py."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "backend"))

import file_library     # noqa: E402
import maintenance      # noqa: E402
import mock_moonraker   # noqa: E402
import print_gate       # noqa: E402
import print_queue      # noqa: E402
import printer_control  # noqa: E402


class GateCase(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        file_library.reset()
        file_library.add_samples()
        maintenance.reset_log()
        print_queue.reset()                 # no bed left waiting to be cleared by another test
        self.addCleanup(print_queue.reset)

    def tearDown(self):
        mock_moonraker.reset_all()
        file_library.reset()
        maintenance.reset_log()


class TestGate(GateCase):
    def test_colour_changes_come_with_a_cost(self):
        gate = print_gate.summary("two_benchies_two_colours.gcode")
        self.assertEqual(gate["colour_changes"]["head_changes"], 240)
        # no prime tower in this file
        self.assertIsNone(gate["colour_changes"]["tower_cost"])
        self.assertIsNone(print_gate.summary("3dbenchy_pla.gcode")["colour_changes"])

    def test_busy_printer_blocks(self):
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["verdict"], "blocked")
        self.assertTrue(any("busy" in r for r in gate["blocking"]))

    def test_preflight_errors_block(self):
        mock_moonraker.cancel_print()
        gate = print_gate.summary("unsafe_example_purge_past_bed.gcode")
        self.assertEqual(gate["verdict"], "blocked")
        self.assertTrue(any("Pre-flight" in r for r in gate["blocking"]))

    def test_wrong_colour_blocks(self):
        with mock_moonraker.use_printer("u1-garage"):
            mock_moonraker.load_filament("T0", 1)          # White, where the cube wants orange
            gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["verdict"], "blocked")
        self.assertEqual(gate["filament"][0]["status"], "mismatch")

    def test_the_demo_tour_can_really_print_a_sample(self):
        # The idle demo printer has what the sample files were sliced for,
        # so "Files -> Add sample files -> Print..." ends in a started print.
        with mock_moonraker.use_printer("u1-garage"):
            gate = print_gate.summary("3dbenchy_pla.gcode")
            # nothing is wrong with a practice printer at the start
            self.assertEqual(gate["verdict"], "clear", gate["blocking"])
            self.assertEqual(
                print_gate.summary("hex_coaster_three_colour.gcode")["verdict"], "clear")
            # The green sample does not fit the orange on T0: it is refused, the head with green is offered, and Print anyway starts it.
            green = print_gate.summary("benchy_gear_vase_skip_one.gcode")
            self.assertEqual(green["verdict"], "blocked")
            self.assertIn("T2", green["fixes"][0]["label"])
            state = printer_control.start_print("benchy_gear_vase_skip_one.gcode",
                                                confirmed=True,
                                                override=True)
            self.assertEqual(state["state"], "printing")
            # The file's own object labels arrive as the printer's plate, ready to skip one.
            self.assertEqual(len(state["objects"]["list"]), 3)
            skipped = printer_control.exclude_object("SPUR_GEAR.STL_ID_1_COPY_0")
            self.assertEqual(skipped["objects"]["excluded"], ["SPUR_GEAR.STL_ID_1_COPY_0"])

    def test_matching_file_needs_only_a_confirm_for_overdue_maintenance(self):
        mock_moonraker.cancel_print()
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["filament"][0]["status"], "match")
        overdue = maintenance.get_status()["summary"]["overdue"]
        self.assertEqual(gate["verdict"], "confirm" if overdue else "clear")
        self.assertGreater(gate["cost"]["total_cost"], 0)
        self.assertIn("score", gate["health"])

    def test_clear_when_everything_is_fine(self):
        mock_moonraker.cancel_print()
        for task in maintenance.TASKS:
            maintenance.mark_done(task["id"])
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["verdict"], "clear")
        self.assertEqual(gate["health"]["score"], 100)

    def test_wrong_material_blocks_and_health_agrees(self):
        # The research reproduction: PLA needed, PETG loaded, the same colour.
        # The gate refused it while health said 100 / good.
        with mock_moonraker.use_printer("u1-garage"):
            for task in maintenance.TASKS:
                maintenance.mark_done(task["id"])
            wanted = print_gate.summary("3dbenchy_pla.gcode")["filament"][0]["expected_hex"]
            mock_moonraker.set_filament({"toolhead": "T0", "color_hex": wanted, "material": "PETG"})
            gate = print_gate.summary("3dbenchy_pla.gcode")
            # The printer's own gauge checks the job it has loaded: give it this one.
            loaded = {"filename": "3dbenchy_pla.gcode", "required_filament": [
                {"toolhead": "T0", "expected_color_hex": wanted, "expected_material": "PLA"}]}
            with mock.patch.object(mock_moonraker,
                                   "get_current_job_requirements",
                                   return_value=loaded):
                gauge = print_gate.printer_health()
        self.assertEqual(gate["verdict"], "blocked")
        self.assertTrue(gate["filament"][0]["material_mismatch"])
        self.assertTrue(any("PETG" in r for r in gate["blocking"]))
        self.assertEqual(gate["health"]["band"], "blocked")
        self.assertTrue(gate["health"]["blocked"])
        self.assertLessEqual(gate["health"]["score"], print_gate.BLOCKED_CEILING)
        self.assertTrue(any("Wrong material" in d["reason"] for d in gate["health"]["deductions"]))
        self.assertEqual(sum(d["points"] for d in gate["health"]["deductions"]),
                         gate["health"]["score"] - 100)
        self.assertEqual(gauge["band"], "blocked")
        self.assertLessEqual(gauge["score"], print_gate.BLOCKED_CEILING)
        self.assertEqual(gauge["scope"], "printer")

    def test_every_blocked_gate_has_a_blocked_health(self):
        mock_moonraker.cancel_print()
        gate = print_gate.summary("unsafe_example_purge_past_bed.gcode")
        self.assertEqual(gate["verdict"], "blocked")
        self.assertEqual(gate["health"]["band"], "blocked")
        self.assertEqual(gate["health"]["blocking"], gate["blocking"])
        # the default demo printer prints again
        mock_moonraker.reset_all()
        busy = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(busy["verdict"], "blocked")
        self.assertEqual(busy["health"]["band"], "blocked")

    def test_a_bed_waiting_to_be_cleared_needs_a_confirm(self):
        mock_moonraker.cancel_print()
        for task in maintenance.TASKS:
            maintenance.mark_done(task["id"])
        print_queue.print_ended(mock_moonraker.selected_printer_id(), "earlier.gcode")
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["verdict"], "confirm")
        self.assertTrue(any("earlier.gcode" in w and "bed" in w for w in gate["warnings"]))

    def test_a_file_that_is_not_there_is_refused_in_words(self):
        with self.assertRaises(ValueError) as ctx:
            print_gate.summary("never_added.gcode")
        self.assertIn("No file called never_added.gcode", str(ctx.exception))

    def test_models_cannot_be_printed(self):
        with self.assertRaises(ValueError):
            print_gate.summary("spur_gear_24t.stl")


class TestFixes(GateCase):
    """Each refusal comes with its way out: a place to go, never a start."""

    def kinds(self, gate):
        return [f["kind"] for f in gate["fixes"]]

    def test_busy_printer_offers_the_queue(self):
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(self.kinds(gate)[0], "queue")
        self.assertEqual(gate["fixes"][0]["label"], "Add it to the queue")

    def test_no_queue_offer_when_the_queue_is_switched_off(self):
        with mock.patch.object(print_gate.modules,
                               "is_enabled",
                               side_effect=lambda m: m != "print_queue"):
            gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertNotIn("queue", self.kinds(gate))

    def test_wrong_colour_offers_what_is_loaded_and_the_slicer_when_the_model_is_here(self):
        with open(os.path.join(file_library.FILES_DIR, "3dbenchy_pla.gcode"), "rb") as fh:
            data = fh.read()
        file_library.save("from_model.gcode",
                          data,
                          origin="slicer",
                          note='Sliced from 3dbenchy.stl with "Standard"')
        with mock_moonraker.use_printer("u1-garage"):
            mock_moonraker.load_filament("T0", 1)
            gate = print_gate.summary("from_model.gcode")
            plain = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(gate["verdict"], "blocked")
        self.assertIn("loaded", self.kinds(gate))
        slicer = [f for f in gate["fixes"] if f["kind"] == "slicer"]
        self.assertEqual(slicer, [{
            "kind": "slicer", "label": "Open 3dbenchy.stl in the Slicer", "model": "3dbenchy.stl"
        }])
        # a file not sliced here names no model
        self.assertNotIn("slicer", self.kinds(plain))

    def test_a_clear_print_has_nothing_to_fix(self):
        mock_moonraker.cancel_print()
        for task in maintenance.TASKS:
            maintenance.mark_done(task["id"])
        self.assertEqual(print_gate.summary("3dbenchy_pla.gcode")["fixes"], [])

    def test_one_button_per_kind(self):
        gate = print_gate.summary("3dbenchy_pla.gcode")
        self.assertEqual(len(self.kinds(gate)), len(set(self.kinds(gate))))


class TestHealth(unittest.TestCase):
    def test_deductions_are_listed_and_add_up(self):
        maint = {"tasks": [{"status": "overdue"}, {"status": "due_soon"}]}
        rows = [{"toolhead": "T0", "status": "mismatch"}]
        pre = {"errors": [1], "warnings": [1, 2]}
        h = print_gate.health(pre, rows, maint)
        self.assertEqual(h["score"], 100 - 15 - 5 - 35 - 40 - 16 if 100 - 111 > 0 else 0)
        self.assertEqual(h["band"], "poor")
        self.assertEqual(len(h["deductions"]), 5)
        self.assertFalse(h["blocked"])

    def test_a_blocked_start_caps_the_score_and_names_the_band(self):
        rows = [{"toolhead": "T0", "status": "match", "material_mismatch": True}]
        h = print_gate.health(None, rows, {"tasks": []},
                              ["T0 has PETG loaded, but the file needs PLA"])
        self.assertEqual(h["band"], "blocked")
        self.assertEqual(h["score"], print_gate.BLOCKED_CEILING)
        self.assertEqual([d["points"] for d in h["deductions"]], [-35, -11])
        self.assertIn("Confirm Print would refuse", h["deductions"][1]["reason"])

    def test_no_blocker_never_reads_blocked(self):
        h = print_gate.health(None, [{"toolhead": "T0", "status": "match"}], {"tasks": []}, [])
        self.assertEqual((h["score"], h["band"], h["blocked"]), (100, "good", False))

    def test_a_low_blocked_score_is_not_raised(self):
        h = print_gate.health({"errors": [1], "warnings": []},
                              [{"toolhead": "T0", "status": "mismatch"}],
                              {"tasks": [{"status": "overdue"}]}, ["Pre-flight: out of bounds"])
        self.assertEqual(h["score"], 100 - 15 - 35 - 40)
        self.assertEqual(h["band"], "blocked")
        self.assertEqual(len(h["deductions"]), 3)


class TestInterlock(GateCase):
    def test_blocked_print_never_starts(self):
        mock_moonraker.cancel_print()
        with self.assertRaises(printer_control.PrintBlocked):
            printer_control.start_print("unsafe_example_purge_past_bed.gcode", confirmed=True)
        self.assertEqual(mock_moonraker.get_printer_state()["state"], "ready")

    def test_warnings_need_confirmation(self):
        mock_moonraker.cancel_print()
        with self.assertRaises(printer_control.PrintBlocked) as ctx:
            printer_control.start_print("3dbenchy_pla.gcode")
        self.assertEqual(ctx.exception.gate["verdict"], "confirm")
        self.assertEqual(mock_moonraker.get_printer_state()["state"], "ready")

    def test_confirmed_start_uploads_then_prints_the_file(self):
        mock_moonraker.cancel_print()
        state = printer_control.start_print("3dbenchy_pla.gcode", confirmed=True)
        self.assertEqual(state["state"], "printing")
        self.assertEqual(state["current_file"], "3dbenchy_pla.gcode")
        kinds = [e["kind"] for e in mock_moonraker.get_console_log()]
        self.assertEqual(kinds[:2], ["start", "upload"])        # newest first
        self.assertEqual(mock_moonraker.get_current_job()["layers"], 240)

    def test_printer_failure_is_raised_not_hidden(self):
        mock_moonraker.cancel_print()
        mock_moonraker.fail_next("start", "Klippy is shutdown")
        with self.assertRaises(mock_moonraker.PrinterCommandError):
            printer_control.start_print("3dbenchy_pla.gcode", confirmed=True)
        self.assertEqual(mock_moonraker.get_printer_state()["state"], "ready")


if __name__ == "__main__":
    unittest.main()

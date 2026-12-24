"""
Controls that are safe by design: what is locked during a print and why, the nozzle kept off the bed, a heater held to the limit its
own printer reports, one motion at a time, and a bed temperature suggestion taken only from Snapmaker's published table.
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).
    python3 -m unittest tests.test_control_safety
"""
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import control_safety  # noqa: E402
import control_view  # noqa: E402
import mock_moonraker  # noqa: E402
import printer_control  # noqa: E402
from app_part1 import _CONTROL_ACTIONS  # noqa: E402
from test_calibrate_jobs import SETTINGS  # noqa: E402
from test_real_printer import RealPrinterAPI  # noqa: E402

# The guide's table, row by row (wiki.snapmaker.com, multi-colour printing guide, Bed Temp for Textured PEI Plate).
GUIDE = {
    "PLA": (55, 65), "PETG": (60, 80), "TPU": (30, 35), "PVA": (55, 65), "PCTG": (65, 85),
    "PET": (80, 100), "ABS": (90, 100), "ASA": (90, 100), "PA": (60, 100), "PC": (80, 100),
    "PLA CF": (55, 65), "PETG CF": (60, 80), "PET CF": (70, 100), "ABS GF": (90, 100),
    "ASA CF": (90, 100), "PA6 CF": (60, 100)
}


def heads(**materials):
    return {
        name: {"filament_material": material, "filament_loaded": True}
        for name, material in materials.items()
    }


def idle(**extra):
    state = {
        "state": "ready",
        "homed_axes": "xyz",
        "toolhead_position": [135.0, 135.0, 10.0],
        "active_toolhead": "T0",
        "machine": {"min_mm": [0.0, 0.0, 0.0]},
        "tuning": {"z_offset": 0.0},
        "toolheads": {},
    }
    state.update(extra)
    return state


class TestTheTable(unittest.TestCase):
    def test_every_row_is_the_guides_row(self):
        self.assertEqual(control_safety.BED_TABLE, GUIDE)

    def test_the_source_is_named_with_its_address_and_the_day_it_was_read(self):
        self.assertTrue(control_safety.SOURCE["url"].startswith("https://wiki.snapmaker.com/"))
        self.assertRegex(control_safety.SOURCE["read"], r"^\d{4}-\d{2}-\d{2}$")

    def test_a_material_word_finds_its_row_and_an_unknown_one_finds_none(self):
        for word, row in (("PLA", "PLA"), ("pla", "PLA"), ("PETG-CF", "PETG CF"),
                          ("PLA_CF", "PLA CF"), ("PA", "PA"), ("Nylon", "PA"), ("PA6-CF", "PA6 CF"),
                          ("ABS GF", "ABS GF")):
            self.assertEqual(control_safety.material_row(word), row, word)
        for word in ("Silk PLA", "", None, "wood", 5):
            self.assertIsNone(control_safety.material_row(word), word)


class TestBedAdvice(unittest.TestCase):
    def advice(self, state=None, **kw):
        return control_safety.bed_advice(state or idle(toolheads=heads(T0="PLA")),
                                         control_safety.TEXTURED, **kw)

    def test_one_material_suggests_the_middle_of_snapmakers_range_and_says_so(self):
        for material, middle in (("PLA", 60), ("PETG", 70), ("ABS", 95), ("TPU", 33)):
            got = self.advice(idle(toolheads=heads(T0=material)))
            self.assertEqual((got["state"], got["suggested_c"]), ("ok", middle), material)
            low, high = GUIDE[material]
            self.assertEqual(got["range"], [low, high])
            self.assertIn(f"{low} to {high} °C", got["why"])

    def test_several_materials_use_the_range_they_share(self):
        got = self.advice(idle(toolheads=heads(T0="PLA", T1="PETG")))
        self.assertEqual((got["state"], got["range"], got["suggested_c"]), ("ok", [60, 65], 63))

    def test_materials_with_no_shared_range_get_no_figure_and_the_ranges_are_listed(self):
        got = self.advice(idle(toolheads=heads(T0="PLA", T1="ABS")))
        self.assertEqual((got["state"], got["suggested_c"]), ("conflict", None))
        self.assertIn("PLA 55 to 65", got["why"])
        self.assertIn("ABS 90 to 100", got["why"])

    def test_a_material_the_table_lacks_is_never_given_a_figure(self):
        got = self.advice(idle(toolheads=heads(T0="Silk PLA")))
        self.assertEqual((got["state"], got["suggested_c"]), ("none", None))
        self.assertIn("no row for Silk PLA", got["why"])
        mixed = self.advice(idle(toolheads=heads(T0="PLA", T1="Silk PLA")))
        self.assertEqual(mixed["suggested_c"], 60)
        self.assertIn("No row for Silk PLA", mixed["why"])

    def test_no_loaded_material_and_an_empty_head_give_nothing(self):
        self.assertIsNone(
            self.advice(idle(toolheads={"T0": {"filament_material": None, "filament_loaded": None}
                                        }))["suggested_c"])
        self.assertIsNone(
            self.advice(
                idle(toolheads={"T0": {"filament_material": "PLA", "filament_loaded": False}}))
            ["suggested_c"])

    def test_another_plate_has_no_table_so_no_figure(self):
        got = control_safety.bed_advice(idle(toolheads=heads(T0="PLA")), control_safety.OTHER)
        self.assertEqual((got["state"], got["suggested_c"]), ("other_plate", None))
        self.assertIn("textured PEI plate only", got["why"])

    def test_a_running_print_sets_its_own_bed(self):
        got = self.advice(idle(state="printing", toolheads=heads(T0="PLA")))
        self.assertEqual((got["state"], got["suggested_c"]), ("printing", None))

    def test_a_bed_limit_under_the_range_is_said_and_nothing_is_suggested(self):
        got = self.advice(idle(toolheads=heads(T0="ABS")), ceiling=90)
        self.assertEqual((got["state"], got["suggested_c"]), ("above_limit", None))

    def test_nothing_is_suggested_before_the_printer_answers(self):
        self.assertEqual(control_safety.bed_advice(None)["state"], "none")

    def test_the_plate_is_remembered_and_a_bad_value_is_refused(self):
        self.assertEqual(control_safety.get_plate(), control_safety.TEXTURED)
        self.addCleanup(control_safety.set_plate, control_safety.TEXTURED)
        control_safety.set_plate(control_safety.OTHER)
        self.assertEqual(control_safety.get_plate(), control_safety.OTHER)
        with self.assertRaises(ValueError):
            control_safety.set_plate("gold")


class TestTheNozzleAndTheBed(unittest.TestCase):
    def test_a_move_down_that_stays_above_the_floor_passes_and_one_through_it_is_refused_with_the_room_left(
            self):
        self.assertIsNone(control_safety.z_refusal(idle(), delta=-5))
        why = control_safety.z_refusal(idle(), delta=-10)
        self.assertIn("9.90 mm of room", why)
        self.assertIn("0.1 mm", why)

    def test_a_move_up_is_never_refused_and_an_unknown_position_refuses_a_move_down_only(self):
        blind = idle(toolhead_position=None)
        self.assertIsNone(control_safety.z_refusal(blind, delta=5))
        self.assertIn("has not said where the nozzle is", control_safety.z_refusal(blind, delta=-1))

    def test_a_target_below_the_floor_is_refused_and_a_target_above_it_passes(self):
        self.assertIsNone(control_safety.z_refusal(idle(), new_z=0.5))
        self.assertIn("closer than 0.1 mm", control_safety.z_refusal(idle(), new_z=0.0))

    def test_a_negative_z_offset_raises_the_floor_by_the_same_amount(self):
        self.assertEqual(control_safety.z_floor(idle(tuning={"z_offset": -0.15})), 0.25)
        self.assertEqual(control_safety.z_floor(idle(tuning={"z_offset": 0.2})), 0.1)
        self.assertEqual(control_safety.z_floor(idle(tuning={})), 0.1)

    def test_a_nudge_down_needs_the_offset_and_the_position_and_keeps_the_margin(self):
        mid_print = idle(state="printing",
                         toolhead_position=[100, 100, 0.2],
                         tuning={"z_offset": 0.0})
        self.assertIsNone(control_safety.nudge_refusal(mid_print, -0.05))
        self.assertIn("under the 0.1 mm", control_safety.nudge_refusal(mid_print, -0.15))
        self.assertIsNone(control_safety.nudge_refusal(mid_print, 0.1))
        self.assertIn("has not said", control_safety.nudge_refusal(idle(tuning={}), -0.05))
        self.assertIn("has not said",
                      control_safety.nudge_refusal(idle(toolhead_position=None), -0.05))

    def test_heaters_never_go_above_what_the_printer_says_or_the_apps_own_ceiling(self):
        self.assertEqual(control_safety.heater_ceiling({"extruder": 250.0}, "extruder", 300), 250.0)
        self.assertEqual(control_safety.heater_ceiling({"extruder": 400.0}, "extruder", 300), 300.0)
        self.assertEqual(control_safety.heater_ceiling({}, "extruder", 300), 300.0)
        self.assertEqual(control_safety.heater_ceiling({"extruder": "hot"}, "extruder", 300), 300.0)


class TestWhatIsLocked(unittest.TestCase):
    def test_a_print_locks_what_moves_the_head_and_says_why_for_each(self):
        got = control_safety.locks(idle(state="printing"))
        for name in control_safety.LOCKED_IN_A_PRINT:
            self.assertFalse(got[name]["ok"], name)
            self.assertTrue(got[name]["why"], name)
        for name in control_safety.ALWAYS_OK:
            self.assertTrue(got[name]["ok"], name)

    def test_a_paused_print_still_locks_motion_but_lets_filament_be_extruded(self):
        got = control_safety.locks(idle(state="paused"))
        self.assertFalse(got["jog"]["ok"])
        self.assertTrue(got["extrude"]["ok"])

    def test_an_idle_homed_printer_allows_everything(self):
        got = control_safety.locks(idle())
        self.assertTrue(all(row["ok"] for row in got.values()), got)

    def test_moves_wait_for_the_printer_to_say_it_is_homed(self):
        self.assertIn("not said whether it is homed",
                      control_safety.locks(idle(homed_axes=None))["jog"]["why"])
        self.assertIn("Home the printer first",
                      control_safety.locks(idle(homed_axes=""))["move"]["why"])

    def test_no_head_on_the_toolhead_locks_extruding(self):
        self.assertIn("Pick one up",
                      control_safety.locks(idle(active_toolhead=None))["extrude"]["why"])

    def test_a_lost_link_and_a_waiting_printer_lock_everything_in_words(self):
        for state in (idle(link_lost=True), None, {}):
            got = control_safety.locks(state)
            self.assertFalse(any(row["ok"] for row in got.values()))
            self.assertTrue(all(row["why"] for row in got.values()))

    def test_a_calibration_in_progress_locks_everything_with_its_own_sentence(self):
        got = control_safety.locks(idle(), "The printer is tuning a heater for you")
        self.assertTrue(
            all(not row["ok"] and "tuning a heater" in row["why"]
                for name, row in got.items()
                if name != "z_nudge"))

    def test_every_control_route_is_classified_so_a_new_one_cannot_slip_in_unchecked(self):
        classified = set(control_safety.ROUTE_TO_ACTION) | set(control_safety.NEVER_HELD)
        settings = {
            "filament", "head-map", "temperature", "bed-temperature", "fan", "speed", "flow",
            "pressure-advance", "limits", "z-nudge", "led", "runout", "fan-generic", "gcode",
            "exclude", "start", "resume", "discard-saved-print", "mesh-profile", "mesh-measure",
            "mesh-measure-stop", "pid-tune", "shaper-tune", "shaper-read"
        }
        known = classified | {"/api/printer/control/" + name for name in settings}
        self.assertEqual({r for r in _CONTROL_ACTIONS} - known, set())


class TestOneMotionAtATime(unittest.TestCase):
    def setUp(self):
        control_safety.reset()
        self.addCleanup(control_safety.reset)

    def test_a_second_motion_is_refused_while_the_first_runs_and_the_slot_is_freed_afterwards(self):
        with control_safety.one_motion_at_a_time("p1", "/api/printer/control/jog"):
            self.assertEqual(control_safety.motion_running("p1"), "Moving the head")
            with self.assertRaises(control_safety.ControlBusy) as caught:
                with control_safety.one_motion_at_a_time("p1", "/api/printer/control/home"):
                    pass
            self.assertIn("Moving the head is still running", str(caught.exception))
        self.assertIsNone(control_safety.motion_running("p1"))
        with control_safety.one_motion_at_a_time("p1", "/api/printer/control/home"):
            pass

    def test_another_printer_a_setting_and_every_stop_pass_while_a_motion_runs(self):
        with control_safety.one_motion_at_a_time("p1", "/api/printer/control/move"):
            for printer, route in (
                ("p2", "/api/printer/control/jog"),
                ("p1", "/api/printer/control/speed"),
                ("p1", "/api/printer/control/temperature"),
                ("p1", "/api/printer/control/estop"),
                ("p1", "/api/printer/control/pause"),
                ("p1", "/api/printer/control/cancel"),
                ("p1", "/api/printer/control/restart"),
            ):
                with control_safety.one_motion_at_a_time(printer, route):
                    pass

    def test_a_motion_that_fails_still_frees_the_slot(self):
        with self.assertRaises(RuntimeError):
            with control_safety.one_motion_at_a_time("p1", "/api/printer/control/extrude"):
                raise RuntimeError("the printer refused")
        self.assertIsNone(control_safety.motion_running("p1"))

    def test_two_presses_at_once_let_exactly_one_through(self):
        inside, release, outcomes = threading.Event(), threading.Event(), []

        def first():
            with control_safety.one_motion_at_a_time("p1", "/api/printer/control/tool"):
                inside.set()
                release.wait(5)
            outcomes.append("ran")

        thread = threading.Thread(target=first)
        thread.start()
        self.assertTrue(inside.wait(5))
        try:
            with control_safety.one_motion_at_a_time("p1", "/api/printer/control/feed"):
                outcomes.append("second ran")
        except control_safety.ControlBusy:
            outcomes.append("second refused")
        release.set()
        thread.join(5)
        self.assertEqual(sorted(outcomes), ["ran", "second refused"])


class TestOnPracticePrinters(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)

    def test_the_view_for_a_printing_practice_printer_locks_the_motion_controls_and_names_the_limits(
            self):
        with mock_moonraker.selection_only("u1-workshop"):
            got = control_view.view()
        self.assertFalse(got["locks"]["jog"]["ok"])
        self.assertTrue(got["locks"]["temperature"]["ok"])
        self.assertEqual(got["limits"]["heads"]["T0"], printer_control.MAX_TEMP)
        self.assertEqual(got["limits"]["bed"], printer_control.MAX_BED_TEMP)
        self.assertFalse(got["limits"]["from_printer"])
        self.assertEqual(got["bed_advice"]["state"], "printing")

    def test_a_hand_move_to_the_bed_is_refused_on_an_idle_practice_printer(self):
        with mock_moonraker.selection_only("u1-garage"):
            self.assertEqual(mock_moonraker.get_printer_state()["toolhead_position"][2], 0.0)
            with self.assertRaises(ValueError) as caught:
                printer_control.jog("Z", -1)
            self.assertIn("closer than 0.1 mm", str(caught.exception))
            printer_control.jog("Z", 5)
            with self.assertRaises(ValueError):
                printer_control.move_to(z=0)
            printer_control.jog("Z", -1)

    def test_a_macro_is_refused_during_a_print_and_says_why(self):
        with mock_moonraker.selection_only("u1-workshop"):
            macros = (mock_moonraker.get_printer_state().get("tuning") or {}).get("macros") or []
            self.assertTrue(macros)
            with self.assertRaises(ValueError) as caught:
                printer_control.run_macro(macros[0])
            self.assertIn("Not while a print is running or paused", str(caught.exception))

    def test_during_a_print_every_motion_route_refuses_in_words_and_every_setting_goes_through(
            self):
        bodies = {
            "/api/printer/control/home": {"axes": ["X"]},
            "/api/printer/control/jog": {"axis": "X", "distance": 1},
            "/api/printer/control/move": {"x": 10},
            "/api/printer/control/extrude": {"length": 5},
            "/api/printer/control/tool": {"toolhead": "T1"},
            "/api/printer/control/feed": {"toolhead": "T1"},
            "/api/printer/control/motors-off": {},
            "/api/printer/control/bed-mesh": {},
            "/api/printer/control/macro": {"name": "ANYTHING"},
        }
        calls = {
            "/api/printer/control/home": lambda b: printer_control.home(b["axes"]),
            "/api/printer/control/jog": lambda b: printer_control.jog(b["axis"], b["distance"]),
            "/api/printer/control/move": lambda b: printer_control.move_to(b["x"]),
            "/api/printer/control/extrude": lambda b: printer_control.extrude(b["length"]),
            "/api/printer/control/tool": lambda b: printer_control.pick_up(b["toolhead"]),
            "/api/printer/control/feed": lambda b: printer_control.feed(b["toolhead"]),
            "/api/printer/control/motors-off": lambda b: printer_control.motors_off(),
            "/api/printer/control/bed-mesh": lambda b: printer_control.bed_mesh(),
            "/api/printer/control/macro": lambda b: printer_control.run_macro(b["name"])
        }
        self.assertEqual(set(calls), set(control_safety.ROUTE_TO_ACTION))
        with mock_moonraker.selection_only("u1-workshop"):
            self.assertEqual(mock_moonraker.get_printer_state()["state"], "printing")
            for route, call in calls.items():
                with self.assertRaises(ValueError, msg=route) as caught:
                    call(bodies[route])
                self.assertGreater(len(str(caught.exception)), 20, route)
            printer_control.set_temperature("T0", 200)
            printer_control.set_bed_temperature(60)
            printer_control.set_fan(40)
            printer_control.set_factor("speed", 110)


class OnARealPrinter(RealPrinterAPI):
    """A stand-in Moonraker whose configuration gives lower limits than the app's own."""

    def prepare_fake(self):
        fake = self.fake
        settings = {name: dict(row) for name, row in SETTINGS.items()}
        settings["heater_bed"]["max_temp"] = 100.0
        fake.objects = sorted(set(fake.objects) | {"configfile"})
        fake.status["configfile"] = {
            "settings": settings, "save_config_pending": False, "save_config_pending_items": {}
        }

    def setUp(self):
        super().setUp()
        control_safety.reset()
        self.addCleanup(control_safety.reset)
        self.q = "?printer=" + self.pid

    def test_a_target_above_the_printers_own_limit_is_refused_naming_the_limit(self):
        status, body = self.request("/api/printer/control/temperature" + self.q,
                                    {"toolhead": "T2", "target": 280})
        self.assertEqual(status, 400, body)
        self.assertIn("T2's limit on this printer is 250 °C", body["error"])
        status, body = self.request("/api/printer/control/bed-temperature" + self.q,
                                    {"target": 110})
        self.assertEqual(status, 400, body)
        self.assertIn("bed's limit on this printer is 100 °C", body["error"])
        status, _ = self.request("/api/printer/control/temperature" + self.q,
                                 {"toolhead": "T2", "target": 240})
        self.assertEqual(status, 200)
        status, _ = self.request("/api/printer/control/bed-temperature" + self.q, {"target": 100})
        self.assertEqual(status, 200)

    def test_the_safety_card_reports_the_printers_limits_and_where_they_came_from(self):
        status, body = self.request("/api/printer/safety" + self.q)
        self.assertEqual(status, 200, body)
        self.assertTrue(body["limits"]["from_printer"])
        self.assertEqual((body["limits"]["heads"]["T2"], body["limits"]["bed"]), (250.0, 100.0))
        self.assertEqual(body["limits"]["heads"]["T0"], 300.0)
        self.assertTrue(body["locks"]["jog"]["ok"], body["locks"]["jog"])

    def test_a_real_printers_nozzle_is_kept_off_the_bed_and_a_busy_printer_refuses_a_second_motion(
            self):
        status, body = self.request("/api/printer/control/jog" + self.q,
                                    {"axis": "Z", "distance": -10})
        self.assertEqual(status, 400, body)
        self.assertIn("closer than 0.1 mm", body["error"])
        status, _ = self.request("/api/printer/control/jog" + self.q, {"axis": "Z", "distance": -5})
        self.assertEqual(status, 200)
        with control_safety.one_motion_at_a_time(self.pid, "/api/printer/control/tool"):
            status, body = self.request("/api/printer/control/jog" + self.q,
                                        {"axis": "X", "distance": 1})
            self.assertEqual(status, 409, body)
            self.assertTrue(body["busy"])
            self.assertIn("Changing the head is still running", body["error"])
            status, _ = self.request("/api/printer/control/speed" + self.q, {"percent": 100})
            self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()

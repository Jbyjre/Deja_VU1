"""Tests for backend/day_plan.py and the planned starts in print_queue.py ("Fit it to your day")."""

import os
import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import day_plan         # noqa: E402
import file_library     # noqa: E402
import maintenance      # noqa: E402
import mock_moonraker   # noqa: E402
import modules          # noqa: E402
import print_queue      # noqa: E402
from test_api import APITestCase   # noqa: E402

# 22:00 in a browser five hours behind UTC
NIGHT = datetime(2026, 12, 16, 3, 0, tzinfo=timezone.utc)
EAST_COAST = -300


def two_hour_file_with_a_change_halfway():
    lines = ["; estimated printing time (normal mode) = 2h 0m 0s", "G28", "G90", "M83"]
    for layer in range(20):
        lines += [
            ";LAYER_CHANGE", f";Z:{0.2 * (layer + 1):.2f}", f"G1 Z{0.2 * (layer + 1):.2f} F600"
        ]
        if layer == 10:
            lines.append("M600")
        lines += [f"G1 X{10 + k * 5} Y{10 + (k % 2) * 50} E1 F1200" for k in range(10)]
    return ("\n".join(lines) + "\n").encode()


class _Setup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = mock.patch.object(day_plan, "_PATH", os.path.join(self.tmp, "day_plan.json"))
        self.path.start()
        self.quiet = mock.patch.object(day_plan, "_from_quiet_hours", return_value=None)
        self.quiet.start()
        mock_moonraker.reset_all()
        file_library.reset()
        file_library.add_samples()
        mock_moonraker.cancel_print()
        print_queue.reset()
        maintenance.reset_log()
        for task in maintenance.TASKS:
            maintenance.mark_done(task["id"])
        file_library.save("change_half.gcode", two_hour_file_with_a_change_halfway())

    def tearDown(self):
        self.path.stop()
        self.quiet.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        mock_moonraker.reset_all()
        file_library.reset()
        print_queue.reset()
        maintenance.reset_log()


class DayPlanCase(_Setup):
    def test_hours_are_the_default_until_set_and_can_wrap_past_midnight(self):
        self.assertEqual(day_plan.get_hours(), {"from": 8, "to": 23, "source": "default"})
        day_plan.set_hours(20, 2)
        self.assertEqual(day_plan.get_hours()["source"], "yours")
        hours = day_plan.get_hours()
        self.assertTrue(day_plan.around(datetime(2026, 1, 1, 23, 30), hours))
        self.assertTrue(day_plan.around(datetime(2026, 1, 1, 1, 0), hours))
        self.assertFalse(day_plan.around(datetime(2026, 1, 1, 12, 0), hours))
        for bad in ((5, 5), (24, 3), ("x", 3), (None, 2)):
            with self.assertRaises(ValueError):
                day_plan.set_hours(*bad)

    def test_quiet_hours_give_the_hours_when_none_are_saved(self):
        self.quiet.stop()
        with mock.patch.object(day_plan, "_from_quiet_hours", return_value={"from": 7, "to": 22}):
            self.assertEqual(day_plan.get_hours(), {"from": 7, "to": 22, "source": "quiet hours"})
        self.quiet.start()

    def test_a_late_start_puts_the_change_and_the_end_at_night_and_a_morning_start_fixes_both(self):
        plan = day_plan.plan("change_half.gcode", now_utc=NIGHT, offset_min=EAST_COAST)
        self.assertTrue(plan["known"])
        self.assertEqual((plan["stops"], plan["total_s"], plan["unknown_stops"]), (1, 7200, 0))
        now, best = plan["options"]
        self.assertEqual((now["kind"], now["start"]["clock"], now["away"]), ("now", "22:00", 1))
        # 22:59 is still in the default 8:00 to 23:00
        self.assertTrue(now["moments"][0]["around"])
        self.assertEqual(now["moments"][0]["what"], "a filament change")
        self.assertTrue(now["moments"][-1]["end"])
        self.assertEqual((best["kind"], best["away"]), ("best", 0))
        self.assertTrue(all(m["around"] for m in best["moments"]))
        self.assertGreater(best["start"]["epoch"], now["start"]["epoch"])
        # The change falls about an hour in, where the file puts it.
        change = best["moments"][0]["at"]["epoch"] - best["start"]["epoch"]
        self.assertTrue(2400 < change < 4800, change)
        # The epoch is the real instant: 22:00 five hours behind UTC is 03:00 UTC.
        self.assertEqual(now["start"]["epoch"], int(NIGHT.timestamp()))

    def test_a_print_that_fits_now_gets_no_second_option(self):
        midday = datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc)        # 10:00 on the east coast
        plan = day_plan.plan("change_half.gcode", now_utc=midday, offset_min=EAST_COAST)
        self.assertEqual([o["kind"] for o in plan["options"]], ["now"])
        self.assertEqual(plan["options"][0]["away"], 0)

    def test_a_busy_printer_moves_the_first_start_to_when_it_is_free(self):
        mock_moonraker.start_print("3dbenchy_pla.gcode")
        plan = day_plan.plan("change_half.gcode", now_utc=NIGHT, offset_min=EAST_COAST)
        self.assertIn("busy_until", plan)
        self.assertGreaterEqual(plan["options"][0]["start"]["epoch"],
                                plan["busy_until"]["epoch"] - 300)

    def test_a_file_without_a_length_gives_a_reason_and_no_clock(self):
        with mock.patch.object(day_plan, "_file_facts", return_value=(None, [], "no length")):
            plan = day_plan.plan("change_half.gcode", now_utc=NIGHT)
        self.assertFalse(plan["known"])
        self.assertNotIn("options", plan)
        self.assertEqual(plan["reason"], "no length")
        with self.assertRaises(ValueError):
            day_plan.plan("")


class PlannedStartCase(_Setup):
    def test_a_planned_file_waits_for_its_time_and_start_next_skips_it(self):
        at = time.time() + 3600
        q = print_queue.add("change_half.gcode", start_at=at)
        self.assertEqual(q["items"][0]["start_at"], int(at))
        print_queue.add("3dbenchy_pla.gcode")
        result = print_queue.start_next()
        self.assertEqual(result["started"]["filename"], "3dbenchy_pla.gcode")
        # the printer is busy, and the time hasn't come
        self.assertEqual(print_queue.start_due(), [])

    def test_it_starts_by_itself_at_the_time_with_the_print_anyway_choice(self):
        at = time.time() + 60
        print_queue.add("change_half.gcode", start_at=at, override=True)
        self.assertEqual(print_queue.start_due(now=at - 30), [])
        done = print_queue.start_due(now=at + 1)
        self.assertEqual(len(done), 1)
        self.assertEqual(mock_moonraker.get_printer_state()["state"], "printing")
        self.assertEqual(mock_moonraker.get_printer_state()["current_file"], "change_half.gcode")

    def test_a_print_that_ended_after_planning_holds_it_for_the_bed(self):
        at = time.time() + 60
        print_queue.add("change_half.gcode", start_at=at)
        mock_moonraker.start_print("3dbenchy_pla.gcode")
        later = datetime.now() + timedelta(seconds=5)
        with mock.patch("print_queue.datetime") as clock:
            clock.now.return_value = later
            clock.fromisoformat = datetime.fromisoformat
            print_queue.on_print_finished(mock_moonraker.selected_printer_id(),
                                          "3dbenchy_pla.gcode")
        mock_moonraker.cancel_print()
        print_queue.start_due(now=at + 1)
        self.assertNotEqual(mock_moonraker.get_printer_state().get("current_file"),
                            "change_half.gcode")
        item = print_queue.get()["items"][0]
        self.assertIn(item["status"], ("queued", "held"))

    def test_a_start_found_long_after_its_time_waits_for_the_person(self):
        at = time.time() + 60
        q = print_queue.add("change_half.gcode", start_at=at)
        self.assertEqual(print_queue.start_due(now=at + print_queue.LATE_S + 60), [])
        self.assertNotEqual(mock_moonraker.get_printer_state()["state"], "printing")
        item = print_queue.get()["items"][0]
        self.assertEqual(item["status"], "held")
        self.assertIn("Start now", item["note"])
        result = print_queue.start_next(confirmed=True, item_id=q["items"][0]["id"])
        self.assertEqual(result["started"]["filename"], "change_half.gcode")

    def test_a_planned_file_can_be_started_early_by_hand(self):
        q = print_queue.add("change_half.gcode", start_at=time.time() + 3600)
        result = print_queue.start_next(confirmed=True, item_id=q["items"][0]["id"])
        self.assertEqual(result["started"]["filename"], "change_half.gcode")

    def test_nothing_starts_by_itself_when_the_queue_is_switched_off(self):
        at = time.time() + 60
        print_queue.add("change_half.gcode", start_at=at)
        with mock.patch.object(modules, "is_enabled", return_value=False):
            self.assertEqual(print_queue.start_due(now=at + 1), [])
        self.assertNotEqual(mock_moonraker.get_printer_state()["state"], "printing")

    def test_a_start_time_must_be_soon(self):
        for bad in (time.time() - 3600, time.time() + 5 * 86400, "soon"):
            with self.assertRaises(ValueError):
                print_queue.add("change_half.gcode", start_at=bad)


class DayPlanRouteCase(APITestCase):
    def test_no_printer_means_no_plan(self):
        status, body = self.get("/api/day-plan?file=3dbenchy_pla.gcode")
        self.assertEqual((status, body), (200, {"connected": False, "demo": False}))

    def test_the_demo_has_a_plan_and_the_hours_are_saved_in_words(self):
        status, body = self.get("/api/day-plan?file=3dbenchy_pla.gcode&tz=-300&demo=1")
        self.assertEqual(status, 200)
        self.assertIn("hours", body)
        with mock.patch.object(day_plan, "_PATH", os.path.join(tempfile.mkdtemp(),
                                                               "day_plan.json")):
            status, body = self.post("/api/day-plan/hours", {"from": 9, "to": 21})
            self.assertEqual((status, body["from"], body["to"]), (200, 9, 21))
            status, body = self.post("/api/day-plan/hours", {"from": 9, "to": 9})
            self.assertEqual(status, 400)
            self.assertIn("different", body["error"])


if __name__ == "__main__":
    unittest.main()

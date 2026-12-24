"""
Per-head wear and care: the printer's own counters per head, print hours only from files that name their heads, the two
care jobs with Snapmaker's published intervals, what you record and your own tool change limit; then over HTTP on the practice
printers and against the stand-in printer (tests/fake_moonraker.py reports per-head counters and history with no file metadata).
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).
    python3 -m unittest tests.test_head_wear
"""
import datetime
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import head_wear  # noqa: E402
import logbook  # noqa: E402
import machines  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402
import moonraker_client as mc  # noqa: E402
from fake_moonraker import history_job  # noqa: E402
from test_api import APITestCase  # noqa: E402
from test_real_printer import RealPrinterAPI  # noqa: E402

TODAY = datetime.date(2026, 12, 10)


def ago(days):
    return (TODAY - datetime.timedelta(days=days)).isoformat()


def state(changes=(100, 80, 60, 40), u1=True, retries=2, errors=1):
    heads = {
        f"T{i}": {"swaps": n, "swap_retries": retries, "swap_errors": errors}
        for i, n in enumerate(changes)
    }
    return {"machine": {"model": machines.U1_ID if u1 else "klipper"}, "toolheads": heads}


def job(hours, heads, status="completed", known=None):
    out = {"print_duration_hours": hours, "toolheads_used": list(heads), "status": status}
    if known is not None:
        out["toolheads_known"] = known
    return out


def task_of(report, head, task_id):
    row = next(h for h in report["heads"] if h["head"] == head)
    return next(t for t in row["tasks"] if t["id"] == task_id)


class Reading(unittest.TestCase):
    def test_the_printers_own_figures_are_read_and_a_figure_it_does_not_give_stays_empty(self):
        out = head_wear.counters(
            {
                "toolheads": {
                    "T0": {"swaps": 12, "swap_retries": 0, "swap_errors": None},
                    "T1": {"swaps": -3, "swap_retries": True, "swap_errors": 2.5},
                    "T2": {},
                }
            }
        )
        self.assertEqual(out["T0"], {"tool_changes": 12, "retries": 0, "errors": None})
        self.assertEqual(out["T1"], {"tool_changes": None, "retries": None, "errors": 2})
        self.assertEqual(out["T2"], {"tool_changes": None, "retries": None, "errors": None})
        self.assertEqual(head_wear.counters(None), {})
        self.assertEqual(head_wear.counters({"toolheads": "nonsense"}), {})

    def test_hours_go_to_every_head_a_print_used_and_failed_prints_count(self):
        per, apart = head_wear.hours_by_head([
            job(2.0, ["T0", "T1"]),
            job(1.5, ["T1"], status="error"),
            job(0.5, ["T3"], status="cancelled")
        ])
        self.assertEqual(per["T0"], {"hours": 2.0, "prints": 1})
        self.assertEqual(per["T1"], {"hours": 3.5, "prints": 2})
        self.assertEqual(per["T3"], {"hours": 0.5, "prints": 1})
        self.assertNotIn("T2", per)
        self.assertEqual(apart, {"hours": 0.0, "prints": 0})

    def test_a_print_whose_file_names_no_heads_is_counted_apart_and_never_given_to_a_head(self):
        per, apart = head_wear.hours_by_head(
            [job(4.0, ["T0"], known=False), job(1.0, ["T0"], known=True), job(2.0, ["T2"])]
        )
        self.assertEqual(per["T0"], {"hours": 1.0, "prints": 1})
        self.assertEqual(per["T2"], {"hours": 2.0, "prints": 1})
        self.assertEqual(apart, {"hours": 4.0, "prints": 1})

    def test_odd_history_rows_are_skipped_without_an_error(self):
        per, apart = head_wear.hours_by_head([
            None, "x", {"toolheads_used": ["T0"]},
            {"print_duration_hours": -2, "toolheads_used": ["T1"]}
        ])
        self.assertEqual(per["T0"], {"hours": 0.0, "prints": 1})
        self.assertEqual(per["T1"], {"hours": 0.0, "prints": 1})
        self.assertEqual(apart["prints"], 0)


class Care(unittest.TestCase):
    def setUp(self):
        head_wear.reset()
        self.addCleanup(head_wear.reset)
        self.addCleanup(logbook.reset) if hasattr(logbook, "reset") else None

    def report(self, st=None, history=(), today=TODAY, said=False, demo=True):
        return head_wear.status("u1-test",
                                demo,
                                state=st or state(),
                                history=list(history),
                                today=today,
                                said=None if said is False else said)

    def done(self, head, task, on=None, st=None, history=(), today=TODAY, demo=True):
        return head_wear.mark_done("u1-test",
                                   demo,
                                   head,
                                   task,
                                   on=on,
                                   state=st or state(),
                                   history=list(history),
                                   today=today,
                                   now=1_700_000_000)

    def test_a_head_with_no_care_recorded_says_so_and_no_date_is_made_up(self):
        out = self.report()
        self.assertTrue(out["u1"])
        task = task_of(out, "T0", "pogo")
        self.assertEqual((task["status"], task["done_on"], task["days_since"], task["percent"]),
                         ("unrecorded", None, None, None))
        self.assertIn("No care is recorded", task["reason"])
        self.assertEqual(out["worst"], "unrecorded")
        self.assertEqual([h["head"] for h in out["heads"]], ["T0", "T1", "T2", "T3"])

    def test_the_pogo_pins_follow_four_to_six_months_of_thirty_days(self):
        for days, want in ((0, "ok"), (119, "ok"), (120, "due_soon"), (179, "due_soon"),
                           (180, "overdue"), (400, "overdue")):
            head_wear.reset()
            self.done("T0", "pogo", on=ago(days))
            self.assertEqual(task_of(self.report(), "T0", "pogo")["status"], want, days)

    def test_the_steel_pins_and_balls_follow_a_quarter(self):
        for days, want in ((0, "ok"), (71, "ok"), (72, "due_soon"), (89, "due_soon"), (90,
                                                                                       "overdue")):
            head_wear.reset()
            self.done("T2", "steel", on=ago(days))
            self.assertEqual(task_of(self.report(), "T2", "steel")["status"], want, days)

    def test_the_card_says_where_the_interval_comes_from(self):
        out = self.report()
        task = task_of(out, "T0", "steel")
        self.assertIn("quarterly", task["published"])
        self.assertTrue(out["guide"].startswith("https://wiki.snapmaker.com/"))
        self.assertTrue(out["video"].startswith("https://www.youtube.com/watch?v="))
        done = self.done("T0", "pogo", on=ago(130))
        self.assertEqual(done["done_on"], ago(130))
        self.assertIn("Snapmaker's guide asks for cleaning every 4 to 6 months",
                      task_of(self.report(), "T0", "pogo")["reason"])

    def test_recording_one_head_changes_only_that_head_and_that_task(self):
        self.done("T1", "pogo")
        out = self.report()
        self.assertEqual(task_of(out, "T1", "pogo")["status"], "ok")
        self.assertEqual(task_of(out, "T1", "steel")["status"], "unrecorded")
        self.assertEqual(task_of(out, "T0", "pogo")["status"], "unrecorded")

    def test_tool_changes_and_hours_since_are_counted_from_when_you_recorded_it(self):
        history = [job(3.0, ["T0"])]
        self.done("T0", "steel", st=state((100, 0, 0, 0)), history=history)
        later = self.report(st=state((137, 0, 0, 0)), history=history + [job(2.5, ["T0", "T1"])])
        task = task_of(later, "T0", "steel")
        self.assertEqual((task["tool_changes_since"], task["hours_since"]), (37, 2.5))
        self.assertIn("37 tool changes since you recorded it", task["reason"])
        # nothing recorded for T1
        self.assertEqual(task_of(later, "T1", "steel")["tool_changes_since"], None)

    def test_the_words_fit_the_numbers_today_one_day_one_change(self):
        self.done("T0", "steel", on=ago(0), st=state((10, 0, 0, 0)))
        self.assertTrue(
            task_of(self.report(st=state((10, 0, 0, 0))), "T0",
                    "steel")["reason"].startswith("Done today; "))
        self.assertIn("0 tool changes since you recorded it",
                      task_of(self.report(st=state((10, 0, 0, 0))), "T0", "steel")["reason"])
        head_wear.reset()
        self.done("T0", "steel", on=ago(1), st=state((10, 0, 0, 0)))
        reason = task_of(self.report(st=state((11, 0, 0, 0))), "T0", "steel")["reason"]
        self.assertTrue(reason.startswith(f"1 day since {ago(1)}; "))
        self.assertIn("1 tool change since you recorded it", reason)
        self.assertNotIn("1 tool changes", reason)

    def test_a_past_day_sets_the_calendar_but_the_counting_starts_when_you_recorded_it(self):
        self.done("T0", "steel", on=ago(60), st=state((100, 0, 0, 0)))
        task = task_of(self.report(st=state((110, 0, 0, 0))), "T0", "steel")
        self.assertEqual((task["days_since"], task["tool_changes_since"]), (60, 10))

    def test_a_counter_that_went_back_is_said_and_not_counted(self):
        self.done("T0", "steel", st=state((500, 0, 0, 0)))
        task = task_of(self.report(st=state((20, 0, 0, 0))), "T0", "steel")
        self.assertIsNone(task["tool_changes_since"])
        self.assertIn("was reset", task["reason"])

    def test_the_day_must_be_a_real_day_not_in_the_future_and_not_ancient(self):
        for bad, words in (("2026-12-11", "future"), ("next week", "year-month-day"),
                           ("12/10/2026", "year-month-day"), ("2019-12-31", "too far back"),
                           ("2026-13-01", "year-month-day")):
            with self.assertRaisesRegex(ValueError, words):
                self.done("T0", "pogo", on=bad)
        self.assertEqual(self.report()["heads"][0]["tasks"][0]["status"], "unrecorded")

    def test_an_unknown_task_head_or_a_printer_that_is_not_a_u1_is_refused_in_words(self):
        with self.assertRaisesRegex(ValueError, "Unknown care task"):
            self.done("T0", "nozzle")
        with self.assertRaisesRegex(ValueError, "does not report a head called T9"):
            self.done("T9", "pogo")
        with self.assertRaisesRegex(ValueError, "for the U1"):
            self.done("T0", "pogo", st=state(u1=False))

    def test_a_printer_that_is_not_a_u1_shows_its_counters_and_no_care(self):
        out = self.report(st=state((7,), u1=False))
        self.assertFalse(out["u1"])
        self.assertEqual((out["heads"][0]["tool_changes"], out["heads"][0]["tasks"], out["worst"],
                          out["printer_said"]), (7, [], None, None))

    def test_there_is_no_limit_unless_you_set_one_and_then_it_counts_tool_changes_since(self):
        self.assertIsNone(self.report()["limit"])
        self.done("T0", "pogo", st=state((100, 0, 0, 0)))
        for now, want in ((100 + 79, "ok"), (100 + 80, "due_soon"), (100 + 99, "due_soon"),
                          (100 + 100, "overdue")):
            head_wear.set_limit("u1-test", True, 100)
            out = self.report(st=state((now, 0, 0, 0)))
            task = task_of(out, "T0", "pogo")
            self.assertEqual(task["status"], want, now)
            self.assertEqual(out["limit"], 100)
        self.assertIn("your limit is 100", task["reason"])
        head_wear.set_limit("u1-test", True, None)
        self.assertEqual(
            task_of(self.report(st=state((900, 0, 0, 0))), "T0", "pogo")["status"], "ok")

    def test_the_limit_must_be_a_whole_number_in_range(self):
        for bad in (-5, 1.5, "ten", True, 10 ** 9, [1]):
            with self.assertRaisesRegex(ValueError, "whole number"):
                head_wear.set_limit("u1-test", True, bad)
        self.assertEqual(head_wear.set_limit("u1-test", True, 250), {"limit": 250})
        self.assertEqual(head_wear.set_limit("u1-test", True, ""), {"limit": None})
        self.assertEqual(head_wear.set_limit("u1-test", True, 0), {"limit": None})

    def test_demo_and_real_records_never_mix_and_printers_keep_their_own(self):
        self.done("T0", "pogo", demo=True)
        self.assertEqual(task_of(self.report(demo=False), "T0", "pogo")["status"], "unrecorded")
        head_wear.mark_done("u1-other", True, "T0", "pogo", state=state(), history=[], today=TODAY)
        head_wear.forget_printer("u1-other")
        self.assertEqual(task_of(self.report(demo=True), "T0", "pogo")["status"], "ok")
        head_wear.forget_printer("u1-test")
        self.assertEqual(task_of(self.report(demo=True), "T0", "pogo")["status"], "unrecorded")

    def test_a_damaged_file_reads_as_nothing_recorded(self):
        self.done("T0", "pogo")
        with open(head_wear._path("u1-test"), "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(task_of(self.report(), "T0", "pogo")["status"], "unrecorded")
        with open(head_wear._path("u1-test"), "w", encoding="utf-8") as f:
            json.dump({"demo": {"heads": "x", "limit": "y", "log": 3}}, f)
        out = self.report()
        self.assertEqual((out["limit"], out["log"]), (None, []))

    def test_the_log_keeps_what_was_recorded_newest_first_and_is_capped(self):
        for i in range(head_wear.MAX_LOG + 5):
            self.done("T0" if i % 2 else "T1", "pogo", st=state((i, i, i, i)))
        section = head_wear._load("u1-test", True)
        self.assertEqual(len(section["log"]), head_wear.MAX_LOG)
        out = self.report()
        self.assertEqual(len(out["log"]), 20)
        self.assertEqual(out["log"][0]["counters"]["tool_changes"], head_wear.MAX_LOG + 4)
        self.assertEqual(out["log"][0]["task_name"], "Clean the pogo pins")

    def test_the_printers_own_maintenance_message_shows_until_care_was_recorded_after_it(self):
        said = {
            "at": "2026-12-01T10:00:00", "code": "0001-0523-0000-0037",
            "title": "Toolhead Maintenance"
        }
        self.assertEqual(self.report(said=said)["printer_said"], said)
        for head in ("T0", "T1", "T2", "T3"):
            for task in ("pogo", "steel"):
                head_wear.mark_done("u1-test",
                                    True,
                                    head,
                                    task,
                                    state=state(),
                                    history=[],
                                    today=TODAY,
                                    now=1_764_800_000)
        # 1_764_800_000 is 3 December 2025: before the message, so the message still stands
        self.assertEqual(self.report(said=said)["printer_said"], said)
        late = {"at": "2025-01-01T10:00:00", "code": said["code"], "title": said["title"]}
        self.assertIsNone(self.report(said=late)["printer_said"])

    def test_the_message_is_read_from_the_logbook_by_its_module_and_issue(self):
        logbook.add("Printer error",
                    printer_id="u1-test",
                    demo=True,
                    auto=True,
                    at="2026-12-02T09:30:00",
                    incident={"code": "0001-0523-0000-0037", "title": "Toolhead Maintenance"})
        logbook.add("Something else",
                    printer_id="u1-test",
                    demo=True,
                    auto=True,
                    at="2026-12-05T09:30:00",
                    incident={"code": "0002-0523-0000-0010", "title": "Other"})
        self.addCleanup(lambda: logbook.forget("u1-test") if hasattr(logbook, "forget") else None)
        got = head_wear._printer_said("u1-test", True)
        self.assertEqual((got["at"], got["code"]), ("2026-12-02T09:30:00", "0001-0523-0000-0037"))
        # Snapmaker's own sentence, from the error table
        self.assertIn("Clean the Pogopins on both sides", got["words"])
        self.assertIsNone(head_wear._printer_said("u1-test", False))


class OverHttp(APITestCase):
    PID = "u1-garage"

    def setUp(self):
        super().setUp()
        mock_moonraker.reset_all()
        head_wear.reset()
        modules.reset_state()
        self.addCleanup(head_wear.reset)
        self.addCleanup(modules.reset_state)

    def test_with_no_printer_and_no_demo_the_routes_give_no_figures(self):
        self.assertEqual(self.get("/api/printer/heads"), (200, {"connected": False, "demo": False}))
        for path, body in (("/api/printer/heads/done", {"head": "T0", "task": "pogo"}),
                           ("/api/printer/heads/limit", {"limit": 5})):
            self.assertEqual(self.post(path, body), (409, {"connected": False, "demo": False}),
                             path)

    def test_the_practice_printer_shows_its_heads_and_a_record_changes_only_what_was_recorded(self):
        q = "?demo=1&printer=" + self.PID
        status, body = self.get("/api/printer/heads" + q)
        self.assertEqual((status, body["demo"], body["u1"], body["worst"]),
                         (200, True, True, "unrecorded"))
        self.assertEqual([h["head"] for h in body["heads"]], ["T0", "T1", "T2", "T3"])
        self.assertTrue(all(h["tool_changes"] is not None for h in body["heads"]))
        status, body = self.post("/api/printer/heads/done" + q,
                                 {"head": "T2", "task": "steel", "on": "2020-06-01"})
        self.assertEqual(status, 200, body)
        self.assertEqual(task_of(body, "T2", "steel")["status"], "overdue")
        self.assertEqual(task_of(body, "T2", "pogo")["status"], "unrecorded")
        self.assertEqual(body["worst"], "overdue")
        status, body = self.get("/api/printer/heads" + q)
        self.assertEqual(task_of(body, "T2", "steel")["done_on"], "2020-06-01")

    def test_a_wrong_record_is_refused_in_words(self):
        q = "?demo=1&printer=" + self.PID
        for body, words in (({"head": "T9", "task": "pogo"}, "does not report a head"),
                            ({"head": "T0", "task": "x"}, "Unknown care task"),
                            ({"head": "T0", "task": "pogo", "on": "2999-01-01"}, "future")):
            status, answer = self.post("/api/printer/heads/done" + q, body)
            self.assertEqual(status, 400, body)
            self.assertIn(words, answer["error"])

    def test_the_limit_is_set_shown_and_cleared(self):
        q = "?demo=1&printer=" + self.PID
        self.assertEqual(self.post("/api/printer/heads/limit" + q, {"limit": 300}),
                         (200, {"limit": 300}))
        self.assertEqual(self.get("/api/printer/heads" + q)[1]["limit"], 300)
        self.assertEqual(self.post("/api/printer/heads/limit" + q, {"limit": None}),
                         (200, {"limit": None}))
        status, answer = self.post("/api/printer/heads/limit" + q, {"limit": "many"})
        self.assertEqual(status, 400)
        self.assertIn("whole number", answer["error"])

    def test_the_fleet_ranking_needs_a_printer_or_demo_and_follows_the_module_switch(self):
        self.assertEqual(self.get("/api/fleet/heads"), (200, {"connected": False, "demo": False}))
        status, body = self.get("/api/fleet/heads?demo=1")
        self.assertEqual(status, 200)
        self.assertEqual((body["demo"], body["printers"], len(body["rows"])), (True, 3, 12))
        modules.set_enabled("maintenance", False)
        self.assertEqual(self.get("/api/fleet/heads?demo=1")[0], 403)

    def test_the_module_switch_is_enforced(self):
        modules.set_enabled("maintenance", False)
        q = "?demo=1&printer=" + self.PID
        self.assertEqual(self.get("/api/printer/heads" + q)[0], 403)
        for path in ("/api/printer/heads/done", "/api/printer/heads/limit"):
            self.assertEqual(
                self.post(path + q, {"head": "T0", "task": "pogo", "limit": 5})[0], 403, path)


class AcrossPrinters(unittest.TestCase):
    """The ranking of every printer's heads (the Farm desk card)."""

    def setUp(self):
        mock_moonraker.reset_all()
        head_wear.reset()
        self.addCleanup(head_wear.reset)

    def test_heads_are_ranked_by_the_printers_own_tool_change_count_and_carry_their_care(self):
        out = head_wear.across(["u1-workshop", "u1-studio", "u1-garage"])
        self.assertEqual((out["printers"], len(out["rows"])), (3, 12))
        counts = [r["tool_changes"] for r in out["rows"]]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertTrue(
            all(r["care"] == "unrecorded" and r["last_care"] is None for r in out["rows"]))
        self.assertEqual(out["worst"], "unrecorded")
        head_wear.mark_done("u1-garage", True, "T1", "steel", on=ago(95), today=TODAY)
        row = next(r for r in head_wear.across(["u1-garage"])["rows"] if r["head"] == "T1")
        self.assertEqual((row["care"], row["last_care"]), ("overdue", ago(95)))
        self.assertEqual(head_wear.across(["u1-garage"])["worst"], "overdue")

    def test_a_printer_that_cannot_be_read_is_left_out_and_the_others_still_answer(self):
        out = head_wear.across(["no-such-printer", "u1-garage"])
        self.assertEqual((out["printers"], len(out["rows"])), (1, 4))
        self.assertEqual(head_wear.across([]), {"rows": [], "printers": 0, "worst": None})

    def test_a_head_with_no_count_comes_last_and_a_printer_that_is_not_a_u1_has_no_care(self):
        rows = [{"tool_changes": None, "name": "A", "head": "T0"},
                {"tool_changes": 5, "name": "B", "head": "T0"}]
        rows.sort(key=lambda r:
                  (r["tool_changes"] is None, -(r["tool_changes"] or 0), str(r["name"]), r["head"]))
        self.assertEqual([r["name"] for r in rows], ["B", "A"])


class WhichHeadsAFileNames(unittest.TestCase):
    """The rule that decides whether a print's hours may be given to a head."""

    def test_a_list_of_tools_or_a_weight_for_each_slot_names_the_heads(self):
        for meta in ({"referenced_tools": [0, 2]}, {"referenced_tools": [3.0]},
                     {"filament_weight": [0.0, 5.0, 0.0, 3.0]}, {"filament_weights": [1.5, 2.5]}):
            self.assertTrue(mc.heads_named(meta), meta)

    def test_one_type_one_colour_or_nothing_names_no_head(self):
        for meta in ({}, None, "x", {"filament_type": "PLA"}, {"filament_colour": "#FF0000"}, {
                "referenced_tools": []
        }, {"referenced_tools": ["T0", None,
                                 True]}, {"referenced_tools": [40]}, {"filament_weight": [6.0]},
                     {"filament_weight": [0.0, 0.0]}, {"filament_weight": "6.0;0.0"},
                     {"referenced_tools": [], "filament_weight": [1.0, 2.0]}):
            self.assertFalse(mc.heads_named(meta), meta)

    def test_the_guess_the_load_hint_makes_is_still_made_there_but_is_not_called_known(self):
        meta = {"filament_type": "PLA", "filament_weight_total": 6.0}
        self.assertEqual([r["toolhead"] for r in mc.filament_from_metadata(meta)], ["T0"])
        row = mc.translate_history_job(history_job(1, meta=meta))
        self.assertEqual((row["toolheads_used"], row["toolheads_known"]), (["T0"], False))

    def test_a_file_that_names_its_heads_is_known(self):
        row = mc.translate_history_job(
            history_job(1,
                        meta={"filament_type": "PLA;PLA;PETG", "filament_weight": [4.2, 0.0, 1.1]}))
        self.assertEqual((row["toolheads_used"], row["toolheads_known"]), (["T0", "T2"], True))
        row = mc.translate_history_job(
            history_job(2, meta={"filament_type": "PLA", "referenced_tools": [1]}))
        self.assertEqual((row["toolheads_used"], row["toolheads_known"]), (["T1"], True))

    def test_the_running_job_carries_the_same_answer(self):
        self.assertTrue(
            mc.job_from_metadata("a.gcode", {"referenced_tools": [2]})["toolheads_named"])
        self.assertFalse(
            mc.job_from_metadata("a.gcode", {"filament_type": "PLA"})["toolheads_named"])


class OnARealPrinter(RealPrinterAPI):
    """The stand-in printer reports per-head counters and a history in which only some files name their heads."""

    def prepare_fake(self):
        hist = self.fake.history
        week = time.time() - 86400 * 7
        hist[0] = history_job(1,
                              start=week,
                              duration=7200.0,
                              meta={"filament_type": "PLA;PLA", "referenced_tools": [0, 2]})
        hist[1] = history_job(
            2,
            start=week,
            duration=3600.0,
            meta={"filament_type": "PLA;PLA;PLA;PLA", "filament_weight": [0.0, 5.0, 0.0, 3.0]})
        hist[2] = history_job(
            3, start=week, duration=3600.0, meta={"filament_type": "PLA", "referenced_tools": []}
        )

    def heads(self):
        status, body = self.request("/api/printer/heads?printer=" + self.pid)
        self.assertEqual(status, 200, body)
        return body, {h["head"]: h for h in body["heads"]}

    def test_the_counters_come_from_the_printer_and_hours_go_only_to_the_heads_a_file_names(self):
        body, heads = self.heads()
        self.assertEqual(sorted(heads), ["T0", "T1", "T2", "T3"])
        self.assertEqual([heads[h]["tool_changes"] for h in sorted(heads)], [120, 121, 122, 123])
        self.assertEqual([heads[h]["retries"] for h in sorted(heads)], [0, 1, 0, 1])
        self.assertEqual({h: (r["hours"], r["prints"]) for h, r in heads.items()},
                         {"T0": (1.8, 1), "T1": (0.9, 1), "T2": (1.8, 1), "T3": (0.9, 1)})
        # the third file names no head; so do the seven default ones
        self.assertEqual(body["other_prints"], 8)
        self.assertEqual(body["other_hours"], 7.2)

    def test_a_record_on_a_real_printer_is_kept_apart_from_the_practice_ones(self):
        body, _ = self.heads()
        if not body.get("u1"):
            self.skipTest(
                "the stand-in does not describe itself as a U1, so the care jobs do not apply to it"
            )
        status, body = self.request("/api/printer/heads/done?printer=" + self.pid,
                                    {"head": "T1", "task": "pogo"})
        self.assertEqual(status, 200, body)
        self.assertFalse(body["demo"])
        self.assertEqual(task_of(body, "T1", "pogo")["status"], "ok")
        self.assertEqual(task_of(body, "T1", "pogo")["tool_changes_since"], 0)
        self.assertEqual(task_of(body, "T1", "pogo")["hours_since"], 0)


if __name__ == "__main__":
    unittest.main()

"""
What a printer's Moonraker announces: `printer_announcements.py` turns each notification into words, `moonraker_announce.py` keeps them in
the printer's list of messages and queues a notice for the two an owner acts on. The first class feeds the parsers what Moonraker's documentation shows
and what a hostile or broken printer might send; the later ones run a real client against `tests/fake_moonraker.py`, over HTTP and the live feed.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, HERE)

import mock_moonraker   # noqa: E402
import printer_announcements as pa   # noqa: E402
from test_moonraker_client import DOC_UPDATE_STATUS, WireTest, wait_for   # noqa: E402
from test_real_printer import RealPrinterAPI   # noqa: E402


class TestWords(unittest.TestCase):
    def test_a_link_in_markdown_keeps_its_words_and_loses_its_address(self):
        self.assertEqual(pa.plain("See [the guide](https://example.com/x) now"),
                         "See the guide now")

    def test_control_characters_and_runs_of_space_go_and_long_text_is_cut(self):
        self.assertEqual(pa.plain("a\x00b\x1b[31m\n\n  c\x7f"), "a b [31m c")
        long = pa.plain("x" * 1000)
        self.assertEqual(len(long), pa.MAX_TEXT)
        self.assertTrue(long.endswith("…"))

    def test_only_a_plain_https_address_is_offered(self):
        self.assertEqual(pa.https_link("https://github.com/Arksine/moonlight/issues/3"),
                         "https://github.com/Arksine/moonlight/issues/3")
        for bad in ("http://example.com", "javascript:alert(1)", "https://a b",
                    'https://x"onmouseover="y', "", None, 5, "//evil.example"):
            self.assertIsNone(pa.https_link(bad), bad)


class TestUpdatesWaiting(unittest.TestCase):
    def test_the_documented_example_has_one_waiting(self):
        found = pa.updates_available(DOC_UPDATE_STATUS)
        self.assertEqual([f["name"] for f in found], ["mainsail", "system packages"])
        self.assertEqual(found[0]["how"], "v2.1.1 to v2.2.0")
        self.assertEqual(found[1]["how"], "4 waiting")

    def test_nothing_waiting_is_an_empty_list_and_not_a_missing_one(self):
        status = {
            "version_info": {
                "moonraker": {"name": "moonraker", "version": "v1", "remote_version": "v1"}
            }
        }
        self.assertEqual(pa.updates_available(status), [])

    def test_a_git_repository_counts_only_by_its_commits_whatever_its_version_strings_say(self):
        behind = {
            "name": "klipper", "version": "v1-5", "remote_version": "v1-5",
            "commits_behind": [{"sha": "a"}, {"sha": "b"}]
        }
        level = {
            "name": "moonraker", "version": "v1-5", "remote_version": "v1-9", "commits_behind": []
        }
        found = pa.updates_available({"version_info": {"klipper": behind, "moonraker": level}})
        self.assertEqual(found, [{"name": "klipper", "how": "2 new changes"}])
        one = dict(behind, commits_behind=[{"sha": "a"}])
        self.assertEqual(
            pa.updates_available({"version_info": {"k": one}})[0]["how"], "1 new change")

    def test_an_unknown_version_or_an_invalid_entry_is_never_called_an_update(self):
        info = {
            "a": {"name": "a", "version": "?", "remote_version": "v2"},
            "b": {"name": "b", "version": "v1", "remote_version": "?"},
            "c": {"name": "c", "version": "v1", "remote_version": "v2", "is_valid": False},
            "d": {"name": "d", "version": "v1", "remote_version": "v2", "corrupt": True},
            "e": 5,
            "f": None,
        }
        self.assertEqual(pa.updates_available({"version_info": info}), [])

    def test_a_status_without_version_info_says_nothing(self):
        for bad in (None, {}, {"version_info": []}, {"version_info": "x"}, "text", 4):
            self.assertIsNone(pa.updates_available(bad), bad)

    def test_a_name_from_the_printer_is_cleaned_and_cut(self):
        status = {
            "version_info": {
                "x": {"name": "evil\x00name" + "y" * 200, "version": "1", "remote_version": "2"}
            }
        }
        name = pa.updates_available(status)[0]["name"]
        self.assertNotIn("\x00", name)
        self.assertLessEqual(len(name), 60)

    def test_the_sentence_says_who_installs_it(self):
        text = pa.update_words(pa.updates_available(DOC_UPDATE_STATUS))
        self.assertIn("mainsail (v2.1.1 to v2.2.0)", text)
        self.assertIn("Deja Vu1 does not install them", text)


class TestProgressThrottlingAnnouncementsAndPower(unittest.TestCase):
    def test_an_update_running_and_ending(self):
        run = pa.update_progress([{
            "application": "klipper", "proc_id": 446461, "message": "Pulling new commits",
            "complete": False
        }])
        self.assertEqual(run, {
            "key": "klipper:446461", "complete": False,
            "text": "Updating klipper: Pulling new commits"
        })
        end = pa.update_progress([{
            "application": "klipper", "proc_id": 446461, "message": "Update finished",
            "complete": True
        }])
        self.assertTrue(end["complete"])
        self.assertTrue(end["text"].startswith("Update of klipper ended."))
        for bad in (None, [], [3], [{"application": "x"}], [{"message": "y"}], "z"):
            self.assertIsNone(pa.update_progress(bad), bad)

    def test_throttling_now_is_told_apart_from_throttling_since_start_up(self):
        now = pa.throttle([{"bits": 5, "flags": ["Under-Voltage Detected", "Currently Throttled"]}])
        self.assertEqual(now["now"], ["Under-Voltage Detected", "Currently Throttled"])
        self.assertFalse(now["cleared"])
        self.assertIn("reports: Under-Voltage Detected, Currently Throttled", now["text"])
        earlier = pa.throttle(
            [{"bits": 0x50000, "flags": ["Previously Under-Volted", "Previously Throttled"]}]
        )
        self.assertEqual(earlier["now"], [])
        self.assertIn("reported earlier since it started", earlier["text"])

    def test_no_flags_and_no_bits_is_a_state_that_ended(self):
        self.assertTrue(pa.throttle([{"bits": 0, "flags": []}])["cleared"])
        self.assertFalse(pa.throttle([{"bits": 4, "flags": []}])["cleared"])
        for bad in (None, [], [{"bits": 1}], [{"flags": "x"}], "y"):
            self.assertIsNone(pa.throttle(bad), bad)

    def test_announcements_skip_the_dismissed_keep_priority_and_offer_only_safe_links(self):
        entries = [{
            "entry_id": "a/1", "title": "Test one",
            "description": "A [link](https://x.example) inside", "priority": "high",
            "url": "https://github.com/a/b/issues/1", "dismissed": False
        }, {
            "entry_id": "a/2", "title": "Gone", "description": "", "priority": "normal",
            "url": "https://x.example", "dismissed": True
        }, {
            "entry_id": "a/3", "title": "Odd", "description": "d", "priority": "urgent",
            "url": "javascript:alert(1)"
        }, {"title": "No id"}, {"entry_id": "a/5"}, 7, ]
        rows = pa.announcements([{"entries": entries}])
        self.assertEqual([r["key"] for r in rows], ["a/1", "a/3"])
        self.assertEqual(rows[0]["text"], "Test one: A link inside")
        self.assertEqual((rows[0]["priority"], rows[0]["link"]),
                         ("high", "https://github.com/a/b/issues/1"))
        self.assertEqual((rows[1]["priority"], rows[1]["link"]), ("normal", None))
        for bad in (None, [], [{}], [{"entries": "x"}], "y"):
            self.assertEqual(pa.announcements(bad), [], bad)

    def test_a_long_feed_cannot_fill_the_list(self):
        entries = [{"entry_id": f"e/{i}", "title": f"T{i}"} for i in range(40)]
        self.assertEqual(len(pa.announcements([{"entries": entries}])), pa.MAX_ANNOUNCEMENTS)

    def test_dismissed_names_the_entry(self):
        self.assertEqual(pa.dismissed([{"entry_id": "a/1"}]), "a/1")
        self.assertIsNone(pa.dismissed([{}]))
        self.assertIsNone(pa.dismissed(None))

    def test_a_power_device_in_a_state_the_documentation_lists(self):
        self.assertEqual(
            pa.power([{"device": "printer_plug", "status": "off", "type": "gpio"}]),
            {"key": "printer_plug", "state": "off", "text": "Power device printer_plug is off."},
        )
        self.assertEqual(
            pa.power([{"device": "lamp", "status": "error"}])["text"],
            "Power device lamp reported an error.")
        for bad in (None, [], [{"device": "x", "status": "melting"}], [{"status": "on"}],
                    [{"device": "", "status": "on"}], "z"):
            self.assertIsNone(pa.power(bad), bad)


def said(printer, kind):
    return [m for m in printer.recent_messages() if m["kind"] == kind]


class TestFromAStandInPrinter(WireTest):
    fake_kwargs = {"update_manager": DOC_UPDATE_STATUS}

    def test_updates_waiting_are_read_when_the_link_comes_up_and_noticed_once(self):
        self.wait_connected()
        self.assertTrue(wait_for(lambda: said(self.printer, "update_available")))
        row = said(self.printer, "update_available")[0]
        self.assertIn("mainsail (v2.1.1 to v2.2.0)", row["detail"])
        notices = self.printer.take_notices()
        self.assertEqual([n["kind"] for n in notices], ["update_available"])
        self.assertEqual(self.printer.take_notices(), [])
        # The same list pushed again after a refresh, or after the link came back, is not announced a second time.
        self.fake.notify("notify_update_refreshed", [DOC_UPDATE_STATUS])
        self.fake.drop_websockets()
        self.assertTrue(
            wait_for(
                lambda: self.printer.snapshot().get("connected") or self.printer.is_connected(),
                8.0))
        self.assertEqual(self.printer.take_notices(), [])
        self.assertEqual(len(said(self.printer, "update_available")), 1)

    def test_a_refresh_that_finds_nothing_takes_the_line_away_and_a_new_update_is_announced_again(
            self):
        self.wait_connected()
        self.assertTrue(wait_for(lambda: said(self.printer, "update_available")))
        self.printer.take_notices()
        self.fake.notify("notify_update_refreshed", [{
            "version_info": {
                "mainsail": {"name": "mainsail", "version": "v2.2.0", "remote_version": "v2.2.0"}
            }
        }])
        self.assertTrue(wait_for(lambda: not said(self.printer, "update_available")))
        newer = {
            "version_info": {
                "mainsail": {"name": "mainsail", "version": "v2.2.0", "remote_version": "v2.3.0"}
            }
        }
        self.fake.notify("notify_update_refreshed", [newer])
        self.assertTrue(wait_for(lambda: said(self.printer, "update_available")))
        self.assertEqual([n["kind"] for n in self.printer.take_notices()], ["update_available"])

    def test_an_update_in_progress_keeps_one_line_that_ends_with_its_last_words(self):
        self.wait_connected()
        for message, complete in (("Pulling", False), ("Building", False), ("Update finished",
                                                                            True)):
            self.fake.notify("notify_update_response", [{
                "application": "klipper", "proc_id": 7, "message": message, "complete": complete
            }])
        self.assertTrue(
            wait_for(lambda: said(self.printer, "update") and said(self.printer, "update")[0][
                "detail"].startswith("Update of klipper ended")))
        self.assertEqual(len(said(self.printer, "update")), 1)
        # The progress of an update is for the list only: nobody needs a pop-up for each line of it.
        self.assertEqual([n for n in self.printer.take_notices() if n["kind"] == "update"], [])

    def test_the_processor_throttled_is_kept_and_noticed_and_taken_away_when_it_ends(self):
        self.wait_connected()
        self.printer.take_notices()
        self.fake.notify("notify_cpu_throttled",
                         [{"bits": 5, "flags": ["Under-Voltage Detected", "Currently Throttled"]}])
        self.assertTrue(wait_for(lambda: said(self.printer, "throttled")))
        self.assertIn("Under-Voltage Detected", said(self.printer, "throttled")[0]["detail"])
        self.assertEqual(
            [n["kind"] for n in self.printer.take_notices() if n["kind"] == "throttled"],
            ["throttled"])
        self.fake.notify("notify_cpu_throttled",
                         [{"bits": 5, "flags": ["Under-Voltage Detected", "Currently Throttled"]}])
        self.fake.notify("notify_cpu_throttled", [{"bits": 0, "flags": []}])
        self.assertTrue(wait_for(lambda: not said(self.printer, "throttled")))
        self.assertEqual([n for n in self.printer.take_notices() if n["kind"] == "throttled"], [])

    def test_throttling_that_only_happened_earlier_is_kept_but_never_pops_up(self):
        self.wait_connected()
        self.printer.take_notices()
        self.fake.notify(
            "notify_cpu_throttled",
            [{"bits": 0x50000, "flags": ["Previously Under-Volted", "Previously Throttled"]}])
        self.assertTrue(wait_for(lambda: said(self.printer, "throttled")))
        self.assertEqual([n for n in self.printer.take_notices() if n["kind"] == "throttled"], [])

    def test_an_announcement_is_kept_with_its_link_and_taken_away_when_dismissed(self):
        self.wait_connected()
        entries = [{
            "entry_id": "m/1", "title": "Heads up", "description": "Read [this](https://x.example)",
            "priority": "high", "url": "https://github.com/a/b/issues/1", "dismissed": False
        }]
        self.fake.notify("notify_announcement_update", [{"entries": entries}])
        self.assertTrue(wait_for(lambda: said(self.printer, "announcement")))
        row = said(self.printer, "announcement")[0]
        self.assertEqual((row["detail"], row["priority"], row["link"]),
                         ("Heads up: Read this", "high", "https://github.com/a/b/issues/1"))
        self.fake.notify("notify_announcement_dismissed", [{"entry_id": "m/1"}])
        self.assertTrue(wait_for(lambda: not said(self.printer, "announcement")))

    def test_a_power_device_keeps_only_its_latest_state(self):
        self.wait_connected()
        self.fake.notify(
            "notify_power_changed",
            [{"device": "plug", "status": "on", "locked_while_printing": True, "type": "gpio"}])
        self.fake.notify(
            "notify_power_changed",
            [{"device": "plug", "status": "off", "locked_while_printing": True, "type": "gpio"}])
        self.assertTrue(
            wait_for(lambda: said(self.printer, "power") and said(self.printer, "power")[0][
                "detail"].endswith("is off.")))
        self.assertEqual(len(said(self.printer, "power")), 1)

    def test_nonsense_from_the_printer_changes_nothing_and_does_not_drop_the_link(self):
        self.wait_connected()
        before = len(list(self.printer.messages))
        for method in ("notify_update_refreshed", "notify_update_response", "notify_cpu_throttled",
                       "notify_announcement_update", "notify_announcement_dismissed",
                       "notify_power_changed"):
            for params in (None, [], [None], [[]], ["x"],
                           [{"entries": 5, "version_info": 7, "flags": {}}], 3):
                self.fake.notify(method, params)
        self.assertTrue(wait_for(lambda: self.printer.is_connected()))
        import time
        time.sleep(0.4)
        self.assertEqual(len(list(self.printer.messages)), before)
        self.assertTrue(self.printer.is_connected())

    def test_problems_are_not_pushed_out_by_a_long_announcement_feed(self):
        self.wait_connected()
        self.fake.raise_exception(2, 523, 0, 0, "Filament runout detected in Toolhead 1")
        self.assertTrue(wait_for(lambda: said(self.printer, "problem")))
        feed = [{"entry_id": f"f/{i}", "title": f"Item {i}"} for i in range(40)]
        for _ in range(5):
            self.fake.notify("notify_announcement_update", [{"entries": feed}])
        self.assertTrue(
            wait_for(lambda: len(said(self.printer, "announcement")) >= pa.MAX_ANNOUNCEMENTS))
        self.assertTrue(said(self.printer, "problem"))
        self.assertLessEqual(len(said(self.printer, "announcement")), pa.MAX_ANNOUNCEMENTS)


class TestWithoutAnUpdateManager(WireTest):
    def test_a_printer_with_no_update_manager_is_not_a_failed_connection_and_says_nothing(self):
        self.wait_connected()
        self.assertEqual(said(self.printer, "update_available"), [])
        self.assertEqual(self.printer.take_notices(), [])
        self.assertIsNone(self.printer.diagnostics()["last_error"])

    def test_watch_only_mode_still_reads_the_status(self):
        import watch_only
        self.assertTrue(watch_only.check_call.__name__)
        self.printer.stop()
        original = watch_only.is_on
        watch_only.is_on = lambda: True
        self.addCleanup(lambda: setattr(watch_only, "is_on", original))
        self.fake.update_manager = DOC_UPDATE_STATUS
        again = self.connect()
        self.wait_connected(again)
        self.assertTrue(wait_for(lambda: said(again, "update_available")))


class TestTheLiveFeed(unittest.TestCase):
    def test_a_notice_is_published_once_as_an_event_and_only_while_the_help_module_is_on(self):
        import live_feed
        import modules

        class Printer:
            real = True
            name = "Test U1"

            def __init__(self):
                self.out = [{"kind": "update_available", "text": "Updates are waiting"}]

            def take_notices(self):
                out, self.out = self.out, []
                return out

        stand_in = Printer()
        seen = []
        original = (mock_moonraker._get, live_feed.publish_event)
        mock_moonraker._get = lambda printer_id: stand_in
        live_feed.publish_event = lambda event: seen.append(event)
        self.addCleanup(lambda: (setattr(mock_moonraker, "_get", original[0]),
                                 setattr(live_feed, "publish_event", original[1])))
        live_feed._note_notices("u1-workshop")
        self.assertEqual(len(seen), 1)
        self.assertEqual((seen[0]["type"], seen[0]["kind"], seen[0]["text"]),
                         ("printer_notice", "update_available", "Updates are waiting"))
        live_feed._note_notices("u1-workshop")
        self.assertEqual(len(seen), 1)
        stand_in.out = [{"kind": "throttled", "text": "x"}]
        modules.set_enabled("error_help", False)
        self.addCleanup(lambda: modules.set_enabled("error_help", True))
        live_feed._note_notices("u1-workshop")
        self.assertEqual(len(seen), 1)
        self.assertEqual(stand_in.out, [])

    def test_a_practice_printer_announces_nothing(self):
        self.assertEqual(mock_moonraker.take_printer_notices("u1-workshop"), [])


class OverHttp(RealPrinterAPI):
    """The route the Care card reads, from a stand-in printer that has an update waiting and announces more."""

    def prepare_fake(self):
        self.fake.update_manager = DOC_UPDATE_STATUS

    def test_the_problems_route_carries_the_announcements_in_the_printers_list(self):
        import json
        import urllib.request
        self.assertTrue(
            wait_for(lambda: self.pid and said(mock_moonraker.real_printer(self.pid),
                                               "update_available")))
        self.fake.notify("notify_cpu_throttled", [{"bits": 5, "flags": ["Under-Voltage Detected"]}])
        self.fake.notify("notify_announcement_update", [{
            "entries": [{
                "entry_id": "m/1", "title": "Heads up", "url": "https://github.com/a/b/issues/1"
            }]
        }])
        self.assertTrue(
            wait_for(lambda: len(said(mock_moonraker.real_printer(self.pid), "announcement")) == 1))
        with urllib.request.urlopen(
                f"{self.base}/api/printer/problems?printer={self.pid}") as reply:
            body = json.loads(reply.read())
        kinds = [m["kind"] for m in body["messages"]]
        for kind in ("update_available", "throttled", "announcement"):
            self.assertIn(kind, kinds)
        link = [m for m in body["messages"] if m["kind"] == "announcement"][0]["link"]
        self.assertEqual(link, "https://github.com/a/b/issues/1")

    def test_a_notice_reaches_the_live_feed_once(self):
        import live_feed
        self.assertTrue(
            wait_for(lambda: said(mock_moonraker.real_printer(self.pid), "update_available")))
        seen = []
        original = live_feed.publish_event
        live_feed.publish_event = seen.append
        self.addCleanup(lambda: setattr(live_feed, "publish_event", original))
        live_feed._note_notices(self.pid)
        live_feed._note_notices(self.pid)
        self.assertEqual([(e["type"], e["kind"]) for e in seen],
                         [("printer_notice", "update_available")])
        self.assertEqual(seen[0]["printer"], self.pid)


class TestThePage(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(HERE, "..", "frontend", name), encoding="utf-8") as fh:
            return fh.read()

    def test_the_list_names_every_kind_the_printer_can_keep_and_offers_only_https_links(self):
        script = self.read("errorhelp.js")
        for kind in ("update_available", "update", "throttled", "announcement", "power"):
            self.assertIn(f"{kind}: '", script)
        self.assertIn("/^https:\\/\\//.test(m.link)", script)
        self.assertIn('rel="noopener noreferrer"', script)
        self.assertIn("esc(m.link)", script)

    def test_a_notice_becomes_a_message_and_refreshes_the_list(self):
        self.assertIn("event.type === 'printer_notice'", self.read("workshop-part5.js"))
        self.assertIn("e.detail.type === 'printer_notice'", self.read("errorhelp.js"))


if __name__ == "__main__":
    unittest.main()

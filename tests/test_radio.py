"""The radio: what is asked of the station directory, what is kept, and what is refused."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DEJAVU_DATA_DIR", tempfile.mkdtemp(prefix="dejavu-radio-"))

import radio  # noqa: E402

GOOD = {
    "name": "  Jazz\n FM ", "url": "http://a.example/x", "url_resolved": "https://a.example/jazz",
    "country": "Norway", "codec": "MP3", "bitrate": 128, "tags": "jazz,smooth,night,extra",
    "lastcheckok": 1, "hls": 0
}


class Search(unittest.TestCase):
    def test_a_station_is_cleaned_and_shown_once(self):
        with mock.patch.object(radio.outbound,
                               "send",
                               return_value={"ok": True, "body": [GOOD, GOOD]}) as sent:
            got = radio.search("Jazz", "Norway")["stations"]
        self.assertEqual(got, [{
            "name": "Jazz FM", "url": "https://a.example/jazz", "country": "Norway", "codec": "MP3",
            "kbps": 128, "tags": ["jazz", "smooth", "night"]
        }])
        self.assertIn("country=Norway", sent.call_args_list[0][0][0])
        self.assertIn("tag=jazz", sent.call_args_list[1][0][0])

    def test_stations_a_browser_cannot_play_are_left_out(self):
        rows = [
            dict(GOOD, hls=1),
            dict(GOOD, lastcheckok=0),
            dict(GOOD, name=" "),
            dict(GOOD, url_resolved="javascript:alert(1)"), "x", None
        ]
        with mock.patch.object(radio.outbound, "send", return_value={"ok": True, "body": rows}):
            self.assertEqual(radio.search("jazz")["stations"], [])

    def test_the_next_server_is_asked_when_one_is_down(self):
        answers = [{"ok": False, "error": "down"}, {"ok": True, "body": [GOOD]},
                   {"ok": True, "body": []}]
        with mock.patch.object(radio.outbound, "send", side_effect=answers):
            self.assertEqual(len(radio.search("jazz")["stations"]), 1)

    def test_no_answer_is_said_in_words(self):
        with mock.patch.object(radio.outbound,
                               "send",
                               return_value={
                                   "ok": False, "error": "No answer from The radio directory"
                               }):
            with self.assertRaisesRegex(ValueError, "No answer"):
                radio.search("jazz")

    def test_nothing_is_asked_without_words(self):
        with mock.patch.object(radio.outbound, "send",
                               side_effect=AssertionError), self.assertRaises(ValueError):
            radio.search("  ")


class Kept(unittest.TestCase):
    def tearDown(self):
        for s in radio.kept()["stations"]:
            radio.remove(s["url"])

    def test_keep_rename_remove(self):
        radio.keep("One", "https://a.example/1")
        radio.keep("", "http://b.example:8000/live")
        radio.keep("Uno", "https://a.example/1")
        self.assertEqual([s["name"] for s in radio.kept()["stations"]], ["Uno", "b.example"])
        self.assertEqual(len(radio.remove("https://a.example/1")["stations"]), 1)

    def test_only_plain_web_addresses(self):
        for bad in ("", None, "ftp://a/b", "javascript:alert(1)", "https://a.example/<b>",
                    "https://me:pw@a.example/", "https:// x", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                radio.keep("x", bad)

    def test_the_list_has_an_end(self):
        with mock.patch.object(radio, "MAX_KEPT",
                               2), self.assertRaisesRegex(ValueError, "Remove one"):
            for n in range(3):
                radio.keep("x", f"https://a.example/{n}")


if __name__ == "__main__":
    unittest.main()

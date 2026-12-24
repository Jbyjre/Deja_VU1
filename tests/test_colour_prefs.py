"""The colour checker's options and its steadied readings (colour_prefs.py), through the sensor contract and the routes."""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "onprinter"))

import color_check   # noqa: E402
import colour_prefs   # noqa: E402
import companion_sensor as sensor   # noqa: E402
import mock_moonraker   # noqa: E402
from dvscreen import colourcheck   # noqa: E402
from tests.test_companion_sensor import configuration, message   # noqa: E402

ORANGE, ORANGE_2, ORANGE_3, BLUE, BLUE_2 = "#f26a1b", "#f06c1d", "#f4681a", "#1f6feb", "#2270e8"


class PrefsFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(colour_prefs, "_PATH", os.path.join(folder.name, "prefs.json"))
        patch.start()
        self.addCleanup(patch.stop)


class Options(PrefsFile):
    def test_defaults_until_something_is_chosen(self):
        self.assertEqual(
            colour_prefs.get(),
            {"sensitivity": "normal", "smoothing": "steady", "on_screen": True, "names": {}})

    def test_a_change_keeps_the_other_options_and_survives_a_reread(self):
        colour_prefs.update({"sensitivity": "strict"})
        colour_prefs.update({"names": {"T1": "  Left   bottom  "}})
        colour_prefs.update({"names": {"T2": "Right top"}, "on_screen": False})
        got = colour_prefs.get()
        self.assertEqual(got["sensitivity"], "strict")
        self.assertEqual(got["names"], {"T1": "Left bottom", "T2": "Right top"})
        self.assertFalse(got["on_screen"])
        colour_prefs.update({"names": {"T1": ""}})                      # an empty name clears it
        self.assertEqual(colour_prefs.get()["names"], {"T2": "Right top"})

    def test_values_that_are_not_offered_are_refused_in_words_and_nothing_changes(self):
        for body in ({"sensitivity": "extreme"}, {"smoothing": 3}, {"on_screen": "yes"},
                     {"names": {"T9": "x"}}, {"names": {"T0": 5}}, ["not", "an", "object"]):
            with self.assertRaises(ValueError):
                colour_prefs.update(body)
        self.assertEqual(colour_prefs.get(), colour_prefs.DEFAULTS)

    def test_a_long_name_is_cut_and_a_damaged_file_reads_as_the_defaults(self):
        colour_prefs.update({"names": {"T0": "x" * 80}})
        self.assertEqual(len(colour_prefs.get()["names"]["T0"]), colour_prefs.MAX_NAME)
        with open(colour_prefs._PATH, "w") as fh:
            fh.write('{"sensitivity": "wild", "smoothing": ')
        self.assertEqual(colour_prefs.get()["sensitivity"], "normal")

    def test_normal_is_the_colour_checks_own_figures(self):
        self.assertEqual(colour_prefs.NORMAL,
                         (color_check.MATCH_TOLERANCE, color_check.WARN_TOLERANCE))

    def test_the_sensitivity_changes_the_verdict_but_never_blocks(self):
        near = ("#808080", "#a0a0a0")                                     # about 55 apart
        self.assertEqual(color_check.compare(*near)["verdict"], "close")
        colour_prefs.update({"sensitivity": "relaxed"})
        self.assertEqual(color_check.compare(*near)["verdict"], "match")
        colour_prefs.update({"sensitivity": "strict"})
        self.assertEqual(color_check.compare(*near)["verdict"], "close")
        # 125 apart
        self.assertEqual(color_check.compare("#808080", "#c8c8c8")["verdict"], "mismatch")
        tone, text = color_check.advice(
            "T0", "#808080", None,
            {"simulated": False, "status": "reading", "hex": "#c8c8c8", "versus_file": "mismatch"})
        self.assertIn("You can still print", text)


class Steadying(unittest.TestCase):
    def test_one_odd_reading_never_shows(self):
        hexes = [ORANGE, ORANGE_2, ORANGE_3, BLUE]
        shown, steady, changing = colour_prefs.smooth(hexes, 5)
        self.assertTrue(changing)
        self.assertLess(colour_prefs._distance(shown, ORANGE), 6)
        self.assertEqual(steady, 3)

    def test_a_real_change_shows_on_the_second_reading(self):
        shown, steady, changing = colour_prefs.smooth([ORANGE, ORANGE_2, BLUE, BLUE_2], 5)
        self.assertFalse(changing)
        self.assertLess(colour_prefs._distance(shown, BLUE), 6)
        self.assertEqual(steady, 2)

    def test_the_middle_value_ignores_a_wobble_and_off_shows_each_reading(self):
        shown, steady, _ = colour_prefs.smooth([ORANGE, ORANGE_2, ORANGE_3, ORANGE_2, ORANGE], 5)
        self.assertEqual(steady, 5)
        self.assertEqual(shown, "#f26a1b")
        self.assertEqual(colour_prefs.smooth([ORANGE, BLUE], 1), (BLUE, 1, False))
        self.assertEqual(colour_prefs.smooth([], 5), (None, 0, False))

    def test_the_window_limits_how_far_back_it_looks(self):
        old = [BLUE] * 6 + [ORANGE] * 3
        shown, steady, _ = colour_prefs.smooth(old, 3)
        self.assertEqual((shown, steady), (ORANGE, 3))


class ThroughTheSensor(PrefsFile):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (
            mock.patch.object(sensor, "_PATH", os.path.join(folder.name, "sensors.json")),
            mock.patch.object(sensor, "_readings", {}),
            mock.patch.object(sensor, "time"),
            mock.patch.object(mock_moonraker, "selected_printer_id", return_value="real-a"),
            mock.patch.object(
                mock_moonraker, "is_real", side_effect=lambda pid: pid.startswith("real-")
            ),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        sensor.time.time.return_value = 1000
        sensor.time.monotonic.return_value = 50
        sensor.configure(configuration())
        self.at = 1000

    def send(self, hexcolour, flags=(), confidence=0.95, gap=1):
        self.at += gap
        sensor.time.time.return_value = self.at
        body = message(self.at)
        body["calibrated"] = {
            "hex": hexcolour, "calibration_id": "white-dark-1", "confidence": confidence
        }
        body["quality_flags"] = list(flags)
        sensor.ingest(body)
        return sensor.read("T0")

    def test_the_answer_rests_on_agreeing_readings_and_names_the_latest(self):
        for h in (ORANGE, ORANGE_2, ORANGE_3):
            got = self.send(h)
        self.assertEqual(got["steady_readings"], 3)
        got = self.send(BLUE)
        self.assertTrue(got["changing"])
        self.assertEqual(got["latest_hex"], BLUE)
        self.assertLess(colour_prefs._distance(got["detected_hex"], ORANGE), 6)
        self.assertIn("next reading", got["message"])
        got = self.send(BLUE_2)
        self.assertFalse(got["changing"])
        self.assertLess(colour_prefs._distance(got["detected_hex"], BLUE), 6)

    def test_unreadable_and_unsure_readings_do_not_join_the_history(self):
        self.send(ORANGE)
        self.send(BLUE, flags=["saturated"])
        self.send(BLUE, confidence=0.3)
        got = self.send(ORANGE_2)
        self.assertFalse(got["changing"])
        self.assertEqual(got["steady_readings"], 2)

    def test_after_a_gap_the_old_readings_are_forgotten(self):
        self.send(ORANGE)
        self.send(ORANGE_2)
        got = self.send(BLUE, gap=sensor.MAX_AGE_S + 5)
        self.assertFalse(got["changing"])
        self.assertEqual(got["detected_hex"], BLUE)

    def test_off_shows_each_reading_as_it_comes(self):
        colour_prefs.update({"smoothing": "off"})
        self.send(ORANGE)
        got = self.send(BLUE)
        self.assertEqual((got["detected_hex"], got["changing"]), (BLUE, False))

    def test_the_status_carries_the_options_for_the_printer_screen(self):
        colour_prefs.update({
            "sensitivity": "strict", "on_screen": False, "names": {"T0": "Left top"}
        })
        prefs = sensor.status()["prefs"]
        self.assertEqual((prefs["match"], prefs["close"]), colour_prefs.TOLERANCES["strict"])
        self.assertEqual((prefs["reading_match"], prefs["reading_close"]),
                         colour_prefs.READING_TOLERANCES["strict"])
        self.assertFalse(prefs["on_screen"])
        self.assertEqual(prefs["names"], {"T0": "Left top"})


class PrinterScreen(unittest.TestCase):
    def answer(self, body):
        class Reply:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps(body).encode()
        return mock.patch.object(colourcheck.urllib.request, "urlopen", return_value=Reply())

    def tearDown(self):
        colourcheck.MATCH, colourcheck.WARN = colour_prefs.READING_TOLERANCES["normal"]

    def test_it_shows_nothing_when_the_owner_turned_it_off(self):
        row = {"toolhead": "T0", "status": "reading", "detected_hex": "#f26a1b"}
        with self.answer({"sensors": [row], "prefs": {"on_screen": False}}):
            self.assertEqual(colourcheck.read(), {})
        with self.answer({
                "sensors": [row],
                "prefs": {"on_screen": True, "reading_match": 6, "reading_close": 10}
        }):
            self.assertEqual(colourcheck.read(), {0: "#F26A1B"})
        self.assertEqual((colourcheck.MATCH, colourcheck.WARN), (6, 10))
        self.assertEqual(colourcheck.verdict("#808080", "#b4b4b4"), "close")

    def test_nonsense_figures_are_ignored(self):
        with self.answer({"sensors": [], "prefs": {"reading_match": 500, "reading_close": -1}}):
            colourcheck.read()
        self.assertEqual((colourcheck.MATCH, colourcheck.WARN), (9, 14))

    def test_a_half_or_odd_answer_is_nothing_and_never_an_error(self):
        import http.client
        row = {"toolhead": "T1", "status": "reading", "detected_hex": "#102030"}
        # rows that are not rows, a list that is not a list, an answer that is not an object: skipped, the good row stays
        with self.answer({"sensors": [None, "T0", 7, row, ["T2"]], "prefs": None}):
            self.assertEqual(colourcheck.read(), {1: "#102030"})
        for body in ({"sensors": "T0"}, {"sensors": {"toolhead": "T0"}}, {"sensors": None}, [],
                     [row], "text", 3):
            with self.answer(body):
                self.assertEqual(colourcheck.read(), {})
        # a connection that ends half way through its answer, as http.client reports it
        for failure in (http.client.IncompleteRead(b"{"), http.client.BadStatusLine("x"),
                        http.client.LineTooLong("x"), ConnectionResetError(), TimeoutError()):
            with mock.patch.object(colourcheck.urllib.request, "urlopen", side_effect=failure):
                self.assertIsNone(colourcheck.read())


class Routes(unittest.TestCase):
    def test_the_routes_are_in_the_tables_and_the_module_gate(self):
        sys.path.insert(
            0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
        import app_part1
        self.assertEqual(app_part1._APP_ROUTES["/api/colorcheck/prefs"][0], "color_check")
        with open(
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend",
                             "app_post.py")) as fh:
            source = fh.read()
        at = source.index('"/api/colorcheck/prefs"')
        self.assertIn('_module_blocked("color_check")', source[at:at + 200])


if __name__ == "__main__":
    unittest.main()

"""The colour checker's bench test (backend/bench_test.py, bench_report.py, bench_colour.py, bench_spools.json).

Every reading here is invented: nothing says how a real sensor does.
"""

import csv
import io
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.request import urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import bench_colour  # noqa: E402
import bench_report  # noqa: E402
import bench_test  # noqa: E402
import companion_sensor as sensor  # noqa: E402
import modules  # noqa: E402
import sensor_calibration as cal  # noqa: E402
from tests.test_real_printer import RealPrinterAPI  # noqa: E402

BANDS = [name for name, _ in cal.AS7341_BANDS]
SETTINGS = {
    "gain": 16, "led_ma": 10, "led": True, "atime": 100, "astep": 999, "full_scale": 65535,
    "average": 3
}
_clock = [time.time() - 5000]


def message(level=1.0, shape=None, settings=None, flags=None, device="pico-1"):
    """One reading as the Pico sends it: `level` scales every band, `shape` scales single ones."""
    _clock[0] += 2
    raw = {name: int(20000 * level * (shape or {}).get(name, 1.0)) for name in BANDS}
    raw.update(clear=int(40000 * level), nir=int(3000 * level))
    return {
        "version": 1, "simulated": False, "captured_at": int(_clock[0]), "calibrated": None,
        "device_id": device, "channel_id": "inlet-0", "sensor_id": "as7341-1",
        "sensor_model": "AS7341", "raw": raw, "quality_flags": flags or [],
        "settings": dict(settings or SETTINGS), "info": {"firmware": "1.0.2"}
    }


class Bench(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "bench.json")
        for patch in (
            mock.patch.object(bench_test, "_PATH", self.path),
            mock.patch.object(sensor, "_PATH", os.path.join(folder.name, "sensors.json")),
            mock.patch.object(cal, "_PATH", os.path.join(folder.name, "calibrations.json")),
            mock.patch.object(sensor, "_readings", {}),
            mock.patch.object(sensor, "_unassigned", {}),
            mock.patch.object(sensor, "_commands", {}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        bench_test.reset()
        self.addCleanup(bench_test.reset)

    def collect(self, kind, spool=None, level=1.0, shape=None, count=3, **extra):
        """Press the button, then let the readings arrive (the first one after a press is left out)."""
        bench_test.start({"kind": kind, "spool": spool, "count": count})
        for _ in range(count + 1):
            bench_test.observe(message(level, shape, **extra), "usb")
        self.assertIsNone(bench_test.state()["session"])

    def references(self):
        self.collect("white", level=1.0)
        self.collect("dark", level=0.02)

    def spool_view(self, spool_id):
        return next(s for s in bench_test.state()["spools"] if s["id"] == spool_id)


class TheSpools(unittest.TestCase):
    def setUp(self):
        self.spools = bench_test.catalogue()["spools"]

    def test_the_list_is_the_three_stacks_as_photographed(self):
        self.assertEqual(len(self.spools), 22)
        self.assertEqual(len({s["id"] for s in self.spools}), 22)
        stacks = {
            name: [s["level"] for s in self.spools if s["stack"] == name]
            for name in ("left", "middle", "right")
        }
        self.assertEqual(
            stacks,
            {"left": list(range(1, 7)), "middle": list(range(1, 9)), "right": list(range(1, 9))})
        self.assertEqual(sorted(s["shot"] for s in self.spools), list(range(1, 23)))
        # The right stack was photographed first, bottom spool first.
        self.assertEqual([s["id"] for s in sorted(self.spools, key=lambda s: s["shot"])][:9],
                         ["R8", "R7", "R6", "R5", "R4", "R3", "R2", "R1", "M8"])

    def test_each_spool_has_its_own_place_in_the_stack_photo(self):
        photo = os.path.join(ROOT, "frontend", "bench", bench_test.catalogue()["photo"])
        self.assertTrue(os.path.isfile(photo))
        for stack in ("left", "middle", "right"):
            rows = sorted((s for s in self.spools if s["stack"] == stack), key=lambda s: s["level"])
            bottoms = 0
            for spool in rows:
                x, y, w, h = spool["at"]
                self.assertTrue(0 <= x and x + w <= 100 and 0 <= y and y + h <= 100, spool["id"])
                # top to bottom, never over the one above
                self.assertGreaterEqual(y + 0.2, bottoms, spool["id"])
                bottoms = y + h

    def test_every_spool_has_its_picture_and_a_colour_with_a_source(self):
        for spool in self.spools:
            path = os.path.join(ROOT, "frontend", "bench", "spools", spool["id"] + ".jpg")
            self.assertTrue(os.path.isfile(path), path)
            with open(path, "rb") as fh:
                data = fh.read()
            self.assertLess(len(data), 60000, spool["id"])
            self.assertNotIn(b"Exif", data[:200],
                             "a picture must carry no camera or place data: " + spool["id"])
            self.assertRegex(spool["hex"], r"^#[0-9a-f]{6}$")
            self.assertIn(spool["source"], ("maker", "measured", "estimate"))
            self.assertIn(spool["name_from"], ("label", "match"))

    def test_only_real_meter_readings_are_called_measured(self):
        # FilamentColors.xyz lists Prusa's own codes with no meter reading, so those are the maker's, not measured.
        for spool in self.spools:
            if spool["brand"] == "Prusament":
                self.assertEqual(spool["source"], "maker", spool["id"])


class TheSums(unittest.TestCase):
    def test_ciede2000_matches_the_published_test_pairs(self):
        # Sharma, Wu and Dalal (2005), table of test data.
        pairs = (
            ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
            ((50, 3.1571, -77.2803), (50, 0, -82.7485), 2.8615),
            ((50, 2.8361, -74.0200), (50, 0, -82.7485), 3.4412),
            ((50, -1.3802, -84.2814), (50, 0, -82.7485), 1.0000),
            ((50, 2.5, 0), (73, 25, -18), 27.1492),
            ((50, 2.5, 0), (50, 0, -2.5), 4.3065),
            ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
        )
        for first, second, expected in pairs:
            self.assertAlmostEqual(bench_colour.de2000(first, second), expected, places=4)
            self.assertAlmostEqual(bench_colour.de2000(second, first), expected, places=4)

    def test_words_and_families(self):
        self.assertEqual(bench_colour.compare("#808080", "#808080")["words"], "Very close")
        self.assertEqual(bench_colour.compare("#000000", "#ffffff")["key"], "poor")
        self.assertEqual(bench_colour.hue_family("#e34a93"), "pink or purple")
        self.assertEqual(bench_colour.hue_family("#efd006"), "yellow")
        self.assertEqual(bench_colour.hue_family("#04518e"), "blue")
        self.assertEqual(bench_colour.hue_family("#494546"), "grey, black or white")
        self.assertAlmostEqual(bench_colour.lab(bench_colour.lab_to_hex((52.0, 10.0, -20.0)))[0],
                               52.0,
                               delta=0.6)


class TheReferences(Bench):
    def test_one_white_and_one_black_colour_every_spool(self):
        self.references()
        for spool in bench_test.catalogue()["spools"]:
            self.collect("spool", spool["id"], level=0.3)
        state = bench_test.state()
        self.assertEqual(state["counts"]["measured"], 22)
        for spool in state["spools"]:
            view = spool["measurements"][0]
            self.assertRegex(view["hex"] or "", r"^#[0-9a-f]{6}$", spool["id"])
            self.assertFalse(view["approx"], spool["id"])
            self.assertIsNotNone(view["compare"]["de"])

    def test_a_reference_recorded_later_colours_what_was_measured_before_it(self):
        self.collect("spool", "R1", level=0.3)
        self.assertIsNone(self.spool_view("R1")["measurements"][0]["hex"])
        self.collect("white")
        self.assertIsNotNone(self.spool_view("R1")["measurements"][0]["hex"])

    def test_the_references_are_still_there_after_the_app_restarts(self):
        self.references()
        bench_test.reset()  # what a restart forgets
        self.collect("spool", "M2", level=0.9)
        self.assertIsNotNone(self.spool_view("M2")["measurements"][0]["hex"])
        self.assertIsNotNone(bench_test.state()["references"]["dark"])

    def test_nothing_is_refused_for_being_bright_dim_or_moving(self):
        self.references()
        self.collect("spool", "R3", level=0.4, flags=["saturated", "unstable", "low_light"])
        view = self.spool_view("R3")["measurements"][0]
        self.assertEqual(view["n"], 3)
        self.assertEqual(view["flags"], {"saturated": 3, "unstable": 3, "low_light": 3})
        self.assertIsNotNone(view["hex"])

    def test_a_dim_white_is_kept_and_the_advice_is_a_sentence(self):
        self.collect("white", level=0.1)
        ref = bench_test.state()["references"]["white"]
        self.assertTrue(ref["warnings"])
        for warning in ref["warnings"] + bench_test.state()["last"]["warnings"]:
            self.assertIn(" ", warning)
            self.assertTrue(warning.endswith((".", "?")), warning)

    def test_another_brightness_is_scaled_and_says_so(self):
        self.references()
        dimmer = dict(SETTINGS, gain=8)
        self.collect("spool", "R4", level=0.2, settings=dimmer)
        view = self.spool_view("R4")["measurements"][0]
        self.assertTrue(view["approx"])
        # half the gain, so the counts doubled
        self.assertAlmostEqual(view["ratio"]["f1"], 0.39, delta=0.02)


class TheFlow(Bench):
    def test_readings_are_saved_as_they_arrive_and_the_first_is_left_out(self):
        self.references()
        bench_test.start({"kind": "spool", "spool": "R6", "count": 10})
        bench_test.observe(message(0.9), "usb")
        self.assertEqual(bench_test.load()["measurements"], [])
        for _ in range(3):
            bench_test.observe(message(0.3), "usb")
        with open(self.path, encoding="utf-8") as fh:
            saved = json.load(fh)["measurements"][0]
        self.assertEqual((saved["spool"], len(saved["readings"]), saved["done"]), ("R6", 3, False))
        self.assertEqual(bench_test.stop({})["last"]["n"], 3)
        self.assertTrue(bench_test.load()["measurements"][0]["done"])

    def test_stop_and_discard_leaves_nothing(self):
        bench_test.start({"kind": "spool", "spool": "R6"})
        for _ in range(3):
            bench_test.observe(message(0.3), "usb")
        bench_test.stop({"discard": True})
        self.assertEqual(bench_test.load()["measurements"], [])

    def test_pressing_measure_again_keeps_what_was_collected(self):
        bench_test.start({"kind": "spool", "spool": "R6"})
        for _ in range(3):
            bench_test.observe(message(0.3), "usb")
        bench_test.start({"kind": "spool", "spool": "R7"})
        self.assertEqual([m["spool"] for m in bench_test.load()["measurements"]], ["R6"])

    def test_notes_tags_removing_and_bringing_back(self):
        self.references()
        self.collect("spool", "M1", level=0.7)
        bench_test.note({
            "spool": "M1", "note": "speckled, moved it once", "tags": ["It moved", "Looks right"]
        })
        bench_test.note({"note": "room light off"})
        spool = self.spool_view("M1")
        self.assertEqual((spool["my_note"], spool["tags"]),
                         ("speckled, moved it once", ["It moved", "Looks right"]))
        self.assertEqual(bench_test.state()["general_note"], "room light off")
        with self.assertRaises(ValueError):
            bench_test.note({"spool": "M1", "tags": ["<b>"]})
        first = spool["measurements"][0]["id"]
        bench_test.delete({"measurement": first})
        self.assertEqual(
            (len(self.spool_view("M1")["measurements"]), self.spool_view("M1")["hidden"]), (0, 1))
        bench_test.restore_last({"spool": "M1"})
        self.assertEqual(len(self.spool_view("M1")["measurements"]), 1)

    def test_bringing_back_takes_the_one_removed_last(self):
        self.references()
        self.collect("spool", "M1", level=0.7)
        self.collect("spool", "M1", level=0.6)
        older, newer = [m["id"] for m in self.spool_view("M1")["measurements"]]
        with mock.patch("bench_test.time.time", return_value=100.0):
            bench_test.delete({"measurement": newer})
        with mock.patch("bench_test.time.time", return_value=200.0):
            bench_test.delete({"measurement": older})
        bench_test.restore_last({"spool": "M1"})
        self.assertEqual([m["id"] for m in self.spool_view("M1")["measurements"]], [older])

    def test_spools_can_be_corrected_added_and_removed(self):
        bench_test.spool({
            "spool": "M5", "brand": "Anycubic", "material": "PLA", "name": "Lavender",
            "hex": "#8877CC"
        })
        self.assertEqual((self.spool_view("M5")["name"], self.spool_view("M5")["hex"]),
                         ("Lavender", "#8877cc"))
        bench_test.spool({"spool": "M5", "reset": True})
        self.assertEqual(self.spool_view("M5")["name"], "Lavender (closest: Purple)")
        added = bench_test.spool({
            "add": True, "brand": "Acme", "material": "PLA", "name": "Red", "hex": "#c00000"
        })
        self.collect("spool", added["spool"], level=0.3)
        bench_test.spool({"remove": added["spool"]})
        self.assertNotIn(added["spool"], [s["id"] for s in bench_test.state()["spools"]])
        with self.assertRaises(ValueError):
            bench_test.spool({"remove": "R1"})
        with self.assertRaises(ValueError):
            bench_test.start({"kind": "spool", "spool": "nope"})
        with self.assertRaises(ValueError):
            bench_test.start({"kind": "spool", "spool": "R1", "count": 1000})

    def test_looking_at_the_bench_writes_nothing(self):
        bench_test.state()
        bench_report.analyse()
        for name in bench_report.DOWNLOADS:
            bench_report.download(name)
        self.assertFalse(os.path.exists(self.path))


class TheResults(Bench):
    def setUp(self):
        super().setUp()
        self.references()
        # Each spool gets its own made-up spectrum, measured twice (taken out and put back).
        for number, spool in enumerate(bench_test.catalogue()["spools"]):
            shape = {
                name: 0.15 + 0.8 * (((number + 1) * (index + 3) * 7) % 23) / 23.0
                for index, name in enumerate(BANDS)
            }
            for _ in range(2):
                self.collect("spool", spool["id"], level=1.0, shape=shape, count=2)
        bench_test.note({"spool": "R7", "note": "=1+1 <script>x</script>", "tags": ["Looks wrong"]})

    def test_the_scores_cover_what_they_say_they_cover(self):
        result = bench_report.analyse()
        self.assertEqual(
            result["counts"], {
                "spools": 22, "measured": 22, "measurements": 44, "readings": 88,
                "scored_spools": 10, "approximate": 0
            })
        # only spools whose label names a published colour
        self.assertEqual(result["accuracy"]["spools"], 10)
        self.assertEqual(result["recognition"], {"tried": 44, "right": 44})
        self.assertEqual(result["steadiness"], 0.0)
        names = [m["name"] for m in result["methods"]]
        # too few to learn from
        self.assertEqual(names, ["Deja Vu1 as it is", "Black as recorded", "White only"])
        with mock.patch.object(bench_report, "MIN_FOR_CORRECTION", 8):
            self.assertEqual(bench_report.analyse()["methods"][-1]["name"],
                             "With a learned correction")
        self.assertTrue(result["patterns"])

    def test_the_report_is_one_page_with_no_script_and_every_reading(self):
        data, kind, filename, policy = bench_report.download("report.html")
        page = data.decode("utf-8")
        self.assertIn("text/html", kind)
        self.assertIsNone(filename)
        self.assertIn("img-src data:", policy)
        self.assertNotIn("<script", page.lower())
        self.assertIn("&lt;script&gt;", page)
        # the licence asks for the credit wherever colours are used
        self.assertIn("FilamentColors.xyz (CC BY 4.0)", page)
        self.assertIn("data:image/jpeg;base64,", page)
        self.assertIn("Show all 88 readings", page)
        self.assertIsNotNone(bench_report.download("report.html", save=True)[2])

    def test_the_spreadsheet_has_one_line_per_reading_and_no_formulas(self):
        text = bench_report.download("readings.csv")[0].decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], list(bench_report.CSV_COLUMNS))
        self.assertEqual(len(rows), 89)
        self.assertFalse([cell for row in rows for cell in row if cell[:1] in "=+@"])
        whole = json.loads(bench_report.download("everything.json")[0])
        self.assertEqual(len(whole["saved"]["measurements"]), 44)
        summary = bench_report.download("summary.md")[0].decode("utf-8")
        self.assertIn("| Benchmark | Result |", summary)
        self.assertIn("FilamentColors.xyz (CC BY 4.0)", summary)


class TheRoutes(RealPrinterAPI):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (
            mock.patch.object(bench_test, "_PATH", os.path.join(folder.name, "bench.json")),
            mock.patch.object(sensor, "_PATH", os.path.join(folder.name, "sensors.json")),
            mock.patch.object(cal, "_PATH", os.path.join(folder.name, "calibrations.json")),
            mock.patch.object(sensor, "_readings", {}),
            mock.patch.object(sensor, "_unassigned", {}),
            mock.patch.object(sensor, "_commands", {}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        bench_test.reset()
        self.addCleanup(bench_test.reset)
        self.now = int(time.time()) - 60

    def wifi(self, level=1.0, **extra):
        self.now += 2
        body = dict(message(level), captured_at=self.now, **extra)
        return self.request("/api/colorcheck/readings?printer=" + self.pid, body)

    def test_everything_is_refused_while_the_colour_checker_is_off(self):
        modules.set_enabled("color_check", False)
        self.assertEqual(self.request("/api/benchtest")[0], 403)
        self.assertEqual(self.request("/api/benchtest/measure", {"kind": "white"})[0], 403)
        self.assertEqual(self.request("/api/benchtest/report.html")[0], 403)

    def test_a_wifi_sensor_nobody_assigned_reaches_the_bench_and_takes_commands(self):
        modules.set_enabled("color_check", True)
        self.assertEqual(self.request("/api/benchtest")[0], 200)  # the page is open
        status, body = self.wifi()
        self.assertEqual(status, 200, body)  # given a free head by itself
        _, state = self.request("/api/benchtest")
        self.assertEqual((state["live"]["source"], state["live"]["head"]), ("wifi", "T0"))
        status, queued = self.request("/api/benchtest/command", {"cmd": "autogain"})
        self.assertEqual(status, 200, queued)
        status, reply = self.wifi()
        self.assertEqual([c["cmd"] for c in reply["commands"]], ["autogain"])
        self.request("/api/benchtest/measure", {"kind": "white", "count": 2})
        for _ in range(3):
            self.wifi()
        _, state = self.request("/api/benchtest")
        self.assertEqual(state["last"]["kind"], "white")
        self.assertIsNotNone(state["references"]["white"])

    def test_the_usb_route_and_the_downloads(self):
        modules.set_enabled("color_check", True)
        self.request("/api/benchtest/measure", {"kind": "spool", "spool": "R1", "count": 2})
        for _ in range(3):
            status, body = self.request("/api/benchtest/reading", message(0.4))
            self.assertEqual(status, 200, body)
        _, state = self.request("/api/benchtest")
        self.assertEqual(state["counts"]["measurements"], 1)
        self.assertEqual(self.request("/api/benchtest/reading", {"nonsense": True})[0], 400)
        self.assertEqual(self.request("/api/benchtest/unknown", {})[0], 404)
        self.assertEqual(self.request("/api/benchtest/results")[0], 200)
        for name in bench_report.DOWNLOADS:
            with urlopen(self.base + "/api/benchtest/" + name) as reply:
                self.assertEqual(reply.status, 200)
                self.assertGreater(len(reply.read()), 100)


if __name__ == "__main__":
    unittest.main()

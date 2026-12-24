"""The colour checker's benchmark (backend/bench_score.py) on the real bench test of 22 December 2026, and the two rules
that came out of it: the darkest strand corrects a black reference with light in it, and a reading is compared with
lightness counting half.

The bench file is real (22 spools, one U1's sensor and holder); the small cases beside it are invented.
"""

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

import bench_colour  # noqa: E402
import bench_report  # noqa: E402
import bench_score  # noqa: E402
import bench_test  # noqa: E402
import color_check  # noqa: E402
import colour_prefs  # noqa: E402
import sensor_calibration as cal  # noqa: E402
from dvscreen import colourcheck  # noqa: E402

FILE = os.path.join(ROOT, "frontend", "benchmark", "bench-2026-12-22.json")
PAGE = os.path.join(ROOT, "frontend", "benchmark", "data.js")
IDENTITY = {
    "device_id": "pico-1", "channel_id": "inlet-0", "sensor_id": "as7341-1",
    "sensor_model": "AS7341"
}
SETTINGS = {"gain": 2, "led": True, "led_ma": 10, "atime": 100, "astep": 999}


def saved():
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)["saved"]


def counts(level):
    return {name: float(level) for name, _ in cal.AS7341_BANDS}


class TheRealBench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = saved()
        cls.score = bench_score.score(cls.data)
        cls.main = cls.score["runs"][0]

    def told(self, group, size, rule="after"):
        return next(t for t in self.main["groups"][group][rule]["told_apart"] if t["size"] == size)

    def test_the_two_holders_are_two_runs(self):
        self.assertEqual(
            [(r["spools"], r["measurements"]) for r in self.score["runs"]], [(20, 21), (3, 4)]
        )

    def test_the_press_before_the_strand_was_changed_is_left_out(self):
        self.assertEqual(self.score["strays"],
                         [{"id": "m33", "spool": "L5", "shows": "L4", "readings": 1}])

    def test_the_published_figures(self):
        """The README, the benchmark page and docs/colour-checker-benchmark.md quote these."""
        self.assertEqual((self.told("published", 4)["one"], self.told("published", 4)["whole"]),
                         (97.1, 94.3))
        self.assertEqual((self.told("published", 4, "before")["one"],
                          self.told("published", 4, "before")["whole"]), (91.3, 67.0))
        self.assertEqual((self.told("label", 4)["one"], self.told("label", 4)["loads"]),
                         (100.0, 126))
        self.assertEqual(self.told("all", 4)["one"], 91.4)
        self.assertEqual(self.told("published", 4)["loads"], 1365)
        before, after = (self.main["groups"]["published"][rule]["warnings"]
                         for rule in ("before", "after"))
        self.assertEqual(
            (before["right"]["mismatch"], after["right"]["mismatch"], after["right"]["tried"]),
            (3, 0, 16))
        self.assertEqual(
            (before["wrong"]["mismatch"], after["wrong"]["mismatch"], after["wrong"]["tried"]),
            (209, 208, 224))
        # "Were the rules made to fit these spools?" in the same document, and what the tool prints for it.
        rows = [
            r for r in bench_score.readings_of(self.data,
                                               bench_score.runs(self.data)[0], "after")
            if bench_score.group_of(r["spool"]) != "all"
        ]
        fresh = bench_score.held_out(rows)
        self.assertEqual((fresh["false_alarms"], fresh["right"], fresh["caught"], fresh["wrong"]),
                         (1, 16, 208, 224))
        self.assertEqual((min(fresh["limits"]), max(fresh["limits"]), fresh["limits"].count(14)),
                         (13, 14, 14))
        self.assertEqual(bench_score.lightness_weights(rows),
                         [(1.0, 94.9), (1.5, 98.6), (2.0, 97.1), (2.5, 94.5), (3.0, 94.5)])
        shown = subprocess.run(
            [sys.executable,
             os.path.join(ROOT, "tools", "bench-score.py"), FILE, "--held-out"],
            capture_output=True,
            text=True)
        self.assertIn("warned about 1 of 16 right spools and 208 of 224 wrong ones", shown.stdout,
                      shown.stderr)

    def test_the_formula_agrees_with_counting_every_load(self):
        import itertools
        rows = [
            r for r in bench_score.readings_of(self.data,
                                               bench_score.runs(self.data)[0], "after")
            if bench_score.group_of(r["spool"]) == "label"
        ]
        colours = {r["spool"]["id"]: r["spool"]["hex"] for r in rows}
        for distance in (bench_colour.strand_difference, bench_score._rgb_distance):
            right = tried = 0
            for load in itertools.combinations(sorted(colours), 3):
                for row in rows:
                    if row["spool"]["id"] in load:
                        nearest = min(load, key=lambda i: distance(row["hex"], colours[i]))
                        right += nearest == row["spool"]["id"]
                        tried += 1
            self.assertEqual(
                bench_score.told_apart(rows, 3, distance)["one"], round(100.0 * right / tried, 1))

    def test_no_spool_corrects_its_own_reading(self):
        entry = next(m for m in self.data["measurements"] if m["spool"] == "L2")
        settings = entry["readings"][-1]["settings"]
        without = bench_test.black_for(self.data, settings, entry["identity"], but_not="L2")["raw"]
        with_it = bench_test.black_for(self.data, settings, entry["identity"])["raw"]
        self.assertLess(with_it["f8"], without["f8"])

    def test_the_page_draws_what_the_file_says(self):
        """`python3 tools/bench-score.py FILE --page frontend/benchmark/data.js` was run after the last change."""
        with tempfile.TemporaryDirectory() as folder:
            out = os.path.join(folder, "data.js")
            subprocess.run([
                sys.executable,
                os.path.join(ROOT, "tools", "bench-score.py"), FILE, "--page", out
            ],
                           check=True)
            with open(out, encoding="utf-8") as new, open(PAGE, encoding="utf-8") as kept:
                self.assertEqual(new.read(), kept.read())

    def test_the_published_file_has_no_serial_number(self):
        for row in self.data["measurements"] + self.data["references"]:
            self.assertRegex(row["identity"]["device_id"], r"^pico-bench-\d+$")

    def test_the_report_says_what_was_kept_apart(self):
        page = bench_report.report_html(self.data)
        self.assertIn("Which spool is this?", page)
        self.assertIn("4 measurements of 3 spools were taken with other sensor settings", page)
        self.assertIn("Measurement m33 of", page)

    def test_an_empty_bench_has_no_scores_and_no_error(self):
        empty = dict(copy.deepcopy(self.data), measurements=[])
        self.assertEqual(bench_score.score(empty), {"runs": [], "strays": []})


class TheDarkestStrand(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (
            mock.patch.object(cal, "_PATH", os.path.join(folder.name, "calibrations.json")),
            mock.patch.object(cal, "_recent", {}),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        cal.record_reference("u1", "T0", IDENTITY, "white", counts(1000), 1, SETTINGS)
        cal.record_reference("u1", "T0", IDENTITY, "dark", counts(400), 2, SETTINGS)

    def read(self, level, times=1, steady=True):
        for _ in range(times):
            got = cal.apply("u1", "T0", IDENTITY, counts(level), SETTINGS, steady=steady)
        return got["hex"]

    def test_a_steady_darker_strand_takes_the_black_references_place(self):
        grey_before = self.read(450)
        self.assertEqual(self.read(300, times=3), "#000000")
        self.assertGreater(int(self.read(450)[1:3], 16), int(grey_before[1:3], 16))
        self.assertEqual(cal.references("u1", "T0", IDENTITY)["dark"]["f1"], 300)

    def test_one_dark_blink_changes_nothing(self):
        self.read(300, times=2)
        self.read(700)
        self.assertEqual(cal.references("u1", "T0", IDENTITY)["dark"]["f1"], 400)

    def test_a_flagged_reading_or_a_light_that_failed_changes_nothing(self):
        self.read(300, times=4, steady=False)
        self.read(20, times=4)
        self.assertEqual(cal.references("u1", "T0", IDENTITY)["dark"]["f1"], 400)

    def test_recording_black_again_starts_over(self):
        self.read(300, times=3)
        cal.record_reference("u1", "T0", IDENTITY, "dark", counts(350), 3, SETTINGS)
        self.assertEqual(cal.references("u1", "T0", IDENTITY)["dark"]["f1"], 350)

    def test_without_a_black_reference_nothing_is_guessed(self):
        cal.record_reference("u1", "T1", IDENTITY, "white", counts(1000), 1, SETTINGS)
        for _ in range(4):
            cal.apply("u1", "T1", IDENTITY, counts(300), SETTINGS, steady=True)
        self.assertIsNone(cal.references("u1", "T1", IDENTITY)["dark"])


class OneRuleEverywhere(unittest.TestCase):
    COLOURS = ("#000000", "#ffffff", "#808080", "#f26a1b", "#1f6feb", "#0d6db8", "#009ace",
               "#fe6e31", "#494546", "#c8c9cc", "#00a553", "#e34a93", "#2a0a4f")

    def test_the_printers_screen_uses_the_same_sum(self):
        for first in self.COLOURS:
            for second in self.COLOURS:
                self.assertAlmostEqual(colourcheck.distance(first, second),
                                       bench_colour.strand_difference(first, second),
                                       places=6,
                                       msg="%s %s" % (first, second))

    def test_the_printers_screen_starts_with_the_same_limits(self):
        self.assertEqual((colourcheck.MATCH, colourcheck.WARN),
                         colour_prefs.READING_TOLERANCES["normal"])

    def test_brightness_alone_is_forgiven_more_than_hue(self):
        """A strand that sits further away reads darker: that alone is not a wrong spool."""
        self.assertEqual(color_check.compare_reading("#04518e", "#003e9e")["verdict"], "match")
        self.assertEqual(color_check.compare_reading("#fe6e31", "#ff9986")["verdict"], "close")
        self.assertEqual(color_check.compare_reading("#0d6db8", "#00a553")["verdict"], "mismatch")

    def test_a_steps_weight_on_lightness_is_half(self):
        a, b = (40, 0, 0), (60, 0, 0)
        self.assertAlmostEqual(bench_colour.de2000(a, b) / 2, bench_colour.de2000(a, b, 2.0))


if __name__ == "__main__":
    unittest.main()

"""
The colours a file prints, by layer (the reading half): the bands, the pauses, the words, the preview's tally on hand-made G-code and the
route over HTTP. Building a file with colour changes at chosen heights waits for the real engine and is not here.
    python3 -m unittest tests.test_colour_runs
"""
import json
import os
import sys
import threading
import unittest
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))

import colour_runs  # noqa: E402
import print_preview  # noqa: E402


def layered(plan, pauses=(), tower=False):
    """G-code for a plate of one square, 0.2 mm layers; plan[i] is the tool of layer i+1. pauses: {layer number: command}."""
    lines = ["G90", "M83", ";TYPE:Outer wall"]
    tool = None
    for i, want in enumerate(plan):
        z = round(0.2 * (i + 1), 2)
        lines.append(f"G1 Z{z}")
        if want != tool:
            if tower:
                lines += [
                    ";TYPE:Prime tower", f"T{want}", "G1 X5 Y5 E8", "G1 X6 Y6 E8",
                    ";TYPE:Outer wall"
                ]
            else:
                lines.append(f"T{want}")
            tool = want
        lines += ["G1 X10 Y10", "G1 X20 Y10 E4", "G1 X20 Y20 E4"]
        if (i + 1) in pauses:
            lines.append(pauses[i + 1])
    return "\n".join(lines) + "\n"


class TestBands(unittest.TestCase):
    def test_colours_that_change_with_height_become_bands_with_their_heights(self):
        got = print_preview.build(layered([0] * 12 + [2] * 18))["colour"]
        self.assertEqual(got["kind"], "by_height")
        self.assertEqual(got["tools"], ["T0", "T2"])
        self.assertEqual([(b["from"], b["to"], b["tools"]) for b in got["bands"]],
                         [(1, 12, ["T0"]), (13, 30, ["T2"])])
        self.assertEqual((got["bands"][0]["z0"], got["bands"][0]["z1"], got["bands"][1]["z1"]),
                         (0.0, 2.4, 6.0))
        self.assertEqual(got["tool_changes"], 1)           # T0 is already selected at the start
        self.assertEqual(got["layers"], 30)

    def test_a_file_that_returns_to_a_colour_gets_a_band_for_each_visit(self):
        got = print_preview.build(layered([0] * 5 + [1] * 5 + [0] * 5))["colour"]
        self.assertEqual([b["tools"] for b in got["bands"]], [["T0"], ["T1"], ["T0"]])
        self.assertEqual(got["band_count"], 3)

    def test_one_colour_is_one_band_and_says_nothing(self):
        got = print_preview.build(layered([1] * 10))["colour"]
        self.assertEqual((got["kind"], got["tools"], got["band_count"]), ("one", ["T1"], 1))
        self.assertEqual(colour_runs.words(got), [])

    def test_the_prime_tower_does_not_count_as_printing_a_layer(self):
        got = print_preview.build(layered([0] * 4 + [1] * 4, tower=True))["colour"]
        self.assertEqual(
            [(b["from"], b["to"], b["tools"]) for b in got["bands"]],
            [(1, 4, ["T0"]), (5, 8, ["T1"])],
        )

    def test_a_pause_is_recorded_after_the_layer_it_follows_and_worded_without_a_claim_about_what_the_printer_does(
            self):
        got = print_preview.build(layered([0] * 6, pauses={3: "M600"}))["colour"]
        self.assertEqual([(p["command"], p["after_layer"]) for p in got["pauses"]], [("M600", 3)])
        self.assertIn("The file contains M600 after layer 3.", colour_runs.words(got))

    def test_every_pause_word_is_found_and_other_commands_are_not(self):
        got = print_preview.build(
            layered([0] * 6, pauses={1: "PAUSE", 2: "M601", 3: "M117 hello",
                                     4: "G4 P10"}))["colour"]
        self.assertEqual([p["command"] for p in got["pauses"]], ["PAUSE", "M601"])

    def test_layers_with_two_tools_are_mixed_colour(self):
        text = layered([0] * 4).replace("G1 X20 Y20 E4", "G1 X20 Y20 E4\nT1\nG1 X30 Y30 E4\nT0", 1)
        got = print_preview.build(text)["colour"]
        self.assertEqual(got["kind"], "mixed")
        self.assertEqual(got["bands"][0]["tools"], ["T0", "T1"])
        self.assertIn("mixes colours within layers", " ".join(colour_runs.words(got)))

    def test_a_tool_that_pushed_almost_nothing_does_not_count(self):
        tops = [0.2, 0.4]
        got = colour_runs.summarise(tops, {0: {0: 5.0, 1: 0.1}, 1: {0: 5.0}}, [])
        self.assertEqual((got["kind"], got["tools"]), ("one", ["T0"]))

    def test_a_layer_that_only_the_tower_touched_carries_on_the_band_before(self):
        got = colour_runs.summarise([0.2, 0.4, 0.6], {0: {0: 5.0}, 2: {1: 5.0}}, [])
        self.assertEqual(
            [(b["from"], b["to"], b["tools"]) for b in got["bands"]],
            [(1, 2, ["T0"]), (3, 3, ["T1"])],
        )

    def test_a_painted_file_with_many_bands_keeps_an_exact_count_and_a_short_list(self):
        plan = [i % 2 for i in range(colour_runs.MAX_BANDS + 40)]
        got = print_preview.build(layered(plan))["colour"]
        self.assertEqual(got["band_count"], colour_runs.MAX_BANDS + 40)
        self.assertEqual(len(got["bands"]), colour_runs.MAX_BANDS)
        self.assertTrue(got["truncated"])

    def test_the_sentence_names_the_first_bands_and_counts_the_rest(self):
        got = print_preview.build(layered([i % 2 for i in range(10)]))["colour"]
        text = colour_runs.words(got)[0]
        self.assertIn(
            "The colours change with height: T0 to layer 1 (0.2 mm), then T1 to layer 2 (0.4 mm)",
            text)
        self.assertTrue(text.endswith("and 4 more changes."))
        self.assertEqual(colour_runs.words(None), [])


class TestTheRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as dv_app
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        with urlopen(self.base + path, timeout=30) as resp:
            return json.loads(resp.read())

    def test_a_sample_answers_with_its_colours_and_words_and_an_unknown_file_with_a_reason(self):
        got = self.get("/api/print/colours?demo=1&file=hex_coaster_three_colour.gcode")
        self.assertEqual(got["colour"]["tools"], ["T0", "T1", "T2"])
        self.assertTrue(got["words"])
        got = self.get("/api/print/colours?demo=1&file=nothing_like_it.gcode")
        self.assertIn("reason", got)
        self.assertNotIn("colour", got)


if __name__ == "__main__":
    unittest.main()

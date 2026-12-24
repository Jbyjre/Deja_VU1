"""Confirm Print looking ahead: the layer a short spool runs dry on, and colours that are hard to tell apart."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DEJAVU_DATA_DIR", tempfile.mkdtemp(prefix="dejavu-ahead-"))

import file_library  # noqa: E402
import print_ahead  # noqa: E402
import print_gate  # noqa: E402
import sample_files  # noqa: E402

RED_GREEN, BLUE_YELLOW = "red-green colour blindness", "blue-yellow colour blindness"


def straight(layers=10, per_layer=10.0, more=""):
    """A file that pushes the same amount on every layer with T0, and says a minute a layer."""
    lines = ["M83"]
    for n in range(layers):
        lines += [
            f"M73 P0 R{layers - n}", ";LAYER_CHANGE", f";Z:{(n + 1) * 0.2:.1f}", ";HEIGHT:0.2",
            "T0" if not n else "", f"G1 X{10 + n} Y10 E{per_layer} F600"
        ]
    return "\n".join(lines + [more])


def short(have, need=100.0, head="T0"):
    return [{
        "toolhead": head, "status": "short", "grams_needed": need, "grams_remaining": have,
        "grams_after": have - need
    }]


class RunsDry(unittest.TestCase):
    def at(self, text, spools):
        with mock.patch.object(file_library, "read_text", return_value=text), mock.patch.object(
            file_library, "stamp", return_value=(1, id(text))
        ):
            return print_ahead.runs_dry("x.gcode", spools)

    def test_the_layer_is_the_one_the_filament_ends_in(self):
        text = straight()
        for have, layer in ((0, 1), (9, 1), (11, 2), (55, 6), (99, 10)):
            self.assertEqual(self.at(text, short(have))["T0"]["layer"], layer, have)
        got = self.at(text, short(55))["T0"]
        self.assertEqual((got["layers"], got["z"], got["minutes"]), (10, 1.2, 5))
        self.assertEqual(print_ahead.dry_words(got),
                         "around layer 6 of 10 (1.2 mm up), about 5 min in")

    def test_a_spool_two_heads_share(self):
        rows = [
            dict(short(150, 100)[0], status="ok", grams_after=50), {
                "toolhead": "T0", "status": "short", "grams_needed": 100, "grams_remaining": 150,
                "grams_after": -50
            }
        ]
        # 50 g are left for it after the first one
        self.assertEqual(self.at(straight(), rows)["T0"]["layer"], 6)

    def test_nothing_is_said_when_it_cannot_be_known(self):
        self.assertEqual(self.at(straight(), short(10, head="T2")), {})
        self.assertEqual(self.at("G1 X1 E5", short(10)), {})
        self.assertEqual(self.at(straight(more="; print_sequence = by object"), short(10)), {})
        with mock.patch.object(file_library,
                               "read_text",
                               side_effect=AssertionError("read for nothing")):
            self.assertEqual(
                print_ahead.runs_dry("x.gcode", [dict(short(200)[0], status="ok")]), {}
            )

    def test_confirm_print_says_it(self):
        name = "3dbenchy_pla.gcode"
        file_library.save(name, sample_files.build(name), origin="sample")
        self.addCleanup(file_library.delete, name)
        with mock.patch.object(print_gate.filament_inventory,
                               "estimate_for_job",
                               return_value=[
                                   dict(short(4, 8.98)[0], spool="PLA", weight_source="weighed")
                               ]):
            gate = print_gate.summary(name)
        self.assertTrue(any("runs dry around layer" in w for w in gate["warnings"]),
                        gate["warnings"])
        self.assertGreater(gate["spools"][0]["runs_dry"]["layer"], 1)


class Alike(unittest.TestCase):
    def pair(self, a, b):
        got = print_ahead.alike([("T0", a), ("T1", b)])
        return got[0]["eyes"] if got else "apart"

    def test_known_pairs(self):
        self.assertEqual(self.pair("#ff0000", "#00aa00"), [RED_GREEN])
        self.assertEqual(self.pair("#ffff00", "#ffffff"), [BLUE_YELLOW])
        self.assertIsNone(self.pair("#111111", "#1c1c1e"))
        for apart in (("#000000", "#ffffff"), ("#0000ff", "#ffff00"), ("#F26A1B", "#1C1C1E")):
            self.assertEqual(self.pair(*apart), "apart", apart)

    def test_the_same_colour_twice_is_on_purpose(self):
        self.assertEqual(self.pair("#FF0000", "#ff0000"), "apart")

    def test_missing_colours_are_left_out(self):
        self.assertEqual(print_ahead.alike([("T0", None), ("T1", "#12"), ("T2", "#00aa00")]), [])

    def test_greys_look_the_same_to_every_eye(self):
        for _name, matrix in print_ahead._EYES:
            for row in matrix:
                self.assertAlmostEqual(sum(row), 1.0, places=5)

    def test_the_words(self):
        words = [
            print_ahead.alike_words(p)
            for p in print_ahead.alike(
                [("T0", "#ff0000"), ("T1", "#00aa00"), ("T3", "#111111"), ("T2", "#1c1c1e")]
            )
        ]
        self.assertIn(
            "T0 (red) and T1 (green) look much alike to someone with red-green colour blindness",
            words)
        self.assertTrue(
            any(
                w.startswith("T3 (#111111) and T2 (#1c1c1e) look much alike in this file")
                for w in words
            ),
            words,
        )


if __name__ == "__main__":
    unittest.main()

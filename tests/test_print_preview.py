"""
The print on the plate for the 3D twin (backend/print_preview.py): the
outside walls of every layer, per toolhead, from the file's own G-code.
"""

import os
import sys
import time
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mock_moonraker      # noqa: E402
import moonraker_client as mc      # noqa: E402
import print_preview       # noqa: E402
import sample_files        # noqa: E402
from fake_moonraker import FakeMoonraker   # noqa: E402


def decode(path, unit=0.01):
    """[layer, object, x0, y0, dx, dy, ...] back to points in millimetres."""
    x, y, pts = path[2] * unit, path[3] * unit, []
    pts.append((x, y))
    for i in range(4, len(path), 2):
        x += path[i] * unit
        y += path[i + 1] * unit
        pts.append((x, y))
    return pts


_E = [0.0]


def square(x, y, size, z, kind, loops=1):
    """One layer of one feature as G-code: a square outline, `loops` times (absolute E, so it keeps rising)."""
    lines = [f";TYPE:{kind}", f"G1 Z{z:.2f} F600", f"G1 X{x} Y{y} F6000"]
    for _ in range(loops):
        for dx, dy in ((size, 0), (0, size), (-size, 0), (0, -size)):
            x += dx
            y += dy
            _E[0] += 0.5
            lines.append(f"G1 X{x} Y{y} E{_E[0]:.2f} F1800")
    return lines


def file_with(*layers):
    return "\n".join(["G90", "M82", "G92 E0"] + [line for layer in layers for line in layer]) + "\n"


class TestKindsOfExtrusion(unittest.TestCase):
    def three_layers(self, **names):
        out = []
        for n in range(3):
            z = 0.2 * (n + 1)
            out.append(square(100, 100, 20, z, names.get("wall", "Outer wall"))
                       + square(102, 102, 16, z, "Inner wall")
                       + square(104, 104, 12, z, "Sparse infill", loops=3)
                       + square(60, 60, 10, z, names.get("support", "Support"))
                       + square(180, 60, 12, z, names.get("tower", "Prime tower")))
        return file_with(*out)

    def test_supports_and_the_prime_tower_are_drawn_and_what_is_inside_the_part_is_not(self):
        p = print_preview.build(self.three_layers())
        entry = p["tools"]["T0"]
        self.assertEqual(len(entry["walls"]), 3)
        self.assertEqual(len(entry["support"]), 3)
        self.assertEqual(len(entry["tower"]), 3)
        self.assertEqual(len(entry["support_t"]), 3)
        self.assertEqual(p["kinds"], {
            "wall": p["kinds"]["wall"], "support": p["kinds"]["support"],
            "tower": p["kinds"]["tower"]
        })
        self.assertEqual(entry["fill"], [])
        self.assertFalse(p["simplified"])

    def test_each_slicers_names_are_recognised(self):
        for names in (
            {"support": "Support material", "tower": "Wipe tower", "wall": "External perimeter"},
            {"support": "Support interface", "tower": "Prime tower", "wall": "Outer wall"},
            {"support": "SUPPORT", "tower": "PRIME-TOWER", "wall": "WALL-OUTER"},
        ):
            entry = print_preview.build(self.three_layers(**names))["tools"]["T0"]
            self.assertEqual(
                [len(entry["walls"]), len(entry["support"]), len(entry["tower"])], [3, 3, 3], names
            )

    def test_a_support_sits_at_its_own_place_and_height(self):
        p = print_preview.build(self.three_layers())
        path = p["tools"]["T0"]["support"][0]
        xs = [pt[0] for pt in decode(path)]
        ys = [pt[1] for pt in decode(path)]
        self.assertAlmostEqual(min(xs), 60, delta=0.05)
        self.assertAlmostEqual(max(ys), 70, delta=0.05)
        self.assertAlmostEqual(p["layers"][path[0]]["z"], 0.2, places=3)

    def test_a_file_without_tags_keeps_every_move_as_a_wall(self):
        lines = [
            "G90", "M82", "G92 E0", "G1 Z0.2 F600", "G1 X10 Y10 F6000", "G1 X30 Y10 E1 F1800",
            "G1 X30 Y30 E2"
        ]
        p = print_preview.build("\n".join(lines) + "\n")
        self.assertFalse(p["tagged"])
        self.assertEqual(len(p["tools"]["T0"]["walls"]), 1)
        self.assertNotIn("support", p["tools"]["T0"])

    def test_a_kind_over_its_budget_is_thinned_then_left_out_and_the_reply_says_so(self):
        old = print_preview.MAX_SUPPORT_POINTS
        try:
            # three layers of four corners each cannot fit
            print_preview.MAX_SUPPORT_POINTS = 5
            p = print_preview.build(self.three_layers())
        finally:
            print_preview.MAX_SUPPORT_POINTS = old
        self.assertTrue(p["simplified"])
        self.assertNotIn("support", p["tools"]["T0"])
        self.assertNotIn("support", p["kinds"])
        self.assertEqual(len(p["tools"]["T0"]["tower"]), 3)         # the other kinds are untouched

    def test_a_kind_that_thins_to_fit_stays_and_is_marked_simplified(self):
        points = []
        for n in range(3):
            z = 0.2 * (n + 1)
            # a long zig-zag a third of a millimetre deep: the finest tolerance keeps every point, a looser one drops most of them
            line = [";TYPE:Support", f"G1 Z{z:.2f} F600", "G1 X10 Y10 F6000"]
            for k in range(1, 400):
                _E[0] += 0.01
                line.append(f"G1 X{10 + k * 0.1:.1f} Y{10 + (k % 2) * 0.3:.2f} E{_E[0]:.2f} F1800")
            points.append(line)
        old = print_preview.MAX_SUPPORT_POINTS
        try:
            print_preview.MAX_SUPPORT_POINTS = 150
            p = print_preview.build(file_with(*points))
        finally:
            print_preview.MAX_SUPPORT_POINTS = old
        self.assertTrue(p["simplified"])
        self.assertIn("support", p["tools"]["T0"])
        self.assertLessEqual(p["kinds"]["support"], 150)


class TestBuild(unittest.TestCase):
    def test_the_two_colour_benchies_come_in_both_heads(self):
        p = print_preview.build(sample_files.two_colour_benchy_pair_gcode())
        self.assertEqual(len(p["layers"]), 240)
        self.assertEqual(sorted(p["tools"]), ["T0", "T1"])
        self.assertEqual(p["objects"], ["3DBENCHY.STL_ID_0_COPY_0", "3DBENCHY.STL_ID_0_COPY_1"])
        # Below the deck the first boat is T0 (orange hull); above it, T1 (black cabin).
        deck = sample_files.TWO_COLOUR_DECK_MM
        for tool, below, above in (("T0", 0, 1), ("T1", 1, 0)):
            objs_low = {w[1] for w in p["tools"][tool]["walls"] if p["layers"][w[0]]["z"] <= deck}
            objs_high = {w[1] for w in p["tools"][tool]["walls"] if p["layers"][w[0]]["z"] > deck}
            self.assertEqual(objs_low, {below}, tool)
            self.assertEqual(objs_high, {above}, tool)
        self.assertLess(p["points"], print_preview.MAX_WALL_POINTS + print_preview.MAX_FILL_POINTS)

    def test_the_timeline_says_when_the_nozzle_lays_plastic(self):
        # A wall (10 mm at 60 mm/s: 1/6 s), a travel of 10 mm, then a second wall: two stretches of extrusion.
        text = "\n".join([
            "G90", "M83", "T0", "G1 Z0.2 F600", ";TYPE:Outer wall", "G1 X10 Y10 F3600",
            "G1 X20 Y10 E1", "G1 X30 Y10", "G1 X40 Y10 E1", ""
        ])
        runs = print_preview.build(text)["timeline"]["extrusion"]
        self.assertEqual(len(runs), 4)
        gap1, run1, gap2, run2 = runs
        self.assertAlmostEqual(run1, 167, delta=2)
        self.assertAlmostEqual(gap2, 167, delta=2)       # the travel in between
        self.assertAlmostEqual(run2, 167, delta=2)
        self.assertGreaterEqual(gap1, 0)

    def test_extrusion_of_every_feature_counts_not_only_the_drawn_walls(self):
        text = "\n".join([
            "G90", "M83", "G1 Z0.2", ";TYPE:Outer wall", "G1 X10 Y10 F3600", "G1 X20 Y10 E1",
            ";TYPE:Sparse infill", "G1 X30 Y10 E1", ""
        ])
        walls = print_preview.build(text)
        self.assertEqual(len(walls["tools"]["T0"]["walls"]), 1)        # the infill isn't drawn...
        self.assertEqual(walls["tools"]["T0"]["fill"], [])
        # ...but it is extruding: joined
        self.assertAlmostEqual(walls["timeline"]["extrusion"][1], 333, delta=3)

    def test_a_very_long_print_keeps_the_extrusion_list_small(self):
        lines = ["G90", "M83", "G1 Z0.2", ";TYPE:Outer wall", "G1 X0 Y0 F6000"]
        for i in range(print_preview.MAX_EXTRUSION_RUNS + 500):
            lines += [
                f"G1 X{(i % 2) * 10 + 5} Y0 E1", f"G1 X{(i % 2) * 10 + 5} Y{(i + 1) * 0.001:.3f}"
            ]
        runs = print_preview.build("\n".join(lines))["timeline"]["extrusion"]
        self.assertLessEqual(len(runs) // 2, print_preview.MAX_EXTRUSION_RUNS)

    def test_lines_are_read_one_at_a_time_exactly_as_split_gives_them(self):
        for text in ("", "a", "a\n", "a\n\nb", "\n\n", "é\nb\n"):
            self.assertEqual(list(print_preview._iter_lines(text)), text.split("\n"), repr(text))

    def test_walls_stay_on_the_boats(self):
        p = print_preview.build(sample_files.two_colour_benchy_pair_gcode())
        for tool in p["tools"].values():
            for path in tool["walls"]:
                for x, y in decode(path):
                    self.assertTrue(103 <= x <= 167 and 94 <= y <= 176, (x, y))

    def test_only_outer_walls_and_surfaces_of_a_tagged_file(self):
        text = "\n".join([
            "G90", "M83", "T0", "G1 Z0.2", ";TYPE:Outer wall", "G1 X10 Y10", "G1 X20 Y10 E1",
            "G1 X20 Y20 E1", ";TYPE:Inner wall", "G1 X21 Y21", "G1 X30 Y21 E1",
            ";TYPE:Sparse infill", "G1 X40 Y40 E1", ";TYPE:Top surface", "G1 X50 Y50",
            "G1 X60 Y50 E1", "G1 X70 Y70",  # a travel: never drawn
        ])
        p = print_preview.build(text)
        walls, fill = p["tools"]["T0"]["walls"], p["tools"]["T0"]["fill"]
        self.assertEqual([decode(w) for w in walls], [[(10, 10), (20, 10), (20, 20)]])
        self.assertEqual([decode(f) for f in fill], [[(50, 50), (60, 50)]])

    def test_an_untagged_file_keeps_every_extruding_move(self):
        text = "\n".join([
            "G90", "M82", "G92 E0", "G1 Z0.3", "G1 X0 Y0", "G1 X10 Y0 E1", "G1 X10 Y10 E2",
            "G1 X10 Y20 E2",  # no new plastic: a travel
            "T1", "G1 X30 Y20 E3", "G91", "G1 Z0.2", "G90", "G1 X40 Y20 E4"
        ])
        p = print_preview.build(text)
        self.assertFalse(p["tagged"])
        self.assertEqual(
            [decode(w) for w in p["tools"]["T0"]["walls"]], [[(0, 0), (10, 0), (10, 10)]]
        )
        t1 = p["tools"]["T1"]["walls"]
        self.assertEqual([round(l["z"], 2) for l in p["layers"]], [0.3, 0.5])
        self.assertEqual(
            [(w[0], decode(w)) for w in t1], [(0, [(10, 20), (30, 20)]), (1, [(30, 20), (40, 20)])]
        )

    def test_a_skipped_object_is_named(self):
        text = "\n".join([
            "M83", "EXCLUDE_OBJECT_DEFINE NAME=a_part", "G1 Z0.2",
            "EXCLUDE_OBJECT_START NAME=a_part", "G1 X1 Y1", "G1 X5 Y1 E1",
            "EXCLUDE_OBJECT_END NAME=a_part", "G1 X9 Y9 E1"
        ])
        p = print_preview.build(text)
        self.assertEqual(p["objects"], ["A_PART"])
        self.assertEqual([w[1] for w in p["tools"]["T0"]["walls"]], [0, -1])


class TestCurrentPrint(unittest.TestCase):
    def setUp(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)

    def test_the_demo_farm_draws_its_two_colour_benchies(self):
        p = print_preview.for_current()
        self.assertEqual(p["file"], "two_benchies_two_colours.gcode")
        self.assertEqual(p["source"], "sample")
        self.assertEqual(p["file_colours"], ["#F26A1B", "#1C1C1E"])
        self.assertEqual(mock_moonraker.get_printer_state()["layer"]["total"], len(p["layers"]))

    def test_an_idle_printer_has_nothing_to_draw(self):
        with mock_moonraker.use_printer("u1-garage"):
            self.assertEqual(print_preview.for_current(),
                             {"file": None, "reason": "Nothing is printing"})

    def test_a_file_nobody_holds_says_so(self):
        # there the second printer runs a file the library doesn't have
        mock_moonraker.start_in_trouble()
        self.addCleanup(mock_moonraker.start_in_trouble, False)
        with mock_moonraker.use_printer("u1-studio"):
            p = print_preview.for_current()
        self.assertEqual(p["file"], "gridfinity_bin_2x1.gcode")
        self.assertIn("isn't in the file library", p["reason"])

    def test_the_demo_head_follows_the_boat_it_prints(self):
        printer = mock_moonraker._get("u1-workshop")
        plan = printer.job["object_tools"]
        for _ in range(40):
            mock_moonraker.advance(9, "u1-workshop")
            st = mock_moonraker.get_printer_state()
            cur, layer = st["objects"]["current"], st["layer"]["current"]
            want = plan[cur][0] if layer <= plan[cur][2] else plan[cur][1]
            self.assertEqual(st["active_toolhead"], want, (cur, layer))


class TestRealPrinter(unittest.TestCase):
    """A real printer's own copy is downloaded and read (Moonraker's file download)."""

    def setUp(self):
        self.fake = FakeMoonraker()
        self.addCleanup(self.fake.close)
        self.printer = mc.MoonrakerPrinter("p1", "Test U1", self.fake.url)

    def test_the_printers_copy_is_downloaded(self):
        text = "M83\nG1 Z0.2\n;TYPE:Outer wall\nG1 X1 Y1\nG1 X9 Y1 E1\n"
        self.fake.files["sub dir/part.gcode"] = text.encode()
        self.fake.metadata["sub dir/part.gcode"] = {"size": len(text), "modified": time.time()}
        self.assertEqual(self.printer.fetch_gcode("sub dir/part.gcode", 1024).decode(), text)
        self.assertEqual(self.printer.gcode_version("sub dir/part.gcode")[0], len(text))
        with self.assertRaises(mc.PrinterCommandError):
            self.printer.fetch_gcode("not_there.gcode", 1024)
        with self.assertRaises(mc.PrinterCommandError):
            self.printer.fetch_gcode("sub dir/part.gcode", 10)        # over the size limit
        with self.assertRaises(ValueError):
            self.printer.fetch_gcode("../moonraker.conf", 1024)


if __name__ == "__main__":
    unittest.main()

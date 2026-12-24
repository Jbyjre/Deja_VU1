"""The first-layer check's pure parts: reading the first layer, tying the bed to the picture and judging pictures."""

import importlib.util
import math
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import layer_check  # noqa: E402
import layer_picture  # noqa: E402
import sample_files  # noqa: E402

TWO_BENCHIES = "two_benchies_two_colours.gcode"
ORANGE_BLACK = {"T0": "#F26A1B", "T1": "#1C1C1E"}
ORANGE_WHITE = {"T0": "#F26A1B", "T1": "#F4F4F4"}


def two_benchies():
    return layer_check.read_first_layer(sample_files.build(TWO_BENCHIES).decode().splitlines())


def by_tool(result):
    return {head["tool"]: head["verdict"] for head in result["heads"]}


def moving_head(frame, cx, cy, radius=60):
    data = bytearray(frame.data)
    for y in range(max(0, cy - radius), min(frame.height, cy + radius)):
        for x in range(max(0, cx - radius), min(frame.width, cx + radius)):
            if (x - cx) ** 2 + (y - cy) ** 2 < radius * radius:
                k = (y * frame.width + x) * 3
                data[k:k + 3] = bytes((40, 40, 44))
    return layer_picture.Frame(frame.width, frame.height, data)


class Colours(unittest.TestCase):
    def test_ciede2000_matches_the_published_test_pairs(self):
        # Sharma, Wu and Dalal, "The CIEDE2000 color-difference formula", table 1, pairs 1 to 4.
        pairs = [((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
                 ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
                 ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
                 ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000)]
        for first, second, expected in pairs:
            self.assertAlmostEqual(layer_check.de2000(first, second), expected, places=4)

    def test_only_gross_colour_differences_count(self):
        lab = layer_check.lab
        wrong = layer_check.colour_is_wrong
        # red file, blue plastic
        self.assertTrue(wrong(lab((220, 30, 30)), lab((30, 90, 200))))
        # white file, black plastic
        self.assertTrue(wrong(lab((240, 240, 240)), lab((20, 20, 22))))
        # the same orange under other light
        self.assertFalse(wrong(lab((242, 106, 27)), lab((230, 100, 40))))
        self.assertFalse(wrong(lab((240, 240, 240)), lab((180, 176, 170))))     # white, dimmed
        # white in a very dim picture
        self.assertFalse(wrong(lab((240, 240, 240)), lab((45, 45, 45)), 12))


class FirstLayer(unittest.TestCase):
    ORCA = """; plate
M83
G90
;LAYER_CHANGE
;Z:0.2
;TYPE:Skirt
G1 X10 Y10 F9000
G1 X60 Y10 E2
;TYPE:Outer wall
;WIDTH:0.5
; printing object cube id:0 copy 0
G1 X100 Y100 F9000
G1 X120 Y100 E1
G3 X130 Y110 I0 J10 E0.6
; stop printing object cube id:0 copy 0
T1
;TYPE:Prime tower
G1 X200 Y200 F9000
G1 X240 Y200 E2
;TYPE:Inner wall
EXCLUDE_OBJECT_START NAME=ring
G91
G1 X0 Y10 F9000
G1 X-20 Y0 E1
G90
EXCLUDE_OBJECT_END NAME=ring
;LAYER_CHANGE
G1 X5 Y5 F9000
G1 X250 Y5 E9
"""

    def test_reads_only_the_first_layer_and_leaves_out_what_the_camera_should_not_judge(self):
        first = layer_check.read_first_layer(self.ORCA.splitlines())
        self.assertEqual(first["tools"], [0, 1])
        self.assertIn((110, 100), first["cells"][0])
        # the skirt is painted but not sampled
        self.assertNotIn((30, 10), first["cells"][0])
        self.assertIn((30, 10), first["paint"])
        self.assertNotIn((220, 200), first["cells"][1])         # the prime tower mixes colours
        # a relative move inside an excluded object
        self.assertIn((230, 210), first["cells"][1])
        self.assertNotIn((100, 5), first["paint"])              # layer two is never read
        self.assertIn((130, 110), first["cells"][0])            # the end of the arc
        self.assertIn((127, 103), first["cells"][0])            # and its middle
        self.assertEqual({key[1] for key in first["parts"]}, {"cube", "ring"})

    def test_cura_layer_comments(self):
        text = ";LAYER:0\nG90\nM82\n;TYPE:WALL-OUTER\nG1 X10 Y10\nG1 X40 Y10 E1\n;LAYER:1\nG1 X40 Y60 E2\n"
        first = layer_check.read_first_layer(text.splitlines())
        self.assertIn((25, 10), first["cells"][0])
        self.assertNotIn((40, 40), first["paint"])

    def test_says_why_it_cannot_read_a_file(self):
        self.assertIn("layer",
                      layer_check.read_first_layer(["G1 X1 Y1 E1", "G1 X9 Y1 E2"])["reason"])
        only_support = [";LAYER_CHANGE", ";TYPE:Support", "G1 X10 Y10", "G1 X60 Y10 E2"]
        self.assertIn("camera", layer_check.read_first_layer(only_support)["reason"])


class Geometry(unittest.TestCase):
    def test_four_points_tie_the_bed_to_the_picture(self):
        bed = [(0, 0), (270, 0), (270, 270), (0, 270)]
        picture = [(0.13, 0.93), (0.87, 0.93), (0.73, 0.2), (0.27, 0.2)]
        h = layer_check.homography(bed, picture)
        for (x, y), (u, v) in zip(bed, picture):
            got = layer_check.project(h, x, y)
            self.assertAlmostEqual(got[0], u, places=6)
            self.assertAlmostEqual(got[1], v, places=6)
        middle = layer_check.project(h, 135, 135)
        self.assertAlmostEqual(middle[0], 0.5, places=3)

    def test_refuses_points_that_cannot_be_right(self):
        bed = [(45, 45), (225, 45), (225, 225), (45, 225)]
        good = [(0.3, 0.8), (0.7, 0.8), (0.65, 0.4), (0.35, 0.4)]
        self.assertIsNone(layer_check.corner_problem(bed, good))
        for bad, word in [([good[1], good[0], good[3], good[2]], "mirrored"),
                          ([good[0], good[0], good[2], good[3]], "on top"),
                          ([(0.1, 0.5), (0.3, 0.5), (0.5, 0.5), (0.7, 0.5)], "outline"),
                          ([(1.2, 0.8)] + good[1:], "outside"),
                          (good[:3], "four")]:
            self.assertIn(word, layer_check.corner_problem(bed, bad), bad)
        with self.assertRaises(ValueError):
            layer_check.homography(bed, good[::-1])


class Judging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = two_benchies()
        cls.h = layer_picture.camera()

    def judge(
        self, colours=ORANGE_BLACK, fault=None, light=(1.0, 1.0, 1.0), frames=None, heads_at=None
    ):
        frames = frames or [layer_picture.draw(self.first, colours, fault=fault, light=light)]
        return layer_check.judge(frames, self.first, self.h, colours, heads_at)

    def test_a_good_first_layer_looks_right(self):
        result = self.judge()
        self.assertEqual(result["verdict"], "ok", result["heads"])
        self.assertEqual(by_tool(result), {"T0": "ok", "T1": "ok"})
        self.assertTrue(result["dots"])
        self.assertTrue(all(0 <= u < 1 and 0 <= v < 1 for u, v, _on, _tool in result["dots"]))

    def test_it_catches_swapped_missing_and_patchy_plastic(self):
        swapped = self.judge(fault="swap")
        self.assertEqual(by_tool(swapped), {"T0": "swapped", "T1": "swapped"})
        self.assertEqual(swapped["heads"][0]["with"], "T1")
        self.assertEqual(by_tool(self.judge(fault="missing"))["T1"], "missing")
        patchy = self.judge(fault="patchy")
        self.assertEqual(by_tool(patchy)["T0"], "patchy")
        self.assertEqual(patchy["verdict"], "look")

    def test_warm_cool_and_dim_light_raise_no_false_alarm(self):
        for light in [(1.12, 1.0, 0.82), (0.86, 0.96, 1.14), (0.55, 0.55, 0.55),
                      (1.35, 1.35, 1.35)]:
            for colours in (ORANGE_BLACK, ORANGE_WHITE):
                self.assertNotEqual(
                    self.judge(colours=colours, light=light)["verdict"], "look", (light, colours))

    def test_what_it_cannot_tell_it_does_not_call_right(self):
        # Black plastic on a near black plate: nothing there looks the same as something there.
        plate = layer_picture.PLATE
        layer_picture.PLATE = (44, 44, 46)
        try:
            result = self.judge(fault="missing")
        finally:
            layer_picture.PLATE = plate
        self.assertEqual(by_tool(result)["T1"], "cannot_tell")
        self.assertEqual(result["verdict"], "cannot_tell")

    def test_a_moving_print_head_does_not_count(self):
        clean = layer_picture.draw(self.first, ORANGE_BLACK)
        frames = [
            moving_head(clean, 150, 170),
            moving_head(clean, 240, 150),
            moving_head(clean, 330, 190)
        ]
        self.assertEqual(self.judge(frames=frames)["verdict"], "ok")
        # A head resting over one part hides it, so it is neither passed nor called missing; the other part is judged.
        result = self.judge(fault="missing", heads_at=[[(128.0, 185.0)]])
        self.assertEqual(by_tool(result), {"T0": "ok", "T1": "hidden"}, result["heads"])
        self.assertEqual(result["verdict"], "cannot_tell")

    def test_a_dark_picture_says_so(self):
        result = self.judge(light=(0.04, 0.04, 0.04))
        self.assertEqual(result["verdict"], "cannot_tell")
        self.assertIn("too_dark", by_tool(result).values())

    def test_every_answer_has_a_sentence(self):
        for verdict in layer_check.BAD + ("ok", "cannot_tell", "hidden", "too_dark", "not_in_view"):
            self.assertTrue(layer_check.say("T0", "T1", verdict).endswith("."), verdict)
        for verdict in ("ok", "look", "cannot_tell"):
            self.assertIn(verdict, layer_check.HEADLINES)


def sliced_setup_shapes(shift=(4.0, -3.0)):
    """G-code that fills the setup shapes line by line, moved as a slicer would when it centres the model."""
    stl = layer_check.setup_stl()
    count = struct.unpack_from("<I", stl, 80)[0]
    tris = []
    for k in range(count):
        values = struct.unpack_from("<12f", stl, 84 + 50 * k)
        if all(abs(values[5 + 3 * c]) < 1e-6 for c in range(3)):      # the flat faces at height 0
            tris.append([(values[3 + 3 * c] + shift[0], values[4 + 3 * c] + shift[1])
                         for c in range(3)])
    lines = [";LAYER_CHANGE", "G90", "M83", ";TYPE:Bottom surface"]
    y = 0.225
    while y < 270:
        spans = []
        for tri in tris:
            xs = []
            for (ax, ay), (bx, by) in zip(tri, tri[1:] + tri[:1]):
                if (ay <= y < by) or (by <= y < ay):
                    xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
            if len(xs) >= 2:
                spans.append((min(xs), max(xs)))
        for x0, x1 in spans:
            if x1 - x0 > 0.05:
                lines += [f"G1 X{x0:.3f} Y{y:.3f} F9000", f"G1 X{x1:.3f} Y{y:.3f} E0.5"]
        y += 0.45
    return lines, count


class SetupShapes(unittest.TestCase):
    def test_the_four_shapes_are_found_where_a_slicer_puts_them(self):
        lines, count = sliced_setup_shapes()
        stl = layer_check.setup_stl()
        self.assertEqual(len(stl), 84 + 50 * count)
        first = layer_check.read_first_layer(lines)
        points = layer_check.setup_points(first)
        self.assertIsNotNone(points)
        expected = [(45, 45), (225, 45), (225, 225), (45, 225)]   # square, circle, triangle, ring
        for (px, py), (ex, ey) in zip(points, expected):
            self.assertLess(math.dist((px, py), (ex + 4.0, ey - 3.0)), 3.0, points)

    def test_other_prints_are_not_mistaken_for_the_setup_shapes(self):
        self.assertIsNone(layer_check.setup_points(two_benchies()))


class BenchSlice(unittest.TestCase):
    def test_no_false_alarm_and_no_silent_miss_in_a_slice_of_the_bench(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools",
                            "layer-check-bench.py")
        spec = importlib.util.spec_from_file_location("layer_check_bench", path)
        bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bench)
        rows = bench.run(colours={
            k: bench.COLOURS[k] for k in ("orange and black", "red and blue")
        },
                         lights={k: bench.LIGHTS[k] for k in ("neutral", "warm", "very dim")},
                         plates={k: bench.PLATES[k] for k in ("dark textured", "mid grey")})
        self.assertEqual(len(rows), 48)
        self.assertEqual([r for r in rows if r[4] in ("false alarm", "silent miss")], [])


class PracticePictures(unittest.TestCase):
    def test_png_is_a_real_png(self):
        png = layer_picture.draw(two_benchies(), ORANGE_BLACK, width=96, height=54).png()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (96, 54))


if __name__ == "__main__":
    unittest.main()

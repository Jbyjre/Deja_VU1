"""Smooth edges: rounded boxes, outlines and circles on the printer's canvas cover exactly the area they should, at whole and
fractional positions, and stay inside their box and the clip."""

import math
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas   # noqa: E402

W, H = 140, 110


def blank():
    cv = canvas.Canvas(W, H, "rgbx")
    cv.fill(0, 0, W, H, (0, 0, 0))
    return cv


def total(cv):
    return sum(cv.get(x, y)[0] / 255.0 for y in range(H) for x in range(W))


class RoundedBoxes(unittest.TestCase):
    def test_the_covered_area_is_the_shapes_exact_area(self):
        for x, y, w, h, r in [(10, 10, 60, 40, 14), (10.25, 10.5, 60, 40, 14),
                              (10.75, 10.25, 61, 31, 15), (10, 10, 30, 12, 0),
                              (10.25, 10.75, 33, 33, 16), (20.5, 20.5, 90, 70, 22),
                              (5.5, 5.5, 9, 9, 4), (8, 8, 124, 48, 24)]:
            cv = blank()
            cv.rrect(x, y, w, h, r, (255, 255, 255))
            r2 = max(0, min(r, (w - 1) // 2, (h - 1) // 2))
            exact = w * h - (4 - math.pi) * r2 * r2
            self.assertAlmostEqual(total(cv) / exact, 1.0, delta=0.012, msg=(x, y, w, h, r))

    def test_nothing_is_drawn_outside_the_box_and_the_corners_are_symmetric(self):
        cv = blank()
        cv.rrect(20, 20, 50, 40, 12, (255, 255, 255))
        for y in range(H):
            for x in range(W):
                if cv.get(x, y)[0] and not (20 <= x < 70 and 20 <= y < 60):
                    self.fail("a pixel outside the box at %s,%s" % (x, y))
        for i in range(12):
            for j in range(12):
                self.assertEqual(cv.get(20 + i, 20 + j), cv.get(69 - i, 20 + j))
                self.assertEqual(cv.get(20 + i, 20 + j), cv.get(20 + i, 59 - j))

    def test_a_card_glides_by_fractions_of_a_pixel(self):
        edges = []
        for k in range(5):
            cv = blank()
            cv.rrect(20 + k * 0.25, 20, 50, 40, 12, (255, 255, 255))
            # the left edge's first column fades out as the box moves right
            edges.append(cv.get(20, 40)[0])
        self.assertEqual(edges, sorted(edges, reverse=True))
        self.assertEqual((edges[0], edges[-1]), (255, 0))
        self.assertTrue(all(0 < e < 255 for e in edges[1:-1]))

    def test_a_round_end_has_no_stairs(self):
        cv = blank()
        cv.rrect(10, 10, 100, 48, 24, (255, 255, 255))
        shades = {cv.get(x, y)[0] for x in range(10, 36) for y in range(10, 58)}
        # many in-between greys along the curve, not 0 and 255 only
        self.assertGreater(len(shades), 12)

    def test_it_blends_over_what_is_there_and_respects_the_clip(self):
        cv = blank()
        cv.fill(0, 0, W, H, (100, 100, 100))
        cv.set_clip(30, 0, 40, H)
        cv.rrect(10, 10, 100, 40, 12, (200, 200, 200))
        self.assertEqual(cv.get(5, 30), (100, 100, 100))
        self.assertEqual(cv.get(50, 30), (200, 200, 200))
        self.assertEqual(cv.get(80, 30), (100, 100, 100))
        edge = cv.get(40, 10)
        self.assertTrue(100 <= edge[0] <= 200)

    def test_alpha_and_border(self):
        cv = blank()
        cv.fill(0, 0, W, H, (0, 0, 0))
        cv.rrect(10, 10, 60, 40, 10, (200, 200, 200), alpha=0.5)
        self.assertAlmostEqual(cv.get(40, 30)[0], 100, delta=2)
        cv = blank()
        cv.rrect(10, 10, 60, 40, 10, (50, 50, 50), border=(255, 255, 255))
        self.assertEqual(cv.get(40, 10)[0], 255)
        self.assertEqual(cv.get(10, 30)[0], 255)
        self.assertEqual(cv.get(40, 30)[0], 50)


class Outlines(unittest.TestCase):
    def test_a_ring_covers_the_area_between_two_rounded_boxes(self):
        for thick in (1, 2, 3):
            cv = blank()
            cv.outline(10.25, 10, 60, 40, 14, (255, 255, 255), thick)
            outer = 60 * 40 - (4 - math.pi) * 14 * 14
            iw, ih, ir = 60 - 2 * thick, 40 - 2 * thick, 14 - thick
            inner = iw * ih - (4 - math.pi) * ir * ir
            self.assertAlmostEqual(total(cv) / (outer - inner), 1.0, delta=0.03, msg=thick)

    def test_the_middle_of_a_ring_stays_empty(self):
        cv = blank()
        cv.outline(10, 10, 60, 40, 14, (255, 255, 255), 2)
        self.assertEqual(cv.get(40, 30)[0], 0)
        self.assertEqual(cv.get(40, 10)[0], 255)


class CirclesAndLines(unittest.TestCase):
    def test_a_circle_and_a_ring_are_smooth_and_the_right_size(self):
        cv = blank()
        cv.disc(40, 40, 20, (255, 255, 255))
        self.assertAlmostEqual(total(cv), math.pi * 400, delta=math.pi * 400 * 0.03)
        cv = blank()
        cv.ring_outline(40, 40, 20, (255, 255, 255), 3)
        self.assertGreater(total(cv), 2 * math.pi * 20 * 3 * 0.9)
        cv = blank()
        cv.line(10, 10, 100, 60, (255, 255, 255), 3)
        shades = {cv.get(x, y)[0] for x in range(12, 98) for y in range(8, 62)}
        self.assertGreater(len(shades), 8)           # the line's edges fade, they do not step


class FastEnough(unittest.TestCase):
    def test_a_big_card_and_a_pill_draw_in_a_millisecond_or_two(self):
        cv = canvas.Canvas(480, 320)
        start = time.time()
        for i in range(60):
            cv.rrect(10.5, 66 + i % 5, 348, 80, 14, (40, 40, 44))
            cv.rrect(300.25, 254, 124, 48, 24, (100, 230, 140))
        per = (time.time() - start) / 60 * 1000
        self.assertLess(per, 8.0, "%.2f ms for one card and one pill" % per)


if __name__ == "__main__":
    unittest.main()

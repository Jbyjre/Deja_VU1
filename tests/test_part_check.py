"""part_check: what a model's triangles say about it (size, volume, weight if solid, closed or not)."""

import math
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))

import part_check  # noqa: E402

FACES = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3),
         (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]


def box(w=10.0, d=20.0, h=30.0, x=0.0, flip=False):
    corners = [(x + cx * w, cy * d, cz * h) for cz in (0, 1) for cy in (0, 1) for cx in (0, 1)]
    tris = [tuple(corners[i] for i in face) for face in FACES]
    return [(a, c, b) for a, b, c in tris] if flip else tris


def sphere(radius=10.0, rings=24, around=48):
    def point(i, j):
        lat = math.pi * i / rings
        lon = 2 * math.pi * (j % around) / around
        return (radius * math.sin(lat) * math.cos(lon), radius * math.sin(lat) * math.sin(lon),
                radius * math.cos(lat))
    tris = []
    for i in range(rings):
        for j in range(around):
            a, b, c, d = point(i, j), point(i, j + 1), point(i + 1, j + 1), point(i + 1, j)
            if i > 0:
                tris.append((a, b, d))
            if i < rings - 1:
                tris.append((b, c, d))
    return tris


class TestSizeVolumeWeight(unittest.TestCase):
    def test_a_box_is_measured_exactly(self):
        facts = part_check.check(box())
        self.assertEqual(facts["size_mm"], [10, 20, 30])
        self.assertEqual(facts["volume_cm3"], 6.0)
        self.assertEqual(facts["area_cm2"], 22.0)
        self.assertEqual(facts["triangles"], 12)
        self.assertTrue(facts["checked"])

    def test_weight_is_volume_times_the_density_of_the_material(self):
        self.assertEqual(part_check.check(box())["weight_g"], round(6.0 * 1.24, 1))
        petg = part_check.check(box(), "PETG")
        self.assertEqual((petg["material"], petg["weight_g"]), ("PETG", round(6.0 * 1.27, 1)))
        self.assertEqual(part_check.check(box(), "petg-cf")["material"], "PETG")
        self.assertEqual(part_check.check(box(), "unobtainium")["material"], "PLA")

    def test_a_sphere_is_close_to_the_formula_and_a_little_under(self):
        facts = part_check.check(sphere(10.0))
        exact = 4.0 / 3.0 * math.pi * 10.0 ** 3 / 1000.0
        self.assertLess(facts["volume_cm3"], exact)
        self.assertGreater(facts["volume_cm3"], exact * 0.98)
        self.assertTrue(facts["watertight"], facts["verdict"])
        self.assertEqual(facts["pieces"], 1)

    def test_a_model_far_from_the_origin_measures_the_same(self):
        moved = [tuple((x + 5000.0, y - 3000.0, z + 777.0) for x, y, z in t) for t in box()]
        self.assertEqual(part_check.check(moved)["volume_cm3"], 6.0)

    def test_the_density_table_lists_the_materials(self):
        table = part_check.density_table()
        self.assertEqual(table["PLA"], 1.24)
        self.assertIn("PETG", table)

    def test_an_empty_model_says_so(self):
        facts = part_check.check([])
        self.assertFalse(facts["checked"])
        self.assertIn("no triangles", facts["why"])


class TestClosedOrNot(unittest.TestCase):
    def test_a_box_is_closed_and_ready(self):
        facts = part_check.check(box())
        self.assertTrue(facts["watertight"])
        self.assertEqual((facts["open_edges"], facts["non_manifold_edges"],
                          facts["wrong_way_edges"], facts["pieces"]), (0, 0, 0, 1))
        self.assertIn("ready to slice", facts["verdict"])

    def test_a_missing_face_is_an_open_gap(self):
        facts = part_check.check(box()[:-1])
        self.assertFalse(facts["watertight"])
        self.assertEqual(facts["open_edges"], 3)
        self.assertIn("3 open edges", facts["verdict"])

    def test_one_open_edge_is_singular_in_words(self):
        self.assertIn("1 open edge ", part_check.verdict({"checked": True, "open_edges": 1}))

    def test_a_turned_around_face_is_closed_but_flagged(self):
        tris = box()
        tris[3] = (tris[3][0], tris[3][2], tris[3][1])
        facts = part_check.check(tris)
        self.assertTrue(facts["watertight"])
        self.assertEqual(facts["wrong_way_edges"], 3)
        self.assertIn("point opposite ways", facts["verdict"])

    def test_a_box_turned_inside_out_is_closed_and_said_to_be(self):
        facts = part_check.check(box(flip=True))
        self.assertTrue(facts["watertight"])
        self.assertTrue(facts["inside_out"])
        self.assertIn("inside out", facts["verdict"])
        # the size is the size either way round
        self.assertEqual(facts["volume_cm3"], 6.0)

    def test_two_boxes_apart_are_two_pieces(self):
        facts = part_check.check(box() + box(x=50.0))
        self.assertEqual(facts["pieces"], 2)
        self.assertIn("2 separate pieces", facts["verdict"])

    def test_a_doubled_face_is_shared_by_three(self):
        facts = part_check.check(box() + [box()[0]])
        self.assertEqual(facts["non_manifold_edges"], 3)
        self.assertFalse(facts["watertight"])

    def test_a_sliver_with_no_area_is_counted_and_ignored(self):
        a = (1.0, 2.0, 3.0)
        facts = part_check.check(box() + [(a, a, (4.0, 5.0, 6.0))])
        self.assertEqual(facts["degenerate_triangles"], 1)
        self.assertTrue(facts["watertight"])
        self.assertEqual(facts["pieces"], 1)

    def test_corners_a_micron_apart_are_one_corner(self):
        tris = [
            tuple((x + 0.0004, y, z) if (x, y, z) == (0.0, 0.0, 0.0) and k == 1 else (x, y, z)
                  for k, (x, y, z) in enumerate(t))
            for t in box()
        ]
        self.assertTrue(part_check.check(tris)["watertight"])

    def test_a_huge_model_gets_its_size_and_weight_but_not_the_edge_count(self):
        with patch.object(part_check, "MAX_FULL_CHECK", 6):
            facts = part_check.check(box())
        self.assertFalse(facts["checked"])
        self.assertEqual(facts["volume_cm3"], 6.0)
        self.assertNotIn("watertight", facts)
        self.assertIn("not counted", facts["why"])
        self.assertEqual(part_check.verdict(facts), facts["why"])


if __name__ == "__main__":
    unittest.main()

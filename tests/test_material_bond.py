"""
Which materials bond: the table against Snapmaker's page row by row, the rules that follow from it, and Confirm Print's one sentence per
weak pair. Advice only. The separate prime tower per material group is not built (see backend/material_bond.py), so nothing here claims it.
    python3 -m unittest tests.test_material_bond
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))

import material_bond  # noqa: E402

# Snapmaker's matrix as printed on its U1 FAQ page (https://wiki.snapmaker.com/en/FAQ/u1, read 11 December 2026): columns PLA PETG TPU PET ABS ASA PC PA.
PAGE = {
    "PLA": ["/", "-", "-", "-", "-", "-", "+", "-"],
    "PETG": ["-", "/", "+", "+", "+", "+", "+", "-"],
    "TPU": ["-", "+", "/", "+", "-", "-", "-", "-"],
    "PET": ["-", "+", "+", "/", "+", "+", "+", "-"],
    "ABS": ["-", "+", "-", "+", "/", "+", "+", "+"],
    "ASA": ["-", "+", "-", "+", "+", "/", "+", "+"],
    "PC": ["+", "+", "-", "+", "+", "+", "/", "+"],
    "PA": ["-", "-", "-", "-", "+", "+", "+", "/"],
}


class TestTheTable(unittest.TestCase):
    def test_every_row_is_the_pages_row(self):
        self.assertEqual(material_bond.ORDER,
                         ("PLA", "PETG", "TPU", "PET", "ABS", "ASA", "PC", "PA"))
        for name, cells in PAGE.items():
            self.assertEqual(list(material_bond.MATRIX[name]), cells, name)
        self.assertEqual(set(material_bond.MATRIX), set(PAGE))

    def test_the_table_is_symmetric_and_the_diagonal_is_empty(self):
        for a in material_bond.ORDER:
            for b in material_bond.ORDER:
                self.assertEqual(material_bond.MATRIX[a][material_bond.ORDER.index(b)],
                                 material_bond.MATRIX[b][material_bond.ORDER.index(a)], (a, b))
            self.assertEqual(material_bond.MATRIX[a][material_bond.ORDER.index(a)], "/")

    def test_sixteen_pairs_bond_strongly_and_twelve_are_bondable(self):
        levels = [
            material_bond.level(a, b)
            for i, a in enumerate(material_bond.ORDER)
            for b in material_bond.ORDER[i + 1:]
        ]
        self.assertEqual((levels.count("strong"), levels.count("bondable"), len(levels)),
                         (16, 12, 28))

    def test_the_source_names_the_page_and_the_day_it_was_read(self):
        self.assertEqual(material_bond.SOURCE["url"], "https://wiki.snapmaker.com/en/FAQ/u1")
        self.assertEqual(material_bond.SOURCE["read"], "11 December 2026")


class TestTheRules(unittest.TestCase):
    def test_names_the_table_holds_and_the_pa_fibre_grades_the_page_includes(self):
        for name, want in (("PLA", "PLA"), (" petg ", "PETG"), ("PA-CF", "PA"), ("PA GF", "PA"),
                           ("pa-gf", "PA"), ("PACF", "PA")):
            self.assertEqual(material_bond.family(name), want, name)

    def test_everything_else_gets_no_statement_rather_than_a_guess(self):
        for name in ("PVA", "PCTG", "PLA CF", "PETG CF", "PA6 CF", "PLA+", "", None, "TPU 95A",
                     "nylon"):
            self.assertIsNone(material_bond.family(name), name)

    def test_levels_for_known_pairs_either_way_round(self):
        self.assertEqual(material_bond.level("PLA", "PC"), "strong")
        self.assertEqual(material_bond.level("PC", "PLA"), "strong")
        self.assertEqual(material_bond.level("PLA", "PETG"), "bondable")
        self.assertEqual(material_bond.level("PA-CF", "ABS"), "strong")
        self.assertEqual(material_bond.level("PLA", "PLA"), "same")
        self.assertIsNone(material_bond.level("PLA", "PVA"))
        self.assertIsNone(material_bond.level(None, "PLA"))

    def test_a_plate_lists_each_pair_once_and_names_the_materials_it_cannot_rate(self):
        got = material_bond.check(["PLA", "PETG", "PLA", "PVA", "pla", ""])
        self.assertEqual(got["pairs"], [{"a": "PLA", "b": "PETG", "level": "bondable"}])
        self.assertEqual(got["unknown"], ["PVA"])
        self.assertEqual(got["source"], material_bond.SOURCE)
        self.assertEqual(material_bond.check(None)["pairs"], [])
        self.assertEqual(material_bond.check(["PLA"])["pairs"], [])

    def test_only_a_weak_pair_gets_a_sentence(self):
        self.assertEqual(material_bond.notes(["PETG", "PET"]), [])            # strong
        self.assertEqual(material_bond.notes(["PLA", "PVA"]), [])             # not in the table
        self.assertEqual(material_bond.notes(["PLA"]), [])
        said = material_bond.notes(["PLA", "PETG", "PC"])
        # PLA with PETG is bondable; PLA with PC and PETG with PC are strong
        self.assertEqual(len(said), 1)
        self.assertTrue(
            said[0].startswith("PLA and PETG bond weakly (Snapmaker rates the pair Bondable)"))
        self.assertIn("Beam Interlocking in Snapmaker Orca", said[0])


class TestConfirmPrint(unittest.TestCase):
    def test_the_gate_says_it_once_for_a_weak_pair_and_never_blocks(self):
        import print_gate
        rows = [{"toolhead": "T0", "expected_material": "PLA"},
                {"toolhead": "T1", "expected_material": "PETG"}]
        state = {
            "toolheads": {"T0": {"filament_material": "PLA"}, "T1": {"filament_material": "PETG"}}
        }
        got = print_gate._bond_notes(rows, state)
        self.assertEqual(len(got["notes"]), 1)
        self.assertEqual(got["bonding"]["pairs"], [{"a": "PLA", "b": "PETG", "level": "bondable"}])

    def test_a_file_that_names_no_material_is_judged_by_what_its_heads_hold(self):
        import print_gate
        rows = [{"toolhead": "T0"}, {"toolhead": "T2", "prints_on": "T3"}]
        state = {
            "toolheads": {
                "T0": {"filament_material": "PETG"}, "T2": {"filament_material": "PLA"},
                "T3": {"filament_material": "ABS"}
            }
        }
        got = print_gate._bond_notes(rows, state)
        # T2's colour prints on T3 (ABS)
        self.assertEqual(got["bonding"]["pairs"], [{"a": "PETG", "b": "ABS", "level": "strong"}])
        self.assertEqual(got["notes"], [])


if __name__ == "__main__":
    unittest.main()

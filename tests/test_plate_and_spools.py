"""Plate advice from Snapmaker's plate tables, what each head's spool tag says, and the low-spool line."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import control_safety        # noqa: E402
import filament_inventory    # noqa: E402
import plate_advice as pa    # noqa: E402
import spool_tags            # noqa: E402
from moonraker_client_part2 import translate_state   # noqa: E402


class PlateTables(unittest.TestCase):
    def test_the_tables_hold_the_shop_pages_rows(self):
        # Read 14 December 2026 from the textured and smooth PEI plate pages for the U1.
        self.assertEqual(pa.TABLES[pa.TEXTURED]["PLA"], (25, 70, False))
        self.assertEqual(pa.TABLES[pa.TEXTURED]["PETG"], (60, 85, True))
        self.assertEqual(pa.TABLES[pa.TEXTURED]["PVA"], (45, 65, False))
        self.assertEqual(pa.TABLES[pa.SMOOTH]["PVA"], (45, 65, True))
        self.assertEqual(pa.TABLES[pa.TEXTURED]["PET-CF"], (80, 100, False))
        self.assertEqual(pa.TABLES[pa.SMOOTH]["PET-CF"], (80, 100, True))
        self.assertEqual(set(pa.TABLES[pa.TEXTURED]), set(pa.TABLES[pa.SMOOTH]))
        for plate in (pa.TEXTURED, pa.SMOOTH):
            self.assertTrue(pa.SOURCES[plate]["url"].startswith("https://shop.snapmaker.com/"))

    def test_material_words_map_to_the_tables_rows(self):
        self.assertEqual(pa.row_for("pla-cf"), "PLA")
        self.assertEqual(pa.row_for("PA6 CF"), "PA")
        self.assertEqual(pa.row_for("Nylon"), "PA")
        self.assertEqual(pa.row_for("PAHT-CF"), "PA")
        for unknown in ("PCTG", "PET", "Wood", "", None, 3):
            self.assertIsNone(pa.row_for(unknown))

    def test_glue_on_the_textured_plate(self):
        notes = pa.advice(pa.TEXTURED, ["PETG", "PLA", "PCTG"])
        self.assertEqual([n["row"] for n in notes], ["PETG", "PLA"],
                         "an unlisted material says nothing")
        self.assertTrue(notes[0]["glue"])
        self.assertIn("glue stick or liquid glue for PETG", notes[0]["say"])
        self.assertFalse(notes[1]["glue"])
        self.assertIn("needs no glue", notes[1]["say"])

    def test_the_smooth_plate_follows_the_guide_where_it_is_stricter(self):
        notes = {n["row"]: n for n in pa.advice(pa.SMOOTH, ["TPU", "PLA"])}
        self.assertTrue(notes["TPU"]["glue"])
        self.assertEqual(notes["TPU"]["source"], pa.SOURCES["guide"])
        self.assertFalse(notes["PLA"]["glue"])

    def test_the_graphic_effect_plate(self):
        notes = {n["row"]: n for n in pa.advice(pa.GRAPHIC, ["ABS", "PLA"])}
        self.assertEqual(notes["ABS"]["level"], "warn")
        self.assertIn("under 80 °C", notes["ABS"]["say"])
        self.assertEqual(notes["PLA"]["level"], "info")
        self.assertIn("No glue", notes["PLA"]["say"])

    def test_another_plate_and_repeats_say_nothing_twice(self):
        self.assertEqual(pa.advice(pa.OTHER, ["PETG"]), [])
        self.assertEqual(len(pa.advice(pa.TEXTURED, ["PETG", "PETG-CF"])), 1)

    def test_a_file_sliced_for_another_plate(self):
        self.assertEqual(pa.plate_of_file("Textured PEI Plate"), pa.TEXTURED)
        self.assertEqual(pa.plate_of_file("Smooth PEI Plate"), pa.SMOOTH)
        self.assertIsNone(pa.plate_of_file("Cool Plate"))
        info, warnings = pa.gate_lines(pa.TEXTURED, ["PLA"], "Smooth PEI Plate")
        self.assertEqual(len(info), 1)
        self.assertIn("sliced for the smooth pei plate", warnings[0])
        self.assertEqual(pa.gate_lines(pa.TEXTURED, ["PLA"], "Cool Plate")[1], [])

    def test_each_printer_keeps_its_own_plate(self):
        self.addCleanup(control_safety.set_plate, control_safety.TEXTURED)
        control_safety.set_plate(pa.SMOOTH, "u1-a")
        control_safety.set_plate(pa.GRAPHIC, "u1-b")
        self.assertEqual(control_safety.get_plate("u1-a"), pa.SMOOTH)
        self.assertEqual(control_safety.get_plate("u1-b"), pa.GRAPHIC)
        self.assertEqual(control_safety.get_plate("u1-new"), pa.GRAPHIC,
                         "the last one chosen is the default")
        with self.assertRaises(ValueError):
            control_safety.set_plate("glass", "u1-a")

    def test_the_bed_card_carries_the_glue_notes(self):
        state = {"state": "ready", "printer_id": "u1-x",
                 "toolheads": {"T0": {"filament_loaded": True, "filament_material": "PETG"}}}
        out = control_safety.bed_advice(state, pa.SMOOTH)
        self.assertEqual(out["state"], "other_plate")
        self.assertEqual(out["glue"][0]["row"], "PETG")
        self.assertTrue(out["glue"][0]["glue"])


class SpoolTags(unittest.TestCase):
    RECORD = {
        "VENDOR": "Snapmaker", "MAIN_TYPE": "PLA", "SUB_TYPE": "SnapSpeed", "RGB_1": 0xF26A1B,
        "ALPHA": 255, "HOTEND_MIN_TEMP": 190, "HOTEND_MAX_TEMP": 230, "BED_TEMP": 60,
        "WEIGHT": 1000, "DIAMETER": 175, "CARD_UID": [4, 161, 178, 195], "OFFICIAL": True
    }

    def test_a_tag_record(self):
        tag = spool_tags.from_tag(self.RECORD)
        self.assertEqual((tag["vendor"], tag["type"], tag["sub_type"]),
                         ("Snapmaker", "PLA", "SnapSpeed"))
        self.assertEqual(tag["colours"], ["#f26a1b"])
        self.assertEqual((tag["nozzle_min_c"], tag["nozzle_max_c"], tag["bed_c"]), (190, 230, 60))
        self.assertEqual(tag["weight_g"], 1000)
        self.assertEqual(tag["diameter_mm"], 1.75)
        self.assertEqual(tag["tag"], "present")

    def test_nothing_is_filled_in(self):
        self.assertIsNone(spool_tags.from_tag({}))
        self.assertIsNone(spool_tags.from_tag(None))
        tag = spool_tags.from_tag({"MAIN_TYPE": "PETG"})
        self.assertIsNone(tag["weight_g"])
        self.assertIsNone(tag["vendor"])

    def test_hostile_values_are_dropped(self):
        tag = spool_tags.from_tag({
            "VENDOR": "<script>x</script>", "MAIN_TYPE": "PLA", "RGB_1": -5, "WEIGHT": True,
            "HOTEND_MIN_TEMP": 99999, "BED_TEMP": float("nan")
        })
        self.assertIsNone(tag["vendor"])
        self.assertEqual(tag["colours"], [])
        self.assertIsNone(tag["weight_g"])
        self.assertIsNone(tag["nozzle_min_c"])
        self.assertIsNone(tag["bed_c"])

    def test_heads_from_the_printers_objects(self):
        status = {
            "filament_detect": {"info": [self.RECORD, {}, {}, {}]}, "print_task_config": {
                "filament_official": [True, False, False, False],
                "filament_sub_type": ["SnapSpeed", "Basic", "NONE", "NONE"]
            }
        }
        heads = spool_tags.for_heads(status)
        self.assertTrue(heads["T0"]["from_tag"])
        self.assertFalse(heads["T1"]["from_tag"])
        self.assertEqual(heads["T1"]["sub_type"], "Basic")
        self.assertIn("From the spool's tag: Snapmaker PLA SnapSpeed (1000 g spool",
                      spool_tags.words(heads["T0"]))
        self.assertIn("Set on the printer", spool_tags.words(heads["T1"]))
        self.assertEqual(spool_tags.for_heads({}), {})

    def test_the_state_carries_each_heads_tag(self):
        status = {
            "print_task_config": {
                "filament_exist": [True],
                "filament_type": ["PLA"],
                "filament_color_rgba": ["F26A1BFF"],
                "filament_official": [True],
            },
            "filament_detect": {"info": [self.RECORD]},
            "extruder": {"temperature": 25},
        }
        state = translate_state(status,
                                {"printer_id": "p", "name": "U1", "extruders": {"T0": "extruder"}})
        self.assertEqual(state["toolheads"]["T0"]["tag"]["weight_g"], 1000)


class LowSpools(unittest.TestCase):
    def setUp(self):
        filament_inventory.reset()
        self.addCleanup(filament_inventory.reset)

    def test_the_line_and_who_is_under_it(self):
        self.assertEqual(filament_inventory.get_low_grams(), filament_inventory.LOW_GRAMS_DEFAULT)
        a = filament_inventory.add_spool("PLA", "Red", "#ff0000", 60, "weighed", brand="Snapmaker")
        filament_inventory.add_spool("PLA", "Blue", "#0000ff", None)
        filament_inventory.add_spool("PETG", "Black", "#111111", 500)
        low = filament_inventory.low_spools()
        self.assertEqual([s["id"] for s in low], [a["id"]], "an unknown weight is never low")
        self.assertEqual(a["brand"], "Snapmaker")
        filament_inventory.set_low_grams(0)
        self.assertEqual(filament_inventory.low_spools(), [])
        for bad in (-1, 6000, "x", True, float("nan")):
            with self.assertRaises(ValueError):
                filament_inventory.set_low_grams(bad)

    def test_a_print_that_crosses_the_line_says_so_once(self):
        spool = filament_inventory.add_spool("PLA", "Red", "#ff0000", 130, "weighed")
        job = {
            "toolheads_used": ["T0"], "filament_type": "PLA", "filament_color_hex": "#ff0000",
            "filament_used_grams": 40, "filename": "a.gcode"
        }
        first = filament_inventory.deduct_after_print(job)
        self.assertEqual(first["spool_id"], spool["id"])
        self.assertIn("down to about 90 g, under your 100 g line", first["low"])
        second = filament_inventory.deduct_after_print(job)
        self.assertNotIn("low", second, "already under the line: not said again")


if __name__ == "__main__":
    unittest.main()

"""Tests for backend/file_library.py - the local print-file shelf."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "backend"))

import file_library  # noqa: E402
import sample_files  # noqa: E402


class TestLibrary(unittest.TestCase):
    def setUp(self):
        file_library.reset()

    def tearDown(self):
        file_library.reset()

    def test_samples_are_added_once_with_summaries(self):
        result = file_library.add_samples()
        self.assertEqual(len(result["added"]), len(sample_files.SAMPLES))
        self.assertEqual(file_library.add_samples()["added"], [])
        by_name = {f["name"]: f for f in result["files"]}
        cube = by_name["3dbenchy_pla.gcode"]["summary"]
        self.assertEqual(cube["preflight"], "clear")
        self.assertEqual(cube["layers"], 240)
        self.assertEqual(by_name["unsafe_example_purge_past_bed.gcode"]["summary"]["preflight"],
                         "blocked")
        self.assertEqual(by_name["spur_gear_24t.stl"]["summary"]["size_mm"], [52.0, 52.0, 8.0])

    def test_thumbnails_for_gcode_and_models(self):
        file_library.add_samples()
        for name in ("3dbenchy_pla.gcode", "spur_gear_24t.stl", "sample_bambu_studio_layout.3mf"):
            self.assertTrue(file_library.thumbnail(name).startswith(b"\x89PNG"), name)

    def test_names_are_sanitised(self):
        for bad in ("../../etc/passwd.gcode", ".hidden.gcode", "notes.txt", ""):
            with self.assertRaises(ValueError):
                file_library.save(bad, b"G1") if "/" not in bad else file_library.read_bytes(bad)
        entry = file_library.save("../sneaky.gcode", b"PRINT_START\nG1 X1 E1\n")
        self.assertEqual(entry["name"], "sneaky.gcode")

    def test_names_in_other_alphabets_never_become_the_same_file(self):
        # Every letter outside A-Z used to become "_", so кубик.stl and шарик.stl were both _____.stl and the second replaced the first.
        names = [
            "кубик.stl", "шарик.stl", "模型一.stl", "模型二.stl", "Würfel 模型.stl", "Würfel 立方.stl",
            "ΚΥΒΟΣ.3MF"
        ]
        cleaned = [file_library.clean_name(n) for n in names]
        self.assertEqual(len(set(cleaned)), len(names))
        for original, name in zip(names, cleaned):
            # a cleaned name cleans to itself
            self.assertEqual(file_library.clean_name(name), name, original)
            self.assertRegex(name, r"^[A-Za-z0-9._ ()+-]+$")
            # the same name always gives the same file
            self.assertEqual(file_library.clean_name(original), name)
            file_library.save(
                original, b"solid x\nendsolid x\n" if original.lower().endswith("stl") else b"PK")
        listed = {f["name"] for f in file_library.list_files()["files"]}
        self.assertTrue(set(cleaned) <= listed, listed)
        self.assertTrue(cleaned[0].startswith("model-") and cleaned[0].endswith(".stl"))
        # the plain part stays
        self.assertTrue(cleaned[4].startswith("Wurfel-"))
        # and the extension keeps its case
        self.assertTrue(cleaned[6].endswith(".3MF"))

    def test_accents_are_taken_off_not_turned_into_underscores(self):
        self.assertEqual(file_library.clean_name("Käse Würfel (v2).stl"), "Kase Wurfel (v2).stl")
        self.assertEqual(file_library.clean_name("Straße.gcode"), "Strasse.gcode")
        self.assertEqual(file_library.clean_name("résumé.OBJ"), "resume.OBJ")
        self.assertEqual(file_library.clean_name("plain name (1)+x.stl"), "plain name (1)+x.stl")
        self.assertEqual(file_library.clean_name("a#b&c.stl"), "a_b_c.stl")

    def test_edit_keeps_the_original_and_restores_it(self):
        file_library.add_samples()
        name = "3dbenchy_pla.gcode"
        before = file_library.read_text(name)
        line = next(i for i, l in enumerate(before.splitlines(), 1) if l.startswith("G1 "))
        result = file_library.save_edit(name, [{"kind": "comment_out", "line": line}])
        self.assertTrue(result["file"]["has_original"])
        self.assertNotEqual(file_library.read_text(name), before)
        file_library.restore_original(name)
        self.assertEqual(file_library.read_text(name), before)

    def test_recent_list_follows_opening(self):
        file_library.add_samples()
        file_library.touch("hex_coaster_three_colour.gcode", "last_opened")
        self.assertEqual(file_library.list_files()["recent"][0], "hex_coaster_three_colour.gcode")

    def test_delete(self):
        file_library.add_samples()
        file_library.delete("spur_gear_24t.stl")
        self.assertFalse(file_library.exists("spur_gear_24t.stl"))


if __name__ == "__main__":
    unittest.main()


class TestCheckedCache(unittest.TestCase):
    def setUp(self):
        file_library.reset()

    def tearDown(self):
        file_library.reset()

    def test_a_replaced_file_is_always_checked_again(self):
        safe = b"G28\nM104 S210\nM83\nG1 X100 Y100 Z0.3 E1\nG1 X120 Y100 E1\n"
        file_library.save("part.gcode", safe)
        self.assertEqual(file_library.checked("part.gcode")["preflight"]["errors"], [])
        file_library.save("part.gcode", safe + b"G1 X400 Y100 E5\n")        # replaced, now unsafe
        codes = {e["code"] for e in file_library.checked("part.gcode")["preflight"]["errors"]}
        self.assertIn("out_of_bounds", codes)

    def test_callers_cant_change_the_remembered_answer(self):
        file_library.save("part.gcode", b"G28\nM104 S210\nM83\nG1 X100 Y100 Z0.3 E1\n")
        file_library.checked("part.gcode")["preflight"]["errors"].append({"code": "tampered"})
        self.assertEqual(file_library.checked("part.gcode")["preflight"]["errors"], [])

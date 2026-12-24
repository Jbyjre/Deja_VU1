"""Tests for backend/slicer_colours.py: colour changes by height, blends and the prime tower's filament,
the plate they are saved in (plate_project.py) and the engine run that receives them (slicer_bridge.py)."""

import io
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import file_library  # noqa: E402
import material_bond  # noqa: E402
import plate_project  # noqa: E402
import process_settings  # noqa: E402
import sample_files  # noqa: E402
import slicer_bridge  # noqa: E402
import slicer_colours as sc  # noqa: E402
from test_slicer_bridge import SlicerBridgeTest  # noqa: E402

PLA4 = ["PLA", "PLA", "PLA", "PLA"]


def gcode_with(changes=(), tools_by_layer=None, top=20.0, height=0.2):
    """A small layered file: T0 throughout, with a pause or a head change at the layers named, or a tool per layer."""
    lines = ["; fake", "G28", "G90", "M83", "T0"]
    n = int(round(top / height))
    for i in range(1, n + 1):
        z = round(i * height, 3)
        lines += [";LAYER_CHANGE", f";Z:{z:g}"]
        for at, word in changes:
            if abs(at - z) < 1e-6:
                lines.append(word)
        if tools_by_layer:
            lines.append(f"T{tools_by_layer(i)}")
        lines += [f"G1 Z{z:g}", "G1 X10 Y10 E1"]
    return "\n".join(lines) + "\n"


class TheRules(unittest.TestCase):
    def test_changes_are_sorted_and_notes_cleaned(self):
        plan = sc.clean(
            {
                "changes": [{"z": 10, "kind": "head", "head": 2},
                            {"z": 5, "kind": "pause", "note": 'Load red; "now"\n'}]
            }, [1], PLA4)
        self.assertEqual([c["z"] for c in plan["changes"]], [5.0, 10.0])
        self.assertEqual(plan["changes"][0]["note"], "Load red now")

    def test_a_head_change_needs_every_object_on_one_head(self):
        with self.assertRaisesRegex(ValueError, "one head"):
            sc.clean({"changes": [{"z": 10, "kind": "head", "head": 3}]}, [1, 2], PLA4)

    def test_pauses_work_with_several_heads(self):
        plan = sc.clean({"changes": [{"z": 10, "kind": "pause"}]}, [1, 2], PLA4)
        self.assertEqual(sc.mode(plan, [1, 2]), "MultiExtruder")

    def test_a_change_to_the_head_already_printing_is_refused(self):
        with self.assertRaisesRegex(ValueError, "already prints with T0"):
            sc.clean({"changes": [{"z": 10, "kind": "head", "head": 1}]}, [1], PLA4)

    def test_two_changes_at_one_height_are_refused(self):
        with self.assertRaisesRegex(ValueError, "one change per height"):
            sc.clean({"changes": [{"z": 10, "kind": "pause"}, {"z": 10.0004, "kind": "pause"}]},
                     [1], PLA4)

    def test_heights_heads_and_counts_are_bounded(self):
        for bad in (
            {"changes": [{"z": 0, "kind": "pause"}]},
            {"changes": [{"z": 400, "kind": "pause"}]},
            {"changes": [{"z": True, "kind": "pause"}]},
            {"changes": [{"z": 5, "kind": "flip"}]},
            {"changes": [{"z": 5, "kind": "head", "head": 5}]},
            {"changes": [{"z": i + 1, "kind": "pause"} for i in range(33)]},
            {"blends": [{"a": 1, "b": 1}]},
            {"blends": [{"a": 1, "b": 2, "ratio": "5:1"}]},
            "nonsense",
        ):
            with self.assertRaises(ValueError, msg=str(bad)):
                sc.clean(bad, [1], PLA4)

    def test_blends_of_two_materials_are_refused_with_snapmakers_reason(self):
        with self.assertRaisesRegex(ValueError, "same kind"):
            sc.clean({"blends": [{"a": 1, "b": 2}]}, [1, 2], ["PLA", "PETG", "", ""])

    def test_head_changes_and_blends_cannot_share_a_plate(self):
        with self.assertRaisesRegex(ValueError, "cannot share"):
            sc.clean(
                {"changes": [{"z": 5, "kind": "head", "head": 2}], "blends": [{"a": 1, "b": 2}]},
                [1], PLA4)

    def test_an_empty_plan_is_none(self):
        self.assertIsNone(sc.clean({"changes": [], "blends": []}, [1], PLA4))
        self.assertIsNone(sc.clean(None, [1], PLA4))


class WhatTheEngineReads(unittest.TestCase):
    def test_custom_gcodes_follow_the_engines_json_shape(self):
        plan = sc.clean(
            {
                "changes": [{"z": 5, "kind": "pause", "note": "Load red"},
                            {"z": 10, "kind": "head", "head": 3}]
            }, [1], PLA4)
        got = sc.custom_gcodes(plan, [1], ["#ff0000", "#00ff00", "#0000ff", "#ffffff"])
        self.assertEqual(got["mode"], "MultiAsSingle")
        self.assertEqual(
            got["gcodes"][0], {
                "type": "PausePrint", "print_z": 5.0, "extruder": 1, "color": "Load red",
                "extra": "Load red"
            })
        self.assertEqual(
            got["gcodes"][1],
            {"type": "ToolChange", "print_z": 10.0, "extruder": 3, "color": "#0000ff", "extra": ""})
        for g in got["gcodes"]:
            self.assertEqual(set(g), {"type", "print_z", "extruder", "color", "extra"})

    def test_the_project_part_is_the_engines_xml(self):
        plan = sc.clean(
            {"changes": [{"z": 5, "kind": "pause"}, {"z": 10, "kind": "head", "head": 2}]}, [1],
            PLA4)
        root = ET.fromstring(sc.layer_xml(plan, [1], pause_gcode="M600").split("\n", 1)[1])
        self.assertEqual(root.tag, "custom_gcodes_per_layer")
        plate = root.find("plate")
        self.assertEqual(plate.find("plate_info").get("id"), "1")
        layers = plate.findall("layer")
        self.assertEqual([(x.get("top_z"), x.get("type"), x.get("gcode")) for x in layers],
                         [("5", "1", "M600"), ("10", "2", "tool_change")])
        self.assertEqual(plate.find("mode").get("value"), "MultiAsSingle")

    def test_mixed_definitions_use_the_engines_field_order(self):
        plan = sc.clean(
            {"blends": [{"a": 1, "b": 2, "ratio": "2:1"}, {"a": 3, "b": 4, "ratio": "1:1"}]},
            [1, 3], PLA4)
        rows = sc.mixed_definitions(plan).split(";")
        self.assertEqual(rows[0], "1,2,1,1,33,0,m2,u9001,112")
        self.assertEqual(rows[1], "3,4,1,1,50,0,m2,u9002,12")
        self.assertEqual([sc.blend_filament(i) for i in range(2)], [5, 6])

    def test_every_pattern_uses_only_the_two_heads(self):
        for ratio, pattern in sc.PATTERNS.items():
            self.assertTrue(set(pattern) <= {"1", "2"} and "1" in pattern and "2" in pattern, ratio)

    def test_the_prediction_mixes_light_in_proportion(self):
        self.assertEqual(sc.predict("#000000", "#ffffff", "1:1"), "#bcbcbc")
        self.assertEqual(sc.predict("#ff0000", "#ff0000", "3:1"), "#ff0000")
        self.assertIsNone(sc.predict("red", "#ffffff"))

    def test_the_new_settings_are_in_the_engines_list(self):
        for key in ("wipe_tower_x", "wipe_tower_y", "wipe_tower_filament", "interlocking_beam"):
            self.assertIn(key, process_settings.OPTIONS)
        self.assertEqual(process_settings.validate("wipe_tower_filament", 2), "2")
        with self.assertRaises(ValueError):
            process_settings.validate("wipe_tower_x", 300)


class TheTower(unittest.TestCase):
    def test_a_head_that_bonds_with_all_is_suggested(self):
        # In Snapmaker's table PLA and PC bond strongly, PLA and PETG only weakly, PETG and PC strongly.
        self.assertEqual(material_bond.level("PLA", "PC"), "strong")
        self.assertEqual(material_bond.level("PETG", "PC"), "strong")
        self.assertEqual(material_bond.level("PLA", "PETG"), "bondable")
        got = sc.tower_choice(["PLA", "PETG", "PC", ""], [1, 2, 3])
        self.assertEqual(got["head"], 3)
        self.assertIn("bonds strongly", got["why"])

    def test_one_material_or_all_strong_pairs_suggest_nothing(self):
        self.assertIsNone(sc.tower_choice(PLA4, [1, 2]))
        self.assertIsNone(sc.tower_choice(["PLA", "PC", "", ""], [1, 2]))

    def test_interlocking_is_advised_only_for_weak_pairs(self):
        self.assertTrue(sc.interlocking_advised(["PLA", "PETG", "", ""], [1, 2]))
        self.assertFalse(sc.interlocking_advised(["PLA", "PC", "", ""], [1, 2]))

    def test_the_page_gets_the_whole_table(self):
        table = material_bond.table()
        self.assertEqual(table["order"], list(material_bond.ORDER))
        for name, row in table["matrix"].items():
            self.assertEqual(len(row), len(table["order"]), name)


class ReadingTheFileBack(unittest.TestCase):
    def test_found_and_missing_changes_are_named(self):
        plan = sc.clean(
            {"changes": [{"z": 5, "kind": "pause"}, {"z": 10, "kind": "head", "head": 2}]}, [1],
            PLA4)
        found = sc.check(gcode_with([(5.0, "M600"), (10.0, "T1")]), plan)
        self.assertEqual([r["ok"] for r in found], [True, True])
        missing = sc.check(gcode_with([]), plan)
        self.assertEqual([r["ok"] for r in missing], [False, False])
        self.assertIn("did not switch to T1", missing[1]["words"])

    def test_a_blend_must_take_turns(self):
        plan = sc.clean({"blends": [{"a": 1, "b": 2, "ratio": "1:1"}]}, [1], PLA4)
        self.assertTrue(sc.check(gcode_with(tools_by_layer=lambda i: i % 2), plan)[0]["ok"])
        self.assertFalse(sc.check(gcode_with(tools_by_layer=lambda i: 0), plan)[0]["ok"])

    def test_summary_sentences(self):
        plan = sc.clean(
            {
                "changes": [{"z": 5, "kind": "pause"}, {"z": 6, "kind": "pause"}],
                "blends": [{"a": 1, "b": 2}],
            },
            [1],
            PLA4,
        )
        self.assertEqual(
            sc.summary(plan),
            "This plate asks the engine for 2 pauses for spool swaps, one blend of two heads.")


class ThePlate(unittest.TestCase):
    def setUp(self):
        self.stl = (sample_files.benchy_stl()
                    if hasattr(sample_files, "benchy_stl") else sample_files.build("3dbenchy.stl"))
        p = patch("file_library.read_bytes", side_effect=lambda n: self.stl)
        p.start()
        self.addCleanup(p.stop)
        heads = [{"toolhead": f"T{i}", "color_hex": c, "material": "PLA"}
                 for i, c in enumerate(["#ff0000", "#00ff00", "#0000ff", "#ffffff"])]
        t = patch("tool_setup.get", return_value={"heads": heads})
        t.start()
        self.addCleanup(t.stop)

    def parts(self, body):
        with zipfile.ZipFile(io.BytesIO(plate_project.build(body))) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_changes_by_height_are_written_in_the_engines_part_and_kept(self):
        parts = self.parts({"objects": [{"name": "boat.stl", "tool": 0}],
                            "colours": {"changes": [{"z": 12, "kind": "head", "head": 2}]}})
        self.assertIn(sc.LAYER_PART, parts)
        self.assertIn(b'type="2" extruder="2" color="#00ff00"', parts[sc.LAYER_PART])
        plan = json.loads(parts[sc.PLAN_PART])
        self.assertEqual(plan["heads"], [1])
        self.assertEqual(
            sc.read(
                plate_project.build({
                    "objects": [{"name": "boat.stl", "tool": 0}],
                    "colours": {"changes": [{"z": 12, "kind": "pause"}]}
                }))["changes"][0]["kind"], "pause")

    def test_a_blended_object_prints_with_the_engines_mixed_filament(self):
        parts = self.parts({
            "objects": [{"name": "boat.stl", "tool": 0, "blend": 0},
                        {"name": "boat.stl", "tool": 2}],
            "colours": {"blends": [{"a": 1, "b": 2, "ratio": "2:1"}]}
        })
        settings = parts["Metadata/model_settings.config"].decode()
        self.assertIn('<metadata key="extruder" value="5"/>', settings)
        self.assertIn('<metadata key="extruder" value="3"/>', settings)
        project = json.loads(parts["Metadata/project_settings.config"])
        self.assertEqual(project["mixed_filament_definitions"], "1,2,1,1,33,0,m2,u9001,112")
        self.assertEqual(json.loads(parts[sc.PLAN_PART])["heads"], [1, 2, 3])
        self.assertEqual(json.loads(parts["DejaVu/plate.json"])["objects"][0]["blend"], 0)

    def test_a_blend_the_plate_does_not_hold_is_refused(self):
        with self.assertRaisesRegex(ValueError, "blend the plate does not hold"):
            plate_project.build({"objects": [{"name": "boat.stl", "tool": 0, "blend": 0}]})
        with self.assertRaisesRegex(ValueError, "blend the plate does not hold"):
            plate_project.build({
                "objects": [{"name": "boat.stl", "tool": 0, "blend": 3}],
                "colours": {"blends": [{"a": 1, "b": 2}]}
            })

    def test_a_plate_without_colours_has_no_colour_parts(self):
        parts = self.parts({"objects": [{"name": "boat.stl", "tool": 0}]})
        self.assertNotIn(sc.LAYER_PART, parts)
        self.assertNotIn(sc.PLAN_PART, parts)
        self.assertNotIn("mixed_filament_definitions",
                         json.loads(parts["Metadata/project_settings.config"]))


class TheEngineRun(SlicerBridgeTest):
    def four_heads(self):
        return slicer_bridge.add_profile("U1 four heads", self.machine, self.process,
                                         [self.filament] * 4)["id"]

    def plate(self, body):
        file_library.save("boat.stl", sample_files.build("3dbenchy.stl"))
        heads = [{"toolhead": f"T{i}", "color_hex": "#ff0000", "material": "PLA"} for i in range(4)]
        with patch("tool_setup.get", return_value={"heads": heads}):
            data = plate_project.build(body)
        file_library.save("plate-colours.3mf", data)
        return "plate-colours.3mf"

    def test_changes_go_to_the_engine_and_are_read_back(self):
        self.configure()
        slicer_bridge.check()
        name = self.plate({
            "objects": [{"name": "boat.stl", "tool": 0}], "colours": {
                "changes": [{"z": 4, "kind": "pause", "note": "Load blue"},
                            {"z": 8, "kind": "head", "head": 2}]
            }
        })
        os.environ["FAKE_ORCA_GCODE"] = gcode_with([(4.0, "M600"), (8.0, "T1")], top=12.0)
        report = slicer_bridge.slice_model(name, self.four_heads())
        with open(self.args_file) as fh:
            args = json.load(fh)
        self.assertIn("--load-custom-gcodes", args)
        self.assertLess(args.index("--load-custom-gcodes"), args.index("--load-settings"))
        with open(self.args_file + ".gcodes.json") as fh:
            sent = json.load(fh)
        self.assertEqual([g["type"] for g in sent["gcodes"]], ["PausePrint", "ToolChange"])
        self.assertEqual([r["ok"] for r in report["colours"]], [True, True])
        self.assertTrue(any("one head change by height" in n for n in report["input_notes"]))

    def test_blends_reach_the_engine_in_its_process_settings(self):
        self.configure()
        slicer_bridge.check()
        name = self.plate({
            "objects": [{"name": "boat.stl", "tool": 0, "blend": 0}],
            "colours": {"blends": [{"a": 1, "b": 2, "ratio": "1:1"}]}
        })
        os.environ["FAKE_ORCA_GCODE"] = gcode_with(tools_by_layer=lambda i: i % 2, top=6.0)
        report = slicer_bridge.slice_model(name, self.four_heads())
        with open(self.args_file + ".process.json") as fh:
            process = json.load(fh)
        self.assertEqual(process["mixed_filament_definitions"], "1,2,1,1,50,0,m2,u9001,12")
        with open(self.args_file) as fh:
            self.assertNotIn("--load-custom-gcodes", json.load(fh))
        self.assertTrue(report["colours"][0]["ok"])

    def test_a_plate_without_colours_sends_nothing_extra(self):
        self.configure()
        slicer_bridge.check()
        name = self.plate({"objects": [{"name": "boat.stl", "tool": 0}]})
        report = slicer_bridge.slice_model(name, self.four_heads())
        with open(self.args_file) as fh:
            self.assertNotIn("--load-custom-gcodes", json.load(fh))
        self.assertNotIn("colours", report)


if __name__ == "__main__":
    unittest.main()

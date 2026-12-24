"""Parts kept as versions (backend/part_versions.py), what the assistant's model tools add to them, and the Slicer plan."""

import json
import os
import sys
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ai_assistant  # noqa: E402
import assistant_create  # noqa: E402
import file_library  # noqa: E402
import mesh_tools  # noqa: E402
import part_check  # noqa: E402
import modules  # noqa: E402
import part_versions  # noqa: E402
import storage  # noqa: E402
from test_ai_assistant import PRINTER, Base, act, volume  # noqa: E402
from test_part_check import box  # noqa: E402


class Clean(unittest.TestCase):
    def setUp(self):
        file_library.reset()
        part_versions.reset()
        self.addCleanup(file_library.reset)
        self.addCleanup(part_versions.reset)


class TestVersionsOfWhatTheAssistantMakes(Clean):
    def test_a_made_shape_is_version_1_of_a_new_part_with_its_figures(self):
        made = ai_assistant._make_shape("box", width=40, depth=20, height=10, name="bracket")
        self.assertEqual(made["part"]["version"], 1)
        self.assertEqual(made["part"]["part_name"], "bracket")
        self.assertEqual(made["check"]["volume_cm3"], 8.0)
        self.assertEqual(made["check"]["weight_g"], round(8.0 * 1.24, 1))
        self.assertTrue(made["check"]["watertight"])
        self.assertIn("a print uses less", made["check"]["weight_note"])

    def test_a_change_is_the_next_version_of_the_same_part_and_keeps_its_parent(self):
        v1 = ai_assistant._make_shape("box", width=40, depth=20, height=10, name="bracket")
        v2 = ai_assistant._edit_model(v1["saved_as"], scale=2)
        v3 = ai_assistant._cut_holes(v2["saved_as"], [{"x": 10, "y": 10, "diameter": 4}])
        self.assertEqual([v2["part"]["version"], v3["part"]["version"]], [2, 3])
        self.assertEqual(v1["part"]["part"], v3["part"]["part"])
        part = part_versions.listing()["parts"][0]
        self.assertEqual(
            [(v["n"], v["parent"]) for v in part["versions"]], [(1, None), (2, 1), (3, 2)]
        )
        self.assertEqual(part["current"], 3)
        self.assertEqual(part["versions"][1]["how"], "scaled x2")
        self.assertEqual(part["versions"][2]["how"], "1 hole drilled")
        self.assertEqual(part["versions"][1]["check"]["volume_cm3"], 64.0)

    def test_every_version_is_its_own_file_and_an_earlier_one_is_never_replaced(self):
        first = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="cube")
        before = file_library.read_bytes(first["saved_as"])
        second = ai_assistant._make_shape("box", width=30, depth=30, height=30, name="cube")
        self.assertNotEqual(first["saved_as"], second["saved_as"])
        self.assertTrue(second["saved_as"].endswith("-2.stl"))
        self.assertEqual(file_library.read_bytes(first["saved_as"]), before)
        # the same name: the next version of the same part
        self.assertEqual(second["part"]["part"], first["part"]["part"])

    def test_two_made_without_a_name_are_two_parts(self):
        a = ai_assistant._make_shape("box", width=10, depth=10, height=10)
        b = ai_assistant._make_shape("box", width=10, depth=10, height=10)
        self.assertNotEqual(a["part"]["part"], b["part"]["part"])
        self.assertEqual(len(part_versions.listing()["parts"]), 2)

    def test_part_names_a_part_to_add_a_version_to(self):
        a = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="lid")
        b = ai_assistant._make_shape(
            "cylinder", diameter=10, height=10, name="knob", part=a["part"]["part_name"]
        )
        self.assertEqual(b["part"]["part"], a["part"]["part"])
        self.assertEqual(b["part"]["version"], 2)
        # An assistant writes one name several ways: a space, a hyphen or an underscore still means the same part.
        hook = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="Phone stand")
        for n, name in enumerate(("phone-stand", "Phone_Stand"), 2):
            again = ai_assistant._make_shape(
                "box", width=10, depth=10, height=10 + n, name="x", part=name
            )
            self.assertEqual((again["part"]["part"], again["part"]["version"]),
                             (hook["part"]["part"], n), name)

    def test_an_unknown_part_is_refused_before_anything_is_saved(self):
        with self.assertRaises(ValueError) as caught:
            ai_assistant._make_shape("box", width=10, depth=10, height=10, name="x", part="nothing")
        self.assertIn("no part called nothing", str(caught.exception))
        self.assertEqual(file_library.list_files()["files"], [])

    def test_changing_a_library_model_starts_a_part_with_the_model_as_version_1(self):
        file_library.save("clip.stl", mesh_tools.to_binary_stl(box(20, 10, 5)), origin="upload")
        edited = ai_assistant._edit_model("clip.stl", mirror="X")
        self.assertEqual(edited["part"]["version"], 2)
        part = part_versions.listing()["parts"][0]
        self.assertEqual(part["name"], "clip")
        self.assertEqual([(v["file"], v["origin"]) for v in part["versions"]],
                         [("clip.stl", "library"), (edited["saved_as"], "assistant")])
        self.assertEqual(part["versions"][0]["how"], "The model as it was")

    def test_a_build_from_a_library_model_comes_from_that_model(self):
        file_library.save("plate.stl", mesh_tools.to_binary_stl(box(50, 50, 4)), origin="upload")
        built = ai_assistant._build_model([{"model": "plate.stl"}, {
            "shape": "cylinder", "diameter": 8, "height": 6, "at": [20, 20, 0]
        }])
        part = part_versions.listing()["parts"][0]
        self.assertEqual(part["versions"][0]["file"], "plate.stl")
        self.assertEqual(part["versions"][1]["parent"], 1)
        self.assertEqual(built["part"]["version"], 2)

    def test_every_shape_the_assistant_makes_is_reported_closed_and_the_volume_matches(self):
        for shape, sizes in (
            ("box", dict(width=20, depth=10, height=5)),
            ("cylinder", dict(diameter=10, height=10)),
            ("sphere", dict(diameter=20)),
            ("tube", dict(diameter=20, inner_diameter=12, height=8)),
            ("torus", dict(diameter=30, thickness=6)),
            ("gear", dict(teeth=12, module=2, height=5)),
        ):
            with self.subTest(shape=shape):
                made = ai_assistant._make_shape(shape, **sizes)
                _, triangles = ai_assistant._triangles(made["saved_as"])
                self.assertTrue(made["check"]["watertight"], (shape, made["check"]))
                self.assertAlmostEqual(made["check"]["volume_cm3"],
                                       abs(volume(triangles)) / 1000.0,
                                       places=2)

    def test_the_card_carries_the_part_and_the_figures(self):
        made = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="cube")
        card = ai_assistant._card("make_shape", {}, made)
        self.assertEqual((card["kind"], card["part_name"], card["version"]), ("model", "cube", 1))
        self.assertEqual(card["check"]["volume_cm3"], 1.0)


class TestTheRecord(Clean):
    def make(self, name="bracket", **kw):
        return ai_assistant._make_shape(
            "box", width=kw.get("w", 40), depth=20, height=10, name=name
        )

    def test_start_makes_a_library_model_version_1_and_is_idempotent(self):
        file_library.save("hook.stl", mesh_tools.to_binary_stl(box()), origin="upload")
        first = part_versions.start("hook.stl")
        again = part_versions.start("hook.stl")
        self.assertEqual(first["id"], again["id"])
        self.assertEqual(len(first["versions"]), 1)
        self.assertEqual(first["versions"][0]["check"]["volume_cm3"], 6.0)
        with self.assertRaises(ValueError):
            part_versions.start("missing.stl")

    def test_start_refuses_what_is_not_a_model(self):
        file_library.save("a.gcode", b"G28\n", origin="upload")
        with self.assertRaises(ValueError):
            part_versions.start("a.gcode")

    def test_use_goes_back_without_losing_the_later_versions(self):
        v1 = self.make()
        ai_assistant._edit_model(v1["saved_as"], scale=2)
        shown = part_versions.use("bracket", 1)
        self.assertEqual(shown["current"], 1)
        self.assertEqual(len(shown["versions"]), 2)
        with self.assertRaises(ValueError):
            part_versions.use("bracket", 9)
        with self.assertRaises(ValueError):
            part_versions.use("bracket", "x")
        with self.assertRaises(ValueError):
            part_versions.use("nothing", 1)

    def test_rename_refuses_a_name_already_taken_and_an_empty_one(self):
        self.make("one")
        self.make("two")
        self.assertEqual(part_versions.rename("one", "Wall hook")["name"], "Wall hook")
        with self.assertRaises(ValueError):
            part_versions.rename("two", "wall hook")
        with self.assertRaises(ValueError):
            part_versions.rename("two", "   ")

    def test_forget_removes_the_record_and_leaves_the_files(self):
        made = self.make()
        gone = part_versions.forget("bracket")
        self.assertEqual(gone["files_kept"], [made["saved_as"]])
        self.assertTrue(file_library.exists(made["saved_as"]))
        self.assertEqual(part_versions.listing()["parts"], [])

    def test_a_file_deleted_or_edited_in_files_says_so(self):
        made = self.make()
        self.assertEqual(part_versions.listing()["parts"][0]["versions"][0]["state"], "ok")
        file_library.save(made["saved_as"], mesh_tools.to_binary_stl(box(5, 5, 5)), origin="edited")
        version = part_versions.listing()["parts"][0]["versions"][0]
        self.assertEqual(version["state"], "changed")
        shown = part_versions.recheck("bracket", 1)
        self.assertEqual(shown["versions"][0]["state"], "ok")
        self.assertEqual(shown["versions"][0]["check"]["volume_cm3"], 0.125)
        file_library.delete(made["saved_as"])
        self.assertEqual(part_versions.listing()["parts"][0]["versions"][0]["state"], "missing")
        with self.assertRaises(ValueError):
            part_versions.recheck("bracket", 1)

    def test_find_says_which_part_and_version_a_file_is(self):
        made = self.make()
        self.assertEqual(part_versions.find(made["saved_as"]), (made["part"]["part"], 1))
        self.assertIsNone(part_versions.find("nothing.stl"))
        self.assertIsNone(part_versions.find(""))

    def test_the_most_versions_and_parts_are_capped_and_the_current_one_survives(self):
        file_library.save("m.stl", mesh_tools.to_binary_stl(box()), origin="upload")
        facts = part_versions.facts_of_file("m.stl")
        part_versions.MAX_VERSIONS = 5
        self.addCleanup(setattr, part_versions, "MAX_VERSIONS", 100)
        for i in range(9):
            part_versions.record("m.stl", f"try {i}", name="many", facts=facts)
        part = part_versions.listing()["parts"][0]
        self.assertEqual(len(part["versions"]), 5)
        self.assertEqual(part["versions"][-1]["n"], 9)
        self.assertEqual(part["current"], 9)
        part_versions.MAX_PARTS = 3
        self.addCleanup(setattr, part_versions, "MAX_PARTS", 60)
        for i in range(5):
            part_versions.record("m.stl", "x", name=f"p{i}", facts=facts)
        self.assertEqual(len(part_versions.listing()["parts"]), 3)

    def test_a_damaged_record_reads_as_empty_instead_of_failing(self):
        with open(part_versions._PATH, "w") as handle:
            handle.write("[1, 2")
        self.assertEqual(part_versions.listing()["parts"], [])
        storage.save_json(part_versions._PATH, {"parts": "nope"})
        self.assertEqual(part_versions.listing()["parts"], [])

    def test_the_assistants_list_is_short_and_says_what_matters(self):
        v1 = self.make()
        ai_assistant._edit_model(v1["saved_as"], scale=1.5)
        rows = part_versions.for_assistant()["parts"]
        self.assertEqual(rows[0]["current_version"], 2)
        newest = rows[0]["versions"][-1]
        self.assertEqual(
            (newest["version"], newest["from_version"], newest["closed"], newest["state"]),
            (2, 1, True, "ok"))
        self.assertIsNotNone(newest["weight_g_if_solid_pla"])

    def test_listing_offers_the_densities_for_a_material_choice(self):
        shown = part_versions.listing()
        self.assertEqual(shown["materials"], part_check.density_table())
        self.assertEqual(shown["default_material"], "PLA")

    def test_a_file_too_big_to_read_says_why_instead_of_failing(self):
        file_library.save("big.stl", mesh_tools.to_binary_stl(box()), origin="upload")
        part_versions.MAX_CHECK_BYTES = 10
        self.addCleanup(setattr, part_versions, "MAX_CHECK_BYTES", 30 * 1024 * 1024)
        facts = part_versions.facts_of_file("big.stl")
        self.assertFalse(facts["checked"])
        self.assertIn("30 MB", facts["why"])

    def test_the_record_is_written_as_json_the_backup_can_carry(self):
        self.make()
        with open(part_versions._PATH, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data["parts"][0]["versions"][0]["check"]["watertight"], True)


class TestTheAssistantsPartTools(Clean):
    def test_the_tools_exist_with_the_right_levels_and_gates(self):
        levels = {
            name: ai_assistant.TOOLS[name]["level"]
            for name in ("parts", "part_check", "part_use", "slicer_plan")
        }
        self.assertEqual(
            levels,
            {"parts": "read", "part_check": "read", "part_use": "safe", "slicer_plan": "proposal"})
        self.assertIn("part_use", ai_assistant._OFFLINE)
        self.assertIn("slicer_plan", ai_assistant._OFFLINE)
        self.assertEqual(ai_assistant._GATES["slicer_plan"], "auto_print")
        for name in ("parts", "part_check", "part_use"):
            self.assertIn(name, ai_assistant._FILE_TOOLS)

    def test_part_check_measures_any_library_model(self):
        file_library.save("slab.stl",
                          mesh_tools.to_binary_stl(box(10, 20, 30)[:-1]),
                          origin="upload")
        said = assistant_create.part_check("slab")
        self.assertEqual(said["name"], "slab.stl")
        self.assertFalse(said["watertight"])
        self.assertIn("open edge", said["verdict"])
        self.assertNotIn("part", said)
        file_library.save("whole.stl", mesh_tools.to_binary_stl(box()), origin="upload")
        part_versions.start("whole.stl")
        self.assertEqual(assistant_create.part_check("whole.stl")["version"], 1)
        with self.assertRaises(ValueError):
            assistant_create.part_check("nothing-here")

    def test_part_use_goes_back_and_says_what_to_do_next(self):
        v1 = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="cube")
        ai_assistant._edit_model(v1["saved_as"], scale=3)
        said = assistant_create.part_use("cube", 1)
        self.assertEqual(said["now_building_on"], {"version": 1, "file": v1["saved_as"]})
        self.assertIn("Nothing was deleted", said["note"])


class TestTheSlicerPlan(Clean):
    def setUp(self):
        super().setUp()
        self.made = ai_assistant._make_shape("box", width=30, depth=20, height=10,
                                             name="bracket")["saved_as"]

    def plan(self, *steps, why=""):
        return assistant_create.slicer_plan(list(steps), why)

    def test_a_whole_plan_is_checked_and_worded_for_the_card(self):
        said = self.plan(
            {"do": "add", "file": self.made, "copies": 3}, {"do": "arrange"}, {"do": "orient"}, {
                "do": "set", "settings": {
                    "layer_height": 0.16, "wall_loops": 3, "sparse_infill_density": "20%",
                    "enable_support": True, "sparse_infill_pattern": "gyroid"
                }
            }, {"do": "slice"}, {"do": "send", "to": "queue"},
            why="Three brackets, a little stronger.")
        self.assertEqual(said["proposal"], "slicer")
        self.assertEqual([s["do"] for s in said["steps"]],
                         ["add", "arrange", "orient", "set", "slice", "send"])
        self.assertEqual(said["steps"][0]["words"], f"Put {self.made} on the plate 3 times")
        self.assertEqual(said["why"], "Three brackets, a little stronger.")
        changes = {c["key"]: c["value"] for c in said["steps"][3]["changes"]}
        self.assertEqual(
            changes, {
                "layer_height": 0.16, "wall_loops": 3, "sparse_infill_density": 20.0,
                "enable_support": True, "sparse_infill_pattern": "gyroid"
            })
        self.assertIsInstance(changes["wall_loops"], int)
        self.assertIn("more", said["steps"][3]["words"])
        self.assertEqual(said["steps"][5]["words"], "Add the G-code to the print queue")
        self.assertIn("Nothing happens on the plate", said["note"])

    def test_an_add_can_name_a_part_and_means_its_current_version(self):
        v1 = ai_assistant._make_shape("box", width=10, depth=10, height=10, name="cube")
        ai_assistant._edit_model(v1["saved_as"], scale=2)
        part_versions.use("cube", 1)
        said = self.plan({"do": "add", "part": "cube"})
        self.assertEqual(said["steps"][0]["file"], v1["saved_as"])

    def test_the_model_may_name_a_file_without_its_extension(self):
        self.assertEqual(
            self.plan({"do": "add", "file": self.made[:-4]})["steps"][0]["file"], self.made)

    def test_send_needs_a_slice_before_it_and_nothing_after_it(self):
        with self.assertRaises(ValueError) as caught:
            self.plan({"do": "add", "file": self.made}, {"do": "send"})
        self.assertIn("put a slice step before send", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            self.plan({"do": "slice"}, {"do": "send", "to": "confirm"}, {"do": "arrange"})
        self.assertIn("nothing comes after send", str(caught.exception))
        self.assertIn(
            "only your tap",
            self.plan({"do": "slice"}, {"do": "send", "to": "confirm"})["steps"][1]["words"])

    def test_each_kind_of_bad_step_is_refused_in_words_with_its_number(self):
        bad = [({"do": "add", "file": "no-such-file.stl"}, "no file called"),
               ({"do": "add"}, "needs a file"),
               ({"do": "add", "file": self.made, "copies": 0}, "copies is from 1 to 20"),
               ({"do": "add", "file": self.made, "copies": "many"}, "copies is a whole number"),
               ({"do": "set", "settings": {"layer_height": 9}}, "layer_height"),
               ({"do": "set", "settings": {"made_up": 1}}, "Unsupported print setting"),
               ({"do": "set", "settings": {}}, "needs settings"),
               ({"do": "send", "to": "printer"}, "queue or to Confirm Print"),
               ({"do": "launch"}, "do is add, clear"),
               ("arrange", "each step is an object")]
        for step, words in bad:
            with self.subTest(step=step):
                with self.assertRaises(ValueError) as caught:
                    self.plan({"do": "arrange"}, step)
                self.assertIn(words, str(caught.exception))
                self.assertTrue(str(caught.exception).startswith("Step 2: "), str(caught.exception))

    def test_a_gcode_file_is_not_a_model_for_the_plate(self):
        file_library.save("job.gcode", b"G28\n", origin="upload")
        with self.assertRaises(ValueError) as caught:
            self.plan({"do": "add", "file": "job.gcode"})
        self.assertIn("isn't a model", str(caught.exception))

    def test_an_empty_or_huge_plan_is_refused(self):
        with self.assertRaises(ValueError):
            assistant_create.slicer_plan([], "")
        with self.assertRaises(ValueError):
            assistant_create.slicer_plan("add it", "")
        with self.assertRaises(ai_assistant.Refused):
            assistant_create.slicer_plan([{"do": "arrange"}] * 25, "")

    def test_the_words_for_the_chat_step_and_the_row_carry_the_steps(self):
        self.assertEqual(ai_assistant._label("slicer_plan", {"steps": [{}, {}, {}]}),
                         "Plan 3 steps for the Slicer")
        self.assertEqual(ai_assistant._label("part_use", {"part": "cube", "version": 2}),
                         "Go back to version 2 of cube")


class TestThePlanThroughTheChat(Base):
    """A scripted model sends the plan through the real chat loop: what the owner's screen gets and what the model is told."""

    def setUp(self):
        super().setUp()
        file_library.reset()
        part_versions.reset()
        self.addCleanup(file_library.reset)
        self.addCleanup(part_versions.reset)
        file_library.save("cube.stl", mesh_tools.to_binary_stl(box()), origin="upload")

    PLAN = [{"do": "clear"}, {"do": "add", "file": "cube.stl", "copies": 2}, {"do": "arrange"},
            {"do": "set", "settings": {"layer_height": 0.16}}, {"do": "slice"}]

    def test_a_plan_arrives_as_a_card_and_nothing_else_happens(self):
        before = (self.state()["state"],
                  sorted(f["name"] for f in file_library.list_files()["files"]))
        view = self.say("set the plate up", act("slicer_plan", steps=self.PLAN, why="Two cubes"),
                        "The plan is on your screen.")
        row = [m for m in view["messages"] if m["role"] == "action"][0]
        self.assertEqual((row["tool"], row["level"], row["status"]),
                         ("slicer_plan", "proposal", "done"))
        self.assertEqual(row["label"], "Plan 5 steps for the Slicer")
        self.assertEqual(row["proposal"]["kind"], "slicer")
        self.assertEqual([step["do"] for step in row["proposal"]["steps"]],
                         ["clear", "add", "arrange", "set", "slice"])
        self.assertTrue(all(step["words"] for step in row["proposal"]["steps"]))
        self.assertIsNone(view["pending"])
        # the model is told the plate has not been touched, so it cannot say that it ran the plan
        self.assertIn("Nothing happens on the plate until the owner presses it",
                      self.script.seen[1][-1]["text"])
        # and nothing outside the card changed: the printer state and the library are as they were
        self.assertEqual(
            (self.state()["state"], sorted(f["name"] for f in file_library.list_files()["files"])),
            before,
        )

    def test_a_plan_with_a_bad_step_is_refused_in_words_with_its_number(self):
        steps = [{"do": "clear"}, {"do": "add", "file": "no-such-model.stl"}, {"do": "slice"}]
        view = self.say("set it up", act("slicer_plan", steps=steps),
                        "That model is not in the library.")
        row = [m for m in view["messages"] if m["role"] == "action"][0]
        self.assertEqual(row["status"], "refused")
        self.assertNotIn("proposal", row)
        self.assertTrue(row["detail"].startswith("Step 2:"), row["detail"])
        self.assertIn("Step 2:", self.script.seen[1][-1]["text"])

    def test_a_plan_cannot_be_made_while_slicing_is_switched_off(self):
        modules.set_enabled("auto_print", False)
        ok, result = ai_assistant._carry_out("slicer_plan", {"steps": self.PLAN},
                                             ai_assistant._ctx(PRINTER, True))
        self.assertFalse(ok)
        self.assertIn("Slicing is switched off", result["refused"])


if __name__ == "__main__":
    unittest.main()

"""Tests for backend/colour_split.py: more colours than heads, as fewest jobs or one print with hand swaps."""

import io
import json
import os
import re
import sys
import unittest
import zipfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import colour_runs  # noqa: E402
import colour_split  # noqa: E402
import file_library  # noqa: E402
import print_preview  # noqa: E402
import sample_files  # noqa: E402
import slicer_bridge  # noqa: E402
from test_api_features import FeatureAPI  # noqa: E402
from test_slicer_bridge import SlicerBridgeTest  # noqa: E402

COLOURS = ["#F2F2F2", "#E02020", "#1030C0", "#0A1A60", "#20A040", "#FFD000", "#7A3FB0", "#101010"]
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PROD = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"


def code(state):
    """A painted triangle's string for one state (the layout colour_map.py documents)."""
    if state == 0:
        return ""
    if state < 3:
        return "48"[state - 1]
    return "0123456789ABCDEF"[state - 3] + "C"


def slab_box(x, y, w, slabs):
    """A box stacked from slabs [(z0, z1, painted state)]: (vertices, [(a, b, c, paint string)])."""
    verts, tris = [], []
    for z0, z1, state in slabs:
        base = len(verts)
        for z in (z0, z1):
            verts += [(x, y, z), (x + w, y, z), (x + w, y + w, z), (x, y + w, z)]
        for i in range(4):
            a, b = base + i, base + (i + 1) % 4
            tris += [(a, b, b + 4, code(state)), (a, b + 4, a + 4, code(state))]
    first, last = 0, len(verts) - 4
    tris += [(first, first + 2, first + 1, code(slabs[0][2])),
             (first, first + 3, first + 2, code(slabs[0][2]))]
    tris += [(last, last + 1, last + 2, code(slabs[-1][2])),
             (last, last + 2, last + 3, code(slabs[-1][2]))]
    return verts, tris


def mesh_xml(verts, tris):
    v = "".join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a, b, c in verts)
    t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"' + (f' paint_color="{p}"' if p else "")
                + "/>" for a, b, c, p in tris)
    return f"<mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh>"


def project(
    objects, n_colours, types=None, plates=1, config_extra=None, ranges=None, components=False
):
    """
    An Orca-family project. objects: [{"id", "name", "extruder", "slabs", "x", "z_lift", "printable", "parts"}].
    With components=True each object is a component file with its parts (a part: {"id", "extruder", "slabs", "subtype"}).
    """
    config = {
        "printer_model": "Bambu Lab X1 Carbon",
        "printer_settings_id": "Bambu Lab X1 Carbon 0.4 nozzle",
        "print_settings_id": "0.20mm Standard @BBL X1C", "layer_height": "0.2",
        "top_shell_layers": "4", "bottom_shell_layers": "3", "nozzle_diameter": ["0.4"],
        "filament_colour": COLOURS[:n_colours], "filament_type": types or ["PLA"] * n_colours,
        "filament_settings_id": [f"Generic PLA {i}" for i in range(n_colours)
                                 ], "support_filament": "0", "wipe_tower_filament": "0",
        "printable_area": ["0x0", "256x0", "256x256", "0x256"]
    }
    config.update(config_extra or {})
    resources, items, settings, parts_files = [], [], [], {}
    for o in objects:
        lift = o.get("z_lift", 0)
        if components:
            body = []
            comps = []
            for p in o["parts"]:
                verts, tris = slab_box(0, 0, 10, p["slabs"])
                body.append(f'<object id="{p["id"]}" type="model">{mesh_xml(verts, tris)}</object>')
                comps.append(
                    f'<component p:path="/3D/Objects/object_{o["id"]}.model" objectid="{p["id"]}"/>'
                )
            parts_files[f'3D/Objects/object_{o["id"]}.model'] = (
                '<?xml version="1.0"?><model unit="millimeter" '
                f'xmlns="{NS}"><resources>{"".join(body)}</resources><build/></model>')
            resources.append(
                f'<object id="{o["id"]}" '
                f'type="model"><components>{"".join(comps)}</components></object>'
            )
            part_cfg = "".join(f'<part id="{p["id"]}" subtype="{p.get("subtype", "normal_part")}">'
                               f'<metadata key="extruder" value="{p.get("extruder", 0)}"/></part>'
                               for p in o["parts"])
        else:
            verts, tris = slab_box(0, 0, 10, o["slabs"])
            resources.append(
                f'<object id="{o["id"]}" type="model">{mesh_xml(verts, tris)}</object>')
            part_cfg = f'<part id="{o["id"]}" subtype="normal_part"><metadata key="extruder" value="0"/></part>'
        printable = "" if o.get("printable", True) else ' printable="0"'
        items.append(
            f'<item objectid="{o["id"]}" transform="1 0 0 0 1 0 0 0 1 {o.get("x", 0)} 50 '
            f'{lift}"{printable}/>'
        )
        settings.append(
            f'<object id="{o["id"]}"><metadata key="name" value="{o["name"]}"/>'
            f'<metadata key="extruder" value="{o.get("extruder", 1)}"/>{part_cfg}</object>')
    model = (
        f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="{NS}" '
        f'xmlns:p="{PROD}"><metadata name="Application">BambuStudio-02.03.00.70</metadata>'
        f'<resources>{"".join(resources)}</resources><build>{"".join(items)}</build></model>')
    plate = '<plate><metadata key="plater_id" value="1"/></plate>' * plates
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("3D/3dmodel.model", model)
        for name, body in parts_files.items():
            z.writestr(name, body)
        z.writestr("Metadata/project_settings.config", json.dumps(config))
        z.writestr("Metadata/model_settings.config",
                   f'<?xml version="1.0"?><config>{"".join(settings)}{plate}</config>')
        if ranges:
            z.writestr("Metadata/layer_config_ranges.xml", ranges)
    return buf.getvalue()


def banded(name="Tower", oid="1", x=0, states=(0, 2, 3, 4, 5), step=10.0, **more):
    """One object in bands of `step` mm, one state each, on filament 1 for the unpainted band."""
    slabs = [(i * step, (i + 1) * step, s) for i, s in enumerate(states)]
    return dict(id=oid, name=name, extruder=1, slabs=slabs, x=x, **more)


def layered_gcode(top=50.0, height=0.2, with_height=True):
    lines = ["; fake", "G28", "G90", "M83", "T0"]
    n = int(round(top / height))
    for i in range(1, n + 1):
        z = round(i * height, 3)
        lines += [";LAYER_CHANGE", f";Z:{z:g}"] + ([f";HEIGHT:{height:g}"] if with_height else [])
        lines += [f"G1 Z{z:g}", "G1 X10 Y10 E1", "G1 X20 Y10 E1"]
    return "\n".join(lines) + "\n"


class TestWhereColoursAre(unittest.TestCase):
    def test_each_band_gets_its_heights_with_the_shell_margin(self):
        layout = colour_split.read_layout(project([banded()], 5))
        margin = layout["margin"]
        # Top shells: the larger of 4 layers and the 1 mm thickness assumed when the project gives none, then one layer more.
        self.assertEqual(margin, {"below": 1.2, "above": round(3 * 0.2 + 0.2, 3), "layer": 0.2})
        colours = layout["objects"][0]["colours"]
        self.assertEqual(colours[1], [0.0, round(10 + margin["above"], 3)])
        self.assertEqual(colours[3],
                         [round(20 - margin["below"], 3),
                          round(30 + margin["above"], 3)])
        # kept inside the object
        self.assertEqual(colours[5], [round(40 - margin["below"], 3), 50.0])
        self.assertEqual(layout["top"], 50.0)
        self.assertEqual(layout["everywhere"], [])

    def test_a_floating_object_is_set_down_and_a_sunk_one_keeps_its_place(self):
        up = colour_split.read_layout(project([banded(z_lift=7)], 5))["objects"][0]
        self.assertEqual(up["z"], [0.0, 50.0])
        sunk = colour_split.read_layout(project([banded(z_lift=-5)], 5))["objects"][0]
        self.assertEqual(sunk["z"], [0.0, 45.0])
        self.assertEqual(sunk["colours"][1][0], 0.0)

    def test_support_and_tower_filaments_count_at_every_height(self):
        layout = colour_split.read_layout(
            project([banded(states=(0, 2, 3))],
                    5,
                    config_extra={"support_filament": "4", "wipe_tower_filament": "5"}))
        self.assertEqual(layout["everywhere"], [4, 5])
        heights = colour_split.colour_heights(layout)
        self.assertEqual(heights[4], [0.0, 30.0])

    def test_parts_modifiers_and_height_ranges(self):
        obj = dict(id="2", name="Lamp", extruder=1, x=0, parts=[
            {"id": "1", "extruder": 2, "slabs": [(0, 20, 0)]},
            {"id": "3", "extruder": 0, "slabs": [(20, 40, 0)]},
            {"id": "4", "extruder": 6, "slabs": [(30, 60, 0)], "subtype": "modifier_part"},
            {"id": "5", "extruder": 7, "slabs": [(0, 80, 0)], "subtype": "negative_volume"}])
        ranges = (
            '<objects><object id="2"><range min_z="5" max_z="8"><option '
            'opt_key="extruder">3</option></range></object></objects>')
        layout = colour_split.read_layout(project([obj], 7, components=True, ranges=ranges))
        row = layout["objects"][0]
        # the modifier and the negative part don't count
        self.assertEqual(row["z"], [0.0, 40.0])
        self.assertEqual(sorted(row["colours"]), [1, 2, 3, 6])
        # a modifier is cut at the object
        self.assertEqual(row["colours"][6][1], 40.0)
        self.assertNotIn(7, row["colours"])
        self.assertEqual(row["colours"][3], [round(5 - 1.2, 3), round(8 + 0.8, 3)])

    def test_switched_off_items_are_left_out(self):
        layout = colour_split.read_layout(
            project([banded(), banded("Spare", "2", x=60, printable=False)], 5))
        self.assertEqual([o["id"] for o in layout["objects"]], ["1"])

    def test_refusals_say_why(self):
        with self.assertRaisesRegex(colour_split.SplitError, "2 plates"):
            colour_split.read_layout(project([banded()], 5, plates=2))
        from test_colour_map import prusa_project
        with self.assertRaisesRegex(colour_split.SplitError, "PrusaSlicer"):
            colour_split.read_layout(prusa_project())


class TestHandSwaps(unittest.TestCase):
    def test_bands_share_heads_and_pause_after_the_colour_that_ends(self):
        layout = colour_split.read_layout(project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        plan = colour_split.plan_swaps(layout)
        self.assertTrue(plan["possible"], plan)
        self.assertEqual(len(plan["heads"]), 4)
        self.assertEqual(plan["heads"][0]["filaments"], [1, 5])
        self.assertEqual(plan["heads"][1]["filaments"], [2, 6])
        # both swaps wait for one stop
        self.assertEqual([p["z"] for p in plan["pauses"]], [20.8])
        self.assertEqual([s["in_name"] for s in plan["pauses"][0]["swaps"]],
                         ["green PLA", "yellow PLA"])
        self.assertEqual(plan["leads"], {0: 1, 1: 2, 2: 3, 3: 4})
        self.assertEqual(plan["handled"], [5, 6])
        self.assertEqual(plan["sentences"][0],
                         "Pause 1 at 20.8 mm: take white PLA out of head 1 and load green PLA.")

    def test_two_swaps_that_can_wait_for_each_other_share_one_pause(self):
        two = [banded(states=(0, 2, 2, 5, 5)), banded("B", "2", x=60, states=(3, 4, 4, 6, 6), **{})]
        two[1]["extruder"] = 3
        layout = colour_split.read_layout(project(two, 6))
        plan = colour_split.plan_swaps(layout)
        self.assertTrue(plan["possible"], plan)
        self.assertEqual(len(plan["pauses"]), 1)
        self.assertEqual(len(plan["pauses"][0]["swaps"]), 2)

    def test_five_colours_at_one_height_cannot_be_helped(self):
        objs = [banded(f"O{i}", str(i + 1), x=i * 30, states=(0,)) for i in range(5)]
        for i, o in enumerate(objs):
            o["extruder"] = i + 1
        plan = colour_split.plan_swaps(colour_split.read_layout(project(objs, 5)))
        self.assertFalse(plan["possible"])
        self.assertEqual(
            plan["reason"],
            "From 0 to 10 mm the model uses 5 colours at the same height, more than the 4 "
            "heads, so a pause can't help there.")

    def test_a_different_material_never_follows_on_the_same_head(self):
        layout = colour_split.read_layout(
            project([banded()], 5, types=["PLA", "PLA", "PLA", "PLA", "PETG"]))
        plan = colour_split.plan_swaps(layout)
        self.assertFalse(plan["possible"])
        self.assertIn("different materials", plan["reason"])

    def test_four_colours_need_no_swap(self):
        plan = colour_split.plan_swaps(
            colour_split.read_layout(project([banded(states=(0, 2, 3, 4))], 4)))
        self.assertFalse(plan["possible"])

    def test_the_copy_takes_the_first_colour_on_each_head_and_carries_its_plan(self):
        data, report = colour_split.make_swaps(project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        self.assertEqual([h["colour"] for h in report["heads"]], COLOURS[:4])
        # no "prints as" for colours swapped in
        self.assertEqual(report["warnings"], [])
        self.assertTrue(report["converted"])
        stored = colour_split.stored_plan(data)
        self.assertEqual([p["z"] for p in stored["pauses"]], [20.8])
        self.assertEqual(stored["pauses"][0]["swaps"][1],
                         {"head": 1, "out_name": "red PLA", "in_name": "yellow PLA"})
        config = json.loads(
            zipfile.ZipFile(io.BytesIO(data)).read("Metadata/project_settings.config"))
        self.assertEqual(config["filament_colour"], COLOURS[:4])
        self.assertIn("Snapmaker U1", config["printer_settings_id"])
        # The heights are the same in the copy (the plate layout moves things sideways only).
        before = colour_split.read_layout(project([banded(states=(0, 2, 3, 4, 5, 6))],
                                                  6))["objects"][0]["z"]
        self.assertEqual(colour_split.read_layout(data)["objects"][0]["z"], before)

    def test_the_sample_benchy_has_a_plan(self):
        options = colour_split.options(sample_files.painted_benchy_project())
        self.assertFalse(options["jobs"]["possible"])
        self.assertTrue(options["swaps"]["possible"])
        self.assertEqual(len(options["swaps"]["pauses"]), 1)


class TestPausesInTheGcode(unittest.TestCase):
    PLAN = {
        "pauses": [
            {"z": 10.8, "swaps": [{"head": 0, "out_name": "white PLA", "in_name": "green PLA"}]},
            {"z": 20.8, "swaps": [{"head": 1, "out_name": "red PLA", "in_name": "yellow PLA"}]},
        ]
    }

    def test_each_pause_goes_before_the_first_layer_cut_above_its_height(self):
        text, added = colour_split.add_pauses(layered_gcode(), self.PLAN)
        # layer 54 (10.6 to 10.8) is cut at 10.7, 55 at 10.9
        self.assertEqual([a["layer"] for a in added], [55, 105])
        lines = text.split("\n")
        i = lines.index("PAUSE")
        self.assertTrue(lines[i - 1].startswith(colour_split.SWAP_MARK))
        self.assertEqual(lines[i + 1:i + 3], [";LAYER_CHANGE", ";Z:11"])
        self.assertEqual(text.count("\nPAUSE\n"), 2)

    def test_a_file_without_height_lines_uses_the_layer_tops(self):
        _, added = colour_split.add_pauses(layered_gcode(with_height=False), self.PLAN)
        self.assertEqual([a["layer"] for a in added], [55, 105])

    def test_refusals(self):
        text, _ = colour_split.add_pauses(layered_gcode(), self.PLAN)
        with self.assertRaisesRegex(colour_split.SplitError, "already"):
            colour_split.add_pauses(text, self.PLAN)
        with self.assertRaisesRegex(colour_split.SplitError, "no layer above"):
            colour_split.add_pauses(layered_gcode(top=10.0), self.PLAN)
        with self.assertRaisesRegex(colour_split.SplitError, "marks no layers"):
            colour_split.add_pauses("G28\nG1 X1 E1\n", self.PLAN)

    def test_confirm_print_reads_what_to_swap(self):
        text, _ = colour_split.add_pauses(layered_gcode(), self.PLAN)
        summary = print_preview.build(text)["colour"]
        self.assertEqual(summary["pauses"][0]["swap"], "head 1: green PLA in place of white PLA")
        self.assertEqual(
            colour_runs.words(summary)[0],
            "The file contains PAUSE after layer 54, put there by Deja Vu1 "
            "for a hand swap (head 1: green PLA in place of white PLA).")
        plain = print_preview.build(
            layered_gcode().replace(";LAYER_CHANGE\n;Z:11\n", "PAUSE\n;LAYER_CHANGE\n;Z:11\n", 1)
        )
        self.assertNotIn("swap", plain["colour"]["pauses"][0])

    def test_a_damaged_plan_is_refused_and_none_is_none(self):
        self.assertIsNone(colour_split.stored_plan(project([banded()], 5)))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(colour_split.PLAN_PART, "{not json")
        with self.assertRaises(colour_split.SplitError):
            colour_split.stored_plan(buf.getvalue())
        for bad in ({"pauses": []}, {"pauses": [{"z": -1, "swaps": [{"head": 0}]}]},
                    {"pauses": [{"z": 5, "swaps": [{"head": 9}]}]}):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr(colour_split.PLAN_PART, json.dumps(bad))
            with self.assertRaises(colour_split.SplitError):
                colour_split.stored_plan(buf.getvalue())

    def test_names_from_a_plan_are_kept_plain(self):
        self.assertEqual(colour_split._plain("red <b>PLA</b>\nPAUSE"), "red bPLAbPAUSE")


class TestJobs(unittest.TestCase):
    def three_objects(self):
        a = banded("Cat", "1", x=0, states=(0, 2))                  # 1, 2
        b = banded("Dog", "2", x=40, states=(0, 4, 5))              # 3, 4, 5
        b["extruder"] = 3
        c = banded("Owl", "3", x=80, states=(0,))                   # 6
        c["extruder"] = 6
        return project([a, b, c], 6)

    def test_the_fewest_jobs_of_four(self):
        jobs = colour_split.plan_jobs(colour_split.read_layout(self.three_objects()))
        self.assertTrue(jobs["possible"])
        self.assertEqual(len(jobs["jobs"]), 2)
        self.assertTrue(all(len(j["colours"]) <= 4 for j in jobs["jobs"]))

    def test_each_job_file_switches_off_the_other_objects_and_puts_its_colours_on_heads(self):
        made = colour_split.make_jobs(self.three_objects())
        self.assertEqual(len(made), 2)
        seen = set()
        for data, report in made:
            model = zipfile.ZipFile(io.BytesIO(data)).read("3D/3dmodel.model").decode()
            on = [
                m.group(1)
                for m in re.finditer(r'<item objectid="(\d+)"(?![^>]*printable="0")[^>]*>', model)
            ]
            self.assertEqual(
                sorted(on),
                sorted(o for o in ("1", "2", "3")
                       if any(n in report["job"]["objects"]
                              for n in {"1": ["Cat"], "2": ["Dog"], "3": ["Owl"]}[o])))
            seen |= set(on)
            self.assertEqual(report["warnings"], [])
            self.assertEqual([h["colour"] for h in report["heads"]][:len(report["job"]["colours"])],
                             [COLOURS[n - 1] for n in report["job"]["colours"]])
            self.assertTrue(report["sentence"].startswith(f"Job {report['job']['number']} prints"))
        self.assertEqual(seen, {"1", "2", "3"})

    def test_an_object_with_too_many_colours_or_a_single_object_says_so(self):
        many = colour_split.plan_jobs(colour_split.read_layout(project([banded()], 5)))
        self.assertFalse(many["possible"])
        self.assertIn("Tower uses more than 4 colours by itself", many["reason"])
        one = colour_split.plan_jobs(
            colour_split.read_layout(
                project([banded(states=(0, 2))],
                        5,
                        config_extra={"support_filament": "3", "wipe_tower_filament": "4"})))
        self.assertIn("one object", one["reason"])

    def test_the_search_finds_the_minimum_and_many_objects_are_grouped_greedily(self):
        sets = [{1, 2}, {3, 4}, {1, 3}, {2, 4}, {5, 6}, {5, 6, 7, 8}]
        groups = colour_split._min_jobs(sets, 4)
        self.assertEqual(len(groups), 2)
        self.assertTrue(all(len(set().union(*(sets[i] for i in g))) <= 4 for g in groups))
        many = [{i % 7 + 1} for i in range(40)]
        groups = colour_split._min_jobs(many, 4)
        self.assertEqual(sorted(i for g in groups for i in g), list(range(40)))
        self.assertEqual(len(groups), 2)


class TestRoutes(FeatureAPI):
    def upload(self, name, data):
        status, entry = self.request(f"/api/files/upload?name={name}", raw=data)
        self.assertEqual(status, 200, entry)

    def test_options_jobs_and_swaps_over_http(self):
        self.upload("six.3mf", project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        status, options = self.request("/api/colours/split?name=six.3mf")
        self.assertEqual(status, 200)
        self.assertEqual(options["over"], {"used": 6, "heads": 4, "over": 2})
        self.assertTrue(options["swaps"]["possible"])
        status, made = self.request("/api/colours/split/swaps", {"name": "six.3mf"})
        self.assertEqual(status, 200, made)
        name = made["file"]["name"]
        status, plan = self.request(f"/api/colours/plan?name={quote(name)}")
        self.assertEqual(len(plan["hand_swaps"]["pauses"]), 1)
        self.assertIn("one pause to swap spools by hand", file_library.describe(name)["note"])
        status, body = self.request("/api/colours/split/jobs", {"name": "six.3mf"})
        self.assertEqual(status, 400)
        self.assertIn("more than 4 colours by itself", body["error"])

    def test_a_file_that_cannot_be_split_answers_with_the_reason(self):
        self.upload("cube.gcode", b"G28\n")
        status, options = self.request("/api/colours/split?name=cube.gcode")
        self.assertEqual(status, 200)
        self.assertIsNone(options["over"])
        self.assertTrue(options["reason"])

    def test_a_plate_refuses_a_hand_swap_copy(self):
        import plate_project
        data, _ = colour_split.make_swaps(project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        file_library.save("swap.3mf", data)
        with self.assertRaisesRegex(ValueError, "Slice with the pauses"):
            plate_project.build({"objects": [{"name": "swap.3mf", "tool": 0}]})


class TestASliceAddsThePauses(SlicerBridgeTest):
    def four_heads(self):
        return slicer_bridge.add_profile("U1 four heads", self.machine, self.process,
                                         [self.filament] * 4)["id"]

    def test_the_saved_gcode_has_the_pauses_and_the_note_says_so(self):
        self.configure()
        slicer_bridge.check()
        data, _ = colour_split.make_swaps(project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        file_library.save("tower (hand swaps).3mf", data)
        os.environ["FAKE_ORCA_GCODE"] = layered_gcode(top=60.0)
        report = slicer_bridge.slice_model("tower (hand swaps).3mf", self.four_heads())
        self.assertEqual([a["layer"] for a in report["hand_swaps"]], [105])
        name = report["files"][0]["name"]
        self.assertEqual(file_library.read_text(name).count("\nPAUSE\n"), 1)
        self.assertIn("one hand-swap pause added", file_library.describe(name)["note"])

    def test_a_slice_that_cannot_take_its_pauses_is_not_saved(self):
        self.configure()
        slicer_bridge.check()
        data, _ = colour_split.make_swaps(project([banded(states=(0, 2, 3, 4, 5, 6))], 6))
        file_library.save("tower (hand swaps).3mf", data)
        os.environ["FAKE_ORCA_GCODE"] = layered_gcode(top=8.0)
        before = self.library_names()
        with self.assertRaises(slicer_bridge.SliceFailed):
            slicer_bridge.slice_model("tower (hand swaps).3mf", self.four_heads())
        self.assertEqual(self.library_names(), before)


if __name__ == "__main__":
    unittest.main()

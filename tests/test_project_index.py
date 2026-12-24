"""The Projects list in Files: every slicer's projects in one list, and Open that sets a project up for the U1."""

import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import converter_3mf   # noqa: E402
import file_library    # noqa: E402
import orca_import     # noqa: E402
import project_index   # noqa: E402
import safe_zip        # noqa: E402
import sample_files    # noqa: E402
from test_colour_map import five_colour_project, prusa_project   # noqa: E402

SLICE_INFO = b"""<?xml version="1.0" encoding="UTF-8"?>
<config><header><header_item key="X-BBL-Client-Type" value="slicer"/></header>
<plate><metadata key="index" value="1"/><metadata key="prediction" value="5400"/>
<metadata key="weight" value="12.5"/>
<filament id="1" type="PLA" color="#FF0000" used_m="4" used_g="12.5"/></plate>
<plate><metadata key="index" value="2"/><metadata key="prediction" value="1800"/>
<metadata key="weight" value="7.5"/></plate>
</config>"""


def with_part(data, name, content):
    """A copy of a 3MF with one more part."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(
        out, "w", zipfile.ZIP_DEFLATED
    ) as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item.filename))
        dst.writestr(name, content)
    return out.getvalue()


class Fixture(unittest.TestCase):
    def setUp(self):
        file_library.reset()
        self._clear_links()
        project_index._cache.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "BambuStudio"
        self.root.mkdir()
        self.dir = self.tmp / "projects"
        self.dir.mkdir()
        self.projects = {}
        env = patch.dict(os.environ, DEJAVU_ORCA_DIR=str(self.root))
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self._clear_links)
        self.addCleanup(file_library.reset)
        project_index.set_slicers(True)

    def _clear_links(self):
        for path in (project_index._LINKS_PATH, project_index._SETTINGS_PATH):
            if os.path.exists(path):
                os.remove(path)

    def add_sample(self, *names):
        for name in names:
            file_library.save(name, sample_files.build(name), origin="sample")

    def slicer_has(self, name, data):
        path = self.dir / name
        path.write_bytes(data)
        self.projects[name] = path
        recent = {f"{i:03d}": str(p) for i, p in enumerate(self.projects.values())}
        (self.root / "BambuStudio.conf").write_text(json.dumps({"recent_projects": recent}))
        return path

    def row(self, name):
        for r in project_index.listing()["projects"]:
            if r["name"] == name:
                return r
        self.fail(f"{name} is not in the list")


class TestWhatAFileSaysAboutItself(Fixture):
    def test_a_makerworld_project_shows_its_slicer_plates_and_colours(self):
        d = project_index.read_details(sample_files.bambu_multiplate_project())
        self.assertEqual(d["source"], "makerworld")
        self.assertEqual(d["plates"], 3)
        self.assertFalse(d["ready"])
        self.assertTrue(d["has_settings"])

    def test_the_five_colour_project_is_flagged_as_over_the_four_heads(self):
        d = project_index.read_details(sample_files.painted_benchy_project())
        self.assertGreaterEqual(d["filaments"], 5)
        self.assertTrue(d["over_heads"])
        self.assertEqual(d["heads"], 4)

    def test_print_time_and_weight_come_from_the_sliced_plates_and_only_those(self):
        sliced = with_part(sample_files.bambu_style_project(), "Metadata/slice_info.config",
                           SLICE_INFO)
        d = project_index.read_details(sliced)
        self.assertEqual(d["sliced"], {"hours": 2.0, "grams": 20.0})
        self.assertIsNone(project_index.read_details(sample_files.bambu_style_project())["sliced"])

    def test_the_library_reads_a_sliced_projects_time_and_weight_too(self):
        # the queue, the desk and the cost read estimated_hours and filament_grams from the library summary
        sliced = with_part(sample_files.bambu_style_project(), "Metadata/slice_info.config",
                           SLICE_INFO)
        file_library.save("sliced-project.3mf", sliced)
        summary = file_library.describe("sliced-project.3mf")["summary"]
        self.assertEqual(summary["sliced"], {"hours": 2.0, "grams": 20.0})
        self.assertEqual(
            (summary["estimated_hours"], summary["filament_grams"], summary["estimate_from"]),
            (2.0, 20.0, "project"))
        file_library.save("plain-project.3mf", sample_files.bambu_style_project())
        plain = file_library.describe("plain-project.3mf")["summary"]
        self.assertIsNone(plain["sliced"])
        self.assertNotIn("estimated_hours", plain)
        # a summary written before this was read once more, then kept
        index = file_library._load_index()
        index["sliced-project.3mf"]["summary"].pop("sliced")
        file_library._save_index(index)
        self.assertEqual(
            file_library.describe("sliced-project.3mf")["summary"]["sliced"],
            {"hours": 2.0, "grams": 20.0})
        file_library.delete("sliced-project.3mf")
        file_library.delete("plain-project.3mf")

    def test_a_slice_info_with_a_doctype_or_rubbish_numbers_gives_no_figures(self):
        bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><config><plate>' \
               b'<metadata key="prediction" value="9"/></plate></config>'
        for body in (bomb,
                     b"<config><plate><metadata key='prediction' value='nan'/></plate></config>",
                     b"<config><plate><metadata key='prediction' value='-5'/></plate></config>",
                     b"not xml"):
            d = project_index.read_details(with_part(sample_files.bambu_style_project(),
                                                      "Metadata/slice_info.config", body))
            self.assertIsNone(d["sliced"], body[:30])

    def test_a_prusaslicer_project_is_recognised(self):
        d = project_index.read_details(prusa_project())
        self.assertEqual(d["source"], "prusa")
        self.assertTrue(d["has_settings"])

    def test_a_project_says_whether_it_carries_a_picture(self):
        self.assertTrue(
            project_index.read_details(sample_files.bambu_multiplate_project())["thumbnail"])
        self.assertFalse(project_index.read_details(five_colour_project())["thumbnail"])
        self.slicer_has("five.3mf", five_colour_project())
        self.assertFalse(self.row("five.3mf")["thumbnail"])

    def test_a_file_that_is_not_a_project_says_so_and_never_raises(self):
        d = project_index.read_details(b"PK\x03\x04 not a zip")
        self.assertTrue(d["error"])
        self.assertEqual(d["source"], "unknown")

    def test_a_path_is_read_part_by_part_like_the_bytes(self):
        path = self.dir / "x.3mf"
        path.write_bytes(sample_files.bambu_multiplate_project())
        self.assertEqual(project_index.read_details(path),
                         project_index.read_details(path.read_bytes()))


class TestTheList(Fixture):
    def test_every_slicers_projects_are_listed_newest_first_with_no_paths(self):
        old = self.slicer_has("old.3mf", sample_files.bambu_style_project())
        os.utime(old, (time.time() - 5000, time.time() - 5000))
        self.slicer_has("new.3mf", sample_files.elegoo_style_project())
        out = project_index.listing()
        self.assertTrue(out["found"])
        self.assertEqual([r["name"] for r in out["projects"]][:2], ["new.3mf", "old.3mf"])
        self.assertEqual(out["slicers"], [{"app": "Orca", "count": 2}])
        self.assertNotIn(str(self.tmp), json.dumps(out))
        first = out["projects"][0]
        self.assertFalse(first["in_files"])
        self.assertEqual(first["details"]["source"], "nexprint")

    def test_library_files_are_in_the_same_list(self):
        self.add_sample("3dbenchy_pla.gcode", "sample_bambu_studio_layout.3mf")
        names = {r["name"] for r in project_index.listing()["projects"]}
        self.assertIn("3dbenchy_pla.gcode", names)
        self.assertIn("sample_bambu_studio_layout.3mf", names)
        gcode = next(r for r in project_index.listing()["projects"]
                     if r["name"] == "3dbenchy_pla.gcode")
        self.assertEqual(gcode["detail_state"], "ready")
        self.assertTrue(gcode["details"]["sliced"]["hours"] > 0)

    def test_no_slicer_found_is_not_an_error_and_the_library_still_lists(self):
        with patch.dict(os.environ, DEJAVU_ORCA_DIR=str(self.tmp / "nowhere")):
            self.add_sample("3dbenchy_pla.gcode")
            out = project_index.listing()
        self.assertFalse(out["found"])
        self.assertEqual(out["slicers"], [])
        self.assertTrue(out["projects"])

    def test_a_listing_reads_only_a_few_new_projects_and_says_how_many_wait(self):
        for i in range(project_index.DETAILS_PER_REQUEST + 3):
            self.slicer_has(f"p{i}.3mf", sample_files.bambu_style_project())
        first = project_index.listing()
        self.assertEqual(first["pending"], 3)
        states = [r["detail_state"] for r in first["projects"]]
        self.assertEqual(states.count("pending"), 3)
        second = project_index.listing()
        self.assertEqual(second["pending"], 0)
        self.assertTrue(all(r["detail_state"] == "ready" for r in second["projects"]))

    def test_a_project_too_large_to_read_here_is_listed_by_name_and_size(self):
        self.slicer_has("huge.3mf", sample_files.bambu_style_project())
        with patch.object(project_index, "DETAIL_MAX_BYTES", 10):
            r = self.row("huge.3mf")
        self.assertEqual(r["detail_state"], "too_large")
        self.assertIsNone(r["details"])

    def test_a_new_project_shows_up_when_the_slicer_lists_it(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        self.assertEqual(len(project_index.listing()["projects"]), 1)
        self.slicer_has("b.3mf", sample_files.elegoo_style_project())
        self.assertEqual(len(project_index.listing()["projects"]), 2)

    def test_thumbnails_come_from_the_project_and_unknown_keys_give_none(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        self.assertTrue(project_index.thumbnail(key).startswith(b"\x89PNG"))
        self.assertIsNone(project_index.thumbnail("slicer:ffffffffffffffff"))
        self.assertIsNone(project_index.thumbnail("../../etc/passwd"))


class TestPermission(Fixture):
    def test_nothing_in_a_slicers_folder_is_read_until_the_person_says_yes(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        self._clear_links()
        self.assertIsNone(project_index.slicers_allowed())
        with patch.object(orca_import,
                          "scan",
                          side_effect=AssertionError("a slicer folder was read")):
            out = project_index.listing()
        self.assertEqual(out["projects"], [])
        self.assertIsNone(out["slicers_allowed"])
        self.assertFalse(out["found"])

    def test_no_keeps_them_closed_and_a_later_yes_opens_them(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        project_index.set_slicers(False)
        listed = project_index.listing()
        self.assertEqual((listed["projects"], listed["slicers_allowed"]), ([], False))
        project_index.set_slicers(True)
        self.assertEqual([r["name"] for r in project_index.listing()["projects"]], ["a.3mf"])

    def test_a_refused_slicer_cannot_be_opened_thumbnailed_or_shown(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        project_index.set_slicers(False)
        with self.assertRaisesRegex(project_index.ProjectError, "switched off"):
            project_index.open_project(key)
        self.assertIsNone(project_index.thumbnail(key))
        with self.assertRaises(project_index.ProjectError):
            project_index.reveal(key, "show")

    def test_only_a_real_yes_or_no_is_taken(self):
        for bad in ("yes", 1, None, "true"):
            with self.assertRaises(project_index.ProjectError):
                project_index.set_slicers(bad)

    def test_the_library_lists_without_the_permission(self):
        self._clear_links()
        self.add_sample("3dbenchy_pla.gcode")
        self.assertEqual([r["name"] for r in project_index.listing()["projects"]],
                         ["3dbenchy_pla.gcode"])


class TestOpen(Fixture):
    def test_a_makerworld_project_opens_as_a_u1_plate_with_its_plates_kept(self):
        self.slicer_has("Benchy plates.3mf", sample_files.bambu_multiplate_project())
        out = project_index.open_project(self.row("Benchy plates.3mf")["key"])
        self.assertTrue(out["converted"])
        self.assertEqual(out["name"], "Benchy plates_U1.3mf")
        self.assertEqual(out["original"], "Benchy plates.3mf")
        self.assertIn("Snapmaker U1", out["words"][0])
        self.assertIsNone(out["problem"])
        d = project_index.read_details(file_library.read_bytes(out["name"]))
        self.assertTrue(d["ready"])
        self.assertEqual(d["plates"], 3)
        # the original stays as it came
        self.assertTrue(file_library.exists("Benchy plates.3mf"))

    def test_every_source_opens_without_a_separate_converter_step(self):
        builds = {
            "bambu": sample_files.bambu_style_project, "elegoo": sample_files.elegoo_style_project,
            "five colours": sample_files.painted_benchy_project, "prusa": prusa_project
        }
        for label, build in builds.items():
            with self.subTest(label):
                self.slicer_has(f"{label}.3mf", build())
                out = project_index.open_project(self.row(f"{label}.3mf")["key"])
                self.assertTrue(out["converted"], out["problem"])
                self.assertTrue(file_library.exists(out["name"]))
                self.assertIsNone(out["problem"])

    def test_five_colours_are_put_on_four_heads_and_the_words_say_so(self):
        self.slicer_has("five.3mf", sample_files.painted_benchy_project())
        out = project_index.open_project(self.row("five.3mf")["key"])
        self.assertTrue(out["over_heads"])
        self.assertTrue(any("head" in w.lower() for w in out["words"]), out["words"])

    def test_a_project_already_set_up_for_snapmaker_opens_as_it_is(self):
        self.slicer_has("five.3mf", sample_files.bambu_style_project())
        ready = project_index.open_project(self.row("five.3mf")["key"])
        self.slicer_has("ready.3mf", file_library.read_bytes(ready["name"]))
        out = project_index.open_project(self.row("ready.3mf")["key"])
        self.assertFalse(out["converted"])
        self.assertEqual(out["name"], "ready.3mf")
        self.assertIn("Already set up", out["words"][0])

    def test_a_model_with_no_slicer_project_opens_as_a_model(self):
        model = sample_files.build("sample_bambu_studio_layout.3mf")
        with zipfile.ZipFile(io.BytesIO(model)) as z:
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as dst:
                for n in z.namelist():
                    if n != "Metadata/project_settings.config":
                        dst.writestr(n, z.read(n))
        self.slicer_has("bare.3mf", out.getvalue())
        result = project_index.open_project(self.row("bare.3mf")["key"])
        self.assertFalse(result["converted"])
        self.assertIsNone(result["problem"])
        self.assertIn("model", result["words"][0])

    def test_a_file_that_cannot_be_converted_still_comes_in_and_says_why(self):
        self.slicer_has("bad.3mf", b"PK\x03\x04 broken")
        result = project_index.open_project(self.row("bad.3mf")["key"])
        self.assertFalse(result["converted"])
        self.assertTrue(result["problem"]["error"])
        self.assertTrue(file_library.exists("bad.3mf"))

    def test_an_unexpected_converter_error_still_brings_the_project_in_with_a_reason(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        with patch.object(converter_3mf, "convert", side_effect=KeyError("filament_colour")):
            result = project_index.open_project(self.row("a.3mf")["key"])
        self.assertFalse(result["converted"])
        self.assertIn("came in as it is", result["problem"]["error"])
        self.assertTrue(file_library.exists("a.3mf"))

    def test_the_converter_being_off_opens_the_project_as_it_came_and_says_so(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        result = project_index.open_project(self.row("a.3mf")["key"], convert=False)
        self.assertFalse(result["converted"])
        self.assertIn("switched off", result["words"][0])

    def test_opening_again_without_a_change_does_nothing_new(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        first = project_index.open_project(key)
        names = {f["name"] for f in file_library.list_files()["files"]}
        again = project_index.open_project(key)
        self.assertTrue(again["unchanged"])
        self.assertEqual(again["name"], first["name"])
        self.assertEqual({f["name"] for f in file_library.list_files()["files"]}, names)

    def test_a_project_changed_in_the_slicer_is_shown_as_changed_and_the_earlier_copy_stays(self):
        path = self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        project_index.open_project(key)
        self.assertFalse(self.row("a_U1.3mf")["from"]["changed"])
        path.write_bytes(sample_files.elegoo_style_project())
        os.utime(path, (time.time() + 60, time.time() + 60))
        changed = self.row("a_U1.3mf")
        self.assertTrue(changed["from"]["changed"])
        # the row is still the U1 copy ...
        self.assertEqual(changed["key"], "file:a_U1.3mf")
        # ... but Open on it brings the slicer's new version in
        self.assertEqual(changed["open_key"], key)
        again = project_index.open_project(changed["open_key"])
        self.assertFalse(again["unchanged"])
        # the original and the U1 copy
        self.assertEqual(len(again["earlier"]), 2)
        for name in again["earlier"]:
            self.assertTrue(file_library.exists(name))
            self.assertIn("-before-", name)
        after = self.row("a_U1.3mf")
        self.assertFalse(after["from"]["changed"])
        self.assertEqual(after["open_key"], after["key"])

    def test_a_different_file_with_the_same_name_in_files_is_never_overwritten(self):
        mine = sample_files.elegoo_style_project()
        file_library.save("a.3mf", mine)
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = [r for r in project_index.listing()["projects"] if not r["in_files"]][0]["key"]
        out = project_index.open_project(key)
        self.assertEqual(file_library.read_bytes("a.3mf"), mine)
        self.assertNotEqual(out["original"], "a.3mf")

    def test_a_project_gone_from_the_slicers_list_is_refused_in_words(self):
        with self.assertRaisesRegex(project_index.ProjectError, "no longer in your slicer"):
            project_index.open_project("slicer:0123456789abcdef")
        with self.assertRaisesRegex(project_index.ProjectError, "Choose a project"):
            project_index.open_project("../etc/passwd")
        with self.assertRaisesRegex(project_index.ProjectError, "No file called"):
            project_index.open_project("file:nothing.3mf")

    def test_opening_a_library_file_marks_it_recently_opened(self):
        self.add_sample("3dbenchy_pla.gcode")
        project_index.open_project("file:3dbenchy_pla.gcode")
        self.assertEqual(file_library.list_files()["recent"][0], "3dbenchy_pla.gcode")
        self.assertEqual(project_index.listing()["last"], "3dbenchy_pla.gcode")

    def test_the_converter_inspect_never_changes_the_file(self):
        data = sample_files.bambu_style_project()
        before = bytes(data)
        info = converter_3mf.inspect(data)
        self.assertEqual(data, before)
        self.assertEqual(info["source"], "makerworld")
        with self.assertRaises(converter_3mf.ConversionError):
            converter_3mf.inspect(b"nope")
        self.assertIsNotNone(safe_zip.open_archive(data))


class TestCarryOnInTheSlicer(Fixture):
    def test_open_and_show_start_the_programs_the_computer_uses_and_nothing_else(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        with patch.object(project_index.sys, "platform", "linux"), \
                patch.object(project_index.subprocess, "Popen") as popen:
            project_index.reveal(key, "open")
            project_index.reveal(key, "show")
        calls = [c[0][0] for c in popen.call_args_list]
        self.assertEqual(calls[0], ["xdg-open", str(self.dir / "a.3mf")])
        self.assertEqual(calls[1], ["xdg-open", str(self.dir)])
        with patch.object(project_index.sys, "platform", "darwin"), \
                patch.object(project_index.subprocess, "Popen") as popen:
            project_index.reveal(key, "show")
        self.assertEqual(popen.call_args[0][0], ["open", "-R", str(self.dir / "a.3mf")])

    def test_a_missing_program_is_said_in_words_and_a_bad_request_is_refused(self):
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        key = self.row("a.3mf")["key"]
        with patch.object(project_index.sys, "platform", "linux"), \
                patch.object(project_index.subprocess, "Popen", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(project_index.ProjectError, "no program"):
                project_index.reveal(key, "open")
        for bad in ("run", "", None):
            with self.assertRaises(project_index.ProjectError):
                project_index.reveal(key, bad)
        with self.assertRaises(project_index.ProjectError):
            project_index.reveal("slicer:0000000000000000", "open")
        self.add_sample("3dbenchy_pla.gcode")
        with self.assertRaisesRegex(project_index.ProjectError, "Only .3mf"):
            project_index.reveal("file:3dbenchy_pla.gcode", "open")


class TestOpenInSnapmakerOrca(Fixture):
    """Open in Snapmaker Orca: the program the Slicer already uses or finds, started with the project, never a path from the browser."""

    def setUp(self):
        super().setUp()
        self.slicer_has("a.3mf", sample_files.bambu_style_project())
        self.key = self.row("a.3mf")["key"]
        self.programs = tempfile.mkdtemp(prefix="dv-orca-")
        self.addCleanup(shutil.rmtree, self.programs, True)

    def program(self, *parts):
        path = os.path.join(self.programs, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write("#!/bin/sh\n")
        os.chmod(path, 0o755)
        return path

    def found(self, chosen="", elsewhere=""):
        import slicer_bridge
        return (patch.object(slicer_bridge,
                             "slicer_path",
                             lambda settings=None: (chosen, "detected")),
                patch.object(slicer_bridge, "found_elsewhere", lambda fresh=False: elsewhere))

    def test_snapmakers_own_build_is_preferred_and_started_with_the_project(self):
        orca = self.program("OrcaSlicer", "orca-slicer")
        snap = self.program("Snapmaker_Orca", "snapmaker-orca")
        a, b = self.found(orca, snap)
        with a, b, patch.object(project_index.sys, "platform",
                                "linux"), patch.object(project_index.subprocess, "Popen") as popen:
            self.assertEqual(project_index.slicer_app(), (snap, "Snapmaker Orca"))
            result = project_index.reveal(self.key, "orca")
        self.assertEqual(popen.call_args[0][0], [snap, str(self.dir / "a.3mf")])
        self.assertTrue(popen.call_args[1]["start_new_session"])
        self.assertEqual((result["app"], result["words"]),
                         ("Snapmaker Orca", "Opening it in Snapmaker Orca."))

    def test_on_a_mac_the_app_bundle_is_opened_as_finder_would(self):
        snap = self.program("Snapmaker_Orca.app", "Contents", "MacOS", "Snapmaker_Orca")
        a, b = self.found(snap)
        with a, b, patch.object(project_index.sys, "platform",
                                "darwin"), patch.object(project_index.subprocess, "Popen") as popen:
            project_index.reveal(self.key, "orca")
        bundle = os.path.join(self.programs, "Snapmaker_Orca.app")
        self.assertEqual(popen.call_args[0][0], ["open", "-a", bundle, str(self.dir / "a.3mf")])

    def test_on_windows_it_starts_detached(self):
        snap = self.program("Snapmaker_Orca", "snapmaker-orca.exe")
        a, b = self.found(snap)
        with a, b, patch.object(project_index.sys, "platform",
                                "win32"), patch.object(project_index.subprocess, "Popen") as popen:
            project_index.reveal(self.key, "orca")
        self.assertEqual(popen.call_args[0][0], [snap, str(self.dir / "a.3mf")])
        self.assertTrue(popen.call_args[1]["creationflags"] & 0x8)

    def test_orcaslicer_alone_is_named_as_itself(self):
        orca = self.program("OrcaSlicer", "orca-slicer")
        a, b = self.found(orca)
        with a, b, patch.object(project_index.subprocess, "Popen"):
            self.assertEqual(
                project_index.reveal(self.key, "orca")["words"], "Opening it in OrcaSlicer.")
            self.assertEqual(project_index.listing()["slicer_app"], "OrcaSlicer")

    def test_none_found_is_said_in_words_and_nothing_starts(self):
        a, b = self.found("", "")
        with a, b, patch.object(project_index.subprocess, "Popen") as popen:
            self.assertIsNone(project_index.listing()["slicer_app"])
            with self.assertRaisesRegex(project_index.ProjectError, "Snapmaker Orca was not found"):
                project_index.reveal(self.key, "orca")
        popen.assert_not_called()

    def test_only_a_3mf_opens_and_a_program_that_fails_to_start_is_said(self):
        snap = self.program("Snapmaker_Orca", "snapmaker-orca")
        a, b = self.found(snap)
        self.add_sample("3dbenchy_pla.gcode")
        with a, b, patch.object(project_index.subprocess,
                                "Popen",
                                side_effect=PermissionError(13, "Permission denied")):
            with self.assertRaisesRegex(project_index.ProjectError, "Only .3mf"):
                project_index.reveal("file:3dbenchy_pla.gcode", "orca")
            with self.assertRaisesRegex(project_index.ProjectError,
                                        "Snapmaker Orca did not start: Permission denied"):
                project_index.reveal(self.key, "orca")


if __name__ == "__main__":
    unittest.main()

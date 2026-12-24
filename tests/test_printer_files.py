"""
The files a real printer holds, seen from Files > On the printer: the list with the file that is printing marked, rename, delete,
the picture a slicer put in a file, and a download that passes through. Checked against tests/fake_moonraker.py, which follows Moonraker's
file manager (a move replaces a file at the destination; the running file answers 403 "File currently in use"). The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).

    python3 -m unittest tests.test_printer_files
"""

import os
import sys
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import mock_moonraker              # noqa: E402
import modules                     # noqa: E402
import printer_extras as px        # noqa: E402
import watch_only                  # noqa: E402
from test_real_printer import RealPrinterAPI, wait_for      # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"picture" * 30


class TestPureHelpers(unittest.TestCase):
    def test_a_path_is_checked_before_it_goes_anywhere(self):
        self.assertEqual(px.clean_path("/sliced/a b.gcode"), "sliced/a b.gcode")
        self.assertEqual(px.clean_path("x.GCO"), "x.GCO")
        for bad in ("", "../x.gcode", "a/../x.gcode", "a//b.gcode", "./a.gcode", "a.txt",
                    "a\nb.gcode", "a/.thumbs/.."):
            with self.assertRaises(ValueError, msg=repr(bad)):
                px.clean_path(bad)

    def test_a_new_name_keeps_the_folder_and_the_extension(self):
        self.assertEqual(px.rename_pair("sliced/benchy.gcode", "Benchy 2"),
                         ("sliced/benchy.gcode", "sliced/Benchy 2.gcode"))
        self.assertEqual(px.rename_pair("x.gcode", "y.gco"), ("x.gcode", "y.gco"))
        self.assertEqual(px.rename_pair("x.gcode", "  spaced  "), ("x.gcode", "spaced.gcode"))

    def test_a_name_a_computer_could_not_save_is_refused_in_words(self):
        for bad, word in (
            ("", "Type"),
            ("a/b", "can't hold"),
            ("a\\b", "can't hold"),
            ("a:b", "can't hold"),
            ("a\x00b", "can't hold"),
            (".hidden", "letter or a number"),
            ("...", "letter or a number"),
            ("x" * 200, "under"),
            ("x.gcode", "already"),
        ):
            with self.assertRaisesRegex(ValueError, word, msg=repr(bad)):
                px.rename_pair("x.gcode", bad)

    def test_rows_carry_the_name_the_folder_and_which_file_is_printing(self):
        listed = [
            {"path": "sliced/benchy.gcode", "size": 5, "modified": 3},
            {"path": "a.gcode", "size": 1, "modified": 9},
            {"path": "sliced/.thumbs/b-32x32.png", "size": 9, "modified": 9},
            {"path": "../x.gcode", "size": 1, "modified": 1},
        ]
        rows = px.file_rows(listed, printing="sliced/benchy.gcode")
        self.assertEqual([(r["name"], r["folder"], r["printing"]) for r in rows],
                         [("a.gcode", "", False), ("benchy.gcode", "sliced", True)])
        self.assertFalse(any(r["printing"] for r in px.file_rows(listed, printing=None)))

    def test_the_picture_closest_to_300_wide_is_chosen_and_never_one_outside_the_folder(self):
        meta = {"thumbnails": [{"width": 32, "relative_path": ".thumbs/b-32x32.png"},
                               {"width": 300, "relative_path": ".thumbs/b-300x300.png"},
                               {"width": 64, "relative_path": "../b.png"},
                               {"width": 280, "relative_path": "/etc/passwd.png"},
                               {"width": 290, "relative_path": ".thumbs/b.exe"}]}
        self.assertEqual(px.thumbnail_path("sliced/b.gcode", meta), "sliced/.thumbs/b-300x300.png")
        self.assertEqual(px.thumbnail_path("b.gcode", meta), ".thumbs/b-300x300.png")
        self.assertIsNone(
            px.thumbnail_path("b.gcode",
                              {"thumbnails": [{"width": 1, "relative_path": "../x.png"}]}))
        self.assertIsNone(px.thumbnail_path("b.gcode", {}))
        self.assertIsNone(px.thumbnail_path("b.gcode", None))

    def test_a_download_name_is_safe_in_a_header(self):
        self.assertEqual(px.download_name("sliced/Benchy 2.gcode"), "Benchy 2.gcode")
        self.assertEqual(px.download_name('a"bé.gcode'), "a_b_.gcode")
        self.assertEqual(px.download_name("..."), "file.gcode")


class PrinterFilesCase(RealPrinterAPI):
    def setUp(self):
        super().setUp()
        watch_only.reset()
        self.addCleanup(watch_only.reset)
        self.fake.files.update({
            "sliced/benchy.gcode": b"G1 X1\n" * 50, "cube.gcode": b"G28\n", "notes.txt": b"x",
            "sliced/.thumbs/benchy-300x300.png": PNG
        })
        self.fake.metadata["sliced/benchy.gcode"] = {
            "thumbnails": [
                {"width": 32, "height": 32, "size": 9, "relative_path": ".thumbs/benchy-32x32.png"},
                {
                    "width": 300,
                    "height": 300,
                    "size": len(PNG),
                    "relative_path": ".thumbs/benchy-300x300.png",
                },
            ]
        }
        self.printer = mock_moonraker.real_printer(self.pid)
        selection = mock_moonraker.selection_only(self.pid)
        selection.__enter__()
        self.addCleanup(selection.__exit__, None, None, None)

    def paths(self):
        return {r["path"] for r in mock_moonraker.printer_files(500)["files"]}

    def get_raw(self, path):
        try:
            with urlopen(Request(self.base + path), timeout=15) as resp:
                return resp.status, resp.read(), dict(resp.headers)
        except HTTPError as err:
            return err.code, err.read(), dict(err.headers)


class TestListing(PrinterFilesCase):
    def test_the_list_holds_g_code_only_with_names_and_folders(self):
        got = mock_moonraker.printer_files(500)
        self.assertEqual({r["path"] for r in got["files"]}, {"sliced/benchy.gcode", "cube.gcode"})
        row = next(r for r in got["files"] if r["path"] == "sliced/benchy.gcode")
        self.assertEqual((row["name"], row["folder"], row["printing"]),
                         ("benchy.gcode", "sliced", False))
        self.assertIsNone(got["printing"])

    def test_the_route_takes_a_limit(self):
        status, body = self.request("/api/printer/files?limit=1&printer=" + self.pid)
        self.assertEqual((status, len(body["files"])), (200, 1))
        status, body = self.request("/api/printer/files?printer=" + self.pid)
        self.assertEqual(len(body["files"]), 2)

    def test_the_file_that_is_printing_is_marked(self):
        self.printing("sliced/benchy.gcode")
        got = mock_moonraker.printer_files(500)
        self.assertEqual(got["printing"], "sliced/benchy.gcode")
        self.assertEqual({r["path"] for r in got["files"] if r["printing"]},
                         {"sliced/benchy.gcode"})

    def test_a_finished_print_leaves_nothing_marked(self):
        self.printing("cube.gcode")
        self.fake.set("print_stats", state="complete")
        self.assertTrue(wait_for(lambda: mock_moonraker.printer_files(500)["printing"] is None))

    def test_demo_printers_hold_no_files_and_cannot_change_any(self):
        with mock_moonraker.selection_only("u1-workshop"):
            self.assertEqual(mock_moonraker.printer_files(), {"files": [], "demo": True})
            for call in (lambda: mock_moonraker.rename_printer_file("a.gcode", "b"),
                         lambda: mock_moonraker.delete_printer_files(["a.gcode"]),
                         lambda: mock_moonraker.printer_file_picture("a.gcode")):
                with self.assertRaisesRegex(ValueError, "Demo printers"):
                    call()


class TestRename(PrinterFilesCase):
    def test_a_file_is_renamed_in_its_folder(self):
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "sliced/benchy.gcode", "name": "Boat"})
        self.assertEqual((status, body["path"], body["from"]),
                         (200, "sliced/Boat.gcode", "sliced/benchy.gcode"))
        self.assertEqual(self.fake.moved, [("sliced/benchy.gcode", "sliced/Boat.gcode")])
        self.assertIn("sliced/Boat.gcode", self.paths())
        self.assertNotIn("sliced/benchy.gcode", self.paths())

    def test_a_name_that_is_taken_is_refused_and_nothing_is_replaced(self):
        # Moonraker's move replaces a file already there, so Deja Vu1 looks first.
        before = self.fake.files["cube.gcode"]
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "sliced/benchy.gcode", "name": "x"})
        self.assertEqual(status, 200)
        self.fake.files["y.gcode"] = b"other"
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "y.gcode", "name": "cube"})
        self.assertEqual(status, 400)
        self.assertIn("already has a file called cube.gcode", body["error"])
        self.assertEqual(self.fake.files["cube.gcode"], before)
        self.assertEqual(self.fake.moved, [("sliced/benchy.gcode", "sliced/x.gcode")])

    def test_a_missing_file_and_a_bad_name_are_said_in_words(self):
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "gone.gcode", "name": "b"})
        self.assertEqual(status, 400)
        self.assertIn("no longer has that file", body["error"])
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "cube.gcode", "name": "a/b"})
        self.assertEqual(status, 400)
        self.assertIn("can't hold", body["error"])
        self.assertEqual(self.fake.moved, [])

    def test_the_file_that_is_printing_is_left_alone_and_the_printer_is_not_even_asked(self):
        self.printing("sliced/benchy.gcode")
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "sliced/benchy.gcode", "name": "Boat"})
        self.assertEqual(status, 400)
        self.assertIn("printing now", body["error"])
        self.assertEqual(self.fake.moved, [])

    def test_the_printers_own_refusal_is_worded_without_blaming_the_key(self):
        # A print the page has not seen yet: the printer itself says no, with a 403. The generic 403 wording tells people to re-add the printer.
        self.fake.status["print_stats"].update(state="printing", filename="cube.gcode")
        from moonraker_client import PrinterRefused
        with self.assertRaises(PrinterRefused) as caught:
            self.printer.rename_file("cube.gcode", "other")
        words = str(caught.exception)
        self.assertIn("running that file right now", words)
        self.assertNotIn("API key", words)
        self.assertEqual(self.fake.moved, [])

    def test_watch_only_mode_sends_the_printer_nothing(self):
        self.request("/api/app/watch-only", {"on": True})
        status, body = self.request("/api/printer/files/rename?printer=" + self.pid,
                                    {"path": "cube.gcode", "name": "other"})
        self.assertEqual(status, 409)
        self.assertTrue(body.get("watch_only"))
        self.assertEqual(self.fake.moved, [])


class TestDelete(PrinterFilesCase):
    def test_several_files_are_deleted_and_each_result_is_reported(self):
        status, body = self.request("/api/printer/files/delete?printer=" + self.pid, {
            "paths": ["cube.gcode", "sliced/benchy.gcode", "gone.gcode", "../x.gcode", "notes.txt"]
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["deleted"], ["cube.gcode", "sliced/benchy.gcode"])
        reasons = {r["path"]: r["reason"] for r in body["refused"]}
        self.assertEqual(set(reasons), {"gone.gcode", "../x.gcode", "notes.txt"})
        self.assertEqual(self.fake.deleted, ["cube.gcode", "sliced/benchy.gcode"])
        self.assertEqual(self.paths(), set())
        self.assertIn("notes.txt", self.fake.files)            # not a G-code file: never touched

    def test_the_file_that_is_printing_is_protected_in_a_batch(self):
        self.printing("cube.gcode")
        status, body = self.request("/api/printer/files/delete?printer=" + self.pid,
                                    {"paths": ["cube.gcode", "sliced/benchy.gcode"]})
        self.assertEqual(status, 200)
        self.assertEqual(body["deleted"], ["sliced/benchy.gcode"])
        self.assertEqual([(r["path"], "printing now" in r["reason"]) for r in body["refused"]],
                         [("cube.gcode", True)])
        self.assertIn("cube.gcode", self.fake.files)
        self.assertEqual(self.fake.deleted, ["sliced/benchy.gcode"])

    def test_the_printers_own_refusal_in_a_batch_is_in_words(self):
        self.fake.status["print_stats"].update(state="paused", filename="cube.gcode")
        status, body = self.request("/api/printer/files/delete?printer=" + self.pid,
                                    {"paths": ["cube.gcode"]})
        self.assertEqual(status, 200)
        self.assertEqual(body["deleted"], [])
        self.assertIn("running that file right now", body["refused"][0]["reason"])
        self.assertIn("cube.gcode", self.fake.files)

    def test_nothing_chosen_and_too_many_are_handled(self):
        for bad in ({}, {"paths": []}, {"paths": "cube.gcode"}):
            status, body = self.request("/api/printer/files/delete?printer=" + self.pid, bad)
            self.assertEqual(status, 400, bad)
        many = [f"f{i}.gcode" for i in range(80)]
        for name in many:
            self.fake.files[name] = b"x"
        status, body = self.request("/api/printer/files/delete?printer=" + self.pid,
                                    {"paths": many})
        # one request holds at most 50
        self.assertEqual(len(body["deleted"]), 50)

    def test_watch_only_mode_deletes_nothing(self):
        self.request("/api/app/watch-only", {"on": True})
        status, body = self.request("/api/printer/files/delete?printer=" + self.pid,
                                    {"paths": ["cube.gcode"]})
        self.assertEqual(status, 409)
        self.assertTrue(body.get("watch_only"))
        self.assertEqual(self.fake.deleted, [])

    def test_a_switched_off_module_blocks_it(self):
        modules.set_enabled("printer_control", False)
        self.addCleanup(modules.set_enabled, "printer_control", True)
        status, _ = self.request("/api/printer/files/delete?printer=" + self.pid,
                                 {"paths": ["cube.gcode"]})
        self.assertEqual(status, 403)
        self.assertEqual(self.fake.deleted, [])


class TestPictureAndDownload(PrinterFilesCase):
    def test_the_picture_a_slicer_put_in_a_file_is_served_and_kept(self):
        status, body, headers = self.get_raw(
            "/api/printer/files/thumb?path=sliced/benchy.gcode&printer=" + self.pid)
        self.assertEqual((status, body), (200, PNG))
        self.assertEqual(headers["Content-Type"], "image/png")
        asked = len([r for r in self.fake.requests if r[1] == "/server/files/metadata"])
        self.get_raw("/api/printer/files/thumb?path=sliced/benchy.gcode&printer=" + self.pid)
        # the second one came from memory
        self.assertEqual(len([r for r in self.fake.requests if r[1] == "/server/files/metadata"]),
                         asked)

    def test_a_file_with_no_picture_says_so_and_a_hostile_path_is_refused(self):
        status, body, _ = self.get_raw("/api/printer/files/thumb?path=cube.gcode&printer="
                                       + self.pid)
        # empty, not an error: a list asks for every file's picture
        self.assertEqual((status, body), (204, b""))
        for bad in ("../etc/passwd", "a/../../x.gcode", "x.png"):
            status, body, _ = self.get_raw("/api/printer/files/thumb?path=" + bad + "&printer="
                                           + self.pid)
            self.assertEqual(status, 400, bad)

    def test_a_picture_path_that_leaves_the_folder_is_never_fetched(self):
        self.fake.metadata["cube.gcode"] = {
            "thumbnails": [{"width": 300, "relative_path": "../secret.png"}]
        }
        self.fake.files["secret.png"] = PNG
        self.assertIsNone(self.printer.file_picture("cube.gcode"))
        self.assertFalse([r for r in self.fake.requests if "secret" in r[1]])

    def test_a_download_passes_the_file_through_with_a_safe_name(self):
        status, body, headers = self.get_raw(
            "/api/printer/files/download?path=sliced/benchy.gcode&printer=" + self.pid)
        self.assertEqual((status, body), (200, b"G1 X1\n" * 50))
        self.assertEqual(headers["Content-Disposition"], 'attachment; filename="benchy.gcode"')
        self.assertEqual(headers["Content-Length"], str(len(body)))
        status, _, _ = self.get_raw("/api/printer/files/download?path=gone.gcode&printer="
                                    + self.pid)
        self.assertGreaterEqual(status, 400)

    def test_a_download_of_a_path_outside_the_gcodes_folder_is_refused(self):
        for bad in ("../config/printer.cfg", "a/../../x.gcode", "x.cfg"):
            status, _, _ = self.get_raw("/api/printer/files/download?path=" + bad + "&printer="
                                        + self.pid)
            self.assertEqual(status, 400, bad)

    def test_the_picture_and_the_download_follow_the_module_switch(self):
        modules.set_enabled("printer_control", False)
        self.addCleanup(modules.set_enabled, "printer_control", True)
        for route in ("thumb", "download"):
            status, _, _ = self.get_raw(f"/api/printer/files/{route}?path=cube.gcode&printer="
                                        + self.pid)
            self.assertEqual(status, 403, route)


if __name__ == "__main__":
    unittest.main()

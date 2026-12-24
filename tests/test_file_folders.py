"""Library folders: labels on files, kept in the index; the files never move or change name."""

import json
import os
import sys
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "backend"))

import app as dv_app       # noqa: E402
import file_library        # noqa: E402
import storage             # noqa: E402
import modules             # noqa: E402

GCODE = b"; test\nG28\nG1 X10 Y10 E1\n"


def add(name):
    file_library.save(name, GCODE, origin="upload")


class TestFolders(unittest.TestCase):
    def setUp(self):
        file_library.reset()
        for name in ("a.gcode", "b.gcode", "c.gcode"):
            add(name)

    def tearDown(self):
        file_library.reset()

    def names_in(self, folder):
        return sorted(f["name"]
                      for f in file_library.list_files()["files"]
                      if f.get("folder") == folder)

    def test_a_new_library_has_no_folders_and_no_file_is_in_one(self):
        listing = file_library.list_files()
        self.assertEqual(listing["folders"], [])
        self.assertTrue(all("folder" not in f for f in listing["files"]))

    def test_a_folder_can_be_empty_and_survives_a_restart(self):
        listing = file_library.create_folder("Calibration")
        self.assertEqual(listing["folders"], ["Calibration"])
        # read again from the small file, not from memory
        self.assertEqual(file_library.folders(), ["Calibration"])
        self.assertTrue(os.path.isfile(file_library._FOLDERS_PATH))

    def test_names_are_tidied_and_checked(self):
        self.assertEqual(file_library.clean_folder("  Spare   parts "), "Spare parts")
        self.assertEqual(file_library.clean_folder("a\nb"), "a b")
        self.assertEqual(file_library.clean_folder("x" * 40), "x" * 40)
        for bad in ("", "   ", None, "x" * 41, "a\x00b", "a\x07b", "a\x7fb"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                file_library.clean_folder(bad)

    def test_a_name_that_differs_only_in_capitals_is_the_same_folder(self):
        file_library.create_folder("Spare parts")
        file_library.create_folder("SPARE PARTS")
        self.assertEqual(file_library.folders(), ["Spare parts"])
        file_library.set_folder("a.gcode", "spare parts")
        self.assertEqual(self.names_in("Spare parts"), ["a.gcode"])

    def test_putting_a_file_in_a_folder_makes_the_folder_and_keeps_the_file_name(self):
        file_library.set_folder("a.gcode", "Benchy")
        self.assertEqual(file_library.folders(), ["Benchy"])
        self.assertEqual(self.names_in("Benchy"), ["a.gcode"])
        # still on the shelf, same name
        self.assertTrue(os.path.isfile(os.path.join(file_library.FILES_DIR, "a.gcode")))
        self.assertEqual(file_library.describe("a.gcode")["folder"], "Benchy")

    def test_an_empty_name_takes_a_file_out_of_its_folder(self):
        file_library.set_folder("a.gcode", "Benchy")
        file_library.set_folder("a.gcode", "")
        self.assertNotIn("folder", file_library.describe("a.gcode"))
        self.assertEqual(file_library.folders(), ["Benchy"])          # the folder stays, empty

    def test_a_file_that_is_not_in_the_library_is_refused(self):
        with self.assertRaises(ValueError):
            file_library.set_folder("nothing.gcode", "Benchy")
        self.assertEqual(file_library.folders(), [])

    def test_moving_several_files_moves_all_or_none(self):
        file_library.move_files(["a.gcode", "b.gcode"], "Pair")
        self.assertEqual(self.names_in("Pair"), ["a.gcode", "b.gcode"])
        with self.assertRaises(ValueError):
            file_library.move_files(["c.gcode", "ghost.gcode"], "Other")
        self.assertEqual(self.names_in("Other"), [])
        self.assertNotIn("Other", file_library.folders())
        self.assertEqual(self.names_in("Pair"), ["a.gcode", "b.gcode"])
        for bad in ([], None, "a.gcode"):
            with self.assertRaises(ValueError):
                file_library.move_files(bad, "Pair")
        file_library.move_files(["a.gcode", "b.gcode"], None)
        self.assertEqual(self.names_in("Pair"), [])

    def test_renaming_moves_the_files_with_it(self):
        file_library.move_files(["a.gcode", "b.gcode"], "Old")
        listing = file_library.rename_folder("old", "New")
        self.assertEqual(listing["folders"], ["New"])
        self.assertEqual(self.names_in("New"), ["a.gcode", "b.gcode"])
        self.assertEqual(self.names_in("Old"), [])

    def test_renaming_only_the_capitals_is_allowed_and_a_taken_name_is_refused(self):
        file_library.create_folder("one")
        file_library.create_folder("two")
        self.assertEqual(file_library.rename_folder("one", "ONE")["folders"], ["ONE", "two"])
        with self.assertRaises(ValueError):
            file_library.rename_folder("ONE", "Two")
        with self.assertRaises(ValueError):
            file_library.rename_folder("missing", "x")
        self.assertEqual(file_library.folders(), ["ONE", "two"])

    def test_deleting_a_folder_keeps_every_file(self):
        file_library.move_files(["a.gcode", "b.gcode"], "Gone")
        listing = file_library.delete_folder("GONE")
        self.assertEqual(listing["folders"], [])
        self.assertEqual(sorted(f["name"] for f in listing["files"]),
                         ["a.gcode", "b.gcode", "c.gcode"])
        self.assertTrue(all("folder" not in f for f in listing["files"]))
        with self.assertRaises(ValueError):
            file_library.delete_folder("Gone")

    def test_saving_a_file_again_keeps_its_folder_and_deleting_it_leaves_the_folder(self):
        file_library.set_folder("a.gcode", "Keep")
        add("a.gcode")
        self.assertEqual(file_library.describe("a.gcode")["folder"], "Keep")
        file_library.delete("a.gcode")
        self.assertEqual(file_library.folders(), ["Keep"])

    def test_there_is_a_limit_on_folders(self):
        original = file_library.MAX_FOLDERS
        file_library.MAX_FOLDERS = 3
        try:
            for name in ("1", "2", "3"):
                file_library.create_folder(name)
            with self.assertRaises(ValueError):
                file_library.create_folder("4")
            with self.assertRaises(ValueError):
                file_library.set_folder("a.gcode", "4")
            # an existing folder still works at the limit
            file_library.set_folder("a.gcode", "2")
        finally:
            file_library.MAX_FOLDERS = original

    def test_a_damaged_folder_file_is_ignored(self):
        os.makedirs(os.path.dirname(file_library._FOLDERS_PATH), exist_ok=True)
        with open(file_library._FOLDERS_PATH, "w", encoding="utf-8") as fh:
            fh.write('{"folders": ["Good", 7, null, "good", "", {"x": 1}]}')
        self.assertEqual(file_library.folders(), ["Good"])
        # damaged beyond reading and no earlier copy: it starts fresh
        for stale in (storage.prev_path(file_library._FOLDERS_PATH),):
            if os.path.exists(stale):
                os.remove(stale)
        with open(file_library._FOLDERS_PATH, "w", encoding="utf-8") as fh:
            fh.write("not json")
        self.assertEqual(file_library.folders(), [])

    def test_a_damaged_folder_file_is_repaired_from_its_last_good_copy(self):
        file_library.create_folder("One")
        # the copy kept beside the file now holds only One
        file_library.create_folder("Two")
        with open(file_library._FOLDERS_PATH, "w", encoding="utf-8") as fh:
            fh.write("not json")
        self.assertEqual(file_library.folders(), ["One"])

    def test_a_folder_named_in_the_index_but_missing_from_the_small_file_still_shows(self):
        file_library.set_folder("a.gcode", "Orphan")
        os.remove(file_library._FOLDERS_PATH)
        self.assertEqual(file_library.folders(), ["Orphan"])

    def test_reset_forgets_the_folders(self):
        file_library.create_folder("X")
        file_library.reset()
        self.assertEqual(file_library.folders(), [])


class TestFolderRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        file_library.reset()
        modules.reset_state()
        add("a.gcode")
        add("b.gcode")

    def tearDown(self):
        file_library.reset()
        modules.reset_state()

    def call(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.base + path, data=data, method="POST" if data is not None else "GET",
                      headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read())
        except HTTPError as err:
            return err.code, json.loads(err.read() or b"{}")

    def test_make_move_rename_and_delete_over_http(self):
        status, body = self.call("/api/files/folder/create", {"name": "Tests"})
        self.assertEqual((status, body["folders"]), (200, ["Tests"]))
        status, body = self.call("/api/files/folder/move",
                                 {"names": ["a.gcode"], "folder": "Tests"})
        self.assertEqual(status, 200)
        self.assertEqual([f["name"] for f in body["files"] if f.get("folder") == "Tests"],
                         ["a.gcode"])
        status, body = self.call("/api/files/folder/rename", {"name": "Tests", "to": "Final"})
        self.assertEqual((status, body["folders"]), (200, ["Final"]))
        status, body = self.call("/api/files")
        self.assertEqual((status, body["folders"]), (200, ["Final"]))
        self.assertEqual([f["name"] for f in body["files"] if f.get("folder") == "Final"],
                         ["a.gcode"])
        status, body = self.call("/api/files/folder/delete", {"name": "Final"})
        self.assertEqual((status, body["folders"]), (200, []))
        self.assertEqual(len(body["files"]), 2)

    def test_a_refusal_comes_back_in_words(self):
        status, body = self.call("/api/files/folder/create", {"name": ""})
        self.assertEqual(status, 400)
        self.assertIn("name", body["error"].lower())
        status, body = self.call("/api/files/folder/rename", {"name": "nope", "to": "x"})
        self.assertEqual((status, "no folder called nope" in body["error"].lower()), (400, True))
        status, body = self.call("/api/files/folder/move",
                                 {"names": ["ghost.gcode"], "folder": "x"})
        self.assertEqual(status, 400)
        self.assertEqual(file_library.folders(), [])

    def test_the_routes_follow_the_library_switch(self):
        modules.set_enabled("file_library", False)
        for path in ("create", "rename", "delete", "move"):
            status, body = self.call("/api/files/folder/" + path,
                                     {"name": "x", "names": ["a.gcode"], "folder": "x"})
            self.assertEqual((status, body.get("module_disabled")), (403, True), path)
        self.assertEqual(file_library.folders(), [])
        modules.set_enabled("file_library", True)


if __name__ == "__main__":
    unittest.main()

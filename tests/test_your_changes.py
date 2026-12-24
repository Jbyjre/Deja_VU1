"""Your changes: the person's own style.css and script.js, kept in the data folder and loaded after the app's own."""

import io
import json
import os
import re
import shutil
import sys
import unittest
import zipfile
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import app as dv_app         # noqa: E402
import backup                # noqa: E402
import your_changes          # noqa: E402
from frontend_parts import read_frontend   # noqa: E402
from test_api import APITestCase           # noqa: E402


def clear():
    shutil.rmtree(your_changes.folder(), ignore_errors=True)
    for name in ("your_changes.json", ".your_changes.json.prev"):
        try:
            os.remove(os.path.join(your_changes.storage.DATA_DIR, name))
        except OSError:
            pass
    your_changes._forget_stamp()


class TheFolder(unittest.TestCase):
    def setUp(self):
        clear()
        self.addCleanup(clear)

    def test_nothing_loads_until_a_file_exists(self):
        self.assertFalse(your_changes.active())
        self.assertEqual(your_changes.stamp(), "")
        self.assertFalse(your_changes.status()["exists"])

    def test_setup_writes_the_guide_and_two_starters_and_never_overwrites(self):
        your_changes.setup()
        base = your_changes.folder()
        for name in ("style.css", "script.js", "NOTES.md", "AGENTS.md", "CLAUDE.md"):
            self.assertTrue(os.path.isfile(os.path.join(base, name)), name)
        self.assertTrue(os.path.isdir(os.path.join(base, "files")))
        with open(os.path.join(base, "style.css"), "w") as f:
            f.write("body { color: red; }")
        your_changes.setup()
        with open(os.path.join(base, "style.css")) as f:
            self.assertEqual(f.read(), "body { color: red; }")

    def test_the_guide_names_this_copys_folders_and_the_one_rule(self):
        your_changes.setup()
        with open(os.path.join(your_changes.folder(), "AGENTS.md"), encoding="utf-8") as f:
            guide = f.read()
        self.assertIn(your_changes.folder(), guide)
        self.assertIn(your_changes.APP_ROOT, guide)
        self.assertNotIn("@FOLDER@", guide)
        self.assertIn("Write only inside this folder", guide)
        # the emergency stop is named as untouchable
        self.assertIn("#strip-halt", guide)
        with open(os.path.join(your_changes.folder(), "CLAUDE.md"), encoding="utf-8") as f:
            self.assertIn("@AGENTS.md", f.read())

    def test_a_changed_guide_is_rewritten_at_start_and_notes_are_not(self):
        your_changes.setup()
        base = your_changes.folder()
        for name in ("AGENTS.md", "NOTES.md"):
            with open(os.path.join(base, name), "w") as f:
                f.write("old")
        your_changes.refresh_guide()
        with open(os.path.join(base, "AGENTS.md")) as f:
            self.assertNotEqual(f.read(), "old")
        with open(os.path.join(base, "NOTES.md")) as f:
            self.assertEqual(f.read(), "old")

    def test_the_stamp_follows_the_files(self):
        your_changes.setup()
        first = your_changes.stamp()
        self.assertTrue(first)
        with open(os.path.join(your_changes.folder(), "style.css"), "a") as f:
            f.write("a { color: blue; }")
        your_changes._forget_stamp()
        self.assertNotEqual(your_changes.stamp(), first)

    def test_off_and_held_both_stop_loading(self):
        your_changes.setup()
        self.assertTrue(your_changes.active())
        your_changes.set_on(False)
        self.assertFalse(your_changes.active())
        your_changes.set_on(True)
        your_changes.hold("backup")
        self.assertFalse(your_changes.active())
        self.assertEqual(your_changes.status()["held"], "backup")
        your_changes.set_on(True)                              # switching on here ends the hold
        self.assertTrue(your_changes.active())

    def test_only_the_two_files_and_pictures_are_served(self):
        your_changes.setup()
        files = os.path.join(your_changes.folder(), "files")
        with open(os.path.join(files, "logo.png"), "wb") as f:
            f.write(b"\x89PNG")
        with open(os.path.join(files, "page.html"), "w") as f:
            f.write("<script>alert(1)</script>")
        self.assertEqual(your_changes.read("style.css")[1], "text/css; charset=utf-8")
        self.assertEqual(your_changes.read("script.js")[1], "text/javascript; charset=utf-8")
        self.assertEqual(your_changes.read("files/logo.png"), (b"\x89PNG", "image/png"))
        for name in ("files/page.html", "NOTES.md", "AGENTS.md", "../your_changes.json",
                     "files/../style.css", "files/.hidden.png", "files/a/b.png", ""):
            self.assertIsNone(your_changes.read(name), name)

    def test_the_folder_path_is_only_for_this_computer(self):
        your_changes.setup()
        self.assertNotIn("folder", your_changes.status(here=False))
        self.assertNotIn(your_changes.folder(), json.dumps(your_changes.status(here=False)))
        self.assertEqual(your_changes.status(here=True)["folder"], your_changes.folder())


class TheRoutes(APITestCase):
    def setUp(self):
        super().setUp()
        clear()
        self.addCleanup(clear)

    def raw(self, path):
        try:
            with urlopen(self.base + path, timeout=10) as response:
                return response.status, response.headers, response.read()
        except HTTPError as err:
            return err.code, err.headers, err.read()

    def test_set_up_serve_and_switch_off(self):
        status, body = self.get("/api/your-changes")
        self.assertEqual(status, 200)
        self.assertFalse(body["exists"])
        status, body = self.post("/api/your-changes", {"action": "setup"})
        self.assertEqual(status, 200)
        self.assertTrue(body["active"])
        status, headers, data = self.raw("/api/your-changes/style.css")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("text/css"))
        self.assertEqual(headers["Cache-Control"], "no-store")
        status, headers, _ = self.raw("/api/your-changes/script.js")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("text/javascript"))
        status, body = self.post("/api/your-changes", {"action": "on", "on": False})
        self.assertEqual(status, 200)
        self.assertFalse(body["active"])
        # switched off: nothing is served
        self.assertEqual(self.raw("/api/your-changes/style.css")[0], 404)

    def test_the_alive_answer_carries_the_stamp(self):
        self.post("/api/your-changes", {"action": "setup"})
        status, body = self.get("/api/app/alive")
        self.assertEqual(status, 200)
        self.assertEqual(body["your_changes"], your_changes.stamp())
        self.assertTrue(body["your_changes"])

    def test_another_device_can_read_but_never_set_up_open_or_switch(self):
        self.post("/api/your-changes", {"action": "setup"})
        with patch.object(dv_app.DejaVuHandler, "_this_computer", return_value=False):
            status, body = self.get("/api/your-changes")
            self.assertEqual(status, 200)
            self.assertNotIn("folder", body)
            for payload in ({"action": "on", "on": False}, {"action": "setup"}, {"action": "open"}):
                status, body = self.post("/api/your-changes", payload)
                self.assertEqual(status, 403, payload)
                self.assertTrue(body["this_computer_only"])
        self.assertTrue(your_changes.active())

    def test_no_route_writes_the_files(self):
        self.post("/api/your-changes", {"action": "setup"})
        status, body = self.post("/api/your-changes",
                                 {"action": "write", "name": "script.js", "text": "alert(1)"})
        self.assertEqual(status, 400)
        with open(os.path.join(your_changes.folder(), "script.js")) as f:
            self.assertNotIn("alert(1)", f.read())

    def test_a_hostile_name_is_not_found(self):
        self.post("/api/your-changes", {"action": "setup"})
        for name in ("..%2Fyour_changes.json", "files%2F..%2Fstyle.css", "AGENTS.md",
                     "files/x.svg"):
            self.assertEqual(self.raw("/api/your-changes/" + name)[0], 404, name)


class ABackupRestore(unittest.TestCase):
    def setUp(self):
        clear()
        self.addCleanup(clear)

    def test_a_restored_copy_holds_the_changes_off(self):
        your_changes.setup()
        archive = backup.create_backup()
        data = archive[1] if isinstance(archive, tuple) else archive
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn("your-changes/script.js", z.namelist())
        preview = backup.preview_restore(data)
        done = backup.restore({"id": preview["id"], "confirmed": True})
        self.addCleanup(shutil.rmtree, done["folder"], True)
        with open(os.path.join(done["folder"], "data", "your_changes.json")) as f:
            self.assertEqual(json.load(f)["held"], "backup")


class ThePage(unittest.TestCase):
    def test_the_script_loads_with_the_page_and_never_inline(self):
        index = read_frontend("index.html")
        scripts = re.findall(r'<script src="([^"]+)"', index)
        self.assertIn("your-changes.js", scripts)
        self.assertGreater(scripts.index("your-changes.js"), scripts.index("app-start.js"))
        self.assertIn('id="yours-card"', index)
        self.assertIn("['yours', 'Your changes', ['#yours-card']]", read_frontend("app-shell.js"))
        self.assertIn("['yours', 'Your changes', 'settings', 'modules', 'yours'",
                      read_frontend("rail.js"))

    def test_the_calls_the_guide_promises_exist(self):
        js = read_frontend("your-changes.js")
        with open(os.path.join(ROOT, "backend", "reference", "your-changes-guide.md"),
                  encoding="utf-8") as f:
            guide = f.read()
        for call in sorted(set(re.findall(r"YourChanges\.([a-zA-Z]+)\(", guide))):
            self.assertRegex(js, r"\b" + call + r"\b", call)
        self.assertIn("?mine=0", guide)
        self.assertIn("params.get('mine') === '0'", js)

    def test_the_page_never_writes_the_files(self):
        js = read_frontend("your-changes.js")
        posts = re.findall(r"postJSON\('/api/your-changes', \{ action: '?([a-z]+)", js)
        self.assertTrue(posts)
        self.assertNotIn("write", posts)


if __name__ == "__main__":
    unittest.main()

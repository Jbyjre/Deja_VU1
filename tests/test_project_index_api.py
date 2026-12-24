"""The Projects routes over real HTTP: the list, its pictures, Open, and the slicer hand-off."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import app as dv_app         # noqa: E402
import file_library          # noqa: E402
import modules               # noqa: E402
import project_index         # noqa: E402
import sample_files          # noqa: E402
from test_api import APITestCase   # noqa: E402


class TestProjectRoutes(APITestCase):
    def setUp(self):
        super().setUp()
        file_library.reset()
        project_index._cache.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "BambuStudio"
        root.mkdir()
        self.dir = Path(tmp.name) / "projects"
        self.dir.mkdir()
        self.path = self.dir / "Benchy plates.3mf"
        self.path.write_bytes(sample_files.bambu_multiplate_project())
        (root
         / "BambuStudio.conf").write_text(json.dumps({"recent_projects": {"001": str(self.path)}}))
        env = patch.dict(os.environ, DEJAVU_ORCA_DIR=str(root))
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(file_library.reset)
        self._forget()
        self.addCleanup(self._forget)
        project_index.set_slicers(True)

    def _forget(self):
        for leftover in (project_index._LINKS_PATH, project_index._SETTINGS_PATH):
            if os.path.exists(leftover):
                os.remove(leftover)

    def test_the_list_holds_the_slicers_project_and_no_path(self):
        status, body = self.get("/api/projects")
        self.assertEqual(status, 200)
        self.assertEqual([p["name"] for p in body["projects"]], ["Benchy plates.3mf"])
        self.assertEqual(body["projects"][0]["details"]["plates"], 3)
        self.assertNotIn(str(self.dir), json.dumps(body))

    def test_the_picture_route_serves_the_projects_own_picture(self):
        key = self.get("/api/projects")[1]["projects"][0]["key"]
        with urlopen(self.base + "/api/projects/thumb?key=" + key.replace(":", "%3A"),
                     timeout=10) as response:
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertTrue(response.read().startswith(b"\x89PNG"))
        status, body = self.get("/api/projects/thumb?key=slicer%3A0000000000000000")
        self.assertEqual(status, 404)

    def test_open_sets_the_project_up_and_says_what_it_did(self):
        key = self.get("/api/projects")[1]["projects"][0]["key"]
        status, body = self.post("/api/projects/open", {"key": key})
        self.assertEqual(status, 200)
        self.assertTrue(body["converted"])
        self.assertEqual(body["name"], "Benchy plates_U1.3mf")
        self.assertEqual(body["file"]["name"], body["name"])
        self.assertTrue(body["words"])
        status, listed = self.get("/api/projects")
        names = [p["name"] for p in listed["projects"]]
        # one row: the U1 copy, the original beside it
        self.assertEqual(names, ["Benchy plates_U1.3mf"])
        self.assertEqual(listed["projects"][0]["from"]["original"], "Benchy plates.3mf")

    def test_a_request_the_list_cannot_serve_is_refused_in_words(self):
        status, body = self.post("/api/projects/open", {"key": "slicer:0123456789abcdef"})
        self.assertEqual(status, 400)
        self.assertIn("no longer in your slicer", body["error"])
        status, body = self.post("/api/projects/open", {})
        self.assertEqual(status, 400)

    def test_switching_the_converter_off_opens_it_as_it_came(self):
        key = self.get("/api/projects")[1]["projects"][0]["key"]
        modules.set_enabled("converter", False)
        self.addCleanup(modules.set_enabled, "converter", True)
        status, body = self.post("/api/projects/open", {"key": key})
        self.assertEqual(status, 200)
        self.assertFalse(body["converted"])
        self.assertIn("switched off", body["words"][0])

    def test_a_switched_off_files_module_answers_403_on_every_projects_route(self):
        modules.set_enabled("file_library", False)
        self.addCleanup(modules.set_enabled, "file_library", True)
        self.assertEqual(self.get("/api/projects")[0], 403)
        self.assertEqual(self.get("/api/projects/thumb?key=file%3Ax.3mf")[0], 403)
        self.assertEqual(self.post("/api/projects/open", {"key": "file:x.3mf"})[0], 403)
        self.assertEqual(
            self.post("/api/projects/reveal", {"key": "file:x.3mf", "how": "open"})[0], 403)
        self.assertEqual(self.post("/api/projects/settings", {"slicers": True})[0], 403)

    def test_the_slicer_hand_off_starts_a_program_only_for_this_computer(self):
        key = self.get("/api/projects")[1]["projects"][0]["key"]
        with patch.object(project_index.subprocess, "Popen") as popen, \
                patch.object(project_index.sys, "platform", "linux"):
            status, body = self.post("/api/projects/reveal", {"key": key, "how": "show"})
            self.assertEqual((status, body["ok"]), (200, True))
            self.assertEqual(popen.call_count, 1)
        with patch.object(project_index.subprocess, "Popen") as popen, \
                patch.object(dv_app.DejaVuHandler, "_this_computer", return_value=False):
            status, body = self.post("/api/projects/reveal", {"key": key, "how": "open"})
            self.assertEqual(status, 403)
            popen.assert_not_called()

    def test_the_browser_can_not_name_a_path_to_open(self):
        for key in ("/etc/passwd", "slicer:/etc/passwd", "file:../../etc/passwd"):
            with patch.object(project_index.subprocess, "Popen") as popen:
                status, body = self.post("/api/projects/reveal", {"key": key, "how": "open"})
                self.assertEqual(status, 400, key)
                popen.assert_not_called()

    def test_the_permission_is_asked_once_and_only_this_computer_can_answer(self):
        project_index.set_slicers(False)
        self.assertEqual(self.get("/api/projects")[1]["slicers_allowed"], False)
        self.assertEqual(self.get("/api/projects")[1]["projects"], [])
        status, body = self.post("/api/projects/settings", {"slicers": True})
        self.assertEqual((status, body["slicers_allowed"]), (200, True))
        self.assertEqual(len(self.get("/api/projects")[1]["projects"]), 1)
        with patch.object(dv_app.DejaVuHandler, "_this_computer", return_value=False):
            status, body = self.post("/api/projects/settings", {"slicers": False})
        self.assertEqual(status, 403)
        self.assertTrue(project_index.slicers_allowed())
        self.assertEqual(self.post("/api/projects/settings", {"slicers": "yes"})[0], 400)

    def test_the_route_is_in_the_module_table_so_a_switched_off_page_never_asks(self):
        self.assertEqual(dv_app.module_routes().get("/api/projects"), "file_library")


if __name__ == "__main__":
    unittest.main()

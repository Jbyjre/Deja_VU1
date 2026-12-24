"""The parts routes over real HTTP: the list, start, use, recheck, rename and forget, with the module switch and bad input."""

import json
import os
import sys
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import ai_assistant  # noqa: E402
import file_library  # noqa: E402
import mesh_tools  # noqa: E402
import modules  # noqa: E402
import part_versions  # noqa: E402
from test_api import APITestCase  # noqa: E402
from test_part_check import box  # noqa: E402


class TestPartRoutes(APITestCase):
    def setUp(self):
        super().setUp()
        file_library.reset()
        part_versions.reset()
        modules.reset_state()
        self.addCleanup(file_library.reset)
        self.addCleanup(part_versions.reset)
        self.addCleanup(modules.reset_state)

    def test_the_list_is_empty_at_first_and_then_holds_what_was_made(self):
        status, body = self.get("/api/parts")
        self.assertEqual((status, body["parts"], body["default_material"]), (200, [], "PLA"))
        self.assertEqual(body["materials"]["PLA"], 1.24)
        made = ai_assistant._make_shape("box", width=40, depth=20, height=10, name="bracket")
        status, body = self.get("/api/parts")
        part = body["parts"][0]
        self.assertEqual((part["name"], part["current"], len(part["versions"])), ("bracket", 1, 1))
        version = part["versions"][0]
        self.assertEqual((version["file"], version["state"], version["check"]["volume_cm3"]),
                         (made["saved_as"], "ok", 8.0))
        self.assertNotIn("stamp", version)

    def upload(self, name, data, keep=False):
        req = Request(self.base + "/api/files/upload?name=" + name + ("&keep=1" if keep else ""),
                      data=data,
                      method="POST",
                      headers={"Content-Type": "application/octet-stream"})
        with urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())

    def test_an_upload_that_asks_to_keep_never_replaces_a_library_file(self):
        first = mesh_tools.to_binary_stl(box())
        second = mesh_tools.to_binary_stl(box(w=50))
        status, one = self.upload("plate.stl", first, keep=True)
        self.assertEqual((status, one["name"]), (200, "plate.stl"))
        status, two = self.upload("plate.stl", second, keep=True)
        self.assertEqual((status, two["name"]), (200, "plate-2.stl"))
        self.assertEqual(file_library.read_bytes("plate.stl"), first)
        self.assertEqual(file_library.read_bytes("plate-2.stl"), second)
        # without the option an upload still behaves as before: the same name is replaced
        status, three = self.upload("plate.stl", second)
        self.assertEqual((status, three["name"]), (200, "plate.stl"))
        self.assertEqual(file_library.read_bytes("plate.stl"), second)

    def test_start_use_rename_recheck_and_forget(self):
        file_library.save("clip.stl", mesh_tools.to_binary_stl(box()), origin="upload")
        status, part = self.post("/api/parts/start", {"file": "clip.stl"})
        self.assertEqual((status, part["name"]), (200, "clip"))
        ai_assistant._edit_model("clip.stl", scale=2)
        status, part = self.post("/api/parts/use", {"part": part["id"], "version": 1})
        self.assertEqual((status, part["current"]), (200, 1))
        status, part = self.post("/api/parts/rename", {"part": part["id"], "name": "Wall clip"})
        self.assertEqual((status, part["name"]), (200, "Wall clip"))
        status, part = self.post("/api/parts/recheck", {"part": "Wall clip", "version": 2})
        self.assertEqual((status, part["versions"][1]["check"]["volume_cm3"]), (200, 48.0))
        status, gone = self.post("/api/parts/forget", {"part": part["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(len(gone["files_kept"]), 2)
        self.assertTrue(file_library.exists("clip.stl"))
        self.assertEqual(self.get("/api/parts")[1]["parts"], [])

    def test_bad_input_is_refused_in_words_not_with_a_crash(self):
        for path, body, words in (
            ("/api/parts/start", {"file": "nothing.stl"}, "no file called"),
            ("/api/parts/start", {}, ""),
            ("/api/parts/use", {"part": "nothing", "version": 1}, "no such part"),
            ("/api/parts/rename", {"part": "nothing", "name": "x"}, "no such part"),
            ("/api/parts/forget", {"part": "nothing"}, "no such part"),
            ("/api/parts/start", {"file": "../../etc/passwd"}, ""),
        ):
            with self.subTest(path=path, body=body):
                status, answer = self.post(path, body)
                self.assertEqual(status, 400, answer)
                self.assertIn(words, answer["error"])

    def test_an_unknown_verb_is_404(self):
        self.assertEqual(self.post("/api/parts/explode", {})[0], 404)

    def test_with_the_assistant_switched_off_the_parts_routes_answer_403(self):
        modules.set_enabled("ai_assistant", False)
        self.addCleanup(modules.set_enabled, "ai_assistant", True)
        self.assertEqual(self.get("/api/parts")[0], 403)
        self.assertEqual(self.post("/api/parts/start", {"file": "x.stl"})[0], 403)

    def test_a_cross_site_post_is_refused_like_every_other(self):
        request = Request(self.base + "/api/parts/forget",
                          data=b'{"part": "x"}',
                          method="POST",
                          headers={
                              "Content-Type": "application/json", "Origin": "https://evil.example",
                              "Sec-Fetch-Site": "cross-site"
                          })
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 403)


if __name__ == "__main__":
    unittest.main()

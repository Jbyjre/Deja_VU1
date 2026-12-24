"""
STEP models into the Slicer (backend/step_import.py, POST /api/slicer/step).

There is no slicing engine here, so a small stand-in plays its part the way the engine's source says the real one does: given
`--export-stls <folder> <model.step>` it loads the model and writes each object as an STL file in that folder (CLI
`export_models`). It can be told to write one object, two, nothing (a file it cannot read) or to hang.
"""

import http.client
import json
import os
import stat
import sys
import tempfile
import textwrap
import threading
import unittest
from unittest import mock

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))

import app as dv_app        # noqa: E402
import file_library         # noqa: E402
import mesh_tools           # noqa: E402
import modules              # noqa: E402
import slicer_bridge        # noqa: E402
import step_import          # noqa: E402

FAKE_ENGINE = textwrap.dedent('''\
    #!{python}
    import json, os, struct, sys, time
    args = sys.argv[1:]
    with open(os.environ["FAKE_STEP_ARGS"], "w") as fh:
        json.dump(args, fh)
    mode = os.environ.get("FAKE_STEP_MODE", "one")
    if mode == "hang":
        time.sleep(30)
    out = args[args.index("--export-stls") + 1]
    def cube(path, dx):
        tris = []
        for z in (0.0, 10.0):
            tris.append(((dx, 0, z), (dx + 10, 0, z), (dx + 10, 10, z)))
            tris.append(((dx, 0, z), (dx + 10, 10, z), (dx, 10, z)))
        with open(path, "wb") as fh:
            fh.write(b" " * 80 + struct.pack("<I", len(tris)))
            for t in tris:
                fh.write(struct.pack("<12fH", 0, 0, 1, *[c for p in t for c in p], 0))
    if mode == "none":
        sys.exit(1)
    cube(os.path.join(out, "model_1.stl"), 0)
    if mode == "two":
        cube(os.path.join(out, "model_2.stl"), 20)
''')


@unittest.skipIf(os.name == "nt", "the stand-in engine is a script with a #! line")
class StepImport(unittest.TestCase):
    def setUp(self):
        file_library.reset()
        self.tmp = tempfile.mkdtemp(prefix="dv-step-test-")
        self.engine = os.path.join(self.tmp, "snapmaker-orca")
        with open(self.engine, "w") as fh:
            fh.write(FAKE_ENGINE.format(python=sys.executable))
        os.chmod(self.engine, os.stat(self.engine).st_mode | stat.S_IEXEC)
        self.args_file = os.path.join(self.tmp, "args.json")
        os.environ.update({
            "FAKE_STEP_MODE": "one", "FAKE_STEP_ARGS": self.args_file,
            slicer_bridge.ENV_PATH: self.engine
        })
        self.addCleanup(self._clean)

    def _clean(self):
        for key in ("FAKE_STEP_MODE", "FAKE_STEP_ARGS", slicer_bridge.ENV_PATH):
            os.environ.pop(key, None)
        file_library.reset()

    def test_a_step_file_becomes_an_stl_in_the_library(self):
        result = step_import.convert("Bracket v2.step", b"ISO-10303-21; a stand-in shape")
        self.assertEqual(result["name"], "Bracket v2.stl")
        self.assertEqual(result["objects"], 1)
        self.assertIn("ready", result["words"])
        entry = file_library.describe("Bracket v2.stl")
        self.assertEqual(entry["origin"], "step")
        self.assertIn("Bracket v2.step", entry["note"])
        self.assertEqual(len(mesh_tools.parse_stl(file_library.read_bytes("Bracket v2.stl"))), 4)

    def test_the_command_is_the_engines_own_export_and_never_carries_the_persons_file_name(self):
        step_import.convert("Bracket; rm -rf ~.stp", b"ISO-10303-21;")
        with open(self.args_file) as fh:
            args = json.load(fh)
        self.assertEqual(args[0], "--export-stls")
        self.assertTrue(args[-1].endswith("model.stp"))
        self.assertNotIn("Bracket", " ".join(args))

    def test_several_objects_are_joined_and_the_words_say_split_separates_them(self):
        os.environ["FAKE_STEP_MODE"] = "two"
        result = step_import.convert("assembly.STEP", b"ISO-10303-21;")
        self.assertEqual(result["objects"], 2)
        self.assertIn("Split", result["words"])
        self.assertEqual(len(mesh_tools.parse_stl(file_library.read_bytes(result["name"]))), 8)

    def test_an_existing_file_is_never_replaced(self):
        file_library.save("part.stl", mesh_tools.to_binary_stl([((0, 0, 0), (1, 0, 0), (0, 1, 0))]))
        result = step_import.convert("part.step", b"ISO-10303-21;")
        self.assertEqual(result["name"], "part-2.stl")
        self.assertEqual(len(mesh_tools.parse_stl(file_library.read_bytes("part.stl"))), 1)

    def test_a_file_the_engine_cannot_read_is_refused_in_words_and_adds_nothing(self):
        os.environ["FAKE_STEP_MODE"] = "none"
        with self.assertRaises(step_import.StepError) as caught:
            step_import.convert("broken.step", b"not a step file")
        self.assertIn("could not read broken.step", str(caught.exception))
        self.assertFalse(file_library.exists("broken.stl"))

    def test_an_engine_that_hangs_is_stopped(self):
        os.environ["FAKE_STEP_MODE"] = "hang"
        with mock.patch.object(step_import, "TIMEOUT_SECONDS", 1):
            with self.assertRaises(step_import.StepError) as caught:
                step_import.convert("slow.step", b"ISO-10303-21;")
        self.assertIn("was stopped", str(caught.exception))

    def test_no_engine_says_how_to_get_one(self):
        os.environ.pop(slicer_bridge.ENV_PATH, None)
        with mock.patch.object(slicer_bridge, "slicer_path", lambda settings=None:
                               ("", "settings")):
            with self.assertRaises(step_import.StepError) as caught:
                step_import.convert("part.step", b"ISO-10303-21;")
        self.assertIn("Engine button", str(caught.exception))

    def test_only_step_names_are_taken(self):
        for name in ("part.stl", "part.step.exe", ""):
            with self.assertRaises(step_import.StepError):
                step_import.convert(name, b"x")
        self.assertTrue(step_import.is_step("A.STP"))


@unittest.skipIf(os.name == "nt", "the stand-in engine is a script with a #! line")
class StepRoute(StepImport):
    @classmethod
    def setUpClass(cls):
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, name, data):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request("POST",
                         "/api/slicer/step?name=" + name,
                         body=data,
                         headers={
                             "Host": f"localhost:{self.port}",
                             "Content-Type": "application/octet-stream"
                         })
            reply = conn.getresponse()
            return reply.status, json.loads(reply.read())
        finally:
            conn.close()

    def test_the_route_converts_and_answers_the_new_name(self):
        status, body = self.post("Bracket.step", b"ISO-10303-21;")
        self.assertEqual(status, 200, body)
        self.assertEqual(body["name"], "Bracket.stl")
        self.assertTrue(file_library.exists("Bracket.stl"))

    def test_the_route_refuses_other_files_and_unreadable_ones_in_words(self):
        status, body = self.post("Bracket.stl", b"solid x")
        self.assertEqual(status, 400)
        self.assertIn(".step", body["error"])
        os.environ["FAKE_STEP_MODE"] = "none"
        status, body = self.post("Broken.step", b"x")
        self.assertEqual(status, 400)
        self.assertIn("could not read", body["error"])

    def test_the_route_follows_the_module_switches(self):
        for module in ("auto_print", "file_library"):
            with mock.patch.object(modules, "is_enabled", lambda m, module=module: m != module):
                status, _ = self.post("Bracket.step", b"ISO-10303-21;")
            self.assertEqual(status, 403, module)


if __name__ == "__main__":
    unittest.main()

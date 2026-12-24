"""The Deja Vu1 plugin for OrcaSlicer (orca-plugin/): its helpers, and the plugin loaded with a stand-in `orca` module.

The stand-in follows OrcaSlicer's plugin pages (the developer reference): a script capability, a slicing-pipeline
capability that runs at G-code post-processing, `orca.host.ui` dialogs and docked panels, `@orca.plugin` on one
package class. Nothing here runs inside a real OrcaSlicer.
"""

import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import file_library          # noqa: E402
import fleet                 # noqa: E402
import live_feed             # noqa: E402
import mock_moonraker        # noqa: E402
import sample_files          # noqa: E402
from test_api import APITestCase   # noqa: E402

PLUGIN_DIR = os.path.join(ROOT, "orca-plugin", "deja-vu1")
PLUGIN = os.path.join(PLUGIN_DIR, "deja_vu1.py")


def _load(with_orca):
    """Import the plugin file fresh, with or without a stand-in `orca` module."""
    saved = sys.modules.pop("orca", None)
    try:
        if with_orca:
            sys.modules["orca"] = with_orca
        spec = importlib.util.spec_from_file_location("deja_vu1_plugin_under_test", PLUGIN)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.modules.pop("orca", None)
        if saved is not None:
            sys.modules["orca"] = saved


def stand_in_orca():
    """The parts of OrcaSlicer's `orca` module the plugin uses, recording what it is asked to do."""
    orca = types.ModuleType("orca")
    orca.calls = {"permissions": [], "registered": [], "messages": [], "panels": []}

    class ExecutionResult:
        def __init__(self, status, message=""):
            self.status, self.message = status, message

        @classmethod
        def success(cls, message="", data=""):
            return cls("success", message)

        @classmethod
        def skipped(cls, message=""):
            return cls("skipped", message)

        @classmethod
        def failure(cls, status, message, data=""):
            return cls("failure", message)

    class Capability:
        config = ""

        def get_config(self):
            return self.config

    class Panel:
        def __init__(self, html, on_message, on_close):
            self.html, self.on_message, self.on_close, self.posted, self.open = html, on_message, on_close, [], True

        def post(self, payload):
            self.posted.append(payload)

        def is_open(self):
            return self.open

        def show(self):
            self.open = True

    def create_dock_panel(html, title, width, height, on_message, on_close, dock):
        panel = Panel(html, on_message, on_close)
        orca.calls["panels"].append({"title": title, "dock": dock, "panel": panel})
        return panel

    orca.ExecutionResult = ExecutionResult
    orca.PluginResult = types.SimpleNamespace(RecoverableError="recoverable", FatalError="fatal")
    orca.script = types.SimpleNamespace(ScriptPluginCapabilityBase=Capability)
    orca.slicing = types.SimpleNamespace(
        SlicingPipelineCapabilityBase=Capability,
        Step=types.SimpleNamespace(psGCodePostProcess="post", psSlicing="slicing"),
    )
    orca.host = types.SimpleNamespace(
        ui=types.SimpleNamespace(message=lambda text, title="", buttons="ok", icon="info": orca.
                                 calls["messages"].append((icon, text)) or "ok",
                                 create_dock_panel=create_dock_panel))
    orca.base = object
    orca.plugin_classes = []
    orca.plugin = lambda cls: orca.plugin_classes.append(cls) or cls
    orca.request_permissions = lambda **kw: orca.calls["permissions"].append(kw)
    orca.register_capability = lambda cls: orca.calls["registered"].append(cls)
    return orca


class TheFolder(unittest.TestCase):
    def test_one_entry_file_its_own_licence_and_a_read_me(self):
        # OrcaSlicer loads a plugin folder holding exactly one .py or .whl entry file.
        entries = [n for n in os.listdir(PLUGIN_DIR) if n.endswith((".py", ".whl"))]
        self.assertEqual(entries, ["deja_vu1.py"])
        with open(os.path.join(ROOT, "orca-plugin", "LICENSE"), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("GNU AFFERO GENERAL PUBLIC LICENSE"))
        with open(os.path.join(ROOT, "orca-plugin", "README.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("AGPL", text)
        self.assertIn("orca_plugins", text)

    def test_the_metadata_block_names_the_plugin(self):
        with open(PLUGIN, encoding="utf-8") as f:
            head = f.read(800)
        self.assertTrue(head.startswith("# /// script"))
        self.assertIn('# name = "Deja Vu1"', head)
        self.assertIn("[tool.orcaslicer.plugin]", head)

    def test_standard_library_only_and_no_inline_handlers_in_the_panel(self):
        plugin = _load(None)
        with open(PLUGIN, encoding="utf-8") as f:
            source = f.read()
        self.assertIn("# dependencies = []", source)
        self.assertNotRegex(plugin.PANEL, r"\son[a-z]+=")
        self.assertNotIn("innerHTML", plugin.PANEL)


class Helpers(unittest.TestCase):
    def setUp(self):
        self.p = _load(None)

    def test_addresses(self):
        c = self.p.clean_address
        self.assertEqual(c("localhost:8000"), "http://localhost:8000")
        self.assertEqual(c("http://192.168.1.20:8000/"), "http://192.168.1.20:8000")
        self.assertEqual(c("https://dv.example.ts.net"), "https://dv.example.ts.net")
        for bad in ("", "ftp://x", "http://user:pw@host", "http://host/path", "http://host?x=1",
                    "javascript:alert(1)"):
            self.assertIsNone(c(bad), bad)

    def test_settings_keep_only_checked_values(self):
        s = self.p.settings
        self.assertEqual(s(""), self.p.DEFAULT_CONFIG)
        self.assertEqual(s("not json")["address"], "http://localhost:8000")
        got = s(
            json.dumps({"address": "10.0.0.5:9000", "after_export": "off", "refresh_seconds": 10}))
        self.assertEqual(
            got, {"address": "http://10.0.0.5:9000", "after_export": "off", "refresh_seconds": 10})
        self.assertEqual(
            s(json.dumps({"after_export": "print", "refresh_seconds": 0.5}))["after_export"],
            "check")
        self.assertEqual(s(json.dumps({"refresh_seconds": True}))["refresh_seconds"], 5)

    def test_file_names(self):
        self.assertEqual(self.p.file_name("Cube_PLA_1h.gcode", "/tmp/x.gcode.pp"),
                         "Cube_PLA_1h.gcode")
        self.assertEqual(self.p.file_name("", "C:\\Users\\a\\plate_1.gcode"), "plate_1.gcode")
        self.assertEqual(self.p.file_name("part.3mf", ""), "part.gcode")

    def test_the_verdict_in_words(self):
        w = self.p.verdict_words
        level, text = w({"verdict": "blocked", "blocking": ["T2 holds PETG, the file wants PLA"]},
                        "a.gcode")
        self.assertEqual(level, "error")
        self.assertIn("would refuse a.gcode", text)
        self.assertIn("T2 holds PETG", text)
        level, text = w(
            {
                "verdict": "confirm",
                "warnings": ["Maintenance overdue"],
                "estimated_hours": 2.5,
                "filament_grams": 40,
            },
            "a.gcode",
        )
        self.assertEqual(level, "warning")
        self.assertIn("About 2.5 h and 40 g.", text)
        self.assertEqual(w({"verdict": "clear"}, "a.gcode")[0], "info")
        self.assertIn("no printer is connected",
                      w({"connected": False, "demo": False}, "a.gcode")[1])
        self.assertIn("through Confirm Print", w({"verdict": "clear"}, "a.gcode")[1])

    def test_panel_data_keeps_plain_values_only(self):
        data = self.p.panel_data({
            "printers": [{
                "name": "U1", "state": "printing", "progress": 41.27, "remaining_hours": 1.5,
                "docks": {
                    "T1": {
                        "color": "#112233", "material": "PLA", "loaded": True, "status": "active"
                    }, "T0": {"color": "red;background:url(x)", "loaded": False}
                }
            }]
        })
        row = data["printers"][0]
        self.assertEqual(row["progress"], 41.3)
        self.assertEqual([h["head"] for h in row["heads"]], ["T0", "T1"])
        self.assertIsNone(row["heads"][0]["colour"])
        self.assertTrue(row["heads"][1]["active"])
        self.assertEqual(self.p.panel_data({"connected": False, "demo": False})["printers"], [])

    def test_nobody_answering_is_said_in_words(self):
        message = self.p.ask_for_panel("http://127.0.0.1:9")
        self.assertEqual(message["type"], "error")
        self.assertIn("not answering", message["text"])
        with tempfile.NamedTemporaryFile(suffix=".gcode", delete=False) as f:
            f.write(b"G28\n")
        try:
            level, text = self.p.check_export("http://127.0.0.1:9", f.name, "x.gcode")
        finally:
            os.unlink(f.name)
        self.assertEqual(level, "warning")
        self.assertIn("Start Deja Vu1", text)


class AgainstDejaVu1(APITestCase):
    """The plugin's own requests against the real server."""

    def setUp(self):
        super().setUp()
        self.p = _load(None)
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "plate_1.gcode")
        with open(self.path, "wb") as f:
            f.write(sample_files.benchy_gcode().encode())

    def tearDown(self):
        try:
            file_library.delete("Orca_plate.gcode")
        except (OSError, ValueError, KeyError):
            pass
        super().tearDown()

    def test_an_export_is_kept_in_files_and_confirm_print_answers(self):
        with open(self.path, "rb") as f:
            before = f.read()
        with mock.patch.object(mock_moonraker, "is_connected", return_value=True):
            level, text = self.p.check_export(self.base, self.path, "Orca_plate.gcode")
        self.assertIn(level, ("info", "warning", "error"))
        self.assertIn("Orca_plate.gcode", text)
        self.assertIn("Confirm Print", text)
        self.assertTrue(os.path.exists(os.path.join(file_library.FILES_DIR, "Orca_plate.gcode")))
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), before, "the export itself is never rewritten")

    def test_the_panel_reads_the_printers(self):
        # The fleet route's rows come from the live feed; a row built the way it builds them stands in for its tick.
        row = fleet.summary_for("u1-workshop")
        with mock.patch.object(
            live_feed, "fleet_snapshot", return_value={"printers": [{**row, "demo": False}]}
        ), mock.patch.object(mock_moonraker, "any_connected", return_value=True):
            data = self.p.panel_data(self.p.get_json(self.base, "/api/fleet"))
        self.assertEqual(len(data["printers"]), 1)
        self.assertEqual(len(data["printers"][0]["heads"]), 4)
        self.assertTrue(
            all(isinstance(h["head"], str) for row in data["printers"] for h in row["heads"]))


class InsideAStandInOrca(unittest.TestCase):
    def setUp(self):
        self.orca = stand_in_orca()
        self.p = _load(self.orca)

    def test_one_package_two_capabilities_and_the_address_asked_for(self):
        self.assertEqual(len(self.orca.plugin_classes), 1)
        self.orca.plugin_classes[0]().register_capabilities()
        names = sorted(cls().get_name() for cls in self.orca.calls["registered"])
        self.assertEqual(names, ["Check with Deja Vu1", "Deja Vu1 panel"])
        self.assertTrue(all(";" not in n for n in names))
        self.assertIn("http://localhost:8000", self.orca.calls["permissions"][0]["network_http"])

    def test_the_panel_docks_and_answers_its_page(self):
        cap = self.p.DejaVuPanel()
        cap.config = json.dumps({"address": "127.0.0.1:9"})
        self.assertEqual(cap.execute().status, "success")
        opened = self.orca.calls["panels"][0]
        self.assertEqual((opened["title"], opened["dock"]), ("Deja Vu1", "right"))
        self.assertIn("setInterval", opened["panel"].html)
        opened["panel"].on_message({"type": "refresh"})
        self.assertEqual(opened["panel"].posted[-1]["type"], "error")
        cap.execute()
        self.assertEqual(len(self.orca.calls["panels"]), 1,
                         "a second press shows the open panel again")

    def test_the_post_process_step_only_runs_at_its_seam_and_can_be_off(self):
        cap = self.p.CheckWithDejaVu()
        ctx = types.SimpleNamespace(step="slicing", gcode_path="x.gcode", output_name="x.gcode")
        self.assertEqual(cap.execute(ctx).status, "success")
        self.assertEqual(self.orca.calls["messages"], [])
        cap.config = json.dumps({"after_export": "off"})
        self.assertEqual(
            cap.execute(
                types.SimpleNamespace(step="post", gcode_path="x.gcode", output_name="")
            ).status,
            "skipped",
        )

    def test_a_missing_deja_vu1_never_fails_the_export(self):
        cap = self.p.CheckWithDejaVu()
        cap.config = json.dumps({"address": "127.0.0.1:9"})
        with tempfile.NamedTemporaryFile(suffix=".gcode", delete=False) as f:
            f.write(b"G28\n")
        try:
            result = cap.execute(
                types.SimpleNamespace(step="post", gcode_path=f.name, output_name="a.gcode"))
        finally:
            os.unlink(f.name)
        self.assertEqual(result.status, "success")
        self.assertEqual(self.orca.calls["messages"][0][0], "warning")


if __name__ == "__main__":
    unittest.main()

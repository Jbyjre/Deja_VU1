"""
Two limits: how the G-code readers hold up against a hostile print file, and what the
assistant's tools do with hostile arguments (paths outside the data folder, a second command smuggled into a name, values far
out of range, wrong types). Nothing here talks to a real printer: the tools run against a practice printer.
"""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import ai_assistant      # noqa: E402
import colour_runs       # noqa: E402
import file_library      # noqa: E402
import gcode_tools       # noqa: E402
import mock_moonraker    # noqa: E402
import modules           # noqa: E402
import print_preview     # noqa: E402
import storage           # noqa: E402

PRINTER = "u1-workshop"


def _hostile_files():
    """Print files built to hurt a reader: each is a few MB at most and must read in seconds."""
    return {
        "an arc of astronomic radius": "G90\nG1 X10 Y10 Z0.2 F1000\nG2 X20 Y20 I1e308 J1e308 E1\n",
        "moves that overflow to infinity": "G90\nG1 X1e308 Y1e308 Z1e308 E1e308\nG91\n"
                                           "G1 X1e308 Y1e308 E1e308\nG1 X1e308 E1e308\n",
        "a line of a million digits": "G1 X" + "9" * 1000000 + " E1\n",
        "five thousand command words": "\n".join(f"CMD{i} A=1" for i in range(5000)),
        "not-a-number values": "G1 Xnan Yinf E-inf\nG1 X1 Y1 E1\n",
        "a hundred thousand brackets": "G1 " + "{" * 100000 + "\n",
        "objects with huge outlines": "\n".join(
            "EXCLUDE_OBJECT_DEFINE NAME=o%d POLYGON=[%s]"
            % (i, ",".join(f"[{j},{j}]" for j in range(5000)))
            for i in range(3)
        ),
        "absurd temperatures": "M104 S-1e308\nM140 S1e308\nM109 S99999\n"
                               "PID_CALIBRATE HEATER=extruder TARGET=1e308\n",
        "fifty thousand layers": "".join(
            f";LAYER_CHANGE\nG1 Z{i * 0.0001:.4f}\nG1 X1 E0.1\n" for i in range(50000)
        ),
        "forty thousand tools": "".join(
            f"T{i % 40000}\nG1 X{i % 200} Y1 Z{i * 0.001:.3f} E1\n" for i in range(60000)
        ),
        "a pause on every layer": "".join(
            f";LAYER_CHANGE\nG1 Z{i * 0.01:.2f}\nPAUSE\nM600\nG1 X1 E1\n" for i in range(20000)
        ),
        "a zig-zag between 0 and 1e300": "".join(
            f"G1 Z{(i % 2) * 1e300} X1 E1\n" for i in range(20000)
        ),
        "feature names of 5,000 letters": "".join(
            f";TYPE:{'x' * 5000}{i}\nG1 X1 Y{i % 100} E1\n" for i in range(3000)
        ),
        "a thumbnail that claims to be enormous": "; thumbnail begin 9999999x9999999 99999999\n; "
        + "A" * 3000000
        + "\n; thumbnail end\n",
        "metadata that never ends": "; estimated printing time = "
        + "1d" * 100000
        + "\n; filament_colour = "
        + ";" * 100000
        + "\n",
    }


class HostilePrintFiles(unittest.TestCase):
    """Every reader a print file passes through: valid JSON out (no NaN or Infinity), bounded, never a crash, a few seconds at most."""

    # generous for a slow CI machine; each one takes under a second here
    LIMIT_S = 20.0

    def check(self, name, make):
        started = time.monotonic()
        result = make()
        took = time.monotonic() - started
        # a NaN or Infinity would break the page's JSON.parse
        text = json.dumps(result, allow_nan=False)
        self.assertLess(took, self.LIMIT_S, name)
        return text

    def test_the_preflight_scan(self):
        for name, text in _hostile_files().items():
            with self.subTest(name):
                out = self.check(name, lambda: gcode_tools.analyze(text))
                self.assertLess(len(out), 8_000_000, name)

    def test_the_twins_preview(self):
        for name, text in _hostile_files().items():
            with self.subTest(name):
                out = self.check(name, lambda: print_preview.build(text))
                self.assertLess(len(out), 8_000_000, name)

    def test_the_metadata_and_picture_readers(self):
        for name, text in _hostile_files().items():
            with self.subTest(name):
                self.check(name, lambda: gcode_tools.parse_metadata(text))
                picture = gcode_tools.extract_thumbnail(text)
                self.assertTrue(picture is None or isinstance(picture, (str, bytes, dict)), name)

    def test_the_colour_list_stays_short(self):
        text = _hostile_files()["forty thousand tools"]
        summary = print_preview.build(text).get("colours") or colour_runs.summarise({}, {}, [])
        self.assertLessEqual(len(summary.get("bands") or []), colour_runs.MAX_BANDS)

    def test_a_file_view_never_hands_back_more_than_it_was_asked(self):
        text = "".join(f"G1 X{i} E1\n" for i in range(5000))
        view = gcode_tools.view_lines(text, offset=-50, limit=10 ** 9)
        self.assertLessEqual(len(view.get("lines") or []), 5000)
        json.dumps(view, allow_nan=False)


class AssistantToolsWithHostileArguments(unittest.TestCase):
    """The model writes the arguments; treat every one as hostile. A tool must refuse in words and never reach outside the data folder."""

    def setUp(self):
        ai_assistant.reset()
        mock_moonraker.reset_live_state()
        modules.reset_state()
        self.addCleanup(ai_assistant.reset)
        self.addCleanup(modules.reset_state)
        outside = tempfile.mkdtemp(prefix="dv-outside-")
        self.addCleanup(
            lambda: [os.remove(os.path.join(outside, n)) for n in os.listdir(outside)] and None)
        self.canary = os.path.join(outside, "canary.stl")
        with open(self.canary, "w") as handle:
            handle.write("solid CANARYSECRET\nendsolid CANARYSECRET\n")
        self.outside = outside
        self.ctx = ai_assistant._ctx(PRINTER, True)

    def run_tool(self, _tool, **args):
        ok, result = ai_assistant._carry_out(_tool, args, self.ctx)
        json.dumps(result, default=str)
        return ok, result

    def paths(self):
        rel = os.path.relpath(self.canary, os.path.join(storage.DATA_DIR, "files"))
        return [
            self.canary, rel,
            rel.replace(os.sep, "\\"), "../../../../../../" + self.canary.lstrip("/"),
            "file:///" + self.canary.lstrip("/"), "C:\\Windows\\win.ini",
            "\\\\server\\share\\x.stl", "CON", "x\x00.stl"
        ]

    def test_a_file_name_never_reaches_a_file_outside_the_library(self):
        for path in self.paths():
            for tool in ("file_info", "model_info", "part_check", "queue_add", "start_print",
                         "file_delete", "edit_model", "cut_holes"):
                args = ({"filename": path} if tool in ("queue_add",
                                                       "start_print") else {"name": path})
                if tool == "edit_model":
                    args["scale"] = 2
                if tool == "cut_holes":
                    args["holes"] = [{"x": 1, "y": 1, "diameter": 2}]
                with self.subTest(tool=tool, path=path):
                    ok, result = self.run_tool(tool, **args)
                    self.assertNotIn("CANARYSECRET", json.dumps(result, default=str))
                    self.assertTrue(os.path.exists(self.canary),
                                    "the file outside the data folder was removed")
        with open(self.canary) as handle:
            self.assertIn("CANARYSECRET", handle.read(),
                          "the file outside the data folder was changed")
        self.assertEqual(sorted(os.listdir(self.outside)), ["canary.stl"],
                         "nothing was written beside it")

    def test_a_model_built_from_a_file_outside_the_library_is_refused(self):
        for path in self.paths()[:4]:
            with self.subTest(path=path):
                ok, result = self.run_tool("build_model",
                                           parts=[{"model": path, "at": [0, 0, 0]}],
                                           name="probe")
                self.assertNotIn("CANARYSECRET", json.dumps(result, default=str))
        self.assertEqual(sorted(os.listdir(self.outside)), ["canary.stl"])

    def test_a_kept_timelapse_cannot_name_a_folder_outside(self):
        for root in ("..", "/", self.outside, "camera/../../.."):
            for path in (self.canary, "../" * 8 + self.canary.lstrip("/"), "canary.stl"):
                with self.subTest(root=root, path=path):
                    ok, result = self.run_tool("timelapse_keep", root=root, path=path)
                    self.assertFalse(ok and "CANARYSECRET" in json.dumps(result, default=str))
        self.assertEqual(sorted(os.listdir(self.outside)), ["canary.stl"])

    def test_no_second_command_rides_in_a_name_or_a_typed_command(self):
        smuggled = [
            "M105\nG28", "M105\rG28", "M117 hi\nSAVE_CONFIG", "M115;\nG1 X0", "STATUS\u2028G28",
            "M117 " + "x" * 500, "M105 G28", "M114 ; G28", "QUERY_ADC NAME=a\nFIRMWARE_RESTART"
        ]
        sent = []
        real = mock_moonraker.tune

        def spy(kind, script, *a, **k):
            sent.append(script)
            return real(kind, script, *a, **k)
        mock_moonraker.tune = spy
        self.addCleanup(lambda: setattr(mock_moonraker, "tune", real))
        import printer_control
        real_send = printer_control.send_gcode
        printer_control.send_gcode = lambda command: sent.append(command) or {"sent": command}
        self.addCleanup(lambda: setattr(printer_control, "send_gcode", real_send))
        for command in smuggled:
            with self.subTest(command=command):
                self.run_tool("gcode", command=command)
        for name in ("default\nSAVE_CONFIG", "a b", "x;G28"):
            self.run_tool("mesh_profile", action="load", profile=name)
            self.run_tool("macro", name=name)
            self.run_tool("macro", name="PRINT_START", params={"X": "1\nG28"})
            self.run_tool("fan_named", name=name, percent=50)
            self.run_tool("light", name=name, white=1)
            self.run_tool("runout_sensor", name=name, enabled=True)
            self.run_tool("skip_object", name=name)
        for line in sent:
            self.assertNotIn("\n", line)
            self.assertNotIn("\r", line)
            self.assertNotIn("\u2028", line)
            self.assertNotRegex(line.upper(), r"\b(SAVE_CONFIG|FIRMWARE_RESTART|G28|G1 X0)\b")

    def test_values_far_out_of_range_or_of_the_wrong_kind_are_refused_in_words(self):
        cases = [("nozzle_temp", {"toolhead": "T0", "target": 1e308}),
                 ("nozzle_temp", {"toolhead": "T9", "target": 200}),
                 ("nozzle_temp", {"toolhead": "T0", "target": float("nan")}),
                 ("bed_temp", {"target": -1e308}), ("bed_temp", {"target": "hot"}),
                 ("move_by", {"axis": "Z", "distance": -1e308}),
                 ("move_to", {"x": float("inf"), "y": 0, "z": 0}), ("extrude", {"length": 1e9}),
                 ("flow", {"percent": 10**9}), ("z_nudge", {"delta": 5}),
                 ("fan", {"percent": [1, 2]}), ("speed", {"percent": {"a": 1}}),
                 ("pressure_advance", {"toolhead": "T0", "value": 1e308}),
                 ("motion_limits", {"velocity": -1, "accel": 1e308}),
                 ("spool_weight", {"spool_id": "../x", "grams_remaining": -5}),
                 ("care_snooze", {"task_id": "x" * 10000, "days": 365}),
                 ("logbook_add", {"problem": "x" * 200000}),
                 ("print_watch", {"minutes": 10**9, "notes": "x" * 200000}),
                 ("open_page", {"to": "javascript:alert(1)"})]
        for tool, args in cases:
            with self.subTest(tool=tool, args=str(args)[:80]):
                ok, result = self.run_tool(tool, **args)
                if tool in ("logbook_add", "print_watch"):
                    continue                                      # long text is cut, not refused
                self.assertFalse(ok, f"{tool} accepted {args}")
                self.assertTrue(str(result.get("refused") or "").strip(), result)

    def test_long_text_from_the_model_is_cut_before_it_is_kept(self):
        self.run_tool("logbook_add", problem="x" * 200000, fix="y" * 200000)
        for folder, _dirs, names in os.walk(storage.DATA_DIR):
            for name in names:
                path = os.path.join(folder, name)
                if "logbook" in name:
                    self.assertLess(os.path.getsize(path), 150000, name)

    def test_an_unknown_tool_or_extra_arguments_are_a_refusal_not_a_crash(self):
        ok, result = self.run_tool("status", surprise=1)
        self.assertFalse(ok)
        self.assertIn("Wrong arguments", result["refused"])
        self.assertNotIn("__import__", ai_assistant.TOOLS)


class NamesTheLibraryWillKeep(unittest.TestCase):
    def test_clean_name_never_climbs_out(self):
        for raw in ("../../etc/passwd", "/etc/passwd", "..\\..\\win.ini", "C:\\x\\y.stl",
                    "a/../../b.stl", "\x00.stl", "..", "."):
            try:
                name = file_library.clean_name(raw)
            except ValueError:
                continue
            self.assertNotIn("/", name)
            self.assertNotIn("\\", name)
            self.assertNotIn("..", name.replace("...", ""))
            self.assertTrue(
                os.path.realpath(os.path.join(storage.DATA_DIR, "files", name)).startswith(
                    os.path.realpath(os.path.join(storage.DATA_DIR, "files"))
                ),
                raw,
            )


if __name__ == "__main__":
    unittest.main()

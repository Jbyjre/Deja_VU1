"""Another AI app using Deja Vu1: what it may reach, what is refused, and the protocol it speaks."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DEJAVU_DATA_DIR", tempfile.mkdtemp(prefix="dejavu-bridge-"))

import ai_assistant_part3 as part3  # noqa: E402
import ai_bridge  # noqa: E402
import mcp_server  # noqa: E402
import mock_moonraker  # noqa: E402
import modules  # noqa: E402
import terminal  # noqa: E402

META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientCapabilities": {}
}


class Allowed(unittest.TestCase):
    def setUp(self):
        self.pid = mock_moonraker.printer_ids()[0]
        self.addCleanup(ai_bridge.set_level, "off")

    def names(self, level):
        ai_bridge.set_level(level)
        return {t["name"] for t in ai_bridge.tools()}

    def test_off_until_switched_on(self):
        with mock.patch.object(ai_bridge.storage, "load_json", return_value={}):
            self.assertEqual(ai_bridge.level(), "off")
            self.assertEqual(ai_bridge.tools(), [])
            self.assertFalse(ai_bridge.call("status", {}, True)["ok"])

    def test_looking_only_ever_reads(self):
        for name in self.names("look") - set(ai_bridge._OWN):
            self.assertEqual(part3.TOOLS[name]["level"], "read", name)
        for name in ("pause", "light", "print_the_rest", "emergency_stop"):
            self.assertFalse(ai_bridge.call(name, {"filename": "x"}, True)["ok"], name)

    def test_what_a_person_must_press_is_never_offered(self):
        offered = self.names("help")
        closed = {
            n for n, t in part3.TOOLS.items() if t["level"] in ("ask", "handoff", "proposal")
        } | ai_bridge._NEVER
        self.assertFalse(offered & closed)
        with mock.patch.object(part3,
                               "_carry_out",
                               side_effect=AssertionError("it reached the printer")):
            for name in closed:
                got = ai_bridge.call(name, {}, True)
                self.assertFalse(got["ok"], name)
                self.assertIn("Deja Vu1", got["answer"])

    def test_values_that_need_a_yes_are_refused_too(self):
        ai_bridge.set_level("help")
        with mock.patch.object(part3, "_carry_out", side_effect=AssertionError):
            self.assertIn("yes", ai_bridge.call("speed", {"percent": 900}, True)["answer"])

    def test_the_assistants_own_gates_still_count(self):
        ai_bridge.set_level("help")
        self.assertIn("No printer is connected", ai_bridge.call("pause", {}, False)["answer"])
        with mock.patch.object(modules, "is_enabled", side_effect=lambda m: m != "printer_control"):
            self.assertIn("switched off", ai_bridge.call("pause", {}, True)["answer"])

    def test_a_wrong_argument_is_answered_in_words(self):
        ai_bridge.set_level("help")
        for name, args in (("file_info", {}), ("check_print", {}), ("check_print", {"filename": 5}),
                           ("print_the_rest", {"x": 1}), ("status", {"printer": "zzz"}),
                           ("status", {"printer": ["a"]}), ("nonsense", None), (None, {})):
            got = ai_bridge.call(name, args, True)
            self.assertFalse(got["ok"], name)
            self.assertTrue(got["answer"])

    def test_every_tool_describes_itself(self):
        ai_bridge.set_level("help")
        for tool in ai_bridge.tools():
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertTrue(
                set(tool["inputSchema"].get("required", []))
                <= set(tool["inputSchema"]["properties"]),
                tool["name"],
            )
            self.assertGreater(len(tool["description"]), 8)
        json.dumps(ai_bridge.tools())

    def test_a_phone_is_not_told_where_it_is_installed(self):
        self.assertIn("--mcp", ai_bridge.status()["config"])
        self.assertNotIn(ROOT, json.dumps(ai_bridge.status(here=False)))


class FakeLink:
    def __init__(self, answer=None):
        self.answer, self.asked = answer or {"ok": True, "answer": "{}"}, []

    def ask(self, path, body=None, timeout=20, **params):
        self.asked.append((path, body))
        if isinstance(self.answer, Exception):
            raise self.answer
        return {"tools": []} if path.endswith("/tools") else self.answer


class Protocol(unittest.TestCase):
    def send(self, method, params=None, link=None, **more):
        return mcp_server.Server(link or FakeLink()).answer({
            "jsonrpc": "2.0", "id": 7, "method": method, "params": params or {}, **more
        })

    def test_the_new_protocol(self):
        found = self.send("server/discover", {"_meta": META})["result"]
        self.assertEqual((found["supportedVersions"], found["resultType"]),
                         (["2026-07-28"], "complete"))
        for key in ("ttlMs", "cacheScope"):
            self.assertIn(key, found)
            self.assertIn(key, self.send("tools/list", {"_meta": META})["result"])
        self.assertEqual(
            self.send("tools/call", {"name": "status", "_meta": META})["result"]["resultType"],
            "complete")

    def test_a_version_it_does_not_speak(self):
        got = self.send(
            "tools/list",
            {"_meta": {**META, "io.modelcontextprotocol/protocolVersion": "2031-01-01"}})["error"]
        self.assertEqual((got["code"], got["data"]),
                         (-32022, {"supported": ["2026-07-28"], "requested": "2031-01-01"}))

    def test_the_older_protocol(self):
        for asked, spoken in (("2025-06-18", "2025-06-18"), ("2024-11-05", "2024-11-05"),
                              ("2019-01-01", "2025-11-25"), (None, "2025-11-25")):
            self.assertEqual(
                self.send("initialize", {"protocolVersion": asked})["result"]["protocolVersion"],
                spoken)
        self.assertNotIn("resultType", self.send("tools/list")["result"])
        self.assertIsNone(
            mcp_server.Server(FakeLink()).answer(
                {"jsonrpc": "2.0", "method": "notifications/initialized"}
            )
        )

    def test_a_refusal_and_a_picture(self):
        got = self.send("tools/call", {"name": "pause"}, FakeLink({"ok": False, "answer": "no"}))[
            "result"
        ]
        self.assertEqual((got["isError"], got["content"]), (True, [{"type": "text", "text": "no"}]))
        got = self.send(
            "tools/call",
            {"name": "look"},
            FakeLink({"ok": True, "answer": "", "image": {"mime": "image/jpeg", "data": "QQ=="}}),
        )["result"]
        self.assertEqual(got["content"][1],
                         {"type": "image", "data": "QQ==", "mimeType": "image/jpeg"})
        got = self.send("tools/call", {"name": "status"},
                        FakeLink(terminal.Refused("Deja Vu1 does not answer")))["result"]
        self.assertTrue(got["isError"])

    def test_broken_messages(self):
        self.assertEqual(self.send("tools/call")["error"]["code"], -32602)
        self.assertEqual(self.send("nope")["error"]["code"], -32601)
        for bad in ([], "x", {"id": 1}, {"jsonrpc": "2.0", "id": 1, "method": 5}):
            self.assertEqual(mcp_server.Server(FakeLink()).answer(bad)["error"]["code"], -32600)

    def test_only_messages_reach_the_pipe(self):
        code = ("import sys; sys.path.insert(0, 'backend'); import mcp_server, terminal\n"
                "terminal.Link.raw = lambda *a, **k: print('chatter')\n"
                "sys.exit(mcp_server.main([]))")
        lines = b'not json\n\n{"jsonrpc":"2.0","id":"a","method":"ping"}\n'
        run = subprocess.run([sys.executable, "-c", code],
                             input=lines,
                             stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,
                             cwd=ROOT,
                             timeout=60)
        said = [json.loads(line) for line in io.BytesIO(run.stdout)]
        self.assertEqual([m["id"] for m in said], [None, "a"])
        self.assertEqual(run.returncode, 0)


if __name__ == "__main__":
    unittest.main()

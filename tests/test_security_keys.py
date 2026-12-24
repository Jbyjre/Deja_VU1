"""
Every kind of key the app keeps (an AI key, a printer key, a camera address with a password, the Home Assistant,
Telegram and Discord tokens, a paired device's key) stays in the one file that holds it. A test plants one of each, uses the
app the way a person would (every GET route, keys typed into forms, a refused command from another device, a tester note
with a pasted key, a query string carrying a token), then searches every file the app wrote, the tester report it makes,
a backup, the launcher window's lines and every answer the page can read.
"""
import io
import json
import os
import sys
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import app as dv_app     # noqa: E402
import backup            # noqa: E402
import console           # noqa: E402
import pairing           # noqa: E402
import storage           # noqa: E402
import modules           # noqa: E402
import tester            # noqa: E402
from test_security import OTHER, Served  # noqa: E402
from test_security_printer import PlantedKeys  # noqa: E402

# The files that are meant to hold a key, and their hidden earlier copies. Anything else holding one is a leak.
# A pairing key is never on disk at all: only its hash is (pairing._hash).
HOLDERS = {
    "ai_keys.json", "fleet.json", "home_assistant_settings.json", "notification_settings.json"
}

# Routes outside the two tables that a page reads (the same list tools/security-audit.py asks).
DIRECT = [
    "/api/connection", "/api/modules", "/api/pairing/devices", "/api/pairing/status",
    "/api/security", "/api/models/inbox", "/api/sandbox", "/api/demo/status", "/api/app/alive",
    "/api/health", "/api/share", "/api/assistant", "/api/assistant/chats", "/api/tester/study",
    "/api/tester/study?questions=1"
]


def _holder(rel):
    name = os.path.basename(rel)
    if name.startswith(".") and name.endswith(".prev"):
        name = name[1:-len(".prev")]
    return os.path.dirname(rel) == "" and name in HOLDERS


class KeysStayWhereTheyBelong(PlantedKeys, Served):
    """Plants every key (PlantedKeys.plant), then looks for it everywhere it must not be."""

    def setUp(self):
        super().setUp()
        # Tester mode is off until someone opts in
        modules.set_enabled("tester", True)
        self.addCleanup(modules.reset_state)
        # the shipped build records; this run must too
        self._env = os.environ.pop("DEJAVU_TESTER", None)
        tester.refresh()
        self.addCleanup(self._restore_tester)
        self.window = []
        real = console.write
        patcher = mock.patch.object(console,
                                    "write",
                                    side_effect=lambda text, stream=None:
                                    (self.window.append(str(text)), real(text, stream)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _restore_tester(self):
        if self._env is not None:
            os.environ["DEJAVU_TESTER"] = self._env
        tester.refresh()

    def use_the_app(self):
        """What a person does in a day, with the keys in play."""
        device, cookie = self.plant()
        self.assertTrue(tester.enabled(), "Tester mode must record during this test")
        routes = sorted(set(list(dv_app._APP_ROUTES) + list(dv_app._DATA_ROUTES))) + DIRECT
        answers = {}
        for route in routes:
            for path in (route, route + ("&" if "?" in route else "?") + "demo=1"):
                status, body, _ = self.call(path)
                answers[path] = (status, json.dumps(body) if not isinstance(body, str) else body)
        # Keys typed into forms: the AI key form, the alert tokens, a printer's key from another (paired) device.
        self.call("/api/assistant/key", {"provider": "openai", "api_key": self.AI_KEY})
        self.call("/api/notifications/settings",
                  {"telegram_bot_token": self.TELEGRAM, "discord_webhook_url": self.DISCORD})
        self.call("/api/notifications/settings", {"telegram_bot_token": self.TELEGRAM},
                  host=OTHER,
                  cookie=cookie)
        self.call("/api/printer/control/gcode", {"command": "SAVE_CONFIG"},
                  host=OTHER,
                  cookie=cookie)
        # not paired: refused
        self.call("/api/notifications/settings", {"telegram_bot_token": self.TELEGRAM}, host=OTHER)
        # A broken body and a token in a query string, both refused or ignored.
        self.call("/api/notifications/settings",
                  raw=('{"telegram_bot_token": "' + self.TELEGRAM).encode(),
                  headers={"Content-Type": "application/json"},
                  method="POST")
        self.call("/api/homeassistant/settings?token=" + self.HA + "&api_key=" + self.AI_KEY)
        self.call("/api/nowhere?token=" + self.HA)
        # A tester pastes keys into a note, the way a person asking for help might.
        note = (
            f"It failed with my key {self.AI_KEY} and the bot {self.TELEGRAM}; webhook "
            f"{self.DISCORD}; printer key {self.PRINTER_KEY}; home assistant {self.HA}")
        self.call("/api/tester/events",
                  {"events": [{"k": "note", "text": note, "screen": "settings"}]})
        return answers

    def files_with_a_key(self):
        return sorted(rel.replace(os.sep, "/") for rel in self.everywhere() if not _holder(rel))

    def test_no_file_but_the_keys_own_holds_a_key_after_a_day_of_use(self):
        self.use_the_app()
        self.assertTrue([rel for rel in self.everywhere() if _holder(rel)],
                        "the planted keys are on disk where they belong")
        self.assertEqual(self.files_with_a_key(), [])

    def test_the_tester_record_was_written_and_holds_none(self):
        self.use_the_app()
        folder = os.path.join(storage.DATA_DIR, "tester")
        written = ([n for n in os.listdir(folder)
                    if n.startswith("events-")] if os.path.isdir(folder) else [])
        self.assertTrue(written, "the day's tester record exists, so the search above covered it")
        text = "".join(open(os.path.join(folder, n), encoding="utf-8").read() for n in written)
        # the pasted note was kept, with its keys masked
        self.assertIn('"note"', text)
        self.assertNotIn(self.SECRET, text)

    def test_the_tester_report_zip_holds_none(self):
        self.use_the_app()
        status, _body, reply = self.call("/api/tester/report.zip")
        self.assertEqual(status, 200)
        # self.call parses JSON or decodes text; fetch the bytes again for the archive.
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request("GET",
                         "/api/tester/report.zip",
                         headers={"Host": f"localhost:{self.port}"})
            data = conn.getresponse().read()
        finally:
            conn.close()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            self.assertIn("events.jsonl", names)
            for name in names:
                self.assertNotIn(self.SECRET.encode(), archive.read(name), name)

    def test_a_backup_made_now_holds_none(self):
        self.use_the_app()
        _, data = backup.create_backup()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                self.assertNotIn(self.SECRET.encode(), archive.read(name), name)

    def test_no_answer_the_page_can_read_holds_a_key(self):
        answers = self.use_the_app()
        self.assertGreaterEqual(len(answers), 200)
        leaks = sorted(path for path, (_status, text) in answers.items() if self.SECRET in text)
        self.assertEqual(leaks, [])

    def test_the_launcher_window_never_shows_a_key(self):
        self.use_the_app()
        self.assertTrue(self.window, "the window got its usual lines")
        self.assertEqual([line for line in self.window if self.SECRET in line], [])

    def test_a_pairing_key_is_never_on_disk(self):
        device, _cookie = self.plant()
        token = device["token"]
        for folder, _dirs, names in os.walk(storage.DATA_DIR):
            for name in names:
                with open(os.path.join(folder, name), "rb") as handle:
                    self.assertNotIn(token.encode(), handle.read(), name)
        self.assertIsNotNone(pairing.device_for(token))


class MaskShapes(unittest.TestCase):
    """The two leaks this file found, pinned on their own."""

    def test_a_telegram_bot_token_is_masked_in_the_tester_record_and_in_the_page(self):
        token = "123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"
        self.assertNotIn("AAHdqTcv", tester.mask(f"the bot {token} stopped"))
        # a time is not a token
        self.assertIn("12:30", tester.mask("printed at 12:30 today"))
        with open(os.path.join(os.path.dirname(HERE), "frontend", "tester.js"),
                  encoding="utf-8") as handle:
            self.assertIn("\\\\b\\\\d{6,12}:[A-Za-z0-9_-]{30,}", handle.read(),
                          "the page masks the same shape before it sends")

    def test_an_address_for_the_page_keeps_no_login(self):
        self.assertEqual(storage.mask_address("rtsp://user:pass@192.168.1.5:554/stream"),
                         "rtsp://" + storage.SECRET_MASK + "@192.168.1.5:554/stream")
        self.assertEqual(storage.mask_address("http://u1.local:7125"), "http://u1.local:7125")
        self.assertEqual(storage.mask_address("http://a@b@host/x@y"),
                         "http://" + storage.SECRET_MASK + "@host/x@y")
        self.assertEqual(storage.mask_address(""), "")


if __name__ == "__main__":
    unittest.main()

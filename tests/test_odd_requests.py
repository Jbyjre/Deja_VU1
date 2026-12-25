"""Every action address, asked with the wrong kind of value: it may refuse, in
a sentence, but may not fall over."""

import json
import os
import random
import re
import sys
import threading
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import app as dv_app
import automations
import file_library
import fleet
import live_feed
import maintenance
import mock_moonraker
import modules
import print_queue
import rate_limit
import sandbox

# These restart the server, or reach out of the data folder: the desktop, the
# sign-in items, another program, the network or a printer's own files.
LEFT_OUT = re.compile(
    r"^/api/(app|remote|on-printer|printer-screen|printers|models|projects|import|share|security"
    r"|pairing|backup|camera|radio|notifications|wled|homeassistant|ai-bridge)(/|$)"
    r"|/engine/|/signin$|/find$|/samples$|^/api/printer/files/|^/api/screen-|/working"
)
ODD = [None, "abc", -1, [], {}, True, 1e308, [None, "a", {}], {"a": [1]}, "../../etc/passwd"]


def routes():
    with open(os.path.join(ROOT, "docs/ai/generated/routes.md"), encoding="utf-8") as fh:
        actions = fh.read().split("## Actions")[1]
    listed = re.findall(r"^\| `([^`]+)`", actions, re.M)
    return [r.replace("<id>", "x").rstrip("*") for r in listed if not LEFT_OUT.search(r)]


def names():
    """Every field name the server's code asks a dict for."""
    found = set()
    folder = os.path.join(ROOT, "backend")
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                found.update(re.findall(r'\.get\("([a-zA-Z_]{1,30})"', fh.read()))
    return sorted(found)


class TestOddRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.reset()
        self.addCleanup(self.reset)

    @staticmethod
    def reset():
        automations.wait_idle()
        sandbox.reset()
        mock_moonraker.reset_all()
        live_feed.reset()
        file_library.reset()
        automations.reset()
        print_queue.reset()
        fleet.reset()
        modules.reset_state()
        maintenance.reset_all_logs()

    def post(self, route, body):
        request = Request(f"{self.base}{route}?demo=1", data=body,
                          headers={"Content-Type": "application/json", "Origin": self.base})
        try:
            with urlopen(request, timeout=30) as answer:
                return answer.status, answer.read()
        except HTTPError as error:
            return error.code, error.read()

    def test_no_action_falls_over_on_the_wrong_kind_of_value(self):
        fields = names()
        bodies = [b"[]", b"null", b"{", b"\xff\xfe"]
        bodies += [json.dumps({f: odd for f in fields}).encode() for odd in ODD]
        pick = random.Random(7)
        bodies += [
            json.dumps({f: pick.choice(ODD + [0, 1, "T0", 0.4, "pla"]) for f in fields}).encode()
            for _ in range(4)
        ]
        fell = {}
        with mock.patch.object(rate_limit, "check", return_value=(True, 0)):
            for route in routes():
                for body in bodies:
                    status, answer = self.post(route, body)
                    if status == 500:
                        fell[route] = answer.decode("utf-8", "replace")
        self.assertEqual(fell, {})

    def test_the_sweep_covers_the_nested_addresses(self):
        listed = routes()
        self.assertGreater(len(listed), 150)
        for route in ("/api/assistant/chat", "/api/fleet/registry/x/update", "/api/sandbox/farm"):
            self.assertIn(route, listed)


if __name__ == "__main__":
    unittest.main()

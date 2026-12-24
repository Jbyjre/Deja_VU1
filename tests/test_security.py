"""
The app's security, checked against the real server.

  AccessChoices        who may use the dashboard: any device, paired devices, only this computer
  AccessLog            what other devices asked, and what was turned away
  PageHeaders          the policy every page carries, and that the page's own files pass it
  RefusedRequests      another website's request, a name the dashboard does not answer to, the live link
  HostileNames         folders, device names and markup in a file name
  Limits               body sizes, garbage lengths, a flood of connections, a zip bomb
  ReadingChangesNothing  every GET route asked twice (tools/security-audit.py)
  BackupsLeaveAccessOut  device keys never travel in a backup or come back from one
  PageSource           no inline handler, no eval, no javascript: address in the page's files

A request that arrives with a network-address Host header stands in for another device, exactly as the server tells
them apart (the same trick tests/test_device_lock.py uses). Nothing here reaches a printer or the internet.
"""
import base64
import hashlib
import http.client
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unittest
import zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import access_log          # noqa: E402
import app as dv_app       # noqa: E402
import app_part1           # noqa: E402
import backup              # noqa: E402
import file_library        # noqa: E402
import modules             # noqa: E402
import pairing             # noqa: E402
import safe_zip            # noqa: E402
import security_headers    # noqa: E402

FRONTEND = os.path.join(ROOT, "frontend")
OTHER = "192.168.1.20"
PHONE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/126.0 Mobile Safari/537.36")


class Served(unittest.TestCase):
    """The real server on a spare port, and a way to call it as this computer or as another device."""

    @classmethod
    def setUpClass(cls):
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        pairing.reset()
        access_log.reset()
        self.addCleanup(pairing.reset)
        self.addCleanup(access_log.reset)

    def call(
        self, path, body=None, host="localhost", cookie=None, headers=None, method=None, raw=None
    ):
        """(status, parsed JSON or text, reply headers). `host` "localhost" is this computer, anything else another device."""
        head = {
            "Host": f"{host}:{self.port}", "User-Agent": PHONE if host != "localhost" else "test"
        }
        if cookie:
            head["Cookie"] = cookie
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
            head["Content-Type"] = "application/json"
        head.update(headers or {})
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            conn.request(method or ("GET" if data is None and body is None else "POST"),
                         path,
                         body=data,
                         headers=head)
            reply = conn.getresponse()
            payload = reply.read()
            try:
                parsed = json.loads(payload)
            except ValueError:
                parsed = payload.decode("utf-8", "replace")
            return reply.status, parsed, reply
        finally:
            conn.close()

    def pair(self, name="Phone", address=OTHER):
        device = pairing.redeem_code(
            pairing.generate_code()["code"], name, address=address, agent=PHONE
        )
        return device, f"{pairing.COOKIE}={device['token']}"

    def wait_for(self, check, seconds=3.0):
        end = time.time() + seconds
        while time.time() < end:
            value = check()
            if value:
                return value
            time.sleep(0.05)
        return check()


class AccessChoices(Served):
    def test_any_device_is_the_default_and_an_old_switch_reads_as_paired_devices(self):
        self.assertEqual(pairing.mode(), "anyone")
        self.assertEqual(self.call("/api/printer?demo=1", host=OTHER)[0], 200)
        import storage
        # a file from before the choices existed
        storage.save_json(pairing._ACCESS_PATH, {"require_pairing": True})
        self.assertEqual((pairing.mode(), pairing.lock_enabled()), ("paired", True))

    def test_only_this_computer_refuses_every_other_device_even_a_paired_one(self):
        _, cookie = self.pair()
        self.assertEqual(self.call("/api/pairing/mode", {"mode": "this_computer"})[0], 200)
        status, body, _ = self.call("/api/printer?demo=1", host=OTHER, cookie=cookie)
        self.assertEqual((status, body.get("this_computer_only")), (403, True))
        self.assertEqual(
            self.call("/api/printer/control/pause?demo=1", {}, host=OTHER, cookie=cookie)[0], 403)
        self.assertEqual(self.call("/api/pairing/redeem", {"code": "000000"}, host=OTHER)[0], 403)
        # this computer
        self.assertEqual(self.call("/api/printer?demo=1")[0], 200)
        self.assertEqual(self.call("/api/printer?demo=1", host="127.0.0.1")[0], 200)
        # The pairing screen can still say why.
        status, body, _ = self.call("/api/pairing/status", host=OTHER)
        self.assertEqual((status, body["mode"], body["this_computer"]),
                         (200, "this_computer", False))

    def test_only_this_computer_does_not_even_hand_over_the_page(self):
        self.call("/api/pairing/mode", {"mode": "this_computer"})
        status, text, reply = self.call("/", host=OTHER)
        self.assertEqual(status, 403)
        self.assertIn("only the computer it runs on", text)
        self.assertNotIn("<script", text)
        self.assertEqual(self.call("/style.css", host=OTHER)[0], 403)
        self.assertEqual(self.call("/", method="HEAD", host=OTHER)[0], 403)
        self.assertEqual(self.call("/")[0], 200)

    def test_paired_devices_get_in_and_others_are_asked_for_a_code(self):
        _, cookie = self.pair()
        self.call("/api/pairing/mode", {"mode": "paired"})
        self.assertEqual(self.call("/api/printer?demo=1", host=OTHER, cookie=cookie)[0], 200)
        status, body, _ = self.call("/api/printer?demo=1", host=OTHER)
        self.assertEqual((status, body.get("pairing_required")), (401, True))

    def test_a_paired_device_may_tighten_but_never_loosen_or_shut_itself_out(self):
        _, cookie = self.pair()
        self.assertEqual(
            self.call("/api/pairing/mode", {"mode": "paired"}, host=OTHER, cookie=cookie)[0], 200)
        # Letting every device in again, or making it this computer only, is for this computer.
        self.assertEqual(
            self.call("/api/pairing/mode", {"mode": "anyone"}, host=OTHER, cookie=cookie)[0], 403)
        self.assertEqual(
            self.call("/api/pairing/mode", {"mode": "this_computer"}, host=OTHER, cookie=cookie)[0],
            403)
        self.assertEqual(
            self.call("/api/pairing/lock", {"on": False}, host=OTHER, cookie=cookie)[0], 400)
        self.assertEqual(pairing.mode(), "paired")
        self.assertEqual(self.call("/api/pairing/lock", {"on": False})[0], 200)
        self.assertEqual(pairing.mode(), "anyone")

    def test_an_unpaired_device_cannot_change_the_choice_or_the_program_that_slices(self):
        self.assertEqual(self.call("/api/pairing/mode", {"mode": "paired"}, host=OTHER)[0], 400)
        self.assertEqual(
            self.call("/api/pairing/mode", {"mode": "this_computer"}, host=OTHER)[0], 403)
        self.assertEqual(pairing.mode(), "anyone")
        # A different slicer program is a program this computer will run, so only this computer picks it.
        import modules
        import slicer_bridge
        modules.set_enabled("auto_print", True)
        self.addCleanup(modules.reset_state)
        before = slicer_bridge.get_settings()["slicer_path"]
        status, body, _ = self.call("/api/slicer/settings",
                                    {"slicer_path": "/opt/orca-slicer/bin/orca-slicer"},
                                    host=OTHER)
        self.assertEqual(status, 403)
        self.assertIn("computer that runs Deja Vu1", body["error"])
        self.assertEqual(slicer_bridge.get_settings()["slicer_path"], before)
        # This computer is held back by nothing but the path's own checks (a name without "orca" is refused, so nothing is saved).
        self.assertEqual(self.call("/api/slicer/settings", {"slicer_path": "/bin/sh"})[0], 400)
        # The same path sent again changes nothing, so a form saved from a phone still works.
        self.assertEqual(
            self.call("/api/slicer/settings", {"slicer_path": before}, host=OTHER)[0], 200)

    def test_a_choice_that_does_not_exist_is_refused_in_words(self):
        status, body, _ = self.call("/api/pairing/mode", {"mode": "nobody"})
        self.assertEqual(status, 400)
        self.assertIn("Choose who may use", body["error"])

    def test_revoke_all_is_for_this_computer_and_withdraws_every_key(self):
        _, cookie = self.pair("One")
        self.pair("Two")
        self.call("/api/pairing/mode", {"mode": "paired"})
        self.assertEqual(
            self.call("/api/pairing/devices/revoke-all", {}, host=OTHER, cookie=cookie)[0], 403)
        self.assertEqual(len(pairing.list_devices()), 2)
        status, body, _ = self.call("/api/pairing/devices/revoke-all", {})
        self.assertEqual((status, body["revoked"]), (200, 2))
        self.assertEqual(self.call("/api/printer?demo=1", host=OTHER, cookie=cookie)[0], 401)

    def test_stricter_choice_survives_the_old_switch(self):
        pairing.set_mode("this_computer")
        self.assertEqual(pairing.set_lock(True), True)
        # the old switch never loosens a stricter choice
        self.assertEqual(pairing.mode(), "this_computer")

    def test_pairing_remembers_where_a_device_came_from_and_when_it_was_last_seen(self):
        device, cookie = self.pair("Kitchen tablet", address="192.168.1.33")
        row = pairing.list_devices()[0]
        self.assertEqual((row["address"], row["agent"]), ("192.168.1.33", "Chrome on Android"))
        self.assertNotIn("key_hash", row)
        self.call("/api/pairing/mode", {"mode": "paired"})
        before = pairing.list_devices()[0]["last_seen"]
        time.sleep(1.1)
        self.call("/api/printer?demo=1", host=OTHER, cookie=cookie)
        self.assertGreater(pairing.list_devices()[0]["last_seen"], before)

    def test_browser_names_are_short_and_never_keep_the_rest_of_the_agent_text(self):
        self.assertEqual(pairing.browser_name(PHONE), "Chrome on Android")
        self.assertEqual(
            pairing.browser_name("Mozilla/5.0 (Windows NT 10.0) Chrome/126 Safari/537 Edg/126"),
            "Edge on Windows")
        self.assertEqual(pairing.browser_name("DejaVu1-sensor/1.0.1"), "Colour checker")
        self.assertIsNone(pairing.browser_name(""))
        self.assertNotIn("Pixel", pairing.browser_name(PHONE))

    def test_the_port_closes_to_the_network_when_only_this_computer_is_chosen(self):
        pairing.set_mode("this_computer")
        with mock.patch.object(dv_app, "PORT", 0):
            server = dv_app._listen()
        try:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            self.assertTrue(app_part1.LISTENING["loopback_only"])
        finally:
            server.server_close()
        pairing.set_mode("anyone")
        with mock.patch.object(dv_app, "PORT", 0):
            server = dv_app._listen()
        try:
            self.assertIn(server.server_address[0], ("::", "0.0.0.0"))
            self.assertFalse(app_part1.LISTENING["loopback_only"])
        finally:
            server.server_close()

    def test_the_security_page_says_a_restart_is_needed_when_the_port_does_not_match(self):
        pairing.set_mode("this_computer")
        with mock.patch.dict(app_part1.LISTENING, {"loopback_only": False}):
            status, body, _ = self.call("/api/security")
        self.assertEqual((status, body["mode"], body["restart_needed"], body["listening"]),
                         (200, "this_computer", True, "network"))
        self.assertEqual(body["addresses"], [])
        pairing.set_mode("anyone")
        with mock.patch.dict(app_part1.LISTENING, {"loopback_only": False}):
            self.assertFalse(self.call("/api/security")[1]["restart_needed"])


class AccessLog(Served):
    def command_rows(self):
        return [r for r in access_log.recent() if r["kind"] == "command"]

    def test_a_command_from_another_device_is_recorded_with_the_device_and_how_it_ended(self):
        _, cookie = self.pair("Hallway tablet")
        self.call("/api/pairing/mode", {"mode": "paired"})
        self.call("/api/notifications/test", {}, host=OTHER, cookie=cookie)
        rows = self.wait_for(self.command_rows)
        row = rows[0]
        # The test's own connection comes from loopback; only its Host label says "another device".
        self.assertEqual(
            (row["route"], row["device"], row["address"], row["agent"]),
            ("/api/notifications/test", "Hallway tablet", "127.0.0.1", "Chrome on Android"))
        self.assertIn(row["status"], (200, 400, 403, 409, 502))

    def test_this_computer_leaves_no_trace_and_routine_posts_are_not_commands(self):
        self.call("/api/notifications/test", {})
        self.call("/api/tester/events", {"events": []}, host=OTHER)
        time.sleep(0.4)
        self.assertEqual(access_log.recent(), [])

    def test_a_refusal_says_why_and_where_it_came_from(self):
        self.call("/api/pairing/mode", {"mode": "paired"})
        self.call("/api/printer?demo=1", host=OTHER)
        self.call("/api/printer/control/pause", {}, host="printer.example.com")
        self.call("/api/printer/control/pause", {},
                  host="localhost",
                  headers={"Origin": "https://evil.example"})
        rows = self.wait_for(lambda: len(access_log.recent()) >= 3 and access_log.recent())
        reasons = sorted(r["reason"] for r in rows if r["kind"] == "refused")
        self.assertEqual(reasons, ["not_paired", "other_site", "wrong_name"])
        by = {r["reason"]: r for r in rows}
        self.assertEqual(by["not_paired"]["status"], 401)
        self.assertEqual(by["wrong_name"]["status"], 421)
        self.assertEqual(by["other_site"]["status"], 403)
        self.assertEqual(by["not_paired"]["reason_words"], "Not paired")

    def test_the_same_thing_again_adds_to_a_count_instead_of_a_new_line(self):
        for _ in range(5):
            access_log.note("refused", "/api/printer", 401, OTHER, reason="not_paired")
        rows = access_log.recent()
        self.assertEqual((len(rows), rows[0]["count"]), (1, 5))
        self.assertEqual(access_log.summary()["refused"], 5)

    def test_the_list_never_grows_past_its_limit(self):
        for i in range(access_log.MAX_ENTRIES + 25):
            access_log.note("command", f"/api/x{i}", 200, OTHER)
        self.assertEqual(len(access_log._entries()), access_log.MAX_ENTRIES)

    def test_a_failed_write_never_breaks_the_request(self):
        with mock.patch.object(access_log.storage, "save_json", side_effect=OSError("disk full")):
            access_log.note("command", "/api/x", 200, OTHER)               # must not raise
        self.assertEqual(self.call("/api/printer?demo=1")[0], 200)

    def test_the_security_page_lists_devices_log_and_headers_and_only_this_computer_clears_the_log(
            self):
        _, cookie = self.pair("Desk phone")
        access_log.note("refused", "/api/printer", 401, OTHER, reason="not_paired")
        status, body, _ = self.call("/api/security")
        self.assertEqual(status, 200)
        self.assertEqual(body["devices"][0]["name"], "Desk phone")
        self.assertNotIn("key_hash", json.dumps(body))
        self.assertEqual(body["summary"]["refused"], 1)
        self.assertIn("script-src 'self'", body["headers"]["content_security_policy"])
        self.assertEqual(
            self.call("/api/security/log/clear", {}, host=OTHER, cookie=cookie)[0], 403)
        self.assertEqual(self.call("/api/security/log/clear", {})[0], 200)
        self.assertEqual(access_log.recent(), [])


class PageHeaders(Served):
    PAGES = ("/", "/index.html", "/offline.html", "/welcome.html")

    def policy(self, path="/", host="localhost"):
        status, _, reply = self.call(path, host=host)
        self.assertEqual(status, 200, path)
        return reply.getheader("Content-Security-Policy") or ""

    @staticmethod
    def directives(policy):
        out = {}
        for part in policy.split(";"):
            bits = part.split()
            if bits:
                out[bits[0]] = bits[1:]
        return out

    def test_every_answer_carries_the_basic_headers(self):
        for path in ("/", "/api/health", "/api/modules", "/style.css", "/nowhere.html"):
            _, _, reply = self.call(path)
            self.assertEqual(reply.getheader("X-Content-Type-Options"), "nosniff", path)
            self.assertEqual(reply.getheader("X-Frame-Options"), "SAMEORIGIN", path)
            self.assertEqual(reply.getheader("Referrer-Policy"), "same-origin", path)
            self.assertEqual(reply.getheader("Permissions-Policy"),
                             security_headers.PERMISSIONS_POLICY, path)
            self.assertIn("frame-ancestors", reply.getheader("Content-Security-Policy") or "", path)

    def test_a_page_may_run_scripts_only_from_its_own_files(self):
        for path in self.PAGES:
            d = self.directives(self.policy(path))
            self.assertEqual(d["default-src"], ["'self'"], path)
            self.assertEqual(d["script-src"][0], "'self'", path)
            for word in d["script-src"]:
                self.assertNotIn(
                    word,
                    ("'unsafe-inline'", "'unsafe-eval'", "*", "http:", "https:", "data:"),
                    path,
                )
            self.assertEqual(d["object-src"], ["'none'"], path)
            self.assertEqual(d["base-uri"], ["'self'"], path)
            self.assertEqual(d["form-action"], ["'self'"], path)
            self.assertEqual(d["frame-ancestors"], ["'self'"], path)

    def test_the_live_link_is_allowed_to_the_host_that_was_asked_for_and_to_no_other(self):
        d = self.directives(self.policy("/", host="192.168.1.20"))
        self.assertIn(f"ws://192.168.1.20:{self.port}", d["connect-src"])
        d = self.directives(self.policy("/"))
        self.assertIn(f"ws://localhost:{self.port}", d["connect-src"])
        self.assertNotIn("*", d["connect-src"])

    def test_a_host_header_cannot_add_to_the_policy(self):
        # The server refuses such a name before it answers (421), and the policy builder ignores anything that is not a host.
        self.assertNotIn("evil", security_headers.page_policy("a;b script-src evil.example"))
        self.assertNotIn("evil", security_headers.page_policy("localhost:8000 'unsafe-inline'"))

    def test_every_page_with_an_inline_script_is_allowed_by_its_exact_hash(self):
        with_one = []
        for name in sorted(n for n in os.listdir(FRONTEND) if n.endswith(".html")):
            with open(os.path.join(FRONTEND, name), encoding="utf-8") as handle:
                text = handle.read()
            scripts = [
                b for a, b in re.findall(r"<script\b([^>]*)>(.*?)</script>", text, re.S | re.I)
                if "src=" not in a and "ld+json" not in a
            ]
            if not scripts:
                continue
            with_one.append(name)
            allowed = self.directives(self.policy("/" + name))["script-src"]
            for body in scripts:
                digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
                self.assertIn(f"'sha256-{digest}'", allowed, name)
        self.assertIn("offline.html", with_one)

    def test_the_main_page_has_no_inline_script_to_allow(self):
        self.assertEqual(security_headers.inline_hashes(os.path.join(FRONTEND, "index.html")), ())

    def test_files_that_are_not_pages_keep_their_own_stricter_rule(self):
        # Tester mode is off until someone opts in
        modules.set_enabled("tester", True)
        self.addCleanup(modules.reset_state)
        _, _, reply = self.call("/api/tester/report.html")
        policy = reply.getheader("Content-Security-Policy") or ""
        self.assertIn("default-src 'none'", policy)
        self.assertNotIn("script-src 'self'", policy)

    def test_the_policy_document_is_the_one_the_server_sends(self):
        shown = security_headers.describe()
        self.assertEqual(shown["permissions_policy"], security_headers.PERMISSIONS_POLICY)
        self.assertEqual(shown["content_security_policy"],
                         security_headers.page_policy("localhost:8000"))

    def test_the_powers_the_app_never_asks_for_are_off_and_the_ones_it_uses_stay_on(self):
        policy = security_headers.PERMISSIONS_POLICY
        for off in ("geolocation", "microphone", "payment", "usb", "hid", "midi"):
            self.assertIn(f"{off}=()", policy)
        for used in ("serial", "xr-spatial-tracking", "fullscreen", "clipboard-write"):
            self.assertIn(f"{used}=(self)", policy)
        for never_asked in ("geolocation", "getUserMedia", "navigator.bluetooth", "navigator.usb",
                            "navigator.hid", "requestMIDIAccess"):
            for name in os.listdir(FRONTEND):
                if name.endswith(".js"):
                    with open(os.path.join(FRONTEND, name), encoding="utf-8",
                              errors="replace") as handle:
                        self.assertNotIn(never_asked,
                                         handle.read().replace("Permissions-Policy", ""), name)


class RefusedRequests(Served):
    def test_a_post_from_another_website_is_refused_by_its_origin_and_by_the_browser_label(self):
        self.assertEqual(
            self.call(
                "/api/pairing/lock", {"on": True}, headers={"Origin": "https://evil.example"}
            )[0],
            403,
        )
        self.assertEqual(
            self.call("/api/pairing/lock", {"on": True}, headers={"Origin": "null"})[0], 403)
        self.assertEqual(
            self.call("/api/pairing/lock", {"on": True}, headers={"Sec-Fetch-Site": "cross-site"})[
                0
            ],
            403,
        )
        self.assertEqual(
            self.call("/api/pairing/lock", {"on": True},
                      headers={
                          "Origin": f"http://localhost:{self.port}", "Sec-Fetch-Site": "same-origin"
                      })[0], 200)
        pairing.reset()

    def test_a_name_that_could_be_a_rebound_web_address_is_not_answered(self):
        for host in ("printer.example.com", "evil.example", "localhost.evil.example",
                     "127.0.0.1.evil.example"):
            status, body, _ = self.call("/api/printer?demo=1", host=host)
            self.assertEqual(status, 421, host)
            self.assertIn("doesn't answer to", body["error"])
        self.assertEqual(self.call("/api/printer?demo=1", host="raspberrypi")[0], 200)
        self.assertEqual(self.call("/api/printer?demo=1", host="printer.local")[0], 200)

    def test_a_forwarding_header_never_makes_a_request_count_as_this_computer(self):
        pairing.set_mode("paired")
        for header in ({"X-Forwarded-For": "127.0.0.1"}, {"Cf-Connecting-Ip": "127.0.0.1"},
                       {"X-Real-Ip": "127.0.0.1"}, {"Forwarded": "for=127.0.0.1"}):
            self.assertEqual(
                self.call("/api/printer?demo=1", host=OTHER, headers=header)[0], 401, header)

    def test_no_answer_offers_itself_to_another_website(self):
        for path in ("/api/health", "/api/printer?demo=1", "/", "/api/security"):
            _, _, reply = self.call(path, headers={"Origin": "https://evil.example"})
            self.assertIsNone(reply.getheader("Access-Control-Allow-Origin"), path)
        status, _, reply = self.call(
            "/api/printer",
            method="OPTIONS",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        self.assertEqual(status, 501)
        self.assertIsNone(reply.getheader("Access-Control-Allow-Origin"))

    def test_the_live_link_refuses_another_website_and_answers_the_dashboard_itself(self):
        key = base64.b64encode(os.urandom(16)).decode()

        def handshake(origin):
            with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
                lines = [
                    "GET /api/live HTTP/1.1", f"Host: localhost:{self.port}", "Upgrade: websocket",
                    "Connection: Upgrade", f"Sec-WebSocket-Key: {key}", "Sec-WebSocket-Version: 13"
                ]
                if origin:
                    lines.append(f"Origin: {origin}")
                s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
                return s.recv(200).split(b"\r\n")[0].decode()
        self.assertIn("403", handshake("https://evil.example"))
        self.assertIn("101", handshake(f"http://localhost:{self.port}"))

    def test_the_live_link_is_held_back_like_every_other_route(self):
        pairing.set_mode("this_computer")
        key = base64.b64encode(os.urandom(16)).decode()
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall((
                f"GET /api/live HTTP/1.1\r\nHost: {OTHER}:{self.port}\r\nUpgrade: "
                "websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            self.assertIn("403", s.recv(200).split(b"\r\n")[0].decode())


class HostileNames(Served):
    HOSTILE = [
        "../../etc/passwd.stl", "..\\..\\windows\\win.ini.stl", "/etc/passwd.gcode",
        "C:\\Windows\\x.stl", "<img src=x onerror=alert(1)>.stl",
        "\"><script>alert(1)</script>.3mf", "a'b\"c<d>e&f=g.obj", "%2e%2e%2fsecret.stl",
        "name\x00.stl", "..", ".hidden.stl", "CON.stl", "nul.gcode", "lpt1.3mf"
    ]

    def test_a_cleaned_name_has_no_folder_no_markup_and_no_device_name(self):
        for hostile in self.HOSTILE:
            try:
                cleaned = file_library.clean_name(hostile)
            except ValueError:
                continue
            self.assertRegex(cleaned, r"^[A-Za-z0-9._ ()+-]+$", hostile)
            self.assertFalse(cleaned.startswith("."), hostile)
            self.assertEqual(file_library.clean_name(cleaned), cleaned, hostile)
            self.assertNotIn(
                cleaned.partition(".")[0].upper().rstrip(),
                ("CON", "NUL", "AUX", "PRN", "LPT1", "COM1"), hostile)

    def test_a_file_cannot_be_read_from_outside_the_library_by_any_route_that_takes_a_name(self):
        canary = os.path.join(os.path.dirname(file_library.FILES_DIR), "canary.gcode")
        with open(canary, "w") as handle:
            handle.write("SECRET-CANARY")
        self.addCleanup(lambda: os.path.exists(canary) and os.remove(canary))
        names = [
            "../canary.gcode", "..%2fcanary.gcode", "%2e%2e%2fcanary.gcode", "....//canary.gcode",
            "..\\canary.gcode", canary, "/etc/passwd", "C:\\Windows\\win.ini",
            "canary.gcode%00.stl", ".hidden.stl"
        ]
        from urllib.parse import quote
        routes = [
            "/api/files/raw?name=", "/api/files/thumb?name=", "/api/files/lines?name=",
            "/api/files/analysis?name=", "/api/files/plates?name=", "/api/projects/thumb?key=file:",
            "/api/projects/thumb?key=slicer:", "/api/timelapse/video?name=",
            "/api/prints/picture?id=", "/api/errors/guide?slug=", "/api/print/preview?file=",
            "/api/colours/plan?name="
        ]
        for route in routes:
            for name in names:
                for form in (quote(name, safe=""), name.replace(" ", "%20")):
                    status, body, _ = self.call(route + form + "&demo=1")
                    text = body if isinstance(body, str) else json.dumps(body)
                    self.assertNotIn("SECRET-CANARY", text, (route, name))
                    self.assertNotIn("root:x:0:0", text, (route, name))
                    self.assertLess(status, 500, (route, name, status, text[:120]))

    def test_an_upload_with_a_hostile_name_lands_inside_the_library_under_a_plain_name(self):
        from urllib.parse import quote
        library = os.path.realpath(file_library.FILES_DIR)
        places = [os.path.dirname(library), os.path.dirname(os.path.dirname(library)), os.getcwd()]
        body = b"G28\nG1 X10 Y10 E1\n"
        for hostile in ("../../escape.gcode", "..\\..\\escape2.gcode",
                        "<img src=x onerror=alert(1)>.gcode", "CON.gcode"):
            status, reply, _ = self.call("/api/files/upload?name=" + quote(hostile, safe=""),
                                         raw=body,
                                         method="POST")
            self.assertEqual(status, 200, (hostile, reply))
            saved = reply["name"]
            self.assertRegex(saved, r"^[A-Za-z0-9._ ()+-]+$", hostile)
            self.assertTrue(os.path.isfile(os.path.join(library, saved)), hostile)
            self.assertNotIn("/", saved)
            file_library.delete(saved)
        for folder in places:
            for name in ("escape.gcode", "escape2.gcode", "CON.gcode"):
                self.assertFalse(os.path.exists(os.path.join(folder, name)), (folder, name))

    def test_a_file_name_shown_in_the_library_cannot_carry_markup(self):
        for hostile in ("<b>x</b>.stl", "\"><svg onload=alert(1)>.stl"):
            self.assertNotRegex(file_library.clean_name(hostile), r"[<>\"'&=]")


class Limits(Served):
    def test_an_upload_that_claims_to_be_huge_is_refused_before_a_byte_is_read(self):
        started = time.time()
        status, body, _ = self.call("/api/files/upload?name=big.gcode", method="POST", raw=b"G28\n",
                                    headers={"Content-Length": "99999999999"})
        self.assertEqual(status, 400)
        self.assertIn("MB", body["error"])
        self.assertLess(time.time() - started, 5)

    def test_a_garbled_or_negative_length_is_refused_in_words(self):
        for value in ("abc", "-5", "1e9"):
            status, body, _ = self.call(
                "/api/pairing/lock", method="POST", raw=b"{}", headers={"Content-Length": value}
            )
            self.assertEqual(status, 400, value)
            self.assertIn("error", body, value)

    def test_a_json_body_over_a_megabyte_is_refused(self):
        status, body, _ = self.call("/api/pairing/lock",
                                    method="POST",
                                    raw=b"{}",
                                    headers={"Content-Length": str(2 * 1024 * 1024)})
        self.assertEqual(status, 400)
        self.assertIn("too large", body["error"])

    def test_broken_json_and_a_list_instead_of_an_object_never_crash_the_server(self):
        self.assertEqual(self.call("/api/pairing/lock", method="POST", raw=b"{not json")[0], 400)
        self.assertEqual(self.call("/api/pairing/lock", method="POST", raw=b"[1,2,3]")[0], 400)
        self.assertEqual(self.call("/api/pairing/lock", method="POST", raw=b"\xff\xfe\x00")[0], 400)
        self.assertEqual(self.call("/api/health")[0], 200)

    def test_a_flood_of_silent_connections_cannot_use_up_the_server(self):
        with mock.patch.object(app_part1, "MAX_CONNECTIONS", 3):
            held = [
                socket.create_connection(("127.0.0.1", self.port), timeout=10) for _ in range(3)
            ]
            try:
                self.wait_for(lambda: self.server._active >= 3)
                extra = socket.create_connection(("127.0.0.1", self.port), timeout=10)
                extra.settimeout(5)
                try:
                    # closed at once, not left waiting
                    self.assertEqual(extra.recv(10), b"")
                finally:
                    extra.close()
                held.pop().close()                                             # one leaves ...
                self.wait_for(lambda: self.server._active < 3)
                # ... and the next is answered
                self.assertEqual(self.call("/api/health")[0], 200)
            finally:
                for s in held:
                    s.close()
        self.wait_for(lambda: self.server._active == 0)
        self.assertEqual(self.server._active, 0)

    def test_a_burst_of_connections_is_taken_in_even_while_the_server_is_busy(self):
        # Python's default queue of 5 let 6 of 40 connections in and kept the rest waiting 51 s (measured 19 December
        # 2026): the browser's retries at 1, 3, 7 and 31 s were the "server stopped answering" stalls in a tester's record.
        from http.server import BaseHTTPRequestHandler
        # listening, but taking nothing in
        server = app_part1.DejaVuServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        held = []
        try:
            port = server.server_address[1]
            for _ in range(40):
                held.append(socket.create_connection(("127.0.0.1", port), timeout=2))
            self.assertEqual(len(held), 40)
        finally:
            for s in held:
                s.close()
            server.server_close()

    def test_a_zip_that_unpacks_to_far_more_than_it_claims_is_refused(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("3D/3dmodel.model", b"\0" * (3 * 1024 * 1024))
        with mock.patch.object(safe_zip, "MAX_PART_BYTES", 1024 * 1024):
            with self.assertRaises(ValueError):
                with safe_zip.open_archive(buffer.getvalue(), "3MF file") as archive:
                    safe_zip.read(archive, "3D/3dmodel.model", limit=1024 * 1024, what="3MF file")

    def test_something_that_is_not_a_zip_is_refused_in_words_not_with_a_crash(self):
        with self.assertRaises(ValueError):
            safe_zip.open_archive(b"PK\x03\x04 this is not really a zip", "3MF file")

    def test_a_backup_cannot_name_a_file_outside_the_data_folder(self):
        for name in ("../evil.json", "/etc/passwd", "a/../../b.json", "..\\x.json", "C:\\x.json",
                     "manifest.json", "tester/x.json"):
            with self.assertRaises(ValueError, msg=name):
                backup._safe_name(name)


class HostileFiles(unittest.TestCase):
    """Files from strangers: a model, a project or a plan inside one."""

    @staticmethod
    def project_with(part):
        import photo_studio
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(photo_studio.CUSTOM_GCODE_PART, part)
        return buffer.getvalue()

    def test_a_colour_swap_plan_with_a_document_declaration_is_refused_in_every_encoding(self):
        import photo_studio
        bomb = (
            '<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "xxxxxxxxxx"><!ENTITY y '
            '"&x;&x;&x;&x;&x;&x;&x;&x;&x;&x;">]>'
            '<custom_gcodes_per_layer>&y;</custom_gcodes_per_layer>')
        for label, payload in (("utf-8", bomb.encode("utf-8")),
                               ("utf-16",
                                bomb.replace(
                                    "?xml version=\"1.0\"?",
                                    "?xml version=\"1.0\" encoding=\"UTF-16\"?").encode("utf-16")),
                               ("a declaration only", b'<!DOCTYPE a><custom_gcodes_per_layer/>')):
            with self.assertRaises(ValueError, msg=label) as raised:
                photo_studio.read_swap_plan(self.project_with(payload))
            self.assertIn("declaration", str(raised.exception).lower(), label)

    def test_a_plain_colour_swap_plan_still_reads(self):
        import photo_studio
        plan = b'<?xml version="1.0"?><custom_gcodes_per_layer><plate><plate_info id="1"/></plate></custom_gcodes_per_layer>'
        photo_studio.read_swap_plan(self.project_with(plan))               # must not raise

    def test_a_service_address_that_is_not_a_web_address_is_never_opened(self):
        import outbound
        canary = os.path.join(ROOT, "README.md")
        for url in ("file://" + canary, "ftp://example.invalid/x", "gopher://example.invalid", "",
                    None, "//example.invalid/x"):
            result = outbound.send(url, "a test service")
            self.assertFalse(result["ok"], url)
            self.assertIn("http://", result["error"], url)


class SecretsStayPut(Served):
    """A saved token is never handed back to the page and never travels in a backup."""
    HA_TOKEN = "DVSECRETha" + "a1b2c3d4e5f6a7b8c9d0" * 2
    TELEGRAM = "123456789:DVSECRETtelegram_abcdefghijklmnopqrstuv"
    DISCORD = "https://discord.com/api/webhooks/123456789012345678/DVSECRETdiscord_abcdefghijklmnopqrstuvwxyz0123456789"

    def plant(self):
        import home_assistant_bridge
        import modules
        import notifications
        # an optional extra: its routes answer 403 while it is off
        modules.set_enabled("home_assistant_bridge", True)
        modules.set_enabled("notifications", True)
        self.addCleanup(modules.reset_state)
        home_assistant_bridge.save_settings({
            "base_url": "http://homeassistant.local:8123", "token": self.HA_TOKEN
        })
        notifications.save_settings({
            "telegram_bot_token": self.TELEGRAM, "discord_webhook_url": self.DISCORD
        })
        self.addCleanup(lambda: home_assistant_bridge.save_settings({"token": "", "base_url": ""}))
        self.addCleanup(lambda: notifications.save_settings(
            {"telegram_bot_token": "", "discord_webhook_url": ""}))

    def test_a_saved_token_is_not_in_any_answer_the_page_can_read(self):
        self.plant()
        for route in ("/api/homeassistant/settings", "/api/notifications/settings", "/api/modules",
                      "/api/security", "/api/app/info"):
            status, body, _ = self.call(route)
            self.assertEqual(status, 200, route)
            self.assertNotIn("DVSECRET", json.dumps(body), route)

    def test_a_saved_token_is_not_in_a_backup(self):
        self.plant()
        _, data = backup.create_backup()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                self.assertNotIn(b"DVSECRET", archive.read(name), name)

    def test_the_masked_stand_in_never_overwrites_a_saved_token(self):
        import home_assistant_bridge
        self.plant()
        shown = self.call("/api/homeassistant/settings")[1]
        self.assertTrue(shown["token"])
        # the page saves what it was shown
        self.call("/api/homeassistant/settings", {"token": shown["token"]})
        self.assertEqual(home_assistant_bridge._load_settings()["token"], self.HA_TOKEN)


class PluginPaneDocument(Served):
    """A plugin's pane is a page of its own with its own policy: a frame built from text would inherit the page's script rule."""

    def install(self,
                pid,
                permissions=(),
                script="document.getElementById('root').textContent = 'hello';"):
        import plugins
        plugins.reset()
        self.addCleanup(plugins.reset)
        files = {
            "plugin.json": json.dumps({
                "id": pid, "name": "Probe", "version": "1.0.0", "description": "A test.",
                "author": "Me", "permissions": list(permissions),
                "pane": {"title": "Probe", "script": "pane.js"}
            }), "pane.js": script
        }
        plugins.install(files)
        return plugins

    def test_the_pane_comes_with_its_own_policy_and_no_network_by_default(self):
        plugins = self.install("pane-probe")
        plugins.set_on("pane-probe", True)
        status, text, reply = self.call("/api/plugins/pane-frame?id=pane-probe")
        self.assertEqual(status, 200)
        policy = reply.getheader("Content-Security-Policy") or ""
        self.assertIn("connect-src 'none'", policy)
        self.assertIn("script-src 'unsafe-inline'", policy)
        self.assertIn("default-src 'none'", policy)
        self.assertIn("frame-ancestors 'self'", policy)
        self.assertIn("document.getElementById('root')", text)
        self.assertIn("window.dejavu", text)

    def test_network_is_allowed_only_when_the_plugin_was_granted_it(self):
        plugins = self.install("net-probe", permissions=["network"])
        plugins.set_on("net-probe", True)
        self.assertIn(
            "connect-src 'none'",
            self.call("/api/plugins/pane-frame?id=net-probe")[2].getheader(
                "Content-Security-Policy"))
        plugins.set_grant("net-probe", "network", True)
        self.assertIn(
            "connect-src https:",
            self.call("/api/plugins/pane-frame?id=net-probe")[2].getheader(
                "Content-Security-Policy"))

    def test_a_script_cannot_close_its_own_tag_and_write_page_markup_after_it(self):
        plugins = self.install("tag-probe", script="x = '</script><img src=x onerror=alert(1)>';")
        plugins.set_on("tag-probe", True)
        _, text, _ = self.call("/api/plugins/pane-frame?id=tag-probe")
        # the bridge's and the plugin's own, no more
        self.assertEqual(len(re.findall(r"</script>", text)), 2)
        self.assertIn("<\\/script>", text)

    def test_a_pane_that_is_off_or_unknown_is_not_handed_out(self):
        self.install("off-probe")
        self.assertEqual(self.call("/api/plugins/pane-frame?id=off-probe")[0], 403)
        self.assertGreaterEqual(self.call("/api/plugins/pane-frame?id=nobody")[0], 400)

    def test_the_pane_is_held_back_like_every_other_route(self):
        plugins = self.install("lock-probe")
        plugins.set_on("lock-probe", True)
        pairing.set_mode("this_computer")
        self.assertEqual(self.call("/api/plugins/pane-frame?id=lock-probe", host=OTHER)[0], 403)
        self.assertEqual(self.call("/api/plugins/pane-frame?id=lock-probe")[0], 200)


class ReadingChangesNothing(unittest.TestCase):
    def test_every_get_route_asked_twice_changes_no_file_the_second_time(self):
        run = subprocess.run(
            [sys.executable,
             os.path.join(ROOT, "tools", "security-audit.py"), "--json"],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=ROOT)
        lines = [line for line in run.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(lines, run.stdout[-500:] + run.stderr[-500:])
        result = json.loads(lines[-1])
        self.assertGreaterEqual(result["routes"], 100)
        self.assertEqual(result["second_round"], {}, "a GET route changed a file on its second ask")
        # The first round only creates files with their defaults. A new entry here needs a reason in docs/security.md.
        known = {
            "modules.json", "cost_settings.json", "filament_inventory.json", "maintenance_log.json",
            "maintenance_log.u1-garage.json", "maintenance_log.u1-studio.json",
            "maintenance_log.u1-workshop.json"
        }
        for path, names in result["first_round"].items():
            for name in names:
                self.assertIn(name, known, f"{path} wrote {name} on first read")


class BackupsLeaveAccessOut(Served):
    def test_device_keys_and_the_log_are_not_in_a_backup(self):
        self.pair("Phone")
        access_log.note("refused", "/api/x", 401, OTHER, reason="not_paired")
        self.assertTrue(os.path.exists(pairing._DEVICES_PATH))
        _, data = backup.create_backup()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
        for never in backup.NEVER_SAVED:
            self.assertNotIn(never, names)

    def test_an_older_backup_that_holds_them_does_not_bring_a_revoked_device_back(self):
        self.pair("Phone")
        with mock.patch.object(backup, "NEVER_SAVED", set()):
            _, data = backup.create_backup()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertIn("paired_devices.json", archive.namelist())
        _, payload = backup._validate(data)
        for never in backup.NEVER_SAVED:
            self.assertNotIn(never, payload)


class PageSource(unittest.TestCase):
    """What lets a strict script policy hold: the page's files never rely on inline script."""

    @staticmethod
    def sources():
        for name in sorted(os.listdir(FRONTEND)):
            if name.endswith((".js", ".html")) and name != "tester-report-sample.html":
                with open(os.path.join(FRONTEND, name), encoding="utf-8",
                          errors="replace") as handle:
                    yield name, handle.read()

    def test_no_inline_event_handler_in_a_page_or_in_markup_a_script_builds(self):
        pattern = re.compile(
            r"""\son(?:click|dblclick|change|input|load|error|submit|keydown|keyup|keypress|mouseover|mouseout|"""
            r"""mousedown|mouseup|focus|blur|pointerdown|pointerup|touchstart|toggle|animationend)\s*=\s*["'\\]""",
            re.I)
        for name, text in self.sources():
            self.assertEqual([], pattern.findall(text),
                             f"{name} has an inline handler: use a listener instead")

    def test_no_javascript_address_no_eval_no_function_built_from_text(self):
        for name, text in self.sources():
            code = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
            self.assertNotRegex(code, r"""["'(\s=]javascript:""", name)
            self.assertNotRegex(code, r"\beval\s*\(", name)
            self.assertNotRegex(code, r"\bnew\s+Function\s*\(", name)
            self.assertNotRegex(code, r"""\bset(?:Timeout|Interval)\s*\(\s*["'`]""", name)

    def test_the_main_page_loads_only_scripts_from_its_own_folder(self):
        with open(os.path.join(FRONTEND, "index.html"), encoding="utf-8") as handle:
            text = handle.read()
        for src in re.findall(r"<script[^>]*\ssrc=[\"']([^\"']+)", text, re.I):
            self.assertFalse(re.match(r"(?:https?:)?//", src), src)
        self.assertEqual([], [
            a for a, b in re.findall(r"<script\b([^>]*)>(.*?)</script>", text, re.S | re.I)
            if "src=" not in a and b.strip()
        ])


if __name__ == "__main__":
    unittest.main()

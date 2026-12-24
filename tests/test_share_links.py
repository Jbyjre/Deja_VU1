"""
Sharing one file to a phone by QR code: backend/share_links.py and the routes that use it.

  ShareModule       the keys, the ten minutes, the limit, stopping, names that could harm a header, a file that goes away
  ShareOverHttp     the real server: a link made on this computer opens on another device and nowhere else, as a download
  ShareRefusals     another device cannot make or list links, "only this computer" and a switched-off module hold, a link that
                    ended or never was answers the same words

A request that arrives with a network-address Host header stands in for another device (the same trick tests/test_security.py
uses). Nothing here reaches a printer or the internet.
"""
import http.client
import json
import os
import sys
import threading
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import app as dv_app          # noqa: E402
import discovery              # noqa: E402
import file_library           # noqa: E402
import modules                # noqa: E402
import pairing                # noqa: E402
import share_links            # noqa: E402
import timelapse              # noqa: E402

OTHER = "192.168.1.20"
PHONE = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"
)
BODY = b"G1 X10 Y10\n" * 400


def put_library_file(name, data=BODY):
    os.makedirs(file_library.FILES_DIR, exist_ok=True)
    path = os.path.join(file_library.FILES_DIR, name)
    with open(path, "wb") as handle:
        handle.write(data)
    return path


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


class ShareModule(unittest.TestCase):
    def setUp(self):
        share_links.reset()
        self.clock = Clock()
        patcher = mock.patch.object(share_links, "_clock", self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(share_links.reset)
        self.path = put_library_file("share-me.gcode")
        self.addCleanup(lambda: os.path.exists(self.path) and os.remove(self.path))

    def test_a_link_has_a_long_random_key_and_a_separate_id(self):
        made = share_links.create("library", "share-me.gcode")
        self.assertRegex(made["key"], r"^[A-Za-z0-9_-]{32}$")
        self.assertNotEqual(made["id"], made["key"])
        self.assertNotIn(made["key"], made["id"])
        self.assertEqual(made["size"], len(BODY))
        again = share_links.create("library", "share-me.gcode")
        self.assertNotEqual(made["key"], again["key"])

    def test_the_list_the_page_reads_never_holds_a_key(self):
        made = share_links.create("library", "share-me.gcode")
        rows = share_links.listing()
        self.assertEqual(len(rows), 1)
        self.assertNotIn(made["key"], json.dumps(rows))
        self.assertEqual(rows[0]["id"], made["id"])
        self.assertEqual(rows[0]["seconds_left"], share_links.TTL_SECONDS)

    def test_a_link_ends_after_ten_minutes(self):
        made = share_links.create("library", "share-me.gcode")
        self.clock.now += share_links.TTL_SECONDS - 1
        self.assertIsNotNone(share_links.open_for_download(made["key"]))
        self.clock.now += 2
        self.assertIsNone(share_links.open_for_download(made["key"]))
        self.assertEqual(share_links.listing(), [])

    def test_stopping_one_or_all_ends_them_at_once(self):
        a = share_links.create("library", "share-me.gcode")
        b = share_links.create("library", "share-me.gcode")
        self.assertTrue(share_links.stop(a["id"]))
        self.assertIsNone(share_links.open_for_download(a["key"]))
        self.assertIsNotNone(share_links.open_for_download(b["key"]))
        self.assertFalse(share_links.stop(a["id"]), "stopping what is already stopped says so")
        self.assertEqual(share_links.stop_all(), 1)
        self.assertIsNone(share_links.open_for_download(b["key"]))

    def test_only_so_many_links_are_open_at_once(self):
        for _ in range(share_links.MAX_LIVE):
            share_links.create("library", "share-me.gcode")
        with self.assertRaises(ValueError) as caught:
            share_links.create("library", "share-me.gcode")
        self.assertIn(str(share_links.MAX_LIVE), str(caught.exception))
        # the old ones ran out, so there is room again
        self.clock.now += share_links.TTL_SECONDS + 1
        share_links.create("library", "share-me.gcode")

    def test_a_key_that_is_not_a_key_opens_nothing(self):
        share_links.create("library", "share-me.gcode")
        for bad in ("", "x", "../../etc/passwd", "a" * 31, "a" * 33, "a" * 32 + "/..", None, 5,
                    "%2e%2e%2f" * 4):
            self.assertIsNone(share_links.open_for_download(bad), repr(bad))

    def test_the_phone_never_chooses_the_file(self):
        made = share_links.create("library", "share-me.gcode")
        path, _ctype, shown, kind = share_links.open_for_download(made["key"])
        self.assertEqual(os.path.realpath(path), os.path.realpath(self.path))
        self.assertEqual((shown, kind), ("share-me.gcode", "library"))

    def test_only_a_library_file_or_a_kept_video_can_be_shared(self):
        for kind, name in (("library", "../../etc/passwd"), ("library", "nothing-here.gcode"),
                           ("library", ""), ("library", "notes.txt"),
                           ("settings", "share-me.gcode"), ("", "share-me.gcode"), (None, None),
                           ("timelapse", "../share-me.gcode"), ("timelapse", "not-there.mp4")):
            with self.assertRaises(ValueError, msg=repr((kind, name))):
                share_links.create(kind, name)
        self.assertEqual(share_links.listing(), [])

    def test_a_file_deleted_after_sharing_is_gone_for_the_phone(self):
        made = share_links.create("library", "share-me.gcode")
        os.remove(self.path)
        self.assertIsNone(share_links.open_for_download(made["key"]))

    def test_a_name_cannot_break_out_of_the_download_header(self):
        for name in ('a"b.gcode', "a\r\nSet-Cookie: x=1", "a\\b", "x/../y", "\x00"):
            shown = share_links._plain_name(name)
            self.assertFalse(any(c in shown for c in '"\r\n\\/\x00'), repr(shown))
        self.assertEqual(share_links._plain_name(""), "file")

    def test_it_counts_how_often_the_phone_asked(self):
        made = share_links.create("library", "share-me.gcode")
        share_links.open_for_download(made["key"])
        share_links.open_for_download(made["key"])
        self.assertEqual(share_links.listing()[0]["opened"], 2)

    def test_a_kept_time_lapse_can_be_shared(self):
        folder = timelapse._saved_dir("share-test-printer")
        os.makedirs(folder, exist_ok=True)
        video = os.path.join(folder, "clip one.mp4")
        with open(video, "wb") as handle:
            handle.write(b"\x00\x00\x00\x18ftypmp42" + b"x" * 64)
        self.addCleanup(lambda: os.path.exists(video) and os.remove(video))
        made = share_links.create("timelapse", "clip one.mp4", "share-test-printer")
        path, ctype, shown, kind = share_links.open_for_download(made["key"])
        self.assertEqual((os.path.basename(path), ctype, shown, kind),
                         ("clip one.mp4", "video/mp4", "clip one.mp4", "timelapse"))
        # the same name on another printer is another file, which is not there
        with self.assertRaises(ValueError):
            share_links.create("timelapse", "clip one.mp4", "another-printer")


class Served(unittest.TestCase):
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
        share_links.reset()
        self.clock = Clock()
        for patcher in (mock.patch.object(share_links, "_clock", self.clock),
                        mock.patch.object(discovery, "home_addresses", lambda: [OTHER])):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(pairing.reset)
        self.addCleanup(share_links.reset)
        self.path = put_library_file("phone-copy.gcode")
        self.addCleanup(lambda: os.path.exists(self.path) and os.remove(self.path))

    def call(self, path, body=None, host="localhost", headers=None, method=None):
        head = {
            "Host": f"{host}:{self.port}", "User-Agent": PHONE if host != "localhost" else "test"
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            head["Content-Type"] = "application/json"
        head.update(headers or {})
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            conn.request(
                method or ("GET" if data is None else "POST"), path, body=data, headers=head
            )
            reply = conn.getresponse()
            payload = reply.read()
            try:
                parsed = json.loads(payload)
            except ValueError:
                parsed = payload
            return reply.status, parsed, reply

        finally:
            conn.close()

    def share(self, name="phone-copy.gcode", kind="library"):
        status, body, _ = self.call("/api/share", {"kind": kind, "name": name})
        self.assertEqual(status, 200, body)
        return body

    def phone_path(self, body):
        return "/s/" + body["url"].rsplit("/s/", 1)[1]


class ShareOverHttp(Served):
    def test_a_link_made_on_this_computer_opens_on_another_device_as_a_download(self):
        made = self.share()
        self.assertTrue(made["url"].startswith(f"http://{OTHER}:"), made["url"])
        self.assertRegex(made["url"], r"/s/[A-Za-z0-9_-]{32}$")
        self.assertIsInstance(made["qr"], list)
        self.assertEqual(made["seconds"], share_links.TTL_SECONDS)
        status, body, reply = self.call(self.phone_path(made), host=OTHER)
        self.assertEqual(status, 200)
        self.assertEqual(body, BODY)
        self.assertIn("attachment", reply.getheader("Content-Disposition"))
        self.assertIn('filename="phone-copy.gcode"', reply.getheader("Content-Disposition"))
        self.assertEqual(reply.getheader("Cache-Control"), "no-store")

    def test_the_phone_can_ask_for_a_piece_and_keeps_going(self):
        made = self.share()
        status, body, reply = self.call(self.phone_path(made),
                                        host=OTHER,
                                        headers={"Range": "bytes=11-21"})
        self.assertEqual(status, 206)
        self.assertEqual(body, BODY[11:22])
        self.assertEqual(reply.getheader("Content-Range"), f"bytes 11-21/{len(BODY)}")

    def test_the_list_shows_that_the_phone_fetched_it_and_never_shows_the_key(self):
        made = self.share()
        self.call(self.phone_path(made), host=OTHER)
        status, listed, _ = self.call("/api/share")
        self.assertEqual(status, 200)
        self.assertEqual(listed["shares"][0]["opened"], 1)
        self.assertNotIn(made["url"].rsplit("/", 1)[1], json.dumps(listed))

    def test_stopping_a_link_ends_it_for_the_phone(self):
        made = self.share()
        status, out, _ = self.call("/api/share/stop", {"id": made["id"]})
        self.assertEqual((status, out), (200, {"stopped": 1}))
        status, page, _ = self.call(self.phone_path(made), host=OTHER)
        self.assertEqual(status, 404)
        self.assertIn(b"This link has ended", page)

    def test_a_link_that_ran_out_says_the_same_as_one_that_never_was(self):
        made = self.share()
        self.clock.now += share_links.TTL_SECONDS + 1
        ended = self.call(self.phone_path(made), host=OTHER)
        never = self.call("/s/" + "a" * 32, host=OTHER)
        self.assertEqual((ended[0], ended[1]), (never[0], never[1]))
        self.assertEqual(ended[0], 404)

    def test_a_link_opens_for_an_unpaired_phone_even_when_paired_devices_only_is_on(self):
        # The key is the permission, and the person made the link on purpose; every other route still needs the pairing.
        pairing.set_mode("paired")
        made = self.share()
        self.assertEqual(self.call(self.phone_path(made), host=OTHER)[0], 200)
        self.assertEqual(self.call("/api/printer?demo=1", host=OTHER)[0], 401)

    def test_the_key_is_never_written_to_the_window(self):
        made = self.share()
        key = made["url"].rsplit("/", 1)[1]
        written = []
        with mock.patch.object(dv_app.console, "write", lambda text: written.append(text)):
            # a good open is not logged at all
            self.call(self.phone_path(made), host=OTHER)
            self.share_stop(made)
            # a 404 is logged, without the key
            self.call("/s/" + key, host=OTHER)
            self.call("/s/" + key + "?x=1", host=OTHER)
        self.assertTrue(written, "a refused request is still logged")
        self.assertNotIn(key, "".join(written))

    def share_stop(self, made):
        self.assertEqual(self.call("/api/share/stop", {"id": made["id"]})[0], 200)

    def test_the_answer_page_carries_the_closed_policy(self):
        status, _page, reply = self.call("/s/" + "b" * 32, host=OTHER)
        self.assertEqual(status, 404)
        self.assertIn("default-src 'none'", reply.getheader("Content-Security-Policy"))
        self.assertEqual(reply.getheader("Cache-Control"), "no-store")


class ShareRefusals(Served):
    def test_another_device_cannot_make_or_list_or_stop_a_link(self):
        self.assertEqual(
            self.call("/api/share", {"kind": "library", "name": "phone-copy.gcode"}, host=OTHER)[0],
            403)
        self.assertEqual(self.call("/api/share", host=OTHER)[0], 403)
        self.assertEqual(self.call("/api/share/stop", {"all": True}, host=OTHER)[0], 403)
        self.assertEqual(share_links.listing(), [])

    def test_even_a_paired_phone_cannot_make_a_link(self):
        device = pairing.redeem_code(
            pairing.generate_code()["code"], "Phone", address=OTHER, agent=PHONE
        )
        status, _body, _ = self.call("/api/share", {"kind": "library", "name": "phone-copy.gcode"},
                                     host=OTHER,
                                     headers={"Cookie": f"{pairing.COOKIE}={device['token']}"})
        self.assertEqual(status, 403)

    def test_only_this_computer_mode_says_why_no_link_is_made(self):
        pairing.set_mode("this_computer")
        status, body, _ = self.call("/api/share", {"kind": "library", "name": "phone-copy.gcode"})
        self.assertEqual(status, 400)
        self.assertIn("only this computer", body["error"])
        self.assertEqual(share_links.listing(), [])

    def test_a_link_made_before_only_this_computer_was_chosen_stops_working_for_a_phone(self):
        made = self.share()
        pairing.set_mode("this_computer")
        status, page, _ = self.call(self.phone_path(made), host=OTHER)
        self.assertEqual(status, 403)
        self.assertIn(b"only the computer it runs on", page)

    def test_no_network_address_is_said_in_words(self):
        with mock.patch.object(discovery, "home_addresses", lambda: []):
            status, body, _ = self.call("/api/share",
                                        {"kind": "library", "name": "phone-copy.gcode"})
        self.assertEqual(status, 400)
        self.assertIn("home network", body["error"])

    def test_a_name_that_is_not_in_the_library_is_refused_in_words(self):
        status, body, _ = self.call("/api/share", {"kind": "library", "name": "../../etc/passwd"})
        self.assertEqual(status, 400)
        self.assertTrue(body["error"])
        status, body, _ = self.call("/api/share", {"kind": "somewhere", "name": "phone-copy.gcode"})
        self.assertEqual(status, 400)

    def test_a_switched_off_module_holds_both_the_making_and_the_opening(self):
        made = self.share()
        real = modules.is_enabled
        with mock.patch.object(
                modules, "is_enabled", lambda module_id: False
                if module_id == "file_library" else real(module_id)):
            self.assertEqual(
                self.call("/api/share", {"kind": "library", "name": "phone-copy.gcode"})[0], 403)
            status, page, _ = self.call(self.phone_path(made), host=OTHER)
            self.assertEqual(status, 403)
            self.assertIn(b"switched off", page)

    def test_the_old_routes_still_say_what_they_said(self):
        # A path that only looks like the link route is just a missing page.
        self.assertEqual(self.call("/s", host=OTHER)[0], 404)
        self.assertEqual(self.call("/share/abc", host=OTHER)[0], 404)


class ShareSource(unittest.TestCase):
    def test_the_two_routes_that_make_and_stop_a_link_check_for_this_computer_first(self):
        with open(os.path.join(ROOT, "backend", "app_post.py"), encoding="utf-8") as handle:
            text = handle.read()
        start = text.index('if route in ("/api/share", "/api/share/stop"):')
        block = text[start:text.index('if route == "/api/security/log/clear":', start)]
        self.assertLess(block.index("self._this_computer()"), block.index("share_links.create("))
        self.assertLess(block.index("self._this_computer()"), block.index("share_links.stop"))

    def test_nothing_writes_a_key_to_disk_or_the_log(self):
        with open(os.path.join(ROOT, "backend", "share_links.py"), encoding="utf-8") as handle:
            text = handle.read()
        for forbidden in ("save_json", "open(", "console.write", "access_log", "print("):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()

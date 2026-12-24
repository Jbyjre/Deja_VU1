"""What can leave this computer: the list in frontend/privacy.json against the
code. The Settings card shows it and docs/privacy.md is made from it.

These fail when a backend module opens a connection, or a page loads something
from another site, that isn't in the list. To add a connection, put it in
frontend/privacy.json and run `python3 tools/privacy_doc.py`.
"""

import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import privacy_doc

BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")

# What opens a connection from this computer to another one (a server answering
# requests does not count).
CLIENT_CALLS = re.compile(
    r"urlopen\(|build_opener\(|HTTPSConnection|HTTPConnection\(|create_connection\(|socket\.socket\("
)
URL_HOST = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9.-]*\.[a-z]{2,})")

# Web addresses in the code that are not connections. Each has its reason.
NOT_A_CONNECTION = {
    "schemas.microsoft.com": "an XML namespace name in 3MF files, never fetched",
    "schemas.openxmlformats.org": "an XML namespace name in 3MF files, never fetched",
    "www.apple.com": "the property list document type name in a macOS launcher file, never fetched",
    "www.w3.org": "the SVG namespace name in a picture drawn by the program, never fetched",
    "homeassistant.local": "the example in a message that asks you for Home Assistant's address",
    "www.python.org": "a link in a message about Python, shown as text",
    "www.klipper3d.org": "a link under the bed mesh advice that the person may open in their own "
                         "browser; the program never fetches it",
    "shop.snapmaker.com": "the source links under the plate and glue notes (Snapmaker's plate "
                          "tables), opened by the person; the program never fetches them",
    "modelcontextprotocol.io": "the address of the published rules the AI connection follows, in a "
                               "code comment; the program never fetches it",
    "deno.land": "Deno's install command shown on the Printer screen page for the person to type; "
                 "the program never fetches it",
}
# Files whose addresses are the services you connect, or the pages that give
# out their keys, covered by the "ai" entry.
SERVICE_FILES = ("ai_providers.py", "ai_signin.py")


def listing():
    with open(os.path.join(FRONTEND, "privacy.json"), encoding="utf-8") as fh:
        return json.load(fh)


def listed_hosts(data):
    hosts = set()
    for item in data["connections"]:
        for h in item["hosts"]:
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*\.[a-z]{2,}", h):
                hosts.add(h.lower())
    return hosts


def covered(host, hosts):
    host = host.lower()
    return any(host == h or host.endswith("." + h) or ("www." + host) == h or host == "www." + h
               for h in hosts)


def source_files(folder, suffix):
    for name in sorted(os.listdir(folder)):
        if name.endswith(suffix):
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as fh:
                yield name, fh.read()


class TestTheListIsComplete(unittest.TestCase):
    def test_every_entry_says_when_what_and_how_to_stop_in_words(self):
        data = listing()
        ids = [c["id"] for c in data["connections"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("sends no usage counts", data["summary"])
        for item in data["connections"]:
            for field in ("title", "scope", "when", "sends", "stop"):
                self.assertTrue(str(item.get(field, "")).strip(), f"{item['id']} has no {field}")
            self.assertIn(item["scope"], ("internet", "your network"), item["id"])
            self.assertTrue(item["hosts"], f"{item['id']} names no address")
            for text in (item["when"], item["sends"], item["stop"], item["title"]):
                self.assertNotIn("—", text, item["id"])
        for line in data["never"]:
            self.assertTrue(line.strip())

    def test_every_file_the_list_points_to_exists(self):
        for item in listing()["connections"]:
            for name in item["code"]:
                self.assertTrue(os.path.isfile(os.path.join(BACKEND, name)),
                                f"{item['id']}: {name}")

    def test_every_backend_module_that_opens_a_connection_is_on_the_list(self):
        listed = {name for item in listing()["connections"] for name in item["code"]}
        found = {name for name, text in source_files(BACKEND, ".py") if CLIENT_CALLS.search(text)}
        missing = sorted(found - listed
                         - {"app.py", "app_get.py", "app_post.py", "app_shared.py", "websocket.py"})
        self.assertEqual(
            missing, [], "These modules open a connection and the privacy list does not name them: "
            + ", ".join(missing) + ". Add them to frontend/privacy.json first.")

    def test_the_servers_own_modules_only_listen(self):
        # The web server and the WebSocket module answer connections; they are
        # the one place a socket call is not a way out.
        for name in ("app.py", "app_get.py", "app_post.py", "app_shared.py"):
            with open(os.path.join(BACKEND, name), encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotRegex(
                text,
                r"urlopen\(|build_opener\(|HTTPSConnection|HTTPConnection\(|create_connection\(",
                name)

    def test_every_web_address_in_the_backend_is_on_the_list_or_is_not_a_connection(self):
        hosts = listed_hosts(listing())
        unknown = {}
        for name, text in source_files(BACKEND, ".py"):
            if name in SERVICE_FILES:
                continue
            for host in URL_HOST.findall(text):
                if not covered(host, hosts) and host not in NOT_A_CONNECTION:
                    unknown.setdefault(host, set()).add(name)
        found = json.dumps({k: sorted(v) for k, v in unknown.items()})
        self.assertEqual(
            unknown, {},
            "Web addresses the privacy list does not cover (add them to frontend/privacy.json, "
            "or to NOT_A_CONNECTION here with the reason they are not fetched): " + found)

    def test_scripts_fetch_nothing_from_another_site_and_load_nothing_from_a_cdn(self):
        for name, text in source_files(FRONTEND, ".js"):
            self.assertNotRegex(text, r"""fetch\(\s*['"`]https?://""", name)
            self.assertNotRegex(text, r"""\bimport\(\s*['"`]https?://""", name)
            self.assertNotRegex(text, r"""new\s+(?:WebSocket|EventSource)\(\s*['"`]wss?://""", name)
            # Tester mode's beacon goes to this server only, so an absolute
            # address is the thing to refuse.
            self.assertNotRegex(text, r"""sendBeacon\(\s*['"`]https?://""", name)
        for name, text in source_files(FRONTEND, ".html"):
            if name == "welcome.html":
                continue
            self.assertNotRegex(text, r"""<script[^>]+src=["']https?://""", name)
            self.assertNotRegex(text,
                                r"""<link[^>]+rel=["']stylesheet["'][^>]+href=["']https?://""",
                                name)

    def test_every_site_a_script_links_to_is_on_the_list(self):
        hosts = listed_hosts(listing())
        unknown = {}
        for name, text in source_files(FRONTEND, ".js"):
            for host in URL_HOST.findall(text):
                if not covered(host, hosts) and host not in NOT_A_CONNECTION:
                    unknown.setdefault(host, set()).add(name)
        self.assertEqual(
            unknown, {}, "Sites the page links to that the privacy list does not name: "
            + json.dumps({k: sorted(v) for k, v in unknown.items()}))

    def test_tester_mode_has_no_way_out(self):
        # Tester mode's modules don't open a connection.
        for name, text in source_files(BACKEND, ".py"):
            if name.startswith(("tester", "tester_")):
                self.assertNotRegex(
                    text, CLIENT_CALLS.pattern + r"|import urllib\.request|import http\.client",
                    name)


class TestTheWordsAreKept(unittest.TestCase):
    def test_the_document_is_what_the_list_makes(self):
        with open(os.path.join(ROOT, "docs", "privacy.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), privacy_doc.render(listing()),
                             "Run python3 tools/privacy_doc.py")

    def test_the_readme_says_what_leaves_and_points_to_the_page(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        self.assertIn("What leaves this computer", readme)
        self.assertIn("docs/privacy.md", readme)
        self.assertIn("no usage counts, no analytics and no crash reports", readme)

    def test_settings_shows_the_list(self):
        with open(os.path.join(FRONTEND, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn('id="privacy-card"', html)
        self.assertIn('<script src="privacy.js"></script>', html)
        self.assertIn('href="privacy.css"', html)


if __name__ == "__main__":
    unittest.main()

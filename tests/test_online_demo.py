"""
The online demo: the recording the public Cloudflare link plays when there's
no server (frontend/demo/, made by tools/online-demo/record.py).
"""

import json
import os
import runpy
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DEMO = os.path.join(ROOT, "frontend", "demo")
RECORDER = runpy.run_path(os.path.join(ROOT, "tools", "online-demo", "record.py"), run_name="recorder")


class TestRecording(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(DEMO, "recording.json"), encoding="utf-8") as f:
            cls.rec = json.load(f)

    def test_it_holds_every_get_route_the_server_has(self):
        # A new route means the recording is out of date: re-run the recorder.
        self.assertEqual(self.rec["routes"], RECORDER["get_routes"](),
                         "Routes changed: run python3 tools/online-demo/record.py")
        skip = RECORDER["TIMELINE"] | RECORDER["NOT_RECORDED"]
        recorded = {k.split("?")[0] for k in self.rec["get"]}
        for path in self.rec["routes"]:
            if path not in skip:
                self.assertIn(path, recorded)

    def test_only_simulated_printers(self):
        self.assertEqual(self.rec["printers"], ["u1-workshop", "u1-studio", "u1-garage"])
        for frame in self.rec["frames"]:
            self.assertTrue(all(p["demo"] for p in frame["fleet"]))
        for entry in self.rec["bodies"]:
            body = entry["body"]
            if isinstance(body, dict) and body.get("connected"):
                self.assertTrue(body.get("demo"), body)

    def test_the_live_feed_is_calm(self):
        # A visitor's first minute: prints that go well. Trouble comes only when they press Break something.
        self.assertGreaterEqual(len(self.rec["frames"]), 60)
        self.assertFalse([e for e in self.rec["events"] if e["event"].get("event") in ("failed", "printer_problem")])
        for frame in self.rec["frames"]:
            self.assertEqual(set(frame["state"]), set(self.rec["printers"]))
            for pid, state in frame["state"].items():
                self.assertIn(state["state"], ("printing", "ready", "complete"), pid)
        names = [p["name"] for p in self.rec["frames"][0]["fleet"]]
        self.assertEqual(names, ["Lenny", "Big Bertha", "Walter"])

    def test_the_trouble_a_visitor_can_make_is_recorded(self):
        for kind in RECORDER["TROUBLE"]:
            self.assertTrue(self.rec["trouble"][kind], kind)
            for pid in self.rec["trouble"][kind]:
                self.assertIn(pid, self.rec["printers"])

    def test_the_spools_a_visitor_can_load_are_the_bench_ones(self):
        with open(os.path.join(ROOT, "frontend", "benchmark", "data.js"), encoding="utf-8") as f:
            text = f.read()
        bench = {s["id"]: s for s in json.loads(text[text.index("{"):text.rindex("}") + 1])["spools"]}
        self.assertEqual([s["id"] for s in self.rec["spools"]], list(RECORDER["SPOOLS"]))
        for spool in self.rec["spools"]:
            self.assertEqual(spool["hex"], bench[spool["id"]]["hex"], spool["id"])
            self.assertIn(spool["name"], bench[spool["id"]]["name"])

    def test_every_answer_points_at_a_body_and_every_file_is_there(self):
        for key, i in self.rec["get"].items():
            self.assertLess(i, len(self.rec["bodies"]), key)
        for name in self.rec["files"]:
            self.assertTrue(os.path.isfile(os.path.join(DEMO, "files", name)), name)
        for entry in self.rec["bodies"]:
            body = entry["body"]
            if isinstance(body, dict) and "__file__" in body:
                self.assertTrue(os.path.isfile(os.path.join(DEMO, body["__file__"])), body)
        for name in self.rec["thumbs"]:
            self.assertTrue(os.path.isfile(os.path.join(DEMO, "thumbs", name + ".png")), name)

    def test_keys_ignore_what_doesnt_change_the_answer(self):
        key = RECORDER["key_for"]
        self.assertEqual(key("/api/x", {"demo": 1, "printer": "a", "since": 4, "b": 2}), "/api/x?b=2&printer=a")
        self.assertEqual(key("/api/x", {}), "/api/x")


def _compact(name):
    """A frontend file with all spacing removed, so these checks survive reformatting."""
    with open(os.path.join(ROOT, "frontend", name), encoding="utf-8") as f:
        return "".join(f.read().split())


class TestFirstLook(unittest.TestCase):
    """What a first-time visitor of the demo sees, found by walking every screen in Chromium."""

    def test_the_public_demo_opens_on_the_dashboard_not_the_setup_wizard(self):
        # Every step of the wizard is disabled or says "recording" in the public demo; it stays
        # one press away under Preferences, Replay setup.
        self.assertIn("elseif(!read(seenKey)&&!tourOn()&&!newURLSearchParams(location.search).has('demo'))open();",
                      _compact("launchpad.js"))

    def test_the_visitor_runs_the_demo(self):
        # The bar and the drawn camera load only in the online demo, and nothing of either is in the app's own page.
        page = _compact("index.html")
        demo = _compact("app-demo.js")
        for part in ("demo-controls.js", "demo-controls.css", "demo-camera.js"):
            self.assertNotIn(part, page)
            self.assertIn(part, demo)
        bar = _compact("demo-controls.js")
        for kind in RECORDER["TROUBLE"]:
            self.assertIn(kind + ":{", bar)

    def test_the_first_card_has_the_film_and_one_way_in(self):
        demo = _compact("app-demo.js")
        for piece in ("data-film-play", "data-dw-run", "data-dw-tour"):
            self.assertIn(piece, demo)

    def test_cameras_ask_again_when_demo_data_or_the_printer_changes(self):
        src = _compact("printer-page.js")
        self.assertIn("addEventListener('dv-printer',restartCams)", src)
        self.assertIn("$('demo-toggle')", src)
        self.assertIn("addEventListener('change',restartCams)", src)

    def test_printer_file_rows_wrap_instead_of_widening_a_phone_page(self):
        css = _compact("printer.css")
        row = css[css.index(".pf-listli{"):]
        row = row[:row.index("}")]
        self.assertIn("min-width:0", row)
        self.assertIn("flex-wrap:wrap", row)


if __name__ == "__main__":
    unittest.main()

"""
The online demo: the recording the public Cloudflare link plays when there's
no server (frontend/demo/, made by tools/online-demo/record.py).
"""

import json
import os
import runpy
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DEMO = os.path.join(ROOT, "frontend", "demo")
RECORDER = runpy.run_path(os.path.join(ROOT, "tools", "online-demo", "record.py"),
                          run_name="recorder")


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
        self.assertFalse([
            e for e in self.rec["events"]
            if e["event"].get("event") in ("failed", "printer_problem")
        ])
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
        bench = {
            s["id"]: s for s in json.loads(text[text.index("{"):text.rindex("}") + 1])["spools"]
        }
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
        self.assertEqual(key("/api/x", {"demo": 1, "printer": "a", "since": 4, "b": 2}),
                         "/api/x?b=2&printer=a")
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
        self.assertIn(
            "elseif(!read(seenKey)&&!tourOn()&&!newURLSearchParams(location.search).has('demo'))open();",
            _compact("launchpad.js"))

    def test_the_visitor_runs_the_demo(self):
        # The bar and the drawn camera load only in the online demo, and nothing of either is in the app's own page.
        page = _compact("index.html")
        demo = _compact("app-demo.js")
        for part in ("demo-controls.js", "demo-controls.css", "demo-camera.js", "demo-slicer.js",
                     "demo-screen.js", "demo-screen.css", "demo-guide.js", "demo-guide.css"):
            self.assertNotIn(part, page)
            self.assertIn(part, demo)
        bar = _compact("demo-controls.js")
        for kind in RECORDER["TROUBLE"]:
            self.assertIn(kind + ":{", bar)

    def test_the_first_card_has_the_film_and_one_way_in(self):
        demo = _compact("app-demo.js")
        for piece in ("data-film></div>", "data-dw-run", "data-dw-tour"):
            self.assertIn(piece, demo)

    def test_every_page_of_the_printers_screen_has_its_picture(self):
        folder = os.path.join(DEMO, "screen")
        looks = [n for n in sorted(os.listdir(folder)) if n.endswith(".json")]
        self.assertEqual(len(looks), 10)
        for name in looks:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                look = json.load(f)
            for n in range((len(look["pages"]) - 1) // look["sheet"] + 1):
                self.assertTrue(
                    os.path.isfile(os.path.join(folder, "%s-%d.webp" % (look["look"], n))), name)
            for start in ("printing", "ready", "trouble"):
                self.assertIn(start, look["starts"], name)
            for page in look["pages"]:
                for hit in page["hits"]:
                    to = hit[5][0] if len(hit) > 5 and isinstance(hit[5], list) else 0
                    self.assertLess(to, len(look["pages"]), name)

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_the_demo_slicer_cuts_a_cube(self):
        # A 10 mm cube, solid: the plastic drawn must come close to the cube's own volume, and the file must say what it is.
        script = """
        const fs = require('fs'), msgs = [];
        global.self = { postMessage: m => msgs.push(m) };
        (0, eval)(fs.readFileSync(process.argv[1], 'utf8'));
        const c = [[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]].map(v => [100 + v[0] * 10, 100 + v[1] * 10, v[2] * 10]);
        const f = [[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]];
        const opts = { layer: 0.2, first: 0.2, walls: 2, density: 1, top: 4, bottom: 3, width: 0.42,
          speed: { first: 50, outer: 200, inner: 250, sparse: 280, solid: 200, top: 150 } };
        self.onmessage({ data: { objects: [{ name: 'cube', tool: 1, positions: new Float32Array(f.flat().flatMap(i => c[i])) }], opts,
          heads: [0, 1, 2, 3].map(() => ({ hex: '#ff0000', material: 'PLA' })), changes: [], tower: { on: false } } });
        const m = msgs[msgs.length - 1];
        if (m.error) throw new Error(m.error);
        console.log(JSON.stringify({ layers: m.done.stats.layers, grams: m.done.stats.grams, head: m.done.gcode.slice(0, 600), t1: /^T1$/m.test(m.done.gcode) }));
        """
        run = subprocess.run(
            ["node", "-e", script,
             os.path.join(ROOT, "frontend", "demo-slicer-worker.js")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        out = json.loads(run.stdout)
        self.assertEqual(out["layers"], 50)
        self.assertAlmostEqual(out["grams"][1], 1.24, delta=0.2)
        self.assertEqual(out["grams"][0], 0)
        self.assertIn("Not for printing", out["head"])
        self.assertTrue(out["t1"])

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

"""
The layer slider on the 3D twin (frontend/twin-layers.js): what it says and where it sits for a print being laid, a layer the person looks at
instead of following the printer, a print that has not started, and nothing to slide through. The words are facts the twin holds (the layers laid
so far, the file's layer count, a layer's height), so the table below runs the real file in Node. The markup, the load order and the twin's three
calls are read as text so a rename fails here and not in front of a person.
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(ROOT / "tests"))
from frontend_parts import read_frontend  # noqa: E402  (a split file comes back whole)

RUNNER = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { window: {}, console, Math };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + '\n;this.T = TwinLayers;', ctx);
const T = ctx.T, out = {};
const h = n => Math.round(n * 20) / 100;           // 0.2 mm layers: layer n tops out at n * 0.2
out.following = T.read({ count: 240, live: 72, view: null }, h);
out.viewing = T.read({ count: 240, live: 72, view: 30 }, h);
out.viewingTheLaidLayer = T.read({ count: 240, live: 72, view: 72 }, h);
out.viewingFinished = T.read({ count: 240, live: 240, view: 100 }, h);
out.notStarted = T.read({ count: 240, live: 0, view: null }, h);
out.notStartedViewing = T.read({ count: 240, live: 0, view: 12 }, h);
out.noHeights = T.read({ count: 240, live: 72, view: null }, null);
out.badHeight = T.read({ count: 240, live: 72, view: null }, () => NaN);
out.clamped = [T.read({ count: 50, live: 900, view: null }, h), T.read({ count: 50, live: -4, view: null }, h), T.read({ count: 50, live: 10, view: 900 }, h), T.read({ count: 50, live: 10, view: -3 }, h)];
out.nothing = [T.read(null, h), T.read(undefined, h), T.read({ count: 1, live: 1, view: null }, h), T.read({ count: 0 }, h), T.read({}, h), T.read('x', h)];
out.viewFor = [
  T.viewFor(30, { count: 240, live: 72 }), T.viewFor(71, { count: 240, live: 72 }), T.viewFor(72, { count: 240, live: 72 }), T.viewFor(240, { count: 240, live: 72 }),
  T.viewFor('55', { count: 240, live: 72 }), T.viewFor(0, { count: 240, live: 72 }), T.viewFor(-5, { count: 240, live: 72 }), T.viewFor(999, { count: 240, live: 0 }),
  T.viewFor(5, { count: 240, live: 0 }), T.viewFor('x', { count: 240, live: 72 }), T.viewFor(5, null), T.viewFor(240, { count: 240, live: 240 }),
];
const BANDS = { kind: 'by_height', bands: [{ from: 1, to: 12, tools: ['T0'] }, { from: 13, to: 30, tools: ['T2'] }, { from: 31, to: 60, tools: ['T0'] }] };
out.colour = [T.read({ count: 60, live: 60, view: 5 }, h, BANDS).text, T.read({ count: 60, live: 60, view: 13 }, h, BANDS).text,
  T.read({ count: 60, live: 60, view: 40 }, h, BANDS).text, T.read({ count: 60, live: 60, view: 1 }, h, BANDS).text];
out.noColour = [T.read({ count: 60, live: 60, view: 5 }, h, { kind: 'one', bands: [{ from: 1, to: 60, tools: ['T0'] }] }).text,
  T.read({ count: 60, live: 60, view: 5 }, h, { kind: 'mixed', bands: BANDS.bands }).text, T.read({ count: 60, live: 60, view: 5 }, h, null).text,
  T.read({ count: 60, live: 60, view: 5 }, h, { kind: 'by_height', bands: [{ from: 1, to: 60, tools: ['T0'] }] }).text];
out.marks = [T.marks(BANDS, 60), T.marks(null, 60), T.marks({ kind: 'one', bands: BANDS.bands }, 60), T.marks(BANDS, 1), T.marks(BANDS, 20)];
process.stdout.write(JSON.stringify(out));
"""


def _read(name):
    return (FRONTEND / name).read_text(encoding="utf-8")


@unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
class WhatTheSliderSays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", "-e", RUNNER,
                               str(FRONTEND / "twin-layers.js")],
                              capture_output=True,
                              text=True,
                              timeout=60,
                              check=True)
        cls.out = json.loads(done.stdout)

    def test_a_file_whose_colours_change_with_height_says_the_colour_and_where_it_changes(self):
        got = self.out["colour"]
        self.assertEqual(got[0], "Layer 5 of 60, 1.00 mm. Printing with T0.")
        self.assertEqual(got[1], "Layer 13 of 60, 2.60 mm. The colour changes here, to T2.")
        self.assertEqual(got[2], "Layer 40 of 60, 8.00 mm. Printing with T0.")
        self.assertEqual(got[3], "Layer 1 of 60, 0.20 mm. Printing with T0.")

    def test_a_file_with_no_colour_bands_to_speak_of_says_nothing_about_colour(self):
        for text in self.out["noColour"]:
            self.assertEqual(text, "Layer 5 of 60, 1.00 mm.")

    def test_a_mark_stands_at_the_first_layer_of_each_band_after_the_first(self):
        marks = self.out["marks"]
        self.assertEqual([round(m, 4) for m in marks[0]], [round(12 / 59, 4), round(30 / 59, 4)])
        self.assertEqual(marks[1:4], [[], [], []])
        self.assertEqual([round(m, 4) for m in marks[4]], [round(12 / 19, 4)])

    def test_the_twin_hands_the_files_colour_bands_to_the_slider(self):
        twin = read_frontend("twin3d.js")
        self.assertIn("bands: data.colour || null", twin)
        self.assertIn("layerColours() { return print ? print.bands : null; }", twin)
        slider = _read("twin-layers.js")
        self.assertIn("model.layerColours()", slider)
        self.assertIn("pointer-events: none", _read("twin-layers.css"))

    def test_following_the_printer_says_the_layer_and_its_height(self):
        v = self.out["following"]
        self.assertEqual((v["max"], v["value"], v["viewing"], v["live"]), (240, 72, False, 72))
        self.assertEqual(v["text"], "Layer 72 of 240, 14.40 mm.")

    def test_an_earlier_layer_says_where_the_printer_is(self):
        v = self.out["viewing"]
        self.assertEqual((v["value"], v["viewing"]), (30, True))
        self.assertEqual(v["text"], "Layer 30 of 240, 6.00 mm. The printer is at layer 72.")

    def test_looking_at_the_layer_being_laid_is_not_called_earlier(self):
        self.assertEqual(self.out["viewingTheLaidLayer"]["text"], "Layer 72 of 240, 14.40 mm.")

    def test_a_finished_print_can_still_be_looked_into(self):
        self.assertEqual(self.out["viewingFinished"]["text"], "Layer 100 of 240, 20.00 mm.")

    def test_before_the_first_layer_it_says_so_and_never_a_layer_zero(self):
        v = self.out["notStarted"]
        self.assertEqual(v["text"], "No layer is down yet. The print has 240.")
        self.assertEqual(v["value"], 1)
        self.assertEqual(self.out["notStartedViewing"]["text"],
                         "Layer 12 of 240, 2.40 mm. The printer has not started it yet.")

    def test_a_height_that_is_unknown_is_left_out_not_invented(self):
        for key in ("noHeights", "badHeight"):
            self.assertEqual(self.out[key]["text"], "Layer 72 of 240.", key)
            self.assertNotIn("mm", self.out[key]["text"])

    def test_numbers_outside_the_file_are_pulled_back_inside_it(self):
        past, negative, view_past, view_negative = self.out["clamped"]
        self.assertEqual((past["live"], past["text"]), (50, "Layer 50 of 50, 10.00 mm."))
        self.assertEqual((negative["live"], negative["value"]), (0, 1))
        self.assertEqual(view_past["value"], 50)
        self.assertEqual(view_negative["value"], 1)

    def test_nothing_to_slide_through_shows_no_slider(self):
        self.assertEqual(self.out["nothing"], [None] * 6)

    def test_a_position_at_or_past_the_printer_follows_the_printer(self):
        a, b, c, d, e, f, g, h, i, j, k, l = self.out["viewFor"]
        self.assertEqual(a, 30)
        self.assertEqual(b, 71)
        self.assertIsNone(c)
        self.assertIsNone(d)
        self.assertEqual(e, 55)
        self.assertEqual(f, 1)
        self.assertEqual(g, 1)
        # nothing laid yet: any layer can be looked at, clamped to the file
        self.assertEqual(h, 240)
        self.assertEqual(i, 5)
        self.assertIsNone(j)
        self.assertIsNone(k)
        self.assertIsNone(l)


class TheSliderIsWiredIn(unittest.TestCase):
    def test_script_and_style_load_after_the_touch_files(self):
        html = _read("index.html")
        scripts = re.findall(r'<script src="([^"]+)"', html)
        self.assertIn("twin-layers.js", scripts)
        self.assertLess(scripts.index("twin-touch.js"), scripts.index("twin-layers.js"))
        self.assertLess(scripts.index("twin-layers.js"), scripts.index("workshop-part1.js"))
        styles = re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
        self.assertLess(styles.index("twin-touch.css"), styles.index("twin-layers.css"))
        self.assertLess(styles.index("twin-layers.css"), styles.index("glass.css"))

    def test_the_markup_is_a_labelled_group_with_a_named_slider(self):
        html = _read("index.html")
        group = re.search(r'<div class="twin-layers" id="twin-layers"([^>]*)>(.*?)</div>', html,
                          re.S)
        self.assertIsNotNone(group)
        self.assertIn('role="group"', group.group(1))
        self.assertIn('aria-label="Look at a layer"', group.group(1))
        self.assertIn("hidden", group.group(1))
        inner = group.group(2)
        self.assertRegex(inner, r'<input type="range" id="tl-range"[^>]*aria-label="Layer"')
        self.assertIn('id="tl-live"', inner)
        self.assertRegex(inner, r'id="tl-say"')

    def test_the_strip_sits_inside_the_twin_card_after_the_quiet_line(self):
        html = _read("index.html")
        self.assertLess(html.index('id="twin-sync"'), html.index('id="twin-layers"'))
        self.assertLess(html.index('id="twin-host"'), html.index('id="twin-layers"'))

    def test_the_twin_offers_the_three_calls_the_slider_uses(self):
        source = read_frontend("twin3d.js")
        for name in ("setLayerView", "layerInfo", "layerHeight"):
            self.assertRegex(source, r"\b" + name + r"\(", name)
            self.assertIn("model." + name, _read("twin-layers.js"))

    def test_the_page_hands_the_twin_to_the_slider_and_clears_it(self):
        source = _read("workshop-part2.js")
        self.assertIn("TwinLayers.update(twin.model)", source)
        self.assertIn("TwinLayers.update(null)", source)

    def test_the_slider_never_swallows_a_key_press(self):
        # Halt's H H is a shortcut on the page's document: a slider that stopped key presses would silence it while focused.
        source = _read("twin-layers.js")
        self.assertNotRegex(source, r"['\"]keydown['\"]")
        self.assertNotRegex(source, r"['\"]keyup['\"]")

    def test_the_slider_changes_only_the_picture(self):
        source = _read("twin-layers.js")
        self.assertNotRegex(source, r"postJSON|fetch\(|api\(")
        self.assertNotRegex(source, r"\bon[a-z]+\s*=")
        self.assertNotIn("innerHTML", source)

    def test_the_bar_is_hidden_while_a_sheet_or_the_opening_scene_holds_the_twin(self):
        css = _read("cockpit.css")
        self.assertEqual(len(re.findall(r"#twin-layers", css)), 2)

    def test_the_look_has_the_three_accessibility_fallbacks_and_the_other_looks(self):
        css = _read("twin-layers.css")
        for fragment in ("prefers-reduced-transparency", "prefers-contrast", "data-ui"):
            self.assertIn(fragment, css, fragment)
        self.assertNotRegex(css, r"outline:\s*(none|0)\b")


if __name__ == "__main__":
    unittest.main()

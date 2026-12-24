"""The colour checker in the app once it is on: the card's plain-words block, the printer's report beside it, the
spool card's line and the button that fills the spool form. The server half is exact arithmetic on hand-made readings;
the page half is read as text and, where Node is installed, run."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import color_check  # noqa: E402


def _read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def _sensor(head, hex_colour):
    return {
        "toolhead": head, "status": "reading" if hex_colour else "no_reading",
        "detected_hex": hex_colour
    }


class TestBesidePrinterReport(unittest.TestCase):
    HEADS = {"T0": {"filament_color_hex": "#f26a1b", "filament_color_name": "Snapmaker Orange"},
             "T1": {"filament_color_hex": "#1a1a1a", "filament_color_name": "Black"},
             "T2": {"filament_color_hex": "#ffffff"},
             "T3": {"filament_color_hex": "not a colour", "filament_color_name": "Odd"}}

    def test_the_same_colour_is_a_match_and_carries_the_printers_name(self):
        out = color_check._beside_printer_report([_sensor("T0", "#f2701c")], self.HEADS)[0]
        self.assertEqual(out["versus_printer"], "match")
        self.assertEqual(out["printer_hex"], "#f26a1b")
        self.assertEqual(out["printer_name"], "Snapmaker Orange")

    def test_a_far_colour_is_a_mismatch(self):
        out = color_check._beside_printer_report([_sensor("T1", "#f2f2f0")], self.HEADS)[0]
        self.assertEqual(out["versus_printer"], "mismatch")

    def test_the_verdict_uses_the_one_set_of_tolerances(self):
        # 60 per channel: past MATCH, under WARN?
        near = "#" + "".join("{:02x}".format(min(255, 0x1a + 60)) for _ in range(3))
        reading = color_check.compare_reading("#1a1a1a", near)
        expected = reading["verdict"]
        self.assertGreater(reading["distance"], color_check.colour_prefs.reading_tolerances()[0])
        out = color_check._beside_printer_report([_sensor("T1", near)], self.HEADS)[0]
        self.assertEqual(out["versus_printer"], expected)

    def test_no_reading_or_no_printer_colour_gives_no_verdict(self):
        no_reading = color_check._beside_printer_report([_sensor("T0", None)], self.HEADS)[0]
        self.assertIsNone(no_reading["versus_printer"])
        # still told what the printer says
        self.assertEqual(no_reading["printer_hex"], "#f26a1b")
        bad_hex = color_check._beside_printer_report([_sensor("T3", "#112233")], self.HEADS)[0]
        self.assertIsNone(bad_hex["printer_hex"])
        self.assertIsNone(bad_hex["printer_name"],
                          "a name is not offered for a colour the printer did not give")
        self.assertIsNone(bad_hex["versus_printer"])
        absent = color_check._beside_printer_report([_sensor("T9", "#112233")], self.HEADS)[0]
        self.assertIsNone(absent["printer_hex"])

    def test_it_does_not_change_what_it_was_given(self):
        sensors = [_sensor("T0", "#f2701c")]
        before = json.dumps(sensors, sort_keys=True)
        color_check._beside_printer_report(sensors, self.HEADS)
        self.assertEqual(json.dumps(sensors, sort_keys=True), before)

    def test_an_unreadable_printer_state_is_not_a_crash(self):
        out = color_check._beside_printer_report([_sensor("T0", "#f2701c")], {})
        self.assertIsNone(out[0]["versus_printer"])


class TestCardSource(unittest.TestCase):
    def test_the_spool_card_reads_the_checker_only_for_a_spool_and_only_with_the_module_on(self):
        text = _read("frontend/workshop-part2.js")
        self.assertIn("get colour() { return twin.colour; }", text)
        self.assertIn("id.startsWith('spool:') && !modGate.off.has('color_check')", text)
        self.assertIn("/api/colorcheck", text)
        self.assertIn("colour: null, colourAt: 0", _read("frontend/workshop-part1.js"))

    def test_the_spool_card_line_needs_a_fresh_reading(self):
        text = _read("frontend/twin-touch.js")
        self.assertIn("s.status === 'reading' && s.detected_hex", text)
        self.assertIn("['Colour checker', checkerWords(seen)]", text)

    def test_the_use_button_sends_nothing_to_the_printer(self):
        text = _read("frontend/app-modules.js")
        start = text.index("function useMeasuredColour(")
        body = text[start:text.index("\n}\n", start)]
        for forbidden in ("postJSON", "fetch(", "api("):
            self.assertNotIn(forbidden, body)
        self.assertIn("spool-color-hex", body)

    def test_the_job_check_names_the_detected_colour_in_words_not_only_a_swatch(self):
        text = _read("frontend/app-modules.js")
        self.assertIn(
            "{ who: 'The checker sees', hex: check.detected_hex, given: check.detected_name }",
            text)
        self.assertIn("detected_name: check.detected_name", text)

    def test_the_card_does_not_promise_a_setup_time_nobody_measured(self):
        self.assertNotIn("ten minutes", _read("frontend/app-modules.js"))

    def test_the_dock_rings_card_says_they_are_not_built_and_points_to_the_wled_bridge(self):
        page = _read("frontend/index.html")
        start = page.index("<h2>Dock status rings</h2>")
        card = page[start:page.index("</section>", start)]
        self.assertIn("The rings are not built yet.", card)
        # .keep: the line is a fact, so "I know my way around" cannot hide it
        self.assertIn('class="field-hint keep"', card)
        self.assertIn('data-find-card="WLED bridge"', card)
        # the card the button opens exists under that title
        self.assertIn("<h2>WLED bridge</h2>", page)
        self.assertNotIn("onclick", card)
        scripts = _read("frontend/app-modules.js")
        self.assertIn("window.Finder.go(jump.dataset.findCard)", scripts)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestColourWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = _read("frontend/app-modules.js")
        start = text.index("function colourWords(")
        cls.source = text[start:text.index("\n}\n", start) + 2]

    def words(self, hexes):
        script = self.source + "\nconsole.log(JSON.stringify(%s.map(colourWords)));" % json.dumps(
            hexes)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "words.js")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(script)
            out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_everyday_colours_get_everyday_words(self):
        got = self.words([
            "#000000", "#ffffff", "#808080", "#f26a1b", "#d11f1f", "#1f5fd1", "#2fa84f", "#f2d21b",
            "#6b3f1d"
        ])
        self.assertEqual(
            got, ["black", "white", "grey", "orange", "red", "blue", "green", "yellow", "brown"])

    def test_dark_and_light_are_said(self):
        got = self.words(["#5a1010", "#ffb3b3", "#222222", "#dddddd"])
        self.assertEqual(got, ["dark red", "light red", "dark grey", "light grey"])

    def test_a_value_that_is_not_a_colour_gets_no_words(self):
        self.assertEqual(self.words(["", "#12", "orange", None]), ["", "", "", ""])


if __name__ == "__main__":
    unittest.main()

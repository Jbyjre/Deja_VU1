"""
The Bed mesh card's page pieces, read as source (they run everywhere, with no browser): the markup and the script's place in the page, the twin getting its
model handed over, the plate's centre agreeing with the scene's, every button the card draws being one the script acts on, and nothing inline.
"""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(HERE, "..", "frontend")


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


class TestThePage(unittest.TestCase):
    def test_the_card_has_one_host_and_the_script_loads_after_what_it_uses_and_before_the_sidebar(
            self):
        page = read("index.html")
        self.assertEqual(page.count('id="pp-mesh-care"'), 1)
        order = [
            page.index(f'<script src="{name}"></script>')
            for name in ("workshop-part2.js", "printer-extras.js", "mesh-care.js", "rail.js")
        ]
        self.assertEqual(order, sorted(order))

    def test_the_card_sits_inside_the_bed_mesh_card_so_its_sheet_carries_it(self):
        page = read("index.html")
        card = page[page.index('id="pp-mesh"'):]
        card = card[:card.index("</section>")]
        self.assertIn('id="pp-mesh-care"', card)

    def test_the_bed_mesh_sheet_brings_the_twin_along(self):
        self.assertRegex(read("cockpit.js"),
                         r"mesh:\s*\{[^}]*main:\s*\['pp-mesh'\][^}]*side:\s*\['twin-card'\]")


class TestTheTwin(unittest.TestCase):
    def test_the_workshop_hands_the_twin_model_to_the_card(self):
        text = read("workshop-part2.js")
        self.assertIn("MeshCare.twin(twin.model)", text)
        self.assertIn("MeshCare.twin(null)", text)

    def test_the_plate_centre_used_to_paint_is_the_one_the_scene_uses(self):
        scene = re.search(r"const bc = \[([\d.]+), ([\d.]+)\];", read("twin3d-scene.js"))
        paint = re.search(r"const PLATE_AT = \[([\d.]+), ([\d.]+)\];", read("twin3d-part1.js"))
        self.assertTrue(scene and paint)
        self.assertEqual(scene.groups(), paint.groups())

    def test_the_twin_can_paint_and_unpaint_a_mesh(self):
        text = read("twin3d.js")
        self.assertIn("setBedMesh(m, colour)", text)
        self.assertIn("plateArt(on ? m : null, on ? colour : null)", text)


class TestTheScript(unittest.TestCase):
    def test_every_button_it_draws_is_one_it_acts_on(self):
        script = read("mesh-care.js")
        drawn = set(re.findall(r'data-mcare="([a-z-]+)"', script))
        handled = set(re.findall(r"what === '([a-z-]+)'", script))
        self.assertTrue(drawn)
        self.assertEqual(drawn - handled, set(), "a button is drawn that nothing acts on")

    def test_everything_it_puts_in_a_page_is_escaped_and_nothing_is_inline(self):
        script = read("mesh-care.js")
        self.assertNotRegex(script, r"\son[a-z]+\s*=\s*[\"']")
        self.assertNotIn("eval(", script)
        # A link in the advice only opens when it is a web address over https.
        self.assertIn("/^https:\\/\\//", script)
        self.assertIn('rel="noopener noreferrer"', script)

    def test_a_measure_is_only_ever_sent_with_the_box_ticked(self):
        script = read("mesh-care.js")
        self.assertIn("form.clear && !blocked", script)

    def test_the_old_class_names_are_not_reused(self):
        # printer.css already uses mc-list, mc-label and others for the printer's own buttons.
        self.assertNotRegex(read("mesh-care.js"), r"['\"\s.#]mc-[a-z]")


if __name__ == "__main__":
    unittest.main()

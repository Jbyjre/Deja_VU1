"""
The Head care card's page pieces, read as source (they run everywhere, with no browser): the markup and the script's place in the page, the twin being
handed its model and given a setter, every button the card draws being one the script acts on, and nothing inline.
"""

import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(HERE, "..", "frontend")
sys.path.insert(0, HERE)
from frontend_parts import read_frontend  # noqa: E402  (a split file comes back whole)


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


class TestThePage(unittest.TestCase):
    def test_the_card_has_one_host_inside_a_maintenance_wrapper_and_the_script_loads_in_order(self):
        page = read("index.html")
        self.assertEqual(page.count('id="pp-heads-body"'), 1)
        wrapper = page[:page.index('id="pp-heads"')]
        wrapper = wrapper[wrapper.rindex('<div class="grid-2"'):]
        self.assertIn('data-module-body="maintenance"', wrapper)
        order = [
            page.index(f'<script src="{name}"></script>')
            for name in ("workshop-part2.js", "mesh-care.js", "head-care.js", "cockpit.js",
                         "rail.js")
        ]
        self.assertEqual(order, sorted(order))

    def test_the_sheet_brings_the_twin_along_and_its_button_is_gated_by_the_maintenance_module(
            self):
        cockpit = read("cockpit.js")
        self.assertRegex(cockpit,
                         r"heads:\s*\{[^}]*main:\s*\['pp-heads'\][^}]*side:\s*\['twin-card'\]")
        self.assertIn("['heads', 'Head care', 'maintenance']", cockpit)
        self.assertIn("data-module-body=\"${module || 'printer_control'}\"", cockpit)
        self.assertIn("'pp-heads'", cockpit)

    def test_the_card_is_named_in_the_screens_sections(self):
        self.assertIn("'#pp-heads'", read("app-shell.js"))


class TestTheTwin(unittest.TestCase):
    def test_the_workshop_hands_the_twin_model_to_the_card(self):
        text = read("workshop-part2.js")
        self.assertIn("HeadCare.twin(twin.model)", text)
        self.assertIn("HeadCare.twin(null)", text)

    def test_the_twin_can_mark_and_unmark_a_head_and_counts_the_note_in_the_tag_width(self):
        text = read_frontend("twin3d.js")
        self.assertIn("setHeadCare(m)", text)
        self.assertIn("(l.care ? 3 + l.care.length : 0)", text)
        self.assertIn("'care overdue'", text)
        self.assertIn("'care due soon'", text)

    def test_the_card_marks_only_heads_with_a_job_due_never_one_with_no_record(self):
        script = read("head-care.js")
        self.assertIn("h.care === 'due_soon' || h.care === 'overdue'", script)


class TestTheScript(unittest.TestCase):
    def test_every_button_it_draws_is_one_it_acts_on(self):
        script = read("head-care.js")
        drawn = set(re.findall(r'data-hcare="([a-z-]+)"', script))
        handled = set(re.findall(r"what === '([a-z-]+)'", script))
        self.assertTrue(drawn)
        self.assertEqual(drawn - handled, set(), "a button is drawn that nothing acts on")

    def test_everything_it_puts_in_a_page_is_escaped_and_nothing_is_inline(self):
        script = read("head-care.js")
        self.assertNotRegex(script, r"\son[a-z]+\s*=\s*[\"']")
        self.assertNotIn("eval(", script)
        self.assertIn("/^https:\\/\\//", script)
        self.assertIn('rel="noopener noreferrer"', script)

    def test_a_day_cannot_be_chosen_past_today(self):
        self.assertIn('max="${today()}"', read("head-care.js"))

    def test_the_class_names_do_not_clash_with_the_bed_mesh_or_printer_buttons(self):
        script = read("head-care.js")
        self.assertNotRegex(script, r"['\"\s.#](mc|mcare)-[a-z]")

    def test_the_desk_card_escapes_what_it_draws(self):
        desk = read("desk.js")
        body = desk[
            desk.index("function renderHeads()") : desk.index("/* ---- Worth printing ---- */")
        ]
        for field in ("r.name", "r.head", "r.care"):
            self.assertRegex(body, r"esc\(" + re.escape(field))


if __name__ == "__main__":
    unittest.main()

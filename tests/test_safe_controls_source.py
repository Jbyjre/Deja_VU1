"""
The safe controls' page pieces, read as source (they run everywhere, with no browser): the two hosts in the markup, the script's place in the load order, the
routes it calls existing on the server, the notes drawing through paint() so a redraw never takes the focus from the plate list, a bed command being sent
only from a press, and nothing inline.
"""

import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(HERE, "..", "frontend")
sys.path.insert(0, os.path.join(HERE, "..", "backend"))

import app  # noqa: E402


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


class TestThePage(unittest.TestCase):
    def test_each_note_has_one_host_in_the_card_it_belongs_to(self):
        page = read("index.html")
        self.assertEqual(page.count('id="pp-safe-lock"'), 1)
        self.assertEqual(page.count('id="pp-safe-bed"'), 1)
        move = page[page.index('id="pp-move"'):]
        move = move[:move.index("</section>")]
        self.assertIn('id="pp-safe-lock"', move)
        heaters = page[page.index('id="pp-heaters"'):]
        heaters = heaters[:heaters.index("</section>")]
        self.assertIn('id="pp-safe-bed"', heaters)

    def test_the_script_loads_after_what_it_uses_and_before_the_sidebar(self):
        page = read("index.html")
        names = ("workshop-part2.js", "printer-page.js", "calibrate-care.js", "safe-controls.js",
                 "cockpit.js", "rail.js")
        order = [page.index(f'<script src="{name}"></script>') for name in names]
        self.assertEqual(order, sorted(order))

    def test_the_lock_line_is_a_polite_status_and_hidden_until_it_has_words(self):
        page = read("index.html")
        host = re.search(r'<p[^>]*id="pp-safe-lock"[^>]*>', page).group(0)
        self.assertIn('role="status"', host)
        self.assertIn("hidden", host)


class TestTheScript(unittest.TestCase):
    def test_every_route_it_calls_is_one_the_server_has(self):
        script = read("safe-controls.js")
        gets = set(re.findall(r"api\('(/api/[a-z/-]+)'\)", script))
        posts = set(re.findall(r"(?:postJSON\(api\(|runCommand\(b, )'(/api/[a-z/-]+)'", script))
        self.assertIn("/api/printer/safety", gets)
        self.assertIn("/api/printer/safety/plate", posts)
        self.assertIn("/api/printer/control/bed-temperature", posts)
        self.assertIn("/api/printer/safety", app._DATA_ROUTES)
        self.assertIn("/api/printer/control/bed-temperature", app._CONTROL_ACTIONS)

    def test_nothing_is_sent_to_the_printer_except_from_a_press(self):
        script = read("safe-controls.js")
        self.assertEqual(script.count("runCommand("), 1)
        press = script.index("bed.addEventListener('click'")
        self.assertLess(press, script.index("runCommand("))
        self.assertEqual(script.count("/api/printer/control/"), 1)

    def test_the_notes_draw_through_paint_so_a_redraw_keeps_the_focus(self):
        script = read("safe-controls.js")
        self.assertIn("paint(host,", script)
        self.assertNotIn(".innerHTML", script)

    def test_everything_it_puts_in_a_page_is_escaped_and_nothing_is_inline(self):
        script = read("safe-controls.js")
        self.assertNotRegex(script, r"\son[a-z]+\s*=\s*[\"']")
        self.assertNotIn("eval(", script)
        # The source link only opens over https and never lets the page see where it came from.
        self.assertIn("/^https:\\/\\//", script)
        self.assertIn('rel="noopener noreferrer"', script)
        for field in ("adviceTitle(a)", "adviceText(a)", "a.source.title", "a.source.read",
                      "a.plates[p]"):
            self.assertRegex(script, r"esc\([^)]*" + re.escape(field), field)

    def test_a_source_line_stays_for_people_who_hid_the_hints(self):
        # A figure without its source is worse than no figure: ".keep" stops "I know my way around" from hiding it.
        self.assertRegex(read("safe-controls.js"), r'class="field-hint keep psb-source"')

    def test_the_old_confirm_for_a_macro_during_a_print_is_gone(self):
        page_js = read("printer-page.js")
        self.assertNotIn("while the printer is printing?", page_js)
        self.assertIn("wait until the print ends", page_js)


class TestTheStyles(unittest.TestCase):
    def test_the_notes_use_tokens_and_no_raw_colours(self):
        css = read("printer.css")
        block = css[css.index(".pp-safe-lock"):]
        block = block[:block.index("@media (max-width: 720px)")]
        self.assertNotRegex(block, r"#[0-9a-fA-F]{3,6}\b")
        self.assertNotRegex(block, r"rgba?\(")


if __name__ == "__main__":
    unittest.main()

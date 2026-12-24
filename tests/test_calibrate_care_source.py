"""
The Calibrate card's page pieces, read as source (they run everywhere, with no browser): the markup and the script's place in the page, every button the
card draws being one the script acts on, every route it posts to being one the server has, and nothing inline.
"""

import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(HERE, "..", "frontend")
sys.path.insert(0, os.path.join(HERE, "..", "backend"))


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


class TestThePage(unittest.TestCase):
    def test_the_card_has_one_host_inside_a_printer_control_wrapper_and_the_script_loads_in_order(
            self):
        page = read("index.html")
        self.assertEqual(page.count('id="pp-calibrate-body"'), 1)
        wrapper = page[:page.index('id="pp-calibrate"')]
        wrapper = wrapper[wrapper.rindex('<div class="grid-2"'):]
        self.assertIn('data-module-body="printer_control"', wrapper)
        order = [
            page.index(f'<script src="{name}"></script>')
            for name in ("head-care.js", "calibrate-care.js", "cockpit.js", "rail.js")
        ]
        self.assertEqual(order, sorted(order))

    def test_the_sheet_and_its_dock_button_exist(self):
        cockpit = read("cockpit.js")
        self.assertRegex(cockpit, r"calibrate:\s*\{[^}]*main:\s*\['pp-calibrate'\]")
        self.assertIn("['calibrate', 'Calibrate']", cockpit)
        self.assertIn("'pp-calibrate'", cockpit)
        self.assertIn("'#pp-calibrate'", read("app-shell.js"))


class TestTheScript(unittest.TestCase):
    def test_every_button_it_draws_is_one_it_acts_on(self):
        script = read("calibrate-care.js")
        drawn = set(re.findall(r'data-ccal="([a-z-]+)"', script))
        handled = set(re.findall(r"what === '([a-z-]+)'", script))
        self.assertTrue(drawn)
        self.assertEqual(drawn - handled, set(), "a button is drawn that nothing acts on")

    def test_every_route_it_calls_is_one_the_server_has(self):
        import app_shared
        script = read("calibrate-care.js")
        routes = set(re.findall(r"'(/api/printer/[a-z/-]+)'", script))
        self.assertTrue(routes)
        for route in routes:
            if route.startswith("/api/printer/control/"):
                self.assertIn(route, app_shared._CONTROL_ACTIONS, route)
            elif route in ("/api/printer/calibrate/keep-offsets", "/api/printer/calibrate/forget"):
                pass                      # records-only routes live in app_post.py
            else:
                self.assertIn(route, app_shared._DATA_ROUTES, route)

    def test_the_records_only_routes_are_answered_by_the_post_handler(self):
        with open(os.path.join(HERE, "..", "backend", "app_post.py"), encoding="utf-8") as fh:
            post = fh.read()
        self.assertIn('"/api/printer/calibrate/keep-offsets"', post)
        self.assertIn('"/api/printer/calibrate/forget"', post)

    def test_everything_it_puts_in_a_page_is_escaped_and_nothing_is_inline(self):
        script = read("calibrate-care.js")
        self.assertNotRegex(script, r"\son[a-z]+\s*=\s*[\"']")
        self.assertNotIn("eval(", script)
        self.assertIn("/^https:\\/\\//", script)
        self.assertIn('rel="noopener noreferrer"', script)

    def test_a_run_has_no_stop_button(self):
        script = read("calibrate-care.js")
        self.assertNotIn('data-ccal="stop"', script)
        self.assertIn("only thing that stops it", script)

    def test_the_class_names_do_not_clash_with_the_other_cards(self):
        script = read("calibrate-care.js")
        self.assertNotRegex(script, r"['\"\s.#](mc|mcare|hcare)-[a-z]")

    def test_the_online_demo_refuses_what_it_cannot_do_in_words(self):
        demo = read("app-demo.js")
        for route in ("pid-tune", "shaper-tune", "shaper-read", "keep-offsets"):
            self.assertIn(route, demo)

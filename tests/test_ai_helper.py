"""The helper with its own name: Vu drafts a plugin of Confirm Print checks from the owner's words, checked by the plugin
rules and installed only by the owner's press (it starts off); Esc stops a running answer; the panel carries the name."""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import ai_assistant  # noqa: E402
import assistant_create  # noqa: E402
import modules  # noqa: E402
import plugins  # noqa: E402
from ai_assistant_part1 import Refused  # noqa: E402
from frontend_parts import read_frontend  # noqa: E402

DRAFT = {
    "id": "petg-smooth", "name": "PETG plate check", "version": "1.0",
    "description": "Warns about PETG on a smooth plate", "checks": [{
        "when": {"material": "PETG", "bed_type_contains": "smooth"}, "level": "warn",
        "say": "PETG can stick too hard to a smooth PEI plate: use glue as a release layer."
    }]
}


class PluginDrafts(unittest.TestCase):
    def setUp(self):
        plugins.reset()
        modules.reset_state()

    def tearDown(self):
        plugins.reset()
        modules.reset_state()

    def test_the_tool_is_a_proposal_that_needs_no_printer(self):
        self.assertEqual(ai_assistant.TOOLS["plugin_draft"]["level"], "proposal")
        self.assertIn("plugin_draft", ai_assistant._OFFLINE)

    def test_a_draft_is_checked_by_the_plugin_rules_and_installs_nothing(self):
        got = assistant_create.plugin_draft(dict(DRAFT), "You asked for a PETG reminder.")
        self.assertEqual(got["proposal"], "plugin")
        self.assertEqual(got["plugin"]["checks"][0]["when"],
                         {"material": ["PETG"], "bed_type_contains": "smooth"})
        self.assertEqual(got["plugin"]["permissions"], [])
        self.assertNotIn("petg-smooth", [p["id"] for p in plugins.listing()["plugins"]])

    def test_panes_actions_bad_ids_empty_checks_and_built_in_ids_are_refused_in_words(self):
        with self.assertRaisesRegex(Refused, "checks only"):
            assistant_create.plugin_draft(dict(DRAFT, actions=[{"name": "Home", "gcode": ["G28"]}]))
        with self.assertRaisesRegex(Refused, "checks only"):
            assistant_create.plugin_draft(dict(DRAFT, pane={"title": "x", "script": "pane.js"}))
        with self.assertRaisesRegex(ValueError, "lower-case letters"):
            assistant_create.plugin_draft(dict(DRAFT, id="X"))
        with self.assertRaisesRegex(ValueError, "at least one check"):
            assistant_create.plugin_draft(dict(DRAFT, checks=[]))
        with self.assertRaisesRegex(ValueError, "built-in plugin"):
            assistant_create.plugin_draft(dict(DRAFT, id="cost-calculator"))
        with self.assertRaisesRegex(ValueError, "using only"):
            assistant_create.plugin_draft(
                dict(DRAFT, checks=[{"when": {"nozzle_over": 1}, "say": "no"}]))

    def test_the_owners_press_installs_it_off_on_the_practice_printer(self):
        draft = assistant_create.plugin_draft(dict(DRAFT))["plugin"]
        plugins.install({"plugin.json": json.dumps(draft, indent=2)})
        row = next(p for p in plugins.listing()["plugins"] if p["id"] == "petg-smooth")
        self.assertFalse(row["on"])
        self.assertEqual(row["source"], "Your own")

    def test_the_chat_keeps_the_draft_for_the_card(self):
        src = open(os.path.join(ROOT, "backend", "ai_assistant_part3.py"), encoding="utf-8").read()
        self.assertIn('"plugin": result.get("plugin")', src)
        self.assertIn("You are Vu, the helper built into Deja Vu1", src)


class ThePage(unittest.TestCase):
    def test_the_card_has_one_button_that_installs_through_the_plugins_route(self):
        part1, part2, main = (
            read_frontend("assistant-part1.js"),
            read_frontend("assistant-part2.js"),
            read_frontend("assistant.js"),
        )
        self.assertIn("if (p.kind === 'plugin') return pluginHTML(m);", part1)
        self.assertIn("data-plugin-add=", part1)
        self.assertIn("Nothing is installed until you press this", part1)
        self.assertIn("postJSON('/api/plugins', { action: 'install', files: { 'plugin.json':",
                      part2)
        self.assertIn("[data-plugin-add]", main)
        self.assertIn("addPlugin(+t.dataset.pluginAdd)", main)

    def test_esc_stops_a_running_answer_before_it_closes_the_panel(self):
        part2 = read_frontend("assistant-part2.js")
        esc = part2.index("Esc stops a turn that is still working")
        self.assertLess(part2.index("stop.click()", esc), part2.index("toggle(false)", esc))

    def test_the_panel_carries_the_helpers_name(self):
        self.assertIn("Vu, your helper", read_frontend("assistant-part2.js"))
        self.assertIn("chat: 'Vu, your helper'", read_frontend("assistant-part1.js"))


if __name__ == "__main__":
    unittest.main()

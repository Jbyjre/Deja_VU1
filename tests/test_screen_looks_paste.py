"""Paste what your own AI wrote: the look maker reads it forgivingly, checks every value the way the printer's screen does,
says in plain words what it changed, and keeps nothing until the person presses Keep. No AI is asked anything here: the
answers are written by hand the way an AI tends to write them (code fences, chat words, curly quotes, a comma too many).

    python3 -m unittest tests.test_screen_looks_paste
"""

import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import screen_looks                # noqa: E402
from dvscreen import looks as dv_looks   # noqa: E402
from test_api import APITestCase               # noqa: E402

GOOD = {
    "base": "night", "label": "Harbour", "about": "Blue and calm", "layout": "timer",
    "wall": "dots", "accent": "#3AA0FF", "accent_text": "#001428", "text": "#EAF4FF", "radius": 14,
    "made_with": "ai", "sounds": {"done": [[523, 120], [784, 200]]}
}


def guide_example():
    with open(os.path.join(ROOT, "frontend", "screen-look-ai-guide.md"), encoding="utf-8") as fh:
        return fh.read().split("```json", 1)[1].split("```", 1)[0]


class TempFolder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dv-paste-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        patcher = mock.patch.object(screen_looks, "folder", lambda: self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)


class ReadingForgivingly(TempFolder):
    def ids(self, got):
        return [n["id"] for n in got["notes"]]

    def test_a_clean_look_needs_no_changes_and_no_message_to_the_ai(self):
        got = screen_looks.read_pasted(json.dumps(GOOD))
        self.assertEqual(got["notes"], [])
        self.assertIsNone(got["reply"])
        self.assertEqual(got["look"]["label"], "Harbour")
        self.assertEqual(got["look"]["layout"], "timer")
        self.assertEqual(got["look"]["accent"], "#3AA0FF")
        self.assertEqual(got["look"]["made_with"], "ai")
        self.assertIn("done", got["look"]["sounds"])

    def test_the_example_in_the_guide_reads_without_a_single_note(self):
        got = screen_looks.read_pasted(guide_example())
        self.assertEqual(got["notes"], [], got["notes"])
        self.assertEqual(got["look"]["label"], "Deep sea")

    def test_chat_words_and_a_code_fence_around_the_look_are_set_aside_and_said(self):
        text = "Sure! Here's your look:\n```json\n%s\n```\nTell me if you want it warmer {like a lamp}." % json.dumps(
            GOOD)
        got = screen_looks.read_pasted(text)
        self.assertEqual(self.ids(got), ["words_around"])
        self.assertEqual(got["look"]["label"], "Harbour")
        self.assertIn("words around", got["reply"])

    def test_braces_inside_the_look_s_words_do_not_end_it_early(self):
        got = screen_looks.read_pasted(
            '{"label": "Odd } name", "about": "a {b} c", "accent": "#112233"}')
        self.assertEqual(got["look"]["label"], "Odd } name")
        self.assertEqual(got["look"]["accent"], "#112233")
        self.assertEqual(got["notes"], [])

    def test_curly_quotes_a_trailing_comma_a_comment_and_a_missing_brace_are_mended(self):
        text = (
            '{\n  \u201clabel\u201d: \u201cSoft\u201d,\n  // a calm one\n  "accent": "#3AA0FF",\n}'
        )
        got = screen_looks.read_pasted(text)
        self.assertEqual(self.ids(got), ["mended"])
        self.assertEqual(got["look"]["label"], "Soft")
        got = screen_looks.read_pasted('{"label": "Cut off", "accent": "#3AA0FF"')
        self.assertEqual(self.ids(got), ["mended"])
        self.assertEqual(got["look"]["accent"], "#3AA0FF")

    def test_colours_written_loosely_are_read_the_way_they_were_meant(self):
        got = screen_looks.read_pasted(
            '{"accent": "3aa0ff", "text": "#fff", "muted": "rgb(10, 20, 30)", "ok": "#0f0"}')
        self.assertEqual(got["notes"], [])
        self.assertEqual(got["look"]["accent"], "#3AA0FF")
        self.assertEqual(got["look"]["text"], "#FFFFFF")
        self.assertEqual(got["look"]["muted"], "#0A141E")
        self.assertEqual(got["look"]["ok"], "#00FF00")

    def test_a_colour_that_is_not_a_colour_keeps_the_starting_look_s_and_is_named(self):
        got = screen_looks.read_pasted(
            '{"base": "night", "accent": "banana", "warn": "rgb(300, 0, 0)"}')
        self.assertEqual(self.ids(got), ["colour", "colour"])
        self.assertEqual(got["look"]["accent"], dv_looks.BUILTIN["night"]["accent"])
        self.assertEqual(got["look"]["warn"], dv_looks.BUILTIN["night"]["warn"])
        self.assertIn('"accent"', got["notes"][0]["text"])
        self.assertIn("banana", got["notes"][0]["text"])
        self.assertEqual(got["notes"][0]["args"]["key"], "accent")

    def test_a_choice_the_screen_does_not_have_names_the_choices(self):
        got = screen_looks.read_pasted(
            '{"layout": "carousel", "wall": "plaid", "icons": "huge", "text_size": "tiny", '
            '"motion": "yes", "sound_style": "loud"}')
        self.assertEqual(self.ids(got), ["choice"] * 6)
        base = dv_looks.BUILTIN["enhanced"]
        self.assertEqual(got["look"]["layout"], base["layout"])
        self.assertEqual(got["look"]["icons"], base["icons"])
        self.assertIn("stock", got["notes"][0]["args"]["choices"])
        self.assertIn("timer", got["notes"][0]["args"]["choices"])

    def test_a_starting_look_the_screen_does_not_have_falls_back_to_enhanced(self):
        got = screen_looks.read_pasted('{"base": "sparkle", "label": "X"}')
        self.assertEqual(self.ids(got), ["base"])
        self.assertEqual(got["look"]["base"], "enhanced")

    def test_numbers_out_of_range_or_not_numbers_are_brought_back_and_said(self):
        got = screen_looks.read_pasted('{"radius": 99, "panel_alpha": 3}')
        self.assertEqual(self.ids(got), ["range", "range"])
        self.assertEqual(got["look"]["radius"], 24)
        self.assertEqual(got["look"]["panel_alpha"], 1.0)
        got = screen_looks.read_pasted('{"radius": "round", "panel_alpha": "lots"}')
        self.assertEqual(self.ids(got), ["number", "number"])
        self.assertEqual(got["look"]["radius"], dv_looks.BUILTIN["enhanced"]["radius"])

    def test_a_long_name_and_a_long_line_are_shortened_and_said(self):
        got = screen_looks.read_pasted(json.dumps({"label": "A" * 40, "about": "B" * 90}))
        self.assertEqual(self.ids(got), ["label", "about"])
        self.assertEqual(len(got["look"]["label"]), 24)
        self.assertEqual(len(got["look"]["about"]), 60)

    def test_settings_the_screen_does_not_have_are_left_out_and_named(self):
        got = screen_looks.read_pasted('{"label": "X", "sparkle": true, "font": "Comic", "<b>": 1}')
        self.assertEqual(self.ids(got), ["unknown"])
        self.assertEqual(got["notes"][0]["args"]["count"], 3)
        for name in ("sparkle", "font"):
            self.assertIn(name, got["notes"][0]["text"])
            self.assertNotIn(name, got["look"])
        self.assertNotIn("<b>", got["look"])

    def test_tunes_that_are_not_playable_are_left_out_and_named(self):
        got = screen_looks.read_pasted(
            '{"sounds": {"done": [[880, 120]], "tap": [[1, 1]], "nope": [[880, 120]]}}')
        self.assertEqual(self.ids(got), ["tunes"])
        self.assertEqual(list(got["look"]["sounds"]), ["done"])
        self.assertIn("nope", got["notes"][0]["args"]["names"])
        got = screen_looks.read_pasted('{"sounds": "a nice one"}')
        self.assertEqual(self.ids(got), ["tunes_shape"])
        self.assertNotIn("sounds", got["look"])

    def test_a_reply_for_the_ai_lists_every_change_in_the_words_the_person_sees(self):
        got = screen_looks.read_pasted('{"accent": "banana", "radius": 99, "sparkle": 1}')
        self.assertEqual(len(got["notes"]), 3)
        for note in got["notes"]:
            self.assertIn(note["text"], got["reply"])
        self.assertIn("one JSON", got["reply"])

    def test_the_look_comes_back_ready_to_draw_with_contrast_advice(self):
        got = screen_looks.read_pasted(
            '{"text": "#222222", "wall_top": "#202020", "wall_bottom": "#202020", "panel": '
            '"#202020"}'
        )
        self.assertTrue(any(a["id"] == "text-panel" for a in got["advice"]))
        png = screen_looks.preview(got["look"], "home-printing")
        self.assertTrue(png.startswith(b"\x89PNG"))

    def test_every_key_in_what_comes_back_is_one_the_screen_accepts(self):
        got = screen_looks.read_pasted(json.dumps(dict(GOOD, sparkle=1, wall="plaid")))
        self.assertEqual(dv_looks.clean(got["look"], "x")["layout"], got["look"]["layout"])
        self.assertTrue(set(dv_looks.COLOUR_KEYS) <= set(got["look"]))

    def test_a_file_keeps_its_own_mark_and_a_paste_is_marked_as_made_with_an_ai(self):
        text = json.dumps({"label": "Friend's", "made_with": "maker"})
        self.assertEqual(screen_looks.read_pasted(text, "paste")["look"]["made_with"], "ai")
        self.assertEqual(screen_looks.read_pasted(text, "file")["look"]["made_with"], "maker")
        self.assertEqual(
            screen_looks.read_pasted('{"label": "Plain"}', "file")["look"]["made_with"], "maker")

    def test_nothing_is_kept_until_the_person_keeps_it(self):
        screen_looks.read_pasted(json.dumps(GOOD))
        self.assertEqual(os.listdir(self.dir), [])
        got = screen_looks.read_pasted(json.dumps(GOOD))
        saved = screen_looks.save(got["look"])
        self.assertEqual(saved["id"], "harbour")
        on_screen = dv_looks.load_custom(self.dir)["custom-harbour"]
        self.assertEqual(on_screen["layout"], "timer")
        self.assertEqual(on_screen["made_with"], "ai")
        self.assertEqual(on_screen["accent"], "#3AA0FF")

    def test_hostile_text_is_never_run_or_kept_as_it_came(self):
        got = screen_looks.read_pasted(
            '{"label": "<script>alert(1)</script>", "about": "x\\n\\ty", "__proto__": {"a": 1}}')
        self.assertLessEqual(len(got["look"]["label"]), 24)
        self.assertEqual(got["look"]["about"], "x y")
        self.assertNotIn("__proto__", got["look"])
        self.assertEqual(self.ids(got), ["label", "unknown"])


class Refusals(TempFolder):
    def test_each_refusal_is_one_sentence_a_person_can_act_on(self):
        for text, words in ((None, "Paste what your AI wrote"), ("", "Paste what your AI wrote"),
                            ("   \n", "Paste what your AI wrote"), ("I made you a nice look!",
                                                                    "couldn't find a look"),
                            ("{ not json at all", "couldn't read"), ("[1, 2, 3]",
                                                                     "couldn't find a look"),
                            ("{" + "x" * screen_looks.MAX_PASTE + "}", "too long"), (42, "Paste")):
            with self.assertRaises(ValueError) as caught:
                screen_looks.read_pasted(text)
            self.assertIn(words, str(caught.exception), repr(text)[:40])
            self.assertLess(len(str(caught.exception)), 200)

    def test_a_very_deep_or_very_wide_answer_is_not_a_problem(self):
        deep = "[" * 3000 + "]" * 3000
        with self.assertRaises(ValueError):
            screen_looks.read_pasted(deep)
        wide = json.dumps({"k%d" % i: i for i in range(2000)})
        got = screen_looks.read_pasted(wide)
        self.assertEqual([n["id"] for n in got["notes"]], ["unknown"])
        self.assertLessEqual(len(got["notes"][0]["args"]["names"].split(", ")), 6)


class OverHTTP(APITestCase):
    def test_the_route_answers_with_the_look_the_notes_and_the_reply(self):
        status, body = self.post("/api/screen-looks/read",
                                 {"text": 'Here: {"label": "Dusk", "accent": "banana"}'})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["look"]["label"], "Dusk")
        self.assertEqual([n["id"] for n in body["notes"]], ["words_around", "colour"])
        self.assertIn("banana", body["reply"])
        self.assertEqual(body["look"]["made_with"], "ai")

    def test_a_file_keeps_its_mark_and_a_bad_paste_is_a_400_in_words(self):
        status, body = self.post("/api/screen-looks/read",
                                 {"text": '{"label": "F"}', "source": "file"})
        self.assertEqual((status, body["look"]["made_with"]), (200, "maker"))
        status, body = self.post("/api/screen-looks/read", {"text": "no look here"})
        self.assertEqual(status, 400)
        self.assertIn("couldn't find a look", body["error"])
        status, body = self.post("/api/screen-looks/read", {})
        self.assertEqual(status, 400)

    def test_reading_keeps_nothing(self):
        before = [e["id"] for e in screen_looks.mine()]
        self.post("/api/screen-looks/read", {"text": json.dumps(GOOD)})
        self.assertEqual([e["id"] for e in screen_looks.mine()], before)


class ThePage(unittest.TestCase):
    """The look maker's script, read as text: it has no browser here, so the pieces that matter are checked as source."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "frontend", "screen-looks.js"), encoding="utf-8") as fh:
            cls.js = fh.read()
        with open(os.path.join(ROOT, "frontend", "screen-look-ai-guide.md"),
                  encoding="utf-8") as fh:
            cls.guide = fh.read()

    def test_the_buttons_the_guide_names_are_on_the_page_in_those_words(self):
        guide = " ".join(self.guide.split())
        for words in ("Paste what your AI wrote", "Show it", "Copy a message back to my AI"):
            self.assertIn(words, self.js, words)
            self.assertIn(words, guide, words)
        self.assertIn("Copy instructions for my AI", self.js)

    def test_every_layout_the_screen_has_can_be_chosen_in_the_maker(self):
        listed = re.findall(r"\['(\w+)', '[^']+'\]",
                            self.js.split("const LAYOUTS = [", 1)[1].split("];", 1)[0])
        self.assertEqual(sorted(listed), sorted(dv_looks.LAYOUTS))

    def test_every_note_the_server_can_make_has_its_words_on_the_page(self):
        with open(os.path.join(ROOT, "backend", "screen_looks.py"), encoding="utf-8") as fh:
            server = fh.read()
        made = set(re.findall(r'_note\(notes, "(\w+)"', server))
        known = set(re.findall(r"n\.id === '(\w+)'", self.js))
        self.assertEqual(made, known)

    def test_the_page_never_puts_the_pasted_text_into_markup_unescaped(self):
        self.assertIn("${esc(pasted)}", self.js)
        self.assertIn("${esc(noteText(n))}", self.js)
        self.assertNotRegex(self.js, r"\bon(click|input|change)\s*=")

    def test_a_press_on_show_it_reads_through_the_server_and_nothing_is_kept_by_it(self):
        show = self.js.split("async function showText", 1)[1].split("async function open", 1)[0]
        self.assertIn("/api/screen-looks/read", show)
        self.assertNotIn("/api/screen-looks/save", show)

    def test_the_look_card_sends_installs_to_the_printer_screen_place(self):
        # Putting the screen on a printer moved to its own place (screen-setup.js); this card only links there.
        self.assertNotIn("data-slk-install", self.js)
        with open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        self.assertIn('id="slk-setup"', page)
        self.assertIn('href="#/screen"', page.split('id="slk-setup"', 1)[0].rsplit("<a ", 1)[1])


if __name__ == "__main__":
    unittest.main()

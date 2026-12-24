"""
The search box (frontend/finder.js): every "Go to" place names a card that
exists, and titles are matched without the ⓘ help button explain.js adds to
them (that button's "i" once made almost every jump land nowhere).
"""

import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
SOURCE = (FRONTEND / "finder.js").read_text(encoding="utf-8")


def _plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html).replace("&amp;", "&")).strip()


class SearchPlaces(unittest.TestCase):
    def setUp(self):
        block = SOURCE[SOURCE.index("const PLACES = ["):]
        block = block[:block.index("\n  ];")]
        self.places = re.findall(r"\['([^']+)', '([^']+)', '[^']*', '([^']+)'\]", block)
        pages = (FRONTEND / "index.html").read_text(encoding="utf-8") + "".join(
            p.read_text(encoding="utf-8") for p in FRONTEND.glob("*.js"))
        self.pages = pages
        self.titles = {_plain(t) for t in re.findall(r"<h[23][^>]*>(.*?)</h[23]>", pages, re.S)}

    def test_every_place_names_a_card_that_exists(self):
        self.assertGreater(len(self.places), 50)
        for title, _, target in self.places:
            if target.startswith("tab:"):
                self.assertIn(f'data-tab="{target[4:]}"', self.pages, title)
            elif target.startswith("#"):
                self.assertRegex(
                    self.pages, rf'id="{re.escape(target[1:])}"|\.id = \'{re.escape(target[1:])}\'',
                    title)
            else:
                self.assertIn(target, self.titles,
                              f"search place “{title}” points at a title no card has")

    def test_no_place_lands_in_the_hidden_old_slicing_screens(self):
        """Five places pointed at cards in #legacy-slicing, which is never shown, so choosing them showed nothing (15 December 2026)."""
        html = (FRONTEND / "index.html").read_text(encoding="utf-8")
        start = html.index('<div id="legacy-slicing" hidden>')
        end = html.index("\n  </div>", start)
        shown = html[:start] + html[end:] + "".join(
            p.read_text(encoding="utf-8") for p in FRONTEND.glob("*.js"))
        visible = {_plain(t) for t in re.findall(r"<h[23][^>]*>(.*?)</h[23]>", shown, re.S)}
        for title, _, target in self.places:
            if not target.startswith(("tab:", "#")):
                self.assertIn(
                    target, visible,
                    f"search place “{title}” points at a card only the hidden old slicing screens "
                    "have"
                )

    def test_the_slicer_entries_name_blocks_the_slicer_builds(self):
        spots = set(re.findall(r"Slicer\.show\('([a-z]+)'\)", SOURCE))
        self.assertTrue(spots)
        prepare = (FRONTEND / "slicer-prepare.js").read_text(encoding="utf-8")
        for spot in spots - {"engine"}:
            self.assertIn(f'id="sl-blk-{spot}"', prepare, spot)
        self.assertIn("show(spot)", (FRONTEND / "slicer.js").read_text(encoding="utf-8"))

    def test_titles_are_matched_without_the_help_button(self):
        go = SOURCE[SOURCE.index("function go(target)"):SOURCE.index("function focusPanel")]
        self.assertIn(".xp-btn", go)


class TheListStaysWhileYouType(unittest.TestCase):
    def test_the_delayed_close_asks_whether_the_box_has_the_keyboard_again(self):
        """Clicking away and straight back must not close the results under what is being typed (the same flaw the console's
        command list had; found in a browser on 12 December 2026)."""
        blur = [line for line in SOURCE.splitlines() if "addEventListener('blur'" in line]
        self.assertEqual(len(blur), 1)
        self.assertIn("document.activeElement !== input", blur[0])
        self.assertNotIn("setTimeout(close, 120)", SOURCE)


if __name__ == "__main__":
    unittest.main()

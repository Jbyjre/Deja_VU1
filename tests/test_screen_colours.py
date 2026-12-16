"""
The printer screen's colours (onprinter/dvscreen): every look is checked against reading rules taken from the
WCAG contrast formula, so words stay readable on a small screen across a room. Glass looks are checked on the
darkest and the lightest part of their wall, since their panels let the wall show through.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, looks, sim, ui_plus   # noqa: E402

IDLE = dict(sim.DEMO, state="standby", progress=0.0, left=None, layer=None)


def hexed(colour):
    return "#%02X%02X%02X" % tuple(int(c) for c in colour[:3])


def surfaces(lk):
    """The colours a card can end up as: the card itself, or for glass, the card laid over each part of the wall."""
    if lk.get("material") != "glass":
        return [lk["panel"]]
    alpha = float(lk.get("panel_alpha", 1.0))
    walls = [lk["wall_top"], lk["wall_bottom"]]
    if lk.get("glow"):
        walls.append(looks.blend(lk["wall_top"], lk["glow"], 0.7))
    return [looks.blend(w, lk["panel"], alpha) for w in walls]


class ColourRulesCase(unittest.TestCase):
    def worst(self, colour, lk):
        return min(looks.contrast(colour, s) for s in surfaces(lk))

    def test_words_and_quiet_words_are_readable_on_every_look(self):
        for key in looks.ORDER:
            lk = looks.BUILTIN[key]
            self.assertGreaterEqual(self.worst(lk["text"], lk), 7.0, key)
            self.assertGreaterEqual(self.worst(lk["muted"], lk), 4.5, key)

    def test_the_highlight_and_status_colours_stand_out_from_the_card(self):
        for key in looks.ORDER:
            lk = looks.BUILTIN[key]
            self.assertGreaterEqual(self.worst(lk["accent"], lk), 3.0, key)
            self.assertGreaterEqual(looks.contrast(lk["accent_text"], lk["accent"]), 4.5, key)
            for status in ("ok", "warn", "bad"):
                self.assertGreaterEqual(self.worst(lk[status], lk), 4.5, "%s %s" % (key, status))

    def test_stop_and_cancel_keep_white_or_dark_words_readable(self):
        for key in looks.ORDER:
            app = sim.make(IDLE, key)
            fill, words = app.danger_colours()
            self.assertGreaterEqual(looks.contrast(hexed(fill), hexed(words)), 4.5, key)

    def test_a_picked_highlight_takes_a_readable_shade_on_every_look(self):
        for key in looks.ORDER:
            for value in ui_plus.ACCENTS[1:]:
                shade = ui_plus.accent_shade(value, looks.BUILTIN[key])
                words = "#000000" if canvas.luminance(canvas.rgb(shade)) > 0.45 else "#FFFFFF"
                self.assertGreaterEqual(looks.contrast(shade, words), 4.5, "%s %s" % (key, value))

    def test_the_selected_state_keeps_its_words_readable(self):
        for key in looks.ORDER:
            app = sim.make(IDLE, key)
            fill, words = app.soft_selected()
            self.assertGreaterEqual(looks.contrast(hexed(fill), hexed(words)), 4.5, key)


if __name__ == "__main__":
    unittest.main()

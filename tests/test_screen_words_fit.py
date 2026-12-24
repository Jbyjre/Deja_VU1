"""Every page of the printer's own screen, in every look, shows its buttons' and labels' words whole.

Draws each simulated scene in each look and records every piece of text the canvas shortened with an ellipsis. A file
name or a note may be shortened (their length is the owner's); fixed words such as a button label may not, because a
cut label ("Help on ph…") is a bug on a real screen. It also fails on a page that cannot draw at all.
"""

import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, looks, sim   # noqa: E402

NAMES_MAY_BE_SHORTENED = ("Last: ", "Note: ")   # a file's name after "Last:", the owner's own note


def shortened_words(look, scene):
    name, state, first, second = scene
    cut = []
    original = canvas.Canvas.text

    def text(cv, x, y, s, fg, fontname="body", bg=None, maxw=None):
        if (maxw is not None and (cv.w, cv.h) == (480, 320)
                and canvas.font(fontname).width(str(s)) > maxw):
            cut.append(str(s))
        return original(cv, x, y, s, fg, fontname, bg, maxw)

    canvas.Canvas.text = text
    try:
        app = sim.make(state, look)
        sim._run(app, first, second)
        app.render(canvas.Canvas(480, 320))
    finally:
        canvas.Canvas.text = original
    files = [
        sim.nice_name(f) if hasattr(sim, "nice_name") else f for f in getattr(sim, "FILES", [])
    ]
    return [
        s for s in cut
        if not s.startswith(NAMES_MAY_BE_SHORTENED) and not any(s and s in f for f in files)
    ]


class WordsFit(unittest.TestCase):
    def test_no_label_is_cut_short_on_any_page_in_any_look(self):
        found = []
        for look in looks.ORDER:
            for scene in sim.scenes():
                for words in shortened_words(look, scene):
                    found.append("%s / %s: %r" % (look, scene[0], words))
        self.assertEqual(found, [], "words cut short with an ellipsis:\n" + "\n".join(found))

    def test_no_button_lies_under_another_on_any_page_in_any_look(self):
        # A button drawn over another hides it (the speaker sheet's seventh alert sat under the Light row). Touching
        # edges are fine, and so is a whole-screen press area behind the controls (the live view's tap to stop).
        found = []
        for look in looks.ORDER:
            for name, state, first, second in sim.scenes():
                app = sim.make(state, look)
                sim._run(app, first, second)
                app.render(canvas.Canvas(480, 320))
                hits = [
                    h for h in app.hits
                    if h[2] > 0 and h[3] > 0 and not (h[2] >= 480 and h[3] >= 320)
                ]
                for i, a in enumerate(hits):
                    for b in hits[i + 1:]:
                        across = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
                        down = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                        if across > 2 and down > 2:
                            found.append("%s / %s: %s over %s" % (look, name, b[4], a[4]))
        self.assertEqual(found, [], "buttons over buttons:\n" + "\n".join(sorted(set(found))))

    def test_the_check_sees_a_cut_label(self):
        # the check itself: a button too narrow for its words is reported
        app = sim.make(sim.scenes()[0][1], "enhanced")
        cut = []
        original = canvas.Canvas.text

        def text(cv, x, y, s, fg, fontname="body", bg=None, maxw=None):
            if maxw is not None and canvas.font(fontname).width(str(s)) > maxw:
                cut.append(str(s))
            return original(cv, x, y, s, fg, fontname, bg, maxw)

        canvas.Canvas.text = text
        try:
            app.button(canvas.Canvas(480, 320), 0, 0, 40, 30, "A much too long label", "close")
        finally:
            canvas.Canvas.text = original
        self.assertEqual(cut, ["A much too long label"])


class FadeAndNames(unittest.TestCase):
    def test_a_fade_row_blends_each_pixel_and_stays_in_its_span(self):
        # one light pixel in a dark row must not turn the whole row grey (a box blend samples one pixel per row)
        for order in ("bgrx", "rgbx"):
            cv = canvas.Canvas(10, 3, order)
            cv.fill(0, 0, 10, 3, (10, 10, 10))
            cv.fill(5, 1, 1, 1, (250, 250, 250))
            cv.blend_row(2, 8, 1, (10, 10, 10), 0.5)
            self.assertEqual(cv.get(3, 1), (10, 10, 10), order)
            self.assertEqual(cv.get(5, 1), (130, 130, 130), order)
            self.assertEqual(cv.get(8, 1), (10, 10, 10), order)

    def test_the_error_sheet_fades_its_last_line_instead_of_cutting_it(self):
        scene = next(sc for sc in sim.scenes() if sc[0] == "error")
        app = sim.make(scene[1], "big")
        sim._run(app, scene[2], scene[3])
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        bottom = app.h - 110
        self.assertEqual({cv.get(x, bottom - 1) for x in range(30, 450, 3)}, {app.sheet_fill})

    def test_the_sensor_test_names_the_heads(self):
        scene = next(sc for sc in sim.scenes() if sc[0] == "sensor-test")
        app = sim.make(scene[1], "enhanced")
        sim._run(app, scene[2], scene[3])
        drawn = []
        original = canvas.Canvas.text

        def text(cv, x, y, s, *a, **k):
            drawn.append(str(s))
            return original(cv, x, y, s, *a, **k)

        canvas.Canvas.text = text
        try:
            app.render(canvas.Canvas(480, 320))
        finally:
            canvas.Canvas.text = original
        self.assertTrue({"Head 1", "Head 2", "Head 3", "Head 4"} <= set(drawn), drawn)
        self.assertFalse([s for s in drawn if "e0" in s])


if __name__ == "__main__":
    unittest.main()

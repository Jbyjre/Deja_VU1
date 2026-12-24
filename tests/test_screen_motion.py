"""
The printer screen's motion (onprinter/dvscreen): the waiting picture prints a part layer by layer, a tab change
fades through the wall as the page slides, a sheet rises in over a dimmed page, and frames come quickly only while
something moves.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, icons, sim, ui_style   # noqa: E402

COLOURS = ((10, 10, 12), (8, 8, 9), (240, 240, 240), (110, 225, 140), (160, 160, 165))


class Clock:
    def __init__(self, t=10.0):
        self.t = t

    def __call__(self):
        return self.t


def moving_app(state=None, look="enhanced"):
    app = sim.make(state, look)
    app.transitions = True
    app.anim_clock = Clock()
    return app


class BlendCase(unittest.TestCase):
    def test_frames_mix_in_quarter_steps(self):
        a, b = bytes([0, 100, 200, 255] * 4), bytes([200, 100, 0, 255] * 4)
        self.assertEqual(ui_style.blend_frames(a, b, 0.0), a)
        self.assertEqual(ui_style.blend_frames(a, b, 1.0), b)
        half = ui_style.blend_frames(a, b, 0.5)
        self.assertEqual(list(half[:4]), [100, 100, 100, 255])
        quarter = ui_style.blend_frames(a, b, 0.25)
        self.assertEqual(list(quarter[:3]), [50, 100, 150])


class WaitingPartCase(unittest.TestCase):
    def test_the_part_prints_layer_by_layer_then_rests(self):
        frames = []
        for t in (0.0, 0.6, 1.2, icons.build_seconds() + 1.0, icons.build_seconds() + 1.4):
            cv = canvas.Canvas(480, 320)
            icons.build(cv, 240, 200, 1.0, t, COLOURS[1:4])
            frames.append(bytes(cv.buf))
        self.assertNotEqual(frames[0], frames[1])
        self.assertNotEqual(frames[1], frames[2])
        cv = canvas.Canvas(480, 320)
        self.assertEqual(
            icons.build(cv, 240, 200, 1.0, icons.build_seconds() + 0.1, COLOURS[1:4]), 1.0
        )
        self.assertLess(icons.build(cv, 240, 200, 1.0, 0.8, COLOURS[1:4]), 1.0)

    def test_the_looping_part_starts_again(self):
        a, b = canvas.Canvas(200, 160), canvas.Canvas(200, 160)
        icons.build_loop(a, 100, 120, 0.6, 0.5, COLOURS[1:4])
        icons.build_loop(b, 100, 120, 0.6, 0.5 + icons.build_seconds() + 2.0, COLOURS[1:4])
        self.assertEqual(bytes(a.buf), bytes(b.buf))


class TransitionCase(unittest.TestCase):
    def test_a_tab_change_draws_in_between_frames_then_settles(self):
        app = moving_app()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.begin_slide("home", "files")
        app.page = "files"
        app.anim_clock.t += 0.1
        app.render(cv)
        middle = bytes(cv.buf)
        self.assertTrue(app.transitioning())
        self.assertLess(app.frame_gap(), 0.1)
        app.anim_clock.t += 1.0
        app.render(cv)
        settled = bytes(cv.buf)
        self.assertFalse(app.transitioning())
        self.assertNotEqual(middle, settled)
        still = moving_app()
        cv2 = canvas.Canvas(480, 320)
        still.render(cv2)
        still.page = "files"
        still.anim_clock.t += 0.1
        still.render(cv2)
        still.anim_clock.t = app.anim_clock.t
        still.render(cv2)
        # once settled, the page is exactly as it is without a slide
        self.assertEqual(settled, bytes(cv2.buf))

    def test_a_sheet_rises_in_then_settles(self):
        app = moving_app()
        cv = canvas.Canvas(480, 320)
        app.page = "settings"
        app.render(cv)
        app.overlay = "customise"
        app.render(cv)
        self.assertIsNotNone(app.opening())
        first = bytes(cv.buf)
        app.anim_clock.t += 1.0
        app.render(cv)
        self.assertIsNone(app.opening())
        self.assertNotEqual(first, bytes(cv.buf))

    def test_motion_off_means_no_transitions_and_slow_frames(self):
        app = moving_app()
        app.settings.set("animations", "off")
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.begin_slide("home", "files")
        app.overlay = "customise"
        app.render(cv)
        self.assertFalse(app.transitioning())
        self.assertFalse(app.animating())
        self.assertEqual(app.wait_time(), 0.2)

    def test_the_main_loop_waits_briefly_only_while_something_moves(self):
        app = moving_app()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.begin_slide("home", "controls")
        app.page = "controls"
        app.anim_clock.t += 0.05
        self.assertLess(app.wait_time(), 0.1)


class OutlineCase(unittest.TestCase):
    def test_an_outline_leaves_the_inside_alone(self):
        cv = canvas.Canvas(60, 40)
        cv.outline(5, 5, 50, 30, 8, (255, 0, 0))
        self.assertEqual(cv.get(30, 20)[:3], (0, 0, 0))
        self.assertEqual(cv.get(30, 5)[:3], (255, 0, 0))


if __name__ == "__main__":
    unittest.main()

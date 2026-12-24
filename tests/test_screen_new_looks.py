"""The printer screen's dot field and the Dots and Timer looks: the way the dots follow a finger, settle and stop, the
digits that roll when a number changes, and that every look still draws on a made-up printer."""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, dotfield, looks, sim, ui_stock_pages, ui_timer, walls  # noqa: E402


def run_field(field, start, seconds, step=0.02):
    t = start
    for _ in range(int(round(seconds / step))):
        t += step
        field.step(t)
    return t


class TestTheDotField(unittest.TestCase):
    def test_the_dots_cover_the_screen_on_an_even_grid(self):
        pts = dotfield.rest_points(480, 320)
        xs = sorted(set(round(p[0], 3) for p in pts))
        ys = sorted(set(round(p[1], 3) for p in pts))
        self.assertEqual(len(pts), len(xs) * len(ys))
        self.assertLessEqual(xs[0], dotfield.SPACING)
        self.assertGreaterEqual(xs[-1], 480 - dotfield.SPACING)
        self.assertLessEqual(ys[0], dotfield.SPACING)
        self.assertGreaterEqual(ys[-1], 320 - dotfield.SPACING)
        self.assertAlmostEqual(xs[0] + xs[-1], 480, delta=0.01)             # centred
        for a, b in zip(xs, xs[1:]):
            self.assertAlmostEqual(b - a, dotfield.SPACING, delta=0.01)

    def test_a_finger_pulls_near_dots_toward_it_and_leaves_far_ones_alone(self):
        f = dotfield.Field()
        f.touch("down", 240, 160, 0.0)
        run_field(f, 0.0, 0.35)
        pulled = far = 0
        for (px, py), ex, ey in zip(f.rest, f.dx, f.dy):
            d = math.hypot(240 - px, 160 - py)
            if 30 < d < 110:
                toward = (ex * (240 - px) + ey * (160 - py)) / d
                self.assertGreater(toward, 0.0, (px, py))
                pulled += 1
            elif d > dotfield.REACH + 30:
                self.assertAlmostEqual(math.hypot(ex, ey), 0.0, places=6)
                far += 1
        self.assertGreater(pulled, 8)
        self.assertGreater(far, 8)

    def test_the_nearer_a_dot_the_harder_it_is_pulled(self):
        f = dotfield.Field()
        f.touch("down", 240, 160, 0.0)
        run_field(f, 0.0, 0.25)
        moved = {}
        for (px, py), ex, ey in zip(f.rest, f.dx, f.dy):
            d = math.hypot(240 - px, 160 - py)
            moved.setdefault(int(d // 40), []).append(math.hypot(ex, ey))
        near, mid = max(moved[1]), max(moved[3])
        self.assertGreater(near, mid)

    def test_a_dragging_finger_takes_the_pull_with_it(self):
        f = dotfield.Field()
        f.touch("down", 80, 160, 0.0)
        t = run_field(f, 0.0, 0.3)
        for i in range(1, 21):
            f.touch("move", 80 + i * 15, 160, t)
            t = run_field(f, t, 0.03)
        left = [(math.hypot(ex, ey))
                for (px, py), ex, ey in zip(f.rest, f.dx, f.dy)
                if abs(px - 80) < 30]
        right = [(math.hypot(ex, ey))
                 for (px, py), ex, ey in zip(f.rest, f.dx, f.dy)
                 if abs(px - 380) < 30]
        self.assertGreater(max(right), 3.0)
        self.assertGreater(max(right), 2 * max(left))

    def test_let_go_and_they_swing_back_past_their_places_then_settle_and_stop(self):
        f = dotfield.Field()
        f.touch("down", 240, 160, 0.0)
        t = run_field(f, 0.0, 0.5)
        near = min(range(len(f.rest)),
                   key=lambda i: math.hypot(f.rest[i][0] - 240 - 40, f.rest[i][1] - 160))
        start_sign = 1 if f.dx[near] > 0 else -1
        self.assertNotEqual(f.dx[near], 0.0)
        f.touch("up", 240, 160, t)
        crossed = False
        for _ in range(150):
            t += 0.02
            f.step(t)
            if f.dx[near] * start_sign < 0:
                crossed = True
        self.assertTrue(crossed)
        t = run_field(f, t, 3.0)
        self.assertFalse(f.active())
        self.assertEqual(max(abs(v) for v in f.dx + f.dy), 0.0)

    def test_an_idle_field_draws_nothing_new(self):
        f = dotfield.Field()
        self.assertFalse(f.active())
        self.assertFalse(f.step(5.0))
        self.assertFalse(f.step(6.0))

    def test_a_move_with_no_down_still_starts_a_pull(self):
        f = dotfield.Field()
        f.touch("move", 100, 100, 1.0)
        self.assertTrue(f.active())

    def test_it_stays_inside_the_screen_even_with_a_finger_held_in_a_corner(self):
        f = dotfield.Field()
        f.touch("down", 0, 0, 0.0)
        run_field(f, 0.0, 6.0)
        for (px, py), ex, ey in zip(f.rest, f.dx, f.dy):
            self.assertTrue(math.isfinite(ex) and math.isfinite(ey))
            self.assertLess(math.hypot(ex, ey), 200.0)

    def test_a_long_pause_between_frames_does_not_fling_the_dots(self):
        f = dotfield.Field()
        f.touch("down", 240, 160, 0.0)
        f.step(0.01)
        # the screen was busy for half a minute
        f.step(30.0)
        for ex, ey in zip(f.dx, f.dy):
            self.assertLess(math.hypot(ex, ey), 60.0)

    def test_the_dots_at_rest_are_the_ones_the_wall_paints(self):
        lk = looks.all_looks(None)["dots"]
        a = canvas.Canvas(480, 320)
        walls.paint(a, lk)
        b = canvas.Canvas(480, 320)
        walls.paint_plain(b, lk)
        quiet, lit = walls.dot_colours(lk)
        dotfield.Field().draw(b, quiet, lit)
        self.assertEqual(bytes(a.buf), bytes(b.buf))


class TestTheDotsLook(unittest.TestCase):
    def app(self, motion="on", look="dots"):
        app = sim.make(dict(sim.DEMO), look)
        clock = {"t": 10.0}
        app.anim_clock = lambda: clock["t"]
        app.settings.set("animations", motion)
        return app, clock

    def test_a_touch_wakes_the_field_and_it_goes_quiet_again(self):
        app, clock = self.app()
        self.assertFalse(app.field_active())
        app.touch_event("down", 240, 160)
        self.assertTrue(app.field_active())
        self.assertTrue(app.animating())
        cv = canvas.Canvas(480, 320)
        for _ in range(20):
            clock["t"] += 0.03
            app.render(cv)
        app.touch_event("up", 240, 160)
        for _ in range(200):
            clock["t"] += 0.03
            app.render(cv)
            if not app.field_active():
                break
        self.assertFalse(app.field_active())

    def test_the_frames_while_it_moves_differ_from_the_resting_wall(self):
        app, clock = self.app()
        rest = canvas.Canvas(480, 320)
        app.render(rest)
        app.touch_event("down", 240, 160)
        moving = canvas.Canvas(480, 320)
        for _ in range(10):
            clock["t"] += 0.03
            app.render(moving)
        self.assertNotEqual(bytes(rest.buf), bytes(moving.buf))

    def test_with_motion_off_the_dots_stay_put(self):
        app, _clock = self.app(motion="off")
        app.touch_event("down", 240, 160)
        self.assertFalse(app.field_active())

    def test_only_a_look_with_a_dot_wall_has_a_field(self):
        app, _clock = self.app(look="enhanced")
        app.touch_event("down", 240, 160)
        self.assertFalse(app.field_active())
        self.assertIsNone(app.field)

    def test_every_page_of_the_look_has_the_dots_under_it(self):
        lk = looks.all_looks(None)["dots"]
        self.assertEqual(lk["wall"], "dots")
        # a sheet that covers the screen hides the wall, so those scenes are left out
        for scene in ("home-printing", "files", "controls", "settings"):
            name, state, first, second = next(s for s in sim.scenes() if s[0] == scene)
            app = sim.make(state, "dots")
            sim._run(app, first, second)
            cv = canvas.Canvas(480, 320)
            app.render(cv)
            quiet, _lit = walls.dot_colours(lk)
            cx, cy = dotfield.rest_points(480, 320)[0]
            self.assertTrue(
                any(
                    cv.get(int(cx) + dx, int(cy) + dy) != cv.get(int(cx) + 9, int(cy) + 9)
                    for dx in (0, 1)
                    for dy in (0, 1)
                ),
                scene,
            )


class TestRollingDigits(unittest.TestCase):
    def setUp(self):
        self.app = sim.make(dict(sim.DEMO), "timer")
        self.clock = {"t": 50.0}
        self.app.anim_clock = lambda: self.clock["t"]
        self.app.transitions = True

    def frame(self, text):
        cv = canvas.Canvas(200, 80)
        cv.fill(0, 0, 200, 80, (30, 30, 34))
        self.app.roll(cv, "k", 10, 20, text, (240, 240, 240), "title")
        return bytes(cv.buf)

    def test_a_changed_digit_rolls_and_then_rests_on_the_new_one(self):
        first = self.frame("12")
        self.clock["t"] += 1.0
        start = self.frame("13")
        self.clock["t"] += ui_stock_pages.ROLL_SECONDS / 2
        mid = self.frame("13")
        self.clock["t"] += ui_stock_pages.ROLL_SECONDS
        end = self.frame("13")
        self.assertNotEqual(first, mid)
        self.assertNotEqual(mid, end)
        self.assertNotEqual(start, end)
        self.assertTrue(self.app.__dict__["_rolls"]["k"]["text"] == "13")
        self.clock["t"] += 5.0
        self.assertEqual(self.frame("13"), end)

    def test_only_the_digits_that_changed_roll(self):
        self.frame("12")
        self.clock["t"] += 1.0
        self.frame("13")
        self.clock["t"] += 0.1
        mid = self.frame("13")
        steady = canvas.Canvas(200, 80)
        steady.fill(0, 0, 200, 80, (30, 30, 34))
        steady.text(10, 20, "1", (240, 240, 240), "title")
        w = canvas.font("title").width("1")
        left = bytes(mid)
        # the left digit's columns are the same in the middle of the roll as in a plain "1"
        for y in range(20, 20 + canvas.font("title").line):
            a = ((y * 200) + 10) * 4
            self.assertEqual(left[a:a + (w - 1) * 4], bytes(steady.buf)[a:a + (w - 1) * 4])

    def test_it_is_still_rolling_only_for_a_moment(self):
        self.frame("1")
        self.clock["t"] += 1.0
        self.frame("2")
        self.assertTrue(self.app.rolling())
        self.clock["t"] += 1.0
        self.assertFalse(self.app.rolling())

    def test_a_number_that_gains_a_digit_does_not_move_its_units(self):
        cv = canvas.Canvas(200, 80)
        cv.fill(0, 0, 200, 80, (30, 30, 34))
        self.app.roll(cv, "u", 190, 20, "9%", (240, 240, 240), "title", "right")
        self.clock["t"] += 1.0
        a = canvas.Canvas(200, 80)
        a.fill(0, 0, 200, 80, (30, 30, 34))
        self.app.roll(a, "u", 190, 20, "10%", (240, 240, 240), "title", "right")
        self.clock["t"] += 1.0
        b = canvas.Canvas(200, 80)
        b.fill(0, 0, 200, 80, (30, 30, 34))
        self.app.roll(b, "u", 190, 20, "10%", (240, 240, 240), "title", "right")
        w = canvas.font("title").width("%")
        for y in range(20, 20 + canvas.font("title").line):
            o = (y * 200 + 190 - w + 1) * 4
            self.assertEqual(bytes(a.buf)[o:o + (w - 2) * 4], bytes(b.buf)[o:o + (w - 2) * 4])

    def test_with_motion_off_a_change_is_instant(self):
        self.app.settings.set("animations", "off")
        self.frame("1")
        self.clock["t"] += 1.0
        a = self.frame("2")
        self.assertFalse(self.app.rolling())
        b = canvas.Canvas(200, 80)
        b.fill(0, 0, 200, 80, (30, 30, 34))
        b.text(10, 20, "2", (240, 240, 240), "title")
        self.assertEqual(a, bytes(b.buf))


class TestTheTimerLook(unittest.TestCase):
    def test_the_clock_when_idle_and_the_time_left_when_printing(self):
        idle = dict(sim.DEMO, state="standby", progress=0.0, left=None)
        app = sim.make(idle, "timer")
        self.assertEqual(app.layout, "timer")
        app = sim.make(dict(sim.DEMO), "timer")
        app.render(canvas.Canvas(480, 320))
        keys = set(app.__dict__["_rolls"])
        # the time left sits in drum windows
        self.assertTrue(any(k.startswith("tl") for k in keys))
        app = sim.make(idle, "timer")
        app.render(canvas.Canvas(480, 320))
        self.assertTrue(any(k.startswith("tc") for k in app.__dict__["_rolls"]))      # the clock

    def test_the_drum_row_is_as_wide_as_its_text(self):
        app = sim.make(dict(sim.DEMO), "timer")
        cv = canvas.Canvas(480, 320)
        one = app.drums(cv, "w", 10, 10, "15:53")
        two = app.drums(cv, "x", 10, 10, "5:03")
        digit = ui_timer.WIN_W + 6
        self.assertEqual(one, 4 * digit + 14 - 6)               # four windows and a colon
        self.assertEqual(two, 3 * digit + 14 - 6)               # three windows and a colon

    def test_start_pause_and_stop_are_there_and_do_something(self):
        for state, wanted in ((dict(sim.DEMO), {"pause", "cancel_ask"}),
                              (dict(sim.DEMO, state="paused"), {"resume", "cancel_ask"}),
                              (dict(sim.DEMO, state="standby", progress=0.0, left=None), {"nav"})):
            app = sim.make(state, "timer")
            app.render(canvas.Canvas(480, 320))
            self.assertTrue(wanted <= {h[4] for h in app.hits},
                            (state["state"], {h[4] for h in app.hits}))

    def test_every_look_draws_every_scene(self):
        for look in looks.ORDER:
            for name, state, first, second in sim.scenes():
                app = sim.make(state, look)
                sim._run(app, first, second)
                cv = canvas.Canvas(480, 320)
                app.render(cv)


if __name__ == "__main__":
    unittest.main()

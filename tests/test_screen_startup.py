"""
The printer screen's start-up (onprinter/dvscreen/startup.py and twin.py): the drawn 3D twin of the U1, a progress
bar that moves only when a real step is done, and the car-style Dashboard look with its dials. Everything runs in
memory against the stand-in printer.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, looks, sim, startup, twin, walls   # noqa: E402

READY = dict(sim.DEMO, state="standby", progress=0.0, left=None, klippy="ready")


def render(app):
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv


class Clock(object):
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


def booting_app(state, motion="smooth"):
    app = sim.make(state, "enhanced")
    app.settings.set("animations", motion)
    app.anim_clock = Clock(0.0)
    app.start_boot(0.0)
    return app


class TestTwin(unittest.TestCase):
    def test_render_gives_a_picture_of_the_asked_size_that_turns(self):
        w, h, data = twin.render(120, 96, -0.6)
        self.assertEqual((w, h, len(data)), (120, 96, 120 * 96 * 3))
        self.assertNotEqual(data, twin.render(120, 96, -0.2)[2])
        self.assertGreater(len(set(data[i:i + 3] for i in range(0, len(data), 3))), 20)

    def test_the_part_grows_and_head_colours_show(self):
        empty = twin.render(160, 128, -0.4, made=0.0)[2]
        built = twin.render(160, 128, -0.4, made=1.0, heads=[(255, 0, 255)] * 4)[2]
        self.assertNotEqual(empty, built)
        self.assertTrue(any(f[2] == (255, 0, 255) for f in twin.model(heads=[(255, 0, 255)] * 4, made=1.0)))

    def test_frames_are_kept_and_forgotten(self):
        twin.forget()
        a = twin.frame(80, 64, 3, 32, (10, 10, 10))
        self.assertIs(a, twin.frame(80, 64, 3, 32, (10, 10, 10)))
        twin.forget()
        self.assertIsNot(a, twin.frame(80, 64, 3, 32, (10, 10, 10)))

    def test_a_gradient_background_has_no_edge(self):
        w, h, data = twin.render(60, 40, -0.6, background=((200, 0, 0), (0, 0, 200)))
        self.assertGreater(data[0], 150)
        self.assertGreater(data[-1], 150)


class TestStartup(unittest.TestCase):
    def test_the_bar_moves_only_with_real_steps(self):
        app = booting_app({"connected": False})
        app.booting()
        self.assertEqual(startup.progress(app.boot_marks, 0.0), 0.0)      # even the first step slides in
        for t in (1.0, 5.0, 12.0):
            app.anim_clock.t = t
            self.assertTrue(app.booting())
            self.assertAlmostEqual(startup.progress(app.boot_marks, t), 0.25, places=3)
            self.assertEqual(startup.doing(app.boot_marks), "Looking for the printer")
        app.anim_clock.t = startup.LONGEST + 0.1
        self.assertFalse(app.booting())                 # a printer that never answers gets its own page

    def test_steps_land_in_order_and_the_bar_fills_before_home(self):
        app = booting_app({"connected": False})
        app.anim_clock.t = 0.5
        app.booting()
        app.update(dict(READY, heads=[], bed={"temp": None}, klippy="startup"))
        app.anim_clock.t = 1.0
        self.assertTrue(app.booting())
        self.assertEqual(sorted(app.boot_marks), ["found", "screen"])
        self.assertEqual(startup.doing(app.boot_marks), "Reading the heads and heaters")
        app.update(READY)
        app.anim_clock.t = 1.1
        self.assertTrue(app.booting())
        marks = app.boot_marks
        self.assertEqual(len(marks), 4)
        self.assertLess(marks["found"], marks["read"])
        self.assertLess(marks["read"], marks["ready"])
        end = startup.finish_time(marks)
        last = 0.0
        t = 1.1
        while t < end:
            p = startup.progress(marks, t)
            self.assertGreaterEqual(p, last)
            self.assertLessEqual(p, 1.0)
            last = p
            t += 0.05
        self.assertAlmostEqual(startup.progress(marks, end), 1.0, places=3)
        app.anim_clock.t = end + 0.01
        self.assertFalse(app.booting())

    def test_firmware_still_starting_keeps_the_last_step_open(self):
        app = booting_app(dict(READY, klippy="startup"))
        app.anim_clock.t = 3.0
        self.assertTrue(app.booting())
        self.assertEqual(startup.doing(app.boot_marks), "Waiting for the firmware")
        self.assertLess(startup.progress(app.boot_marks, 3.0), 0.76)

    def test_with_animations_off_it_ends_as_soon_as_the_steps_are_done(self):
        app = booting_app(READY, motion="off")
        app.anim_clock.t = 0.0
        self.assertFalse(app.booting())

    def test_screen_draws_the_twin_name_and_bar_with_no_placeholder_word(self):
        for key, _done, doing in startup.STEPS:
            self.assertNotIn("Starting", doing)
        app = booting_app({"connected": False})
        app.anim_clock.t = 6.0
        app.booting()
        cv = render(app)
        self.assertEqual(app.hits, [])
        # The bar's track and its filled quarter, in the look's highlight colour.
        row = int(cv.h * 0.82) + 3
        px = [tuple(cv.buf[(row * cv.w + x) * 4:(row * cv.w + x) * 4 + 3]) for x in range(cv.w)]
        accent = app.c("accent")
        if cv.order == "bgrx":
            accent = accent[::-1]
        lit = [x for x, c in enumerate(px) if max(abs(c[i] - accent[i]) for i in range(3)) < 24]
        self.assertTrue(lit)
        self.assertAlmostEqual((max(lit) - min(lit)) / 300.0, 0.25, delta=0.04)

    def test_replay_runs_the_steps_again(self):
        app = sim.make(READY, "enhanced")
        app.anim_clock = Clock(100.0)
        app.act("animations", "boot")
        self.assertTrue(app.booting())
        app.anim_clock.t = 100.0 + startup.LONGEST
        self.assertFalse(app.booting())

    def test_simulated_start_up_ends_on_the_home_page(self):
        pics = sim.frames("enhanced", "start-up", count=6, seconds=3.0)
        self.assertNotEqual(bytes(pics[0].buf), bytes(pics[-1].buf))
        app = sim.make({"connected": False}, "enhanced")
        sim._step(app, ("boot_sim", None))
        self.assertTrue(app.booting())
        for tenth in range(13, 31):                     # the screen looks again every tenth of a second
            sim.sim_moment(app, tenth / 10.0)
            app.booting()
        self.assertFalse(app.booting())
        render(app)
        self.assertIn("nav", [h[4] for h in app.hits])


class TestDashboard(unittest.TestCase):
    def test_it_is_a_look_with_the_gauges_layout(self):
        self.assertIn("dashboard", looks.ORDER)
        self.assertEqual(looks.all_looks()["dashboard"]["layout"], "gauges")
        self.assertIn("gauges", looks.LAYOUTS)
        self.assertNotIn("workshop", looks.ORDER)
        self.assertEqual(looks.RETIRED.get("workshop"), "enhanced")

    def test_arcs_fill_as_asked(self):
        cv = canvas.Canvas(120, 120)
        walls.arc(cv, 60, 60, 40, 8, 0.0, (40, 40, 40), (0, 200, 0))
        empty = bytes(cv.buf)
        walls.arc(cv, 60, 60, 40, 8, 0.75, (40, 40, 40), (0, 200, 0))
        self.assertNotEqual(empty, bytes(cv.buf))
        x, y = walls.arc_point(60, 60, 40, 0.0)
        self.assertLess(x, 60)
        self.assertGreater(y, 60)                       # the dial starts at the lower left, like a car's

    def test_every_scene_draws_and_the_buttons_work(self):
        printing = sim.make(sim.DEMO, "dashboard")
        render(printing)
        actions = [h[4] for h in printing.hits]
        self.assertIn("pause", actions)
        self.assertIn("cancel_ask", actions)
        printing.act("pause", None)
        self.assertTrue(printing.client.sent)
        idle = sim.make(READY, "dashboard")
        render(idle)
        self.assertIn("nav", [h[4] for h in idle.hits])
        for scene in sim.scenes():
            app = sim.make(scene[1], "dashboard")
            for step in (scene[2], scene[3]):
                if step:
                    sim._step(app, step)
            render(app)


if __name__ == "__main__":
    unittest.main()

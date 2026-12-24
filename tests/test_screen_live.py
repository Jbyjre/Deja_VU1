"""The printer screen's live twin: the file reader, how the head is matched to the file, the picture, and when the
screen switches to it. Everything runs on a synthetic sliced file and a made-up printer. The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md)."""

import math
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, gtrack, live, looks, moon, settings, sim, twin, ui  # noqa: E402

LAYERS, SIZE = 60, 40.0


def _file(folder, name="part.gcode", **kw):
    path = os.path.join(folder, name)
    marks = sim.fake_gcode(path, **kw)
    return path, marks


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dvlivetest")
        self.addCleanup(shutil.rmtree, self.dir, True)


class TestTheFileReader(Folder):
    def test_reads_the_outer_walls_and_marks_it_done(self):
        path, marks = _file(self.dir, layers=LAYERS, size=SIZE)
        tr = gtrack.Track(path).load()
        self.assertTrue(tr.ready())
        self.assertEqual(tr.percent(), 100)
        # layers x objects x sides x steps, infill is left out
        self.assertEqual(tr.count(), LAYERS * 2 * 4 * 8)
        self.assertAlmostEqual(tr.top, LAYERS * 0.2, places=3)

    def test_the_tool_change_in_the_file_is_followed(self):
        path, _marks = _file(self.dir, layers=LAYERS)
        tr = gtrack.Track(path).load()
        self.assertEqual(tr.piece(0)[5], 0)
        self.assertEqual(tr.piece(tr.count() - 1)[5], 1)

    def test_a_background_read_finishes(self):
        path, _marks = _file(self.dir)
        tr = gtrack.Track(path).start()
        for _ in range(500):
            if tr.done:
                break
            threading.Event().wait(0.01)
        self.assertTrue(tr.ready())

    def test_a_missing_file_says_so_in_words(self):
        tr = gtrack.Track(os.path.join(self.dir, "nope.gcode")).start()
        self.assertTrue(tr.done)
        self.assertFalse(tr.ready())
        self.assertIn("not on the printer", tr.failed)

    def test_a_huge_file_is_not_read(self):
        path, _marks = _file(self.dir)
        old = gtrack.MAX_FILE
        gtrack.MAX_FILE = 100
        try:
            tr = gtrack.Track(path).start()
        finally:
            gtrack.MAX_FILE = old
        self.assertFalse(tr.ready())
        self.assertIn("too big", tr.failed)

    def test_a_long_print_is_thinned_evenly_never_cut(self):
        path, _marks = _file(self.dir, layers=LAYERS)
        old = gtrack.MAX_PIECES
        gtrack.MAX_PIECES = 500
        try:
            tr = gtrack.Track(path).load()
        finally:
            gtrack.MAX_PIECES = old
        self.assertLessEqual(tr.count(), 500)
        self.assertGreater(tr.count(), 250)
        # the last layers are still there
        self.assertAlmostEqual(tr.top, LAYERS * 0.2, delta=0.5)

    def test_relative_extrusion_and_g92_are_read(self):
        path = os.path.join(self.dir, "rel.gcode")
        with open(path, "w") as fh:
            fh.write(
                "M83\nG90\n;TYPE:Outer wall\nG1 Z0.2\nG1 X10 Y10 F3000\nG1 X20 Y10 E0.5\n"
                "G1 X20 Y20 E0.5\nG92 E0\nM82\nG1 X30 Y20 E0.4\nG1 X30 Y30 E0.8\n")
        tr = gtrack.Track(path).load()
        self.assertEqual(tr.count(), 4)

    def test_travel_moves_and_other_kinds_are_not_drawn(self):
        path = os.path.join(self.dir, "kinds.gcode")
        with open(path, "w") as fh:
            fh.write(
                "M82\n;TYPE:Sparse infill\nG1 X10 Y10 E1\nG1 X20 Y10 E2\n;TYPE:Outer wall\n"
                "G1 X30 Y10\nG1 X40 Y10 E3\n;TYPE:Top surface\nG1 X40 Y20 E4\n")
        tr = gtrack.Track(path).load()
        # the outer wall line and the top surface line
        self.assertEqual(tr.count(), 2)

    def test_garbage_does_not_stop_the_reader(self):
        path = os.path.join(self.dir, "junk.gcode")
        with open(path, "wb") as fh:
            fh.write(
                b"\xff\xfe G1 X\n;TYPE:Outer wall\nG1 Xabc Y5 E1\nG1 X1 Y1 E2\n\x00\x00\nG1 X2 Y2 E3\n"
            )
        tr = gtrack.Track(path).load()
        self.assertTrue(tr.done)
        self.assertFalse(tr.failed)


class TestMatchingTheHeadToTheFile(Folder):
    def setUp(self):
        super().setUp()
        self.path, self.marks = _file(self.dir, layers=LAYERS, size=SIZE)
        self.tr = gtrack.Track(self.path).load()

    def _interior(self):
        return [m for k, m in enumerate(self.marks) if k % 36 not in (0, 1)]

    def test_the_piece_found_is_at_the_head_when_the_file_runs_ahead(self):
        for offset, x, y, z in self._interior()[::97]:
            # the file's position runs ahead of the head by the queued moves
            for lead in (200, 3000, 40000):
                i = self.tr.nearest(offset + lead, (x, y, z))
                _x0, _y0, x1, y1, pz, _t = self.tr.piece(i)
                self.assertLess(math.hypot(x1 - x, y1 - y), 0.01, (offset, lead))
                self.assertAlmostEqual(pz, z, places=2)

    def test_the_layer_below_is_not_mistaken_for_the_head(self):
        offset, x, y, z = self._interior()[2000]
        i = self.tr.nearest(offset + 3000, (x, y, z))
        self.assertAlmostEqual(self.tr.piece(i)[4], z, places=2)

    def test_a_head_off_the_file_still_gets_the_nearest_piece(self):
        offset, x, y, z = self._interior()[500]
        self.assertIsNotNone(self.tr.nearest(offset + 3000, (x + 15.0, y - 9.0, z)))

    def test_before_the_first_piece_there_is_nothing_to_draw(self):
        self.assertIsNone(gtrack.Track(os.path.join(self.dir, "x")).nearest(0, (0, 0, 0)))

    def test_the_sure_part_is_everything_before_a_byte_position(self):
        offset = self.marks[len(self.marks) // 2][0]
        i = self.tr.upto_position(offset)
        self.assertLessEqual(self.tr.at[i], offset)
        self.assertGreater(self.tr.at[i + 1], offset)


class TestFillingShapes(unittest.TestCase):
    def test_a_filled_polygon_covers_its_own_area_with_smooth_edges(self):
        shapes = [[(10.3, 10.6), (60.2, 14.1), (48.7, 40.9), (12.4, 33.3)],
                  [(5.5, 5.5), (45.5, 5.5), (25.5, 45.5)],
                  [(80.0, 10.0), (100.0, 10.0), (100.0, 30.0), (80.0, 30.0)]]
        for pts in shapes:
            cv = canvas.Canvas(120, 60, "bgrx")
            cv.fill(0, 0, 120, 60, (0, 0, 0))
            live.fill_poly_aa(cv, pts, (255, 255, 255))
            lit = sum(cv.buf[i] for i in range(0, len(cv.buf), 4)) / 255.0
            area = 0.5 * abs(
                sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                    for i in range(len(pts))))
            self.assertAlmostEqual(lit / area, 1.0, delta=0.03, msg=str(pts))

    def test_a_polygon_that_runs_off_the_picture_is_cut_cleanly(self):
        cv = canvas.Canvas(40, 40, "bgrx")
        cv.fill(0, 0, 40, 40, (0, 0, 0))
        live.fill_poly_aa(cv, [(-500, -500), (600, -300), (700, 800), (-400, 900)], (255, 255, 255))
        self.assertEqual(sum(1 for i in range(0, len(cv.buf), 4) if cv.buf[i] == 255), 40 * 40)


class TestThePicture(Folder):
    def setUp(self):
        super().setUp()
        self.path, self.marks = _file(self.dir, layers=120, size=60.0, objects=2)
        self.tr = gtrack.Track(self.path).load()

    def reading(self, k):
        offset, x, y, z = self.marks[k]
        return dict(sim.DEMO, pos=[x, y, z], file_position=offset + 3000)

    def coloured(self, lv):
        count = 0
        for i in range(0, len(lv.mask), 4):
            if lv.mask[i]:
                count += 1
        return count

    def test_the_print_grows_as_the_file_is_followed(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        seen = []
        for frac in (0.1, 0.4, 0.8):
            lv.feed(self.reading(int(len(self.marks) * frac)), self.tr, 0.0)
            lv.render(0.0)
            seen.append((lv.drawn, self.coloured(lv)))
        self.assertLess(seen[0][0], seen[1][0])
        self.assertLess(seen[1][0], seen[2][0])
        self.assertLess(seen[0][1], seen[2][1])

    def test_a_long_jump_is_drawn_over_several_frames(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        lv.feed(self.reading(len(self.marks) - 5), self.tr, 0.0)
        self.assertLessEqual(lv.drawn, live.CHUNK)
        self.assertGreater(lv.want, lv.drawn)
        for t in range(20):
            lv.render(t * 0.1)
        self.assertEqual(lv.drawn, lv.want)

    def test_the_drawn_head_catches_up_with_the_printer_but_never_overshoots(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        a = dict(sim.DEMO, pos=[50.0, 60.0, 10.0])
        b = dict(sim.DEMO, pos=[150.0, 160.0, 10.0])
        lv.feed(a, None, 0.0)
        lv.render(0.0)
        lv.feed(b, None, 0.1)
        last = 0.0
        for t in range(1, 40):
            lv.render(0.1 + t * 0.05)
            self.assertGreaterEqual(lv.pos[0], last - 1e-9)
            self.assertLessEqual(lv.pos[0], 150.0 + 1e-9)
            last = lv.pos[0]
        self.assertAlmostEqual(lv.pos[0], 150.0, delta=0.5)

    def test_the_nozzle_tip_sits_on_the_last_piece_laid(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        k = 36 * 150 + 17
        offset, x, y, z = self.marks[k]
        lv.feed(dict(sim.DEMO, pos=[x, y, z], file_position=offset + 3000), self.tr, 0.0)
        lv.render(0.0)
        x0, y0, x1, y1, pz, _tool = self.tr.piece(lv.drawn)
        px, py, _d = lv.project(x1, y1, live.NOZZLE_Z + pz)
        # the bed has come down by the head's height
        py += round(z * lv.cp * lv.scale)
        tx, ty, _d = lv.project(x, y, live.NOZZLE_Z)
        self.assertAlmostEqual(px, tx, delta=1.5)
        self.assertAlmostEqual(py, ty, delta=1.5)

    def test_the_bed_comes_down_as_the_head_goes_up(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        lv.feed(dict(sim.DEMO, pos=[100.0, 100.0, 5.0]), None, 0.0)
        low = lv.render(0.0)
        a = bytes(low.buf)
        lv.feed(dict(sim.DEMO, pos=[100.0, 100.0, 120.0]), None, 1.0)
        for t in range(1, 30):
            lv.render(1.0 + t * 0.1)
        self.assertNotEqual(a, bytes(lv.frame.buf))
        self.assertAlmostEqual(live.NOZZLE_Z - lv.pos[2], live.NOZZLE_Z - 120.0, delta=1.0)

    def test_every_angle_and_pixel_order_draws(self):
        for view in live.VIEW_ORDER:
            for order in ("bgrx", "rgbx"):
                lv = live.Live(200, 180, view, order)
                lv.feed(self.reading(3000), self.tr, 0.0)
                pic = lv.render(0.0)
                self.assertEqual(len(pic.buf), 200 * 180 * 4)
                self.assertGreater(self.coloured(lv), 0, (view, order))

    def test_changing_the_angle_starts_the_print_again_in_the_new_frame(self):
        lv = live.Live(330, 320, "corner", "bgrx")
        lv.feed(self.reading(3000), self.tr, 0.0)
        lv.render(0.0)
        first = lv.drawn
        lv.set_view("front")
        self.assertEqual(lv.drawn, -1)
        lv._fed = None
        lv.feed(self.reading(3000), self.tr, 0.1)
        self.assertEqual(lv.drawn, first)

    def test_head_colours_come_from_the_printer(self):
        lv = live.Live(200, 180, "corner", "bgrx")
        lv.feed(dict(sim.DEMO), None, 0.0)
        self.assertEqual(lv.colours[0], canvas.rgb("#1F6FEB"))
        self.assertEqual(lv.colours[2], canvas.rgb("#E5382C"))
        # an empty head has no colour to show
        self.assertEqual(lv.colours[3], live.GREY)

    def test_no_position_still_draws_the_machine(self):
        lv = live.Live(200, 180, "corner", "bgrx")
        lv.feed({"connected": True}, None, 0.0)
        self.assertEqual(len(lv.render(0.0).buf), 200 * 180 * 4)


def _printing(app_look="enhanced", **extra):
    app = sim.make(dict(sim.DEMO, **extra), app_look)
    clock = {"t": 1000.0}
    app.anim_clock = lambda: clock["t"]
    app.touched_at = clock["t"]
    app.dirty = False
    return app, clock


class TestWhenTheScreenSwitches(unittest.TestCase):
    def test_it_comes_up_after_the_quiet_time_in_a_print(self):
        app, clock = _printing()
        clock["t"] += 119
        app.live_tick()
        self.assertIsNone(app.overlay)
        clock["t"] += 2
        app.live_tick()
        self.assertEqual(app.overlay, "live")
        self.assertTrue(app.dirty)

    def test_the_main_loops_tick_does_it_too(self):
        app, clock = _printing()
        clock["t"] += 125
        app.tick(0.0)
        self.assertEqual(app.overlay, "live")

    def test_a_touch_starts_the_wait_again(self):
        app, clock = _printing()
        clock["t"] += 100
        app.touch_event("down", 10, 10)
        clock["t"] += 100
        app.live_tick()
        self.assertIsNone(app.overlay)
        clock["t"] += 30
        app.live_tick()
        self.assertEqual(app.overlay, "live")

    def test_a_tap_on_it_brings_the_usual_screen_back_and_waits_again(self):
        app, clock = _printing()
        clock["t"] += 130
        app.live_tick()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.press(240, 200)
        app.release(240, 200)
        self.assertIsNone(app.overlay)
        app.live_tick()
        self.assertIsNone(app.overlay)                           # not straight away

    def test_the_angle_button_changes_the_angle_and_does_not_close_it(self):
        # four angles: corner, front, side, top
        app, clock = _printing()
        clock["t"] += 130
        app.live_tick()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        self.assertEqual(app.settings.get("live_view"), "corner")
        app.press(30, 20)
        app.release(30, 20)
        self.assertEqual(app.overlay, "live")
        self.assertEqual(app.settings.get("live_view"), "front")
        for expected in ("side", "top", "corner"):
            app.render(cv)
            app.press(30, 20)
            app.release(30, 20)
            self.assertEqual(app.settings.get("live_view"), expected)

    def test_never_means_never_and_other_times_are_followed(self):
        app, clock = _printing()
        app.settings.set("live_minutes", 0)
        clock["t"] += 100000
        app.live_tick()
        self.assertIsNone(app.overlay)
        app.settings.set("live_minutes", 1)
        app.live_tick()
        self.assertEqual(app.overlay, "live")
        app, clock = _printing()
        app.settings.set("live_minutes", 5)
        clock["t"] += 200
        app.live_tick()
        self.assertIsNone(app.overlay)
        clock["t"] += 101
        app.live_tick()
        self.assertEqual(app.overlay, "live")

    def test_it_never_comes_up_without_a_running_print(self):
        for state in ("standby", "paused", "complete", "error"):
            app, clock = _printing(state=state)
            clock["t"] += 1000
            app.live_tick()
            self.assertIsNone(app.overlay, state)

    def test_it_does_not_cover_a_problem_or_a_question(self):
        app, clock = _printing()
        app.overlay = "error"
        clock["t"] += 1000
        app.live_tick()
        self.assertEqual(app.overlay, "error")
        app.overlay = "cancel"
        app.live_tick()
        self.assertEqual(app.overlay, "cancel")

    def test_it_does_not_come_up_on_numbers_that_may_be_old(self):
        app, clock = _printing()
        app.update(dict(sim.DEMO, stale=3.0))
        clock["t"] += 1000
        app.live_tick()
        self.assertIsNone(app.overlay)

    def test_a_pause_a_finish_or_a_lost_printer_hands_the_screen_back(self):
        for change in ({"state": "paused"}, {"state": "complete"}, {"state": "error"},
                       {"connected": False}):
            app, clock = _printing()
            clock["t"] += 130
            app.live_tick()
            self.assertEqual(app.overlay, "live")
            app.update(dict(sim.DEMO, **change))
            if app.overlay == "live":
                app.live_tick()
            self.assertNotEqual(app.overlay, "live", change)

    def test_the_dim_clock_face_comes_first_when_it_is_on(self):
        app, clock = _printing()
        app.glance = True
        clock["t"] += 1000
        app.live_tick()
        self.assertIsNone(app.overlay)


class TestTheMachineKeepsUp(unittest.TestCase):
    def test_it_asks_for_frames_and_for_quick_readings_only_while_it_shows(self):
        app, clock = _printing()
        self.assertFalse(app.wants_fast() and app.layout != "twin")
        app.overlay = "live"
        self.assertTrue(app.animating())
        self.assertTrue(app.wants_fast())
        self.assertAlmostEqual(app.frame_gap(), 0.125)
        app.overlay = None
        self.assertFalse(app.wants_fast())

    def test_light_and_off_motion_slow_it_to_one_picture_a_second(self):
        for mode in ("light", "off"):
            app, _clock = _printing()
            app.settings.set("animations", mode)
            app.overlay = "live"
            self.assertTrue(app.animating(), mode)
            self.assertEqual(app.frame_gap(), 1.0, mode)

    def test_the_poller_reads_four_times_a_second_when_asked_and_not_when_asleep(self):
        p = moon.Poller(None)
        p.state = dict(sim.DEMO)
        self.assertEqual(p.interval(), 1.0)
        p.fast = True
        self.assertEqual(p.interval(), moon.FAST_POLL_S)
        self.assertEqual(moon.FAST_POLL_S, 0.25)
        p.asleep = True
        self.assertGreaterEqual(p.interval(), 5.0)

    def test_the_head_position_is_where_the_head_is_not_where_the_queue_ends(self):
        status = {
            "print_stats": {"state": "printing"}, "toolhead": {"position": [10.0, 20.0, 3.0, 0.0]},
            "motion_report": {"live_position": [9.5, 19.0, 3.0, 0.0]}
        }
        self.assertEqual(moon.normalise(status)["pos"], [9.5, 19.0, 3.0])
        del status["motion_report"]
        self.assertEqual(moon.normalise(status)["pos"], [10.0, 20.0, 3.0])
        status["motion_report"] = {"live_position": ["x", None, 1]}
        self.assertEqual(moon.normalise(status)["pos"], [10.0, 20.0, 3.0])
        status["motion_report"] = {"live_position": [1.0, 2.0]}
        self.assertEqual(moon.normalise(status)["pos"], [10.0, 20.0, 3.0])

    def test_the_printer_is_asked_for_the_live_position(self):
        self.assertIn("live_position", moon.OBJECTS["motion_report"])


class TestTheFileBeingPrinted(Folder):
    def test_it_is_read_once_per_file_and_dropped_when_the_print_ends(self):
        app, _clock = _printing()
        path, _marks = _file(self.dir, name=sim.DEMO["filename"])
        app.gcode_dir = self.dir
        tr = app.track_for()
        self.assertIsNotNone(tr)
        self.assertIs(app.track_for(), tr)
        app.update(dict(sim.DEMO, state="standby", filename=""))
        self.assertIsNone(app.track_for())
        self.assertTrue(tr.stop.is_set())

    def test_a_name_that_leaves_the_printers_folder_is_never_opened(self):
        app, _clock = _printing()
        # the file sits beside it, in this test's own folder
        app.gcode_dir = os.path.join(self.dir, "gcodes")
        os.makedirs(app.gcode_dir)
        with open(os.path.join(self.dir, "secret.txt"), "w") as fh:
            fh.write("G1 X1 Y1 E1\n")
        app.update(dict(sim.DEMO, filename="../secret.txt"))
        self.assertIsNone(app.track_for())

    def test_a_file_that_is_not_there_leaves_a_head_only_view_with_a_reason(self):
        app, clock = _printing()
        app.gcode_dir = self.dir
        clock["t"] += 130
        app.live_tick()
        cv = canvas.Canvas(480, 320)
        # draws without the file and does not raise
        app.render(cv)
        self.assertTrue(app.track is not None and app.track.failed)

    def test_a_file_in_a_folder_of_the_printer_is_found(self):
        app, _clock = _printing()
        os.makedirs(os.path.join(self.dir, "sub"))
        _file(os.path.join(self.dir, "sub"), name="a.gcode")
        app.gcode_dir = self.dir
        app.update(dict(sim.DEMO, filename="sub/a.gcode"))
        tr = app.track_for()
        for _ in range(500):
            if tr.done:
                break
            threading.Event().wait(0.01)
        self.assertTrue(tr.ready())


class TestTheScenes(unittest.TestCase):
    def test_the_overlay_and_the_twin_home_draw_in_every_look(self):
        for look in looks.ORDER:
            for scene in ("live", "home-live"):
                name, state, first, second = next(s for s in sim.scenes() if s[0] == scene)
                app = sim.make(state, look)
                sim._run(app, first, second)
                cv = canvas.Canvas(480, 320)
                app.render(cv)
                self.assertEqual(len(cv.buf), 480 * 320 * 4, (look, scene))

    def test_the_twin_look_shows_the_machine_on_home_and_the_others_do_not(self):
        app = sim.make(dict(sim.DEMO), "twin")
        self.assertTrue(app.live_showing())
        self.assertTrue(app.wants_fast())
        app.update(dict(sim.DEMO, state="standby", progress=0.0, left=None))
        self.assertTrue(app.live_showing())
        # a still printer needs no quick readings
        self.assertFalse(app.wants_fast())
        app = sim.make(dict(sim.DEMO), "enhanced")
        self.assertFalse(app.live_showing())

    def test_the_twin_home_draws_idle_paused_offline_and_without_the_file(self):
        for state in (dict(sim.DEMO, state="standby", progress=0.0, left=None),
                      dict(sim.DEMO, state="paused"), {"connected": False},
                      dict(sim.DEMO, pos=None, filename="")):
            app = sim.make(state, "twin")
            cv = canvas.Canvas(480, 320)
            app.render(cv)

    def test_the_look_is_listed_and_uses_the_stock_shell(self):
        self.assertIn("twin", looks.ORDER)
        self.assertIn("twin", looks.STOCK_LAYOUTS)
        self.assertEqual(looks.all_looks(None)["twin"]["layout"], "twin")
        self.every_home_leads_to_settings()

    def every_home_leads_to_settings(self):
        """Settings is where a look is changed, so no look's Home may be a dead end, printing or not."""
        idle = dict(sim.DEMO, state="standby", progress=0.0, left=None)
        for state in (idle, dict(sim.DEMO), dict(sim.DEMO, state="complete"),
                      dict(sim.DEMO, state="error")):
            for look in looks.BUILTIN:
                app = sim.make(dict(state), look)
                app.render(canvas.Canvas(480, 320))
                spots = [(x + w / 2, y + h / 2)
                         for x, y, w, h, action, arg in app.hits
                         if (action, arg) == ("nav", "settings")]
                self.assertTrue(spots, (look, state["state"]))
                # a finger in the middle of it, not only the button in the list
                app.press(*spots[-1])
                app.release(*spots[-1])
                self.assertEqual(app.page, "settings", (look, state["state"]))


class TestStylesAndTurning(Folder):
    def setUp(self):
        super().setUp()
        self.path, self.marks = _file(self.dir, layers=120, size=60.0, objects=2)
        self.tr = gtrack.Track(self.path).load()
        offset, x, y, z = self.marks[36 * 150 + 17]
        self.state = dict(sim.DEMO, pos=[x, y, z], file_position=offset + 3000)

    def lv(self, style, view="corner", w=338, h=320):
        lv = live.Live(w, h, view, "bgrx", style)
        lv.feed(self.state, self.tr, 0.0)
        return lv

    def test_every_style_in_every_angle_draws_and_keeps_the_machine_inside(self):
        for style in live.STYLES:
            for view in live.VIEW_ORDER:
                lv = self.lv(style, view)
                pic = lv.render(0.0)
                self.assertEqual(len(pic.buf), 338 * 320 * 4, (style, view))
                x0, x1, y0, y1, z0, z1 = lv._frame()
                for x in (x0, x1):
                    for y in (y0, y1):
                        for z in (z0, z1):
                            px, py, _d = lv.project(x, y, z)
                            self.assertTrue(0 <= px <= 338 and 0 <= py <= 320,
                                            (style, view, x, y, z, px, py))

    def test_the_ink_drawing_is_ink_on_paper_with_a_sheet(self):
        lv = self.lv("drawing")
        pic = lv.render(0.0)
        corner = (pic.buf[40 * 338 * 4 + 20 * 4 + 2], pic.buf[40 * 338 * 4 + 20 * 4 + 1],
                  pic.buf[40 * 338 * 4 + 20 * 4])
        self.assertGreater(sum(corner), 600)                              # paper: nearly white
        dark = sum(1 for i in range(0, len(pic.buf), 4)
                   if pic.buf[i] < 90 and pic.buf[i + 1] < 90 and pic.buf[i + 2] < 90)
        # ink lines, the border, figures
        self.assertGreater(dark, 800)
        lit = self.lv("case")
        shot = lit.render(0.0)
        dark_bg = (shot.buf[0], shot.buf[1], shot.buf[2])
        # the solid styles keep a dark room
        self.assertLess(sum(dark_bg), 150)

    def test_the_drawing_writes_the_live_figures(self):
        lv = self.lv("drawing", "top")
        seen = []
        real = canvas.Canvas.text

        def spy(self, x, y, s, *a, **k):
            seen.append(str(s))
            return real(self, x, y, s, *a, **k)
        canvas.Canvas.text = spy
        try:
            lv.render(0.0)
        finally:
            canvas.Canvas.text = real
        hx, hy, _hz = self.state["pos"]
        self.assertIn("X %.1f" % hx, seen)
        self.assertIn("Y %.1f" % hy, seen)
        self.assertIn("Top", seen)
        self.assertTrue(any(t.startswith("Layer 118/280") for t in seen), seen)
        for n in "1234":
            self.assertIn(n, seen)

    def test_a_turn_keeps_the_size_and_changes_the_picture(self):
        lv = self.lv("case")
        size = lv.scale
        before = bytes(lv.render(0.0).buf)
        for step in range(1, 12):
            lv.look("corner", step * 0.5, 0.0)
            self.assertAlmostEqual(lv.scale, size, places=6)
        self.assertNotEqual(before, bytes(lv.render(0.1).buf))

    def test_the_pitch_cannot_go_past_the_top_or_under_the_floor(self):
        lv = self.lv("open")
        lv.look("corner", 0.0, 5.0)
        self.assertLessEqual(lv.pitch, live.PITCH_MAX)
        lv.look("corner", 0.0, -5.0)
        self.assertGreaterEqual(lv.pitch, live.PITCH_MIN)

    def steady_clock(self, seconds):
        """Every picture takes exactly `seconds` to draw, so how coarse the strokes are while it turns depends on the
        printer this stands for and not on how busy the computer running the tests is."""
        ticks = iter(range(10 ** 9))
        clock = type("Clock", (),
                     {"perf_counter": staticmethod(lambda: next(ticks) * seconds / 2.0)})
        saved = live.time
        live.time = clock
        self.addCleanup(setattr, live, "time", saved)

    def test_while_it_turns_the_print_is_drawn_whole_in_strokes_and_then_in_full(self):
        self.steady_clock(0.02)
        lv = self.lv("open")
        lv.render(0.0)
        full = lv.drawn
        lv.look("corner", 0.4, 0.0)
        self.assertTrue(lv.coarse)
        lv.render(0.2)
        # all of it, at once, with longer strokes
        self.assertEqual(lv.drawn, full)
        coarse_pixels = sum(1 for i in range(0, len(lv.mask), 4) if lv.mask[i])
        self.assertGreater(coarse_pixels, 200)
        lv.look("corner", 0.41, 0.0)
        lv.render(0.25)
        self.assertTrue(lv.coarse)                                         # still turning
        lv.render(1.0)
        lv.render(1.1)
        self.assertFalse(lv.coarse)
        self.assertEqual(lv.drawn, full)
        fine_pixels = sum(1 for i in range(0, len(lv.mask), 4) if lv.mask[i])
        self.assertGreaterEqual(fine_pixels, coarse_pixels * 0.9)

    def test_a_slow_printer_still_draws_the_whole_print_while_it_turns_and_after(self):
        # a quarter of a second a picture
        self.steady_clock(0.25)
        lv = self.lv("open")
        lv.render(0.0)
        full = lv.drawn
        lv.look("corner", 0.4, 0.0)
        for t in (0.2, 0.25, 0.3):
            lv.render(t)
            self.assertTrue(lv.coarse)
            # fewer, longer strokes, but all of it
            self.assertEqual(lv.drawn, full)
        self.assertGreater(sum(1 for i in range(0, len(lv.mask), 4) if lv.mask[i]), 200)
        lv.render(1.0)
        lv.render(1.1)
        self.assertFalse(lv.coarse)
        self.assertEqual(lv.drawn, full)
        self.assertGreater(sum(1 for i in range(0, len(lv.mask), 4) if lv.mask[i]), 200)

    def test_a_stroke_is_not_drawn_across_layers_or_colours(self):
        lv = self.lv("open")
        a, b = lv.track.piece(0), lv.track.piece(lv.track.count() - 1)
        self.assertNotEqual((a[4], a[5]), (b[4], b[5]))
        lv.clear_print()
        lv._chord(0, lv.track.count() - 1)
        pixels = sum(1 for i in range(0, len(lv.mask), 4) if lv.mask[i])
        # two short pieces, not one long diagonal
        self.assertLess(pixels, 120)


class TestInkLines(unittest.TestCase):
    def canvas(self):
        cv = canvas.Canvas(120, 60, "bgrx")
        cv.fill(0, 0, 120, 60, (0, 0, 0))
        return cv

    def lit(self, cv):
        return sum(cv.buf[i] for i in range(0, len(cv.buf), 4)) / 255.0

    def test_a_line_is_one_pixel_thick_with_smooth_edges(self):
        for a, b, steps in (((5, 10.0), (105, 10.0), 100), ((5, 10.4), (105, 40.8), 100),
                            ((10.2, 5), (60.2, 55), 50)):
            cv = self.canvas()
            live.ink_line(cv, a[0], a[1], b[0], b[1], (255, 255, 255))
            self.assertAlmostEqual(self.lit(cv) / (steps + 1), 1.0, delta=0.08, msg=str((a, b)))

    def test_a_dashed_line_covers_only_its_dashes(self):
        cv = self.canvas()
        live.ink_line(cv, 0, 20, 119, 20, (255, 255, 255), (8, 8))
        share = self.lit(cv) / 120.0
        self.assertAlmostEqual(share, 0.5, delta=0.08)

    def test_nothing_to_draw_and_off_screen_do_not_raise(self):
        cv = self.canvas()
        live.ink_line(cv, 5, 5, 5, 5, (255, 255, 255))
        live.ink_line(cv, -500, -500, 900, 700, (255, 255, 255))
        live.ink_line(cv, 10, -50, 10, 500, (255, 255, 255), (3, 2, 1, 2))


class TestTurningOnTheScreen(unittest.TestCase):
    def showing(self, look="twin"):
        app, clock = _printing(look)
        return app, clock

    def test_a_finger_dragged_over_the_machine_turns_it_and_a_tap_does_not(self):
        app, clock = self.showing()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        self.assertEqual(app.turn, [0.0, 0.0])
        app.touch_event("down", 120, 160)
        app.press(120, 160)
        app.touch_event("move", 123, 162)
        self.assertEqual(app.turn, [0.0, 0.0])                 # three pixels is a tap
        app.touch_event("move", 190, 160)
        self.assertGreater(app.turn[0], 0.5)
        self.assertIsNone(app.pressed)                         # the press is not a tap any more
        app.touch_event("up", 190, 160)
        keep = list(app.turn)
        app.touch_event("down", 120, 160)
        app.touch_event("move", 120, 120)
        self.assertEqual(app.turn[0], keep[0])
        self.assertNotEqual(app.turn[1], keep[1])
        app.touch_event("up", 120, 120)

    def test_a_drag_that_starts_off_the_machine_turns_nothing(self):
        app, clock = self.showing()
        app.render(canvas.Canvas(480, 320))
        app.touch_event("down", 400, 250)
        app.touch_event("move", 460, 250)
        app.touch_event("up", 460, 250)
        self.assertEqual(app.turn, [0.0, 0.0])

    def test_a_drag_on_the_full_screen_view_turns_it_and_does_not_close_it(self):
        app, clock = _printing()
        clock["t"] += 130
        app.live_tick()
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.touch_event("down", 150, 200)
        app.press(150, 200)
        app.touch_event("move", 60, 200)
        app.touch_event("up", 60, 200)
        app.release(60, 200)
        self.assertEqual(app.overlay, "live")
        self.assertLess(app.turn[0], -0.5)

    def test_the_buttons_cycle_the_style_toggle_spin_and_reset_the_turn(self):
        app, clock = self.showing()
        app.render(canvas.Canvas(480, 320))
        self.assertEqual(app.settings.get("live_style"), "case")
        for expected in ("drawing", "open", "case"):
            app.act("live_style")
            self.assertEqual(app.settings.get("live_style"), expected)
        self.assertFalse(app.settings.get("live_spin"))
        app.act("live_spin")
        self.assertTrue(app.settings.get("live_spin"))
        app.act("live_spin")
        self.assertFalse(app.settings.get("live_spin"))
        app.turn = [1.2, 0.3]
        app.act("live_view")
        self.assertEqual(app.turn, [0.0, 0.0])

    def test_spin_turns_it_by_itself_and_a_finger_holds_it(self):
        app, clock = self.showing()
        app.settings.set("live_spin", True)
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        before = app.turn[0]
        for _ in range(4):
            clock["t"] += 0.25
            app.render(cv)
        self.assertAlmostEqual(app.turn[0] - before, live.AUTO_RATE * 1.0, delta=0.06)
        pause = app.turn[0]
        # a long gap (the screen was asleep) never jumps the picture
        clock["t"] += 30.0
        app.render(cv)
        self.assertLess(app.turn[0] - pause, live.AUTO_RATE * 0.5 + 0.01)
        app.touch_event("down", 120, 160)
        held = app.turn[0]
        clock["t"] += 1.0
        app.render(cv)
        self.assertEqual(app.turn[0], held)
        app.touch_event("up", 120, 160)

    def test_spin_keeps_the_screen_drawing_even_with_no_print(self):
        app = sim.make(dict(sim.DEMO, state="standby", progress=0.0, left=None), "twin")
        self.assertFalse(app.animating() and app.live_moving())
        app.settings.set("live_spin", True)
        self.assertTrue(app.live_moving())
        self.assertTrue(app.animating())
        # still no need to ask the printer four times a second
        self.assertFalse(app.wants_fast())

    def test_the_machine_draws_in_every_style_on_both_screens(self):
        for style in live.STYLES:
            for look in ("twin", "enhanced"):
                app, clock = _printing(look)
                app.settings.set("live_style", style)
                if look == "enhanced":
                    app.overlay = "live"
                cv = canvas.Canvas(480, 320)
                app.render(cv)


class TestTheSettingsRow(unittest.TestCase):
    def test_the_choices_are_saved_and_shown(self):
        app = sim.make(dict(sim.DEMO), "enhanced")
        for minutes in (1, 5, 0, 2):
            app.act("live_after", minutes)
            self.assertEqual(app.settings.get("live_minutes"), minutes)
        app.act("nav", "settings")
        app.act("settings_tab", "screen")
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        actions = [h[4] for h in app.hits]
        self.assertEqual(actions.count("live_after"), 4)

    def test_the_defaults_are_two_minutes_and_the_corner(self):
        st = settings.Settings(None)
        self.assertEqual(st.get("live_minutes"), 2)
        self.assertEqual(st.get("live_view"), "corner")

    def test_a_bad_angle_in_the_settings_file_falls_back(self):
        app = sim.make(dict(sim.DEMO), "enhanced")
        app.settings.set("live_view", "upside-down")
        app.overlay = "live"
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        app.act("live_view")
        self.assertIn(app.settings.get("live_view"), live.VIEW_ORDER)


if __name__ == "__main__":
    unittest.main()

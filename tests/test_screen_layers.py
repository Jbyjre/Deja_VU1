"""Looking back through the layers on the printer's own screen: the file's layer heights (gtrack.py), the picture stopping
at a chosen layer (live.py) and the slider on the live view (ui_live.py). Everything runs on a synthetic sliced file and a
made-up printer. The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, gtrack, live, sim  # noqa: E402

LAYERS, HEIGHT = 60, 0.2


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dvlayers")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "part.gcode")
        self.marks = sim.fake_gcode(self.path, layers=LAYERS, height=HEIGHT, size=40.0)
        self.track = gtrack.Track(self.path).load()


class TrackLayers(Folder):
    def test_it_counts_the_layers_and_knows_their_heights(self):
        self.assertEqual(self.track.layers(), LAYERS)
        self.assertAlmostEqual(self.track.height_of(1), HEIGHT, places=2)
        self.assertAlmostEqual(self.track.height_of(LAYERS), LAYERS * HEIGHT, places=2)

    def test_each_layer_ends_after_the_one_below_and_the_last_is_the_end_of_the_file(self):
        ends = [self.track.layer_end(n) for n in range(1, LAYERS + 1)]
        self.assertEqual(ends, sorted(set(ends)))
        self.assertEqual(ends[-1], self.track.count() - 1)
        self.assertGreater(ends[0], 0)

    def test_the_piece_after_a_layers_end_is_higher(self):
        for n in (1, 10, 30, 59):
            end = self.track.layer_end(n)
            self.assertLessEqual(self.track.piece(end)[4], self.track.height_of(n) + 0.005)
            self.assertGreater(self.track.piece(end + 1)[4], self.track.height_of(n) + 0.005)

    def test_numbers_out_of_range_stay_inside_the_file(self):
        self.assertEqual(self.track.layer_end(0), self.track.layer_end(1))
        self.assertEqual(self.track.layer_end(-5), self.track.layer_end(1))
        self.assertEqual(self.track.layer_end(9999), self.track.count() - 1)
        self.assertEqual(self.track.height_of(9999), self.track.height_of(LAYERS))

    def test_a_file_that_was_not_read_has_no_layers(self):
        none = gtrack.Track(os.path.join(self.dir, "missing.gcode")).start()
        self.assertEqual(none.layers(), 0)
        self.assertIsNone(none.layer_end(3))
        self.assertIsNone(none.height_of(3))

    def test_a_lower_piece_later_in_the_file_does_not_pull_a_layer_back(self):
        # a second object printed after the first starts low again: the first object's layers still end where they did
        track = gtrack.Track(self.path)
        track._keep([(0, 0, 0, 1, 0, 0.2, 0), (10, 0, 0, 1, 0, 0.4, 0), (20, 0, 0, 1, 0, 0.6, 0),
                     (30, 5, 5, 6, 5, 0.2, 1), (40, 5, 5, 6, 5, 0.4, 1)])
        self.assertEqual(track.layers(), 3)
        self.assertEqual(track.layer_end(1), 0)
        self.assertEqual(track.layer_end(2), 1)
        self.assertEqual(track.layer_end(3), 4)

    def test_a_thinned_track_keeps_the_order(self):
        old = gtrack.MAX_PIECES
        gtrack.MAX_PIECES = 400
        try:
            thin = gtrack.Track(self.path).load()
        finally:
            gtrack.MAX_PIECES = old
        ends = [thin.layer_end(n) for n in range(1, thin.layers() + 1)]
        self.assertEqual(ends, sorted(ends))
        self.assertLessEqual(ends[-1], thin.count() - 1)

    def test_the_answer_is_worked_out_once_per_read(self):
        first = self.track._levels()
        self.assertIs(self.track._levels()[1], first[1])
        self.track._keep([(0, 0, 0, 1, 0, 0.2, 0), (10, 0, 0, 1, 0, 0.4, 0)])
        self.assertEqual(self.track.layers(), 2)


class LiveCut(Folder):
    def lit(self, lv):
        return sum(1 for i in range(3, len(lv.mask), 4) if lv.mask[i])

    def follow(self, fraction=0.9):
        lv = live.Live(260, 240, "corner", "bgrx")
        offset, x, y, z = self.marks[int(len(self.marks) * fraction)]
        state = {
            "connected": True, "state": "printing", "pos": [x, y, z], "file_position": offset + 3000
        }
        lv.feed(state, self.track, 0.0)
        for step in range(400):
            lv.render(step * 0.1)
            if lv.drawn >= lv.want:
                break
        return lv, state

    def settle(self, lv, state, rounds=400):
        for step in range(rounds):
            lv.feed(state, self.track, 50.0 + step)
            lv.render(50.0 + step)
            if lv.drawn >= lv.want:
                return
        self.fail("the picture did not settle")

    def test_a_cut_stops_the_print_at_that_layer_and_going_back_to_live_grows_it_again(self):
        lv, state = self.follow()
        live_drawn, live_lit = lv.drawn, self.lit(lv)
        end = self.track.layer_end(10)
        lv.set_cut(end)
        self.settle(lv, state)
        self.assertEqual(lv.drawn, end)
        cut_lit = self.lit(lv)
        self.assertLess(cut_lit, live_lit)
        lv.set_cut(None)
        self.settle(lv, state)
        self.assertGreaterEqual(lv.drawn, live_drawn - 40)
        self.assertGreater(self.lit(lv), cut_lit)

    def test_a_cut_lower_than_what_is_drawn_leaves_nothing_above_it(self):
        lv, state = self.follow()
        lv.set_cut(self.track.layer_end(30))
        self.settle(lv, state)
        high = self.lit(lv)
        # one layer down: fewer than 40 pieces would not clear it by itself
        lv.set_cut(self.track.layer_end(29))
        self.settle(lv, state)
        self.assertEqual(lv.drawn, self.track.layer_end(29))
        self.assertLess(self.lit(lv), high)

    def test_a_cut_higher_than_the_head_draws_beyond_it(self):
        lv, state = self.follow(0.3)
        before = lv.drawn
        lv.set_cut(self.track.layer_end(55))
        self.settle(lv, state)
        self.assertGreater(lv.drawn, before)

    def test_a_cut_beyond_the_file_is_held_to_its_last_piece(self):
        lv, state = self.follow(0.3)
        lv.set_cut(10 ** 6)
        self.settle(lv, state)
        self.assertEqual(lv.drawn, self.track.count() - 1)

    def test_no_head_position_still_shows_the_cut(self):
        lv = live.Live(200, 180, "corner", "bgrx")
        state = {"connected": True, "state": "printing"}
        lv.set_cut(self.track.layer_end(5))
        lv.feed(state, self.track, 0.0)
        self.settle(lv, state)
        self.assertEqual(lv.drawn, self.track.layer_end(5))

    def test_without_a_cut_nothing_changed(self):
        lv, state = self.follow(0.5)
        offset, x, y, z = self.marks[int(len(self.marks) * 0.5)]
        self.assertIsNone(lv.cut)
        self.assertEqual(lv.drawn, self.track.nearest(offset + 3000, (x, y, z)))


def _printing(look="daylight", **extra):
    app = sim.make(dict(sim.DEMO, **extra), look)
    clock = {"t": 1000.0}
    app.anim_clock = lambda: clock["t"]
    sim.live_state(app, 0.55)
    app.overlay = "live"
    app.touched_at = clock["t"]
    app.dirty = False
    return app, clock


class Slider(unittest.TestCase):
    def draw(self, app):
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        return cv

    def test_the_slider_is_there_only_when_the_file_is_read_and_a_print_runs(self):
        app, _ = _printing()
        self.assertGreater(app.scrub_layers(), 100)
        self.draw(app)
        self.assertIn("live_layer", [h[4] for h in app.hits])
        app.state = dict(app.state, state="standby")
        self.assertEqual(app.scrub_layers(), 0)
        app, _ = _printing()
        app.overlay = None
        self.assertEqual(app.scrub_layers(), 0)
        app, _ = _printing()
        app.track = None
        self.assertEqual(app.scrub_layers(), 0)
        self.draw(app)
        self.assertNotIn("live_layer", [h[4] for h in app.hits])

    def test_a_finger_on_the_strip_picks_a_layer_top_is_the_last_and_bottom_the_first(self):
        app, clock = _printing()
        self.draw(app)
        n = app.scrub_layers()
        bx, by, bw, bh = app.slider_box()
        cx = bx + bw // 2
        self.assertIsNone(app.scrub)
        app.touch_event("down", cx, by + 12)
        self.assertEqual(app.scrub, n)
        app.touch_event("move", cx, by + bh // 2)
        self.assertAlmostEqual(app.scrub, n / 2.0, delta=n * 0.06)
        app.touch_event("move", cx - 4, by + bh - 4)
        self.assertEqual(app.scrub, 1)
        app.touch_event("move", cx, by - 30)
        self.assertEqual(app.scrub, n)
        app.touch_event("up", cx, by - 30)
        self.assertFalse(app.scrub_drag)
        self.assertEqual(app.scrub, n)

    def test_a_drag_on_the_strip_never_turns_the_machine_and_a_tap_on_it_does_not_leave(self):
        app, _ = _printing()
        self.draw(app)
        bx, by, bw, bh = app.slider_box()
        cx = bx + bw // 2
        turn = list(app.turn)
        app.touch_event("down", cx, by + 40)
        app.press(cx, by + 40)
        app.touch_event("move", cx, by + 120)
        app.touch_event("move", cx - 20, by + 130)
        app.touch_event("up", cx - 20, by + 130)
        self.assertEqual(app.turn, turn)
        app.touch_event("down", cx, by + 60)
        app.press(cx, by + 60)
        app.touch_event("up", cx, by + 60)
        app.release(cx, by + 60)
        self.assertEqual(app.overlay, "live")

    def test_the_picture_follows_the_chosen_layer_and_the_live_pill_goes_back(self):
        app, clock = _printing()
        self.draw(app)
        bx, by, bw, bh = app.slider_box()
        app.touch_event("down", bx + 5, by + bh - 12)
        app.touch_event("up", bx + 5, by + bh - 12)
        cv = self.draw(app)
        lv = next(iter(app.lives.values()))
        self.assertIsNotNone(lv.cut)
        self.assertEqual(lv.cut, app.track.layer_end(1))
        pills = {h[4]: h for h in app.hits}
        self.assertIn("live_follow", pills)
        px, py, pw, ph = pills["live_follow"][:4]
        app.press(px + 4, py + 4)
        app.release(px + 4, py + 4)
        self.assertIsNone(app.scrub)
        self.draw(app)
        self.assertIsNone(lv.cut)
        self.assertEqual(app.overlay, "live")
        self.assertNotIn("live_follow", [h[4] for h in app.hits])

    def test_left_alone_the_view_follows_the_print_again(self):
        app, clock = _printing()
        self.draw(app)
        bx, by, bw, bh = app.slider_box()
        app.touch_event("down", bx + 5, by + 30)
        app.touch_event("up", bx + 5, by + 30)
        self.assertIsNotNone(app.scrub)
        clock["t"] += 20
        app.live_tick()
        self.assertIsNotNone(app.scrub)
        clock["t"] += 15
        app.live_tick()
        self.assertIsNone(app.scrub)
        self.assertTrue(app.dirty)

    def test_a_finger_still_on_the_strip_is_never_timed_out(self):
        app, clock = _printing()
        self.draw(app)
        bx, by, bw, bh = app.slider_box()
        app.touch_event("down", bx + 5, by + 30)
        clock["t"] += 90
        app.live_tick()
        self.assertIsNotNone(app.scrub)
        app.touch_event("up", bx + 5, by + 30)

    def test_leaving_the_live_view_clears_the_look_back(self):
        app, clock = _printing()
        self.draw(app)
        bx, by, bw, bh = app.slider_box()
        app.touch_event("down", bx + 5, by + 30)
        app.touch_event("up", bx + 5, by + 30)
        # a pause, a problem or the end of the print hands the screen back
        app.overlay = None
        app.live_tick()
        self.assertIsNone(app.scrub)
        app.overlay = "live"
        self.draw(app)
        lv = next(iter(app.lives.values()))
        self.assertIsNone(lv.cut)

    def test_the_side_column_says_which_layer_and_how_to_go_back(self):
        app, _ = _printing()
        said = []
        real = canvas.Canvas.text

        def text(cv, x, y, words, *a, **k):
            said.append(words)
            return real(cv, x, y, words, *a, **k)
        canvas.Canvas.text = text
        try:
            bx, by, bw, bh = app.slider_box()
            app.touch_event("down", bx + 5, by + bh // 2)
            app.touch_event("up", bx + 5, by + bh // 2)
            self.draw(app)
        finally:
            canvas.Canvas.text = real
        n = app.scrub_layers()
        self.assertIn("Layer %d of %d" % (app.scrub, n), said)
        self.assertIn("Tap Live to follow", said)

    def test_the_printers_layer_is_where_the_print_thumb_sits_and_a_bad_count_falls_back_to_progress(
            self):
        app, _ = _printing()
        n = app.scrub_layers()
        self.assertEqual(app.live_layer_now(n), round(118 * n / 280.0))
        app.state = dict(app.state, layer=None, layers=None, progress=0.5)
        self.assertEqual(app.live_layer_now(n), 1 + int(0.5 * (n - 1)))
        app.state = dict(app.state, layer="x", layers=0, progress=None)
        self.assertEqual(app.live_layer_now(n), 1)

    def test_it_draws_in_every_look_without_a_word_cut_off(self):
        for look in ("enhanced", "daylight", "night", "contrast", "big", "twin"):
            app, _ = _printing(look)
            bx, by, bw, bh = app.slider_box()
            app.touch_event("down", bx + 5, by + 60)
            app.touch_event("up", bx + 5, by + 60)
            self.draw(app)
            self.assertTrue(app.hits)


if __name__ == "__main__":
    unittest.main()

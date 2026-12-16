"""The clip player (a video made on a computer, played on the printer's screen for filming) and the reel of the screen's pages."""

import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, clip, reel, sim   # noqa: E402

W, H = 8, 6


def picture(i):
    """A small RGB picture that changes with i, so a wrong delta shows."""
    return bytes((x * 7 + i * 13 + c * 31) % 256 for x in range(W * H) for c in range(3))


def written(frames, fps=10):
    d = tempfile.mkdtemp()
    path = os.path.join(d, clip.NAME)
    with open(path, "wb") as fh:
        fh.write(clip.pack(frames, W, H, fps))
    return path


class TheFile(unittest.TestCase):
    def test_every_picture_comes_back_as_the_screen_would_show_it(self):
        frames = [picture(i) for i in range(clip.KEY * 2 + 4)]
        c = clip.Clip(written(frames))
        self.assertTrue(c.ok)
        self.assertEqual((c.w, c.h, c.fps, c.count), (W, H, 10, len(frames)))
        for i in range(len(frames)):
            w, h, raw = c.frame(i)
            self.assertEqual((w, h), (W, H))
            self.assertEqual(raw, clip.quantise(frames[i]), i)

    def test_jumping_around_gives_the_same_pictures(self):
        frames = [picture(i) for i in range(clip.KEY * 3)]
        c = clip.Clip(written(frames))
        for i in (clip.KEY * 2 + 5, 3, clip.KEY, clip.KEY - 1, clip.KEY * 3 - 1, 0):
            self.assertEqual(c.frame(i)[2], clip.quantise(frames[i]), i)

    def test_a_picture_is_cut_to_what_a_565_screen_shows(self):
        q = clip.quantise(bytes([255, 255, 255, 7, 3, 7]))
        self.assertEqual(list(q), [248, 252, 248, 0, 0, 0])

    def test_time_picks_the_picture_and_the_end_is_none(self):
        c = clip.Clip(written([picture(i) for i in range(20)], fps=10))
        self.assertEqual(c.seconds, 2.0)
        self.assertEqual(clip.index_at(c, 0.0), 0)
        self.assertEqual(clip.index_at(c, 0.55), 5)
        self.assertIsNone(clip.index_at(c, 2.0))

    def test_a_missing_or_damaged_file_is_not_a_clip(self):
        d = tempfile.mkdtemp()
        self.assertFalse(clip.Clip(os.path.join(d, "none.dvc")).ok)
        bad = os.path.join(d, "bad.dvc")
        with open(bad, "wb") as fh:
            fh.write(b"DVC1\x01\x00")
        self.assertFalse(clip.Clip(bad).ok)
        self.assertIsNone(clip.Clip(bad).frame(0))


class OnTheScreen(unittest.TestCase):
    def app_with(self, frames, fps=10):
        app = sim.make(next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle"), "enhanced")
        app.clip_path = written(frames, fps)
        return app

    def test_play_shows_the_pictures_and_a_touch_stops_it(self):
        frames = [bytes([200, 40, 40] * (W * H))] * 4 + [bytes([40, 40, 200] * (W * H))] * 4
        app = self.app_with(frames)
        t = [5.0]
        app.anim_clock = lambda: t[0]
        app.act("clip_play")
        self.assertEqual(app.overlay, "clip")
        self.assertTrue(app.animating())
        self.assertAlmostEqual(app.frame_gap(), 0.1)
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        mid = cv.get(240, 160)
        self.assertGreater(mid[0], 150)                                            # the red picture
        t[0] += 0.5
        app.render(cv)
        self.assertGreater(cv.get(240, 160)[2], 150)                               # the blue one
        self.assertEqual([h[4] for h in app.hits], ["clip_stop"])
        app.act("clip_stop")
        self.assertIsNone(app.overlay)

    def test_it_ends_by_itself_and_can_loop(self):
        app = self.app_with([picture(i) for i in range(5)])
        t = [1.0]
        app.anim_clock = lambda: t[0]
        app.act("clip_play")
        t[0] += 5.0
        app.render(canvas.Canvas(480, 320))
        self.assertIsNone(app.overlay)
        app.settings.set("clip_loop", True)
        app.act("clip_play")
        t[0] += 5.0
        app.render(canvas.Canvas(480, 320))
        self.assertEqual(app.overlay, "clip")

    def test_with_no_clip_the_button_is_missing_and_a_tap_says_so(self):
        app = sim.make(next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle"), "enhanced")
        app.clip_path = os.path.join(tempfile.mkdtemp(), "none.dvc")
        app.act("nav", "settings")
        app.act("settings_tab", "printer")
        app.render(canvas.Canvas(480, 320))
        self.assertNotIn("clip_play", [h[4] for h in app.hits])
        app.act("clip_play")
        self.assertIsNone(app.overlay)
        self.assertIn("No clip", app.toast[0])
        app = self.app_with([picture(0), picture(1)])
        app.act("nav", "settings")
        app.act("settings_tab", "printer")
        app.render(canvas.Canvas(480, 320))
        self.assertIn("clip_play", [h[4] for h in app.hits])


class TheReel(unittest.TestCase):
    def test_a_short_reel_writes_a_clip_the_screen_can_play(self):
        d = tempfile.mkdtemp()
        paths = reel.make(d, seconds=2.0)
        dvc = next(p for p in paths if p.endswith(".dvc"))
        c = clip.Clip(dvc)
        self.assertTrue(c.ok)
        self.assertEqual((c.w, c.h, c.fps), (480, 320, 15))
        self.assertEqual(c.count, 30)
        first, last = c.frame(0), c.frame(c.count - 1)
        self.assertEqual(len(first[2]), 480 * 320 * 3)
        self.assertNotEqual(first[2], last[2])

    def test_the_script_only_taps_buttons_the_screen_has(self):
        d = tempfile.mkdtemp()
        taps = []
        real = reel._find

        def spy(app, action, arg):
            got = real(app, action, arg)
            taps.append((action, arg, got is not None))
            return got
        reel._find = spy
        try:
            reel.make(d, seconds=reel.SCRIPT[-1][0] + 1.0)
        finally:
            reel._find = real
        self.assertEqual([t for t in taps if not t[2]], [])
        self.assertEqual(len(taps), len(reel.SCRIPT))


if __name__ == "__main__":
    unittest.main()

"""A look sent from a computer, or written by a person's own AI, shows up on the printer's screen by itself: it is offered
with its tile and two buttons, and nothing changes until a finger says so. Everything runs on a made-up printer and a
temporary looks folder.
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md)."""

import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, settings, sim, ui, ui_inbox  # noqa: E402

LOOK = {
    "label": "Harbour", "about": "Blue and calm", "base": "night", "accent": "#3AA0FF",
    "made_with": "ai"
}


class Inbox(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dvinbox")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.clock = {"t": 1000.0}

    def app(self, state=None, look="enhanced"):
        """A screen with a looks folder; it has looked once (what is there at start-up is not news)."""
        st = settings.Settings(None)
        st.set("look", look)
        st.set("welcomed", True)
        app = ui.App(sim.FakeClient(),
                     st,
                     custom_looks=self.dir,
                     clock=lambda: self.clock["t"],
                     run_async=False)
        app.anim_clock = lambda: 1.3
        app.transitions = False
        app.update(dict(state or sim.DEMO))
        app.tick(self.clock["t"])
        return app

    def drop(self, name, data=None, stamp=None, raw=None):
        path = os.path.join(self.dir, name + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(raw if raw is not None else json.dumps(data or LOOK))
        if stamp is not None:
            os.utime(path, (stamp, stamp))
        return path

    def wait(self, app, seconds=ui_inbox.LOOK_POLL_S + 0.5):
        self.clock["t"] += seconds
        app.tick(self.clock["t"])

    def draw(self, app):
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        return cv


class TestOffering(Inbox):
    def test_what_was_in_the_folder_at_start_up_is_not_news(self):
        self.drop("old", stamp=100)
        app = self.app()
        self.wait(app)
        self.wait(app)
        self.assertIsNone(app.overlay)
        self.assertEqual(app.look_inbox, [])

    def test_a_look_that_arrives_later_is_offered_with_its_name(self):
        app = self.app()
        self.drop("harbour", stamp=2000)
        self.wait(app)
        self.assertEqual(app.overlay, "new_look")
        self.assertEqual(app.overlay_arg, "custom-harbour")
        cv = self.draw(app)
        self.assertEqual(len(cv.buf), 480 * 320 * 4)
        hits = [h[4] for h in app.hits]
        self.assertIn("new_look_use", hits)
        self.assertIn("new_look_skip", hits)

    def test_the_folder_is_read_only_every_few_seconds(self):
        app = self.app()
        self.drop("harbour", stamp=2000)
        self.wait(app, 1.0)
        self.assertIsNone(app.overlay)
        self.wait(app, 1.0)
        self.assertIsNone(app.overlay)
        self.wait(app, ui_inbox.LOOK_POLL_S)
        self.assertEqual(app.overlay, "new_look")

    def test_a_file_that_is_not_a_look_is_never_offered(self):
        app = self.app()
        self.drop("broken", raw="{ this is not json", stamp=2000)
        self.drop("list", raw="[1, 2, 3]", stamp=2000)
        self.wait(app)
        self.assertIsNone(app.overlay)
        self.assertEqual(app.look_inbox, [])

    def test_a_changed_look_is_offered_again(self):
        app = self.app()
        self.drop("harbour", stamp=2000)
        self.wait(app)
        app.act("new_look_skip", "custom-harbour")
        self.assertIsNone(app.overlay)
        self.wait(app)
        self.assertIsNone(app.overlay)                       # nothing changed, so nothing new
        self.drop("harbour", dict(LOOK, label="Harbour 2"), stamp=2005)
        self.wait(app)
        self.assertEqual(app.overlay, "new_look")
        self.assertEqual(app.looks["custom-harbour"]["label"], "Harbour 2")

    def test_the_offer_waits_for_a_sheet_that_is_open_and_for_the_start_up_screen(self):
        app = self.app()
        app.overlay = "error"
        self.drop("harbour", stamp=2000)
        self.wait(app)
        # never on top of something the person is reading
        self.assertEqual(app.overlay, "error")
        self.assertEqual(app.look_inbox, ["custom-harbour"])
        app.overlay = None
        self.wait(app, 0.1)
        self.assertEqual(app.overlay, "new_look")

    def test_it_is_not_offered_over_the_dim_clock_face(self):
        app = self.app()
        app.glance = True
        self.drop("harbour", stamp=2000)
        self.wait(app)
        self.assertIsNone(app.overlay)
        app.glance = False
        self.wait(app, 0.1)
        self.assertEqual(app.overlay, "new_look")

    def test_a_look_taken_away_again_closes_its_offer(self):
        app = self.app()
        path = self.drop("harbour", stamp=2000)
        self.wait(app)
        self.assertEqual(app.overlay, "new_look")
        os.remove(path)
        self.wait(app)
        self.assertIsNone(app.overlay)
        self.assertEqual(app.look_inbox, [])
        self.draw(app)

    def test_several_looks_wait_in_a_line_and_the_screen_says_how_many(self):
        app = self.app()
        for n in range(3):
            self.drop("look%d" % n, dict(LOOK, label="Look %d" % n), stamp=2000 + n)
        self.wait(app)
        self.assertEqual(len(app.look_inbox), 3)
        first = app.overlay_arg
        seen = []
        real = canvas.Canvas.text

        def spy(self, x, y, s, *a, **k):
            seen.append(str(s))
            return real(self, x, y, s, *a, **k)
        canvas.Canvas.text = spy
        try:
            self.draw(app)
        finally:
            canvas.Canvas.text = real
        self.assertIn("2 more waiting.", seen)
        app.act("new_look_skip", first)
        self.assertIsNone(app.overlay)
        # the next one in the line comes up on the next beat
        app.tick(self.clock["t"])
        self.assertEqual(app.overlay, "new_look")
        self.assertNotEqual(app.overlay_arg, first)

    def test_no_more_than_the_limit_wait_and_the_newest_win(self):
        app = self.app()
        for n in range(ui_inbox.INBOX_MAX + 3):
            self.drop("look%02d" % n, dict(LOOK, label="Look %d" % n), stamp=2000 + n)
        self.wait(app)
        self.assertEqual(len(app.look_inbox), ui_inbox.INBOX_MAX)
        newest = "custom-look%02d" % (ui_inbox.INBOX_MAX + 2)
        self.assertIn(newest, app.look_inbox)
        self.assertNotIn("custom-look00", app.look_inbox)

    def test_a_screen_with_no_looks_folder_does_nothing(self):
        st = settings.Settings(None)
        st.set("welcomed", True)
        app = ui.App(
            sim.FakeClient(), st, custom_looks=None, clock=lambda: self.clock["t"], run_async=False
        )
        app.update(dict(sim.DEMO))
        for _ in range(3):
            self.wait(app)
        self.assertIsNone(app.overlay)


class TestAnswering(Inbox):
    def offered(self, **kw):
        app = self.app(**kw)
        self.drop("harbour", stamp=2000)
        self.wait(app)
        self.assertEqual(app.overlay, "new_look")
        return app

    def test_use_it_changes_the_look_and_says_so(self):
        app = self.offered()
        self.assertEqual(app.settings.get("look"), "enhanced")
        self.draw(app)
        use = [h for h in app.hits if h[4] == "new_look_use"][0]
        app.press(use[0] + 4, use[1] + 4)
        app.release(use[0] + 4, use[1] + 4)
        self.assertEqual(app.settings.get("look"), "custom-harbour")
        self.assertIsNone(app.overlay)
        self.assertEqual(app.look_inbox, [])
        self.assertIn("Using Harbour",
                      app.toast[0] if isinstance(app.toast, (tuple, list)) else str(app.toast))
        self.draw(app)                                       # and the new look draws

    def test_not_now_changes_nothing_and_is_not_offered_again(self):
        app = self.offered()
        self.draw(app)
        skip = [h for h in app.hits if h[4] == "new_look_skip"][0]
        app.press(skip[0] + 4, skip[1] + 4)
        app.release(skip[0] + 4, skip[1] + 4)
        self.assertEqual(app.settings.get("look"), "enhanced")
        self.assertIsNone(app.overlay)
        for _ in range(3):
            self.wait(app)
        self.assertIsNone(app.overlay)

    def test_the_words_say_where_the_look_came_from(self):
        for made, words in (("ai", "Made with your AI."), ("maker", "Sent from Deja Vu1.")):
            app = self.app()
            self.drop("from-" + made, dict(LOOK, made_with=made), stamp=2000)
            self.wait(app)
            seen = []
            real = canvas.Canvas.text

            def spy(self, x, y, s, *a, **k):
                seen.append(str(s))
                return real(self, x, y, s, *a, **k)
            canvas.Canvas.text = spy
            try:
                self.draw(app)
            finally:
                canvas.Canvas.text = real
            self.assertIn(words, seen)
            shutil.rmtree(self.dir)
            os.makedirs(self.dir)

    def test_an_answer_for_a_look_that_is_gone_is_harmless(self):
        app = self.offered()
        os.remove(os.path.join(self.dir, "harbour.json"))
        app.looks.pop("custom-harbour")
        app.act("new_look_use", "custom-harbour")
        self.assertEqual(app.settings.get("look"), "enhanced")
        self.assertIsNone(app.overlay)

    def test_every_look_in_the_catalogue_draws_the_offer(self):
        for look in ("enhanced", "dots", "timer", "twin", "dashboard", "halo", "big", "daylight",
                     "night", "contrast"):
            app = self.app(look=look)
            self.drop("harbour", stamp=2000)
            self.wait(app)
            self.assertEqual(app.overlay, "new_look", look)
            self.draw(app)
            shutil.rmtree(self.dir)
            os.makedirs(self.dir)


if __name__ == "__main__":
    unittest.main()

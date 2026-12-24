"""The screen says why the printer isn't answering, in plain words, and never blames a computer: it runs on the printer
and needs nothing else. Each kind of silence has its own sentence; the page offers Try now and Snapmaker's screen."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))

from dvscreen import canvas, moon, offline, sim   # noqa: E402

WHYS = ("unreachable", "klipper", "key", "http", "reply", "reading", None)


class Recording(canvas.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.said = []

    def text(self, x, y, s, fg, fontname="body", bg=None, maxw=None):
        self.said.append(str(s))
        return super().text(x, y, s, fg, fontname, bg, maxw)


def page(state, look="enhanced", since=None):
    app = sim.make(state, look)
    if since is not None:
        app.offline_since = app.clock() - since
    cv = Recording(480, 320)
    app.render(cv)
    return app, cv


class TheWordsForEachSilence(unittest.TestCase):
    def test_every_kind_has_its_own_short_title_and_sentence(self):
        seen = set()
        for why in WHYS:
            short, title, text = offline.words(why, 10.0, "HTTP 503")
            self.assertTrue(short and title and text, why)
            self.assertLessEqual(len(short), 24, why)             # the top bar is narrow
            self.assertLessEqual(len(text), 230, why)             # and the page has five lines
            seen.add(title)
        self.assertGreaterEqual(len(seen), 5)

    def test_nothing_says_a_computer_is_needed(self):
        for why in WHYS:
            for seconds in (None, 5.0, 600.0):
                words = " ".join(offline.words(why, seconds, "x"))
                self.assertNotIn("computer", words.lower(), (why, seconds))
                self.assertNotIn("your phone", words.lower(), (why, seconds))

    def test_after_a_minute_and_a_half_the_words_say_how_long(self):
        quick = offline.words("unreachable", 30.0)[2]
        slow = offline.words("unreachable", 400.0)[2]
        self.assertIn("normal", quick)
        self.assertIn("6 minutes", slow)
        self.assertNotIn("normal", slow)
        self.assertIn("1 minute", offline.words("klipper", 95.0)[2])

    def test_how_long_in_plain_words(self):
        self.assertEqual(offline.waited(None), "under a minute")
        self.assertEqual(offline.waited(59), "under a minute")
        self.assertEqual(offline.waited(60), "1 minute")
        self.assertEqual(offline.waited(185), "3 minutes")
        self.assertEqual(offline.waited(3600), "1 hour")
        self.assertEqual(offline.waited(3 * 3600 + 120), "3 hours 2 minutes")

    def test_a_key_is_told_how_to_be_added_and_that_snapmakers_screen_needs_none(self):
        text = offline.words("key")[2]
        self.assertIn("moonraker_key", text)
        self.assertIn("Snapmaker's screen", text)


class ThePage(unittest.TestCase):
    def test_each_silence_draws_its_own_words_and_two_buttons_in_every_look(self):
        for look in ("enhanced", "daylight", "night", "contrast", "big"):
            for why in WHYS:
                state = {"connected": False}
                if why:
                    state.update(why=why, detail="HTTP 503")
                app, cv = page(state, look)
                title = offline.words(why, None, "HTTP 503")[1]
                self.assertIn(title, " ".join(cv.said), (look, why))
                actions = [h[4] for h in app.hits]
                self.assertIn("try_now", actions, (look, why))
                self.assertIn("snapmaker_ask", actions, (look, why))
                for x, y, w, h, _a, _b in app.hits:
                    self.assertTrue(0 <= x and x + w <= 480 and 0 <= y and y + h <= 320,
                                    (look, why))

    def test_the_top_bar_of_the_looks_that_have_one_says_the_short_words(self):
        for why in ("klipper", "key"):
            app, cv = page({"connected": False, "why": why}, look="big")
            self.assertIn(offline.words(why)[0], cv.said)

    def test_try_now_asks_the_printer_again_and_says_so(self):
        app, _cv = page({"connected": False, "why": "unreachable"})
        asked = []
        app.poll_now = lambda: asked.append(1)
        app.act("try_now")
        self.assertEqual(asked, [1])
        self.assertIn("again", app.toast[0])

    def test_try_now_without_a_reader_does_not_fail(self):
        app, _cv = page({"connected": False})
        app.poll_now = None
        app.act("try_now")

    def test_a_change_of_reason_draws_again_without_a_touch(self):
        app, _cv = page({"connected": False, "why": "unreachable"})
        app.dirty = False
        app.update({"connected": False, "why": "klipper"})
        self.assertTrue(app.dirty)

    def test_how_long_it_has_been_is_counted_from_the_first_silence_and_reset_by_an_answer(self):
        t = {"now": 1000.0}
        app, _cv = page({"connected": False})
        app.clock = lambda: t["now"]
        app.offline_since = None
        app.update({"connected": False, "why": "unreachable"})
        t["now"] += 120
        app.update({"connected": False, "why": "unreachable"})
        self.assertAlmostEqual(app.offline_seconds(), 120.0)
        app.update(next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle"))
        self.assertIsNone(app.offline_since)

    def test_a_long_silence_shows_in_the_page(self):
        _app, cv = page({"connected": False, "why": "unreachable"}, since=400)
        self.assertIn("The printer isn't answering", cv.said)


class TheReasonComesFromTheConnection(unittest.TestCase):
    def test_the_screens_state_carries_the_reason_to_the_page(self):
        class Client:
            needs_key = False
            problem = "klipper"
            detail = "HTTP 503"

            def query(self):
                return {}
        p = moon.Poller(Client())
        state = p.step()
        app, cv = page(state)
        self.assertIn(offline.words("klipper", 0)[1], cv.said)


if __name__ == "__main__":
    unittest.main()

"""A way to a video for every U1 error code: Snapmaker's own where its wiki links one, else a search labelled as one.

The videos are the ones Snapmaker's wiki pages embed (the table's `videos`, read with the table). No test asks the
internet: on 19 December 2026 each of the nine was checked by hand on YouTube and is on Snapmaker's channel.
The printer's screen cannot play a video, so its phone sheet shows a QR code for the video, the guide or the search.
"""

import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "onprinter"))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import error_codes   # noqa: E402
from dvscreen import canvas, errors, looks, qr, sim   # noqa: E402

TABLE = os.path.join(ROOT, "backend", "reference", "u1_error_codes.json")
WATCH = re.compile(r"^https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})$")
SEARCH = re.compile(r"^https://www\.youtube\.com/results\?search_query=[A-Za-z0-9+%._-]+$")


def table():
    with open(TABLE, encoding="utf-8") as fh:
        return json.load(fh)


class EveryCodeOnThePrinter(unittest.TestCase):
    def test_every_code_has_snapmakers_video_or_a_search_and_never_both(self):
        t = table()
        videos = 0
        for code in t["codes"]:
            info = errors.explain(code)
            if info["video"]:
                videos += 1
                found = WATCH.match(info["video"])
                self.assertTrue(found, (code, info["video"]))
                self.assertIn(found.group(1), t["videos"],
                              "%s: a video the wiki does not link" % code)
                self.assertEqual(t["videos"][found.group(1)]["channel"], "Snapmaker")
                self.assertTrue(info["video_title"], code)
                self.assertNotIn("search", info, code)
            else:
                self.assertTrue(SEARCH.match(info["search"]), (code, info.get("search")))
                self.assertIn(code, info["search"], "the search names the code")
        # 140 codes name a video and 25 more point to a guide that holds one (the table read 21 November 2026)
        self.assertEqual(videos, 165)

    def test_a_code_without_its_own_video_takes_the_first_video_of_its_guide(self):
        # toolhead maintenance: the care guide holds the video
        info = errors.explain("0001-0523-0000-0037")
        self.assertEqual(info["video"], "https://www.youtube.com/watch?v=EGfoaHfxalA")
        self.assertEqual(info["video_title"], "U1 Video Guide: Key Components Maintenance")

    def test_the_links_come_video_first_then_guide_then_search_and_each_fits_a_qr_code(self):
        kinds = set()
        for code in table()["codes"]:
            links = errors.help_links(errors.explain(code))
            self.assertTrue(links, code)
            order = [k for k, _w, _u, _what in links]
            self.assertEqual(order, sorted(order, key=["video", "guide", "search"].index), code)
            for _k, _w, url, _what in links:
                self.assertTrue(qr.encode(url), "%s: %s does not fit a QR code" % (code, url))
            kinds.add(tuple(order))
        self.assertIn(("video", "guide"), kinds)
        self.assertIn(("guide", "search"), kinds)

    def test_a_code_missing_from_the_table_still_gets_the_guide_and_a_search(self):
        links = errors.help_links(errors.explain("0003-0999-0000-0001"))
        self.assertEqual([k for k, *_ in links], ["guide", "search"])


class ThePhoneSheet(unittest.TestCase):
    def drawn(self, look, scene):
        name, state, first, second = scene
        said = []
        original = canvas.Canvas.text

        def text(cv, x, y, s, fg, fontname="body", bg=None, maxw=None):
            if (cv.w, cv.h) == (480, 320):
                said.append((str(s), y + canvas.font(fontname).line))
            return original(cv, x, y, s, fg, fontname, bg, maxw)

        canvas.Canvas.text = text
        try:
            app = sim.make(state, look)
            sim._run(app, first, second)
            sheet = app.overlay_phone

            def only_the_sheet(cv):
                # the page under the sheet draws its own words first: keep only what the sheet says
                del said[:]
                return sheet(cv)

            app.overlay_phone = only_the_sheet
            app.render(canvas.Canvas(480, 320))
        finally:
            canvas.Canvas.text = original
        return app, said

    def scenes(self):
        return {s[0]: s for s in sim.scenes() if s[0] in ("help-video", "help-search")}

    def test_the_error_sheet_hands_the_phone_sheet_its_links(self):
        app, said = self.drawn("enhanced", [s for s in sim.scenes() if s[0] == "error"][0])
        hit = [h for h in app.hits if h[4] == "phone"]
        self.assertEqual(len(hit), 1)
        self.assertEqual([k for k, *_ in hit[0][5]], ["video"],
                         "code 0026 has a video and no guide")
        # "Help on phone" when Snapmaker has no video
        self.assertIn("Video & help", [s for s, _ in said])

    def test_the_video_and_the_search_sheets_say_what_they_open_in_every_look(self):
        for look in looks.ORDER:
            for name, scene in self.scenes().items():
                app, said = self.drawn(look, scene)
                words = " ".join(s for s, _ in said)
                if name == "help-video":
                    self.assertIn("Watch it on your phone", words, look)
                    self.assertIn("Key", words, look)
                    self.assertIn("Video", words)
                    self.assertIn("Guide", words)
                else:
                    self.assertIn("Find a video on your phone", words, look)
                    self.assertIn("other people's", words, look)
                    self.assertIn("0002-0525-0001-0002", words, look)
                    self.assertNotIn("search_query", words,
                                     "%s: a search address is no use to type" % look)
                # nothing written runs under the row of buttons at the bottom
                buttons = ("Video", "Guide", "Search", "Close")
                low = [(s, bottom)
                       for s, bottom in said
                       if bottom > 320 - 62 - 2 and s not in buttons]
                self.assertEqual(low, [], "%s / %s" % (look, name))


class TheApp(unittest.TestCase):
    def test_a_search_only_where_snapmaker_has_no_video(self):
        t = table()
        for code in t["codes"]:
            d = error_codes.describe(code)
            has = bool(d["video"] or (d["guide"] and d["guide"].get("videos")))
            if has:
                self.assertIsNone(d["search"], code)
            else:
                self.assertTrue(SEARCH.match(d["search"]["url"]), code)
                self.assertTrue(d["search"]["words"].startswith("Snapmaker U1 " + code), code)

    def test_the_window_labels_the_search_as_one_and_opens_only_a_youtube_search(self):
        with open(os.path.join(ROOT, "frontend", "errorhelp.js"), encoding="utf-8") as fh:
            src = fh.read()
        body = src[src.index("function searchFor("):src.index("function detail(")]
        self.assertIn("No video from Snapmaker for this", body)
        self.assertIn("not Snapmaker's", body)
        self.assertIn('rel="noopener noreferrer"', body)
        self.assertIn("youtube\\.com\\/results", body)
        self.assertIn("searchFor(d.search)", src)


if __name__ == "__main__":
    unittest.main()

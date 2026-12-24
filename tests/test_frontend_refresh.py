"""Checks on the October 2026 interface refreshes that can be made without a
browser: the Pac-Man maze is playable, the 3D twin keeps Snapmaker's
published outer size, and the new scripts load where the page expects them.
Behaviour in a browser (frame times, screenshots) is recorded in CHANGELOG.md.
"""

import json
import os
import re
import shutil
import subprocess
import unittest
from collections import deque
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frontend_parts import parts_of, read_frontend  # noqa: E402

FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")


def read(name):
    return read_frontend(name)          # a split file comes back whole (frontend_parts.py)


class TestPacmanMaze(unittest.TestCase):
    def setUp(self):
        src = read("games.js")          # the arcade, loaded when the Games tab opens
        body = re.search(r"function newPacmanArcade\s*\(\)\s*\{(.*?)\n\}\n", src, re.S)
        self.assertIsNotNone(body, "newPacmanArcade not found")
        block = re.search(r"const MAP\s*=\s*\[(.*?)\];", body.group(1), re.S)
        self.rows = re.findall(r"'([^']*)'", block.group(1))
        self.tunnel = int(re.search(r"TUNNEL\s*=\s*(\d+)", body.group(1)).group(1))

    def open_cell(self, c, r):
        if r == self.tunnel:
            c %= len(self.rows[0])
        if not (0 <= r < len(self.rows) and 0 <= c < len(self.rows[0])):
            return False
        return self.rows[r][c] not in "#X-G"

    def test_rectangular(self):
        self.assertEqual(len(self.rows), 21)
        self.assertEqual({len(r) for r in self.rows}, {19})

    def test_every_dot_reachable_from_the_start(self):
        start = next(
            (c, r) for r, row in enumerate(self.rows) for c, ch in enumerate(row) if ch == "P")
        seen, queue = {start}, deque([start])
        while queue:
            c, r = queue.popleft()
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nc, nr = c + dc, r + dr
                if nr == self.tunnel:
                    nc %= len(self.rows[0])
                if self.open_cell(nc, nr) and (nc, nr) not in seen:
                    seen.add((nc, nr))
                    queue.append((nc, nr))
        dots = [(c, r) for r, row in enumerate(self.rows) for c, ch in enumerate(row) if ch in ".o"]
        self.assertGreater(len(dots), 100)
        self.assertEqual([d for d in dots if d not in seen], [])

    def test_no_dead_ends(self):
        for r, row in enumerate(self.rows):
            for c, _ in enumerate(row):
                if not self.open_cell(c, r):
                    continue
                exits = sum(
                    self.open_cell(c + dc, r + dr) for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                self.assertGreaterEqual(exits, 2, f"dead end at column {c}, row {r}")

    def test_ghost_house_has_one_door(self):
        self.assertEqual(sum(row.count("-") for row in self.rows), 1)


class TestTwinModel(unittest.TestCase):
    def test_outer_size_is_the_published_figure(self):
        m = re.search(
            r"const ENVELOPE = \{ x0: (-?\d+), x1: (-?\d+), y0: (-?\d+), y1: (-?\d+), z0: (-?\d+), z1: (-?\d+) \}",
            read("twin3d.js"))
        x0, x1, y0, y1, z0, z1 = map(int, m.groups())
        self.assertEqual((x1 - x0, y1 - y0, z1 - z0), (584, 499, 730))

    def test_plate_and_print_height_follow_snapmakers_profile(self):
        # Snapmaker's Orca profile: a 276 x 293 mm plate, 270 mm print height.
        src = read("twin3d.js")
        self.assertIn("const BED = 270, PLATE = { w: 276, d: 293 };", src)

    def test_the_body_fits_inside_the_published_envelope(self):
        src = read("twin3d.js")
        body = dict(
            re.findall(r"(x0|x1|y0|y1|z0|z1): (-?\d+)",
                       re.search(r"const BODY = \{([^}]*)\}", src).group(1)))
        env = dict(
            re.findall(r"(x0|x1|y0|y1|z0|z1): (-?\d+)",
                       re.search(r"const ENVELOPE = \{([^}]*)\}", src).group(1)))
        b = {k: int(v) for k, v in body.items()}
        e = {k: int(v) for k, v in env.items()}
        self.assertTrue(e["x0"] <= b["x0"] < b["x1"] <= e["x1"])
        self.assertTrue(e["y0"] <= b["y0"] < b["y1"] <= e["y1"])
        self.assertTrue(e["z0"] <= b["z0"] < b["z1"] <= e["z1"])

    def test_drawing_uses_the_same_outer_size(self):
        m = re.search(
            r"OUTER: \{ x0: (-?\d+), x1: (-?\d+), y0: (-?\d+), y1: (-?\d+), z0: (-?\d+), z1: (-?\d+) \}",
            read("workshop.js"))
        x0, x1, y0, y1, z0, z1 = map(int, m.groups())
        self.assertEqual((x1 - x0, y1 - y0, z1 - z0), (584, 499, 730))


class TestPageWiring(unittest.TestCase):
    def test_new_scripts_load_in_order(self):
        scripts = re.findall(r'<script src="([^"]+)"></script>', read("index.html"))
        for name in ("backdrop.js", "twin3d-scene.js", "twin3d.js"):
            self.assertIn(name, scripts)
        self.assertLess(scripts.index("app.js"), scripts.index("backdrop.js"))
        self.assertLess(scripts.index("twin3d-scene.js"), scripts.index("twin3d.js"))
        self.assertLess(scripts.index("twin3d.js"), scripts.index("workshop.js"))

    def test_background_defaults_to_dots_with_surprises_on(self):
        src = read("backdrop.js")
        self.assertIn(
            "const DEFAULT = { style: 'dots', palette: 'glacier', energy: 'lively', surprises: "
            "true, dot: '' };",
            src)
        # Reduced motion, and every look but Glass, switch the background to Still and the surprises off.
        self.assertIn(
            "const effectiveStyle = () => (reducedMotion() || !glassLook() ? 'still' : "
            "prefs.style);",
            src)
        self.assertIn("prefs.surprises && !reducedMotion()", src)

    def test_every_dot_is_one_colour_you_can_choose(self):
        # No print-progress band in filament colours;
        # one dot colour, set in Settings -> Appearance.
        src = read("backdrop.js")
        self.assertNotIn("progress", re.search(r"return \{ STYLES.*?\};", src).group(0))
        self.assertNotIn("fill.c", src)
        self.assertIn("c.dot = hexToRgb(prefs.dot) || c.glow;", src)
        self.assertIn("return colours.dot;", src)
        self.assertIn('data-dot-custom', src)
        self.assertNotIn("Backdrop.progress", read("app.js"))

    def test_phone_layout_keeps_features_in_the_more_sheet(self):
        page = read("index.html")
        for act in ("camera", "tips", "help", "install"):
            self.assertIn(f'data-more="{act}"', page)
        for tab in ("maintenance", "automations", "studio", "games", "modules"):
            self.assertRegex(page, rf'<div class="ms-grid"[^>]*>[\s\S]*?data-tab="{tab}"')
        self.assertIn('id="phone-install-card"', page)
        self.assertIn(".desk-only { display: none !important; }", read("theme.css"))
        # A phone shows most of the page at once. :has() on html or body makes the browser check all of it whenever a reading changes, which took
        # most of a phone's time: app-shell.js names what is showing in body[data-shown] instead.
        for name in sorted(os.listdir(FRONTEND)):
            if name.endswith(".css"):
                with open(os.path.join(FRONTEND, name), encoding="utf-8") as sheet:
                    css = re.sub(r"/\*.*?\*/", "", sheet.read(), flags=re.S)
                found = re.findall(r"(?:^|[\s,}>])((?:html|body|:root)(?:[.#:\[][^\s,{>]*)?:has\()",
                                   css)
                self.assertEqual(found, [],
                                 name + ": use body[data-shown~=...], not :has() on the whole page")

    def test_every_tab_has_an_introduction(self):
        # Every screen, including Photo studio, which Files opens instead of a tab button.
        tabs = set(re.findall(r'<section id="tab-([a-z]+)" class="tab-panel"', read("index.html")))
        intros = re.search(r"const TAB_INTROS = \{(.*?)\n\};", read("app.js"), re.S).group(1)
        self.assertEqual(tabs, set(re.findall(r"^\s+([a-z]+):", intros, re.M)))

    def test_games_load_only_when_the_games_tab_opens(self):
        app_src, page = read("app.js"), read("index.html")
        listed = re.search(r"const GAME_PARTS = \[(.*?)\];", app_src, re.S).group(1)
        # loadGames() fetches every part, in order
        self.assertEqual(re.findall(r"'([a-z0-9-]+\.js)'", listed), parts_of("games.js"))
        for part in parts_of("games.js"):
            self.assertNotIn(part, page)                    # not a start-up script
        self.assertIn("s.src = file", app_src)
        self.assertNotIn("function newPacmanArcade", app_src)
        # the last part starts the arcade
        self.assertTrue(read("games.js").rstrip().endswith("initGames();"))
        # The start-up timers settle which game functions are active, so they sit in the last part: started
        # earlier, a slow computer could run them before the later parts arrive.
        last = parts_of("games.js")[-1]
        for timer in ("setTimeout(installArcadePlus, 50);",
                      "stopCurrentGame = () => {\n    gameStop();"):
            homes = [part for part in parts_of("games.js")
                     if timer in open(os.path.join(FRONTEND, part), encoding="utf-8").read()]
            self.assertEqual(homes, [last], timer)

    def test_game_timers_go_through_the_frame_clock(self):
        src = read("games.js")
        # The three timer helpers the games use; a plain setInterval there
        # brings back the stutter and refresh-rate speed differences.
        for helper in ("function plusTools", "function gameTools", "function gamesToolsV2"):
            start = src.index(helper)
            body = src[start:src.index("\n}\n", start)]
            self.assertIn("frameEvery(", body, helper)
            self.assertNotIn("setInterval(", body, helper)


class TestOneScreenSignal(unittest.TestCase):
    """`dv-tab` went out twice per switch until 15 December 2026, once as a name and once as `{tab}`. A listener for one shape ran its
    else branch on the other: the farm sandbox started its timer and stopped it at once, and so did the Away from home status."""

    def scripts(self):
        for name in sorted(os.listdir(FRONTEND)):
            if name.endswith(".js"):
                with open(os.path.join(FRONTEND, name), encoding="utf-8") as f:
                    yield name, f.read()

    def test_every_signal_carries_the_screen_as_tab(self):
        sent = 0
        for name, text in self.scripts():
            for m in re.finditer(r"new CustomEvent\('dv-tab',\s*\{\s*detail:\s*(\S)", text):
                sent += 1
                self.assertEqual(m.group(1), "{", f"{name} sends dv-tab without {{ tab }}")
        self.assertEqual(sent, 2)

    def test_no_listener_reads_the_old_shape(self):
        for name, text in self.scripts():
            self.assertNotRegex(text, r"e\.detail\s*===\s*'", name)
            self.assertNotIn("onTab(e.detail)", text, name)


class TestDialogCloseHandlers(unittest.TestCase):
    """A dialog's close event is delivered as a queued task, so it can arrive after the dialog was opened again.
    A handler that stops a timer, a video or a plugin must ignore a late event, or it stops the new window's work
    (the colour checker's setup window stopped refreshing and Turn it on stayed on "Turning on...", 29 November 2026)."""

    # they only write down that a dialog closed; they stop nothing
    RECORDERS = {"tester.js", "tester-study.js"}

    def test_a_close_handler_that_stops_work_ignores_a_late_event(self):
        seen = 0
        for name in sorted(os.listdir(FRONTEND)):
            if not name.endswith(".js") or name in self.RECORDERS:
                continue
            with open(os.path.join(FRONTEND, name), encoding="utf-8") as handle:
                src = handle.read()
            for found in re.finditer(r"addEventListener\(\s*'close'\s*,", src):
                seen += 1
                handler = src[found.start():found.start() + 420]
                self.assertTrue(
                    re.search(r"\.open\b|\[open\]", handler),
                    "%s: a close handler must check that the dialog is still closed (dialog.open)"
                    % name)
        # the scan found the dialogs it is meant to guard
        self.assertGreaterEqual(seen, 7)


if __name__ == "__main__":
    unittest.main()


class TestFromTheDecemberTesterReport(unittest.TestCase):
    """Three faults a tester's report of 15 December 2026 led to, each checked as source."""

    def test_a_removed_printer_is_forgotten_by_the_first_read_that_names_it(self):
        # The browser kept asking for printer-f0f37e after it was gone: every read answered 404, the printer list
        # included, so the fallback in renderFleet never ran. getJSON now forgets the choice and asks again.
        demo = read("app-demo.js")
        self.assertIn("forgetGonePrinter(body, url)) return getJSON(withoutPrinter(url))",
                      demo.replace("\n", " "))
        self.assertIn("`Unknown printer: ${currentPrinter}`", demo)
        start = demo.index("function withoutPrinter(url)")
        body = demo[start:demo.index("\n}\n", start) + 2]
        if not shutil.which("node"):
            self.skipTest("Node is not installed")
        script = body + """
        const cases = ['/api/fleet?printer=x', '/api/a?demo=1&printer=x', '/api/a?printer=x&since=3', '/api/a?q=1&printer=x'];
        console.log(JSON.stringify(cases.map(withoutPrinter)));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         ["/api/fleet", "/api/a?demo=1", "/api/a?since=3", "/api/a?q=1"])

    def test_a_lost_server_is_not_recorded_as_a_script_error(self):
        # "Deja Vu1 did not answer" came from pressing Install update: the server restarts, and that is not a crash.
        tester = read("tester.js")
        handler = tester[tester.index("addEventListener('unhandledrejection'"):]
        self.assertLess(handler.index("r.quiet === true) return"),
                        handler.index("pushError('promise'"))
        start = read("app-start.js")
        self.assertLess(start.index("err.quiet === true) return"),
                        start.index("console.error('Dashboard failed to load:'"))

    def test_a_project_that_is_already_a_snapmaker_one_is_not_shown_as_a_failure(self):
        page = read("workshop-part4.js")
        self.assertIn("code === 'CV-201'", page)
        self.assertIn("Already set up for the U1", page)

"""Status colours that do not rely on red and green, the Glass room's colour, and the spool accent (WORLD.2).

Settings › Appearance has three new choices: Status colours (Standard, or "Easier to tell apart": blue, orange and vermilion
with a shape on every status dot), Room colour (Blue, Graphite, Sand) and an accent that follows the spool on the toolhead.
These tests read the files; the spool accent's colour maths runs in Node when Node is installed (skipped otherwise).
"""

import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND = os.path.join(ROOT, "frontend")


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


def lum(hex_colour):
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def block(css, selector):
    start = css.index(selector)
    return css[start:css.index("}", start)]


def token(text, name):
    m = re.search(r"--%s:\s*(#[0-9a-f]{6})" % re.escape(name), text)
    return m.group(1) if m else None


class TestStatusColours(unittest.TestCase):
    def setUp(self):
        self.boot = read("theme-boot.js")
        self.looks = read("looks.css")
        self.page = read("index.html")

    def test_the_choice_is_applied_before_the_page_is_drawn(self):
        self.assertIn("'dejavu1.pref.states'", self.boot)
        self.assertIn("values: ['standard', 'safe']", self.boot)
        self.assertIn("attr: 'data-states'", self.boot)
        self.assertIn("applyChoice('states', chosen('states'))", self.boot)
        head = self.page[:self.page.index("</head>")]
        self.assertIn("theme-boot.js", head)

    def test_every_button_names_a_value_the_boot_script_knows(self):
        for value in re.findall(r'data-states-choice="([a-z]+)"', self.page):
            self.assertIn("'%s'" % value, self.boot)
        self.assertEqual(sorted(re.findall(r'data-states-choice="([a-z]+)"', self.page)),
                         ["safe", "standard"])

    def test_the_safe_set_replaces_every_state_token_in_both_themes(self):
        light = block(self.looks, ':root[data-states="safe"][data-theme="light"]:not(#ui)')
        dark = block(self.looks, ':root[data-states="safe"][data-theme="dark"]:not(#ui)')
        for text in (light, dark):
            for name in ("ok", "warn", "bad", "ok-text", "warn-text", "bad-text"):
                self.assertIsNotNone(token(text, name), name)

    def test_safe_text_colours_read_on_their_panels(self):
        light = block(self.looks, ':root[data-states="safe"][data-theme="light"]:not(#ui)')
        dark = block(self.looks, ':root[data-states="safe"][data-theme="dark"]:not(#ui)')
        for name in ("ok-text", "warn-text", "bad-text"):
            # a light card and the light page; the dark theme's panel
            self.assertGreaterEqual(contrast(token(light, name), "#fbfbfc"), 4.5, name)
            self.assertGreaterEqual(contrast(token(light, name), "#eceef1"), 4.5, name)
            self.assertGreaterEqual(contrast(token(dark, name), "#18212d"), 7, name)

    def test_no_red_and_green_in_the_safe_set(self):
        for theme in ("light", "dark"):
            text = block(self.looks, ':root[data-states="safe"][data-theme="%s"]:not(#ui)' % theme)
            for name in ("ok", "ok-text"):
                hex_colour = token(text, name)
                r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
                self.assertGreater(b, g, "%s %s should be blue, not green" % (theme, name))

    def test_status_dots_carry_a_shape(self):
        for dot in ('.rail-dot[data-state="error"]', '[data-state="error"] > .ov-dot',
                    '.link-orb[data-link="off"] .lo-dot', '.rail-dot[data-state="paused"]',
                    '[data-state="paused"] > .ov-dot', '.att-item.warning .att-dot'):
            self.assertIn(dot, self.looks)
        self.assertIn("transform: rotate(45deg)", self.looks)
        self.assertIn("clip-path: polygon(50% 4%, 100% 96%, 0 96%)", self.looks)

    def test_scripts_draw_states_from_the_stylesheet(self):
        part1 = read("workshop-part1.js")
        self.assertIn("const STATE_HEX = new Proxy(", part1)
        self.assertIn("getPropertyValue(token)", part1)
        self.assertIn("stateColour('bad'", read("workshop-part3.js"))
        self.assertIn("stateColour('warn'", read("app-shell.js"))

    def test_no_id_inside_is(self):
        self.assertNotRegex(self.looks, r":is\([^)]*#")


class TestRoomColour(unittest.TestCase):
    def test_three_rooms_glass_only_and_scoped_to_one_theme(self):
        boot, looks, page = read("theme-boot.js"), read("looks.css"), read("index.html")
        self.assertIn("values: ['blue', 'graphite', 'sand']", boot)
        self.assertEqual(sorted(re.findall(r'data-room-choice="([a-z]+)"', page)),
                         ["blue", "graphite", "sand"])
        for room in ("graphite", "sand"):
            for theme in ("light", "dark"):
                selector = ':root[data-ui="glass"][data-room="%s"][data-theme="%s"]:not(#ui)' % (
                    room, theme)
                body = block(looks, selector)
                self.assertIn("--scene-sky", body)
                self.assertIn("--m-tint-solid", body)
        # the room never changes the text tokens, so every measured contrast still holds
        for match in re.finditer(r':root\[data-ui="glass"\]\[data-room="[a-z]+"\][^{]*\{([^}]*)\}',
                                 looks):
            self.assertNotRegex(match.group(1), r"--text(-dim|-faint)?:")


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestSpoolAccent(unittest.TestCase):
    """Runs app-shell.js's own colour functions on a range of spool colours."""

    def run_node(self, colours):
        src = read("app-shell.js")
        start = src.index("function srgbToLinear")
        end = src.index("/* Called with every live state")
        script = src[
            start:end] + "\nconsole.log(JSON.stringify(%s.map(accentFromSpool)));" % json.dumps(
                colours)
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_every_coloured_spool_gives_a_readable_accent(self):
        colours = [
            "#d7263d", "#f2711c", "#f7c92b", "#2fa84f", "#2b7bd6", "#8a4fd6", "#00b5ad", "#ff69b4",
            "#7a3b12", "#c0ff00", "#003366", "#ffe4b5"
        ]
        for hex_colour, accent in zip(colours, self.run_node(colours)):
            if accent is None:
                # a very pale colour may have too little colour; Sky Blue stays then
                continue
            self.assertGreaterEqual(contrast(accent["text"], "#fbfbfc"), 4.5, hex_colour)
            self.assertGreaterEqual(contrast(accent["darkText"], "#18212d"), 7, hex_colour)
            self.assertGreaterEqual(contrast(accent["hex"], accent["on"]), 4.5, hex_colour)
        self.assertTrue(all(a is not None
                            for a in self.run_node(["#d7263d", "#2fa84f", "#2b7bd6"])))

    def test_white_black_and_grey_keep_sky_blue(self):
        self.assertEqual(self.run_node(["#ffffff", "#111111", "#8a8f98", "not a colour"]),
                         [None, None, None, None])


if __name__ == "__main__":
    unittest.main()

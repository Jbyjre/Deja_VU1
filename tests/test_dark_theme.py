"""Light, dark and system themes (frontend/theme-boot.js, dark.css): set before
the first paint, and readable."""

import os
import re
import unittest
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frontend_parts import flat, read_frontend

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    return read_frontend(name)          # a split file comes back whole (frontend_parts.py)


INDEX = read("index.html")
DARK = read("dark.css")
APP = read("app.js")
PANELS = {"panel": "#18212d", "raised": "#202c3a", "page": "#10151d"}


def lum(hex_colour):
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def token(name):
    m = re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{6}})", DARK)
    return m.group(1) if m else None


class TestDarkTheme(unittest.TestCase):
    def test_the_choice_is_applied_in_the_head_before_anything_is_drawn(self):
        head = INDEX[:INDEX.index("</head>")]
        self.assertIn('<script src="theme-boot.js"></script>', head)
        sheets = re.findall(r'<link rel="stylesheet" href="([^"]+)"', head)
        # the frame (shell.css) restyles after dark
        self.assertEqual(sheets[-10:], [
            "dark.css", "shell.css", "shell-panes.css", "cockpit.css", "twin-touch.css",
            "twin-layers.css", "slicer.css", "glass.css", "text.css", "looks.css"
        ])
        self.assertLess(head.index('href="dark.css"'), head.index("theme-boot.js"))
        boot = read("theme-boot.js")
        self.assertNotIn("defer",
                         INDEX[INDEX.index("theme-boot.js") - 40:INDEX.index("theme-boot.js") + 20])
        for word in ("'dark'", "'system'", "prefers-color-scheme: dark", "data-theme", "dv-theme"):
            self.assertIn(word, boot)

    def test_three_choices_in_preferences(self):
        for choice in ("light", "dark", "system"):
            self.assertIn(f'data-theme-choice="{choice}"', INDEX)
        self.assertIn("color-scheme: dark", DARK)

    def test_text_colours_pass_wcag_aa_on_every_dark_panel(self):
        for name in ("text", "text-dim", "text-faint", "accent-text", "ok-text", "warn-text",
                     "bad-text"):
            colour = token(name)
            self.assertIsNotNone(colour, f"dark.css has no --{name}")
            for panel, bg in PANELS.items():
                self.assertGreaterEqual(contrast(colour, bg), 4.5,
                                        f"--{name} {colour} on the {panel} {bg}")

    def test_half_white_boxes_and_blackened_words_have_a_dark_rule(self):
        """A half-white box or a word mixed with black is made for a light page
        and needs its own rule in the dark."""
        rules = []
        for name in sorted(os.listdir(os.path.join(ROOT, "frontend"))):
            if name.endswith(".css"):
                with open(os.path.join(ROOT, "frontend", name), encoding="utf-8") as fh:
                    text = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
                rules += [(name, m[1].strip(), m[2])
                          for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", text)]
        kinds = ((r"background(?:-color)?:\s*rgba\(255, ?255, ?255, ?0?\.[3-9]\d*\)", "background"),
                 (r"background(?:-color)?:\s*color-mix\([^;]* [1-4]?\d%, white\)", "background"),
                 (r"(?<![-\w])color:\s*color-mix\([^;]*\bblack\b", "color"))
        # Dark words on a pale box, a transparent layer over a game, or a rule
        # that reads the theme another way.
        fine = {
            ".bc-popup", ".beacon-hud", ".game-overlay", ".is-over", ".twin-sync", ".verdict",
            ".att-count", ".clear", ".check", ".blocked", ".confirm", ".convert-fail",
            ".feature-finder", ".ms-tools", ".wf-views",
            # the last three are painted through their ids
            ".studio-drop", ".st-stack", ".st-metrics"
        }
        missing = []
        for pattern, kind in kinds:
            dark = " ".join(s for _, s, body in rules if "dark" in s and kind in body)
            for name, selector, body in rules:
                if "dark" in selector or not re.search(pattern, body):
                    continue
                for one in selector.split(","):
                    parts = re.findall(r"[.#][\w-]+", one)
                    if (parts and parts[-1] not in fine
                            and not re.search(re.escape(parts[-1]) + r"(?![\w-])", dark)):
                        missing.append(f"{name}: {one.strip()}")
        self.assertEqual(missing, [], "give these a rule in dark.css")

    def test_every_accent_has_a_readable_dark_shade(self):
        accents = re.findall(r"\{ id: '([a-z]+)'[^{}]*darkText: '(#[0-9a-f]{6})' \}", flat(APP))
        self.assertEqual(len(accents), 4)
        for ident, colour in accents:
            for panel, bg in PANELS.items():
                self.assertGreaterEqual(contrast(colour, bg), 4.5,
                                        f"{ident} accent text on the {panel}")

    def test_nothing_is_inverted(self):
        # Camera pictures, thumbnails and filament swatches keep their real colours.
        self.assertNotRegex(DARK, r"filter:\s*invert|mix-blend-mode:\s*difference")

    def test_canvas_and_3d_follow_the_theme(self):
        self.assertIn("dv-theme", read("backdrop.js"))
        self.assertIn("dv-theme", read("twin3d.js"))


if __name__ == "__main__":
    unittest.main()

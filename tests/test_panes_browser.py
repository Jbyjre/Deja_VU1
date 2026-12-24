"""
Docked side panes and floating, pinned panels.

All printers, Files › Projects and the AI screen are a main pane and a side pane with one named divider between them (Panes.side in
panes.js, the .side-docked rules in shell-panes.css). The G-code console and the Slicer's object list float as windows
(float-pane.js); the console can be pinned over every screen. Reset layout puts every pane and window back.

The source tests always run. The browser part runs tools/panes-check.js and needs Node, Playwright for Node and a Chromium, so it is
skipped where they are missing.
"""

import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "panes-check.js")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class TestDockedPanesAsSource(unittest.TestCase):
    def setUp(self):
        self.index = _read("frontend", "index.html")
        self.panes = _read("frontend", "panes.js")
        self.css = _read("frontend", "shell-panes.css")

    def test_all_printers_is_a_main_pane_and_a_side_pane(self):
        dock = self.index[self.index.index('id="fleet-dock"'):]
        self.assertLess(dock.index('id="fleet-main"'), dock.index('id="fleet-grid"'))
        self.assertLess(dock.index('id="fleet-side"'), dock.index('id="fleet-add-card"'))
        self.assertLess(dock.index('id="fleet-grid"'), dock.index('id="fleet-side"'))
        self.assertIn("side($('fleet-dock')", self.panes)

    def test_projects_list_and_preview_are_panes(self):
        self.assertRegex(self.index, r'class="pj-list pane dock-main" id="pj-list"')
        self.assertRegex(self.index, r'class="pj-preview pane dock-side" id="pj-preview"')
        self.assertIn("'#projects-card > .pj-body'", self.panes)

    def test_the_ai_screen_draws_two_panes_and_keeps_their_scroll(self):
        ai = _read("frontend", "assistant-part1.js")
        self.assertIn('class="pane dock-main" id="ai-main"', ai)
        self.assertIn('class="pane dock-side" id="ai-side"', ai)
        self.assertIn("Panes.side(host, { name: 'dock-ai'", ai)
        self.assertIn("p.scrollTop = top", ai)

    def test_each_divider_is_made_once_per_name_so_reset_layout_covers_it(self):
        self.assertIn("sides[opts.name]", self.panes)
        self.assertIn("splitter({ host, prop: '--dock-side'", self.panes)

    def test_a_hidden_host_does_not_clamp_a_divider_to_its_minimum(self):
        self.assertIn("if (!size) return max;", self.panes)

    def test_the_class_name_does_not_clash_with_a_heads_docked_state(self):
        # .docked is a toolhead's state on the printer cards (.fc-dock.docked); the panes use .side-docked
        self.assertNotRegex(self.css, r"\.docked\b(?<!side-docked)")
        self.assertIn("classList.add('side-docked')", self.panes)

    def test_the_panes_stack_on_a_phone(self):
        self.assertIn("@media (max-width: 1099px), (max-height: 559px)", self.css)


class TestFloatingPanelsAsSource(unittest.TestCase):
    def setUp(self):
        self.float = _read("frontend", "float-pane.js")
        self.index = _read("frontend", "index.html")

    def test_it_loads_before_the_scripts_that_float_a_panel(self):
        scripts = re.findall(r'<script src="([^"]+)"', self.index)
        for later in ("slicer-prepare.js", "cockpit.js", "settings.js", "deck.js"):
            self.assertLess(scripts.index("float-pane.js"), scripts.index(later), later)

    def test_what_floats_is_kept_under_the_layout_keys(self):
        self.assertIn("const KEY = 'dejavu1.layout.float.';", self.float)
        self.assertIn("dv-layout-reset", self.float)

    def test_a_sheet_never_takes_a_floating_card(self):
        self.assertIn("FloatPane.holds(id)", _read("frontend", "deck.js"))

    def test_the_console_and_the_object_list_have_a_float_button(self):
        self.assertIn('id="gcode-float" data-float-open="console"', self.index)
        self.assertIn('id="sl-obj-float" data-float-open="objects"',
                      _read("frontend", "slicer-prepare.js"))

    def test_reset_layout_puts_the_camera_window_back_too(self):
        cam = _read("frontend", "camera-window.js")
        self.assertIn("document.addEventListener('dv-layout-reset'", cam)

    def test_no_inline_handlers_in_the_window(self):
        self.assertNotRegex(self.float, r"\son[a-z]+=")


def _browser_ready():
    node = shutil.which("node")
    if not node:
        return False
    try:
        done = subprocess.run([node, TOOL, "--probe"], capture_output=True, timeout=60, cwd=ROOT)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


@unittest.skipUnless(_browser_ready(), "Node, Playwright for Node and a Chromium are needed")
class TestInABrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])
        self.assertIn("All panes checks passed", self.out)

    def test_all_printers_fits_the_window(self):
        self.assertIn("PASS  All printers: the screen does not scroll at 1366 by 900", self.out)

    def test_the_console_stays_pinned_over_every_screen(self):
        self.assertIn("PASS  Console: pinned, it stays over another screen", self.out)
        self.assertIn("PASS  Console: after a reload it floats again, pinned", self.out)


if __name__ == "__main__":
    unittest.main()

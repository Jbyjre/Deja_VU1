"""
The last polish of the screens: the "continue on this computer" offer is one message in the notification orb and has no
row in the dock, the Automations builder fits a screen at 1366 px, the Photo studio's empty preview says what to do, and the
text audit measures contrast (the Slicer's main buttons and the plate drawing's numbers were found by it).

The source tests always run. The browser part runs tools/screen-polish-check.js and needs Node, Playwright for Node and a Chromium, so it
is skipped where they are missing.
"""

import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FRONT = os.path.join(ROOT, "frontend")
TOOL = os.path.join(ROOT, "tools", "screen-polish-check.js")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _block(css, selector):
    """The declarations of the first rule that starts with this selector."""
    start = css.index(selector)
    return css[css.index("{", start) + 1 : css.index("}", start)]


class TestTheStylesAreReadable(unittest.TestCase):
    def test_the_slicers_main_buttons_use_the_text_colour_made_for_the_accent(self):
        rule = _block(_read("frontend", "slicer.css"), ".sl-btn.sl-primary {")
        self.assertIn("color: var(--on-accent", rule)
        self.assertNotIn("oklch(99%", rule)

    def test_the_plate_drawings_object_numbers_follow_the_theme(self):
        rule = _block(_read("frontend", "workshop-panels.css"), ".plate-dot {")
        self.assertIn("background: var(--paper-solid)", rule)
        self.assertIn("color: var(--text)", rule)
        self.assertNotIn("oklch(24%", rule)

    def test_the_plate_drawing_stays_white_paper_in_dark(self):
        dark = _read("frontend", "dark.css")
        self.assertRegex(dark, r"\.plate-obj, \.plate-balloon[^{]*\{\s*fill: #f4f6f8")
        self.assertIn(".plate-sheet { fill: #f4f6f8; }", dark)

    def test_the_text_audit_measures_contrast(self):
        audit = _read("tools", "text-audit.js")
        self.assertIn("'contrast'", audit)
        self.assertIn("MIN_CONTRAST = 4.5", audit)


class TestTheOfferAndTheBuilder(unittest.TestCase):
    def test_the_offer_is_one_message_in_the_orb(self):
        part5 = _read("frontend", "workshop-live.js")
        body = part5[part5.index("function checkHandoff"):]
        body = body[: body.index("\n}\n")] if "\n}\n" in body else body[:2500]
        self.assertIn("toast(text, 'info', 12000, { action: { label: 'Open here'", body)
        self.assertNotIn("getElementById", body)

    def test_the_dock_has_no_offer_row(self):
        for name in ("index.html", "glass.css", "shell.css", "workshop.css", "workshop-files.css"):
            text = _read("frontend", name)
            self.assertNotIn('id="handoff"', text, name)
            self.assertNotRegex(text, r"#handoff\b", name)

    def test_the_builder_is_a_four_column_grid_on_a_computer_and_stacks_below(self):
        css = _read("frontend", "shell-panes.css")
        self.assertIn("html.has-shell #tab-automations .rule-form {", css)
        self.assertRegex(
            css,
            r"#tab-automations \.rule-form \{[^}]*grid-template-columns: minmax\(0, 1\.4fr\) minmax\(0, 1fr\) minmax\(0, 1\.4fr\) minmax\(0, 1fr\)"
        )
        self.assertIn("@media (max-width: 1100px)", css)
        self.assertIn("@media (max-width: 720px)", css)

    def test_a_link_that_opens_a_settings_group_first_goes_to_settings(self):
        # The connection orb offers "Connection settings" on every screen; the handler used to pick the group and stay where it was.
        security = _read("frontend", "security.js")
        body = security[security.index("closest('[data-sec-open]')"):]
        body = body[: body.index("});")]
        self.assertIn("Rail.goDest('settings')", body)
        self.assertLess(body.index("Rail.goDest('settings')"),
                        body.index("Sections.choose('modules'"))

    def test_settings_borrows_the_card_that_finds_tests_and_adds_a_printer(self):
        # Printers & connection had no way to find or add a printer; the orb's Connection settings button landed on nothing of the kind.
        page = _read("frontend", "index.html")
        self.assertIn('id="fleet-add-card"', page)
        shell = _read("frontend", "app-shell.js")
        self.assertRegex(shell, r"\['printers', 'All printers', \[[^\]]*'#fleet-add-card'")
        self.assertRegex(shell,
                         r"\['connection', 'Printers & connection', \[[^\]]*'#fleet-add-card'")
        settings = _read("frontend", "settings.js")
        self.assertIn("function lend(toSettings)", settings)
        self.assertIn("if (tab === 'modules') lend(true);", settings)
        self.assertIn("else if (tab === 'fleet') lend(false);", settings)
        self.assertIn("Workshop.loadRegistry()", settings)

    def test_a_printer_that_is_not_connected_offers_try_again(self):
        part1 = _read("frontend", "workshop-status.js")
        self.assertIn('data-reg-retry="${esc(p.id)}"', part1)
        self.assertIn("postJSON('/api/printers/retry', { printer: b.dataset.regRetry })", part1)

    def test_the_photo_studio_has_an_empty_preview_that_goes_away(self):
        maker = _read("frontend", "maker.js")
        self.assertIn('<figure class="is-empty">', maker)
        self.assertIn("classList.remove('is-empty')", maker)
        self.assertIn(".mk-empty", _read("frontend", "shell-panes.css"))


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
        self.assertIn("All screen polish checks passed", self.out)

    def test_the_offer_was_checked_on_a_computer_and_a_phone(self):
        for width in (1366, 390):
            self.assertIn("PASS  %d: the offer is one message in the orb" % width, self.out)
            self.assertIn("PASS  %d: Open here goes to the same place" % width, self.out)

    def test_contrast_was_measured_in_light_and_dark(self):
        for theme in ("light", "dark"):
            self.assertTrue(
                re.search(
                    r"PASS  %s: the object numbers on the plate keep 4\.5 to 1" % theme, self.out
                ),
                theme,
            )
            self.assertTrue(
                re.search(
                    r"PASS  %s 390: the Slicer's main buttons keep 4\.5 to 1" % theme, self.out
                ),
                theme,
            )


if __name__ == "__main__":
    unittest.main()

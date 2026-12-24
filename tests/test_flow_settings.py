"""
Settings that stick after a reload and edits kept while a screen refreshes (tools/settings-check.js), and the texts that a
translated page used to show in English: the head on the toolhead, the Needs you count, the running print's cost line and
the practice farm's busy choice.

The browser part runs the check on the views where it found something (the Slicer's head heights, the demo speed) and on
Look and Preferences, the screens with the most settings. It needs Node, Playwright for Node and a Chromium, so it is skipped where
they are missing.
"""

import json
import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FRONT = os.path.join(ROOT, "frontend")
TOOL = os.path.join(ROOT, "tools", "settings-check.js")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _strings(code):
    with open(os.path.join(FRONT, "strings", code + ".json"), encoding="utf-8") as f:
        return json.load(f)


NEW_TEXTS = [
    "{head} on the toolhead",
    "{head} · on the toolhead",
    "All {count}",
    "{spent} (est. total once done: {total}), {percent}% complete",
    "Already printing",
]


class TestTextsInTheCatalogue(unittest.TestCase):
    def test_each_text_is_one_catalogued_sentence_in_every_language(self):
        en = _strings("en")
        keys = {v: k for k, v in en.items()}
        for text in NEW_TEXTS:
            self.assertIn(text, keys, text)
        for code in ("es", "de", "fr", "zh-CN"):
            lang = _strings(code)
            for text in NEW_TEXTS:
                answer = lang.get(keys[text])
                self.assertTrue(answer, f"{code} has no translation of {text!r}")
                for slot in re.findall(r"\{[a-z]+\}", text):
                    self.assertEqual(answer.count(slot), 1, f"{code}: {slot} in {answer!r}")

    def test_the_code_builds_them_as_whole_texts(self):
        page = _read("frontend", "printer-page.js")
        self.assertIn("I18n.t('{head} on the toolhead', { head: th })", page)
        self.assertIn("I18n.t('{head} · on the toolhead', { head: th })", page)
        self.assertNotIn("`${esc(th)} on`", page)
        self.assertIn("I18n.t('All {count}', { count: n })", _read("frontend", "overview.js"))
        self.assertIn("I18n.t('{spent} (est. total once done: {total}), {percent}% complete'",
                      _read("frontend", "app-extras.js"))

    def test_the_practice_farm_choice_reads_without_a_sentence_around_it(self):
        html = _read("frontend", "index.html")
        start = html.index('id="sb-busy"')
        label = html[html.rindex("<label", 0, start):html.index("</label>", start)]
        self.assertIn("Already printing", label)
        self.assertNotIn("mid-print", label)
        self.assertEqual(re.findall(r'<option value="(\d+)"[^>]*>(\d+)%</option>', label),
                         [("0", "0"), ("25", "25"), ("50", "50"), ("75", "75"), ("100", "100")])


class TestTheFixesTheCheckLedTo(unittest.TestCase):
    def test_the_demo_speed_shows_what_the_server_runs_at(self):
        src = _read("frontend", "workshop-camera.js")
        start = src.index("function initDemoTools()")
        body = src[start:src.index("$('demo-fail-btn')", start)]
        self.assertIn("/api/demo/status", body)
        self.assertIn("addEventListener('dv-printer', readSpeed)", body)
        self.assertIn("readSpeed();", body)

    def test_a_head_height_being_typed_survives_a_redraw(self):
        src = _read("frontend", "slicer-settings.js")
        start = src.index("function renderHeads()")
        body = src[start:src.index("on(q('#sl-sync')", start)]
        self.assertLess(body.index("i.value !== i.defaultValue"), body.index("box.innerHTML"))
        self.assertIn("again.focus({ preventScroll: true })", body)
        self.assertIn("setTimeout(renderHeads, 0)", body)
        self.assertIn("input.defaultValue = input.value", body)

    def test_both_sweeps_share_one_kit(self):
        for name in ("button-sweep.js", "settings-check.js"):
            src = _read("tools", name)
            self.assertIn("require('./sweep-kit')", src, name)
            self.assertNotIn("function findChromium", src, name)
        check = _read("tools", "settings-check.js")
        for leave in ("#demo-toggle", "#language-choice", '[name="sec-mode"]'):
            self.assertIn(leave, check)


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
class TestInTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run([
            "node", TOOL, "--view", "slicer/prepare,modules/advanced,modules/look,modules/prefs",
            "--wait", "4000"
        ],
                              capture_output=True,
                              timeout=900,
                              cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_nothing_was_lost_and_every_setting_stuck(self):
        self.assertIn("0 finding(s), 0 script error(s).", self.out, self.out[-3000:])
        self.assertEqual(self.code, 0, self.out[-3000:])

    def test_it_checked_settings_and_typing_on_each_view(self):
        for view in ("slicer/prepare", "modules/advanced", "modules/look", "modules/prefs"):
            self.assertRegex(self.out, re.escape(view) + r"\s+settings \d+", self.out[-2000:])
        look = re.search(r"modules/look\s+settings (\d+)", self.out)
        self.assertTrue(look, self.out[-2000:])
        self.assertGreaterEqual(int(look.group(1)), 10)
        prefs = re.search(r"modules/prefs\s+settings (\d+).*typed into (\d+)", self.out)
        self.assertTrue(prefs, self.out[-2000:])
        self.assertGreaterEqual(int(prefs.group(2)), 5)
        heads = re.search(r"slicer/prepare\s+.*typed into (\d+)", self.out)
        self.assertGreaterEqual(int(heads.group(1)), 2, self.out[-2000:])


if __name__ == "__main__":
    unittest.main()

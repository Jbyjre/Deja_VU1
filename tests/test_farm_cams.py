"""
The printers' pictures on Printer > All printers (frontend/farm-cams.js) and the heads and spools each card shows.
The file's first half is pure, so it runs here in Node: when to ask whom, the words under a picture and the words for a failure.
The page half is checked in a browser by tools/farm-cams-check.js (tests/test_farm_cams_browser.py).
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RUNNER = r"""
const fs = require('fs'), vm = require('vm');
const ctx = {
  window: {}, console, Math, Date, URL, setInterval() {}, clearTimeout() {}, setTimeout() {},
  document: { readyState: 'loading', hidden: false, addEventListener() {}, getElementById() { return null; }, querySelectorAll() { return []; } },
};
vm.createContext(ctx);
for (const f of process.argv.slice(1)) vm.runInContext(fs.readFileSync(f, 'utf8'), ctx);
vm.runInContext('this.F = FarmCams;', ctx);
const F = ctx.F, out = {};
const now = 1_000_000;
const cam = (id, extra = {}) => ({ id, visible: true, busy: false, at: 0, every: 8, ...extra });
out.every = [null, {}, { state: 'printing' }, { state: 'ready' }, { state: 'printing', link_lost: true }, { state: 'paused' }].map(r => F.every(r));
out.pickNone = F.pick([], now);
out.pickNever = F.pick([cam('a')], now);
out.pickFirstOfNever = F.pick([cam('a', { at: now - 100000 }), cam('b')], now);
out.pickNotDue = F.pick([cam('a', { at: now - 2000, every: 3 })], now);
out.pickDue = F.pick([cam('a', { at: now - 3500, every: 3 })], now);
out.pickMostOverdue = F.pick([cam('a', { at: now - 9000 }), cam('b', { at: now - 30000 }), cam('c', { at: now - 12000 })], now);
out.pickSkipsHidden = F.pick([cam('a', { visible: false }), cam('b', { at: now - 9000 })], now);
out.pickSkipsBusy = F.pick([cam('a', { busy: true }), cam('b', { at: now - 9000 })], now);
out.pickAllHidden = F.pick([cam('a', { visible: false })], now);
out.layout = [F.layoutFor('wall', 1), F.layoutFor('cards', 9), F.layoutFor(null, 3), F.layoutFor(null, 4), F.layoutFor('', 8), F.layoutFor(undefined, 0)];
out.sayNothing = F.say(null, now);
out.sayFresh = F.say({ url: 'blob:x', kind: 'photo', okAt: now }, now);
out.sayAgo = F.say({ url: 'blob:x', kind: 'photo', okAt: now - 6000 }, now);
out.sayDemo = F.say({ url: 'blob:x', kind: 'demo', okAt: now - 6000 }, now);
out.sayStale = F.say({ url: 'blob:x', kind: 'photo', okAt: now - 40000, error: 'The camera did not answer.' }, now);
out.sayError = F.say({ url: '', error: 'This printer is not connected.' }, now);
out.sayNew = F.say({ url: '', asked: false }, now);
out.sayWaiting = F.say({ url: '', asked: true }, now);
out.failure = [
  F.failure(409, { error: 'Live pictures come from a real printer.' }), F.failure(200, { connected: false, demo: false }),
  F.failure(403, {}), F.failure(500, null), F.failure(404, { error: '   ' }),
];
process.stdout.write(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
class WhenAndWhatToShow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run([
            "node", "-e", RUNNER,
            str(ROOT / "frontend" / "twin-sure.js"),
            str(ROOT / "frontend" / "farm-cams.js")
        ],
                             capture_output=True,
                             text=True,
                             timeout=60)
        if run.returncode != 0:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_a_printing_printer_is_asked_often_an_idle_one_less_and_a_silent_one_rarely(self):
        self.assertEqual(self.out["every"], [8, 8, 3, 8, 20, 8])

    def test_nothing_is_asked_when_nothing_is_there_or_due(self):
        self.assertIsNone(self.out["pickNone"])
        self.assertIsNone(self.out["pickNotDue"])
        self.assertIsNone(self.out["pickAllHidden"])

    def test_a_printer_never_asked_goes_first_then_the_most_overdue(self):
        self.assertEqual(self.out["pickNever"], "a")
        self.assertEqual(self.out["pickFirstOfNever"], "b")
        self.assertEqual(self.out["pickDue"], "a")
        self.assertEqual(self.out["pickMostOverdue"], "b")

    def test_a_chosen_layout_stays_and_four_printers_or_more_start_as_a_wall(self):
        self.assertEqual(self.out["layout"], ["wall", "cards", "cards", "wall", "wall", "cards"])

    def test_a_card_off_screen_or_waiting_for_an_answer_is_skipped(self):
        self.assertEqual(self.out["pickSkipsHidden"], "b")
        self.assertEqual(self.out["pickSkipsBusy"], "b")

    def test_a_picture_says_how_old_it_is_and_a_demo_picture_says_it_is_not_a_photo(self):
        self.assertEqual(self.out["sayFresh"]["note"], "Picture just now")
        self.assertEqual(self.out["sayAgo"]["note"], "Picture 6 s ago")
        self.assertEqual(self.out["sayDemo"]["note"], "Demo picture, not a photo")
        self.assertFalse(self.out["sayAgo"]["stale"])

    def test_a_picture_that_stopped_coming_is_dimmed_and_says_why_and_when_it_was_taken(self):
        stale = self.out["sayStale"]
        self.assertTrue(stale["stale"])
        self.assertEqual(stale["note"], "The camera did not answer. Last picture 40 s ago.")
        self.assertEqual(stale["text"], "")

    def test_without_a_picture_the_box_says_why_in_words(self):
        self.assertEqual(self.out["sayError"]["text"], "This printer is not connected.")
        self.assertEqual(self.out["sayNew"]["text"], "No picture yet")
        self.assertEqual(self.out["sayWaiting"]["text"], "Waiting for the camera")
        self.assertEqual(self.out["sayNothing"], {"text": "", "note": "", "stale": False})

    def test_a_failure_uses_the_servers_words_and_never_invents_a_cause(self):
        self.assertEqual(self.out["failure"], [
            "Live pictures come from a real printer.", "This printer is not connected.",
            "The camera is switched off in Settings.", "The camera did not answer.",
            "The camera did not answer."
        ])


class TheCardsAndTheirFiles(unittest.TestCase):
    def text(self, *parts):
        return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")

    def test_the_script_and_style_load_after_the_ones_they_use(self):
        page = self.text("frontend", "index.html")
        scripts = re.findall(r'<script src="([^"]+)"', page)
        for before, after in (("twin-sure.js", "farm-cams.js"), ("farm.js", "farm-cams.js"),
                              ("farm-cams.js", "guide.js")):
            self.assertLess(scripts.index(before), scripts.index(after),
                            f"{before} must load before {after}")
        styles = re.findall(r'<link rel="stylesheet" href="([^"]+)"', page)
        self.assertEqual(styles.index("farm-cams.css"), styles.index("farm.css") + 1)

    def test_every_card_has_a_picture_that_opens_its_printer_and_a_name_for_a_screen_reader(self):
        part = self.text("frontend", "workshop-part5.js")
        button = re.search(r'<button type="button" class="fc-cam"[^>]*>', part)
        self.assertIsNotNone(button)
        self.assertIn('data-open="${esc(p.id)}"', button.group(0))
        self.assertIn('aria-label="Open printer ${esc(p.name)}"', button.group(0))

    def test_what_the_card_prints_about_a_spool_is_escaped(self):
        part = self.text("frontend", "workshop-part5.js")
        at = part.index("Each head with the spool it holds")
        block = part[at:at + 900]
        for field in ("d.name", "d.material", "d.status", "d.color"):
            for found in re.finditer(r"\$\{([^}]*" + re.escape(field) + r"[^}]*)\}", block):
                self.assertIn("esc(", found.group(1), found.group(0))

    def test_the_layout_choice_is_a_labelled_group_of_buttons_with_a_remembered_state(self):
        page = self.text("frontend", "index.html")
        self.assertIn('id="fc-layout" role="group" aria-label="How the printers are laid out"',
                      page)
        script = self.text("frontend", "farm-cams.js")
        self.assertIn("dejavu1.fleet.layout", script)
        self.assertIn("dejavu1.fleet.pictures", script)

    def test_the_script_has_no_inline_handler_and_never_writes_raw_text_into_the_page(self):
        script = self.text("frontend", "farm-cams.js")
        self.assertNotRegex(script, r"\bon[a-z]+\s*=")
        self.assertNotIn("innerHTML", script)

    def test_a_picture_is_one_still_asked_for_when_due_never_a_stream(self):
        script = self.text("frontend", "farm-cams.js")
        self.assertIn("/api/camera/snapshot", script)
        self.assertNotIn("/api/camera/live", script)
        self.assertNotIn("/api/camera/stream", script)

    def test_the_online_demo_answers_a_snapshot_with_a_drawing_labelled_as_simulated(self):
        demo = self.text("frontend", "app-demo.js")
        self.assertIn("function tourCameraFrame", demo)
        self.assertIn("SIMULATED FRAME", demo)
        self.assertIn("/api/camera/snapshot", self.text("frontend", "app.js"))


if __name__ == "__main__":
    unittest.main()

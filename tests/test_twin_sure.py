"""
The twin's one quiet line (frontend/twin-sure.js): where what it draws comes from and how old the reading is.
The file is pure, so it runs here in Node with a table of printer states; every phrase has to be a fact the page holds
(a link that dropped, a printer that is not homed, a file read from the printer or from this computer's copy).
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
const ctx = { window: {}, console, Math };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + '\n;this.T = TwinSure;', ctx);
const T = ctx.T, out = {};
const real = (extra = {}) => ({ real: true, state: 'printing', position_source: 'live', reading_age_s: 0.3, ...extra });
const follow = (extra = {}) => ({ play: 751, total: 3060, live: true, error_mm: 0.04, offPath: false, paused: false, ...extra });
out.practice = T.say({ state: 'printing' }, {});
out.nothing = [T.say(null), T.say(undefined), T.say('x')];
out.lost = [T.say({ real: true, link_lost: true }, { quietFor: 14 }), T.say({ real: true, link_lost: true }, {})];
out.live = T.say(real({ state: 'idle' }), { posKind: 'exact', layers: 'none' });
out.commanded = T.say(real({ state: 'idle', position_source: 'commanded' }), { posKind: 'exact' });
out.following = T.say(real(), { posKind: 'exact', follow: follow(), layers: 'file' });
out.followingClose = T.say(real(), { posKind: 'exact', follow: follow({ error_mm: 0.02 }), layers: 'file' });
out.followingNoLive = T.say(real(), { posKind: 'exact', follow: follow({ live: false }), layers: 'file' });
out.offPath = T.say(real(), { posKind: 'exact', follow: follow({ offPath: true }), layers: 'file' });
out.paused = T.say(real({ state: 'paused' }), { posKind: 'exact', follow: follow({ paused: true }), layers: 'file' });
out.homing = T.say(real({ state: 'idle' }), { posKind: 'homing' });
out.last = T.say(real({ state: 'idle' }), { posKind: 'last' });
out.unknown = T.say(real({ state: 'idle' }), { posKind: 'unknown' });
out.copy = T.say(real(), { posKind: 'exact', layers: 'copy' });
out.loading = T.say(real(), { posKind: 'exact', layers: 'loading' });
out.longFile = T.say(real(), { posKind: 'exact', layers: 'file', simplified: true });
out.loadingBig = T.say(real(), { posKind: 'exact', layers: 'loading', layersWhy: 'the printer’s copy is 812 MB and is still being read (41 %)' });
out.outline = T.say(real(), { posKind: 'exact', layers: 'outline', layersWhy: 'the printer has not sent it yet' });
out.quiet = T.say(real({ reading_age_s: 9.4 }), { posKind: 'exact', layers: 'file' });
out.quietWhileIdle = T.say(real({ state: 'idle', reading_age_s: 9.4 }), { posKind: 'exact' });
out.direct = T.say(real({ reading_directly: true }), { posKind: 'exact', layers: 'file' });
out.layersHiddenWhenIdle = T.say(real({ state: 'idle' }), { posKind: 'exact', layers: 'file' });
out.ago = [0, 1.4, 1.6, 6, 89, 91, 3000, 7200, -1, NaN, null].map(v => T.ago(v));
out.clock = [0, 59.6, 61, 3599, 3600, 3725].map(v => T.clock(v));
process.stdout.write(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
class TwinSaysWhereItsPictureComesFrom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(["node", "-e", RUNNER,
                                 str(ROOT / "frontend/twin-sure.js")],
                                capture_output=True,
                                text=True,
                                timeout=60,
                                check=True)
        cls.out = json.loads(result.stdout)

    def text(self, key):
        return self.out[key]["text"]

    def test_a_practice_printer_says_it_is_a_simulation(self):
        self.assertEqual(self.text("practice"),
                         "A practice printer: the simulation drives everything shown")
        self.assertEqual(self.out["practice"]["kind"], "ok")

    def test_nothing_is_said_without_a_state(self):
        self.assertEqual(self.out["nothing"], [None, None, None])

    def test_a_dropped_link_says_it_shows_the_last_reading_and_how_old_it_is(self):
        timed, untimed = self.out["lost"]
        self.assertEqual(timed["text"], "No live link: showing the last reading, from 14 s ago")
        self.assertEqual(untimed["text"], "No live link: showing the last reading")
        self.assertEqual((timed["kind"], untimed["kind"]), ("warn", "warn"))

    def test_an_idle_printer_shows_its_live_position_and_how_fresh_that_is(self):
        self.assertEqual(self.text("live"), "Head: the printer’s live position · Reading: just now")
        self.assertEqual(self.out["live"]["kind"], "ok")

    def test_a_position_that_was_only_commanded_is_not_called_live(self):
        self.assertIn("the last place it was told to go, no live position reported",
                      self.text("commanded"))

    def test_following_the_file_says_where_in_it_and_how_close(self):
        self.assertEqual(
            self.text("following"),
            "Head: in step with the file, 12:31 of 51:00 (within 0.1 mm) · Layers: the printer’s "
            "own file · Reading: just now"
        )
        self.assertIn("(within 0.1 mm)", self.text("followingClose"))
        self.assertEqual(self.out["following"]["kind"], "ok")

    def test_following_without_a_live_position_says_so(self):
        self.assertIn("following the file from where the printer reads, 12:31 of 51:00",
                      self.text("followingNoLive"))

    def test_a_move_outside_the_file_and_a_pause_are_warnings(self):
        self.assertIn("a move outside the file", self.text("offPath"))
        self.assertEqual(self.out["offPath"]["kind"], "warn")
        self.assertIn("paused at 12:31 of 51:00 of the file", self.text("paused"))
        self.assertEqual(self.out["paused"]["kind"], "warn")

    def test_homing_and_an_unhomed_printer_are_said_in_words(self):
        self.assertIn("the motion the printer reports while it homes", self.text("homing"))
        self.assertIn("where it was last seen, not homed", self.text("last"))
        self.assertIn("place unknown, not homed", self.text("unknown"))
        self.assertEqual((self.out["last"]["kind"], self.out["unknown"]["kind"]), ("warn", "warn"))
        self.assertEqual(self.out["homing"]["kind"], "ok")

    def test_the_layers_say_whose_file_they_came_from(self):
        self.assertIn("Layers: this computer’s copy of the file", self.text("copy"))
        self.assertIn("Layers: still being read", self.text("loading"))
        self.assertIn("Layers: the printer’s own file, simplified because it is so long",
                      self.text("longFile"))
        self.assertIn("Layers: the printer’s copy is 812 MB and is still being read (41 %)",
                      self.text("loadingBig"))
        self.assertIn("Layers: outlines only (the printer has not sent it yet)",
                      self.text("outline"))
        self.assertEqual(self.out["outline"]["kind"], "warn")

    def test_layers_are_not_mentioned_when_nothing_is_printing(self):
        self.assertNotIn("Layers", self.text("layersHiddenWhenIdle"))

    def test_a_quiet_reading_is_said_only_while_printing(self):
        self.assertIn("Reading: no new reading for 9 s", self.text("quiet"))
        self.assertEqual(self.out["quiet"]["kind"], "warn")
        self.assertIn("Reading: 9 s ago", self.text("quietWhileIdle"))
        self.assertEqual(self.out["quietWhileIdle"]["kind"], "ok")

    def test_a_printer_asked_directly_says_its_updates_stopped(self):
        self.assertIn("Reading: asked directly, its updates stopped", self.text("direct"))

    def test_ages_and_clocks_are_whole_numbers(self):
        self.assertEqual(self.out["ago"], [
            "just now", "just now", "2 s ago", "6 s ago", "89 s ago", "2 min ago", "50 min ago",
            "2 h ago", "", "", ""
        ])
        self.assertEqual(self.out["clock"], ["0:00", "1:00", "1:01", "59:59", "1:00:00", "1:02:05"])

    def test_every_part_is_listed_for_the_card_and_the_tests(self):
        parts = [p["part"] for p in self.out["following"]["parts"]]
        self.assertEqual(parts, ["Head", "Layers", "Reading"])


if __name__ == "__main__":
    unittest.main()


class NothingMovesBeforeThePrinterDoes(unittest.TestCase):
    """The picture follows the printer's readings. The Feed button used to start a feed in the picture by itself."""

    def frontend(self):
        return {
            p.name: p.read_text(encoding="utf-8", errors="replace")
            for p in sorted((ROOT / "frontend").glob("*.js"))
        }

    def test_no_script_pre_animates_a_feed(self):
        for name, text in self.frontend().items():
            self.assertNotIn("twinFeed", text, name)

    def test_the_twin_offers_no_way_to_start_a_feed_from_outside(self):
        text = (ROOT / "frontend" / "twin3d.js").read_text(encoding="utf-8")
        api = text[text.index("fxInfo()"):]
        self.assertIsNone(re.search(r"\n\s+feed\s*[(:]", api), "Twin3D has a public feed()")

    def test_the_feed_button_only_sends_the_command(self):
        text = (ROOT / "frontend" / "printer-extras.js").read_text(encoding="utf-8")
        at = text.index("querySelectorAll('[data-feed]')")
        handler = text[at:at + 700]
        self.assertIn("runCommand(", handler)
        self.assertIn("/api/printer/control/feed", handler)
        self.assertNotIn("Workshop.", handler)

    def test_every_row_of_the_table_names_a_test_that_exists(self):
        doc = (ROOT / "docs" / "evidence" / "record.md").read_text(encoding="utf-8")
        start = doc.index("### What moves in the 3D twin, and what drives it")
        section = doc[start:doc.index("\n## ", start)]
        rows = [line for line in section.splitlines() if line.startswith("|") and "tests/" in line]
        self.assertGreaterEqual(len(rows), 8)
        for row in rows:
            for file in re.findall(r"`tests/(test_\w+\.py)`", row):
                source = (ROOT / "tests" / file).read_text(encoding="utf-8")
                for name in re.findall(r"`(test_\w+)`", row):
                    self.assertIn(f"def {name}(", source, f"{file}: no test called {name}")

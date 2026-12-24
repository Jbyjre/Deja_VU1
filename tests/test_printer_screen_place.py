"""The Printer screen page (frontend/screen-setup.js, #tab-screen): its place in
the sidebar, its steps, the offer on Overview, and that it asks the server
nothing until it is opened."""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from frontend_parts import flat

FRONTEND = ROOT / "frontend"
PAGE = (FRONTEND / "index.html").read_text(encoding="utf-8")
SCRIPT = (FRONTEND / "screen-setup.js").read_text(encoding="utf-8")


class PlaceCase(unittest.TestCase):
    def test_the_place_has_its_own_panel_script_and_style(self):
        self.assertIn('<section id="tab-screen" class="tab-panel" data-mode="wait" hidden>', PAGE)
        self.assertIn('<script src="screen-setup.js"></script>', PAGE)
        self.assertIn('<link rel="stylesheet" href="screen-setup.css">', PAGE)
        self.assertLess(PAGE.index('src="screen-looks.js"'), PAGE.index('src="screen-setup.js"'))

    def test_it_is_in_the_sidebar_the_phone_menu_search_and_the_assistant(self):
        rail = (FRONTEND / "rail.js").read_text(encoding="utf-8")
        self.assertIn("{ id: 'screen', label: 'Printer screen', group: 'main' }", rail)
        self.assertIn("['screen', 'Printer screen', 'screen', 'screen', null]", rail)
        self.assertRegex(PAGE, r'data-tab="screen" data-dest="screen"')
        self.assertIn("'tab:screen'", (FRONTEND / "finder.js").read_text(encoding="utf-8"))
        assistant = flat((ROOT / "backend" / "assistant_tools.py").read_text(encoding="utf-8"))
        self.assertIn('"printer_screen": ("screen"', assistant)
        self.assertRegex(assistant, r'PLACES = \([^)]*"screen"\)')

    def test_four_steps_each_with_a_mark_and_one_main_button(self):
        panel = PAGE[PAGE.index('<section id="tab-screen"'):PAGE.index('<section id="tab-studio"')]
        steps = re.findall(r'<li class="ps-step card liquid-glass" id="(ps-step-[a-z]+)"', panel)
        self.assertEqual(steps,
                         ["ps-step-printer", "ps-step-root", "ps-step-files", "ps-step-password"])
        self.assertEqual(panel.count('class="ps-mark"'), 4)
        self.assertEqual(panel.count("btn primary"), 1)
        self.assertIn(">Put it on my printer<", panel)
        self.assertIn("How to get Snapmaker's screen back", panel)
        # no inline handlers (tests/test_security.py)
        self.assertNotRegex(panel, r"\son[a-z]+=")
        # no terminal commands on the main path
        self.assertNotIn("terminal", panel.lower())

    def test_the_password_is_never_kept_in_the_browser(self):
        self.assertNotRegex(SCRIPT, r"store\.set\([^)]*password", "the password is never saved")
        self.assertNotIn("localStorage", SCRIPT)
        self.assertIn(
            'autocomplete="off"',
            PAGE[PAGE.index('id="ps-password"') - 200:PAGE.index('id="ps-password"') + 200])

    def test_the_settings_card_links_here_instead_of_doing_its_own_install(self):
        self.assertIn('href="#/screen" id="slk-setup"', PAGE)
        looks = (FRONTEND / "screen-looks.js").read_text(encoding="utf-8")
        self.assertNotIn("drawInstall", looks)
        self.assertNotIn("/api/on-printer/install", looks)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class StartUpCase(unittest.TestCase):
    """Runs the script in Node with a tiny stand-in page: nothing is asked of the
    server until the place opens."""

    RUNNER = r"""
const fs = require('fs'), vm = require('vm');
const calls = [];
const nodes = {};
const node = id => nodes[id] || (nodes[id] = {
  id, hidden: id === 'tab-screen', value: '', dataset: {}, style: {}, type: 'password', textContent: '', innerHTML: '',
  addEventListener() {}, setAttribute() {}, querySelector() { return null; }, focus() {}, select() {}, prepend(c) { this.kids = (this.kids || []).concat(c); },
  closest() { return null; }, scrollIntoView() {}, get parentElement() { return node(id + '-parent'); }
});
const listeners = {};
const ctx = {
  calls, nodes, listeners, console,
  setTimeout: () => 0, clearTimeout() {},
  getJSON: async url => { calls.push(['GET', url]); return { this_computer: true, files: true, ssh: true, address: '', printer: false, root_access: false }; },
  postJSON: async (url, body) => { calls.push(['POST', url]); return { ok: true, body: { job: { state: 'running' } } }; },
  esc: s => String(s), demoOn: false,
  store: { m: {}, get(k) { return this.m[k] || null; }, set(k, v) { this.m[k] = String(v); } },
  I18n: { t: s => s },
  location: { hash: '' },
  document: {
    readyState: 'complete', visibilityState: 'visible', body: { dataset: { tab: 'overview' } },
    documentElement: { classList: { contains: () => false } },
    getElementById: id => (['ps-offer'].includes(id) && !nodes[id] ? null : node(id)),
    querySelectorAll: () => [], addEventListener() {},
    createElement: () => ({ dataset: {}, setAttribute() {}, addEventListener() {}, remove() {} })
  }
};
ctx.window = { addEventListener: (n, f) => { (listeners[n] = listeners[n] || []).push(f); } };
ctx.window.window = ctx.window;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[process.argv.length - 1], 'utf8'), ctx);
const out = { atStart: calls.length };
const fire = (n, detail) => (listeners[n] || []).forEach(f => f({ detail }));
fire('dv-state', { real: true, state: 'standby' });
setImmediate(() => {
  out.offered = !!(nodes['tab-overview'] && nodes['tab-overview'].kids);
  fire('dv-state', { real: true, link_lost: true });
  fire('dv-tab', { tab: 'screen' });
  setImmediate(() => {
    out.afterOpen = calls.map(c => c.join(' '));
    console.log(JSON.stringify(out));
  });
});
"""

    def test_nothing_is_asked_at_start_up_and_opening_reads_the_steps(self):
        got = subprocess.run(["node", "-e", self.RUNNER, "--",
                              str(FRONTEND / "screen-setup.js")],
                             stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,
                             universal_newlines=True,
                             timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr)
        out = json.loads(got.stdout.strip().splitlines()[-1])
        self.assertEqual(out["atStart"], 0)
        self.assertTrue(out["offered"], "a connected real printer gets the one offer on Overview")
        self.assertEqual(out["afterOpen"], ["GET /api/on-printer", "GET /api/printer-screen"])


MODES = r"""
const fs = require('fs'), vm = require('vm');
const answers = JSON.parse(process.argv[process.argv.length - 2]);
const live = Object.assign({}, answers['/api/on-printer']);
const calls = [], nodes = {}, listeners = {};
const node = id => nodes[id] || (nodes[id] = {
  id, hidden: false, disabled: false, value: '', dataset: {}, style: {}, textContent: '', innerHTML: '',
  classList: { toggle() {}, add() {}, remove() {}, contains: () => false },
  addEventListener(type, fn) { (this.handlers = this.handlers || {})[type] = fn; },
  setAttribute() {}, querySelector() { return null; }, focus() {}, select() {}, scrollIntoView() {}
});
const ctx = {
  console, setTimeout: () => 0, clearTimeout() {}, demoOn: false, esc: s => String(s), api: u => u,
  getJSON: async url => {
    calls.push('GET ' + url);
    const path = url.split('?')[0];
    if (path === '/api/on-printer') return Object.assign({}, live);
    if (!(path in answers)) throw new Error('no answer');
    return answers[path];
  },
  postJSON: async (url, body) => {
    calls.push('POST ' + url + ' ' + JSON.stringify(body));
    if (url === '/api/on-printer/stay') { live.stays = body.stay; live.boot_file = body.stay; return { ok: true, body: Object.assign({}, live, { said: 'said it' }) }; }
    if (url === '/api/on-printer/screen') { live.screen = body.screen; return { ok: true, body: Object.assign({}, live) }; }
    return { ok: true, body: answers['POST ' + url] || {} };
  },
  store: { m: {}, get(k) { return this.m[k] || null; }, set(k, v) { this.m[k] = String(v); } },
  I18n: { t: s => s }, location: { hash: '' },
  document: {
    readyState: 'complete', visibilityState: 'visible', body: { dataset: { tab: 'screen' } },
    documentElement: { classList: { contains: () => false } },
    getElementById: id => node(id), querySelectorAll: () => [], addEventListener() {},
    createElement: () => ({ dataset: {}, setAttribute() {}, addEventListener() {}, remove() {} })
  }
};
ctx.window = { addEventListener: (n, f) => { (listeners[n] = listeners[n] || []).push(f); } };
ctx.window.window = ctx.window;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[process.argv.length - 1], 'utf8'), ctx);
const tick = () => new Promise(r => setImmediate(r));
const pick = id => ({ hidden: node(id).hidden, disabled: node(id).disabled, text: node(id).textContent });
const snap = () => ({
  mode: node('tab-screen').dataset.mode, banner: pick('ps-banner'), here: pick('ps-here'), now: pick('ps-here-now'),
  after: pick('ps-here-after'), say: pick('ps-here-say'), sw: pick('ps-here-switch'), stay: pick('ps-here-stay'),
  good: pick('ps-here-good'), note: pick('ps-here-note'), try: pick('ps-try'), once: pick('ps-try-once'),
  problem: pick('ps-here-problem'), problemText: node('ps-here-problem-text').textContent, last: pick('ps-now')
});
(async () => {
  for (let i = 0; i < 6; i++) await tick();
  const out = { start: snap() };
  for (const [name, id] of [['switch', 'ps-here-switch'], ['stay', 'ps-here-stay'], ['good', 'ps-here-good']]) {
    if (node(id).handlers && node(id).handlers.click && !node(id).disabled) {
      await node(id).handlers.click();
      for (let i = 0; i < 4; i++) await tick();
      out[name] = snap();
    }
  }
  out.calls = calls;
  console.log(JSON.stringify(out));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class PlacesCase(unittest.TestCase):
    """The page in the three places it can run: on the computer, on the printer
    itself, on another device."""

    def run_page(self, answers):
        got = subprocess.run(
            ["node", "-e", MODES, "--", json.dumps(answers), str(FRONTEND / "screen-setup.js")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=60,
        )
        self.assertEqual(got.returncode, 0, got.stderr)
        return json.loads(got.stdout.strip().splitlines()[-1])

    ON_PRINTER = {
        "on_printer": True, "screen_installed": True, "screen": "snapmaker", "files": True,
        "stays": False, "boot_file": False, "printer_keeps": False,
        "why": "asked for from Deja Vu1's phone page",
        "last_problem": "2026-12-21 10:05:00  poller: OSError: newer"
    }

    def test_on_the_printer_itself_the_page_has_real_controls_and_never_says_it_needs_a_computer(
            self):
        out = self.run_page({"/api/printer-screen": {"this_computer": False, "on_printer": True},
                             "/api/on-printer": self.ON_PRINTER})
        start = out["start"]
        self.assertEqual(start["mode"], "printer")
        self.assertTrue(start["banner"]["hidden"], "no dead-end banner on the printer's own copy")
        self.assertFalse(start["here"]["hidden"])
        self.assertIn("Snapmaker", start["now"]["text"])
        self.assertIn("asked for from Deja Vu1's phone page", start["now"]["text"],
                      "the reason is shown")
        self.assertIn("does not start by itself", start["after"]["text"])
        self.assertEqual(start["sw"]["text"],
                         "Show Deja Vu1\u2019s screen".replace("\\u2019", "\u2019"))
        self.assertEqual(start["stay"]["text"], "Keep Deja Vu1\u2019s screen after restarts")
        self.assertFalse(start["sw"]["disabled"])
        self.assertFalse(start["stay"]["disabled"])
        self.assertFalse(start["problem"]["hidden"])
        self.assertIn("poller", start["problemText"])
        for words in (start["banner"]["text"], start["say"]["text"], start["now"]["text"],
                      start["after"]["text"]):
            self.assertNotIn("computer", words.lower().replace("computer deja vu1 runs on", ""))

    def test_the_buttons_on_the_printer_do_what_they_say_and_the_box_follows(self):
        out = self.run_page({"/api/printer-screen": {"this_computer": False, "on_printer": True},
                             "/api/on-printer": self.ON_PRINTER})
        self.assertIn('POST /api/on-printer/screen {"screen":"deja_vu1"}', out["calls"])
        self.assertIn('POST /api/on-printer/stay {"stay":true}', out["calls"])
        self.assertIn("Deja Vu1\u2019s screen.", out["switch"]["now"]["text"])
        self.assertEqual(out["switch"]["sw"]["text"], "Show Snapmaker\u2019s screen")
        self.assertIn("starts again by itself", out["stay"]["after"]["text"])
        self.assertEqual(out["stay"]["stay"]["text"], "Stop starting after restarts")
        self.assertEqual(out["stay"]["note"]["text"], "said it",
                         "the printer's own sentence is shown")
        # "for good" stops it starting after a restart, then shows Snapmaker's screen
        self.assertIn('POST /api/on-printer/stay {"stay":false}', out["calls"])
        self.assertEqual(out["good"]["mode"], "printer")
        self.assertIn("Snapmaker", out["good"]["now"]["text"])
        self.assertIn("does not start by itself", out["good"]["after"]["text"])

    def test_a_start_up_file_the_printer_may_not_keep_is_not_called_a_promise(self):
        out = self.run_page({
            "/api/printer-screen": {"this_computer": False, "on_printer": True},
            "/api/on-printer": dict(self.ON_PRINTER, boot_file=True, printer_keeps=False)
        })
        self.assertIn("may not keep it", out["start"]["after"]["text"])

    def test_a_printer_copy_without_the_screen_files_cannot_start_a_screen_it_does_not_have(self):
        out = self.run_page({"/api/printer-screen": {"this_computer": False, "on_printer": True},
                             "/api/on-printer": dict(self.ON_PRINTER, files=False)})
        self.assertTrue(out["start"]["sw"]["disabled"])
        self.assertTrue(out["start"]["stay"]["disabled"])

    def test_on_another_device_the_page_says_what_works_from_there(self):
        out = self.run_page({"/api/printer-screen": {"this_computer": False, "on_printer": False}})
        start = out["start"]
        self.assertEqual(start["mode"], "other")
        self.assertFalse(start["banner"]["hidden"])
        self.assertIn("computer Deja Vu1 runs on", start["banner"]["text"])
        self.assertIn("password", start["banner"]["text"])
        self.assertIn("Watching the screen", start["banner"]["text"])
        self.assertNotIn("can only look", start["banner"]["text"])
        self.assertTrue(start["here"]["hidden"])

    def test_on_the_computer_the_main_button_keeps_it_and_a_lost_install_is_named(self):
        base = {
            "this_computer": True, "on_printer": False, "files": True, "ssh": True,
            "address": "192.168.1.60", "printer": True, "root_access": True, "known": True
        }
        out = self.run_page({"/api/printer-screen": dict(base, phone_page=True, last={
            "now": "Deja Vu1's screen.", "after": "Deja Vu1's screen.", "phone": True})})
        self.assertEqual(out["start"]["mode"], "computer")
        self.assertIn("running on the printer right now, and starts again after restarts",
                      out["start"]["last"]["text"])
        self.assertTrue(out["start"]["banner"]["hidden"])
        self.assertEqual(out["start"]["try"]["text"], "Put it on my printer")
        lost = self.run_page({"/api/printer-screen": dict(base, phone_page=False, last={
            "now": "Deja Vu1's screen.", "after": "Deja Vu1's screen.", "phone": True})})
        self.assertFalse(lost["start"]["banner"]["hidden"])
        self.assertIn("isn\u2019t running there now", lost["start"]["banner"]["text"])
        self.assertEqual(lost["start"]["try"]["text"], "Put it back on my printer")
        # a page put there without the phone page cannot tell, so it says
        # nothing it does not know
        quiet = self.run_page({"/api/printer-screen": dict(base, phone_page=False, last={
            "now": "Deja Vu1's screen.", "after": "Deja Vu1's screen.", "phone": False})})
        self.assertTrue(quiet["start"]["banner"]["hidden"])

    def test_the_main_button_runs_keep_and_the_small_one_runs_try(self):
        source = SCRIPT
        self.assertRegex(source,
                         r"el\('ps-try'\)\.addEventListener\('click', \(\) => run\('keep'\)\)")
        self.assertRegex(source,
                         r"el\('ps-try-once'\)\.addEventListener\('click', \(\) => run\('try'\)\)")


if __name__ == "__main__":
    unittest.main()

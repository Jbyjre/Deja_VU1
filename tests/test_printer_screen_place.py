"""
The Printer screen place (frontend/screen-setup.js, the #tab-screen panel): its own place in the sidebar, the steps it
shows, the one offer on Overview, and that it asks the server nothing until it is opened.

    python3 -m unittest tests.test_printer_screen_place
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
PAGE = (FRONTEND / "index.html").read_text(encoding="utf-8")
SCRIPT = (FRONTEND / "screen-setup.js").read_text(encoding="utf-8")


class PlaceCase(unittest.TestCase):
    def test_the_place_has_its_own_panel_script_and_style(self):
        self.assertIn('<section id="tab-screen" class="tab-panel" hidden>', PAGE)
        self.assertIn('<script src="screen-setup.js"></script>', PAGE)
        self.assertIn('<link rel="stylesheet" href="screen-setup.css">', PAGE)
        self.assertLess(PAGE.index('src="screen-looks.js"'), PAGE.index('src="screen-setup.js"'))

    def test_it_is_in_the_sidebar_the_phone_menu_search_and_the_assistant(self):
        rail = (FRONTEND / "rail.js").read_text(encoding="utf-8")
        self.assertIn("{ id: 'screen', label: 'Printer screen', group: 'main' }", rail)
        self.assertIn("['screen', 'Printer screen', 'screen', 'screen', null]", rail)
        self.assertRegex(PAGE, r'data-tab="screen" data-dest="screen"')
        self.assertIn("'tab:screen'", (FRONTEND / "finder.js").read_text(encoding="utf-8"))
        assistant = (ROOT / "backend" / "ai_assistant_part1.py").read_text(encoding="utf-8")
        self.assertIn('"printer_screen": ("screen"', assistant)
        self.assertRegex(assistant, r'PLACES = \([^)]*"screen"\)')

    def test_four_steps_each_with_a_mark_and_one_main_button(self):
        panel = PAGE[PAGE.index('<section id="tab-screen"'):PAGE.index('<section id="tab-studio"')]
        steps = re.findall(r'<li class="ps-step card liquid-glass" id="(ps-step-[a-z]+)"', panel)
        self.assertEqual(steps, ["ps-step-printer", "ps-step-root", "ps-step-files", "ps-step-password"])
        self.assertEqual(panel.count('class="ps-mark"'), 4)
        self.assertEqual(panel.count("btn primary"), 1)
        self.assertIn(">Put it on my printer<", panel)
        self.assertIn("How to get Snapmaker's screen back", panel)
        self.assertNotRegex(panel, r"\son[a-z]+=")                     # no inline handlers (tests/test_security.py)
        self.assertNotIn("terminal", panel.lower())                     # no terminal commands on the main path

    def test_the_password_is_never_kept_in_the_browser(self):
        self.assertNotRegex(SCRIPT, r"store\.set\([^)]*password", "the password is never saved")
        self.assertNotIn("localStorage", SCRIPT)
        self.assertIn('autocomplete="off"', PAGE[PAGE.index('id="ps-password"') - 200:PAGE.index('id="ps-password"') + 200])

    def test_the_settings_card_links_here_instead_of_doing_its_own_install(self):
        self.assertIn('href="#/screen" id="slk-setup"', PAGE)
        looks = (FRONTEND / "screen-looks.js").read_text(encoding="utf-8")
        self.assertNotIn("drawInstall", looks)
        self.assertNotIn("/api/on-printer/install", looks)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class StartUpCase(unittest.TestCase):
    """Runs the script in Node with a tiny stand-in page: nothing is asked of the server until the place opens."""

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
out.offered = !!(nodes['tab-overview'] && nodes['tab-overview'].kids);
fire('dv-state', { real: true, link_lost: true });
fire('dv-tab', { tab: 'screen' });
setImmediate(() => {
  out.afterOpen = calls.map(c => c.join(' '));
  console.log(JSON.stringify(out));
});
"""

    def test_nothing_is_asked_at_start_up_and_opening_reads_the_steps(self):
        got = subprocess.run(["node", "-e", self.RUNNER, "--", str(FRONTEND / "screen-setup.js")],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr)
        out = json.loads(got.stdout.strip().splitlines()[-1])
        self.assertEqual(out["atStart"], 0)
        self.assertTrue(out["offered"], "a connected real printer gets the one offer on Overview")
        self.assertEqual(out["afterOpen"], ["GET /api/printer-screen"])


if __name__ == "__main__":
    unittest.main()

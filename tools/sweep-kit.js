// Shared by tools/button-sweep.js and tools/settings-check.js: a Chromium, a
// server on a scratch data folder, the places in the sidebar and a dashboard
// opened with demo data. Needs Playwright for Node and a Chromium
// (DEJAVU_BROWSER names the file).
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');

function findChromium(playwright) {
  const candidates = [
    process.env.DEJAVU_BROWSER,
    '/usr/bin/chromium',
    '/opt/pw-browsers/chromium',
    '/usr/bin/chromium-browser'
  ];
  try {
    candidates.push(playwright.chromium.executablePath());
  } catch (e) {
    /* no bundled browser */
  }

  return candidates.find(p => p && fs.existsSync(p)) || null;
}

// The parts of Settings, in the order of its list.
const SETTINGS_SECTIONS = (
  'connection look prefs phone security alerts ' + 'tester updates plugins yours advanced help'
).split(' ');

// The places in the sidebar, read from frontend/rail.js: id, words and the tab
// each opens.
function readPlaces() {
  const src = fs.readFileSync(path.join(ROOT, 'frontend', 'rail.js'), 'utf8');
  const block = src.slice(
    src.indexOf('const DEST = ['),
    src.indexOf('].map(([id, label, place, tab, part, sep, hide])')
  );
  const rows = [...block.matchAll(/\['([a-z]+)',\s*'([^']+)',\s*'([a-z]+)',\s*'([a-z]+)'/g)];
  return rows.map(m => ({ id: m[1], label: m[2], tab: m[4] }));
}

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

function healthy(url) {
  return new Promise(resolve => {
    http
      .get(url, res => {
        res.resume();
        resolve(res.statusCode === 200);
      })
      .on('error', () => resolve(false));
  });
}

// What a check starts ends with it, also when the check is stopped halfway.
function begin(...what) {
  const child = spawn(...what);
  const end = () => child.kill();
  process.on('exit', end);
  for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.once(signal, () => process.exit(1));
  child.on('exit', () => process.off('exit', end));
  return child;
}

// A server on a free port with a scratch data folder, so a sweep doesn't touch
// your settings.
async function startServer() {
  const port = await freePort();
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-sweep-'));
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: data,
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0'
  };
  const child = begin('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    if (await healthy(base + '/api/health')) return { base, child, data };
    await new Promise(r => setTimeout(r, 200));
  }
  child.kill();
  throw new Error('The server did not answer /api/health within 20 seconds');
}

function loadPlaywright() {
  try {
    return require('playwright');
  } catch (e) {
    console.log('Playwright for Node is not installed: nothing was checked.');
    process.exit(2);
  }

  return null;
}

/* A browser and a context at the given width with setup marked as seen. */
async function openBrowser(playwright, width, extra = {}) {
  const exe = findChromium(playwright);
  const browser = await playwright.chromium.launch({
    executablePath: exe || undefined,
    args: ['--no-sandbox'],
    // Playwright hides scroll bars; a Mac with a mouse shows them.
    ignoreDefaultArgs: ['--hide-scrollbars']
  });
  const context = await browser.newContext({
    viewport: { width, height: width <= 720 ? 844 : 900 },
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    ...extra
  });

  await context.addInitScript(() => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
    } catch (e) {
      /* storage refused */
    }
    // A browser without a window can't show its list of USB devices, and the
    // page would wait for an answer: play somebody who closed that list.
    if (navigator.serial)
      navigator.serial.requestPort = () =>
        Promise.reject(new DOMException('No port selected by the user.', 'NotFoundError'));
  });

  return { browser, context };
}

// The online demo: the page files on their own, as the public site has them.
async function startSite() {
  const port = await freePort();
  const child = begin(
    'python3',
    ['-m', 'http.server', String(port), '--bind', '127.0.0.1', '-d', path.join(ROOT, 'frontend')],
    { stdio: 'ignore' }
  );
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 40; i++) {
    if (await fetch(base + '/versions.json').catch(() => null)) return { child, base };
    await new Promise(r => setTimeout(r, 250));
  }
  child.kill();
  throw new Error('The web server for the online demo did not start');
}

// A stand-in printer (tests/fake_moonraker_serve.py), added to the server and
// connected. stop() is a printer that is switched off.
async function addPrinter(base, name, through = url => url) {
  const child = begin('python3', [path.join(ROOT, 'tests', 'fake_moonraker_serve.py'), '0'], {
    cwd: ROOT,
    stdio: ['pipe', 'pipe', 'ignore']
  });
  const url = await new Promise((resolve, reject) => {
    child.stdout.once('data', d => resolve(String(d).trim()));
    child.once('error', reject);
  });
  const res = await fetch(base + '/api/fleet/registry', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, moonraker_url: await through(url) })
  });
  if (!res.ok) throw new Error(`${name} was not added: ${await res.text()}`);
  for (let i = 0; i < 40; i++) {
    const c = await fetch(base + '/api/connection').then(r => r.json());
    if (c.connected) break;
    await new Promise(r => setTimeout(r, 250));
  }
  return { stop: () => child.kill() };
}

// The dashboard with demo data on (the switch is remembered, so a reload keeps
// it). demo: false leaves it off, 'site' opens the online demo.
async function openDashboard(page, base, demo = true) {
  await page.goto(base + (demo === 'site' ? '/?demo' : '/?dashboard'), { waitUntil: 'load' });
  await page.waitForSelector('body[data-tab]', { timeout: 15000 });
  await page.keyboard.press('Escape');
  if (demo !== true) return page.waitForTimeout(1500);
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) t.click();
  });
  await page.waitForTimeout(800);
}

module.exports = {
  ROOT,
  SETTINGS_SECTIONS,
  findChromium,
  readPlaces,
  freePort,
  healthy,
  startServer,
  startSite,
  loadPlaywright,
  openBrowser,
  addPrinter,
  openDashboard
};

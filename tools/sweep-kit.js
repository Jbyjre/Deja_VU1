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
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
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
  });

  return { browser, context };
}

// Open the dashboard and turn demo data on (the switch is remembered, so a
// reload keeps it).
async function openDashboard(page, base) {
  await page.goto(base + '/?dashboard', { waitUntil: 'load' });
  await page.waitForSelector('body[data-tab]', { timeout: 15000 });
  await page.keyboard.press('Escape');
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) t.click();
  });
  await page.waitForTimeout(800);
}

module.exports = {
  ROOT,
  findChromium,
  readPlaces,
  freePort,
  healthy,
  startServer,
  loadPlaywright,
  openBrowser,
  openDashboard
};

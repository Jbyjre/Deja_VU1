// Shared helpers for the marketing pictures (tools/marketing-images/README.md).
// startApp() runs the real app on a spare port with demo data in a temporary folder; openPage() opens it in Chromium
// and hides the labels that explain demo data. The three printers carry owner-style names (app_for_pictures.py).
// The app itself is never changed.
'use strict';
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const root = path.resolve(__dirname, '../..');
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

const browserPath = () =>
  [process.env.DEJAVU_BROWSER, '/opt/pw-browsers/chromium', '/usr/bin/chromium']
    .filter(Boolean)
    .find(p => fs.existsSync(p));

async function startApp(port, { engine = false } = {}) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-marketing-'));
  const base = `http://127.0.0.1:${port}`;
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: path.join(tmp, 'data'),
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0'
  };

  if (engine) {
    // The Slicer shows a model on the plate only when an engine is installed; the stand-in engine slices nothing real.
    const dir = path.join(tmp, 'engine');
    execFileSync(
      'python3',
      [path.join(root, 'tools', 'stand-in-engine.py'), '--make-engine', dir],
      { stdio: 'ignore' }
    );
    env.DEJAVU_SLICER_PATH = path.join(dir, 'bin', 'snapmaker-orca');
  }

  const server = spawn('python3', ['tools/marketing-images/app_for_pictures.py'], {
    cwd: root,
    env,
    stdio: 'ignore'
  });

  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw new Error('The app exited before it answered');
    try {
      if ((await fetch(base + '/api/health')).ok) break;
    } catch (_) {}
    await wait(250);
    if (i === 119) throw new Error('The app did not answer on ' + base);
  }

  return {
    base,
    data: path.join(tmp, 'data'),
    stop() {
      server.kill();
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  };
}

async function openBrowser() {
  const executablePath = browserPath();
  if (!executablePath) throw new Error('No Chromium found. Set DEJAVU_BROWSER to its path.');
  return chromium.launch({
    executablePath,
    args: ['--no-sandbox', '--enable-unsafe-swiftshader', '--use-angle=swiftshader']
  });
}

// Runs inside the page before its own scripts: hides the labels that explain demo data (the "Simulated" pill, the
// "practice printer" line, the Demo data chip, the camera's demo caption and the floating messages).
function neutral() {
  document.addEventListener('DOMContentLoaded', () => {
    const style = document.createElement('style');
    style.textContent = [
      '#conn, #link-orb, #twin-sync, #orb-dock, #toasts, .orb-bubble-wrap, .pcam-mode, .pcam-note, .fc-cam-note,',
      '#ov-camera, #pp-camera-card, #tile-cam, .fc-cam, .live-pill, .cl-verdict { display: none !important; }'
    ].join('\n');
    document.head.appendChild(style);
  });
}

// theme: 'light' or 'dark'. Returns { page, context }. The sandbox draws WebGL in software, so give it time.
async function openPage(
  browser,
  base,
  { width = 1440, height = 900, scale = 2, theme = 'light', demo = true } = {}
) {
  const context = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: scale
  });
  await context.addInitScript(t => {
    localStorage.setItem('dejavu1.setup-seen', '1');
    localStorage.setItem('dejavu1.pref.theme', t);
  }, theme);
  await context.addInitScript(neutral);
  const page = await context.newPage();

  page.setDefaultTimeout(30000);
  await page.goto(base + '/?dashboard');
  if (demo) {
    await page.evaluate(() => document.querySelector('label[for="demo-toggle"]').click());
    await page.locator('#attention').waitFor({ state: 'attached' });
    await page.evaluate(() => document.fonts.ready);
    await wait(2500);
  }

  return { page, context };
}

const showTab = async (page, name, pause = 1800) => {
  await page.evaluate(n => showTab(n), name);
  await wait(pause);
  await page.evaluate(() => window.scrollTo(0, 0));
};

// Hides every small element whose words say demo, simulated or practice, right before a picture is taken. Returns what it
// hid, so a run can be read to check that nothing useful went with it.
const scrub = page =>
  page.evaluate(() => {
    const re = /simulat|demo|practice|pretend/i;
    const hidden = [];

    for (const el of document.querySelectorAll('body *')) {
      if (el.children.length) continue;
      const text = (el.textContent || '').trim();
      if (!text || !re.test(text)) continue;

      // Only words a person could see in the picture: drawn, with a size, inside the window.
      if (el.checkVisibility && !el.checkVisibility({ checkVisibilityCSS: true })) continue;
      const r = el.getBoundingClientRect();

      if (
        r.width < 1 ||
        r.height < 1 ||
        r.bottom < 0 ||
        r.right < 0 ||
        r.top > innerHeight ||
        r.left > innerWidth
      )
        continue;

      // A whole list item or colour tile goes, so no empty box is left behind; anything else just stops being drawn.
      const unit = el.closest('li, .cl-tile');

      if (unit) unit.style.display = 'none';
      else el.style.visibility = 'hidden';
      hidden.push(text.slice(0, 60));
    }

    return hidden;
  });

// Opens a place by its address (#/care, #/slicer ...) and keeps the pointer out of the corner that opens the sidebar.
const go = async (page, hash, pause = 2500) => {
  await page.evaluate(h => {
    location.hash = h;
  }, hash);
  await wait(pause);
  await page.mouse.move(900, 500);
  await wait(300);
};

module.exports = {
  root,
  wait,
  startApp,
  openBrowser,
  openPage,
  showTab,
  scrub,
  go,
  __neutral: neutral
};

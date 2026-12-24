#!/usr/bin/env node
/*
 * The page policy check: does the real app run under its own Content-Security-Policy?
 *
 *   node tools/csp-check.js                starts its own server (demo data on) and checks
 *   node tools/csp-check.js --base URL     checks a server that is already running
 *   node tools/csp-check.js --json FILE    also writes what it found
 *   node tools/csp-check.js --probe        only says whether Playwright and a Chromium are available
 *
 * It opens every place and every part of every screen in Chromium with the server's policy enforced, and fails on:
 *   violation   the browser blocked something the page tried to load or run (directive, address, file and line)
 *   script      a script error on a page
 *   enforced    the policy is not enforced in this browser (a probe script and a probe handler must both be refused),
 *               which would make "no violations" mean nothing
 *   live        the live link (WebSocket) did not open
 *   pane        a plugin's pane (its own frame, its own policy) did not run its script
 *   boundary    the phone-sized page differs in what it loads (it is walked too, at 390 px)
 */
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const flag = n => args.includes(n);

const option = n => {
  const i = args.indexOf(n);
  return i >= 0 ? args[i + 1] : null;
};

const PLACES = [
  'overview',
  'printer',
  'readings',
  'camera',
  'history',
  'printers',
  'desk',
  'slice',
  'preview',
  'files',
  'library',
  'queue',
  'models',
  'ai',
  'maintenance',
  'filament',
  'screen',
  'settings',
  'automations',
  'studio',
  'games'
];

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

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => {
      const p = s.address().port;
      s.close(() => resolve(p));
    });
    s.on('error', reject);
  });

const ping = url =>
  new Promise(resolve => {
    http
      .get(url, r => {
        r.resume();
        resolve(r.statusCode);
      })
      .on('error', () => resolve(0));
  });

async function startServer() {
  const port = await freePort();
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-csp-'));
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  for (let i = 0; i < 60; i++) {
    if ((await ping(`http://127.0.0.1:${port}/api/health`)) === 200)
      return { base: `http://localhost:${port}`, child };
    await new Promise(r => setTimeout(r, 250));
  }

  child.kill();
  throw new Error('The server did not start.');
}

async function walk(browser, base, width) {
  const context = await browser.newContext({
    viewport: { width, height: width < 700 ? 844 : 800 },
    hasTouch: width < 700,
    isMobile: width < 700
  });
  const page = await context.newPage();
  const found = { violations: [], errors: [], sockets: 0, places: 0 };

  page.on('pageerror', e => found.errors.push(String(e.message).slice(0, 200)));
  page.on('websocket', () => {
    found.sockets++;
  });
  await page.addInitScript(() => {
    window.__csp = [];
    document.addEventListener('securitypolicyviolation', e =>
      window.__csp.push({
        directive: e.violatedDirective,
        blocked: String(e.blockedURI || '').slice(0, 120),
        file: String(e.sourceFile || '').slice(-60),
        line: e.lineNumber,
        sample: String(e.sample || '').slice(0, 80)
      })
    );
    try {
      localStorage.setItem('dejavu1.setup.done', '1');
    } catch (e) {
      /* blocked */
    }
  });

  await page.goto(base + '/#/overview');
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) {
      t.checked = true;
      t.dispatchEvent(new Event('change'));
    }
  });

  await page.waitForTimeout(3000);

  const collect = async label => {
    const list = await page.evaluate(() => {
      const l = window.__csp.splice(0);
      return l;
    });
    for (const v of list) found.violations.push({ where: label, ...v });
  };

  for (const place of PLACES) {
    await page.evaluate(x => {
      location.hash = '#/' + x;
    }, place);
    await page.waitForTimeout(900);
    found.places++;
    await collect(place);
  }

  const parts = await page.evaluate(() =>
    typeof SECTIONS === 'object'
      ? Object.entries(SECTIONS).map(([tab, groups]) => [tab, groups.map(g => g[0])])
      : []
  );

  for (const [tab, keys] of parts) {
    await page.evaluate(t => {
      showTab(t);
    }, tab);
    await page.waitForTimeout(500);
    for (const key of keys) {
      await page.evaluate(
        ([t, k]) => {
          Sections.choose(t, k);
        },
        [tab, key]
      );
      await page.waitForTimeout(450);
      await collect(`${tab}/${key}`);
    }
  }

  // A plugin's pane is a frame with a policy of its own. A frame built from text would inherit the page's script policy and the
  // plugin's script would be refused, so this installs the example plugin, opens its pane and waits for it to draw.
  if (width > 700) {
    const dir = path.join(ROOT, 'docs', 'plugins', 'house-rules');
    const files = {};

    for (const n of fs.readdirSync(dir)) files[n] = fs.readFileSync(path.join(dir, n), 'utf8');
    const ok = await page.evaluate(async f => {
      const post = body =>
        fetch('/api/plugins', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });

      await post({ action: 'install', files: f });
      const r = await post({ action: 'on', id: 'house-rules', on: true });

      await Plugins.load();
      await Plugins.openPane('house-rules');
      return r.ok;
    }, files);
    let drawn = null;

    for (let i = 0; i < 20 && !drawn; i++) {
      await page.waitForTimeout(250);
      const frame = page.frames().find(fr => fr.url().includes('/api/plugins/pane-frame'));
      if (frame)
        drawn = await frame
          .evaluate(() => ({
            bridge: typeof window.dejavu,
            text: (document.getElementById('root') || {}).textContent || ''
          }))
          .catch(() => null);

      if (drawn && !drawn.text) drawn = null;
    }

    await collect('plugin pane');
    found.pane = { switchedOn: ok, drawn };
    await page.evaluate(() => Plugins.closePane());
    await page.evaluate(async () => {
      await fetch('/api/plugins', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'remove', id: 'house-rules' })
      });
    });
  }

  // Is the policy really enforced here? A script written into the page and a handler written into markup must both be refused.
  // (Not probed: eval and new Function. Playwright runs this code through the browser's debugging channel, which is allowed
  // to use them whatever the page says. The policy has no 'unsafe-eval' (tests/test_security.py) and any use by the app's own
  // scripts would show up above as a violation.)
  const probe = await page.evaluate(async () => {
    window.__ran = [];
    const s = document.createElement('script');

    s.textContent = 'window.__ran.push("inline script")';
    document.body.appendChild(s);
    const d = document.createElement('div');

    d.innerHTML =
      '<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" onload="window.__ran.push(\'inline handler\')">';
    document.body.appendChild(d);
    await new Promise(r => setTimeout(r, 400));
    s.remove();
    d.remove();
    return window.__ran.slice();
  });
  const probed = await page.evaluate(() => window.__csp.splice(0).length);

  found.probe = { ran: probe, refused: probed };
  await context.close();

  return found;
}

async function main() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (e) {
    console.log('Playwright is not available here.');
    process.exit(2);
  }

  const exe = findChromium(playwright);

  if (flag('--probe')) {
    console.log(exe ? `Chromium: ${exe}` : 'No Chromium found.');
    process.exit(exe ? 0 : 2);
  }
  if (!exe) {
    console.log('No Chromium found; set DEJAVU_BROWSER.');
    process.exit(2);
  }
  let server = null;
  let base = option('--base');

  if (!base) {
    server = await startServer();
    base = server.base;
  }
  const browser = await playwright.chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
  const report = { base, widths: {} };
  let failed = 0;

  try {
    for (const width of [1366, 390]) {
      const r = await walk(browser, base, width);
      report.widths[width] = r;
      const problems = [];

      for (const v of r.violations)
        problems.push(
          `violation at ${v.where}: ${v.directive} blocked ${v.blocked || '(inline)'} ${v.file}:${v.line} ${v.sample}`
        );
      for (const e of r.errors) problems.push(`script error: ${e}`);
      if (r.probe.ran.length)
        problems.push(`enforced: the policy let these run: ${r.probe.ran.join(', ')}`);
      if (r.probe.refused < 2)
        problems.push(`enforced: only ${r.probe.refused} of 2 probes were reported as refused`);
      if (!r.sockets) problems.push('live: the live link never opened');
      if (
        width > 700 &&
        !(r.pane && r.pane.drawn && r.pane.drawn.bridge === 'object' && r.pane.drawn.text)
      ) {
        problems.push(
          "pane: the example plugin's pane did not run (" + JSON.stringify(r.pane) + ')'
        );
      }

      console.log(
        `${width}px: ${r.places} places and every part of every screen, ${r.sockets} live link(s), ` +
          `probe: ${r.probe.refused} refused, ${r.probe.ran.length} ran, ${problems.length} problem(s)`
      );
      problems.slice(0, 25).forEach(p => console.log('  ' + p));
      failed += problems.length;
    }
  } finally {
    await browser.close();
    if (server) server.child.kill();
  }

  if (option('--json')) fs.writeFileSync(option('--json'), JSON.stringify(report, null, 2));
  console.log(failed ? `FAILED: ${failed} problem(s)` : 'The app passes its own page policy.');
  process.exit(failed ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

#!/usr/bin/env node
/* Send to phone (frontend/share.js, backend/share_links.py), in a real browser.
 *
 *   node tools/share-check.js [--shots <folder>]
 *   node tools/share-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder with one library file, and tells it this computer's network
 * address is 192.168.1.20 (the sandbox has none; nothing is sent there). It opens the file in Files > Library, presses Send to phone and
 * checks that the sheet shows a QR code and the link, that the link opens as a download when asked the way a phone on that address would
 * ask (a Host header, no cookie), that the sheet says so when the phone has opened it, that Stop sharing ends the link for the phone, that a
 * computer with no network address gets words and no link, and that the sheet fits at 1366 and 390 px in light and dark. Prints one line per
 * check; exits 0 only when all passed. tests/test_share_browser.py runs it. It never contacts a printer or the internet.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  if (process.argv.includes('--probe')) process.exit(1);
  throw e;
}

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const shotsAt = args.indexOf('--shots') >= 0 ? args[args.indexOf('--shots') + 1] : null;
if (shotsAt) fs.mkdirSync(shotsAt, { recursive: true });
const failures = [];

const check = (ok, text) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`);
  if (!ok) failures.push(text);
};

const sleep = ms => new Promise(r => setTimeout(r, ms));
const FILE_NAME = 'phone-copy.gcode';
const FILE_TEXT = 'G1 X10 Y10\n'.repeat(500);

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });

const call = (port, route, host) =>
  new Promise((resolve, reject) => {
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method: 'GET',
        headers: { Host: host || `localhost:${port}` }
      },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () =>
          resolve({
            status: res.statusCode,
            headers: res.headers,
            text: Buffer.concat(chunks).toString('utf8')
          })
        );
      }
    );
    req.on('error', reject);
    req.end();
  });

const upload = (port, name, text) =>
  new Promise((resolve, reject) => {
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: '/api/files/upload?name=' + encodeURIComponent(name),
        method: 'POST',
        headers: {
          Host: `localhost:${port}`,
          'Content-Type': 'application/octet-stream',
          'Content-Length': Buffer.byteLength(text)
        }
      },
      res => {
        res.resume();
        res.on('end', () => resolve(res.statusCode));
      }
    );
    req.on('error', reject);
    req.end(text);
  });

const waitUp = async port => {
  for (let i = 0; i < 120; i++) {
    try {
      if ((await call(port, '/api/health')).status === 200) return;
    } catch (e) {
      /* not yet */
    }

    await sleep(200);
  }

  throw new Error('Deja Vu1 did not start');
};

// With an address, the server is told this computer has one; without, it runs as it is (the sandbox has none).
// Every server this check starts is stopped when it ends, even when a check throws half way.
const children = [];

process.on('exit', () => {
  for (const c of children) {
    try {
      c.kill();
    } catch (e) {
      /* already gone */
    }
  }
});

const startApp = async (data, address) => {
  const port = await freePort();
  const code = address
    ? `import sys, runpy; sys.path.insert(0, 'backend'); import discovery; discovery.home_addresses = lambda: ['${address}']; runpy.run_path('backend/app.py', run_name='__main__')`
    : "import sys, runpy; sys.path.insert(0, 'backend'); runpy.run_path('backend/app.py', run_name='__main__')";
  const child = spawn('python3', ['-c', code], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  children.push(child);
  await waitUp(port);
  return { port, child };
};

async function waitFor(fn, ms = 20000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

async function newPage(browser, { width, height = 900, theme = 'light', seen }) {
  const context = await browser.newContext({
    viewport: { width, height },
    reducedMotion: 'reduce',
    serviceWorkers: 'block'
  });
  const page = await context.newPage();

  page.on('pageerror', e => seen.push(`script error: ${e.message}`));
  page.on('console', m => {
    if (m.type() === 'error' && !/status of 4\d\d/.test(m.text()))
      seen.push(m.text().slice(0, 200));
  });
  await page.addInitScript(t => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      localStorage.setItem('dejavu1.pref.theme', t);
    } catch (e) {
      /* no storage */
    }
  }, theme);

  return { page, context };
}

async function openFile(page, base) {
  await page.goto(base + '/?nointro#/library', { waitUntil: 'load' });
  await page.mouse.move(Math.round(page.viewportSize().width / 2), 450);
  const row = page.locator('#file-grid [data-open-file]').filter({ hasText: FILE_NAME }).first();
  await row.waitFor({ state: 'visible', timeout: 20000 });
  await row.click();
  await page
    .locator('[data-share-kind="library"]')
    .first()
    .waitFor({ state: 'visible', timeout: 20000 });
}

async function main() {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-share-'));
  const app = await startApp(data, '192.168.1.20');

  check((await upload(app.port, FILE_NAME, FILE_TEXT)) === 200, 'the library file is in place');
  const base = `http://localhost:${app.port}`;
  const seen = [];
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });

  try {
    for (const [label, width, theme] of [
      ['desktop', 1366, 'light'],
      ['dark desktop', 1366, 'dark'],
      ['phone', 390, 'light']
    ]) {
      const { page, context } = await newPage(browser, {
        width,
        theme,
        height: width < 600 ? 844 : 860,
        seen
      });
      await openFile(page, base);
      const button = page.locator('[data-share-kind="library"]').first();
      const box = await button.boundingBox();

      check(
        !!box && box.height >= 24 && box.width >= 24,
        `${label}: Send to phone is on the file and big enough to press`
      );
      await button.click();
      const link = await waitFor(async () =>
        (await page.locator('.share-link').count())
          ? page.locator('.share-link').first().innerText()
          : null
      );

      check(
        /^http:\/\/192\.168\.1\.20:\d+\/s\/[A-Za-z0-9_-]{32}$/.test(link || ''),
        `${label}: the sheet shows the link (${(link || '').replace(/\/s\/.*/, '/s/…')})`
      );
      const qrSize = await page.locator('.share-dialog .phone-qr svg').first().boundingBox();

      check(
        !!qrSize && qrSize.width >= 150 && Math.abs(qrSize.width - qrSize.height) < 2,
        `${label}: the QR code is drawn square and large enough (${qrSize && Math.round(qrSize.width)} px)`
      );
      const label2 = await page
        .locator('.share-dialog .phone-qr svg')
        .first()
        .getAttribute('aria-label');

      check(/phone-copy\.gcode/.test(label2 || ''), `${label}: the QR code is named for the file`);
      const fit = await page.evaluate(() => {
        const d = document.querySelector('.share-dialog .phone-sheet');
        const r = d.getBoundingClientRect();
        return {
          right: r.right <= innerWidth + 1,
          left: r.left >= -1,
          wide: d.scrollWidth - d.clientWidth,
          page: document.documentElement.scrollWidth - innerWidth
        };
      });

      check(
        fit.right && fit.left && fit.wide <= 1 && fit.page <= 1,
        `${label}: the sheet fits the window with nothing sideways`
      );
      const foot = await page
        .locator('.share-dialog .phone-foot .btn')
        .evaluateAll(els => els.map(e => Math.round(e.getBoundingClientRect().height)));

      check(
        foot.length === 2 && foot.every(h => h >= 32),
        `${label}: Stop sharing and Done are as tall as the app's other buttons (${foot.join(', ')} px)`
      );
      const stillWaiting = (await page.locator('#share-status').innerText()).includes(
        'Waiting for your phone'
      );

      check(stillWaiting, `${label}: before the phone opens it the sheet says it is waiting`);
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, `share-${label.replace(' ', '-')}.png`) });

      if (label === 'desktop') {
        const key = link.split('/s/')[1];

        // The phone: another address, no cookie. The link is a download of that one file.
        const phone = await call(app.port, '/s/' + key, `192.168.1.20:${app.port}`);

        check(
          phone.status === 200 && phone.text === FILE_TEXT,
          'the link gives the phone the file, byte for byte'
        );
        check(
          /^attachment/.test(phone.headers['content-disposition'] || '') &&
            phone.headers['cache-control'] === 'no-store',
          'it is a download that is never kept in a cache'
        );
        const opened = await waitFor(
          async () =>
            (await page.locator('#share-status').innerText()).includes(
              'Your phone opened the link'
            ),
          9000,
          250
        );

        check(!!opened, 'the sheet says when the phone has opened the link');
        await page.locator('[data-share="stop"]').click();
        const closed = await waitFor(
          async () => !(await page.locator('.share-dialog[open]').count()),
          8000
        );

        check(!!closed, 'Stop sharing closes the sheet');
        const after = await call(app.port, '/s/' + key, `192.168.1.20:${app.port}`);

        check(
          after.status === 404 && /This link has ended/.test(after.text),
          'after Stop sharing the phone is told the link has ended, in words'
        );
        const focused = await page.evaluate(
          () => document.activeElement && document.activeElement.getAttribute('data-share-kind')
        );

        check(focused === 'library', 'focus goes back to the button that opened the sheet');
      } else {
        await page.locator('[data-share="close"]').last().click();
        const done = await waitFor(
          async () => (await page.locator('.share-dialog[open]').count()) === 0,
          5000
        );
        check(!!done, `${label}: Done closes the sheet`);
      }

      await context.close();
    }

    // The key never reaches the page's storage or address.
    {
      const { page, context } = await newPage(browser, { width: 1366, seen });
      await openFile(page, base);
      await page.locator('[data-share-kind="library"]').first().click();
      const link = await waitFor(async () =>
        (await page.locator('.share-link').count())
          ? page.locator('.share-link').first().innerText()
          : null
      );
      const key = (link || '').split('/s/')[1] || 'none';
      const leaked = await page.evaluate(
        k =>
          (JSON.stringify(localStorage) + JSON.stringify(sessionStorage)).includes(k) ||
          location.href.includes(k),
        key
      );

      check(!leaked, 'the page keeps the key nowhere: not in its address, not in what it saves');
      const listed = await page.evaluate(async () => (await fetch('/api/share')).text());

      check(
        !listed.includes(key) && JSON.parse(listed).shares.length >= 1,
        'the list of open links holds no key'
      );
      await context.close();
    }
  } finally {
    /* browser closed below */
  }

  await browser.close();
  app.child.kill();

  // A computer that has no network address: words, no link.
  const second = await startApp(fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-share-')), null);

  await upload(second.port, FILE_NAME, FILE_TEXT);
  const browser2 = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });

  try {
    const { page, context } = await newPage(browser2, { width: 1366, seen });
    await openFile(page, `http://localhost:${second.port}`);
    await page.locator('[data-share-kind="library"]').first().click();
    const said = await waitFor(async () =>
      (await page.locator('#share-body').innerText()).includes('not on a home network')
    );
    const text = await page.locator('#share-body').innerText();

    check(
      !!said && !(await page.locator('.share-link').count()),
      'no network address: the sheet says so in words and shows no link'
    );
    check(/Close/.test(text), 'and it offers Close');
    await context.close();
  } finally {
    await browser2.close();
    second.child.kill();
  }

  check(
    seen.length === 0,
    'no script errors or console errors' + (seen.length ? `: ${seen.slice(0, 3).join(' | ')}` : '')
  );
  console.log(failures.length ? `${failures.length} check(s) failed` : 'All share checks passed');
  process.exit(failures.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

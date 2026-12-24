#!/usr/bin/env node
/*
 * In a real browser: "What the printer said lately" showing what a printer announces.
 *
 * The page asks /api/printer/problems for the printer's messages; this check answers that one route itself (a printer's list with an update waiting,
 * a throttled processor, an announcement with a link, a power device, an update's progress and a problem), opens the Maintenance screen on demo
 * data and reads the list. It checks the words and kinds, that a link opens only when it is https and carries rel="noopener noreferrer", that a
 * hostile line is shown as text and never as markup, that nothing runs outside the card on a phone, and that a `printer_notice` event from the live
 * feed shows as a message and refreshes the list. Light, dark and a phone. It never contacts a printer.
 *
 *   node tools/announce-check.js [--shots <folder>]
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

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });

const get = url =>
  new Promise((resolve, reject) => {
    http
      .get(url, res => {
        res.resume();
        res.on('end', () => resolve(res.statusCode));
      })
      .on('error', reject);
  });

const MESSAGES = [
  {
    time: '2026-12-11T10:30:00',
    kind: 'announcement',
    key: 'm/2',
    detail: 'Careful <img src=x onerror=alert(1)> now',
    priority: 'high',
    link: 'https://github.com/a/b/issues/2'
  },
  {
    time: '2026-12-11T10:20:00',
    kind: 'announcement',
    key: 'm/3',
    detail: 'Odd link',
    priority: 'normal',
    link: 'javascript:alert(1)'
  },
  {
    time: '2026-12-11T10:10:00',
    kind: 'power',
    key: 'plug',
    detail: 'Power device plug is off.',
    state: 'off'
  },
  {
    time: '2026-12-11T10:05:00',
    kind: 'throttled',
    key: 'processor',
    detail: "The printer's own computer reports: Under-Voltage Detected."
  },
  {
    time: '2026-12-11T10:00:00',
    kind: 'update',
    key: 'klipper:7',
    detail: 'Update of klipper ended. Its last line: Update finished'
  },
  {
    time: '2026-12-11T09:50:00',
    kind: 'update_available',
    key: 'updates',
    detail:
      "The printer's own update manager says updates are waiting: mainsail (v2.1.1 to v2.2.0). Deja Vu1 does not install them; the printer does, when you ask it to."
  },
  {
    time: '2026-12-11T09:40:00',
    kind: 'problem',
    code: '0002-0523-0000-0000',
    level: 2,
    detail: 'Filament runout detected in Toolhead 1'
  }
];

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({ args: ['--no-sandbox'] });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-announce-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  const base = 'http://127.0.0.1:' + port;
  let up = false;

  for (let i = 0; i < 100 && !up; i++) {
    try {
      up = (await get(base + '/api/health')) === 200;
    } catch (e) {
      await sleep(200);
    }
  }

  if (!up) {
    server.kill();
    throw new Error('the server did not answer');
  }
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const errors = [];

  try {
    for (const [width, label, theme, phone] of [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 900 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      let asked = 0;
      let rows = MESSAGES;

      await page.route('**/api/printer/problems*', route => {
        asked += 1;
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            printer: 'u1-workshop',
            now: [],
            incidents: [],
            messages: rows,
            state: 'ready'
          })
        });
      });

      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro#/maintenance', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const host = page.locator('#eh-card-said');

      await host.waitFor({ state: 'visible', timeout: 30000 });
      const text = await host.evaluate(n => n.textContent.replace(/\s+/g, ' ').trim());
      const kinds = await host.locator('.eh-msg-kind').allTextContents();

      check(kinds.length === 7, `${label}: seven lines are listed (${kinds.length})`);
      for (const kind of [
        'Announcement',
        'Power',
        'Processor',
        'Update',
        'Update waiting',
        'Problem'
      ]) {
        check(kinds.includes(kind), `${label}: the kind "${kind}" is named`);
      }

      check(
        /Under-Voltage Detected/.test(text) && /mainsail \(v2\.1\.1 to v2\.2\.0\)/.test(text),
        `${label}: the updates waiting and the processor are in the printer's own words`
      );
      const links = await host.locator('a').evaluateAll(list =>
        list.map(a => ({
          href: a.getAttribute('href'),
          rel: a.getAttribute('rel'),
          target: a.getAttribute('target')
        }))
      );

      check(
        links.length === 1 && links[0].href === 'https://github.com/a/b/issues/2',
        `${label}: only the https link is offered (${JSON.stringify(links.map(l => l.href))})`
      );
      check(
        links.length === 1 &&
          /noopener/.test(links[0].rel || '') &&
          /noreferrer/.test(links[0].rel || '') &&
          links[0].target === '_blank',
        `${label}: the link opens in a new tab with noopener noreferrer`
      );
      check(
        (await host.locator('img').count()) === 0 && /<img src=x onerror=alert\(1\)>/.test(text),
        `${label}: a hostile line is shown as text, never as markup`
      );
      const fit = await page.evaluate(() => {
        const h = document.getElementById('eh-card-said').getBoundingClientRect();
        const outside = [...document.querySelectorAll('#eh-card-said *')]
          .filter(n => {
            const r = n.getBoundingClientRect();
            return r.width > 0 && (r.right > h.right + 1 || r.left < h.left - 1);
          })
          .map(n => n.className || n.tagName);
        return { outside, page: document.documentElement.scrollWidth <= window.innerWidth + 1 };
      });

      check(
        fit.outside.length === 0 && fit.page,
        `${label}: nothing runs outside the card and the page does not scroll sideways (${fit.outside.slice(0, 3).join(', ')})`
      );
      if (shotsAt)
        await host.screenshot({ path: path.join(shotsAt, `said-${label.replace(/ /g, '-')}.png`) });

      // A notice from the live feed becomes a message and the list asks again.
      const before = asked;

      rows = [
        {
          time: '2026-12-11T11:00:00',
          kind: 'update_available',
          key: 'updates',
          detail: 'Updates are waiting for a new thing'
        },
        ...MESSAGES
      ];
      await page.evaluate(() =>
        window.dispatchEvent(
          new CustomEvent('dv-live-event', {
            detail: {
              type: 'printer_notice',
              printer: 'u1-workshop',
              printer_name: 'Workshop',
              kind: 'update_available',
              text: 'Updates are waiting for a new thing'
            }
          })
        )
      );
      for (let i = 0; i < 40 && asked === before; i++) await sleep(100);
      check(asked > before, `${label}: a printer_notice event makes the list ask again`);
      await sleep(300);
      check(
        /Updates are waiting for a new thing/.test(await host.evaluate(n => n.textContent)),
        `${label}: the new line shows`
      );
      await context.close();
    }
  } finally {
    await browser.close();
    server.kill();
    fs.rmSync(data, { recursive: true, force: true });
  }

  check(
    errors.length === 0,
    `no script errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
  );
  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll announcement checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

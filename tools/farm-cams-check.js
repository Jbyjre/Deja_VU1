#!/usr/bin/env node
/* Browser check for the printers' pictures and the wall on Printer > All printers (frontend/farm-cams.js).
 *
 * Runs on demo data (simulated printers whose camera gives the server's own labelled drawing), so nothing here reaches a printer. It
 * checks that every card gets a picture of its own with the heads and spools under it, that pictures are asked for one at a time and
 * only while the part is on screen, that Cards, Wall and "Live pictures" are remembered, that a press on a picture opens that printer,
 * that a picture that stops coming is dimmed and says why instead of vanishing, and that nothing runs off a phone's screen.
 *
 *   node tools/farm-cams-check.js [--only desktop|"dark desktop"|phone] [--shots <folder>]
 *
 * Exit code 0 when every check passes; skipped (exit 0, says so) where Playwright or Chromium is missing.
 */
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const option = name => (args.indexOf(name) >= 0 ? args[args.indexOf(name) + 1] : null);
const shotsAt = option('--shots');
const only = option('--only');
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

const probe = port =>
  new Promise(resolve => {
    http
      .get({ host: '127.0.0.1', port, path: '/api/health' }, r => {
        r.resume();
        resolve(r.statusCode === 200);
      })
      .on('error', () => resolve(false));
  });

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

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({
        executablePath: process.env.DEJAVU_BROWSER || undefined,
        args: ['--no-sandbox']
      });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-cams-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  const base = `http://localhost:${port}`;
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];

  try {
    for (const [width, label, theme, phone] of [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ].filter(v => !only || v[1] === only)) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 800 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error' && !/Failed to load resource/.test(m.text()))
          errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      const snapshots = [];

      page.on('request', r => {
        if (/\/api\/camera\/snapshot\?printer=/.test(r.url()))
          snapshots.push({ at: Date.now(), printer: new URL(r.url()).searchParams.get('printer') });
      });

      const open = async () => {
        await page.goto(base + '/?nointro#/printers', { waitUntil: 'load' });
        await sleep(1000);
        await page.mouse.move(Math.round(width / 2), 450); // a pointer at the window's left edge would open the sidebar over the cards
        if (!(await page.evaluate(() => document.getElementById('demo-toggle').checked)))
          await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
        await page.waitForSelector('.fleet-card', { state: 'attached', timeout: 40000 });
        await sleep(500);
      };

      await open();
      const cards = await page.evaluate(() => document.querySelectorAll('.fleet-card').length);

      check(cards >= 3, `${label}: the printers list has its cards (${cards})`);

      // ---- a picture for every card on screen, labelled for what it is ----
      const shown = await waitFor(
        () =>
          page.evaluate(() => {
            const on = [...document.querySelectorAll('.fleet-card')].filter(c => {
              const r = c.querySelector('.fc-cam').getBoundingClientRect();
              return r.bottom > 0 && r.top < innerHeight;
            });
            return on.length > 0 &&
              on.every(c => {
                const i = c.querySelector('.fc-cam-img');
                return !i.hidden && i.naturalWidth > 0;
              })
              ? on.length
              : 0;
          }),
        30000
      );

      check(
        shown > 0,
        `${label}: every card on screen shows its picture (${shown} of ${cards} on screen)`
      );
      const notes = await page.evaluate(() =>
        [...document.querySelectorAll('.fc-cam')]
          .filter(e => !e.querySelector('.fc-cam-img').hidden)
          .map(e => e.querySelector('.fc-cam-note').textContent)
      );

      check(
        notes.length > 0 && notes.every(n => n === 'Demo picture, not a photo'),
        `${label}: a simulated printer's picture says it is not a photo (${notes.join(' | ')})`
      );
      const heads = await page.evaluate(() => ({
        what: [...document.querySelectorAll('.fc-dock-what')].map(e => e.textContent),
        empty: document.querySelectorAll('.fc-dock.is-empty').length,
        docks: document.querySelectorAll('.fc-dock').length
      }));

      check(
        heads.what.length > 0 && heads.what.every(t => t.trim().length > 0),
        `${label}: each head shows the spool it holds (${heads.what.slice(0, 3).join(', ')})`
      );
      check(heads.docks > 0, `${label}: the heads are listed (${heads.docks})`);
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `cams-cards-${label.replace(/ /g, '-')}.png`)
        });

      // ---- asked one at a time and not in a flood ----
      const t0 = Date.now(),
        a0 = await page.evaluate(() => FarmCams.asked());

      await sleep(9000);
      const a1 = await page.evaluate(() => FarmCams.asked());
      const asked = a1 - a0;

      check(
        asked >= 1 && asked <= 14,
        `${label}: pictures are asked for at a gentle pace (${asked} in ${Math.round((Date.now() - t0) / 1000)} s)`
      );
      const window9 = snapshots.filter(s => s.at >= t0);
      let overlap = 0;

      window9.forEach((s, i) => {
        if (i && s.at - window9[i - 1].at < 250) overlap++;
      });
      check(
        overlap === 0,
        `${label}: no two pictures are asked for at once (${overlap} closer than 250 ms)`
      );

      // ---- a press on a picture opens that printer ----
      const second = await page.evaluate(() => {
        const c = document.querySelectorAll('.fleet-card')[1];
        return c ? c.dataset.printer : '';
      });

      await page.evaluate(() =>
        document
          .querySelectorAll('.fleet-card')[1]
          .querySelector('.fc-cam')
          .scrollIntoView({ block: 'center' })
      );
      await sleep(300);
      await page.locator('.fleet-card').nth(1).locator('.fc-cam').click();
      await sleep(900);
      const after = await page.evaluate(() => ({
        printer: localStorage.getItem('dejavu1.printer'),
        hash: location.hash
      }));

      check(
        after.printer === second && /^#\/printer(\/|$)/.test(after.hash),
        `${label}: pressing a card's picture opens that printer (${after.printer} ${after.hash})`
      );

      // ---- nothing is asked for while the part is not on screen ----
      await sleep(1500);
      const h0 = await page.evaluate(() => FarmCams.asked());

      await sleep(5000);
      const h1 = await page.evaluate(() => FarmCams.asked());

      check(
        h1 === h0,
        `${label}: no pictures are asked for while the printers list is not shown (${h1 - h0})`
      );

      // ---- the layout and "Live pictures" are remembered ----
      await open();
      await page.evaluate(() => document.querySelector('#fc-layout [data-layout="wall"]').click());
      await sleep(400);
      const wall = await page.evaluate(() => ({
        is: document.getElementById('fleet-grid').classList.contains('is-wall'),
        pressed: document
          .querySelector('#fc-layout [data-layout="wall"]')
          .getAttribute('aria-pressed'),
        other: document
          .querySelector('#fc-layout [data-layout="cards"]')
          .getAttribute('aria-pressed'),
        temps: [...document.querySelectorAll('.fleet-card .fc-temps')].every(
          e => e.offsetParent === null
        ),
        overflow: document.documentElement.scrollWidth - innerWidth,
        columns: getComputedStyle(document.getElementById('fleet-grid')).gridTemplateColumns.split(
          ' '
        ).length
      }));

      check(
        wall.is && wall.pressed === 'true' && wall.other === 'false',
        `${label}: the Wall button lays the printers out as a wall and says it is pressed`
      );
      check(
        wall.temps && wall.overflow <= 0,
        `${label}: a wall tile keeps to pictures and the line of facts, and nothing runs off the screen (overflow ${wall.overflow})`
      );
      check(
        phone ? wall.columns === 1 : wall.columns >= 3,
        `${label}: the wall has ${phone ? 'one column on a phone' : 'three or more columns'} (${wall.columns})`
      );
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `cams-wall-${label.replace(/ /g, '-')}.png`)
        });
      await open();
      check(
        await page.evaluate(() =>
          document.getElementById('fleet-grid').classList.contains('is-wall')
        ),
        `${label}: the wall is still the layout after a reload`
      );
      await page.evaluate(() => document.querySelector('#fc-layout [data-layout="cards"]').click());
      await sleep(300);
      check(
        await page.evaluate(
          () => !document.getElementById('fleet-grid').classList.contains('is-wall')
        ),
        `${label}: Cards brings the cards back`
      );

      await page.evaluate(() => document.getElementById('fc-pictures').click());
      await sleep(600);
      const off = await page.evaluate(() => ({
        hidden: [...document.querySelectorAll('.fc-cam')].every(e => e.offsetParent === null),
        asked: FarmCams.asked()
      }));

      await sleep(4500);
      const still = await page.evaluate(() => FarmCams.asked());

      check(
        off.hidden && still === off.asked,
        `${label}: with Live pictures off the boxes go and nothing more is asked for (${still - off.asked})`
      );
      await open();
      check(
        await page.evaluate(
          () =>
            !document.getElementById('fc-pictures').checked &&
            document.getElementById('fleet-grid').classList.contains('no-pictures')
        ),
        `${label}: Live pictures stays off after a reload`
      );
      await page.evaluate(() => document.getElementById('fc-pictures').click());
      const back = await waitFor(
        () =>
          page.evaluate(() =>
            [...document.querySelectorAll('.fc-cam-img')].some(i => !i.hidden && i.naturalWidth > 0)
          ),
        20000
      );

      check(!!back, `${label}: turning Live pictures on again brings the pictures back`);

      // ---- a picture that stops coming is dimmed and says why; it does not vanish and nothing is invented ----
      await page.route(/\/api\/camera\/snapshot\?printer=/, route =>
        route.fulfill({
          status: 409,
          contentType: 'application/json',
          body: JSON.stringify({ error: 'The camera did not answer.' })
        })
      );
      const stale = await waitFor(
        () =>
          page.evaluate(() => {
            const l = [...document.querySelectorAll('.fc-cam.is-stale')].map(
              e => e.querySelector('.fc-cam-note').textContent
            );
            return l.length ? l : null;
          }),
        25000
      );

      check(
        Array.isArray(stale) &&
          stale.length > 0 &&
          stale.every(t => /^The camera did not answer\. Last picture /.test(t)),
        `${label}: a picture that stops is dimmed with its reason and its age (${(stale || []).slice(0, 1)})`
      );
      const kept = await page.evaluate(() =>
        [...document.querySelectorAll('.fc-cam.is-stale')].every(
          e => !e.querySelector('.fc-cam-img').hidden
        )
      );

      check(kept, `${label}: the last picture stays under the words`);
      await page.unroute(/\/api\/camera\/snapshot\?printer=/);

      // ---- the card names its picture for a screen reader and the page keeps in the window ----
      const names = await page.evaluate(() =>
        [...document.querySelectorAll('.fc-cam')].every(e =>
          /^Open printer \S/.test(e.getAttribute('aria-label') || '')
        )
      );

      check(names, `${label}: every picture is a button named "Open printer <name>"`);
      const fit = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth - innerWidth,
        wide: [...document.querySelectorAll('.fleet-card')].some(
          c => c.getBoundingClientRect().right > innerWidth + 1
        )
      }));

      check(
        fit.overflow <= 0 && !fit.wide,
        `${label}: nothing scrolls sideways and no card runs past the window (${fit.overflow})`
      );
      await context.close();
    }
  } finally {
    await browser.close();
    server.kill();
  }

  check(errors.length === 0, `no script errors (${errors.slice(0, 3).join(' | ')})`);
  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

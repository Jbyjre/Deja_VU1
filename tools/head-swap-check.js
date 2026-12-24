#!/usr/bin/env node
/*
 * In a real browser: Confirm Print lets a colour print on another head, for one print.
 *
 * Runs on demo data (the practice printers), so nothing here reaches a printer. On the idle practice printer T0 holds white and T1 orange, and the
 * benchy wants orange on T0. It checks:
 *   - every colour row names what each head holds in its "Prints on" list, and the refusal offers the swap that clears it;
 *   - pressing the swap sends exactly one head change, the file is checked again against the heads that will really print and the start opens;
 *   - the list sends a change too, and Put back gives every colour its own head;
 *   - closing the dialog without starting puts back the map the printer held when it opened;
 *   - starting keeps the map for the print (nothing is put back), and a second Confirm Print on the busy printer shows the map but offers no change;
 *   - nothing runs outside the dialog on a phone, and every control is at least 24 px.
 * Light, dark and a phone.
 *
 *   node tools/head-swap-check.js [--shots <folder>]
 */
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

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

const probe = port =>
  new Promise(resolve => {
    http
      .get({ host: '127.0.0.1', port, path: '/api/health' }, r => {
        r.resume();
        resolve(r.statusCode === 200);
      })
      .on('error', () => resolve(false));
  });

const call = (port, method, route, body) =>
  new Promise(resolve => {
    const data = body ? JSON.stringify(body) : '';
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method,
        headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
      },
      r => {
        let text = '';
        r.on('data', c => {
          text += c;
        });
        r.on('end', () => {
          let json = null;
          try {
            json = JSON.parse(text);
          } catch (e) {
            /* not json */
          }

          resolve({ status: r.statusCode, text, json });
        });
      }
    );

    req.on('error', e => resolve({ status: 0, text: String(e), json: null }));
    req.end(data);
  });

async function waitFor(fn, ms = 15000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

const FILE = '3dbenchy_pla.gcode';
const PRINTER = 'u1-garage';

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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-heads-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: {
      ...process.env,
      PORT: String(port),
      DEJAVU_DATA_DIR: data,
      DEJAVU_NO_BROWSER: '1',
      DEJAVU_DEMO_TROUBLE: '1'
    }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  const base = `http://localhost:${port}`;
  const q = `?demo=1&printer=${PRINTER}`;
  const table = async () =>
    ((await call(port, 'GET', `/api/print/confirm${q}&file=${FILE}`)).json || {}).head_map;

  await call(port, 'POST', '/api/files/samples' + q, {});
  for (const [head, colour] of [
    ['T0', '#f2f2f0'],
    ['T1', '#f26a1b']
  ]) {
    const r = await call(port, 'POST', `/api/printer/control/filament${q}`, {
      toolhead: head,
      color_hex: colour,
      material: 'PLA'
    });
    check(r.status === 200, `setup: ${head} holds ${colour} on the idle practice printer`);
  }

  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];

  try {
    for (const [width, label, theme, phone, full] of [
      [1366, 'desktop', 'light', false, false],
      [1366, 'dark desktop', 'dark', false, false],
      [390, 'phone', 'light', true, false],
      [1366, 'flow', 'light', false, true]
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 900 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (
          m.type() === 'error' &&
          !/Failed to load resource|WebSocket|net::ERR|status of 4\d\d/.test(m.text())
        )
          errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });

      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
          localStorage.setItem('dejavu1.printer', 'u1-garage');
        } catch (e) {
          /* no storage */
        }
      }, theme);
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /head-map/.test(r.url()))
          posts.push(JSON.parse(r.postData() || '{}'));
      });
      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      await waitFor(() =>
        page.evaluate(() => !!window.Workshop && typeof Workshop.openConfirm === 'function')
      );
      await sleep(800);

      const open = async () => {
        await page.evaluate(n => Workshop.openConfirm(n), FILE);
        await page.waitForSelector('#confirm-body .gate-fil', { timeout: 20000 });
        await sleep(300);
      };

      const body = () =>
        page.$eval('#confirm-body', n => n.textContent.replace(/\s+/g, ' ').trim());
      const banner = () => page.$eval('#confirm-body .gate-banner', n => n.textContent.trim());

      const close = async () => {
        await page.evaluate(() => document.getElementById('confirm-dialog').close());
        await sleep(600);
      };

      // ---- the refusal, the lists and the offered swap ----
      await open();
      const lists = await page.$$eval('#confirm-body select[data-head-for]', s =>
        s.map(n => ({
          colour: n.dataset.headFor,
          value: n.value,
          options: [...n.options].map(o => o.textContent.trim())
        }))
      );

      check(
        lists.length === 1 && lists[0].colour === 'T0' && lists[0].value === 'T0',
        `${label}: the colour row has a Prints on list set to its own head`
      );
      check(
        lists[0].options.length === 4 &&
          /^T1 · .*PLA/.test(lists[0].options[1]) &&
          /nothing loaded/.test(lists[0].options[3]),
        `${label}: the list names what every head holds`
      );

      // Since Print anyway (16 December 2026) a wrong colour is advice: the start waits for a deliberate Print anyway
      check(
        /found problems\. You can still print/.test(await banner()) &&
          (await page.$eval('#confirm-go', n => n.textContent.trim())) === 'Print anyway',
        `${label}: the wrong colour on T0 holds the start until Print anyway is pressed`
      );
      const offer = await page.$$eval('#confirm-body .gate-fixes [data-fix="head"]', b =>
        b.map(n => ({
          text: n.textContent.trim(),
          colour: n.dataset.fixColour,
          head: n.dataset.fixHead
        }))
      );

      check(
        offer.length === 1 &&
          offer[0].colour === 'T0' &&
          offer[0].head === 'T1' &&
          /^Print T0's colour on T1/.test(offer[0].text),
        `${label}: the refusal offers the swap onto T1 (${offer.map(o => o.text).join(' | ')})`
      );
      check(posts.length === 0, `${label}: nothing was sent to the printer by showing it`);
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `heads-${label.replace(/ /g, '-')}-before.png`)
        });

      if (!phone && !full && label === 'desktop') {
        // The colours a file prints, by layer, read from the file itself: a three-colour sample says it mixes colours within layers.
        await close();
        await page.evaluate(() => Workshop.openConfirm('hex_coaster_three_colour.gcode'));
        await page.waitForSelector('#confirm-body .gate-colours', { timeout: 20000 });
        const said = await page.$eval('#confirm-body .gate-colours', n =>
          n.textContent.replace(/\s+/g, ' ').trim()
        );

        check(
          /mixes colours within layers \(T0, T1, T2\)/.test(said),
          `${label}: Confirm Print says a three-colour file mixes colours within layers (${said.slice(0, 80)})`
        );
        await close();
        await open();
      }

      if (phone || !full) {
        const lay = await page.evaluate(() => {
          const panel = document
            .querySelector('#confirm-dialog .dialog-panel')
            .getBoundingClientRect();
          const out = [...document.querySelectorAll('#confirm-body select, #confirm-body button')]
            .filter(n => n.offsetParent)
            .map(n => {
              const r = n.getBoundingClientRect();
              return {
                h: Math.round(r.height),
                right: Math.round(r.right),
                left: Math.round(r.left)
              };
            });

          return {
            panelRight: Math.round(panel.right),
            win: innerWidth,
            out,
            scroll:
              document.getElementById('confirm-body').scrollWidth -
              document.getElementById('confirm-body').clientWidth
          };
        });
        check(
          lay.out.every(c => c.right <= lay.panelRight + 1 && c.left >= -1 && c.right <= lay.win),
          `${label}: every control sits inside the dialog`
        );
        check(
          lay.out.every(c => c.h >= 24),
          `${label}: every control is at least 24 px tall`
        );
        check(lay.scroll <= 1, `${label}: the dialog does not scroll sideways`);
        await close();
        await context.close();
        continue;
      }

      // ---- the full flow, on the desktop ----
      await page.click('#confirm-body [data-fix="head"]');
      await waitFor(async () => ((await table()) || {}).table && (await table()).table[0] === 1);
      await waitFor(() =>
        page.$eval(
          '#confirm-body .gate-banner',
          n => !/can't start|found problems/.test(n.textContent)
        )
      );
      check(
        posts.length === 1 && posts[0].colour === 'T0' && posts[0].head === 'T1',
        'flow: pressing the swap sends exactly one head change, T0 to T1'
      );
      const after = await table();

      check(
        after.table.join() === '1,0,2,3' && after.can_change,
        'flow: the printer holds the swapped map and may still change it'
      );
      check(
        !/can't start|found problems/.test(await banner()),
        'flow: the file is checked again against the head that will print, and the start opens'
      );
      check(
        /T0's colour prints on T1; T1's colour prints on T0/.test(await body()) &&
          /one print/.test(await body()),
        'flow: Confirm Print says what prints where and that it lasts for one print'
      );
      check(
        (await page.$eval('#confirm-body select[data-head-for]', n => n.value)) === 'T1',
        'flow: the Prints on list shows T1'
      );
      if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'heads-flow-after.png') });

      await page.selectOption('#confirm-body select[data-head-for]', 'T0');
      await waitFor(async () => (await table()).table.join() === '0,1,2,3');
      check(
        posts.length === 2 && posts[1].colour === 'T0' && posts[1].head === 'T0',
        'flow: choosing T0 in the list sends it'
      );
      await waitFor(() =>
        page.$eval('#confirm-body select[data-head-for]', n => n.value === 'T0' && !n.disabled)
      );
      check(
        (await page.$$eval('#confirm-body [data-head-reset]', b => b.length)) === 0,
        'flow: with every colour home there is no Put back'
      );

      await page.click('#confirm-body [data-fix="head"]');
      await waitFor(async () => (await table()).table[0] === 1);
      await page.waitForSelector('#confirm-body [data-head-reset]');
      await page.click('#confirm-body [data-head-reset]');
      await waitFor(async () => (await table()).table.join() === '0,1,2,3');
      check(
        posts[posts.length - 1].reset === true,
        'flow: Put back sends a reset and every colour has its own head again'
      );

      // ---- closing without starting gives the map back ----
      await page.click('#confirm-body [data-fix="head"]');
      await waitFor(async () => (await table()).table[0] === 1);
      const sentBefore = posts.length;

      await close();
      await waitFor(async () => (await table()).table.join() === '0,1,2,3');
      check(
        posts.length === sentBefore + 1 &&
          Array.isArray(posts[posts.length - 1].table) &&
          posts[posts.length - 1].table.join() === '0,1,2,3',
        'flow: closing without starting sends back the map the printer held when it opened'
      );

      // ---- starting keeps the map for the print ----
      await open();
      await page.click('#confirm-body [data-fix="head"]');
      await waitFor(async () => (await table()).table[0] === 1);
      await waitFor(() => page.$eval('#confirm-go', n => !n.disabled));
      const sent = posts.length;

      await page.click('#confirm-go');
      await waitFor(
        async () =>
          (await call(port, 'GET', `/api/print/confirm${q}&file=${FILE}`)).json.printer_state ===
          'printing'
      );
      await sleep(900);
      check(posts.length === sent, 'flow: a started print puts nothing back');
      const live = (await call(port, 'GET', `/api/print/confirm${q}&file=${FILE}`)).json;

      check(
        live.head_map.table.join() === '1,0,2,3' && !live.head_map.can_change,
        'flow: the busy printer keeps the map for its print and refuses a change'
      );
      await open();
      check(
        (await page.$$eval('#confirm-body select[data-head-for]', s => s.length)) === 0,
        'flow: a second Confirm Print on the busy printer has no list'
      );
      check(
        /Prints on T1, as the printer's head map says/.test(await body()),
        'flow: it says the colour prints on T1'
      );
      await close();
      const refused = await call(port, 'POST', `/api/printer/control/head-map${q}`, {
        colour: 'T0',
        head: 'T2'
      });

      check(
        refused.status === 400 && /busy with a print/.test(refused.text),
        'flow: the server refuses a head change while the print runs, in words'
      );
      await call(port, 'POST', `/api/printer/control/cancel${q}`, {});
      await waitFor(async () => (await table()).table.join() === '0,1,2,3');
      check(
        (await table()).table.join() === '0,1,2,3',
        'flow: cancelling the print gives the map back, as the printer does'
      );
      await context.close();
    }
  } finally {
    await browser.close();
    server.kill();
  }

  check(errors.length === 0, `no script error (${errors.join(' | ').slice(0, 200) || 'none'})`);
  if (failures.length) {
    console.log(`\n${failures.length} head swap check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll head swap checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

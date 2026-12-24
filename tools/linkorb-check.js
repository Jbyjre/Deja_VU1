#!/usr/bin/env node
/*
 * The connection orb in a real browser, against a stand-in printer that speaks Moonraker (tests/fake_moonraker_serve.py).
 *
 * It adds the stand-in as a printer and checks that the orb shows a measured delay and not a made-up one; that pressing it opens the
 * details with the printer's address, Halt and no Try again while the link is up; that it can be dragged, moved with the arrow keys, kept
 * inside the window, remembered after a reload and put back; that it reads Reconnecting with the reason in words and a Try again now
 * button when the printer goes away; that a practice printer and demo data show no delay at all; that it stays clear of the phone's
 * bottom dock; and that its words are readable in light and dark. Halt is pressed last. Needs Node, Playwright for Node and a Chromium.
 *
 *   node tools/linkorb-check.js [--shots <folder>]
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

const call = (port, method, route, body) =>
  new Promise((resolve, reject) => {
    const data = body === undefined ? null : JSON.stringify(body);
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method,
        headers: {
          Host: `localhost:${port}`,
          ...(data
            ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
            : {})
        }
      },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json = null;
          try {
            json = JSON.parse(text);
          } catch (e) {
            /* not JSON */
          }

          resolve({ status: res.statusCode, json });
        });
      }
    );

    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });

const waitUp = async port => {
  for (let i = 0; i < 120; i++) {
    try {
      if ((await call(port, 'GET', '/api/health')).status === 200) return;
    } catch (e) {
      /* not yet */
    }

    await sleep(200);
  }

  throw new Error('the server did not answer');
};

const startApp = async data => {
  const port = await freePort();
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  await waitUp(port);
  return { port, child };
};

const startPrinter = () =>
  new Promise((resolve, reject) => {
    const child = spawn('python3', [path.join(ROOT, 'tests', 'fake_moonraker_serve.py'), '0.01'], {
      cwd: ROOT,
      stdio: ['pipe', 'pipe', 'ignore']
    });
    child.stdout.once('data', d => resolve({ child, url: String(d).trim() }));
    child.once('error', reject);
  });

const PHONE_UA =
  'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36';

async function newPage(
  browser,
  base,
  { width, height = 800, theme = 'light', phone = false, seen = [] }
) {
  const context = await browser.newContext({
    viewport: { width, height },
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    ...(phone ? { userAgent: PHONE_UA, hasTouch: true, isMobile: true } : {})
  });
  const page = await context.newPage();

  page.on('pageerror', e => seen.push(`script error: ${e.message}`));
  page.on('console', m => {
    if (m.type() === 'error' || m.type() === 'warning') seen.push(m.text().slice(0, 200));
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

const orbInfo = page =>
  page.evaluate(() => {
    const o = document.getElementById('link-orb');
    if (!o) return null;
    const r = o.getBoundingClientRect();

    return {
      hidden: o.hidden,
      link: o.dataset.link,
      ms: o.querySelector('.lo-ms').textContent,
      name: o.querySelector('.lo-name').textContent,
      label: o.querySelector('.lo-pill').getAttribute('aria-label'),
      x: r.left,
      y: r.top,
      w: r.width,
      h: r.height,
      W: innerWidth,
      H: innerHeight,
      expanded: o.querySelector('.lo-pill').getAttribute('aria-expanded'),
      card: !o.querySelector('.lo-card').hidden
    };
  });

const inside = i => i.x >= 0 && i.y >= 0 && i.x + i.w <= i.W + 0.5 && i.y + i.h <= i.H + 0.5;

async function waitFor(fn, ms = 20000, every = 250) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

async function contrast(page) {
  return page.evaluate(() => {
    const px = css => {
      const c = document.createElement('canvas');
      c.width = c.height = 1;
      const g = c.getContext('2d', { willReadFrequently: true });
      g.clearRect(0, 0, 1, 1);
      g.fillStyle = css;
      g.fillRect(0, 0, 1, 1);
      return [...g.getImageData(0, 0, 1, 1).data];
    };

    const lum = ([r, g, b]) =>
      [r, g, b]
        .map(v => {
          v /= 255;
          return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        })
        .reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);

    const bg = el => {
      for (let e = el; e; e = e.parentElement) {
        const c = px(getComputedStyle(e).backgroundColor);
        if (c[3] >= 250) return c;
      }
      return [255, 255, 255, 255];
    };

    const ratio = el => {
      const a = lum(px(getComputedStyle(el).color)),
        b = lum(bg(el));
      return Math.round(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)) * 100) / 100;
    };

    const q = s => document.querySelector(s);
    const out = { ms: ratio(q('.lo-ms')) };

    if (q('.lo-card:not([hidden])'))
      Object.assign(out, {
        title: ratio(q('.lo-title')),
        word: ratio(q('.lo-word')),
        dt: ratio(q('.lo-rows dt')),
        dd: ratio(q('.lo-rows dd'))
      });

    return out;
  });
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-linkorb-'));
  const data2 = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-linkorb2-'));
  const app = await startApp(data);
  const bare = await startApp(data2); // no printer at all: practice printers and demo data only
  const printer = await startPrinter();
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];
  const base = `http://localhost:${app.port}`;

  try {
    // ---- a real (stand-in) printer ----
    const added = await call(app.port, 'POST', '/api/fleet/registry', {
      name: 'Kitchen U1',
      moonraker_url: printer.url
    });
    check(added.status === 200, `the stand-in printer was added (${added.status})`);
    let up = await waitFor(async () => {
      const r = await call(app.port, 'GET', '/api/printer');
      return r.json && r.json.latency && Number.isFinite(r.json.latency.ms) ? r.json : null;
    }, 30000);

    check(!!up, 'the server measured a delay to the printer');
    const served = up ? up.latency.ms : null;

    // The rules that turn a printer's state into a word, asked directly (the page's own function, no printer needed).
    {
      const { page, context } = await newPage(browser, base, { width: 1366, seen: errors });
      await page.goto(base + '/?nointro#/overview', { waitUntil: 'load' });
      await page.waitForFunction(() => window.LinkOrb, null, { timeout: 15000 });
      const rules = await page.evaluate(() => {
        const R = s => {
          const r = LinkOrb.read(s, { now: Date.parse('2026-12-02T12:10:00') });
          return r && r.kind;
        };

        const live = {
          real: true,
          printer_name: 'U1',
          state: 'ready',
          latency: { ms: 20 },
          reading_age_s: 1
        };

        return {
          live: R(live),
          noMs: R({ ...live, latency: null }),
          slow: R({ ...live, latency: { ms: 250 } }),
          justUnder: R({ ...live, latency: { ms: 249 } }),
          idleSilent: R({ ...live, reading_age_s: 600 }),
          printingSilent: R({ ...live, state: 'printing', reading_age_s: 12 }),
          printingFresh: R({ ...live, state: 'printing', reading_age_s: 2 }),
          lost: R({ real: true, link_lost: true, link_lost_at: '2026-12-02T12:09:00' }),
          offline: R({ real: true, link_lost: true, link_lost_at: '2026-12-02T12:07:00' }),
          never: R({ real: true, link_lost: true, never_connected: true }),
          practice: R({ state: 'ready' }),
          none: R(null),
          demo: LinkOrb.read({ real: true, state: 'ready' }, { demo: true }).word,
          msOfPractice: LinkOrb.read({ state: 'ready', latency: { ms: 5 } }).ms
        };
      });

      check(
        JSON.stringify(rules) ===
          JSON.stringify({
            live: 'live',
            noMs: 'live',
            slow: 'slow',
            justUnder: 'live',
            idleSilent: 'live',
            printingSilent: 'quiet',
            printingFresh: 'live',
            lost: 'lost',
            offline: 'off',
            never: 'wait',
            practice: 'sim',
            none: null,
            demo: 'Demo data',
            msOfPractice: null
          }),
        `the state rules: ${JSON.stringify(rules)}`
      );
      await context.close();
    }

    for (const [width, label, theme, phone] of [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ]) {
      const { page, context } = await newPage(browser, base, { width, theme, phone, seen: errors });
      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await page.mouse.move(Math.round(width / 2), 450); // a pointer at the window's left edge opens the sidebar over what is being pressed
      const live = await waitFor(async () => {
        const i = await orbInfo(page);
        return i && !i.hidden && i.link === 'live' && /^\d+ ms$/.test(i.ms) ? i : null;
      }, 30000);

      check(
        !!live,
        `${label}: the orb shows a measured delay (${live ? live.ms : JSON.stringify(await orbInfo(page))})`
      );
      if (!live) {
        await context.close();
        continue;
      }
      check(
        live.label.includes('Kitchen U1') && /milliseconds/.test(live.label),
        `${label}: its name for a screen reader says the printer and the delay (${live.label})`
      );
      check(
        width < 721 ? live.name === '' : live.name === 'Kitchen U1',
        `${label}: the printer's name shows ${width < 721 ? 'only on a computer' : 'beside the delay'}`
      );
      check(inside(live), `${label}: it sits inside the window`);
      const num = parseInt(live.ms, 10);

      check(
        served != null && num >= 0 && num < 5000,
        `${label}: the number is in the range the server measured (${num} ms; server ${served} ms)`
      );
      if (phone) {
        const dock = await page.evaluate(() => {
          const els = [...document.querySelectorAll('nav, .rail, #rail, [class*=dock]')].filter(
            e =>
              e.offsetParent &&
              getComputedStyle(e).position === 'fixed' &&
              e.getBoundingClientRect().top > innerHeight / 2
          );
          return els.map(e => Math.round(e.getBoundingClientRect().top));
        });
        const top = dock.length ? Math.min(...dock) : null;

        check(
          top == null || live.y + live.h <= top + 1,
          `${label}: it stays above the phone's bottom bar (orb bottom ${Math.round(live.y + live.h)}, bar top ${top})`
        );
      }

      // The details.
      await page.locator('#link-orb .lo-pill').click();
      await page
        .locator('#link-orb .lo-card:not([hidden])')
        .waitFor({ state: 'visible', timeout: 15000 });
      await waitFor(
        async () =>
          /\d+\.\d+\.\d+\.\d+|localhost|127\./.test(
            await page.locator('#link-orb .lo-rows').innerText()
          ),
        8000
      );
      const text = await page.locator('#link-orb .lo-card').innerText();

      check(/delay/i.test(text) && /\bms\b/.test(text), `${label}: the details give the delay`);
      check(
        /reached at/i.test(text) && text.includes(new URL(printer.url).host),
        `${label}: the details say the address it reached`
      );
      check(
        await page.locator('#link-orb [data-lo=halt]').isVisible(),
        `${label}: Halt is in the details`
      );

      // The card redraws with each reading; on a busy computer the button can be mid-redraw (no colours yet): ask again.
      let halt = ['', ''];

      for (let i = 0; i < 20 && !halt[0]; i++) {
        halt = await page
          .locator('#link-orb [data-lo=halt]')
          .evaluate(e => {
            const c = getComputedStyle(e);
            return [c.backgroundColor, c.color];
          })
          .catch(() => ['', '']);

        if (!halt[0]) await sleep(250);
      }

      check(
        halt[0] === 'rgb(200, 16, 46)' && halt[1] === 'rgb(255, 255, 255)',
        `${label}: Halt is #c8102e with white text (${halt.join(' on ')})`
      );
      check(
        !(await page.locator('#link-orb [data-lo=retry]').count()),
        `${label}: no Try again while the link is up`
      );
      check(
        await page.locator('#link-orb [data-lo=settings]').isVisible(),
        `${label}: a way into Connection settings`
      );
      const ci = await orbInfo(page);
      const box = await page.locator('#link-orb .lo-card').boundingBox();

      check(
        ci.expanded === 'true' &&
          box &&
          box.x >= 0 &&
          box.y >= 0 &&
          box.x + box.width <= ci.W &&
          box.y + box.height <= ci.H,
        `${label}: the details fit inside the window and the button says it is open`
      );
      const c = await contrast(page);

      check(
        Object.values(c).every(v => v >= 4.5),
        `${label}: the words are readable (${JSON.stringify(c)}; 4.5 needed)`
      );
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `linkorb-${label.replace(/ /g, '-')}-details.png`)
        });
      await page.keyboard.press('Escape');
      await sleep(150);
      const closed = await orbInfo(page);

      check(!closed.card && closed.expanded === 'false', `${label}: Escape closes the details`);
      check(
        await page.evaluate(
          () => document.activeElement === document.querySelector('#link-orb .lo-pill')
        ),
        `${label}: and gives the focus back to the orb`
      );

      // Moving it.
      const before = await orbInfo(page);
      const pb = await page.locator('#link-orb .lo-pill').boundingBox();

      await page.mouse.move(pb.x + pb.width / 2, pb.y + pb.height / 2);
      await page.mouse.down();
      await page.mouse.move(pb.x + pb.width / 2 + 60, pb.y + pb.height / 2 - 90, { steps: 6 });
      await page.mouse.up();
      await sleep(150);
      const moved = await orbInfo(page);

      check(
        Math.abs(moved.x - before.x - 60) <= 2 && Math.abs(moved.y - before.y + 90) <= 2,
        `${label}: dragging moves it with the pointer (${Math.round(moved.x - before.x)}, ${Math.round(moved.y - before.y)})`
      );
      check(!moved.card, `${label}: a drag does not open the details`);
      await page.mouse.move(pb.x + 10, pb.y + 10);
      await page.mouse.down();
      await page.mouse.move(-300, -300, { steps: 4 });
      await page.mouse.up();
      await sleep(120);
      check(
        inside(await orbInfo(page)),
        `${label}: dragged past the edge, it stays inside the window`
      );
      await page.mouse.move(moved.x + 20, moved.y + 10);
      await page.mouse.down();
      await page.mouse.move(moved.x + 120, moved.y + 70, { steps: 4 });
      await page.mouse.up();
      await sleep(120);
      const resting = await orbInfo(page);

      await page.reload({ waitUntil: 'load' });
      const back = await waitFor(async () => {
        const i = await orbInfo(page);
        return i && !i.hidden ? i : null;
      }, 20000);

      check(
        back && Math.abs(back.x - resting.x) <= 2 && Math.abs(back.y - resting.y) <= 2,
        `${label}: it is where it was left after a reload (${back ? Math.round(back.x) : '?'}, ${back ? Math.round(back.y) : '?'} against ${Math.round(resting.x)}, ${Math.round(resting.y)})`
      );
      await page.locator('#link-orb .lo-pill').focus();
      const k0 = await orbInfo(page);

      await page.keyboard.press('ArrowRight');
      const k1 = await orbInfo(page);

      await page.keyboard.press('Shift+ArrowUp');
      const k2 = await orbInfo(page);

      check(
        Math.abs(k1.x - k0.x - 12) <= 1 && Math.abs(k2.y - k1.y + 48) <= 1,
        `${label}: the arrow keys move it 12 px, Shift 48 px (${Math.round(k1.x - k0.x)}, ${Math.round(k2.y - k1.y)})`
      );
      await page.setViewportSize({ width: width > 500 ? 700 : 340, height: 500 });
      await sleep(250);
      check(
        inside(await orbInfo(page)),
        `${label}: after the window shrinks it is still inside it`
      );
      await page.setViewportSize({ width, height: 800 });
      await page.locator('#link-orb .lo-pill').click();
      await page.locator('#link-orb [data-lo=reset]').click();
      await sleep(200);
      const reset = await orbInfo(page);

      check(
        Math.abs(reset.x - before.x) <= 2 && Math.abs(reset.y - before.y) <= 2,
        `${label}: Put it back returns it to its corner`
      );
      check(
        !(await page.evaluate(() => localStorage.getItem('dejavu1.linkorb.pos'))),
        `${label}: and forgets the saved place`
      );
      await context.close();
    }

    // ---- practice printers and demo data show no delay ----
    {
      const { page, context } = await newPage(browser, `http://localhost:${bare.port}`, {
        width: 1366,
        seen: errors
      });
      await page.goto(`http://localhost:${bare.port}/?nointro#/printer`, { waitUntil: 'load' });
      await sleep(1500);
      const none = await orbInfo(page);

      check(!none || none.hidden, 'with no printer and no demo, there is no orb');
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const sim = await waitFor(async () => {
        const i = await orbInfo(page);
        return i && !i.hidden ? i : null;
      }, 15000);

      check(
        !!sim && sim.link === 'sim' && !/\d+ ms/.test(sim.ms),
        `demo data: the orb says so and shows no delay (${sim ? sim.ms : 'none'})`
      );
      await page.locator('#link-orb .lo-pill').click();
      const simText = await page.locator('#link-orb .lo-card').innerText();

      check(
        /no network link|nothing is contacted/i.test(simText) &&
          !(await page.locator('#link-orb [data-lo=halt]').count()),
        'demo data: the details say there is no link and offer no Halt'
      );
      check(
        !(await page.locator('#link-orb [data-lo=retry]').count()),
        'demo data: and no Try again'
      );
      await context.close();
    }

    // ---- Halt, from the details (the stand-in printer is stopped) ----
    {
      const { page, context } = await newPage(browser, base, { width: 1366, seen: errors });
      await page.goto(base + '/?nointro#/overview', { waitUntil: 'load' });
      await waitFor(async () => {
        const i = await orbInfo(page);
        return i && i.link === 'live';
      }, 30000);
      await page.locator('#link-orb .lo-pill').click();
      const asked = [];

      page.on('request', r => {
        if (r.url().includes('/api/printer/control/estop')) asked.push(r.method());
      });
      await page.locator('#link-orb [data-lo=halt]').click();
      await waitFor(() => asked.length, 12000, 100);
      check(
        asked.length === 1 && asked[0] === 'POST',
        'Halt in the details sends the same emergency stop as the Halt button'
      );
      check(!(await orbInfo(page)).card, 'the details close when Halt is pressed');
      await context.close();
    }

    // ---- the printer goes away ----
    const { page, context } = await newPage(browser, base, { width: 1366, seen: errors });

    await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
    await waitFor(async () => {
      const i = await orbInfo(page);
      return i && i.link === 'live';
    }, 30000);
    printer.child.stdin.end();
    printer.child.kill();
    const lost = await waitFor(async () => {
      const i = await orbInfo(page);
      return i && (i.link === 'lost' || i.link === 'off') ? i : null;
    }, 60000);

    check(
      !!lost && /Reconnecting|Offline/.test(lost.ms),
      `when the printer goes away the orb says so (${lost ? lost.ms : 'still live'})`
    );
    check(!!lost && !/\d+ ms/.test(lost.ms), 'and shows no delay it cannot have measured');
    if (lost) {
      await page.locator('#link-orb .lo-pill').click();
      await page
        .locator('#link-orb .lo-card:not([hidden])')
        .waitFor({ state: 'visible', timeout: 15000 });
      await waitFor(async () => (await page.locator('#link-orb .lo-why').count()) > 0, 5000);
      const why = (
        await page
          .locator('#link-orb .lo-why')
          .innerText()
          .catch(() => '')
      ).trim();

      check(why.length > 20, `it gives the reason in words (${why.slice(0, 90)}…)`);
      check(
        await page.locator('#link-orb [data-lo=retry]').isVisible(),
        'Try again now is offered'
      );
      check(
        !(await page.locator('#link-orb [data-lo=halt]').count()),
        'and Halt is not (nothing to halt while the printer is unreachable)'
      );
      const asked = [];

      page.on('response', r => {
        if (r.url().includes('/api/printers/retry')) asked.push(r.status());
      });
      await page.locator('#link-orb [data-lo=retry]').click();
      await waitFor(() => asked.length, 12000, 100);
      check(asked[0] === 200, `Try again now reaches the server (${asked[0]})`);
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, 'linkorb-reconnecting-details.png') });
      const wide = await contrast(page);

      check(
        Object.values(wide).every(v => v >= 4.5),
        `the reconnecting words are readable (${JSON.stringify(wide)})`
      );
    }

    await context.close();
    const retry = await call(app.port, 'POST', '/api/printers/retry', {
      printer: 'no-such-printer'
    });

    check(
      retry.status === 400,
      `the server turns down a retry for a printer that has no link (${retry.status})`
    );

    check(
      !errors.some(m =>
        /script error|Refused to|Content Security Policy|Permissions-Policy/.test(m)
      ),
      `no script error and no policy warning${errors.length ? ' (' + errors.slice(0, 2).join(' | ') + ')' : ''}`
    );
  } finally {
    await browser.close().catch(() => {});
    for (const c of [app.child, bare.child, printer.child]) {
      try {
        c.kill();
      } catch (e) {
        /* gone */
      }
    }
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll connection orb checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

#!/usr/bin/env node
/* Browser check for the layer slider on the 3D twin (frontend/twin-layers.js). Runs on demo data (a simulated printer printing a sample
 * file whose layers the server reads from its own G-code), so nothing here reaches a printer.
 *
 *   node tools/twin-layers-check.js [--only desktop|"dark desktop"|phone] [--shots <folder>]
 *
 * It checks that the slider appears with the file's layer count, says where the printer is, lets a person look at an earlier layer (the picture
 * changes and the words say the printer is further on), gives the view back with one press, works from the keyboard, and stays inside the window.
 * Exit code 0 when every check passes; skipped (exit 0) where Playwright or Chromium is missing.
 */
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const crypto = require('crypto');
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

async function waitFor(fn, ms = 20000, every = 200) {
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-layers-'));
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
    for (const [width, label, phone, theme] of [
      [1366, 'desktop', false, 'light'],
      [1366, 'dark desktop', false, 'dark'],
      [390, 'phone', true, 'light']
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
      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1000);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const shown = await waitFor(
        () =>
          page.evaluate(() => {
            const b = document.getElementById('twin-layers');
            return !!b && !b.hidden;
          }),
        60000
      );

      check(!!shown, `${label}: the layer slider appears once the file's layers are read`);
      if (!shown) {
        await context.close();
        continue;
      }

      const read = () =>
        page.evaluate(() => {
          const r = document.getElementById('tl-range'),
            b = document.getElementById('twin-layers'),
            q = b.getBoundingClientRect();
          return {
            max: +r.max,
            value: +r.value,
            text: document.getElementById('tl-say').textContent,
            valuetext: r.getAttribute('aria-valuetext'),
            back: !document.getElementById('tl-live').hidden,
            inside: q.left >= 0 && q.right <= innerWidth && q.top >= 0 && q.bottom <= innerHeight,
            overflow: document.documentElement.scrollWidth - innerWidth
          };
        });

      const first = await read();

      check(
        first.max >= 100 && /^Layer \d+ of \d+/.test(first.text),
        `${label}: it knows the file's layers and where the printer is (${first.text})`
      );
      check(
        first.valuetext === first.text && !first.back,
        `${label}: a screen reader hears the same words, and there is no "Back to live" while following`
      );
      check(
        first.inside && first.overflow <= 0,
        `${label}: the strip is inside the window and nothing scrolls sideways`
      );

      const picture = async () =>
        crypto
          .createHash('md5')
          .update(await page.locator('#twin-model canvas').first().screenshot())
          .digest('hex');

      await sleep(800);
      const before = await picture();

      // ---- look at an earlier layer ----
      const target = Math.max(5, Math.floor(first.value / 2));

      await page.evaluate(t => {
        const r = document.getElementById('tl-range');
        r.focus();
        r.value = String(t);
        r.dispatchEvent(new Event('input', { bubbles: true }));
      }, target);
      await sleep(1500);
      const viewing = await read();

      check(
        viewing.back &&
          viewing.value === target &&
          /The printer is at layer \d+\.$/.test(viewing.text) &&
          viewing.text.startsWith(`Layer ${target} of ${first.max}`),
        `${label}: an earlier layer is shown and the words say the printer is further on (${viewing.text})`
      );
      const during = await picture();

      check(
        during !== before,
        `${label}: the picture changes to the print as it stood at that layer`
      );
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, `layers-viewing-${label}.png`) });

      // ---- the keyboard ----
      await page.evaluate(() => document.getElementById('tl-range').focus());
      await page.keyboard.press('ArrowLeft');
      await sleep(600);
      const stepped = await read();

      check(
        stepped.value === target - 1 && stepped.back,
        `${label}: an arrow key moves one layer back (${stepped.value})`
      );
      await page.keyboard.press('End');
      await sleep(900);
      const end = await read();

      check(
        !end.back && /^Layer \d+ of \d+/.test(end.text) && !/The printer is at/.test(end.text),
        `${label}: moving to the end hands the view back to the printer (${end.text})`
      );

      // ---- the page's shortcuts still hear the keys (Halt's H H is one of them) ----
      await page.evaluate(() => {
        window.__keys = [];
        document.addEventListener('keydown', e => window.__keys.push(e.key));
        document.getElementById('tl-range').focus();
      });
      await page.keyboard.press('x');
      check(
        (await page.evaluate(() => window.__keys)).includes('x'),
        `${label}: a key pressed on the focused slider still reaches the page's shortcuts`
      );

      // ---- back to live with one press ----
      await page.evaluate(t => {
        const r = document.getElementById('tl-range');
        r.value = String(t);
        r.dispatchEvent(new Event('input', { bubbles: true }));
      }, target);
      await sleep(600);
      await page.locator('#tl-live').click();
      await sleep(1200);
      const live = await read();

      check(
        !live.back && !/The printer is at/.test(live.text),
        `${label}: Back to live follows the printer again (${live.text})`
      );
      const again = await picture();

      check(again !== during, `${label}: and the picture is the live one again`);
      await context.close();
    }

    // ---- supports and the prime tower are drawn ----
    // Count what the picture hands to the graphics card each frame (the drawing calls are wrapped, nothing else changes), once for the print as the
    // server describes it and once with a support column and a prime tower added to its first head's paths on the way in.
    if (!only || only === 'desktop') {
      const frames = async withExtras => {
        const context = await browser.newContext({
          viewport: { width: 1366, height: 800 },
          reducedMotion: 'reduce',
          serviceWorkers: 'block'
        });
        const page = await context.newPage();

        page.on('pageerror', e => errors.push(`script error (extras): ${e.message}`));
        await page.addInitScript(() => {
          try {
            localStorage.setItem('dejavu1.setup-seen', '1');
          } catch (e) {
            /* no storage */
          }

          const P = WebGL2RenderingContext.prototype;
          let acc = 0;

          window.__frames = [];
          [
            ['drawElements', 1, 0],
            ['drawArrays', 2, 0],
            ['drawElementsInstanced', 1, 1],
            ['drawArraysInstanced', 2, 1]
          ].forEach(([name, at, inst]) => {
            const original = P[name];
            P[name] = function (...a) {
              acc += a[at] * (inst ? a[a.length - 1] || 1 : 1);
              return original.apply(this, a);
            };
          });

          const ask = window.requestAnimationFrame.bind(window);

          window.requestAnimationFrame = cb =>
            ask(t => {
              if (acc) {
                window.__frames.push(acc);
                if (window.__frames.length > 80) window.__frames.shift();
              }
              acc = 0;
              return cb(t);
            });
        });

        if (withExtras) {
          await page.route('**/api/print/preview*', async route => {
            const response = await route.fetch();
            let data;

            try {
              data = await response.json();
            } catch (e) {
              return route.fulfill({ response });
            }

            const first = data && data.tools && Object.values(data.tools)[0];

            if (first && Array.isArray(data.layers)) {
              first.support = [];
              first.tower = [];
              for (let n = 0; n < data.layers.length; n++) {
                first.support.push([n, 0, 3000, 3000, 900, 0, 0, 900, -900, 0, 0, -900]);
                first.tower.push([n, 0, 24000, 24000, 900, 0, 0, 900, -900, 0, 0, -900]);
              }
            }

            return route.fulfill({ response, json: data });
          });
        }

        await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
        await sleep(1000);
        await page.mouse.move(683, 450);
        await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
        await waitFor(
          () =>
            page.evaluate(() => {
              const b = document.getElementById('twin-layers');
              return !!b && !b.hidden;
            }),
          60000
        );

        // Only frames with the print in them count: on a slow computer most of the frames so far are from before it was read.
        await page.evaluate(() => {
          window.__frames.length = 0;
        });
        await sleep(3000);
        await waitFor(() => page.evaluate(() => window.__frames.length >= 5), 60000);
        const list = await page.evaluate(() => window.__frames.slice(-30));

        await context.close();
        list.sort((a, b) => a - b);

        return list.length ? list[Math.floor(list.length / 2)] : 0;
      };

      const plain = await frames(false),
        extras = await frames(true);

      check(
        plain > 0 && extras > plain + 3000,
        `supports and a prime tower in the file add to what is drawn (${plain} then ${extras} elements a frame)`
      );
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

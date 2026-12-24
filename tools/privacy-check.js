#!/usr/bin/env node
/* Settings, Help, "What leaves this computer" (frontend/privacy.js, frontend/privacy.json), in a real browser.
 *
 *   node tools/privacy-check.js [--shots <folder>]
 *   node tools/privacy-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder, opens Settings and its Help group at 1366 and 390 px in light and dark,
 * and checks that the card draws every connection in privacy.json with where, when, what is sent and how to stop it, that an entry
 * opens, that the words are readable (contrast measured against the room's own gradient) and that nothing scrolls sideways.
 * tests/test_privacy_browser.py runs it. It never contacts a printer.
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

  const list = JSON.parse(fs.readFileSync(path.join(ROOT, 'frontend', 'privacy.json'), 'utf8'));
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-privacy-'));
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

  try {
    const errors = [];
    for (const [width, label, theme] of [
      [1366, 'desktop', 'light'],
      [390, 'phone', 'light'],
      [1366, 'dark desktop', 'dark']
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: width > 500 ? 900 : 844 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro#/settings', { waitUntil: 'load' });
      await page
        .locator('#tab-modules .set-groups')
        .first()
        .waitFor({ state: 'visible', timeout: 30000 });
      await page.mouse.move(Math.round(width / 2), 450); // a pointer starting in the corner opens the sidebar over the page
      await page
        .locator('#tab-modules .set-groups button', { hasText: 'Help' })
        .first()
        .click({ timeout: 30000 });
      await page
        .locator('#pv-list .pv-item')
        .first()
        .waitFor({ state: 'visible', timeout: 20000 })
        .catch(() => {});
      const count = await page.locator('#pv-list .pv-item').count();

      check(
        count === list.connections.length,
        `${label}: the card lists all ${list.connections.length} connections (got ${count})`
      );
      check(
        (await page.locator('#pv-sub').innerText()).startsWith(
          'Deja Vu1 sends no usage counts, no analytics and no crash reports'
        ),
        `${label}: it says first what is never sent`
      );
      check(
        (await page.locator('#pv-never li').count()) === list.never.length,
        `${label}: the "never" lines are shown`
      );
      const first = page.locator('#pv-list .pv-item').first();

      await first.locator('summary').click();
      const rows = (await first.locator('dt').allInnerTexts()).map(t => t.trim().toLowerCase());

      check(
        ['where', 'when', 'what is sent', 'how to stop it'].every(r => rows.includes(r)),
        `${label}: an entry opens to where, when, what is sent and how to stop it (${rows.join(', ')})`
      );
      check(
        (await page.locator('#pv-list h3').count()) === 2,
        `${label}: internet and own-network connections are told apart`
      );
      if (shotsAt)
        await page
          .locator('#privacy-card')
          .screenshot({ path: path.join(shotsAt, `privacy-${label}.png`) });
      const contrast = await page.evaluate(() => {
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

        const room = () => {
          const toks =
            getComputedStyle(document.body).backgroundImage.match(
              /(?:oklch|oklab|rgba?|color|hsla?)\([^)]*\)|#[0-9a-f]{3,8}/gi
            ) || [];
          const cs = toks
            .map(t => px(t))
            .filter(c => c[3] >= 250)
            .map(c => c.slice(0, 3));
          return cs.length ? cs : [[255, 255, 255]];
        };

        const solids = el => {
          const layers = [];
          let base = null;

          for (let e = el; e; e = e.parentElement) {
            const c = px(getComputedStyle(e).backgroundColor);
            if (c[3] === 0) continue;
            if (c[3] >= 250) {
              base = c.slice(0, 3);
              break;
            }
            layers.push(c);
          }

          return (base ? [base] : room()).map(b => {
            let out = b.slice();
            for (const c of layers.slice().reverse()) {
              const a = c[3] / 255;
              out = out.map((v, i) => c[i] * a + v * (1 - a));
            }
            return out;
          });
        };

        const ratio = el => {
          const a = lum(px(getComputedStyle(el).color));
          return Math.min(
            ...solids(el).map(b => {
              const l = lum(b);
              return Math.round(((Math.max(a, l) + 0.05) / (Math.min(a, l) + 0.05)) * 100) / 100;
            })
          );
        };

        const one = sel => document.querySelector(sel);

        return {
          title: ratio(one('.pv-item > summary b')),
          scope: ratio(one('.pv-scope')),
          term: ratio(one('.pv-item[open] dt')),
          text: ratio(one('.pv-item[open] dd')),
          never: ratio(one('.pv-never li')),
          heading: ratio(one('.pv-h'))
        };
      });

      check(
        Object.values(contrast).every(v => v >= 4.5),
        `${label}: the words are readable (contrast ${JSON.stringify(contrast)}; 4.5 needed)`
      );
      check(
        (await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0,
        `${label}: no sideways scroll`
      );
      await context.close();
    }

    check(
      errors.length === 0,
      'no script errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll privacy checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

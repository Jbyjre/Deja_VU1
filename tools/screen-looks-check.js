#!/usr/bin/env node
/* Settings, Look, The printer's screen (frontend/screen-looks.js, backend/screen_looks.py), in a real browser: the eight layouts, and
 * the box for what a person's own AI wrote.
 *
 *   node tools/screen-looks-check.js [--shots <folder>]
 *   node tools/screen-looks-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder, opens Settings, Look at 1366 and 390 px, pastes an answer the way an AI
 * writes one (chat words, a code fence, a comma too many, a made-up setting, a colour that is not a colour), and checks that the look is
 * shown with its notes in words, that the printer's own drawing of it arrives, that the message back to the AI and the instructions
 * reach the clipboard, that a clean look has no notes and a text with no look in it changes nothing and says why, and that nothing
 * scrolls sideways. tests/test_screen_looks_browser.py runs it. It never contacts a printer.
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

const MESSY =
  'Sure! Here is your look:\n```json\n{ "label": "Harbour dusk and a very long name", "base": "night", "accent": "3AA0FF",\n' +
  '  "layout": "timer", "wall": "plaid", "radius": 99, "sparkle": true, "warn": "banana",\n}\n```\nHope you like it!';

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

  const guide = fs.readFileSync(path.join(ROOT, 'frontend', 'screen-look-ai-guide.md'), 'utf8');
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-looks-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: {
      ...process.env,
      PORT: String(port),
      DEJAVU_DATA_DIR: data,
      DEJAVU_NO_BROWSER: '1',
      DEJAVU_TESTER: '0'
    }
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
    for (const [width, label] of [
      [1366, 'desktop'],
      [390, 'phone']
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: width > 500 ? 900 : 844 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      await context
        .grantPermissions(['clipboard-read', 'clipboard-write'], { origin: base })
        .catch(() => {});
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      await page.addInitScript(() => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
        } catch (e) {
          /* no storage */
        }
      });

      await page.goto(base + '/?nointro#/look', { waitUntil: 'load' });
      await page.locator('#screen-look-card').scrollIntoViewIfNeeded({ timeout: 30000 }); // it draws when it comes into view
      await page.locator('#slk-body .slk-grid').waitFor({ state: 'attached', timeout: 30000 });
      await page.locator('#slk-paste').waitFor({ state: 'visible', timeout: 30000 });

      const layouts = await page.locator('[data-slk-layout]').count();

      check(layouts === 8, `${label}: all eight layouts can be chosen (got ${layouts})`);
      check(
        (await page.locator('[data-slk-layout][aria-checked="true"]').count()) === 1,
        `${label}: the starting look's layout is shown as chosen`
      );

      await page.fill('#slk-paste', MESSY);
      await page.locator('[data-slk-do="show-pasted"]').click();
      await page.locator('#slk-notes li').first().waitFor({ state: 'visible', timeout: 15000 });
      const notes = await page.locator('#slk-notes li').allInnerTexts();
      const all = notes.join(' | ');

      check(/small typing slips/.test(all), `${label}: it says it fixed small typing slips`);
      check(
        /words around the look/.test(all),
        `${label}: it says the AI added words around the look`
      );
      check(
        /wall/.test(all) &&
          /plaid/.test(all) &&
          /gradient, glow, grid, dots, stripes, waves/.test(all),
        `${label}: it names the wall choice that does not exist and the choices`
      );
      check(
        /radius/.test(all) && /between 0 and 24/.test(all),
        `${label}: it says the radius was brought into range`
      );
      check(/sparkle/.test(all), `${label}: it names the setting the screen does not have`);
      check(/banana/.test(all), `${label}: it names the colour that is not a colour`);
      check(/longer than 24 letters/.test(all), `${label}: it says the name was shortened`);
      check(
        (await page.inputValue('#slk-name')).length <= 24,
        `${label}: the name box holds the shortened name`
      );
      check(
        (await page.locator('[data-slk-layout][aria-checked="true"]').first().innerText()) ===
          'Oven clock',
        `${label}: the layout the AI chose is the one shown`
      );
      check(
        (await page.inputValue('#slk-paste')) === MESSY,
        `${label}: what was pasted stays in its box, so it can be fixed and shown again`
      );

      await page.waitForFunction(
        () => {
          const i = document.getElementById('slk-shot');
          return i && i.src.startsWith('data:image/png') && i.naturalWidth === 480;
        },
        null,
        { timeout: 15000 }
      );
      check(
        await page
          .locator('#slk-shot')
          .evaluate(i => i.naturalWidth === 480 && i.naturalHeight === 320),
        `${label}: the printer's own drawing of the look arrives, 480 by 320`
      );

      const reply = page.locator('[data-slk-do="copy-reply"]');

      check(
        await reply.isVisible(),
        `${label}: the message back to the AI is offered when something needed fixing`
      );
      await reply.click();
      await sleep(300);
      const clip = await page.evaluate(() => navigator.clipboard.readText()).catch(() => '');

      check(
        /^Thanks, I tried your look/.test(clip) &&
          /sparkle/.test(clip) &&
          /one JSON file/.test(clip),
        `${label}: the message on the clipboard names the changes and asks for one JSON file`
      );
      await page.locator('[data-slk-do="copy-guide"]').click();
      await sleep(600);
      const copied = await page.evaluate(() => navigator.clipboard.readText()).catch(() => '');

      check(
        copied.trim() === guide.trim(),
        `${label}: Copy instructions for my AI puts the whole guide on the clipboard`
      );

      if (shotsAt)
        await page
          .locator('#screen-look-card')
          .screenshot({ path: path.join(shotsAt, `look-maker-${label}.png`) });

      await page.fill('#slk-paste', '{"label": "Clean", "accent": "#3AA0FF"}');
      await page.locator('[data-slk-do="show-pasted"]').click();
      await page.waitForFunction(
        () =>
          document.getElementById('slk-name') &&
          document.getElementById('slk-name').value === 'Clean',
        null,
        { timeout: 15000 }
      );
      check(
        (await page.locator('#slk-notes li').count()) === 0,
        `${label}: a clean look has no notes`
      );
      check(
        await page.locator('[data-slk-do="copy-reply"]').isHidden(),
        `${label}: and no message back to the AI`
      );

      await page.fill('#slk-paste', 'I made you a lovely look, enjoy!');
      const refused = page.waitForResponse(r => r.url().includes('/api/screen-looks/read'), {
        timeout: 15000
      });

      await page.locator('[data-slk-do="show-pasted"]').click();
      const answer = await refused;
      const said = await answer.json().catch(() => ({}));

      check(
        answer.status() === 400 && /couldn.t find a look/.test(said.error || ''),
        `${label}: a text with no look in it is refused in words (${answer.status()}: ${said.error})`
      );
      await sleep(300);
      check(
        (await page.inputValue('#slk-name')) === 'Clean',
        `${label}: and the look being made stays as it was`
      );

      const wide = await page.evaluate(
        () => document.scrollingElement.scrollWidth - window.innerWidth
      );

      check(wide <= 1, `${label}: nothing scrolls sideways (${wide} px over)`);
      await context.close();
    }

    check(errors.length === 0, `no script errors (${errors.join('; ')})`);
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll screen look checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

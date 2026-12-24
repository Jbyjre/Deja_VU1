#!/usr/bin/env node
/* Photographs the app's own 3D twin swinging from side to side, for the printer screen's start-up (onprinter/dvscreen/twin_frames.bin).
 *
 * The printer's screen has no WebGL, so it plays back pictures of the real twin instead of drawing its own model.
 * This script starts the app on demo data, opens the twin, turns it 10 degrees at a time with the arrow key the twin
 * already has and saves one PNG per step. tools/make-screen-twin.py packs the PNGs into the file the screen reads.
 *
 *   node tools/bake-screen-twin.js <output folder> [--steps 19] [--degrees 5] [--width 960] [--lift 60] [--zoom 0]
 *
 * Needs Playwright and Chromium (DEJAVU_BROWSER names the Chromium file). Exit code 1 when either is missing.
 */
'use strict';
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
  console.error('Playwright for Node is not installed');
  process.exit(1);
}

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const option = (name, fallback) =>
  args.indexOf(name) >= 0 ? args[args.indexOf(name) + 1] : fallback;
const out = args.find((a, i) => !a.startsWith('--') && !(i > 0 && args[i - 1].startsWith('--')));

if (!out) {
  console.error(
    'usage: node tools/bake-screen-twin.js <output folder> [--steps 19] [--degrees 5] [--width 960] [--lift 60] [--zoom 0]'
  );
  process.exit(1);
}

const STEPS = Math.max(2, parseInt(option('--steps', '19'), 10)); // pictures along the swing
const DEG = parseFloat(option('--degrees', '5')); // how far the twin turns between two pictures
const W = Math.max(320, parseInt(option('--width', '960'), 10)),
  H = Math.round((W * 2) / 3);
const LIFT = parseInt(option('--lift', '60'), 10); // pixels the printer is moved up to leave room for words
const ZOOM = parseInt(option('--zoom', '0'), 10); // key presses of zoom: + is 1.2 times closer, - is 1.2 times further

fs.mkdirSync(out, { recursive: true });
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

(async () => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-twinbake-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  let browser;

  try {
    browser = await chromium.launch({
      executablePath: process.env.DEJAVU_BROWSER || undefined,
      args: [
        '--no-sandbox',
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-unsafe-swiftshader',
        '--ignore-gpu-blocklist'
      ]
    });

    const context = await browser.newContext({
      viewport: { width: W, height: H },
      deviceScaleFactor: 1,
      reducedMotion: 'reduce',
      serviceWorkers: 'block'
    });
    const page = await context.newPage();

    await page.addInitScript(() => {
      try {
        localStorage.setItem('dejavu1.setup-seen', '1');
        localStorage.setItem('dejavu1.pref.theme', 'dark');
      } catch (e) {
        /* no storage */
      }
    });

    await page.goto(`http://localhost:${port}/?nointro#/printer`, { waitUntil: 'load' });
    await sleep(1000);
    await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
    const canvas = page.locator('#twin-model canvas').first();

    await canvas.waitFor({ state: 'visible', timeout: 60000 });
    await sleep(4000);

    // The twin alone, on its own studio background, at the screen's 3:2 shape: no labels, no page around it.
    await page.addStyleTag({
      content:
        'body *{visibility:hidden!important}#twin-model,#twin-model *{visibility:visible!important}' +
        '#twin-model{position:fixed!important;left:0;top:0;width:' +
        W +
        'px!important;height:' +
        H +
        'px!important;z-index:99999}' +
        '#twin-model .twin3d{width:100%!important;height:100%!important}#twin-model canvas{width:' +
        W +
        'px!important;height:' +
        H +
        'px!important}' +
        '#twin-model .twin3d>*:not(canvas){display:none!important}'
    });

    await page.evaluate(() => window.dispatchEvent(new Event('resize')));
    await sleep(1500);
    await canvas.focus();
    const cx = W / 2,
      cy = H / 2;

    const drag = async (dx, dy, shift) => {
      if (shift) await page.keyboard.down('Shift');
      await page.mouse.move(cx, cy);
      await page.mouse.down();
      await page.mouse.move(cx + dx / 2, cy + dy / 2, { steps: 3 });
      await page.mouse.move(cx + dx, cy + dy, { steps: 3 });
      await sleep(80);
      await page.mouse.up();
      if (shift) await page.keyboard.up('Shift');
      await sleep(250);
    };

    for (let k = 0; k < Math.abs(ZOOM); k++) await page.keyboard.press(ZOOM > 0 ? '+' : '-');
    await sleep(300);
    if (false && process.env.BAKE_DEBUG)
      console.log(
        JSON.stringify(
          await page.evaluate(() =>
            [
              ...document.querySelectorAll('#twin-model, #twin-model .twin3d, #twin-model canvas')
            ].map(e => [
              e.className || e.id,
              Math.round(e.getBoundingClientRect().left),
              Math.round(e.getBoundingClientRect().top),
              Math.round(e.getBoundingClientRect().width),
              Math.round(e.getBoundingClientRect().height),
              e.width || 0
            ])
          )
        )
      );

    await drag(0, -LIFT, true); // move the printer up, leaving the bottom for words
    await drag(((STEPS - 1) * DEG) / 2 / 0.4, 0, false); // turn to the left end of the swing (a drag of 1 px turns 0.4 degrees)
    for (let i = 0; i < STEPS; i++) {
      // The twin draws fewer pixels while it moves and the full size once it has rested: wait for the full size.
      for (
        let k = 0;
        k < 40 &&
        !(await page.evaluate(w => {
          const c = document.querySelector('#twin-model canvas');
          return c && c.width >= w;
        }, W));
        k++
      )
        await sleep(250);

      await sleep(400);
      await page.screenshot({
        path: path.join(out, 'twin-' + String(i).padStart(3, '0') + '.png')
      });
      await drag(-DEG / 0.4, 0, false);
    }

    console.log('saved ' + STEPS + ' pictures to ' + out);
  } finally {
    if (browser) await browser.close();
    server.kill();
  }
})().catch(e => {
  console.error((e && e.message) || e);
  process.exit(1);
});

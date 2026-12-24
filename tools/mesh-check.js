#!/usr/bin/env node
/*
 * In a real browser: the Bed mesh card's notes, the guided measure, the kept meshes and the mesh on the twin's bed.
 *
 * Runs on demo data (a simulated printer), so nothing here reaches a printer. It opens the Bed mesh sheet on the idle demo printer and checks:
 * the shape of the mesh in words and the one thing to do, the layer height remembered, Keep it, the guided measure (the checkbox that must be
 * ticked, its steps, its end, the new mesh kept and compared with the one before), View, Forget in two steps, the same card refusing to
 * measure while a print runs, the twin painting the mesh the right way round (front left is front left), and that nothing overflows a phone.
 * Light, dark and a phone.
 *
 *   node tools/mesh-check.js [--shots <folder>]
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-mesh-'));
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
    ]) {
      // A fresh data folder for each look would need a restart; the kept list is emptied through the page's own Forget instead.
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 900 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
          errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
          localStorage.setItem('dejavu1.printer', 'u1-garage');
          localStorage.removeItem('dejavu1.meshLayer');
          localStorage.removeItem('dejavu1.meshOnTwin');
        } catch (e) {
          /* no storage */
        }
      }, theme);
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /\/api\/printer\/(mesh|control\/mesh)/.test(r.url()))
          posts.push(
            r
              .url()
              .replace(/^.*\/api\//, '')
              .replace(/\?.*$/, '')
          );
      });

      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const open = page.locator('#cp-dock [data-open="mesh"]');

      await open.waitFor({ state: 'visible', timeout: 30000 });
      await waitFor(async () => !(await open.isDisabled()), 20000);
      await open.click();
      const care = page.locator('#pp-mesh-care');

      await care.locator('#mcare-say .mcare-advice').waitFor({ state: 'visible', timeout: 20000 });
      const text = sel => page.$eval(sel, n => n.textContent.replace(/\s+/g, ' ').trim());
      const rows = () => page.locator('#mcare-kept .mcare-row').count();

      const clean = async () => {
        /* start from nothing kept */
        for (let i = 0; i < 40 && (await rows()) > 0; i++) {
          const before = await rows();
          await page.locator('#mcare-kept [data-mcare="forget"]').first().click();
          await page.locator('#mcare-kept [data-mcare="forget-yes"]').click();
          // the row stays, asking "Forget this record?", until the server answers: wait for it to go, not a set time
          await waitFor(async () => (await rows()) < before, 10000);
        }
      };

      // The demo printer keeps its mesh between looks: start each look from "no mesh in use".
      if (await page.locator('#pp-mesh-body [data-mesh="clear"]').count()) {
        await page.locator('#pp-mesh-body [data-mesh="clear"]').click();
        await waitFor(async () => /holds no mesh right now/.test(await text('#mcare-say')), 10000);
      }

      // A printer that holds no mesh says so and asks for one measure; the printer's own card then loads a saved mesh.
      const empty = await text('#mcare-say');

      check(
        /holds no mesh right now/.test(empty) && /Measure the bed once/.test(empty),
        `${label}: with no mesh loaded the card says so and advises one measure`
      );
      await page.locator('#pp-mesh-body [data-mesh="load"]').click();
      await care
        .locator('#mcare-say .mcare-words li')
        .first()
        .waitFor({ state: 'visible', timeout: 20000 });

      // What the mesh says.
      const say = await text('#mcare-say');
      const words = await page.locator('#mcare-say .mcare-words li').allTextContents();

      check(
        words.length >= 2 && words.every(w => w.length > 15),
        `${label}: the mesh is described in plain sentences (${words.length} lines)`
      );
      check(
        /One thing to do:/.test(say) && (await page.locator('.mcare-advice').count()) === 1,
        `${label}: one thing to do is given, with its reason`
      );
      check(/Demo meshes, made up/.test(say), `${label}: demo meshes are labelled as made up`);
      check(
        !/overheat|too hot|should be heated/i.test(say),
        `${label}: no claim about heat that has no source`
      );
      const link = await page
        .locator('.mcare-advice a')
        .first()
        .getAttribute('href')
        .catch(() => null);

      check(
        !link || /^https:\/\//.test(link),
        `${label}: a source link, when there is one, is https`
      );

      // The layer height is remembered.
      await clean();
      await page.selectOption('#mcare-layer', '0.28');
      await waitFor(
        async () =>
          (await page.evaluate(() => localStorage.getItem('dejavu1.meshLayer'))) === '0.28',
        3000
      );
      check(
        (await page.evaluate(() => localStorage.getItem('dejavu1.meshLayer'))) === '0.28',
        `${label}: the layer height is remembered`
      );
      await sleep(500);
      check(
        (await page.$eval('#mcare-layer', s => s.value)) === '0.28',
        `${label}: the layer height stays chosen after the card redraws`
      );

      // Keep it.
      await sleep(400);
      check((await rows()) === 0, `${label}: nothing is kept to begin with`);
      const keep = page.locator('[data-mcare="keep"]');

      check((await keep.count()) === 1, `${label}: the printer's own mesh offers Keep it`);
      await keep.click();
      await waitFor(async () => (await rows()) === 1, 8000);
      check(
        (await rows()) === 1 && (await page.locator('[data-mcare="keep"]').count()) === 0,
        `${label}: Keep it adds one record and the button goes away`
      );
      check(
        /Kept, so the next mesh can be compared/.test(await text('#mcare-say')),
        `${label}: the card says the mesh is kept`
      );
      check(
        /same as the printer's mesh now/.test(await text('#mcare-kept')),
        `${label}: the kept record says it is the printer's mesh now`
      );

      // The measure: the checkbox is required, the steps show, the result is kept and compared.
      const start = page.locator('[data-mcare="start"]');

      check(
        await start.isDisabled(),
        `${label}: Start the measure is off until "The bed is clear" is ticked`
      );
      await page.locator('#mcare-heat').check();
      check(
        await page.locator('.mcare-heat-fields').isVisible(),
        `${label}: Heat the bed first shows its temperature and wait`
      );
      check(
        (await page.evaluate(() => document.activeElement && document.activeElement.id)) ===
          'mcare-heat',
        `${label}: the keyboard focus stays on the box that was ticked`
      );
      await page.locator('#mcare-heat').uncheck();
      await page.locator('#mcare-clear').check();
      check(!(await start.isDisabled()), `${label}: ticking "The bed is clear" turns Start on`);
      await start.click();
      await page
        .locator('#mcare-measure .mcare-steps')
        .first()
        .waitFor({ state: 'visible', timeout: 10000 });
      const steps = await page.locator('#mcare-measure .mcare-step').count();

      check(steps >= 4, `${label}: the measure shows its steps (${steps})`);
      check(
        (await page.locator('#mcare-measure [role="status"]').count()) >= 1,
        `${label}: the steps are announced politely (role status)`
      );
      const done = await waitFor(
        async () =>
          (await page.locator('#mcare-measure .mcare-last[data-state="done"]').count()) === 1,
        45000,
        300
      );

      check(!!done, `${label}: the measure runs to the end`);
      await waitFor(async () => (await rows()) === 2, 8000);
      check((await rows()) === 2, `${label}: the new mesh is kept beside the first (2 of 30)`);
      check(
        /2 of 30/.test(await text('#mcare-kept')),
        `${label}: the count and the limit are shown`
      );
      const changeText = await page.locator('#mcare-say details.mcare-change summary').count();

      check(changeText === 1, `${label}: the new mesh is compared with the one before it`);
      await page.locator('#mcare-say details.mcare-change summary').click();
      const figs = await page.locator('#mcare-say .mcare-figures dd').allTextContents();

      check(
        figs.length === 6 && figs.every(f => /mm$/.test(f)),
        `${label}: the comparison lists six figures in mm (${figs.join(' | ')})`
      );
      check(
        posts.some(p => p === 'printer/control/mesh-measure') &&
          posts.some(p => p === 'printer/mesh/keep'),
        `${label}: the right routes were posted (${[...new Set(posts)].join(', ')})`
      );

      // View and Forget in two steps.
      const first = page.locator('#mcare-kept .mcare-row').first();

      await first.locator('[data-mcare="view"]').click();
      check(
        (await page.locator('#mcare-kept .mcare-big').count()) === 1 &&
          (await first.locator('[data-mcare="view"]').getAttribute('aria-expanded')) === 'true',
        `${label}: View opens a larger picture and says it is open`
      );
      await first.locator('[data-mcare="view"]').click();
      check(
        (await page.locator('#mcare-kept .mcare-big').count()) === 0,
        `${label}: Hide closes it`
      );
      await first.locator('[data-mcare="forget"]').click();
      check(
        (await page.locator('[data-mcare="forget-yes"]').count()) === 1 && (await rows()) === 2,
        `${label}: Forget asks first and nothing is lost yet`
      );
      await page.locator('[data-mcare="forget-no"]').click();
      check(
        (await rows()) === 2 && (await page.locator('[data-mcare="forget-yes"]').count()) === 0,
        `${label}: No keeps the record`
      );

      // The twin paints the mesh: the Workshop hands its model over, the box paints it, unticking takes it off, and the picture really changes.
      const canvas = page.locator('#twin-model canvas').first();

      await waitFor(async () => (await canvas.count()) > 0 && (await canvas.isVisible()), 20000);

      const shot = async () => {
        await sleep(900);
        return canvas.screenshot();
      };

      const before = await shot();
      const again = await shot();
      const still = before.equals(again);

      await page.locator('#mcare-twin-on').check();
      const on = await waitFor(() => page.evaluate(() => MeshCare.paintTwin()), 6000);

      check(on === true, `${label}: ticking the twin box paints the printer's mesh on the twin`);
      check(
        (await page.evaluate(() => localStorage.getItem('dejavu1.meshOnTwin'))) === '1',
        `${label}: the twin choice is remembered`
      );
      await page.locator('[data-mcare="look"]').click();
      await waitFor(
        async () =>
          (await page.locator('#twin-case [data-case="glass"]').getAttribute('aria-pressed')) ===
          'true',
        4000
      );
      check(
        (await page.locator('#twin-case [data-case="glass"]').getAttribute('aria-pressed')) ===
          'true' &&
          (await page.locator('#wf-views [data-view="top"]').getAttribute('aria-pressed')) ===
            'true',
        `${label}: the look button turns the twin's case see-through and its view to the top`
      );
      const painted = await shot();

      check(
        !still || !before.equals(painted),
        `${label}: the twin's picture changes when the mesh is painted${still ? '' : ' (the picture was moving, so the pixel compare is skipped)'}`
      );
      if (shotsAt)
        fs.writeFileSync(path.join(shotsAt, `twin-${label.replace(/ /g, '-')}.png`), painted);
      await page.locator('#mcare-twin-on').uncheck();
      const off = await waitFor(
        async () => (await page.evaluate(() => MeshCare.paintTwin())) === false,
        6000
      );

      check(off === true, `${label}: unticking takes the colours off again`);
      const bare = await shot();

      check(
        !still || !painted.equals(bare),
        `${label}: the twin's picture changes back when the colours are taken off${still ? '' : ' (skipped, moving)'}`
      );
      await page.evaluate(() => {
        document.querySelector('#twin-case [data-case="closed"]').click();
        document.querySelector('#wf-views [data-view="iso"]').click();
      });

      // Orientation: a mesh that is low at the front left and high at the back right must paint that way on the plate.
      const spots = await page.evaluate(() => {
        const rows = 5,
          cols = 5;
        const probed = Array.from({ length: rows }, () => Array(cols).fill(0));

        probed[0][0] = -0.3;
        probed[rows - 1][cols - 1] = 0.3;
        const m = { probed, mesh_min: [20, 20], mesh_max: [250, 250], lowest: -0.3, highest: 0.3 };
        const art = Twin3DShapes.plateArt(m, PrinterExtras.meshColour);
        const x = art.getContext('2d');

        const at = (mx, my) =>
          Array.from(
            x.getImageData(Math.round((mx + 3) * 2), Math.round((282 - my) * 2), 1, 1).data
          );

        return {
          frontLeft: at(20, 20),
          backRight: at(250, 250),
          frontRight: at(250, 20),
          backLeft: at(20, 250)
        };
      });
      const bluer = p => p[2] - p[0],
        warmer = p => p[0] - p[2];

      check(
        bluer(spots.frontLeft) > 8 &&
          warmer(spots.backRight) > 8 &&
          Math.abs(bluer(spots.frontRight)) < 8 &&
          Math.abs(bluer(spots.backLeft)) < 8,
        `${label}: the lowest corner paints blue at the front left and the highest warm at the back right of the plate (${spots.frontLeft} / ${spots.backRight})`
      );

      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, `mesh-${label.replace(/ /g, '-')}.png`) });

      // Nothing runs wider than the card, and the controls are big enough to press.
      const fit = await page.evaluate(() => {
        const host = document.getElementById('pp-mesh-care');
        const wide = [...host.querySelectorAll('*')]
          .filter(n => {
            const r = n.getBoundingClientRect();
            const h = host.getBoundingClientRect();
            return r.width > 0 && (r.right > h.right + 1 || r.left < h.left - 1);
          })
          .map(n => n.className || n.tagName);
        const small = [...host.querySelectorAll('button, select, input, summary')]
          .filter(n => {
            const r = n.getBoundingClientRect();
            return r.width > 0 && (r.height < 24 || r.width < 24);
          })
          .map(n => n.id || n.textContent.trim().slice(0, 20));

        return { wide, small };
      });

      check(
        fit.wide.length === 0,
        `${label}: nothing runs outside the card (${fit.wide.slice(0, 3).join(', ')})`
      );
      check(
        fit.small.length === 0,
        `${label}: every control is at least 24 px (${fit.small.slice(0, 3).join(', ')})`
      );

      // While a print runs the card will not measure.
      if (!phone && theme === 'light') {
        await page.evaluate(() => Workshop.selectPrinter('u1-workshop'));
        await waitFor(async () => /printing or paused/.test(await text('#mcare-measure')), 15000);
        check(
          /printing or paused/.test(await text('#mcare-measure')),
          `${label}: while a print runs the card says why it will not measure`
        );
        await page
          .locator('#mcare-clear')
          .check()
          .catch(() => {});
        check(
          await page.locator('[data-mcare="start"]').isDisabled(),
          `${label}: Start stays off while a print runs, even with the box ticked`
        );
        await page.evaluate(() => Workshop.selectPrinter('u1-garage'));
        await waitFor(
          async () => (await page.locator('#mcare-kept .mcare-row').count()) === 2,
          10000
        );
      }

      await clean();
      await context.close();
    }
  } finally {
    await browser.close();
    server.kill();
    fs.rmSync(data, { recursive: true, force: true });
  }

  check(
    errors.length === 0,
    `no script or console errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
  );
  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll bed mesh checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

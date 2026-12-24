#!/usr/bin/env node
/* The Slicer's calibration prints (frontend/slicer-calibrate.js, backend/calibration.py), in a real browser.
 *
 *   node tools/calibration-check.js                   every check
 *   node tools/calibration-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/calibration-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py) and demo data, and drives the card the way
 * a person would. The real engine and a real printer are never needed. tests/test_calibration_browser.py runs it.
 *
 *   card       the toolbar opens the card; the five tests are listed; the printer's command list decides the "printer lists it" line
 *   tower      Put the tower on the plate: one object, on the chosen head; a second model blocks the slice, in words
 *   slice      the stand-in engine slices it; the saved file carries the tuning command before its first layer; the slice report says so
 *   isolation  nothing the test wants is saved into the person's own settings, and the server's working profile goes back to theirs
 *   result     the readings from the printed tower give the number, and Keep it writes it into that head's filament numbers
 *   stop       Stop the test removes the chip and the overlay
 *   phone      at 390 px the card fits and nothing scrolls sideways
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const flag = name => args.includes(name);

const opt = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

const sleep = ms => new Promise(r => setTimeout(r, ms));

function findChromium(playwright) {
  const candidates = [
    process.env.DEJAVU_BROWSER,
    '/usr/bin/chromium',
    '/opt/pw-browsers/chromium',
    '/usr/bin/chromium-browser'
  ];
  try {
    candidates.push(playwright.chromium.executablePath());
  } catch (e) {
    /* no bundled browser */
  }

  return candidates.find(p => p && fs.existsSync(p)) || null;
}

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
        let body = '';
        res.on('data', c => (body += c));
        res.on('end', () => resolve({ status: res.statusCode, body }));
      })
      .on('error', reject);
  });

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-cal-'));
  const engine = path.join(tmp, 'engine');

  execFileSync(
    'python3',
    [path.join(ROOT, 'tools', 'stand-in-engine.py'), '--make-engine', engine],
    { stdio: 'ignore' }
  );
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: path.join(tmp, 'data'),
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0',
    DEJAVU_SLICER_PATH: path.join(engine, 'bin', 'snapmaker-orca')
  };
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child, tmp };
    } catch (e) {
      /* not up yet */
    }

    await sleep(200);
  }

  child.kill();
  throw new Error('The server did not answer /api/health within 20 seconds');
}

const results = { passed: 0, failed: [] };

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (ok) results.passed++;
  else results.failed.push(what);
};

async function open(browser, base, size, dark) {
  const context = await browser.newContext({ viewport: size, serviceWorkers: 'block' });
  await context.addInitScript(d => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      localStorage.setItem('dejavu1.printer', 'u1-studio');
      if (d) localStorage.setItem('dejavu1.pref.theme', 'dark');
    } catch (e) {
      /* no storage */
    }
  }, !!dark);
  const page = await context.newPage();
  const errors = [];

  page.on('pageerror', e => errors.push(String(e && e.message ? e.message : e)));
  page.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
      errors.push('console: ' + m.text().slice(0, 200));
  });
  await page.goto(base + '/?nointro#/slicer', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(
    () =>
      window.SL &&
      SL.state &&
      SL.state.model &&
      SL.state.view &&
      typeof showTab === 'function' &&
      document.readyState === 'complete',
    null,
    { timeout: 40000 }
  );
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) {
      t.checked = true;
      t.dispatchEvent(new Event('change'));
    }
  });

  await page.waitForTimeout(1800);
  await page
    .waitForFunction(() => SL.state.work && SL.state.work.data, null, { timeout: 15000 })
    .catch(() => {});

  return { context, page, errors };
}

const objects = page =>
  page.evaluate(() =>
    SL.state.model
      .onPlate()
      .map(o => ({ name: o.name, file: o.sourceName, tool: o.tool, hidden: o.hidden }))
  );

const openCard = async page => {
  await page.click('#sl-t-calibrate');
  await page.waitForSelector('#sl-cal #sl-cal-plan code, #sl-cal .sl-bad', { timeout: 15000 });
};

const pickTest = async (page, id) => {
  await page.click(`[data-cal-test="${id}"]`);
  await page.waitForFunction(
    i => document.querySelector(`[data-cal-test="${i}"]`)?.getAttribute('aria-pressed') === 'true',
    id
  );
  await page.waitForSelector('#sl-cal-plan code, #sl-cal-plan .sl-bad', { timeout: 15000 });
  await page.waitForTimeout(400);
};

async function main() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (e) {
    console.error('Playwright for Node is not installed');
    process.exit(2);
  }

  const executablePath = findChromium(playwright);

  if (!executablePath) {
    console.error('No Chromium was found (set DEJAVU_BROWSER)');
    process.exit(2);
  }
  if (flag('--probe')) process.exit(0);
  const shots = opt('--shots');
  if (shots) fs.mkdirSync(shots, { recursive: true });
  const browser = await playwright.chromium.launch({
    executablePath,
    args: ['--no-sandbox', '--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist']
  });
  const server = await startServer();

  try {
    const { context, page, errors } = await open(browser, server.base, {
      width: 1366,
      height: 800
    });

    /* ---- card ---- */
    await openCard(page);
    const tests = await page.$$eval('[data-cal-test]', b => b.map(x => x.textContent.trim()));

    check(tests.length === 5, `the card lists five tests: ${tests.join(' | ')}`);
    check(
      await page.$eval(
        '#sl-cal',
        el => el.getAttribute('role') === 'dialog' && !!el.getAttribute('aria-label')
      ),
      'the card is a named dialog'
    );
    await pickTest(page, 'pressure_advance');
    const pa = await page.$eval('#sl-cal-plan', el => ({
      cmd: el.querySelector('code').textContent,
      text: el.innerText
    }));

    check(
      /TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START=0 FACTOR=0?\.005/.test(
        pa.cmd
      ),
      `pressure advance shows Klipper's own command: ${pa.cmd}`
    );
    check(
      /The printer lists/.test(pa.text),
      `the demo printer lists TUNING_TOWER, so the card says so: ${pa.text.replace(/\s+/g, ' ').slice(0, 260)}`
    );
    await pickTest(page, 'retraction');
    const rt = await page.$eval('#sl-cal-plan', el => el.innerText);

    check(
      /does not list SET_RETRACTION/.test(rt),
      `retraction says plainly that the demo printer does not list SET_RETRACTION: ${rt.replace(/\s+/g, ' ').slice(0, 260)}`
    );
    await pickTest(page, 'temperature');
    await page.fill('[data-cal-p="start"]', '230');
    await page.waitForSelector('.sl-cal-bands li', { timeout: 10000 });
    const bands = await page.$$eval('.sl-cal-bands li', li =>
      li.map(x => x.innerText.replace(/\s+/g, ' '))
    );

    check(
      bands.length >= 3 && bands.every(b => /°C$/.test(b)),
      `temperature lists its bands from the bottom: ${bands.length} bands, first ${bands[0]}`
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'calibration-1366-light.png') });

    /* ---- tower ---- */
    await pickTest(page, 'pressure_advance');
    await page.click('#sl-cal-put');
    await page.waitForFunction(() => !!SL.state.calibration, null, { timeout: 20000 });
    const objs = await objects(page);

    check(
      objs.length === 1 && /^calibration-pressure-advance/.test(objs[0].file) && objs[0].tool === 0,
      `the tower is the one object on the plate: ${JSON.stringify(objs)}`
    );
    check(
      await page
        .$eval('#sl-cal-chip', el => /Pressure advance/.test(el.textContent))
        .catch(() => false),
      'the slice bar carries a chip that names the test'
    );
    await page.evaluate(() => SL.model && 0);
    const blocked = await page.evaluate(async () => {
      const keep = SL.state.model.onPlate()[0];
      SL.state.model.add({
        name: 'extra.stl',
        mesh: keep.mesh,
        sourceName: keep.sourceName,
        tool: 0
      });

      try {
        SL.calibrate.forSlice();
        return 'did not refuse';
      } catch (e) {
        return e.message;
      }
    });

    check(
      /only its tower/.test(blocked),
      `a plate with another model is refused in words: ${blocked.slice(0, 90)}`
    );
    await page.evaluate(() => {
      const o = SL.state.model.onPlate().find(x => x.name === 'extra.stl');
      SL.state.model.remove([o.id]);
    });

    /* ---- slice ---- */
    const before = await page.evaluate(() => ({
      overrides: JSON.stringify(SL.state.overrides),
      tune: JSON.stringify(SL.state.preset.tune),
      saved: localStorage.getItem('dejavu1.slicer.settings') || ''
    }));

    await page.click('#sl-slice');
    await page.waitForFunction(() => ['done', 'failed'].includes(SL.state.slice.state), null, {
      timeout: 60000
    });
    const sliced = await page.evaluate(() => ({
      state: SL.state.slice.state,
      error: SL.state.slice.error,
      result: SL.state.slice.result && {
        name: SL.state.slice.result.name,
        cal: SL.state.slice.result.report && SL.state.slice.result.report.calibration
      }
    }));

    check(
      sliced.state === 'done',
      `the stand-in engine slices the tower${sliced.error ? ': ' + sliced.error : ''}`
    );
    if (sliced.state === 'done') {
      const gcode = (
        await get(server.base + '/api/files/raw?name=' + encodeURIComponent(sliced.result.name))
      ).body;
      const lines = gcode.split('\n');
      const tower = lines.findIndex(l => /^TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE/.test(l));
      const layer = lines.findIndex(l => l.startsWith(';LAYER_CHANGE'));

      check(
        tower > 0 && layer > tower,
        `the tuning command is in the file before the first layer (line ${tower + 1}, first layer at line ${layer + 1})`
      );
      check(
        sliced.result.cal &&
          sliced.result.cal.test === 'pressure_advance' &&
          Array.isArray(sliced.result.cal.lines),
        `the slice report names the test: ${JSON.stringify(sliced.result.cal)}`
      );
    }

    /* ---- isolation ---- */
    const after = await page.evaluate(() => ({
      overrides: JSON.stringify(SL.state.overrides),
      tune: JSON.stringify(SL.state.preset.tune),
      saved: localStorage.getItem('dejavu1.slicer.settings') || ''
    }));

    check(
      before.overrides === after.overrides &&
        before.tune === after.tune &&
        before.saved === after.saved,
      "the test left the person's own overrides, filament numbers and saved settings as they were"
    );
    await page.waitForTimeout(1500);
    const working = JSON.parse((await get(server.base + '/api/slicer/working')).body);
    const opts = (working.profile && working.profile.options) || working.options || {};

    check(
      !('sparse_infill_density' in opts) || String(opts.sparse_infill_density) !== '0',
      "the server's working profile went back to the person's settings after the slice"
    );

    /* ---- result ---- */
    await page.click('#sl-t-calibrate').catch(() => {});
    if (!(await page.$('#sl-cal'))) await page.click('#sl-t-calibrate');
    await page.waitForSelector('#sl-cal-res [data-cal-r="height"]', { timeout: 10000 });
    await page.fill('[data-cal-r="height"]', '12.9');
    await page.click('#sl-cal-work');
    await page.waitForSelector('.sl-cal-answer', { timeout: 10000 });
    const answer = await page.$eval('.sl-cal-answer', el => el.textContent);

    check(/0\.0645/.test(answer), `12.9 mm on the pressure advance tower reads 0.0645: ${answer}`);
    await page.click('#sl-cal-keep');
    const kept = await page.evaluate(() => SL.state.preset.tune[0].pressure_advance);

    check(
      Math.abs(kept - 0.0645) < 1e-9,
      `Keep it writes pressure advance ${kept} into T0's filament numbers`
    );
    if (shots)
      await page.screenshot({ path: path.join(shots, 'calibration-result-1366-light.png') });

    /* ---- stop ---- */
    await page.click('#sl-cal-stop');
    await page.waitForFunction(() => !SL.state.calibration);
    check(!(await page.$('#sl-cal-chip')), 'Stop the test removes the chip from the slice bar');
    check(
      errors.length === 0,
      `no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
    );
    await context.close();

    /* ---- phone ---- */
    const phone = await open(browser, server.base, { width: 390, height: 800 });

    await openCard(phone.page);
    const fit = await phone.page.evaluate(() => {
      const c = document.getElementById('sl-cal').getBoundingClientRect();
      return { l: c.left, r: c.right, w: innerWidth, sx: document.documentElement.scrollWidth };
    });

    check(
      fit.l >= 0 && fit.r <= fit.w + 0.5 && fit.sx <= fit.w + 1,
      `at 390 px the card fits the screen and nothing scrolls sideways (${Math.round(fit.l)}–${Math.round(fit.r)} of ${fit.w})`
    );
    if (shots) await phone.page.screenshot({ path: path.join(shots, 'calibration-390-light.png') });
    check(phone.errors.length === 0, 'no page errors on the phone layout');
    await phone.context.close();

    if (shots) {
      const dark = await open(browser, server.base, { width: 1366, height: 800 }, true);
      await openCard(dark.page);
      await dark.page.screenshot({ path: path.join(shots, 'calibration-1366-dark.png') });
      await dark.context.close();
    }
  } finally {
    await browser.close();
    server.child.kill();
    try {
      fs.rmSync(server.tmp, { recursive: true, force: true });
    } catch (e) {
      /* left behind */
    }
  }

  console.log(`\n${results.passed} passed, ${results.failed.length} failed`);
  process.exit(results.failed.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

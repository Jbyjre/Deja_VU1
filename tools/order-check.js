#!/usr/bin/env node
/* The Slicer's print order card (frontend/slicer-order.js, slicer-sequence.js), in a real browser.
 *
 *   node tools/order-check.js                   every check
 *   node tools/order-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/order-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py) and demo data, puts the sample
 * model on the plate several times and drives the card the way a person would. The real engine and a real printer are never needed.
 * tests/test_order_browser.py runs it.
 *
 *   switch     the toolbar opens the card; the switch sets and clears the engine's print sequence setting
 *   numbers    with no clearance number the checks say they could not run; typed numbers turn them on and go to the engine as printer settings
 *   problems   objects too close, and an object too tall to print before another, are named on the card and in the plate's problem list
 *   order      the buttons and "Tallest last" change the order; the plate saved for a slice lists the objects in that order, and only while the switch is on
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
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-ord-'));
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

const post = (url, data) =>
  new Promise((resolve, reject) => {
    const body = JSON.stringify(data || {});
    const req = http.request(
      url,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) }
      },
      res => {
        let out = '';
        res.on('data', c => (out += c));
        res.on('end', () => resolve({ status: res.statusCode, body: out }));
      }
    );

    req.on('error', reject);
    req.end(body);
  });

/* The benchy three times, named a, b and c, standing where each check wants them. */
async function plate(page, spots) {
  await page.evaluate(async n => {
    SL.state.model.clear();
    for (let i = 0; i < n; i++) await SL.openFromLibrary('3dbenchy.stl');
  }, spots.length);
  await page.waitForFunction(n => SL.state.model.onPlate().length === n, spots.length, {
    timeout: 20000
  });
  await page.evaluate(spots => {
    const m = SL.state.model,
      objs = m.onPlate();
    objs.forEach((o, i) => {
      m.rename ? m.rename(o.id, 'ABC'[i]) : (o.name = 'ABC'[i]);
      m.place(o.id, { x: spots[i][0], y: spots[i][1] });
      if (spots[i][2]) m.scaleBy(o.id, spots[i][2]);
    });
  }, spots);
}

const setSwitch = async (page, want) => {
  const now = await page.$eval('#sl-ord-on', i => i.checked);
  if (now !== want) await page.click('#sl-ord .sl-switch');
  await page.waitForFunction(w => document.getElementById('sl-ord-on').checked === w, want);
};

const names = page =>
  page.$$eval('.sl-ord-row .sl-name', els => els.map(e => e.textContent.trim()));
const checkText = page =>
  page.$eval('#sl-ord-check', el => el.innerText.replace(/\s+/g, ' ').trim());

const typeNumbers = async (page, v) => {
  for (const [k, val] of Object.entries(v)) {
    await page.fill(`[data-ord-f="${k}"]`, String(val));
    await page.dispatchEvent(`[data-ord-f="${k}"]`, 'change');
  }
  await page.waitForTimeout(300);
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
    await post(server.base + '/api/files/samples', {});
    for (let i = 0; i < 60; i++) {
      const l = JSON.parse((await get(server.base + '/api/files')).body);
      if ((l.files || []).some(f => f.name === '3dbenchy.stl')) break;
      await sleep(500);
    }

    const { context, page, errors } = await open(browser, server.base, {
      width: 1366,
      height: 800
    });
    const sent = { plates: [], working: [] };

    page.on('request', req => {
      try {
        if (req.method() !== 'POST') return;
        if (/\/api\/files\/plate/.test(req.url())) sent.plates.push(JSON.parse(req.postData()));
        if (/\/api\/slicer\/working$/.test(req.url().split('?')[0]))
          sent.working.push(JSON.parse(req.postData()));
      } catch (e) {
        /* not a JSON body */
      }
    });

    /* ---- switch ---- */
    await plate(page, [
      [60, 60],
      [200, 60],
      [130, 200]
    ]);
    await page.click('#sl-t-order');
    await page.waitForSelector('#sl-ord #sl-ord-on');
    check(
      await page.$eval(
        '#sl-ord',
        el =>
          el.getAttribute('role') === 'dialog' && el.getAttribute('aria-label') === 'Print order'
      ),
      'the card is a named dialog'
    );
    check(
      await page.$eval('#sl-ord-body', el => el.hidden),
      'with the switch off the order and the numbers are not shown'
    );
    check(
      await page.evaluate(
        () => !SL.order.sequenceOn() && SL.state.overrides.print_sequence === undefined
      ),
      'the setting is off and untouched to start with'
    );
    await setSwitch(page, true);
    check(
      await page.evaluate(
        () => SL.state.overrides.print_sequence === 'by object' && SL.order.sequenceOn()
      ),
      'the switch sets the engine\'s print sequence to "by object"'
    );
    check(await page.$eval('#sl-ord-body', el => !el.hidden), 'the order and the numbers appear');
    check(
      JSON.stringify(await names(page)) === '["A","B","C"]',
      `the objects are listed in the order they were added: ${JSON.stringify(await names(page))}`
    );

    /* ---- numbers ---- */
    const none = await checkText(page);
    const engineKnows = await page.evaluate(() =>
      Object.keys(SL.order.values()).filter(k => SL.order.values()[k] !== null)
    );

    if (!engineKnows.length)
      check(
        /not checked/.test(none) && /no number/.test(none),
        `with no number from the engine the card says what it could not check: ${none.slice(0, 160)}`
      );

    check(
      await page.$eval('#sl-ord-src-radius', el => /not known|engine/.test(el.textContent)),
      'each number says where it comes from'
    );
    await typeNumbers(page, { radius: 30, lid: 100, rod: 100 });
    const clear = await checkText(page);

    check(/clear each other/.test(clear), `far enough apart and low enough: ${clear}`);
    check(
      await page.evaluate(
        () => JSON.stringify(SL.order.values()) === '{"radius":30,"lid":100,"rod":100}'
      ),
      'the typed numbers are the ones used'
    );
    check(
      await page.$eval('#sl-ord-src-radius', el => /typed by you/.test(el.textContent)),
      'a typed number says so'
    );
    await page.waitForFunction(() => true);
    await page.waitForTimeout(900);
    const lastWorking = sent.working[sent.working.length - 1];

    check(
      lastWorking &&
        lastWorking.machine_options &&
        lastWorking.machine_options.extruder_clearance_radius === 30 &&
        lastWorking.machine_options.extruder_clearance_height_to_rod === 100,
      `the typed numbers go to the engine as printer settings: ${JSON.stringify(lastWorking && lastWorking.machine_options)}`
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'order-1366-light.png') });

    /* ---- problems ---- */
    await page.evaluate(() => {
      const m = SL.state.model,
        o = m.onPlate();
      m.place(o[1].id, { x: 95, y: 60 });
    });
    await page.waitForFunction(
      () => /apart/.test(document.getElementById('sl-ord-check').innerText),
      null,
      { timeout: 8000 }
    );
    const near = await checkText(page);

    check(
      /A and B are \d/.test(near) && /at least 30 mm/.test(near),
      `two objects too close are named with the gap and the limit: ${near.slice(0, 200)}`
    );
    const flagged = await page.$$eval('.sl-ord-row.is-bad .sl-name', els =>
      els.map(e => e.textContent)
    );

    check(
      JSON.stringify(flagged) === '["A","B"]',
      `their rows are marked: ${JSON.stringify(flagged)}`
    );
    const listed = await page.evaluate(() =>
      SL.state.problems
        .filter(p => p.kind === 'seq-near')
        .map(p => ({ text: p.text, level: p.level, fix: p.fix && p.fix.action, ids: p.ids.length }))
    );

    check(
      listed.length === 1 &&
        /A and B/.test(listed[0].text) &&
        listed[0].level === 'warn' &&
        listed[0].fix === 'order',
      `the same problem is in the plate's problem list as a warning with a button that opens the card: ${JSON.stringify(listed)}`
    );
    await page.evaluate(() => SL.order.close());
    check(
      await page.evaluate(
        () => SL.fixAction('order') === true && !!document.getElementById('sl-ord')
      ),
      "the problem's button opens the card again"
    );
    check(
      await page.evaluate(() => SL.state.model.canSlice()),
      'a warning never stops a slice: the engine has the last word'
    );
    await page.evaluate(() => {
      const m = SL.state.model,
        o = m.onPlate();
      m.place(o[1].id, { x: 200, y: 60 });
    });
    await page.waitForFunction(
      () => /clear each other/.test(document.getElementById('sl-ord-check').innerText),
      null,
      { timeout: 8000 }
    );

    /* ---- height and order ---- */
    await plate(page, [
      [80, 70, 2],
      [215, 60],
      [130, 210]
    ]);
    await page.waitForSelector('#sl-ord');
    await typeNumbers(page, { radius: 20, lid: 60, rod: 60 });
    const tall = await checkText(page);

    check(
      /A is [\d.]+ mm tall and prints before B/.test(tall) && /at most 60 mm/.test(tall),
      `a tall object printed before another is named: ${tall.slice(0, 220)}`
    );
    await page.click('#sl-ord-tall');
    check(
      JSON.stringify(await names(page)) === '["B","C","A"]',
      `Tallest last puts the tall one at the end: ${JSON.stringify(await names(page))}`
    );
    check(/clear each other/.test(await checkText(page)), 'and the problem is gone');
    await page.click('.sl-ord-row[data-id] .sl-ord-down >> nth=0');
    check(
      JSON.stringify(await names(page)) === '["C","B","A"]',
      `the down button moves an object later: ${JSON.stringify(await names(page))}`
    );
    await page.click('.sl-ord-row .sl-ord-up >> nth=2');
    check(
      JSON.stringify(await names(page)) === '["C","A","B"]',
      `the up button moves it earlier: ${JSON.stringify(await names(page))}`
    );
    check(
      (await page.$eval('.sl-ord-row:first-child .sl-ord-up', b => b.disabled)) &&
        (await page.$eval('.sl-ord-row:last-child .sl-ord-down', b => b.disabled)),
      'the first object cannot go earlier and the last cannot go later'
    );

    /* ---- the file the engine reads ---- */
    sent.plates.length = 0;
    await page.click('#sl-slice');
    await page.waitForFunction(() => ['done', 'failed'].includes(SL.state.slice.state), null, {
      timeout: 60000
    });
    const label = r => r.label;
    const order = sent.plates.length
      ? sent.plates[sent.plates.length - 1].objects.map(label)
      : null;

    check(
      JSON.stringify(order) === '["C","A","B"]',
      `the plate saved for the slice lists the objects in the order set: ${JSON.stringify(order)}`
    );
    check(
      await page.evaluate(() => SL.state.slice.state === 'done'),
      'the stand-in engine slices it'
    );
    await setSwitch(page, false);
    check(
      await page.evaluate(
        () => SL.state.overrides.print_sequence === undefined && !SL.order.sequenceOn()
      ),
      "switching off puts the setting back to the preset's own (nothing is left behind)"
    );
    sent.plates.length = 0;
    await page.click('#sl-slice');
    await page.waitForFunction(() => ['done', 'failed'].includes(SL.state.slice.state), null, {
      timeout: 60000
    });
    const off = sent.plates[sent.plates.length - 1].objects.map(label);

    check(
      JSON.stringify(off) === '["A","B","C"]',
      `with the switch off the plate keeps its own order: ${JSON.stringify(off)}`
    );
    await page.waitForTimeout(700);
    const lastOff = sent.working[sent.working.length - 1];

    check(
      lastOff && Object.keys(lastOff.machine_options || {}).length === 0,
      `and no clearance number goes to the engine: ${JSON.stringify(lastOff && lastOff.machine_options)}`
    );
    check(
      errors.length === 0,
      `no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
    );
    await context.close();

    /* ---- phone ---- */
    const phone = await open(browser, server.base, { width: 390, height: 800 });

    await plate(phone.page, [
      [60, 60],
      [200, 60],
      [130, 200]
    ]);
    await phone.page.click('#sl-t-order');
    await phone.page.waitForSelector('#sl-ord');
    await setSwitch(phone.page, true);
    const fit = await phone.page.evaluate(() => {
      const c = document.getElementById('sl-ord').getBoundingClientRect();
      return { l: c.left, r: c.right, w: innerWidth, sx: document.documentElement.scrollWidth };
    });

    check(
      fit.l >= 0 && fit.r <= fit.w + 0.5 && fit.sx <= fit.w + 1,
      `at 390 px the card fits the screen and nothing scrolls sideways (${Math.round(fit.l)}–${Math.round(fit.r)} of ${fit.w})`
    );
    if (shots) await phone.page.screenshot({ path: path.join(shots, 'order-390-light.png') });
    check(phone.errors.length === 0, 'no page errors on the phone layout');
    await phone.context.close();

    if (shots) {
      const dark = await open(browser, server.base, { width: 1366, height: 800 }, true);
      await plate(dark.page, [
        [60, 60],
        [95, 60],
        [130, 200]
      ]);
      await dark.page.click('#sl-t-order');
      await dark.page.waitForSelector('#sl-ord');
      await setSwitch(dark.page, true);
      await typeNumbers(dark.page, { radius: 30, lid: 40, rod: 40 });
      await dark.page.screenshot({ path: path.join(shots, 'order-1366-dark.png') });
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

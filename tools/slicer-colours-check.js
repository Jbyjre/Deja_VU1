#!/usr/bin/env node
/* The Slicer's Colours by height and blends card (frontend/slicer-colours.js), in a real browser.
 *
 *   node tools/slicer-colours-check.js                   every check
 *   node tools/slicer-colours-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/slicer-colours-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py, which writes a pause and a head
 * change where the engine's JSON asks) and demo data, puts the sample model on the plate and drives the card the way a person would.
 * tests/test_slicer_colours_browser.py runs it.
 *
 *   open       the toolbar opens a named dialog with three parts
 *   height     a change is added, typed in millimetres or layers, turned into a head change; a second head on the plate stops the slice in words
 *   slice      the plate saved for the slice carries the plan, the stand-in engine slices it and the server reads both changes back from the file
 *   blend      a blend of two heads shows its predicted colour, is given to the selected object and travels with the plate
 *   tower      the tower's place, its walls' head and Beam interlocking go to the engine's settings; mixed materials get Snapmaker's bonding advice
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
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-mix-'));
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

async function benchies(page, tools) {
  await page.evaluate(async tools => {
    SL.state.model.clear();
    for (const t of tools) {
      await SL.openFromLibrary('3dbenchy.stl');
    }
  }, tools);
  await page.waitForFunction(n => SL.state.model.onPlate().length === n, tools.length, {
    timeout: 20000
  });
  await page.evaluate(tools => {
    const m = SL.state.model,
      objs = m.onPlate();
    objs.forEach((o, i) => {
      m.place(o.id, { x: 70 + i * 90, y: 120 });
      if (tools[i]) m.setTool([o.id], tools[i]);
    });
    SL.prepare.afterChange('tool', []);
  }, tools);
}

const checkText = page =>
  page.$eval('#sl-mix-check', el => el.innerText.replace(/\s+/g, ' ').trim());

const lastJob = async base => {
  const j = JSON.parse((await get(base + '/api/slicer/jobs')).body);
  return (j.jobs || [])[0] || null;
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
    const sent = { plates: [] };

    page.on('request', req => {
      try {
        if (req.method() === 'POST' && /\/api\/files\/plate/.test(req.url()))
          sent.plates.push(JSON.parse(req.postData()));
      } catch (e) {
        /* not JSON */
      }
    });

    /* ---- open ---- */
    await benchies(page, [0]);
    await page.click('#sl-t-mix');
    await page.waitForSelector('#sl-mix #sl-mix-add');
    check(
      await page.$eval(
        '#sl-mix',
        el =>
          el.getAttribute('role') === 'dialog' &&
          el.getAttribute('aria-label') === 'Colours by height and blends'
      ),
      'the toolbar opens the card as a named dialog'
    );
    const parts = await page.$$eval('#sl-mix h3', els => els.map(e => e.textContent.trim()));

    check(
      JSON.stringify(parts) === '["By height","Blends","Prime tower"]',
      `it has three parts: ${JSON.stringify(parts)}`
    );
    check(
      (await page.$$eval('#sl-mix .sl-mix-row', r => r.length)) === 0,
      'a new plate has no changes and no blends'
    );

    /* ---- height ---- */
    await page.click('#sl-mix-add');
    await page.waitForSelector('[data-mix-z="0"]');
    check(
      await page.$eval('[data-mix-kind="0"]', s => s.value === 'pause'),
      'Add a change adds a pause to swap a spool'
    );
    await page.click('[data-mix-unit="layer"]');
    const asLayer = await page.$eval('[data-mix-z="0"]', i => ({
      v: i.value,
      other: i.closest('li').querySelector('.sl-mix-other').textContent
    }));

    check(
      /^\d+$/.test(asLayer.v) && / mm$/.test(asLayer.other),
      `the height can be typed as a layer, with the millimetres beside it (${asLayer.v}, ${asLayer.other})`
    );
    await page.click('[data-mix-unit="mm"]');
    await page.fill('[data-mix-z="0"]', '4');
    await page.dispatchEvent('[data-mix-z="0"]', 'change');
    await page.selectOption('[data-mix-kind="0"]', 'h3');
    const p1 = await page.evaluate(() => SL.mix.forSave());

    check(
      p1 &&
        p1.changes.length === 1 &&
        p1.changes[0].z === 4 &&
        p1.changes[0].kind === 'head' &&
        p1.changes[0].head === 3,
      `a typed height and "Switch to T2" make a head change at 4 mm: ${JSON.stringify(p1)}`
    );
    check(
      (await page.$('[data-i="0"] .sl-mix-sw')) !== null && (await checkText(page)) === '',
      "the row shows the head's colour and the plan has no problem"
    );
    await page.evaluate(async () => {
      await SL.openFromLibrary('3dbenchy.stl');
      const m = SL.state.model,
        o = m.onPlate()[1];
      m.place(o.id, { x: 200, y: 120 });
      m.setTool([o.id], 1);
      SL.prepare.afterChange('tool', []);
      SL.mix.open();
    });

    await page.waitForFunction(
      () => /one head/.test(document.getElementById('sl-mix-check').innerText),
      null,
      { timeout: 8000 }
    );
    const why = await page.evaluate(() => ({
      off: document.getElementById('sl-slice').disabled,
      why: (document.getElementById('sl-go-why') || {}).textContent || '',
      listed: SL.state.problems.some(p => p.kind === 'mix' && p.level === 'error')
    }));

    check(
      why.off && /one head/.test(why.why) && why.listed,
      `with a second head on the plate the head change cannot work: Slice plate waits and says why (${why.why.slice(0, 120)})`
    );
    await page.evaluate(() => {
      const m = SL.state.model;
      m.remove([m.onPlate()[1].id]);
      SL.prepare.afterChange('tool', []);
      SL.mix.open();
    });

    await page.waitForFunction(() => !document.getElementById('sl-slice').disabled, null, {
      timeout: 8000
    });
    check(true, 'removing the second head lets the plate slice again');
    await page.click('#sl-mix-add');
    await page.waitForSelector('[data-mix-z="1"]');
    await page.fill('[data-mix-z="1"]', '2');
    await page.dispatchEvent('[data-mix-z="1"]', 'change');
    await page.fill('[data-mix-note="1"]', 'Load blue');
    const order = await page.$$eval('#sl-mix-changes [data-mix-z]', els => els.map(e => e.value));

    check(
      JSON.stringify(order) === '["2","4"]',
      `the list is sorted lowest first: ${JSON.stringify(order)}`
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'colours-1366-light.png') });

    /* ---- slice ---- */
    sent.plates.length = 0;
    await page.click('#sl-slice');
    await page.waitForFunction(() => ['done', 'failed'].includes(SL.state.slice.state), null, {
      timeout: 60000
    });
    const saved = sent.plates.length ? sent.plates[sent.plates.length - 1].colours : null;

    check(
      saved &&
        JSON.stringify(saved.changes) ===
          '[{"z":4,"kind":"head","head":3},{"z":2,"kind":"pause","note":"Load blue"}]',
      `the plate saved for the slice carries the plan: ${JSON.stringify(saved)}`
    );
    const job = await lastJob(server.base);
    const rows = job && job.report && job.report.colours;

    check(
      (await page.evaluate(() => SL.state.slice.state === 'done')) &&
        Array.isArray(rows) &&
        rows.length === 2 &&
        rows.every(r => r.ok),
      `the stand-in engine slices it and the server finds the pause and the head change in the file: ${JSON.stringify(rows)}`
    );

    /* ---- blend ---- */
    await page.evaluate(() => {
      SL.preview.onPage && SL.state.page !== 'prepare' && SL.ui && SL.ui.page
        ? SL.ui.page('prepare')
        : null;
      SL.mix.open();
    });

    await page.click('#sl-mix [data-mix-del="0"]');
    await page.click('#sl-mix [data-mix-del="0"]');
    check(
      await page.evaluate(() => SL.mix.forSave() === null),
      'removing both changes empties the plan'
    );
    await page.click('#sl-mix-badd');
    await page.waitForSelector('[data-mix-ratio="0"]');
    await page.selectOption('[data-mix-ratio="0"]', '2:1');
    const look = await page.$eval('.sl-mix-look code', c => c.textContent);

    check(/^#[0-9a-f]{6}$/.test(look), `the blend shows the colour it should read as: ${look}`);
    await page.evaluate(() => {
      const m = SL.state.model;
      m.selected = new Set([m.onPlate()[0].id]);
      SL.mix.open();
    });
    await page.click('[data-mix-use="0"]');
    const used = await page.evaluate(() => ({
      blend: SL.state.model.onPlate()[0].blend,
      users: document.querySelector('.sl-mix-users').textContent,
      heads: SL.state.model.heads()
    }));

    check(
      used.blend === 0 && /One object/.test(used.users),
      `Use for the selected gives the object the blend (${used.users})`
    );
    check(
      JSON.stringify(used.heads) === '[0,1]',
      `the plate now counts both of the blend's heads, so the prime tower comes up: ${JSON.stringify(used.heads)}`
    );
    sent.plates.length = 0;
    await page.click('#sl-slice');
    await page.waitForFunction(() => ['done', 'failed'].includes(SL.state.slice.state), null, {
      timeout: 60000
    });
    const sb = sent.plates[sent.plates.length - 1];

    check(
      sb &&
        sb.colours &&
        JSON.stringify(sb.colours.blends) === '[{"a":1,"b":2,"ratio":"2:1"}]' &&
        sb.objects[0].blend === 0 &&
        (await page.evaluate(() => SL.state.slice.state === 'done')),
      `the blend travels with the plate and the object names it, and the plate slices: ${JSON.stringify(sb && sb.colours)}`
    );

    /* ---- tower ---- */
    await page.evaluate(() => {
      SL.state.heads[1].material = 'PETG';
      SL.mix.open();
    });
    const advice = await page.$eval('#sl-mix', el => el.innerText.replace(/\s+/g, ' '));

    check(
      /PLA and PETG bond weakly/.test(advice) &&
        /Beam interlocking strengthens the joint/.test(advice),
      "PLA with PETG gets Snapmaker's bonding advice and Beam interlocking is offered"
    );
    await page.click('#sl-mix .sl-switch');
    check(
      await page.evaluate(() => SL.state.overrides.interlocking_beam === true),
      "the switch turns on the engine's Beam interlocking"
    );
    await page.fill('[data-mix-pos="wipe_tower_x"]', '100');
    await page.dispatchEvent('[data-mix-pos="wipe_tower_x"]', 'change');
    const tower = await page.evaluate(() => ({
      x: SL.state.overrides.wipe_tower_x,
      at: SL.state.model.tower && SL.state.model.tower.x - SL.state.model.tower.w / 2
    }));

    check(
      tower.x === 100 && Math.abs(tower.at - 100) < 0.01,
      `a typed X moves the tower on the plate and goes to the engine (${JSON.stringify(tower)})`
    );
    await page.selectOption('#sl-mix-tf', '2');
    check(
      await page.evaluate(() => SL.state.overrides.wipe_tower_filament === 2),
      'Tower walls sets which head prints the tower'
    );
    await page.evaluate(async () => {
      SL.state.heads[2].material = 'PC';
      await SL.openFromLibrary('3dbenchy.stl');
      const m = SL.state.model,
        o = m.onPlate()[1];
      m.place(o.id, { x: 200, y: 120 });
      m.setTool([o.id], 2);
      SL.prepare.afterChange('tool', []);
      SL.mix.open();
    });

    const pc = await page.$eval('#sl-mix', el => el.innerText.replace(/\s+/g, ' '));

    check(
      /PC bonds strongly with every other material on this plate/.test(pc),
      'with PLA, PETG and PC on the plate the head that bonds with both others is named'
    );
    await page.click('[data-mix-tower="3"]');
    check(
      await page.evaluate(() => SL.state.overrides.wipe_tower_filament === 3),
      'its button prints the tower with that head (T2)'
    );
    check(
      errors.length === 0,
      `no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
    );
    if (shots) {
      await page.evaluate(() => {
        SL.state.heads[1].material = 'PETG';
        SL.mix.open();
      });
      await page.screenshot({ path: path.join(shots, 'colours-1366-blend.png') });
    }

    await context.close();

    /* ---- phone ---- */
    const phone = await open(browser, server.base, { width: 390, height: 800 });

    await benchies(phone.page, [0]);
    await phone.page.evaluate(() => {
      const p = SL.mix.plan();
      p.changes.push({ z: 4, kind: 'pause', note: 'Load blue' });
      p.blends.push({ a: 1, b: 2, ratio: '1:1' });
      SL.mix.open();
    });

    await phone.page.waitForSelector('#sl-mix .sl-mix-row');
    const fit = await phone.page.evaluate(() => {
      const c = document.getElementById('sl-mix').getBoundingClientRect();
      return { l: c.left, r: c.right, w: innerWidth, sx: document.documentElement.scrollWidth };
    });

    check(
      fit.l >= 0 && fit.r <= fit.w + 0.5 && fit.sx <= fit.w + 1,
      `at 390 px the card fits the screen and nothing scrolls sideways (${Math.round(fit.l)}-${Math.round(fit.r)} of ${fit.w})`
    );
    if (shots) {
      await phone.page.screenshot({ path: path.join(shots, 'colours-390-light.png') });
      await phone.page
        .locator('#sl-mix')
        .screenshot({ path: path.join(shots, 'colours-390-card.png') });
    }

    check(phone.errors.length === 0, 'no page errors on the phone layout');
    await phone.context.close();

    if (shots) {
      const dark = await open(browser, server.base, { width: 1366, height: 800 }, true);
      await benchies(dark.page, [0]);
      await dark.page.evaluate(() => {
        const p = SL.mix.plan();
        p.changes.push({ z: 4, kind: 'head', head: 3 }, { z: 2, kind: 'pause', note: 'Load blue' });
        p.blends.push({ a: 1, b: 2, ratio: '2:1' });
        SL.mix.open();
      });

      await dark.page.waitForSelector('#sl-mix .sl-mix-row');
      await dark.page.screenshot({ path: path.join(shots, 'colours-1366-dark.png') });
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

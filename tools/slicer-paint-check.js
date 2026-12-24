#!/usr/bin/env node
/* The Slicer's painting and its projects with several plates, in a real browser.
 *
 *   node tools/slicer-paint-check.js                     every check
 *   node tools/slicer-paint-check.js --shots <folder>    also writes pictures at 1366 and 390 px, light and dark
 *   node tools/slicer-paint-check.js --probe             only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py), turns on
 * demo data and drives the Slicer the way a person would. Nothing leaves this computer. Prints one line per check; exits 0 only when all
 * passed. tests/test_slicer_paint_browser.py runs it.
 *
 *   paint      N opens colour painting; a drag on the model paints it with the chosen head, Shift erases, undo takes a stroke back,
 *              Fill at 180 degrees paints the whole model, Finer triangles splits each triangle in four, the plate needs the painted head
 *   supports   L opens support painting; a green spot on an object with supports off says so and its button turns them on
 *   save       the painted model is saved to Files as a 3MF whose triangles carry the paint, and the plate slices with it
 *   plates     a second plate, a name typed on its tab, an object moved there, the whole project saved as one 3MF with both plates, and
 *              that file opened again on two plates with the same names
 *   import     a project made with three plates in another slicer opens with its objects on three plates
 *   phone      at 390 px, light and dark, the painting panel fits and nothing scrolls sideways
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

const request = (url, method, body, type) =>
  new Promise((resolve, reject) => {
    const req = http.request(
      url,
      { method, headers: body ? { 'Content-Type': type, 'Content-Length': body.length } : {} },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => resolve({ status: res.statusCode, body: Buffer.concat(chunks) }));
      }
    );
    req.on('error', reject);
    req.end(body);
  });

const getJSON = async url => JSON.parse((await request(url, 'GET')).body.toString());

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-paint-'));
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
      if ((await request(base + '/api/health', 'GET')).status === 200) return { base, child, tmp };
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
  page.on('dialog', d => d.accept());
  await page.goto(base + '/?nointro#/slicer', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(
    () =>
      window.SL &&
      SL.state &&
      SL.state.model &&
      SL.state.view &&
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

  await page.waitForTimeout(1500);
  await page
    .waitForFunction(() => SL.state.work && SL.state.work.data, null, { timeout: 15000 })
    .catch(() => {});

  return { context, page, errors };
}

/* Where on the screen the model is: the middle of its box, checked to be on the model itself. */
const onModel = page =>
  page.evaluate(() => {
    const m = SL.state.model,
      o = m.onPlate()[0],
      b = SlicerModel.boundsOf(o),
      v = SL.state.view;
    for (const f of [0.5, 0.35, 0.65, 0.2]) {
      const p = v.toScreen([b.centre[0], b.centre[1], b.min[2] + (b.max[2] - b.min[2]) * f]);
      if (v.pickAt(p[0], p[1]).id === o.id) return { x: p[0], y: p[1] };
    }
    return null;
  });

const painted = (page, key = 'paint') =>
  page.evaluate(k => {
    const o = SL.state.model.onPlate()[0],
      a = o[k];
    const counts = {};
    if (a) for (const s of a) if (s) counts[s] = (counts[s] || 0) + 1;
    return {
      total: o.mesh.positions.length / 9,
      counts,
      n: Object.values(counts).reduce((x, y) => x + y, 0)
    };
  }, key);

const drag = async (page, from, dx, dy, shift) => {
  if (shift) await page.keyboard.down('Shift');
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x + dx, from.y + dy, { steps: 10 });
  await page.mouse.up();
  if (shift) await page.keyboard.up('Shift');
  await page.waitForTimeout(250);
};

const fits = page =>
  page.evaluate(() => {
    const box = document.getElementById('sl-insp'),
      r = box && box.getBoundingClientRect();
    return {
      sideways: document.documentElement.scrollWidth > window.innerWidth + 2,
      panel: !!r && r.width > 0 && r.left >= -1 && r.right <= window.innerWidth + 1
    };
  });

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
    await request(
      server.base + '/api/files/samples',
      'POST',
      Buffer.from('{}'),
      'application/json'
    );
    for (let i = 0; i < 60; i++) {
      const l = await getJSON(server.base + '/api/files');
      if ((l.files || []).some(f => f.name === '3dbenchy.stl')) break;
      await sleep(500);
    }

    /* ---- paint ---- */
    const { context, page, errors } = await open(browser, server.base, {
      width: 1366,
      height: 800
    });

    await page.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
    await page.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
      timeout: 15000
    });
    await page.waitForTimeout(600);
    await page.evaluate(() => {
      const m = SL.state.model,
        id = m.onPlate()[0].id;
      m.selected = new Set([id]);
      SL.state.view.select([id]);
      SL.prepare.renderInspector();
      SL.prepare.refreshTools();
    });

    await page.mouse.move(5, 400);
    await page.keyboard.press('n');
    await page.waitForTimeout(300);
    const panel = await page.evaluate(() => ({
      tool: SL.state.tool,
      title: document.querySelector('#sl-insp .sl-ih b')?.textContent,
      heads: document.querySelectorAll('#sl-insp [data-phead]').length,
      button: document
        .querySelector('#sl-tools [data-tool="paint"], [data-tool="paint"]')
        ?.getAttribute('aria-pressed')
    }));

    check(
      panel.tool === 'paint' && panel.title === 'Paint colours' && panel.heads === 4,
      `N opens colour painting with the four heads: ${JSON.stringify(panel)}`
    );
    await page.click('#sl-insp [data-phead="3"]'); // paint with T2
    await page.fill('#sl-p-size', '6');
    await page.dispatchEvent('#sl-p-size', 'input');
    const at = await onModel(page);

    check(!!at, 'the model can be found on the screen');
    if (at) {
      const camBefore = await page.evaluate(() =>
        JSON.stringify([SL.state.view.yaw, SL.state.view.pitch])
      );
      await drag(page, at, 30, 0);
      const p1 = await painted(page);

      check(
        p1.n > 0 && p1.n < p1.total && Object.keys(p1.counts).join() === '3',
        `a drag on the model paints part of it with T2: ${p1.n} of ${p1.total} triangles`
      );
      check(
        (await page.evaluate(() => JSON.stringify([SL.state.view.yaw, SL.state.view.pitch]))) ===
          camBefore,
        'painting does not turn the view'
      );
      const say = await page.evaluate(() => document.getElementById('sl-p-say')?.textContent || '');

      check(
        /Painted: T2 on/.test(say) && /T0, its own head/.test(say),
        `the panel says what is painted: ${say}`
      );
      const heads = await page.evaluate(() => SL.state.model.heads());

      check(
        heads.includes(0) && heads.includes(2),
        `the plate now needs the painted head too: ${heads}`
      );
      await drag(page, at, 30, 0, true);
      const p2 = await painted(page);

      check(p2.n < p1.n, `Shift and a drag erases: ${p1.n} then ${p2.n}`);
      await page.keyboard.press('Control+z');
      await page.waitForTimeout(250);
      check((await painted(page)).n === p1.n, 'Ctrl Z takes the erasing back');
      await page.keyboard.press('Control+z');
      await page.waitForTimeout(250);
      check((await painted(page)).n === 0, 'and Ctrl Z again takes the first stroke back');
      await page.keyboard.press('Control+y');
      await page.waitForTimeout(250);
      check((await painted(page)).n === p1.n, 'Ctrl Y paints it again');
      await page.click('#sl-insp [data-pmode="fill"]');
      await page.fill('#sl-p-angle', '180');
      await page.dispatchEvent('#sl-p-angle', 'input');
      await page.click('#sl-insp [data-phead="2"]'); // T1
      const at2 = await onModel(page);

      await page.mouse.click(at2.x, at2.y);
      await page.waitForTimeout(300);
      const p3 = await painted(page);

      // 180 degrees never stops at an edge, so the fill covers the whole surface it starts on (the Benchy's few loose triangles are apart)
      check(
        p3.n >= p3.total * 0.99 && Object.keys(p3.counts).join() === '2',
        `Fill at 180 degrees paints the whole surface with T1: ${JSON.stringify(p3.counts)} of ${p3.total}`
      );
      await page.keyboard.press('Control+z');
      await page.waitForTimeout(250);
      if (shots) await page.screenshot({ path: path.join(shots, 'paint-1366-light.png') });
      const before = (await painted(page)).total;

      await page.click('#sl-p-finer');
      await page.waitForTimeout(600);
      const p4 = await painted(page);

      check(
        p4.total === before * 4 && p4.n === p1.n * 4,
        `Finer triangles splits each triangle in four and the painting follows: ${before} to ${p4.total}, ${p1.n} to ${p4.n} painted`
      );
      const count = await page.evaluate(
        () => document.getElementById('sl-p-count')?.textContent || ''
      );

      check(
        count.replace(/\D/g, '') === String(p4.total),
        `the panel shows the new triangle count: ${count}`
      );
    }

    /* ---- supports ---- */
    await page.keyboard.press('l');
    await page.waitForTimeout(300);
    const sup = await page.evaluate(() => ({
      tool: SL.state.tool,
      title: document.querySelector('#sl-insp .sl-ih b')?.textContent,
      kinds: [...document.querySelectorAll('#sl-insp [data-psup]')].map(b => b.textContent.trim())
    }));

    check(
      sup.tool === 'supports' &&
        sup.title === 'Paint supports' &&
        sup.kinds.join('|') === 'Supports here|No supports here',
      `L opens support painting: ${JSON.stringify(sup)}`
    );
    await page.click('#sl-insp [data-pmode="brush"]');
    const at3 = await onModel(page);
    if (at3) await drag(page, at3, 20, 0);
    const s1 = await painted(page, 'supports');

    check(
      s1.n > 0 && Object.keys(s1.counts).join() === '1',
      `a drag marks where supports go: ${s1.n} triangles`
    );
    const warn = await page.evaluate(
      () => document.querySelector('#sl-insp .sl-p-warn')?.textContent || ''
    );

    check(
      /green spots print no supports/.test(warn),
      `with supports off, the panel says the green spots print nothing: ${warn}`
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'supports-1366-light.png') });
    await page.click('#sl-p-supon');
    await page.waitForTimeout(300);
    const on = await page.evaluate(() => ({
      s: SL.state.model.onPlate()[0].settings.enable_support,
      warn: !!document.querySelector('#sl-insp .sl-p-warn')
    }));

    check(
      on.s === true && !on.warn,
      `Turn supports on for this object turns them on and the warning goes: ${JSON.stringify(on)}`
    );

    /* ---- save and slice ---- */
    await page.keyboard.press('m');
    await page.waitForTimeout(1200);
    check(
      await page.evaluate(
        () => SL.state.tool === 'move' && !document.querySelector('#sl-insp .sl-p-say')
      ),
      'M leaves painting and the object panel comes back'
    );
    await page.evaluate(() => SL.sources.ensure(SL.state.model.onPlate()));
    const file = await page.evaluate(() => SL.state.model.onPlate()[0].sourceName);

    check(
      /^paint-[0-9a-f]+\.3mf$/.test(file || ''),
      `the painted model is saved to Files as a 3MF: ${file}`
    );
    if (file) {
      const bytes = (
        await request(server.base + '/api/files/raw?name=' + encodeURIComponent(file), 'GET')
      ).body;
      const tmpFile = path.join(server.tmp, 'painted.3mf');

      fs.writeFileSync(tmpFile, bytes);
      let counts = '';

      try {
        counts = execFileSync('python3', [
          '-c',
          'import sys, zipfile; x = zipfile.ZipFile(sys.argv[1]).read("3D/3dmodel.model").decode(); print(x.count("paint_color="), x.count("paint_supports="), x.count("<triangle "))',
          tmpFile
        ])
          .toString()
          .trim();
      } catch (e) {
        counts = 'unreadable: ' + String(e.message).slice(0, 120);
      }

      const [pc, ps, tris] = counts.split(' ').map(Number);

      check(
        pc > 0 && ps > 0 && tris >= pc,
        `its triangles carry the colours and the supports: ${counts} (colour, supports, triangles)`
      );
    }

    await page.click('#sl-slice');
    await page.waitForFunction(
      () => SL.state.slice.state === 'done' || SL.state.slice.state === 'failed',
      null,
      { timeout: 90000 }
    );
    const sl = await page.evaluate(() => ({
      state: SL.state.slice.state,
      err: SL.state.slice.error
    }));

    check(sl.state === 'done', `the painted plate slices: ${sl.state} ${sl.err || ''}`);
    check(
      errors.length === 0,
      `no script errors while painting: ${errors.slice(0, 2).join(' | ')}`
    );
    await context.close();

    /* ---- plates ---- */
    {
      const c = await open(browser, server.base, { width: 1366, height: 800 });
      const p = c.page;

      await p.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
      await p.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });
      await p.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
      await p.waitForFunction(() => SL.state.model.objects.length === 2, null, { timeout: 15000 });
      await p.click('#sl-pt-add');
      await p.waitForTimeout(300);
      check(
        await p.evaluate(() => SL.state.model.plates === 2),
        'Add a plate makes a second plate'
      );
      await p.click('#sl-plates [data-plate="0"]');
      await p.waitForTimeout(200);
      const second = await p.evaluate(() => SL.state.model.objects[1].id);

      await p.evaluate(id => {
        const m = SL.state.model;
        m.selected = new Set([id]);
        SL.state.view.select([id]);
        SL.prepare.renderInspector();
      }, second);
      const row = await p.evaluate(() => ({
        label: document.querySelector('#sl-insp .sl-iplate')?.textContent || '',
        options: [...document.querySelectorAll('#sl-insp .sl-iplate select option')].map(
          o => o.textContent
        )
      }));

      check(
        /On plate/.test(row.label) && row.options.length === 2,
        `the object panel offers the plate to put it on: ${JSON.stringify(row)}`
      );
      await p.selectOption('#sl-insp .sl-iplate select', '1');
      await p.waitForTimeout(300);
      check(
        await p.evaluate(id => SL.state.model.get(id).plate === 1, second),
        'choosing Plate 2 moves the object there'
      );
      await p.click('#sl-plates [data-plate="1"]');
      await p.waitForTimeout(200);
      await p.dblclick('#sl-plates [data-plate="1"]');
      await p.waitForTimeout(200);
      check(
        await p.evaluate(
          () => document.activeElement && document.activeElement.classList.contains('sl-pt-name')
        ),
        'a double-click on a tab opens its name for typing'
      );
      await p.keyboard.type('Hull <2>');
      await p.keyboard.press('Enter');
      await p.waitForTimeout(300);
      const tabs = await p.evaluate(() =>
        [...document.querySelectorAll('#sl-plates [data-plate] span')].map(s => s.textContent)
      );

      check(
        tabs.join('|') === 'Plate 1|Hull 2',
        `the tab shows the name, without the angle brackets: ${tabs.join(' | ')}`
      );
      await p.keyboard.press('Control+z');
      await p.waitForTimeout(200);
      const undone = await p.evaluate(() =>
        [...document.querySelectorAll('#sl-plates [data-plate] span')]
          .map(s => s.textContent)
          .join('|')
      );

      await p.keyboard.press('Control+y');
      await p.waitForTimeout(200);
      check(undone === 'Plate 1|Plate 2', `Ctrl Z takes the name back: ${undone}`);
      if (shots) await p.screenshot({ path: path.join(shots, 'plates-1366-light.png') });
      const saved = await p.evaluate(() => SL.preview.saveAllPlates());
      const plates = await getJSON(
        server.base + '/api/files/plates?name=' + encodeURIComponent(saved)
      ).catch(() => null);

      check(
        /\.3mf$/.test(saved) && plates && plates.count === 2,
        `the whole project is saved as one 3MF with both plates: ${saved}, ${plates && plates.count} plates`
      );
      await p.evaluate(() => {
        const m = SL.state.model;
        m.selected = new Set(m.objects.map(o => o.id));
      });
      await p.evaluate(() => {
        const m = SL.state.model;
        while (m.objects.length) m.remove([m.objects[0].id]);
        while (m.plates > 1) m.removePlate(m.plates - 1);
      });
      await p.waitForTimeout(300);
      await p.evaluate(name => SL.openFromLibrary(name), saved);
      await p
        .waitForFunction(() => SL.state.model.objects.length === 2, null, { timeout: 15000 })
        .catch(() => {});
      await p.waitForTimeout(600);
      const back = await p.evaluate(() => {
        const m = SL.state.model;
        return {
          plates: m.plates,
          names: [0, 1].map(i => m.plateName(i)),
          on: m.objects.map(o => o.plate).sort()
        };
      });

      check(
        back.plates === 2 && back.names[1] === 'Hull 2' && back.on.join() === '0,1',
        `that file opens again on two plates with the same names: ${JSON.stringify(back)}`
      );
      check(
        c.errors.length === 0,
        `no script errors with several plates: ${c.errors.slice(0, 2).join(' | ')}`
      );
      await c.context.close();
    }

    /* ---- import: a project with three plates from another slicer ---- */
    {
      const made = path.join(server.tmp, 'three-plates.3mf');
      execFileSync('python3', [
        '-c',
        'import sys; sys.path.insert(0, sys.argv[2]); import sample_files; open(sys.argv[1], "wb").write(sample_files.bambu_multiplate_project())',
        made,
        path.join(ROOT, 'backend')
      ]);

      const up = await request(
        server.base + '/api/files/upload?name=three-plates.3mf',
        'POST',
        fs.readFileSync(made),
        'application/octet-stream'
      );
      const name = JSON.parse(up.body.toString()).name || 'three-plates.3mf';
      const c = await open(browser, server.base, { width: 1366, height: 800 });

      await c.page.evaluate(n => SL.openFromLibrary(n), name);
      await c.page
        .waitForFunction(() => SL.state.model.objects.length >= 4, null, { timeout: 20000 })
        .catch(() => {});
      await c.page.waitForTimeout(600);
      const got = await c.page.evaluate(() => {
        const m = SL.state.model;
        return {
          plates: m.plates,
          per: Array.from({ length: m.plates }, (_, i) => m.onPlate(i).length),
          problems: (m.problems ? m.problems() : []).length
        };
      });

      check(
        got.plates === 3 && got.per.join() === '2,1,1',
        `a project with three plates opens on three plates (a Benchy and a gear, a vase, a Benchy): ${JSON.stringify(got)}`
      );
      check(
        c.errors.length === 0,
        `no script errors opening it: ${c.errors.slice(0, 2).join(' | ')}`
      );
      await c.context.close();
    }

    /* ---- the phone, and dark ---- */
    for (const [label, size, dark] of [
      ['1366-dark', { width: 1366, height: 800 }, true],
      ['390-light', { width: 390, height: 844 }, false],
      ['390-dark', { width: 390, height: 844 }, true]
    ]) {
      const c = await open(browser, server.base, size, dark);
      await c.page.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
      await c.page.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });
      await c.page.waitForTimeout(800);
      await c.page.evaluate(() => {
        const m = SL.state.model,
          id = m.onPlate()[0].id;
        m.selected = new Set([id]);
        SL.state.view.select([id]);
        SL.prepare.setTool('paint');
      });

      await c.page.waitForTimeout(400);
      const f = await fits(c.page);

      check(
        !f.sideways && f.panel,
        `${label}: the painting panel fits and nothing scrolls sideways: ${JSON.stringify(f)}`
      );
      if (shots) await c.page.screenshot({ path: path.join(shots, `paint-${label}.png`) });
      await c.page.evaluate(() => SL.prepare.setTool('supports'));
      await c.page.waitForTimeout(300);
      const g = await fits(c.page);

      check(!g.sideways && g.panel, `${label}: the support panel fits too: ${JSON.stringify(g)}`);
      if (shots) await c.page.screenshot({ path: path.join(shots, `supports-${label}.png`) });
      check(
        c.errors.length === 0,
        `${label}: no script errors: ${c.errors.slice(0, 2).join(' | ')}`
      );
      await c.context.close();
    }
  } finally {
    await browser.close();
    server.child.kill();
  }

  console.log(`\n${results.passed} passed, ${results.failed.length} failed`);
  process.exit(results.failed.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

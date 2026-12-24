#!/usr/bin/env node
/* The Slicer (frontend/slicer*.js), in a real browser.
 *
 *   node tools/slicer-check.js                       every check
 *   node tools/slicer-check.js --shots <folder>      also writes pictures at 1366 and 390 px, light and dark
 *   node tools/slicer-check.js --probe               only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py), turns on
 * demo data and drives the screen the way a person would. The real engine is never needed and nothing leaves this computer. Prints one line per
 * check; exits 0 only when all passed. tests/test_slicer_browser.py runs it.
 *
 *   screen     the Slicer opens with Prepare and Preview in the toolbar edge; old links (#/slice, #/layers, #/prepare) open it
 *   plate      the 3D view shows the U1's plate in the app's own room colours (not the old blue box)
 *   objects    a model comes on the plate, the object list and the object panel show it with its real size, undo and redo work
 *   tools      turning, dragging, laying on a face, arranging and orienting do what they say
 *   problems   an object over the edge is named and its fix works; a head change brings up the prime tower
 *   settings   the dock's dials, the speed slider and the full sheet (search, Simple and Advanced) change the working profile
 *   slice      Slice plate runs the stand-in engine and opens the Preview with its legend, sliders and figures
 *   preview    colouring, hiding a line type, the layer slider and play work; By object adds up to the slicer's total and picks an object out;
 *              From underneath shows what touches the bed and puts the view back; changing the plate marks the slice out of date
 *   files      a model opened in Files opens in the Slicer
 *   phone      at 390 px nothing scrolls sideways and Slice plate is reachable; after a slice the Preview panel and the Print plate bar are full width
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

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-slicer-'));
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

async function open(browser, base, size, dark, hash = '#/slicer') {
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
  await page.goto(base + '/?nointro' + hash, { waitUntil: 'domcontentloaded' });
  const onSlicer = /slicer/.test(hash);

  await page.waitForFunction(
    w =>
      window.SL &&
      (!w || (SL.state && SL.state.model && SL.state.view)) &&
      typeof showTab === 'function' &&
      document.readyState === 'complete',
    onSlicer,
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
  if (onSlicer)
    await page
      .waitForFunction(() => SL.state.work && SL.state.work.data, null, { timeout: 15000 })
      .catch(() => {});

  return { context, page, errors };
}

const model = page =>
  page.evaluate(() => {
    const m = SL.state.model,
      B = SlicerModel.boundsOf;

    return m.onPlate().map(o => {
      const b = B(o);
      return {
        id: o.id,
        name: o.name,
        tool: o.tool,
        c: b.centre.map(v => +v.toFixed(2)),
        s: b.size.map(v => +v.toFixed(2)),
        min: b.min.map(v => +v.toFixed(2)),
        max: b.max.map(v => +v.toFixed(2))
      };
    });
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
    await post(server.base + '/api/files/samples', {});
    for (let i = 0; i < 60; i++) {
      const l = JSON.parse((await get(server.base + '/api/files')).body);
      if ((l.files || []).some(f => f.name === '3dbenchy.stl')) break;
      await sleep(500);
    }

    /* ---- screen ---- */
    const { context, page, errors } = await open(browser, server.base, {
      width: 1366,
      height: 800
    });
    const edge = await page.evaluate(() => ({
      title: document.querySelector('#topbar')?.innerText.replace(/\s+/g, ' '),
      tabs: [...document.querySelectorAll('#pb-parts [role="tab"]')].map(b => b.textContent.trim()),
      active:
        document.querySelector('.rail [aria-current="page"]')?.getAttribute('aria-label') || '',
      tab: document.body.dataset.tab
    }));

    check(
      edge.tab === 'slicer' && /Slicer/.test(edge.title || ''),
      `the Slicer opens: ${edge.title}`
    );
    check(
      ['Prepare', 'Preview'].every(t => edge.tabs.includes(t)),
      `the toolbar edge has Prepare and Preview: ${edge.tabs.join(' | ')}`
    );
    for (const old of ['slice', 'layers', 'prepare']) {
      await page.goto(server.base + '/?nointro#/' + old);
      await page.waitForTimeout(500);
      const t = await page.evaluate(() => document.body.dataset.tab);
      check(t === 'slicer', `the old link #/${old} opens the Slicer`);
    }

    await page.goto(server.base + '/?nointro#/slicer');
    await page.waitForTimeout(800);

    /* ---- plate ---- */
    await page.waitForTimeout(800);
    const plate = await page.evaluate(() => {
      const v = SL.state.view,
        c = document.getElementById('sl-canvas'),
        gl = v.gl;
      v.render();

      const px = (x, y) => {
        const o = new Uint8Array(4);
        gl.readPixels(
          Math.round(x * c.width),
          Math.round((1 - y) * c.height),
          1,
          1,
          gl.RGBA,
          gl.UNSIGNED_BYTE,
          o
        );
        return [...o];
      };

      const room = U1Plate.roomColours();

      return {
        corner: px(0.5, 0.02),
        room: room.top.map(x => Math.round(x * 255)),
        floor: room.bottom.map(x => Math.round(x * 255)),
        area: U1Plate.AREA,
        sheet: U1Plate.SHEET
      };
    });
    const near = (a, b, e = 14) => a.every((v, i) => Math.abs(v - b[i]) <= e);

    check(
      near(plate.corner.slice(0, 3), plate.room, 40) ||
        near(plate.corner.slice(0, 3), plate.floor, 40),
      `the view's background is the app's own room (${plate.corner.slice(0, 3)} vs ${plate.room}), not the old navy`
    );
    check(
      !near(plate.corner.slice(0, 3), [60, 65, 75], 10),
      'the old blue-grey background colour is gone'
    );
    check(
      plate.area.x1 - plate.area.x0 === 270 &&
        plate.area.y1 - plate.area.y0 === 270 &&
        plate.sheet.w === 276 &&
        plate.sheet.d === 293,
      'the plate has the measured sizes: 270 x 270 printable, a 276 x 293 sheet'
    );

    /* ---- objects ---- */
    const empty = await page.evaluate(() => !document.getElementById('sl-empty').hidden);

    check(empty, 'an empty plate offers to add a model');
    await page.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
    await page.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
      timeout: 15000
    });
    await page.waitForTimeout(600);
    let objs = await model(page);

    check(
      objs.length === 1 && Math.abs(objs[0].s[0] - 60) < 0.5 && Math.abs(objs[0].s[2] - 48) < 0.5,
      `the model is on the plate with its real size: ${objs[0] && objs[0].s}`
    );
    check(
      Math.abs(objs[0].c[0] - 135.5) < 0.6 &&
        Math.abs(objs[0].c[1] - 136) < 0.6 &&
        Math.abs(objs[0].min[2]) < 0.01,
      `it sits in the middle of the printable area, on the plate: ${objs[0].c} z ${objs[0].min[2]}`
    );
    const ui = await page.evaluate(() => ({
      list: document.querySelectorAll('#sl-objs .sl-obj').length,
      name: document.querySelector('#sl-objs .sl-name')?.textContent,
      x: document.getElementById('sl-i-x')?.value,
      sx: document.getElementById('sl-i-sx')?.value,
      insp: !document.getElementById('sl-insp').hidden
    }));

    check(
      ui.list === 1 &&
        /3dbenchy/.test(ui.name) &&
        ui.insp &&
        Math.abs(parseFloat(ui.x) - 135.5) < 1 &&
        Math.abs(parseFloat(ui.sx) - 60) < 1,
      `the list and the object panel show it: ${JSON.stringify(ui)}`
    );
    await page.evaluate(() => SL.state.model.moveBy(SL.state.model.objects[0].id, [20, 0, 0]));
    let moved = (await model(page))[0].c[0];

    await page.keyboard.press('Control+z');
    await page.waitForTimeout(200);
    check(
      Math.abs((await model(page))[0].c[0] - 135.5) < 0.6 && Math.abs(moved - 155.5) < 0.6,
      'undo puts an object back where it was'
    );
    await page.keyboard.press('Control+y');
    await page.waitForTimeout(200);
    check(Math.abs((await model(page))[0].c[0] - 155.5) < 0.6, 'redo moves it again');
    await page.evaluate(() =>
      SL.state.model.place(SL.state.model.objects[0].id, { x: 135.5, y: 136 })
    );

    /* ---- camera and keys (Snapmaker Orca's: the mouse, the views, the keyboard) ---- */
    {
      const V = fn => page.evaluate(fn),
        near = (a, b, t) => Math.abs(a - b) <= t;

      const cam = () =>
        V(() => {
          const v = SL.state.view;
          return {
            yaw: v.yaw,
            pitch: v.pitch,
            dist: v.dist,
            target: v.target.slice(),
            ortho: v.ortho
          };
        });

      const scr = p => page.evaluate(q => SL.state.view.toScreen(q), p);

      const settle = async () => {
        let last = '';
        for (let i = 0; i < 40; i++) {
          const now = await V(() => {
            const v = SL.state.view;
            return JSON.stringify([v.yaw, v.pitch, v.dist, v.target, v.anim]);
          });
          if (now === last) return;
          last = now;
          await page.waitForTimeout(200);
        }
      };

      const spot = { x: 620, y: 560 }; // empty plate, clear of the dock and the object panel

      await page.keyboard.press('Control+0');
      await settle();
      await V(() => {
        SL.state.model.selected = new Set();
        SL.state.view.select([]);
      });
      const c0 = await cam(),
        pivot = await V(() => SL.state.view.pivot()),
        at0 = await scr(pivot);

      check(
        near(c0.yaw, -Math.PI / 2, 1e-3) && near(c0.pitch, Math.PI / 4, 1e-3) && !c0.ortho,
        'Ctrl 0 is the default view: from the front at 45 degrees, perspective'
      );
      await page.mouse.move(spot.x, spot.y);
      await page.mouse.down();
      await page.mouse.move(spot.x + 120, spot.y - 40, { steps: 8 });
      await page.mouse.up();
      const c1 = await cam(),
        at1 = await scr(pivot);

      check(
        near(Math.abs(c1.yaw - c0.yaw), (120 * 0.8 * Math.PI) / 180, 0.02),
        `a left drag turns the view 0.8 degrees a pixel, as Orca does (${(c1.yaw - c0.yaw).toFixed(3)} rad for 120 px)`
      );
      check(
        Math.hypot(at0[0] - at1[0], at0[1] - at1[1]) < 1.5,
        'the model stays where it is on the screen while the view turns round it'
      );
      await page.keyboard.press('Control+0');
      await settle();
      const grab = await V(() => {
          const v = SL.state.view;
          return v.viewPoint(v.rayAt(700, 480));
        }),
        g0 = await scr(grab);

      await page.mouse.move(700, 480);
      await page.mouse.down({ button: 'right' });
      await page.mouse.move(760, 520, { steps: 6 });
      await page.mouse.up({ button: 'right' });
      const g1 = await scr(grab);

      check(
        near(g1[0] - g0[0], 60, 1.5) && near(g1[1] - g0[1], 40, 1.5),
        'a right drag pans: what was under the pointer follows it'
      );
      await page.keyboard.press('Control+0');
      await settle();
      const d0 = (await cam()).dist,
        zw = await V(() => {
          const v = SL.state.view;
          return v.viewPoint(v.rayAt(760, 430));
        }),
        z0 = await scr(zw);

      await page.mouse.move(760, 430);
      await page.mouse.wheel(0, -100);
      await page.waitForTimeout(150);
      const d1 = (await cam()).dist,
        z1 = await scr(zw);

      check(
        near(d1 / d0, 0.9, 0.005) && Math.hypot(z1[0] - z0[0], z1[1] - z0[1]) < 1.5,
        `one wheel notch is a tenth, towards the pointer (${(d1 / d0).toFixed(3)})`
      );
      for (let i = 0; i < 10; i++) await page.mouse.wheel(0, -10);
      await page.waitForTimeout(150);
      check(
        near((await cam()).dist / d1, 0.9, 0.04),
        'ten small trackpad steps add up to about one notch'
      );
      await page.mouse.click(spot.x, spot.y);
      const e0 = (await cam()).dist;

      await page.keyboard.press('i');
      const e1 = (await cam()).dist;

      await page.keyboard.press('o');
      const e2 = (await cam()).dist;

      check(near(e1 / e0, 0.9, 0.005) && near(e2 / e1, 1.1, 0.005), 'I zooms in and O zooms out');
      for (const [key, name, yaw, pitch] of [
        ['1', 'Top', -Math.PI / 2, 1.5533],
        ['2', 'Bottom', -Math.PI / 2, -1.5533],
        ['3', 'Front', -Math.PI / 2, 0],
        ['4', 'Rear', Math.PI / 2, 0],
        ['5', 'Left', Math.PI, 0],
        ['6', 'Right', 0, 0]
      ]) {
        await page.keyboard.press('Control+' + key);
        await settle();
        const c = await cam(),
          dy =
            ((((c.yaw - yaw + Math.PI) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) - Math.PI;
        check(
          c.ortho && Math.abs(dy) < 0.02 && near(c.pitch, pitch, 0.01),
          `Ctrl ${key} is the ${name} view, through the flat lens`
        );
      }

      await page.keyboard.press('Control+0');
      await settle();
      await page.evaluate(() => {
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
      });
      await page.mouse.click(spot.x, spot.y);
      await page.evaluate(() => {
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
      });
      const p0 = await V(() => SL.state.model.objects[0].transform.slice(9));

      await page.keyboard.press('ArrowRight');
      const p1 = await V(() => SL.state.model.objects[0].transform.slice(9));

      await page.keyboard.press('Shift+ArrowUp');
      const p2 = await V(() => SL.state.model.objects[0].transform.slice(9));

      check(
        near(p1[0] - p0[0], 10, 0.01) && near(p2[1] - p1[1], 1, 0.01),
        'an arrow moves the selection 10 mm and Shift makes it 1 mm'
      );
      await page.keyboard.press('Control+c');
      await page.keyboard.press('Control+v');
      await page.waitForTimeout(250);
      const copies = await V(() => SL.state.model.onPlate().length);

      await page.keyboard.press('Control+k');
      await page.waitForTimeout(250);
      const clones = await V(() => SL.state.model.onPlate().length);

      check(
        copies === 2 && clones === 3,
        `Ctrl C and Ctrl V copy a model (${copies}), Ctrl K clones it (${clones})`
      );
      await page.keyboard.press('3');
      await page.waitForTimeout(150);
      check(
        await V(
          () =>
            [...SL.state.model.selected].length > 0 &&
            [...SL.state.model.selected].every(id => SL.state.model.get(id).tool === 2)
        ),
        'the key 3 gives the selected model to head T2'
      );
      await page.keyboard.press('Control+d');
      await page.waitForTimeout(200);
      const none = await V(() => SL.state.model.objects.length);

      await page.keyboard.press('Control+z');
      await page.waitForTimeout(250);
      check(
        none === 0 && (await V(() => SL.state.model.onPlate().length)) === 3,
        'Ctrl D deletes everything and Ctrl Z brings it back'
      );
      await V(() => {
        const m = SL.state.model;
        m.remove(m.objects.slice(1).map(o => o.id));
        m.setTool([m.objects[0].id], 0);
        m.place(m.objects[0].id, { x: 135.5, y: 136 });
        m.selected = new Set();
        SL.state.view.select([]);
      });

      await page.keyboard.press('Control+0');
      await settle();
      const spotOn = await V(() => {
        const v = SL.state.view;
        return v.toScreen(v.pivot());
      });

      await page.keyboard.down('Shift');
      await page.mouse.move(spotOn[0] - 90, spotOn[1] - 110);
      await page.mouse.down();
      await page.mouse.move(spotOn[0] + 90, spotOn[1] + 90, { steps: 6 });
      const boxShown = await V(() => !!document.querySelector('.sl-rubber'));

      await page.mouse.up();
      await page.keyboard.up('Shift');
      await page.waitForTimeout(150);
      check(
        boxShown &&
          (await V(
            () => SL.state.model.selected.size === 1 && !document.querySelector('.sl-rubber')
          )),
        'Shift and a left drag draw a box that selects what it touches'
      );
      await page.keyboard.press('?');
      await page.waitForTimeout(250);
      check(
        await V(
          () =>
            !!document.getElementById('sl-keys') &&
            document.querySelectorAll('#sl-keys .sl-keys-g li').length >= 40 &&
            !document.getElementById('kb-sheet')?.open
        ),
        "the question mark lists every key (the Slicer's list, not the app-wide one)"
      );
      await page.keyboard.press('Escape');
      await page.waitForTimeout(100);
      check(await V(() => !document.getElementById('sl-keys')), 'Escape closes the list');
      await page.click('#sl-cam-btn');
      await page.locator('#sl-cam label', { hasText: 'Swap turn' }).click();
      await page.click('#sl-cam-x');
      const swapped = await V(() => SL.state.view.prefs.swap);
      const sw0 = await cam();

      await page.mouse.move(spot.x, spot.y);
      await page.mouse.down();
      await page.mouse.move(spot.x + 60, spot.y + 20, { steps: 5 });
      await page.mouse.up();
      const sw1 = await cam();

      check(
        swapped === true &&
          near(sw1.yaw, sw0.yaw, 1e-6) &&
          Math.hypot(sw1.target[0] - sw0.target[0], sw1.target[1] - sw0.target[1]) > 1,
        'the camera option "swap turn and pan buttons" makes the left button pan'
      );
      await page.click('#sl-cam-btn');
      await page.locator('#sl-cam label', { hasText: 'Swap turn' }).click();
      await page.click('#sl-cam-x');
      await page.keyboard.press('Control+0');
      await settle();
      check(await V(() => SL.state.view.prefs.swap === false), 'and it goes back off');

      // the plate is as the next checks expect it: one model, selected
      await V(() => {
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.renderObjects();
        SL.prepare.renderInspector();
        SL.prepare.refreshTools();
      });
    }

    /* ---- tools ---- */
    await page.fill('#sl-i-rz', '90');
    await page.dispatchEvent('#sl-i-rz', 'change');
    await page.waitForTimeout(300);
    let s = (await model(page))[0].s;

    check(
      Math.abs(s[0] - 31) < 0.6 && Math.abs(s[1] - 60) < 0.6,
      `Turn Z 90° swaps the footprint: ${s}`
    );
    await page.click('#sl-t-rotate');
    await page.waitForTimeout(200);
    check(
      await page.evaluate(
        () =>
          document.getElementById('sl-t-rotate').getAttribute('aria-pressed') === 'true' &&
          SL.state.view.tool === 'rotate'
      ),
      'the Rotate tool shows its rings'
    );
    await page.click('#sl-t-move');

    // dragging the model across the plate
    // a point on the model's body, away from the handles at its middle: found the way the page finds it, by asking what is under the pointer
    const where = await page.evaluate(() => {
      const v = SL.state.view,
        o = SL.state.model.objects[0],
        b = SlicerModel.boundsOf(o),
        c = v.toScreen(b.centre);
      for (let r = 14; r < 160; r += 6)
        for (let a = 0; a < 6.28; a += 0.4) {
          const x = c[0] + Math.cos(a) * r,
            y = c[1] + Math.sin(a) * r,
            hit = v.pickAt(x, y);
          if (hit.kind === 'item') return { x, y };
        }

      return { x: c[0], y: c[1] };
    });

    await page.mouse.move(where.x, where.y);
    await page.mouse.down();
    await page.mouse.move(where.x + 60, where.y + 20, { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(400);
    const dragged = (await model(page))[0].c;

    check(
      Math.hypot(dragged[0] - 135.5, dragged[1] - 136) > 3,
      `dragging the model moves it across the plate: now ${dragged}`
    );
    await page.evaluate(() => {
      SL.state.model.place(SL.state.model.objects[0].id, { x: 135.5, y: 136 });
    });
    await page.evaluate(() => SL.state.model.layOnFace(SL.state.model.objects[0].id, [0, 1, 0]));
    s = (await model(page))[0];
    check(Math.abs(s.min[2]) < 0.01, 'laying on a face puts it on the plate');
    await page.evaluate(() => {
      const m = SL.state.model;
      m.undo();
    });
    await page.evaluate(async () => {
      await SL.openFromLibrary('twisted_vase.stl');
      await SL.openFromLibrary('spur_gear_24t.stl');
    });
    await page.waitForFunction(() => SL.state.model.onPlate().length === 3, null, {
      timeout: 15000
    });
    await page.click('#sl-t-arrange');
    await page.waitForTimeout(500);
    objs = await model(page);
    const inside = objs.every(
      o => o.min[0] >= 0.5 && o.max[0] <= 270.5 && o.min[1] >= 1 && o.max[1] <= 271
    );
    const clear = objs.every((a, i) =>
      objs.every(
        (b, j) =>
          i >= j ||
          a.max[0] <= b.min[0] ||
          b.max[0] <= a.min[0] ||
          a.max[1] <= b.min[1] ||
          b.max[1] <= a.min[1]
      )
    );

    check(
      objs.length === 3 && inside && clear,
      'Arrange puts three objects inside the printable area, clear of each other'
    );
    await page.evaluate(() => {
      const m = SL.state.model;
      m.selected = new Set([m.objects[0].id]);
      m.rotateBy(m.objects[0].id, 0, 90);
      m.drop(m.objects[0].id);
      SL.state.view.select([m.objects[0].id]);
    });

    const before = await page.evaluate(
      () =>
        SlicerModel.orientationScore(SL.state.model.objects[0], SL.state.model.objects[0].transform)
          .overhang
    );

    await page.evaluate(() => SL.orient());
    await page.waitForTimeout(400);
    const after = await page.evaluate(
      () =>
        SlicerModel.orientationScore(SL.state.model.objects[0], SL.state.model.objects[0].transform)
          .overhang
    );

    check(
      after <= before + 1e-9,
      `Auto-orient does not make the overhang worse (${before.toFixed(2)} to ${after.toFixed(2)})`
    );

    /* ---- problems and the prime tower ---- */
    await page.evaluate(() => {
      const m = SL.state.model;
      m.place(m.objects[2].id, { x: 285 });
    });
    await page.waitForTimeout(300);
    const prob = await page.evaluate(() =>
      [...document.querySelectorAll('#sl-problems .sl-pb')].map(r =>
        r.innerText.replace(/\s+/g, ' ')
      )
    );

    check(
      prob.some(t => /over the edge/i.test(t) && /Move onto the plate/.test(t)),
      `an object over the edge is named with its fix: ${prob[0]}`
    );
    const gate = await page.evaluate(() => ({
      off: document.getElementById('sl-slice').disabled,
      why: (document.getElementById('sl-go-why') || {}).textContent || ''
    }));

    check(
      gate.off && /over the edge/i.test(gate.why),
      `Slice plate is off while a model hangs over the edge, and the bar says why: ${gate.why}`
    );
    await page.click('#sl-problems .sl-pf');
    await page.waitForTimeout(400);
    check(
      (await model(page)).every(o => o.max[0] <= 270.5),
      'the fix moves it back inside'
    );
    check(
      await page.evaluate(
        () => !document.getElementById('sl-slice').disabled && !document.getElementById('sl-go-why')
      ),
      'and Slice plate is on again, with no reason shown'
    );
    await page.evaluate(() => {
      const m = SL.state.model;
      m.setTool([m.objects[1].id], 1);
    });
    await page.waitForTimeout(500);
    check(
      await page.evaluate(() => SL.state.view.items.has(990) && !!SL.state.model.tower),
      'two heads bring up the prime tower on the plate'
    );
    await page.evaluate(() => {
      const m = SL.state.model;
      m.setTool([m.objects[1].id], 0);
    });

    /* ---- settings ---- */
    const heads = await page.evaluate(
      () => document.querySelectorAll('#sl-blk-heads .sl-hrow').length
    );

    check(heads === 4, 'the dock lists the four heads');

    /* ---- saved sets of settings ---- */
    {
      const V = fn => page.evaluate(fn);
      await page.fill('[data-quick="wall_loops"]', '4');
      await page.dispatchEvent('[data-quick="wall_loops"]', 'change');

      // each step waits for what it needs: a busy computer draws the dock again some time after the change, and a name typed into a form that is then replaced is lost
      await page.waitForFunction(() => SL.state.overrides.wall_loops === 4, null, {
        timeout: 15000
      });
      await page.waitForTimeout(500);
      await page.click('#sl-sets-save');
      await page.locator('#sl-sets-name').waitFor({ state: 'visible', timeout: 15000 });
      await page.fill('#sl-sets-name', 'Tough');
      await page.press('#sl-sets-name', 'Enter');
      await page
        .waitForFunction(() => SL.sets.list().length === 1, null, { timeout: 20000 })
        .catch(() => {});
      check(
        await V(
          () =>
            SL.sets.list().length === 1 &&
            SL.sets.list()[0].name === 'Tough' &&
            SL.sets.list()[0].overrides.wall_loops === 4
        ),
        'Save keeps the settings under a name'
      );
      await V(() => {
        SL.state.overrides = {};
        SL.settings.save();
        SL.settings.render();
      });
      await page.selectOption('#sl-sets-pick', { label: 'Tough' });
      await page.waitForTimeout(500);
      check(
        await V(
          () =>
            SL.state.overrides.wall_loops === 4 &&
            document.querySelector('[data-quick="wall_loops"]').value === '4'
        ),
        'choosing a saved set puts its settings back on screen'
      );
      await page.click('#sl-sets-more');
      const [dl] = await Promise.all([
        page.waitForEvent('download', { timeout: 6000 }).catch(() => null),
        page.click('#sl-sets-export')
      ]);

      check(
        !!dl && /Tough\.dejavu-settings\.json$/.test(dl.suggestedFilename()),
        'Export writes a file'
      );
      await page.click('#sl-sets-delete');
      await page.waitForTimeout(200);
      check(await V(() => SL.sets.list().length === 0), 'Delete removes the set');
      await V(() => {
        SL.state.overrides = {};
        SL.settings.save();
        SL.settings.render();
      });
    }

    /* ---- filament per head ---- */
    {
      const V = fn => page.evaluate(fn);
      check(
        await V(() => document.querySelectorAll('#sl-blk-heads .sl-hpick').length === 4),
        'each head has a button to choose its filament'
      );
      await page.click('#sl-blk-heads [data-pick="1"]');
      await page.waitForTimeout(400);
      check(
        await V(
          () =>
            !!document.getElementById('sl-fil') &&
            document.querySelectorAll('#sl-fil [data-mat]').length === 20 &&
            document.querySelectorAll('#sl-fil [data-hex]').length >= 12
        ),
        'pressing a head opens its picker with the twenty materials and the colours'
      );
      await page.click('#sl-fil [data-mat="PETG"]');
      await page.waitForTimeout(500);
      check(
        await V(
          () =>
            SL.state.heads[1].material === 'PETG' &&
            /PETG/.test(
              document.querySelector('#sl-blk-heads [data-pick="1"] .sl-hname span').textContent +
                document.querySelector('#sl-fil-preset option')?.textContent
            )
        ),
        'choosing a material changes the head and the filaments on offer'
      );
      await page.click('#sl-fil [data-hex="#2f6fe4"]');
      await page.waitForTimeout(400);
      check(
        await V(
          () =>
            SL.state.heads[1].hex === '#2f6fe4' &&
            getComputedStyle(document.querySelector('#sl-blk-heads [data-pick="1"] .sl-hdot'))
              .getPropertyValue('--c')
              .trim() === '#2f6fe4'
        ),
        "choosing a colour changes the head's dot"
      );
      await page.fill('#sl-fil-hex', '#10b981');
      await page.dispatchEvent('#sl-fil-hex', 'change');
      await page.waitForTimeout(400);
      await page.fill('#sl-fil-hex', 'green');
      await page.dispatchEvent('#sl-fil-hex', 'change');
      await page.waitForTimeout(200);
      check(
        await V(() => SL.state.heads[1].hex === '#10b981'),
        'a typed colour is used and a bad one is refused'
      );

      // Set on the printer: a busy printer gets words instead of a button; an idle one is sent T1's material and colour through
      // the Printer screen's own route, and the printer reads it back
      const busy = await V(() =>
        /^(printing|paused|error)$/.test(String((SL.state.printer && SL.state.printer.state) || ''))
      );

      if (busy)
        check(
          await V(
            () =>
              !document.getElementById('sl-fil-send') &&
              /only while it is idle/.test(document.getElementById('sl-fil').textContent)
          ),
          'a printing printer is not offered Set on the printer, and the picker says why'
        );

      const was = await V(async () => {
        const w = currentPrinter;
        currentPrinter = 'u1-garage';
        await SL.settings.refresh();
        return w;
      });

      await page.click('#sl-blk-heads [data-pick="1"]');
      await page.waitForTimeout(300);
      if (!(await V(() => !!document.getElementById('sl-fil')))) {
        await page.click('#sl-blk-heads [data-pick="1"]');
        await page.waitForTimeout(300);
      }
      const before = await V(() => {
        const t = SL.state.printer && SL.state.printer.toolheads && SL.state.printer.toolheads.T1;
        return t ? { hex: t.filament_color_hex, material: t.filament_material } : null;
      });
      const offered = await V(() => !!document.getElementById('sl-fil-send'));

      check(
        offered,
        'Set on the printer is offered on an idle printer when the head differs from what it reports'
      );
      if (offered) {
        const reply = page.waitForResponse(
          r => r.request().method() === 'POST' && /\/api\/printer\/control\/filament/.test(r.url())
        );
        await page.click('#sl-fil-send');
        const r = await reply,
          sent = JSON.parse(r.request().postData() || '{}'),
          body = await r.json().catch(() => ({}));

        check(
          r.status() === 200 &&
            body.verified === true &&
            sent.toolhead === 'T1' &&
            sent.material === 'PETG' &&
            sent.color_hex === '#10b981',
          "Set on the printer sends T1's material and colour and the printer confirms them" +
            (r.status() === 200
              ? ''
              : ' ' + JSON.stringify({ status: r.status(), body, sent }).slice(0, 300))
        );
        if (before && before.material)
          await V(
            b =>
              postJSON(api('/api/printer/control/filament'), {
                toolhead: 'T1',
                color_hex: b.hex,
                material: b.material
              }),
            before
          );
      }

      await V(async w => {
        currentPrinter = w;
        await SL.settings.refresh();
      }, was);
      await page.keyboard.press('Escape');
      await page.waitForTimeout(200);
      check(
        await V(
          () =>
            !document.getElementById('sl-fil') &&
            document.activeElement &&
            document.activeElement.dataset.pick === '1'
        ),
        'Escape closes the picker and returns the focus to the head'
      );

      // put the head back as the later checks expect it
      await V(() => {
        SL.state.heads[1].material = 'PLA';
        SL.state.heads[1].hex = '#1c1c1e';
        SL.state.preset.filaments[1] = '';
        SL.settings.headsChanged();
      });

      await page.waitForTimeout(900);
    }
    const posted = [];

    page.on('request', r => {
      if (r.method() === 'POST' && /\/api\/slicer\/working$/.test(r.url()))
        posted.push(r.postData());
    });
    await page.fill('[data-quick="wall_loops"]', '5');
    await page.dispatchEvent('[data-quick="wall_loops"]', 'change');
    await page.waitForTimeout(1500);
    check(
      posted.some(p => /"wall_loops":5/.test(p || '')),
      'changing Walls in the dock rebuilds the working profile with 5 walls'
    );
    await page.evaluate(() => {
      const r = document.getElementById('sl-spd');
      r.value = 80;
      r.dispatchEvent(new Event('input'));
      r.dispatchEvent(new Event('change'));
    });

    await page.waitForTimeout(1500);
    check(
      posted.some(p => /outer_wall_speed/.test(p || '')),
      'the speed slider scales the preset’s speeds'
    );
    await page.click('#sl-all');
    await page.waitForSelector('#sl-sheet');
    check(
      await page.evaluate(
        () =>
          document.querySelectorAll('#sl-sheet .sl-s-row').length > 0 &&
          document.querySelector('#sl-sheet .sl-s-help')?.textContent.length > 20
      ),
      'the settings sheet lists settings with a plain-words note beside each'
    );
    await page.fill('#sl-s-search', 'tower');
    await page.waitForTimeout(300);
    const found = await page.evaluate(() =>
      [...document.querySelectorAll('#sl-sheet .sl-s-name')].map(n => n.textContent)
    );

    check(
      found.some(n => /Prime tower/.test(n)) &&
        found.some(n => /Tower wall/.test(n)) &&
        found.some(n => /Internal ribs/.test(n)),
      `search finds the tower settings: ${found.slice(0, 5).join(', ')}`
    );
    await page.fill('#sl-s-search', '');
    await page.click('[data-mode="advanced"]');
    await page.click('[data-tab="Strength"]');
    const adv = await page.evaluate(() => document.querySelectorAll('#sl-sheet .sl-s-row').length);

    check(adv > 8, `Advanced shows every Strength setting (${adv})`);
    await page.fill('#sl-sheet [data-k="infill_direction"]', '45');
    await page.dispatchEvent('#sl-sheet [data-k="infill_direction"]', 'change');
    await page.waitForTimeout(1200);
    check(
      (await page.evaluate(() => SL.state.overrides.infill_direction === 45)) &&
        (await page.evaluate(() => !!document.querySelector('#sl-sheet .sl-s-row.is-changed'))),
      'a changed setting is marked, and can be put back'
    );
    await page.click('#sl-sheet [data-reset="infill_direction"]');
    check(
      await page.evaluate(() => !('infill_direction' in SL.state.overrides)),
      'its reset button puts it back to the preset'
    );
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    check(
      await page.evaluate(() => !document.getElementById('sl-sheet')),
      'Escape closes the sheet'
    );
    await page.evaluate(() => {
      SL.state.overrides = {};
      SL.state.speed = 100;
      SL.settings.save();
      SL.settings.render();
    });

    /* ---- engine card ---- */
    await page.click('#sl-engine-btn');
    await page.waitForSelector('#sl-engine');
    const card = await page.evaluate(() =>
      document.getElementById('sl-engine').innerText.replace(/\s+/g, ' ')
    );

    check(
      /open source/.test(card) && /AGPL-3\.0/.test(card) && /Source/.test(card),
      'the engine card says what the engine is and links its source and licence'
    );
    await page.keyboard.press('Escape');

    /* ---- the bed temperature against Snapmaker's table ---- */
    await page.evaluate(() => {
      const m = SL.state.model;
      m.remove(m.objects.slice(1).map(o => o.id));
      m.setTool([m.objects[0].id], 0);
    });
    await page.evaluate(() => {
      SL.state.heads[0].material = 'PETG';
      SL.state.preset.tune[0] = { textured_plate_temp: 40, textured_plate_temp_initial_layer: 70 };
      SL.settings.headsChanged();
    });
    await page.waitForTimeout(300);
    const bedWords = await page.evaluate(() =>
      SL.state.problems
        .filter(p => p.kind === 'bedrange')
        .map(p => ({ text: p.text, level: p.level }))
    );

    check(
      bedWords.length === 1 &&
        bedWords[0].level === 'warn' &&
        /^T0 \(PETG\) bed is set to 40 °C, outside the 60 to 80 °C Snapmaker's guide gives for PETG on the textured PEI plate\.$/.test(
          bedWords[0].text
        ),
      `a PETG head with the bed at 40 °C is flagged against Snapmaker's range, once, as a warning (${JSON.stringify(bedWords)})`
    );
    check(
      await page.evaluate(() =>
        /outside the 60 to 80 °C/.test(
          (document.getElementById('sl-problems') || {}).innerText || ''
        )
      ),
      "the warning shows in the plate's problem list"
    );
    await page.evaluate(() => {
      SL.state.heads[0].material = 'PLA';
      SL.state.preset.tune[0] = {};
      SL.settings.headsChanged();
    });
    await page.waitForTimeout(300);
    check(
      await page.evaluate(() => !SL.state.problems.some(p => p.kind === 'bedrange')),
      "PLA at the filament's own bed temperature is not flagged"
    );

    /* ---- slice ---- */
    // The history of this printer's prints (what the server would say after a few of them), so the time can be corrected by it
    const printerId = await page.evaluate(() =>
      typeof currentPrinter === 'string' ? currentPrinter : ''
    );

    await page.route('**/api/prints/facts*', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          facts: [
            {
              kind: 'time',
              printer: printerId,
              printer_name: 'Workshop U1',
              percent: 12,
              count: 5,
              prints: []
            }
          ]
        })
      })
    );
    await page.waitForTimeout(300);
    if (shots) await page.screenshot({ path: path.join(shots, 'prepare-1366-light.png') });
    await page.click('#sl-slice');
    await page.waitForFunction(
      () => SL.state.slice.state === 'done' || SL.state.slice.state === 'failed',
      null,
      { timeout: 90000 }
    );
    const sl = await page.evaluate(() => ({
      state: SL.state.slice.state,
      err: SL.state.slice.error,
      result: SL.state.slice.result && {
        layers: SL.state.slice.result.layers,
        hours: SL.state.slice.result.hours,
        grams: SL.state.slice.result.grams
      }
    }));

    check(
      sl.state === 'done' && sl.result && sl.result.layers === 60,
      `Slice plate runs the engine and finishes: ${JSON.stringify(sl.result || sl.err)}`
    );
    await page
      .waitForFunction(
        () => document.body.dataset.tab === 'slicer' && Sections.current('slicer') === 'preview',
        null,
        { timeout: 15000 }
      )
      .catch(() => {});

    await page
      .waitForFunction(() => SL.pathState && SL.pathState.data, null, { timeout: 20000 })
      .catch(() => {});
    await page.waitForTimeout(800);
    const pv = await page.evaluate(() => ({
      part: Sections.current('slicer'),
      legend: [...document.querySelectorAll('#sl-pdock .sl-lg span')].map(x => x.textContent),
      time: document.querySelector('#sl-pdock .sl-fig')?.textContent,
      layers: document.getElementById('sl-ls') && !document.getElementById('sl-ls').hidden,
      heads: document.querySelectorAll('#sl-pdock .sl-sub .sl-dot').length
    }));

    check(
      pv.part === 'preview' &&
        pv.legend.length >= 4 &&
        /Outer wall/.test(pv.legend.join()) &&
        /Prime tower/.test(pv.legend.join()),
      `the Preview opens with the line types: ${pv.legend.join(', ')}`
    );
    check(
      /min|h/.test(pv.time || '') && pv.layers && pv.heads === 2,
      `it shows the time, the layer slider and each head's filament: ${pv.time}`
    );
    check(
      await page.evaluate(() => {
        const v = SL.state.view;
        return !!v.pathBuf && v.pathBuf.n > 1000;
      }),
      'the whole toolpath is on the graphics card'
    );
    await page
      .waitForFunction(
        () => /Estimated cost/.test((document.getElementById('sl-est') || {}).innerText || ''),
        null,
        { timeout: 15000 }
      )
      .catch(() => {});

    const est = await page.evaluate(
      () => (document.getElementById('sl-est') || {}).innerText || ''
    );

    check(
      /Estimated cost/.test(est) &&
        /\$\d+\.\d\d/.test(est) &&
        /Filament/.test(est) &&
        /Electricity/.test(est) &&
        /per kWh/.test(est),
      `the Preview shows the estimated cost with its filament and electricity and says which prices it used: ${est.replace(/\s+/g, ' ').slice(0, 160)}`
    );
    check(
      /Time by your history/.test(est) &&
        /Workshop U1 takes 12 % longer than its estimates \(5 prints\)\./.test(est),
      "and the time by the printer's own history, with the sentence that says why"
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'preview-1366-light.png') });

    /* ---- print on another U1: the menu lists the other printers, choosing one makes it the printer on screen and opens Confirm Print ---- */
    check(
      (await page.locator('#sl-m-other').count()) === 0 &&
        (
          await page.evaluate(() => (document.getElementById('sl-go') || {}).innerText || '')
        ).includes('Print plate'),
      'with one printer there is no Print on another U1 item'
    );
    await page.evaluate(() => {
      window.__confirmed = [];
      window.__switched = [];
      Workshop.openConfirm = name => {
        window.__confirmed.push([name, currentPrinter]);
      };
      Workshop.selectPrinter = (id, from, stay) => {
        window.__switched.push([id, from, stay]);
        currentPrinter = id;
      };
      currentPrinter = 'wk';
    });

    // the demo's own fleet event comes by now and then and would replace this one: give the fleet and open the menu in one step
    const others = await page.evaluate(() => {
      window.dispatchEvent(
        new CustomEvent('dv-fleet', {
          detail: [
            { id: 'wk', name: 'Workshop U1', state: 'ready' },
            { id: 'gr', name: 'Garage U1', state: 'printing' },
            { id: 'lo', name: 'Loft U1', state: 'ready', link_lost: true }
          ]
        })
      );
      document.getElementById('sl-more').click();
      const item = document.getElementById('sl-m-other');
      if (!item) return [];
      item.click();

      return [...document.querySelectorAll('#sl-menu [data-printer]')].map(e =>
        e.innerText.replace(/\s+/g, ' ').trim()
      );
    });

    check(
      others.join('|') === 'Garage U1 Printing|Loft U1 Ready · no link',
      `the menu lists the printers besides the one on screen, each with its state (${JSON.stringify(others)})`
    );
    await page.click('#sl-m-back');
    check((await page.locator('#sl-m-other').count()) === 1, 'Back returns to the first menu');
    await page.evaluate(() => {
      window.dispatchEvent(
        new CustomEvent('dv-fleet', {
          detail: [
            { id: 'wk', name: 'Workshop U1', state: 'ready' },
            { id: 'gr', name: 'Garage U1', state: 'printing' },
            { id: 'lo', name: 'Loft U1', state: 'ready', link_lost: true }
          ]
        })
      );
      document.getElementById('sl-m-other').click();
    });

    await page.locator('#sl-menu [data-printer="gr"]').click();
    const sw = await page.evaluate(() => ({
      switched: window.__switched,
      confirmed: window.__confirmed,
      menu: !!document.getElementById('sl-menu'),
      slice: SL.state.slice.state
    }));

    check(
      sw.switched.length === 1 &&
        sw.switched[0][0] === 'gr' &&
        sw.switched[0][2] === true &&
        sw.confirmed.length === 1 &&
        sw.confirmed[0][1] === 'gr' &&
        !sw.menu &&
        sw.slice === 'done',
      `choosing a printer switches to it without leaving the Slicer, then opens Confirm Print for it: ${JSON.stringify(sw)}`
    );
    await page.evaluate(() => {
      currentPrinter = '';
      window.dispatchEvent(new CustomEvent('dv-fleet', { detail: [] }));
    });

    /* ---- preview ---- */
    await page.selectOption('#sl-pv-mode', '2');
    await page.waitForTimeout(300);
    check(
      await page.evaluate(
        () => !!document.querySelector('#sl-pdock .sl-grad') && SL.state.view.pathView.mode === 2
      ),
      'colouring by speed shows a gradient legend'
    );
    await page.selectOption('#sl-pv-mode', '0');
    await page.waitForTimeout(200);
    await page.click('#sl-pdock .sl-lg[data-f]');
    await page.waitForTimeout(200);
    check(
      await page.evaluate(() => SL.state.view.pathView.fshow.some(x => x === 0)),
      'pressing a line type hides it'
    );
    await page.click('#sl-pdock .sl-lg.is-off');
    await page.waitForTimeout(150);
    await page.focus('#sl-th-top');
    const top0 = await page.evaluate(() => SL.pathState.max);

    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    await page.waitForTimeout(200);
    check(
      await page.evaluate(
        t => SL.pathState.max === t - 2 && SL.state.view.pathView.maxL === t - 3,
        top0
      ),
      'the layer slider answers the arrow keys'
    );
    await page.keyboard.press('End');
    await page.click('#sl-play');
    await page.waitForTimeout(400);
    check(
      await page.evaluate(() => SL.pathState.playing === true || SL.pathState.max >= 1),
      'play starts the print going layer by layer'
    );
    await page.evaluate(() => {
      if (SL.pathState.playing) document.getElementById('sl-play').click();
    });
    await page.waitForTimeout(200);

    {
      /* ---- by object: the filament each object uses, adding up to the slicer's own total, and a press picks an object out ---- */
      const byObj = await page.evaluate(() => ({
        rows: [...document.querySelectorAll('#sl-pv-objects .sl-obj')].map(r => ({
          name: r.querySelector('.sl-obj-n').textContent,
          fig: r.querySelector('.sl-fig').textContent,
          share: r.querySelector('.sl-obj-s').textContent,
          sub: r.querySelector('.sl-obj-sub').textContent
        })),
        total: parseFloat(SL.pathState.data.meta['total filament used [g]']),
        button: document.querySelectorAll('#sl-pv-objects button.sl-obj').length
      }));
      const gsum = byObj.rows.reduce((t, r) => t + parseFloat(r.fig), 0);

      check(
        byObj.button === 2 &&
          byObj.rows.map(r => r.name).join('|') ===
            'stand-in tower|stand-in block|Not part of an object',
        `By object lists each object the engine labelled and what no object owns: ${byObj.rows.map(r => r.name + ' ' + r.fig + ' ' + r.share).join(', ')}`
      );
      check(
        Math.abs(gsum - byObj.total) <= 0.15 && byObj.rows.every(r => /^\d+\.\d g$/.test(r.fig)),
        `the objects' grams add up to the slicer's own total (${gsum.toFixed(2)} g against ${byObj.total} g)`
      );
      check(
        /T0 .* g · T1 .* g/.test(byObj.rows[0].sub) &&
          /T0/.test(byObj.rows[1].sub) &&
          /Prime tower/.test(byObj.rows[2].sub),
        `an object printed with two heads shows each head's share: ${byObj.rows.map(r => r.sub).join(' / ')}`
      );
      await page
        .waitForFunction(
          () =>
            document.querySelector('[data-obj-cost="1"]') &&
            /\$\d/.test(document.querySelector('[data-obj-cost="1"]').textContent),
          null,
          { timeout: 8000 }
        )
        .catch(() => {});

      check(
        await page.evaluate(
          () =>
            /\$\d+\.\d\d/.test(document.querySelector('[data-obj-cost="1"]').textContent) &&
            !document.getElementById('sl-obj-costs').hidden
        ),
        'each object shows its filament cost at the Print cost prices, with the sentence that says electricity is left out'
      );
      await page.click('#sl-pv-objects [data-obj="2"]');
      await page.waitForTimeout(200);
      const picked = await page.evaluate(() => ({
        focus: SL.state.view.pathView.focus,
        pressed: document.querySelector('[data-obj="2"]').getAttribute('aria-pressed'),
        note: document.getElementById('sl-obj-note').textContent,
        focused: document.activeElement && document.activeElement.dataset.obj
      }));

      check(
        picked.focus === 2 &&
          picked.pressed === 'true' &&
          /stand-in block is picked out/.test(picked.note) &&
          picked.focused === '2',
        `pressing an object picks it out in the view and keeps the keyboard on it: ${JSON.stringify(picked)}`
      );
      await page.click('#sl-pv-objects [data-obj="2"]');
      await page.waitForTimeout(150);
      check(
        await page.evaluate(
          () =>
            SL.state.view.pathView.focus === 0 &&
            /Press an object/.test(document.getElementById('sl-obj-note').textContent)
        ),
        'pressing it again shows every object'
      );
      await page.selectOption('#sl-pv-mode', '6');
      await page.waitForTimeout(200);
      check(
        await page.evaluate(
          () =>
            SL.state.view.pathView.mode === 6 &&
            [...document.querySelectorAll('#sl-pdock .sl-legend .sl-lg span')]
              .map(x => x.textContent)
              .join('|') === 'stand-in tower|stand-in block|Not part of an object'
        ),
        'colouring by object gives each object its colour in the legend'
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'preview-objects-1366-light.png') });
      await page.selectOption('#sl-pv-mode', '0');
      await page.waitForTimeout(150);

      /* ---- from underneath: the first layer in colour, what touches the bed, and the view goes back where it was ---- */
      const before = await page.evaluate(() => ({
        pitch: SL.state.view.pitch,
        yaw: SL.state.view.yaw,
        max: SL.pathState.max
      }));

      await page.click('label:has(#sl-pv-under)');
      await page.waitForTimeout(600);
      const bed = await page.evaluate(() => ({
        under: SL.state.view.pathView.under,
        pitch: SL.state.view.pitch,
        plate: SL.state.view.hidePlate,
        rows: [...document.querySelectorAll('#sl-pv-bed .sl-row')].map(r =>
          r.innerText.replace(/\s+/g, ' ').trim()
        ),
        head: (document.querySelector('#sl-pv-bed .sl-bs') || {}).textContent,
        first: !!document.getElementById('sl-pv-first')
      }));

      check(
        bed.under === true && bed.pitch < -1 && bed.plate === true && bed.first,
        `From underneath turns the view to the bottom, hides the plate, fades all but the first layer and offers First layer only (pitch ${bed.pitch.toFixed(2)})`
      );
      check(
        /stand-in tower \d+ mm²/.test(bed.rows.join('|')) &&
          /stand-in block \d+ mm²/.test(bed.rows.join('|')) &&
          /brim \d+ mm²/.test(bed.rows.join('|')) &&
          /no brim/.test(bed.rows.join('|')) &&
          /30 × 30 mm/.test(bed.rows.join('|')) &&
          /All objects \d+ mm²/.test(bed.rows.join('|')) &&
          /First layer time \d+ s/.test(bed.rows.join('|')) &&
          /^0\.2 mm first layer$/.test(bed.head || ''),
        `On the bed gives each object's first-layer area, its size and brim, the total and the first layer's time and height: ${bed.rows.join(' | ')}`
      );
      await page.click('label:has(#sl-pv-first)');
      await page.waitForTimeout(300);
      check(
        await page.evaluate(
          () =>
            SL.pathState.min === 1 && SL.pathState.max === 1 && SL.state.view.pathView.maxL === 0
        ),
        'First layer only shows the first layer alone'
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'preview-underside-1366-light.png') });
      await page.click('label:has(#sl-pv-under)');
      await page.waitForTimeout(700);
      const after = await page.evaluate(() => ({
        under: SL.state.view.pathView.under,
        pitch: SL.state.view.pitch,
        yaw: SL.state.view.yaw,
        plate: SL.state.view.hidePlate,
        max: SL.pathState.max,
        bed: !!document.getElementById('sl-pv-bed')
      }));

      check(
        !after.under &&
          !after.plate &&
          !after.bed &&
          Math.abs(after.pitch - before.pitch) < 0.02 &&
          Math.abs(after.yaw - before.yaw) < 0.02 &&
          after.max === before.max,
        `turning it off puts the plate, the layers and the view back where they were: ${JSON.stringify({ before, after })}`
      );
    }
    await page.evaluate(() => Sections.choose('slicer', 'prepare'));
    await page.waitForTimeout(300);
    await page.evaluate(() => {
      const m = SL.state.model;
      m.moveBy(m.objects[0].id, [10, 0, 0]);
    });
    await page.waitForTimeout(300);
    check(
      await page.evaluate(() => SL.state.slice.stale === true),
      'changing the plate marks the slice out of date'
    );
    check(errors.length === 0, `no script errors on the Slicer: ${errors.slice(0, 2).join(' | ')}`);
    await context.close();

    /* ---- files hands over ---- */
    {
      const c2 = await open(browser, server.base, { width: 1366, height: 800 }, false, '#/library');
      await c2.page.evaluate(() => {
        try {
          localStorage.removeItem('dejavu1.slicer.project');
        } catch (e) {
          /* none */
        }
      });

      await c2.page.click('[data-open-file="3dbenchy.stl"]', { timeout: 20000 }).catch(() => {});
      await c2.page.waitForSelector('#fd-slice', { timeout: 15000 }).catch(() => {});
      check(
        await c2.page.evaluate(
          () =>
            !!document.getElementById('fd-slice') &&
            /Open in Slicer/.test(document.getElementById('fd-slice').textContent)
        ),
        'a model opened in Files offers Open in Slicer'
      );
      await c2.page.click('#fd-slice').catch(() => {});
      await c2.page
        .waitForFunction(
          () =>
            document.body.dataset.tab === 'slicer' &&
            window.SL &&
            SL.state.model &&
            SL.state.model.onPlate().length >= 1,
          null,
          { timeout: 20000 }
        )
        .catch(() => {});

      check(
        await c2.page.evaluate(
          () =>
            document.body.dataset.tab === 'slicer' &&
            SL.state.model.onPlate().some(o => /3dbenchy/.test(o.name))
        ),
        'it opens in the Slicer with the model on the plate'
      );
      await c2.context.close();
    }

    /* ---- the project keeps itself ---- */
    {
      const c3 = await open(browser, server.base, { width: 1366, height: 800 });
      await c3.page.evaluate(async () => {
        await SL.openFromLibrary('3dbenchy.stl');
        const m = SL.state.model;
        m.place(m.objects[0].id, { x: 100, y: 90 });
        m.setTool([m.objects[0].id], 2);
      });

      await c3.page
        .waitForFunction(
          () => {
            try {
              return /"tool":2/.test(localStorage.getItem('dejavu1.slicer.project') || '');
            } catch (e) {
              return false;
            }
          },
          null,
          { timeout: 15000 }
        )
        .catch(() => {});

      await c3.page.reload({ waitUntil: 'domcontentloaded' });
      await c3.page
        .waitForFunction(
          () => window.SL && SL.state.model && SL.state.model.onPlate().length === 1,
          null,
          { timeout: 25000 }
        )
        .catch(() => {});

      const back = await model(c3.page);

      check(
        back.length === 1 &&
          Math.abs(back[0].c[0] - 100) < 1 &&
          Math.abs(back[0].c[1] - 90) < 1 &&
          back[0].tool === 2,
        `the plate comes back after a reload, where it was, on the same head: ${JSON.stringify(back[0] && { c: back[0].c, tool: back[0].tool })}`
      );
      await c3.context.close();
    }

    /* ---- cut: the tool, the parts, and the shape that is on the plate reaching the engine ---- */
    {
      const c4 = await open(browser, server.base, { width: 1366, height: 800 });
      const p4 = c4.page;

      await p4.evaluate(() => {
        try {
          localStorage.removeItem('dejavu1.slicer.project');
        } catch (e) {
          /* none */
        }
      });

      await p4.reload({ waitUntil: 'domcontentloaded' });
      await p4.waitForFunction(() => window.SL && SL.state.model && SL.state.view, null, {
        timeout: 25000
      });
      await p4.evaluate(async () => {
        await SL.openFromLibrary('3dbenchy.stl');
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.afterChange('select', []);
      });

      await p4.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });
      const whole = await p4.evaluate(() => ({
        vol: SlicerCut.volume(SlicerModel.worldShape(SL.state.model.objects[0]).positions),
        id: SL.state.model.objects[0].id
      }));

      await p4.click('#sl-t-cut');
      await p4.waitForSelector('#sl-cut-go', { timeout: 5000 });
      const open1 = await p4.evaluate(() => ({
        tool: SL.state.tool,
        on: document.getElementById('sl-t-cut').getAttribute('aria-pressed'),
        info: document.getElementById('sl-cut-info').innerText,
        h: document.getElementById('sl-cut-h').value,
        overlay: SL.state.view.overlays.length
      }));

      check(
        open1.tool === 'cut' &&
          open1.on === 'true' &&
          /top part is 24 mm thick and the bottom part 24 mm/.test(open1.info) &&
          open1.overlay === 1,
        `the Cut tool opens its panel with the plane half way up: ${open1.info}`
      );
      await p4.fill('#sl-cut-h', '20');
      await p4.dispatchEvent('#sl-cut-h', 'input');
      await p4.waitForFunction(
        () => /Cut face/.test(document.getElementById('sl-cut-info').innerText),
        null,
        { timeout: 5000 }
      );
      const moved = await p4.evaluate(() => document.getElementById('sl-cut-info').innerText);

      check(
        /top part is 28 mm thick and the bottom part 20 mm/.test(moved) &&
          /Cut face \d+ mm²/.test(moved),
        `moving the plane to 20 mm updates the parts and shows the cut face: ${moved}`
      );
      if (shots) await p4.screenshot({ path: path.join(shots, 'cut-1366-light.png') });
      await p4.fill('#sl-cut-h', '400');
      await p4.dispatchEvent('#sl-cut-h', 'input');
      check(
        await p4.evaluate(
          () =>
            document.getElementById('sl-cut-go').disabled &&
            /does not go through/.test(document.getElementById('sl-cut-info').innerText)
        ),
        'a plane beyond the model says so and Cut is off'
      );
      await p4.fill('#sl-cut-h', '20');
      await p4.dispatchEvent('#sl-cut-h', 'input');
      await p4.waitForFunction(() => !document.getElementById('sl-cut-go').disabled, null, {
        timeout: 5000
      });
      await p4.click('#sl-cut-go');
      await p4.waitForFunction(() => SL.state.model.onPlate().length === 2, null, {
        timeout: 5000
      });
      const parts = await p4.evaluate(() => {
        const m = SL.state.model,
          B = SlicerModel.boundsOf;

        return {
          tool: SL.state.tool,
          objs: m.onPlate().map(o => ({
            name: o.name,
            edited: o.edited,
            size: B(o).size.map(v => +v.toFixed(2)),
            min: B(o).min[2],
            vol: SlicerCut.volume(SlicerModel.worldShape(o).positions)
          }))
        };
      });
      const upper = parts.objs.find(o => /\(upper\)/.test(o.name)),
        lower = parts.objs.find(o => /\(lower\)/.test(o.name));

      check(
        parts.objs.length === 2 &&
          upper &&
          lower &&
          upper.edited &&
          lower.edited &&
          parts.tool === 'move',
        `Cut makes a top and a bottom part and leaves the tool: ${parts.objs.map(o => o.name).join(', ')}`
      );
      check(
        upper &&
          lower &&
          Math.abs(lower.size[2] - 20) < 0.1 &&
          Math.abs(upper.size[2] - 28) < 0.1 &&
          Math.abs(upper.min) < 0.01 &&
          Math.abs(lower.min) < 0.01,
        `the bottom part is 20 mm tall, the top part 28 mm, both on the plate: ${upper && upper.size}, ${lower && lower.size}`
      );
      check(
        upper && lower && Math.abs(upper.vol + lower.vol - whole.vol) < whole.vol * 2e-4,
        `the two parts hold the whole model's volume (${whole.vol.toFixed(0)} mm³ in, ${upper && (upper.vol + lower.vol).toFixed(0)} out)`
      );
      await p4.evaluate(() => SL.state.model.undo());
      await p4.waitForTimeout(200);
      check(
        await p4.evaluate(
          () =>
            SL.state.model.onPlate().length === 1 &&
            !SL.state.model.onPlate()[0].edited &&
            /3dbenchy/.test(SL.state.model.onPlate()[0].name)
        ),
        'undo puts the whole model back'
      );
      await p4.evaluate(() => SL.state.model.redo());
      await p4.waitForTimeout(200);
      check(await p4.evaluate(() => SL.state.model.onPlate().length === 2), 'redo cuts it again');

      // what the server holds for each part is the cut shape, not the model it came from
      const saved = await p4.evaluate(async () => {
        const m = SL.state.model,
          out = [];
        await SL.sources.ensure(m.onPlate());
        for (const o of m.onPlate()) {
          const buf = await (
              await fetch('/api/files/raw?name=' + encodeURIComponent(o.sourceName))
            ).arrayBuffer(),
            v = new DataView(buf),
            n = v.getUint32(80, true),
            pos = new Float32Array(n * 9);
          for (let t = 0; t < n; t++)
            for (let k = 0; k < 9; k++)
              pos[t * 9 + k] = v.getFloat32(84 + t * 50 + 12 + k * 4, true);
          out.push({
            name: o.sourceName,
            tris: n,
            vol: SlicerCut.volume(pos),
            mine: SlicerCut.volume(o.mesh.positions)
          });
        }

        return out;
      });

      check(
        saved.length === 2 &&
          saved.every(
            s =>
              /^cut-[0-9a-f]{16}\.stl$/.test(s.name) &&
              Math.abs(s.vol - s.mine) < Math.abs(s.mine) * 1e-5
          ),
        `each part is saved to Files as its own STL with the cut shape: ${saved.map(s => s.name + ' ' + s.vol.toFixed(0)).join(', ')}`
      );

      // slicing sends those files, not the benchy
      await p4.click('#sl-slice');
      await p4.waitForFunction(
        () => SL.state.slice.state === 'done' || SL.state.slice.state === 'failed',
        null,
        { timeout: 90000 }
      );
      const cutSlice = await p4.evaluate(async () => {
        const s = SL.state.slice,
          raw = s.plateFile
            ? new Uint8Array(
                await (
                  await fetch('/api/files/raw?name=' + encodeURIComponent(s.plateFile))
                ).arrayBuffer()
              )
            : new Uint8Array();
        const text = new TextDecoder('latin1').decode(raw);

        // a file's name is in a zip twice (at the file and in the list at the end), so count the different names
        return {
          state: s.state,
          err: s.error,
          cuts: new Set(text.match(/DejaVu\/Sources\/\d\/cut-[0-9a-f]{16}\.stl/g) || []).size,
          benchy: /Sources\/\d\/3dbenchy/.test(text)
        };
      });

      check(
        cutSlice.state === 'done' && cutSlice.cuts === 2 && !cutSlice.benchy,
        `slicing the cut plate sends the two cut files and not the model they came from: ${JSON.stringify(cutSlice)}`
      );

      // the pieces come back after a reload
      await p4.evaluate(() => Sections.choose('slicer', 'prepare'));

      // each piece names its cut file twice (the file it is read from and the library name), so count the different names
      await p4.waitForFunction(
        () => {
          try {
            return (
              new Set(
                localStorage.getItem('dejavu1.slicer.project').match(/cut-[0-9a-f]{16}\.stl/g) || []
              ).size === 2
            );
          } catch (e) {
            return false;
          }
        },
        null,
        { timeout: 15000 }
      );
      await p4.reload({ waitUntil: 'domcontentloaded' });
      await p4.waitForFunction(
        () => window.SL && SL.state.model && SL.state.model.onPlate().length === 2,
        null,
        { timeout: 25000 }
      );
      const back2 = await model(p4);

      check(
        back2.length === 2 &&
          back2
            .map(o => o.s[2])
            .sort((a, b) => a - b)
            .every((v, i) => Math.abs(v - [20, 28][i]) < 0.1),
        `the two parts are still there after a reload, at their own sizes: ${back2.map(o => o.s[2])}`
      );

      // the key C opens the tool, Escape leaves it
      await p4.evaluate(() => {
        Sections.choose('slicer', 'prepare');
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.afterChange('select', []);
        if (document.activeElement) document.activeElement.blur();
      });

      await p4
        .waitForFunction(() => SL.state.page === 'prepare', null, { timeout: 5000 })
        .catch(() => {});
      await p4.keyboard.press('c');
      await p4.waitForTimeout(300);
      const keyed = await p4.evaluate(() => ({
        tool: SL.state.tool,
        page: SL.state.page,
        go: !!document.getElementById('sl-cut-go'),
        sel: SL.state.model.selected.size,
        focus:
          document.activeElement && document.activeElement.tagName + '#' + document.activeElement.id
      }));

      check(
        keyed.tool === 'cut' && keyed.go,
        `the C key opens the Cut tool: ${JSON.stringify(keyed)}`
      );
      await p4.keyboard.press('Escape');
      await p4.waitForTimeout(300);
      check(
        (await p4.evaluate(
          () =>
            SL.state.tool === 'move' &&
            !document.getElementById('sl-cut-go') &&
            !!document.getElementById('sl-i-x')
        )) && keyed.tool === 'cut',
        'Escape leaves it and the object numbers come back'
      );

      // Enter in the height box cuts, and cuts once, even after the panel was rebuilt by choosing another plane twice
      await p4.evaluate(() => {
        const m = SL.state.model,
          o = m.objects.find(x => /lower/.test(x.name)) || m.objects[0];
        m.selected = new Set([o.id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.afterChange('select', []);
      });

      await p4.keyboard.press('c');
      await p4.waitForSelector('#sl-cut-go', { timeout: 5000 });
      await p4.click('[data-kind="y"]');
      await p4.click('[data-kind="z"]');
      await p4.fill('#sl-cut-h', '8');
      await p4.dispatchEvent('#sl-cut-h', 'input');
      await p4.waitForFunction(
        () =>
          !document.getElementById('sl-cut-go').disabled &&
          /Cut face/.test(document.getElementById('sl-cut-info').innerText),
        null,
        { timeout: 8000 }
      );
      const beforeEnter = await p4.evaluate(() => SL.state.model.onPlate().length);

      await p4.focus('#sl-cut-h');
      await p4.keyboard.press('Enter');
      await p4.waitForTimeout(600);
      const afterEnter = await p4.evaluate(() => SL.state.model.onPlate().length);

      check(
        beforeEnter === 2 && afterEnter === 3,
        `Enter in the height box cuts once (${beforeEnter} objects, then ${afterEnter})`
      );
      check(
        await p4.evaluate(() => !/Cut is not in the Slicer yet/.test(document.body.innerText)),
        'Cut is no longer listed as missing'
      );
      check(
        c4.errors.length === 0,
        `no script errors while cutting: ${c4.errors.slice(0, 2).join(' | ')}`
      );
      await c4.context.close();
    }

    /* ---- cut with pins: the panel's switch and sizes, what it says, and two closed parts that fit each other ---- */
    {
      const c5 = await open(browser, server.base, { width: 1366, height: 800 });
      const p5 = c5.page;

      await p5.evaluate(() => {
        try {
          localStorage.removeItem('dejavu1.slicer.project');
        } catch (e) {
          /* none */
        }
      });

      await p5.reload({ waitUntil: 'domcontentloaded' });
      await p5.waitForFunction(() => window.SL && SL.state.model && SL.state.view, null, {
        timeout: 25000
      });
      await p5.evaluate(async () => {
        await SL.openFromLibrary('3dbenchy.stl');
        const m = SL.state.model;
        m.selected = new Set([m.objects[0].id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.afterChange('select', []);
      });

      await p5.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });
      await p5.click('#sl-t-cut');
      await p5.waitForSelector('#sl-cut-go', { timeout: 5000 });
      check(
        await p5.evaluate(
          () =>
            document.getElementById('sl-cut-pinsize').hidden &&
            !document.getElementById('sl-cut-pins').checked
        ),
        'pins start off and their sizes are hidden'
      );
      await p5.fill('#sl-cut-h', '6');
      await p5.dispatchEvent('#sl-cut-h', 'input');
      await p5.click('label:has(#sl-cut-pins)');
      await p5
        .waitForFunction(
          () => /pins? [0-9.]+ mm wide/.test(document.getElementById('sl-cut-info').innerText),
          null,
          { timeout: 8000 }
        )
        .catch(() => {});

      const said = await p5.evaluate(() => ({
        text: document.getElementById('sl-cut-info').innerText,
        size: !document.getElementById('sl-cut-pinsize').hidden
      }));

      check(
        said.size &&
          /2 pins 5 mm wide and 6 mm tall, each in a socket 0\.2 mm wider and deeper\./.test(
            said.text
          ) &&
          /The pins stand on the bottom part and the sockets go into the top part\./.test(
            said.text
          ),
        `Join with pins shows the sizes and says what will be made: ${said.text.replace(/\s+/g, ' ').slice(0, 220)}`
      );
      const fit = await p5.evaluate(() => {
        const r = document.getElementById('sl-cut-pinsize').getBoundingClientRect(),
          box = document.getElementById('sl-insp').getBoundingClientRect();
        return {
          inside: r.left >= box.left - 1 && r.right <= box.right + 1,
          sideways:
            document.getElementById('sl-insp').scrollWidth >
            document.getElementById('sl-insp').clientWidth + 1
        };
      });

      check(fit.inside && !fit.sideways, `the size row fits the panel: ${JSON.stringify(fit)}`);
      await p5.fill('#sl-cut-pd', '40');
      await p5.dispatchEvent('#sl-cut-pd', 'input');
      await p5
        .waitForFunction(
          () =>
            /20 mm wide|no room on the cut face/.test(
              document.getElementById('sl-cut-info').innerText
            ),
          null,
          { timeout: 8000 }
        )
        .catch(() => {});

      check(
        await p5.evaluate(() =>
          /20 mm wide|no room on the cut face for a pin/.test(
            document.getElementById('sl-cut-info').innerText
          )
        ),
        'a pin typed wider than 20 mm is held to 20 mm (or, where that does not fit, the panel says so)'
      );
      await p5.fill('#sl-cut-pd', '5');
      await p5.dispatchEvent('#sl-cut-pd', 'input');
      const whole = await p5.evaluate(() =>
        SlicerCut.volume(SlicerModel.worldShape(SL.state.model.objects[0]).positions)
      );

      // the sample 3DBenchy is not a closed solid itself (its own open edges show up in any cut), so the pins must add no gap to what a plain cut leaves
      const plainGaps = await p5.evaluate(() => {
        const w = SlicerModel.worldShape(SL.state.model.objects[0]).positions,
          k = (p, i) => [0, 1, 2].map(c => Math.round(p[i + c] * 1e4)).join(',');
        let lo = Infinity;

        for (let i = 2; i < w.length; i += 3) lo = Math.min(lo, w[i]);
        const r = SlicerCut.cut(w, null, { n: [0, 0, 1], d: lo + 6 });

        const open = pos => {
          const e = new Map();
          for (let t = 0; t < pos.length; t += 9)
            for (let j = 0; j < 3; j++) {
              const a = k(pos, t + j * 3),
                b = k(pos, t + ((j + 1) % 3) * 3);
              if (a !== b) e.set(a + '>' + b, (e.get(a + '>' + b) || 0) + 1);
            }

          let bad = 0;

          for (const [id, n] of e) {
            const [a, b] = id.split('>');
            if (n !== 1 || e.get(b + '>' + a) !== 1) bad++;
          }
          return bad;
        };

        return [open(r.upper), open(r.lower)];
      });

      await p5
        .waitForFunction(
          () => /2 pins/.test(document.getElementById('sl-cut-info').innerText),
          null,
          { timeout: 8000 }
        )
        .catch(() => {});

      await p5.click('#sl-cut-go');
      await p5
        .waitForFunction(() => SL.state.model.onPlate().length === 2, null, { timeout: 8000 })
        .catch(() => {});
      const made = await p5.evaluate(() => {
        const m = SL.state.model,
          k = (p, i) => [0, 1, 2].map(c => Math.round(p[i + c] * 1e4)).join(',');

        const open = pos => {
          const e = new Map();
          for (let t = 0; t < pos.length; t += 9)
            for (let j = 0; j < 3; j++) {
              const a = k(pos, t + j * 3),
                b = k(pos, t + ((j + 1) % 3) * 3);
              if (a !== b) e.set(a + '>' + b, (e.get(a + '>' + b) || 0) + 1);
            }

          let bad = 0;

          for (const [id, n] of e) {
            const [a, b] = id.split('>');
            if (n !== 1 || e.get(b + '>' + a) !== 1) bad++;
          }
          return bad;
        };

        return m.onPlate().map(o => ({
          name: o.name,
          vol: SlicerCut.volume(SlicerModel.worldShape(o).positions),
          open: open(o.mesh.positions),
          top: SlicerModel.boundsOf(o).size[2]
        }));
      });
      const ring = (r, g) => 16 * r * r * Math.sin(Math.PI / 16) * g; // a 32-sided circle's area times a length
      const extra = 2 * ring(2.5, 6) - 2 * ring(2.7, 6.2);
      const gapsNow = [
        made.find(o => /\(upper\)/.test(o.name)),
        made.find(o => /\(lower\)/.test(o.name))
      ].map(o => o && o.open);

      check(
        made.length === 2 && gapsNow[0] === plainGaps[0] && gapsNow[1] === plainGaps[1],
        `the pins and sockets add no gap to the parts (open edges ${JSON.stringify(gapsNow)}, a plain cut ${JSON.stringify(plainGaps)})`
      );
      check(
        made.length === 2 && Math.abs(made[0].vol + made[1].vol - (whole + extra)) < whole * 3e-4,
        `the parts hold the model plus two pins less two sockets (${(whole + extra).toFixed(1)} mm³ expected, ${made.reduce((s, o) => s + o.vol, 0).toFixed(1)} made)`
      );
      const lower = made.find(o => /\(lower\)/.test(o.name));

      check(
        lower && Math.abs(lower.top - 12) < 0.1,
        `the bottom part stands 6 mm tall with its 6 mm pins on top: ${lower && lower.top}`
      );
      check(
        await p5.evaluate(() => /joined by 2 pins/.test(document.body.innerText)),
        'a message says the parts are joined by two pins'
      );
      check(
        c5.errors.length === 0,
        `no script errors while cutting with pins: ${c5.errors.slice(0, 2).join(' | ')}`
      );
      await c5.context.close();
    }

    /* ---- the plate a slice is made from keeps the settings, and opening it again offers them back ---- */
    {
      const c6 = await open(browser, server.base, { width: 1366, height: 800 });
      const p6 = c6.page;

      await p6.evaluate(() => {
        try {
          localStorage.removeItem('dejavu1.slicer.project');
        } catch (e) {
          /* none */
        }
      });

      await p6.reload({ waitUntil: 'domcontentloaded' });
      await p6.waitForFunction(
        () => window.SL && SL.state.model && SL.state.view && SL.sets,
        null,
        { timeout: 25000 }
      );
      await p6.evaluate(async () => {
        await SL.openFromLibrary('3dbenchy.stl');
      });
      await p6.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });

      // dragging the plane by its handle in the view moves it along the way it faces
      await p6.evaluate(() => {
        const m = SL.state.model;
        m.selected = new Set([m.onPlate()[0].id]);
        SL.state.view.select([...m.selected]);
        SL.prepare.afterChange('select', []);
      });

      const atPoint = async xy =>
        p6.evaluate(([x, y]) => {
          const e = document.elementFromPoint(x, y);
          return e && e.id;
        }, xy);

      await p6.click('#sl-t-cut');
      await p6.waitForSelector('#sl-cut-go', { timeout: 5000 });
      await p6.waitForTimeout(300);
      const h = await p6.evaluate(() => SL.cut.handle()),
        before = await p6.evaluate(() => Number(document.getElementById('sl-cut-h').value));
      const onCanvas =
        h && (await atPoint([(h[0][0] + h[1][0]) / 2, (h[0][1] + h[1][1]) / 2])) === 'sl-canvas';

      if (h) {
        const mid = [(h[0][0] + h[1][0]) / 2, (h[0][1] + h[1][1]) / 2];
        await p6.mouse.move(mid[0], mid[1]);
        await p6.mouse.down();
        await p6.mouse.move(mid[0], mid[1] - 40, { steps: 6 });
        await p6.mouse.up();
      }

      const after = await p6.evaluate(() => ({
        h: Number(document.getElementById('sl-cut-h').value),
        tool: SL.state.tool
      }));

      check(
        h && onCanvas && after.tool === 'cut' && after.h > before + 1,
        `dragging the plane's arrow up in the view raises the plane (${before} mm to ${after.h} mm)`
      );
      await p6.keyboard.press('Escape');
      const name = await p6.evaluate(async () => {
        SL.state.overrides = { ...SL.state.overrides, wall_loops: 5 };
        SL.state.speed = 80;
        SL.settings.save();
        const n = await SL.preview.savePlate();
        SL.state.overrides = {};
        SL.state.speed = 100;
        SL.settings.save();
        SL.settings.render();
        SL.state.model.clear();
        return n;
      });
      const inFile = await p6.evaluate(async n => {
        const buf = new Uint8Array(
          await (await fetch('/api/files/raw?name=' + encodeURIComponent(n))).arrayBuffer()
        );
        return new TextDecoder('latin1').decode(buf).includes('DejaVu/settings.json');
      }, name);

      check(
        /^plate-/.test(name) && inFile,
        `the plate a slice is made from holds DejaVu/settings.json: ${name}`
      );
      await p6.evaluate(n => SL.openFromLibrary(n), name);
      await p6
        .waitForFunction(
          () =>
            [...document.querySelectorAll('.ob-action')].some(b => b.textContent === 'Use them'),
          null,
          { timeout: 15000 }
        )
        .catch(() => {});

      const offered = await p6.evaluate(() => ({
        plate: SL.state.model.onPlate().length,
        untouched: SL.state.overrides.wall_loops === undefined && SL.state.speed === 100,
        button: [...document.querySelectorAll('.ob-action')].some(b => b.textContent === 'Use them')
      }));

      check(
        offered.plate === 1 && offered.untouched && offered.button,
        `opening it puts the plate back and offers its settings without changing any yet: ${JSON.stringify(offered)}`
      );
      await p6.evaluate(() =>
        [...document.querySelectorAll('.ob-action')].find(b => b.textContent === 'Use them').click()
      );
      await p6
        .waitForFunction(() => SL.state.overrides.wall_loops === 5, null, { timeout: 8000 })
        .catch(() => {});
      const used = await p6.evaluate(() => ({
        walls: SL.state.overrides.wall_loops,
        speed: SL.state.speed
      }));

      check(
        used.walls === 5 && used.speed === 80,
        `Use them brings back the settings it was sliced with: ${JSON.stringify(used)}`
      );
      check(
        c6.errors.length === 0,
        `no script errors while bringing a project back: ${c6.errors.slice(0, 2).join(' | ')}`
      );
      await c6.context.close();
    }

    /* ---- dark, and the phone ---- */
    for (const [label, size, dark] of [
      ['1366-dark', { width: 1366, height: 800 }, true],
      ['390-light', { width: 390, height: 844 }, false],
      ['390-dark', { width: 390, height: 844 }, true]
    ]) {
      const c = await open(browser, server.base, size, dark);
      await c.page.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
      await c.page.waitForTimeout(1800);
      const m = await c.page.evaluate(() => ({
        sideways: document.documentElement.scrollWidth > window.innerWidth + 2,
        slice: (() => {
          const b = document.getElementById('sl-slice');
          if (!b) return null;
          const r = b.getBoundingClientRect();
          return {
            w: r.width,
            h: r.height,
            inside:
              r.left >= 0 && r.right <= window.innerWidth + 1 && r.bottom <= window.innerHeight + 1
          };
        })(),
        dark: document.documentElement.dataset.theme
      }));

      check(!m.sideways, `${label}: nothing scrolls sideways`);
      check(
        m.slice && m.slice.inside && m.slice.w >= 24 && m.slice.h >= 24,
        `${label}: Slice plate is reachable and big enough: ${JSON.stringify(m.slice)}`
      );
      if (dark) check(m.dark === 'dark', `${label}: the dark look is on`);
      if (shots) await c.page.screenshot({ path: path.join(shots, `prepare-${label}.png`) });
      if (label === '390-light') {
        await c.page.evaluate(() => document.getElementById('sl-slice').click());
        await c.page
          .waitForFunction(
            () => SL.state.slice.state === 'done' && SL.pathState && SL.pathState.data,
            null,
            { timeout: 90000 }
          )
          .catch(() => {});

        await c.page.waitForTimeout(1200);
        const ph = await c.page.evaluate(() => {
          const w = s => {
            const e = document.querySelector(s);
            return e ? Math.round(e.getBoundingClientRect().width) : 0;
          };

          const go = document.getElementById('sl-go');

          return {
            panel: w('#sl-pdock'),
            summary: w('#sl-go .sl-go-info'),
            bar: go ? Math.round(go.getBoundingClientRect().height) : 0,
            sideways: document.documentElement.scrollWidth > window.innerWidth + 2
          };
        });

        check(
          ph.panel > 300 && !ph.sideways,
          `${label}: the Preview's figures stack under the view at full width: ${JSON.stringify(ph)}`
        );
        check(
          ph.summary > 150 && ph.bar > 0 && ph.bar < 160,
          `${label}: the Print plate bar keeps its time and weight on one readable line: ${JSON.stringify(ph)}`
        );
        if (shots)
          await c.page.screenshot({
            path: path.join(shots, `preview-${label}.png`),
            fullPage: true
          });
      }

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

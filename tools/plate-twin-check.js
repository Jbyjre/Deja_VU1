#!/usr/bin/env node
// "Show on the printer" in a real browser: the Slicer's plate on the 3D
// printer's bed. Puts a model on the plate, presses the button, and compares
// the 3D view's pixels with the plate shown and taken off. Also the panel's "A
// temperature for this object alone" offer. tests/test_plate_twin_browser.py
// runs it.
//
//     node tools/plate-twin-check.js                   every check
//     node tools/plate-twin-check.js --shots <folder>  also writes pictures at 1366 and 390 px
//     node tools/plate-twin-check.js --probe           only says whether Playwright and a Chromium are available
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
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-platetwin-'));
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

async function open(browser, base, size) {
  const context = await browser.newContext({ viewport: size, serviceWorkers: 'block' });
  await context.addInitScript(() => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      localStorage.setItem('dejavu1.printer', 'u1-garage');
    } catch (e) {
      /* no storage */
    }
  });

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

  return { context, page, errors };
}

// The twin's picture around the bed: a grey value per 4 px cell, so two
// pictures can be compared.
const bedPixels = async page => {
  const at = await page.evaluate(() => Workshop.twinAnchor('bed'));
  const canvas = await page.$('#twin-model canvas');
  if (!at || !canvas) return null;
  const box = await canvas.boundingBox();
  // a phone's picture is a third as wide, and so is the model in it
  const half = Math.min(120, box.width / 6);
  const png = await page.screenshot({
    clip: {
      x: Math.max(0, box.x + at[0] - half),
      y: Math.max(0, box.y + at[1] - half * 1.25),
      width: half * 2,
      height: (half * 5) / 3
    }
  });

  return png;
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

    for (const size of [
      { width: 1366, height: 800 },
      { width: 390, height: 844 }
    ]) {
      const w = size.width;
      const { context, page, errors } = await open(browser, server.base, size);

      await page.evaluate(() => SL.openFromLibrary('3dbenchy.stl'));
      await page.waitForFunction(() => SL.state.model.onPlate().length === 1, null, {
        timeout: 15000
      });
      if (w === 1366) {
        // A temperature for one object: offered as a head of its own.
        const id0 = await page.evaluate(() => SL.state.model.onPlate()[0].id);
        await page.evaluate(id => {
          const m = SL.state.model;
          m.setTool([id], 0);
          m.duplicate([id]);
        }, id0);
        await page
          .waitForFunction(() => SL.state.model.onPlate().length === 2, null, { timeout: 5000 })
          .catch(() => {});
        await page.evaluate(id => {
          const m = SL.state.model;
          m.setTool(
            m.onPlate().map(o => o.id),
            0
          );
          m.selected = new Set([id]);
          SL.prepare.renderInspector();
        }, id0);
        await page.waitForTimeout(300);
        const offer = await page.evaluate(() => {
          const d = document.getElementById('sl-i-temp');
          if (d) d.open = true;
          return d
            ? {
                text: d.textContent.replace(/\s+/g, ' '),
                btn: document.getElementById('sl-i-ownhead')?.textContent || ''
              }
            : null;
        });

        check(
          !!offer &&
            /per head, not per object/.test(offer.text) &&
            offer.btn === 'Print it with T1',
          `${w}: the inspector offers a head of its own for a temperature: ${offer && offer.btn}`
        );
        await page.click('#sl-i-ownhead').catch(() => {});
        await page.waitForTimeout(300);
        const after = await page.evaluate(
          id => ({
            tool: SL.state.model.get(id).tool,
            text: (document.getElementById('sl-i-temp')?.textContent || '').replace(/\s+/g, ' ')
          }),
          id0
        );

        check(after.tool === 1, `${w}: pressing it moves the object to T1 (now T${after.tool})`);
        await page.evaluate(id => {
          const m = SL.state.model;
          m.selected = new Set([id]);
          SL.prepare.renderInspector();
        }, id0);
        const alone = await page.evaluate(() =>
          (document.getElementById('sl-i-temp')?.textContent || '').replace(/\s+/g, ' ')
        );

        check(
          /No other object on this plate uses T1/.test(alone),
          `${w}: then it says the head's temperature is this object's alone`
        );
        await page.evaluate(() => {
          const m = SL.state.model;
          const ids = m.onPlate().map(o => o.id);
          m.remove(ids.slice(1));
        });
        await page
          .waitForFunction(() => SL.state.model.onPlate().length === 1, null, { timeout: 5000 })
          .catch(() => {});
      }

      const btn = await page.$('#sl-t-twin');

      check(!!btn, `${w}: the Slicer's toolbar has Show on the printer`);
      const sent = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /\/api\/printer\/control\//.test(r.url())) sent.push(r.url());
      });
      const hidden = await page.evaluate(() => {
        const objects = SL.state.model.onPlate();
        objects.forEach(o => (o.hidden = true));
        const opened = SL.prepare.showOnPrinter();
        objects.forEach(o => (o.hidden = false));
        return { opened, words: document.getElementById('sl-note')?.textContent || '' };
      });

      check(
        !hidden.opened && /No model on this plate is showing/.test(hidden.words),
        `${w}: with every model hidden it says so: "${hidden.words}"`
      );
      if (w === 1366) await btn.click();
      else await page.evaluate(() => SL.prepare.showOnPrinter());
      await page
        .waitForFunction(() => document.body.dataset.tab === 'control', null, { timeout: 10000 })
        .catch(() => {});
      check(
        await page.evaluate(() => document.body.dataset.tab === 'control'),
        `${w}: pressing it opens the Printer screen`
      );
      await page
        .waitForFunction(
          () => /Slicer's plate/.test(document.getElementById('twin-sync-text')?.textContent || ''),
          null,
          { timeout: 15000 }
        )
        .catch(() => {});

      const line = await page.evaluate(
        () => document.getElementById('twin-sync-text')?.textContent || ''
      );

      check(
        line === "The Slicer's plate, not sliced yet: 1 object where it will print.",
        `${w}: the quiet line says so: "${line}"`
      );
      const off = await page.$('#twin-plate-off');
      const offBox = off && (await off.boundingBox());

      check(
        !!offBox &&
          offBox.width > 0 &&
          offBox.x >= 0 &&
          offBox.x + offBox.width <= w &&
          offBox.y + offBox.height <= size.height + 1 &&
          offBox.height >= 24,
        `${w}: Take the Slicer's plate off is on screen and big enough: ${offBox ? [offBox.x, offBox.y, offBox.width, offBox.height].map(Math.round).join(', ') : 'missing'}`
      );
      await page.waitForTimeout(1500);
      if (shots) await page.screenshot({ path: path.join(shots, `plate-twin-${w}.png`) });

      // From above, with the case see-through, the model must show on the bed.
      await page.evaluate(() => {
        const b = document.querySelector('#wf-views [data-view="top"]');
        if (b) b.click();
      });
      await page.waitForTimeout(1800);
      if (shots) await page.screenshot({ path: path.join(shots, `plate-twin-${w}-top.png`) });
      const withPlate = await bedPixels(page);
      const glassOn = await page.evaluate(
        () => !!document.querySelector('#twin-case [data-case="glass"].active')
      );

      check(glassOn, `${w}: the case turned see-through so the plate shows`);
      await off.click();
      await page.waitForTimeout(600);
      const closedAgain = await page.evaluate(
        () => !!document.querySelector('#twin-case [data-case="closed"].active')
      );

      check(closedAgain, `${w}: taking the plate off puts the case back on`);
      // compare like with like: see-through both times
      await page.evaluate(() => document.querySelector('#twin-case [data-case="glass"]').click());
      await page.waitForTimeout(1500);
      const without = await bedPixels(page);

      await page.evaluate(() => document.querySelector('#twin-case [data-case="closed"]').click());
      const changed =
        withPlate && without
          ? await page.evaluate(
              ([a, b]) =>
                new Promise(done => {
                  // Decode both pictures and count pixels that differ by more
                  // than a little in any channel.
                  const load = src =>
                    new Promise(r => {
                      const i = new Image();
                      i.onload = () => r(i);
                      i.src = 'data:image/png;base64,' + src;
                    });

                  Promise.all([load(a), load(b)]).then(([ia, ib]) => {
                    const c = document.createElement('canvas');
                    c.width = ia.width;
                    c.height = ia.height;
                    const g = c.getContext('2d');

                    g.drawImage(ia, 0, 0);
                    const da = g.getImageData(0, 0, c.width, c.height).data;

                    g.clearRect(0, 0, c.width, c.height);
                    g.drawImage(ib, 0, 0);
                    const db = g.getImageData(0, 0, c.width, c.height).data;
                    let n = 0;

                    for (let i = 0; i < da.length; i += 4)
                      if (
                        Math.abs(da[i] - db[i]) +
                          Math.abs(da[i + 1] - db[i + 1]) +
                          Math.abs(da[i + 2] - db[i + 2]) >
                        30
                      )
                        n++;

                    done(n / (da.length / 4));
                  });
                }),
              [withPlate.toString('base64'), without.toString('base64')]
            )
          : 0;

      check(
        changed > 0.01,
        `${w}: the 3D view draws the model on the bed (${(changed * 100).toFixed(1)} % of the pixels around the bed change with it taken off)`
      );
      const after = await page.evaluate(() => ({
        line: document.getElementById('twin-sync-text')?.textContent || '',
        off: document.getElementById('twin-plate-off').hidden
      }));

      check(
        after.off && !/Slicer's plate/.test(after.line),
        `${w}: taking it off hides the button and the quiet line goes back: "${after.line}"`
      );
      check(
        sent.length === 0,
        `${w}: nothing was sent to the printer (${sent.length} control requests)`
      );
      check(
        errors.length === 0,
        `${w}: no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
      );
      await context.close();
    }
  } finally {
    server.child.kill();
    await browser.close();
  }

  console.log(`\n${results.passed} passed, ${results.failed.length} failed`);
  process.exit(results.failed.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

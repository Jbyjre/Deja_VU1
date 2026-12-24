/* bench-check.js: drives the colour bench test page (frontend/bench.html) in Chromium against the real server, with the real
 * sensor program running as a stand-in Pico (tools/colour_pico_sim.py) down a fake USB port. Not run on a real sensor.
 *
 *   node tools/bench-check.js                 # every check
 *   node tools/bench-check.js --shots <dir>   # and pictures at 1366 and 390 px, light and dark
 *   node tools/bench-check.js --probe         # exit 0 when Chromium can start (used by the test) */
'use strict';
const { spawn } = require('child_process');
const fs = require('fs');
const http = require('http');
const net = require('net');
const os = require('os');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const shots = args.includes('--shots') ? args[args.indexOf('--shots') + 1] : '';
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  console.log('Playwright is not installed: ' + e.message);
  process.exit(1);
}

const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0;
let passed = 0;

function check(ok, words) {
  if (ok) {
    passed += 1;
    console.log('  ok   ' + words);
  } else {
    failed += 1;
    console.log('  FAIL ' + words);
  }
}

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

const get = url =>
  new Promise((resolve, reject) => {
    http
      .get(url, res => {
        let body = '';
        res.on('data', c => (body += c));
        res.on('end', () => resolve({ status: res.statusCode, body, headers: res.headers }));
      })
      .on('error', reject);
  });

const post = (url, body) =>
  new Promise((resolve, reject) => {
    const text = JSON.stringify(body);
    const req = http.request(
      url,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(text) }
      },
      res => {
        res.resume();
        res.on('end', () => resolve(res.statusCode));
      }
    );

    req.on('error', reject);
    req.end(text);
  });

async function startServer(data) {
  const port = await freePort();
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child };
    } catch (e) {
      /* not up yet */
    }

    await sleep(200);
  }

  child.kill();
  throw new Error('the server did not answer');
}

function startPico(onLine) {
  const child = spawn('python3', [path.join(ROOT, 'tools', 'colour_pico_sim.py')], {
    cwd: ROOT,
    stdio: ['pipe', 'pipe', 'inherit'],
    env: { ...process.env, DV1_SIM_PERIOD: '1.0', CIRCUITPY_WIFI_SSID: '' }
  });
  let buffer = '';

  child.stdout.on('data', d => {
    buffer += d;
    let cut;
    while ((cut = buffer.indexOf('\n')) >= 0) {
      onLine(buffer.slice(0, cut));
      buffer = buffer.slice(cut + 1);
    }
  });

  return {
    child,
    say: line => child.stdin.write(line + '\n'),
    spool: name => child.stdin.write('SIM ' + JSON.stringify({ spool: name }) + '\n')
  };
}

/* A fake USB port: what the page writes goes to the stand-in Pico, its lines come back. */
async function fakePort(page, pico) {
  await page.addInitScript(() => {
    window.__queue = [];
    let push = null;

    window.__push = text => {
      if (push) push(new TextEncoder().encode(text));
      else window.__queue.push(text);
    };
    const port = {
      getInfo: () => ({ usbVendorId: 0x239a }),
      readable: null,
      writable: null,
      async open() {
        this.readable = new ReadableStream({
          start(c) {
            push = chunk => c.enqueue(chunk);
            window.__queue.splice(0).forEach(t => window.__push(t));
          }
        });

        this.writable = new WritableStream({
          write: chunk => window.__write(new TextDecoder().decode(chunk))
        });
      },
      async setSignals() {},
      async close() {
        this.readable = null;
        this.writable = null;
        push = null;
      }
    };

    Object.defineProperty(navigator, 'serial', {
      value: { getPorts: async () => [port], requestPort: async () => port, addEventListener() {} },
      configurable: true
    });
  });

  let sent = '';

  await page.exposeFunction('__write', text => {
    sent += text;
    let cut;
    while ((cut = sent.indexOf('\n')) >= 0) {
      pico.say(sent.slice(0, cut));
      sent = sent.slice(cut + 1);
    }
  });
}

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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-bench-'));
  let server = await startServer(data);
  const children = [server.child];
  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  try {
    const context = await browser.newContext({
      viewport: { width: 1366, height: 768 },
      serviceWorkers: 'block',
      acceptDownloads: true
    });
    const page = await context.newPage();
    const errors = [];

    page.on('pageerror', e => errors.push('script error: ' + e.message));
    if (process.env.BENCH_DEBUG) {
      page.on('response', async r => {
        if (r.url().includes('benchtest/reading') && r.status() !== 200)
          console.log('      reading refused: ' + (await r.text()).slice(0, 200));
      });
    }

    // The server is stopped and started again half way, so refused connections are expected then. A busy computer says reset instead.
    let serverDown = false;

    page.on('console', m => {
      if (
        m.type() === 'error' &&
        !/status of 40[34]|ERR_CONNECTION_REFUSED/.test(m.text()) &&
        !(serverDown && /ERR_CONNECTION_RESET/.test(m.text()))
      )
        errors.push('console: ' + m.text());
    });

    let pico = null;

    pico = startPico(line => {
      if (process.env.BENCH_DEBUG && !line.includes('"reading"'))
        console.log('      pico: ' + line.slice(0, 220));
      page.evaluate(t => window.__push && window.__push(t), line + '\n').catch(() => {});
    });
    children.push(pico.child);
    pico.spool('white');
    await fakePort(page, pico);

    const state = async () => JSON.parse((await get(server.base + '/api/benchtest')).body);
    const text = id =>
      page.evaluate(i => document.getElementById(i).textContent.replace(/\s+/g, ' ').trim(), id);

    const until = async (fn, words, ms = 60000) => {
      try {
        await page.waitForFunction(fn, null, { timeout: ms, polling: 200 });
        check(true, words);
        return true;
      } catch (e) {
        check(
          false,
          words +
            ' (waited ' +
            ms / 1000 +
            ' s; sensor chip "' +
            (await text('chip-sensor')) +
            '", step "' +
            (await text('sensor-text')) +
            '", brightness "' +
            (await text('bright-text')) +
            '", running "' +
            (await text('ref-text')) +
            '")'
        );

        return false;
      }
    };

    const shot = async name => {
      if (shots) {
        fs.mkdirSync(shots, { recursive: true });
        await page.screenshot({ path: path.join(shots, name + '.png'), fullPage: true });
      }
    };

    check(
      (await post(server.base + '/api/modules/color_check/toggle', { enabled: false })) === 200,
      'the colour checker is switched off for the first look'
    );
    await page.goto(server.base + '/bench.html', { waitUntil: 'load' });
    await until(
      () => !document.getElementById('banner').hidden,
      'a switched-off colour checker says so'
    );
    await page.click('#banner-button');
    await until(
      () =>
        document.getElementById('banner').hidden &&
        document.getElementById('spool-name').textContent !== 'Loading…',
      'one press switches it on'
    );
    check((await page.locator('#list button').count()) === 22, 'all 22 spools are listed');
    check(
      (await page.locator('#photo button').count()) === 22,
      'all 22 spools can be tapped in the stack photo'
    );
    check(
      await page.evaluate(() => document.getElementById('spool-strip').naturalWidth > 0),
      'the spool picture loads'
    );
    check(
      await page.evaluate(() =>
        document.getElementById('spool-where').textContent.includes('Right stack, 1st from the top')
      ),
      'it starts at the top of the right stack'
    );

    await page.click('#usb-connect');
    await until(
      () => document.getElementById('chip-sensor').textContent === 'Sensor: USB',
      'the sensor connects over USB and readings arrive'
    );
    await page.click('#bright-button');
    await until(
      () => /^Set:/.test(document.getElementById('bright-text').textContent),
      'the brightness sets itself with the white card',
      90000
    );
    await sleep(2500);
    await page.click('#white-button');
    await until(
      () => document.getElementById('chip-white').textContent === 'White: recorded',
      'white is recorded once'
    );
    check(
      await page.locator('#black-button').isVisible(),
      'the black button is still there after white'
    );
    pico.spool('none');
    await sleep(2200);
    await page.click('#black-button');
    await until(
      () => document.getElementById('chip-black').textContent === 'Black: recorded',
      'black is recorded once'
    );
    await until(
      () => document.getElementById('steps').hidden,
      'with both recorded the setup folds away by itself'
    );
    await page.click('#setup-toggle');
    check(
      await page.evaluate(() => document.getElementById('steps').hidden === false),
      'and opens again to be read'
    );
    await shot('1366-setup');
    await page.click('#setup-toggle');

    const measure = async (sim, key) => {
      pico.spool(sim);
      await sleep(2200);
      if (key) await page.keyboard.press('Space');
      else await page.click('#measure');
      await until(
        () => !document.getElementById('next-todo').hidden,
        'measured the spool as ' + sim
      );
    };

    await page.selectOption('#count', '5');
    await page.locator('#spool-name').click();
    await measure('green', true);
    check(
      /ΔE \d/.test(await text('verdict')),
      'it says how far the reading is from the published colour'
    );
    check(/^#[0-9a-f]{6}$/.test(await text('seen-hex')), 'the read colour is shown with its code');
    const fit = await page.evaluate(() => {
      const b = document.getElementById('next-todo').getBoundingClientRect();
      return b.bottom <= innerHeight;
    });

    check(fit, 'the next button is on screen at 1366 by 768 without scrolling');
    await shot('1366-measured');
    await page.keyboard.press('Enter');
    await until(
      () => document.getElementById('spool-where').textContent.includes('Right stack, 2nd'),
      'Enter goes to the next spool in the stack'
    );
    await page.click('#tags button[data-tag="Looks right"]');
    await page.fill('#note', 'Held it flat, 5 mm away.');
    await until(
      () => document.getElementById('note-state').textContent === 'Saved',
      'notes save by themselves'
    );
    await measure('red', false);
    await page.click('#prev');
    await page.click('#next');
    check(
      (await page.inputValue('#note')) === 'Held it flat, 5 mm away.',
      'the note is still there after moving away and back'
    );
    await page.locator('#photo button[data-spool="L1"]').click();
    await until(
      () => document.getElementById('spool-name').textContent === 'Prusa Galaxy Black',
      'tapping the photo picks that spool'
    );
    await measure('black', false);
    await page.locator('#list button[data-spool="R1"]').click();
    await measure('green', false);
    check(
      (await page.locator('#history .bt-reading').count()) === 2,
      'a spool keeps every measurement'
    );
    await page.locator('#history [data-remove]').first().click();
    await until(
      () => document.querySelectorAll('#history .bt-reading').length === 1,
      'a reading can be removed'
    );
    await page.locator('.bt-toast button', { hasText: 'Undo' }).click();
    await until(
      () => document.querySelectorAll('#history .bt-reading').length === 2,
      'and brought back with Undo'
    );
    await page.click('#numbers summary');
    await until(
      () => document.querySelectorAll('#numbers-body tbody tr').length === 10,
      'every band, clear and near infrared are listed'
    );
    check((await text('progress-n')) === '3', 'the progress counts spools, not readings');

    await page.click('#edit-spool');
    await page.fill('#f-name', 'Grass green');
    await page.click('#f-save');
    await until(
      () => document.getElementById('spool-name').textContent === 'Grass green',
      'a spool can be corrected'
    );
    await page.click('#edit-spool');
    await page.click('#f-reset');
    await until(
      () => document.getElementById('spool-name').textContent !== 'Grass green',
      'and put back'
    );

    await page.click('#tab-results');
    await until(
      () => document.querySelectorAll('.bt-score').length === 6,
      'the results show six scores'
    );
    check(
      (await page.locator('#results-body table').count()) >= 2,
      'and the method and spool tables'
    );
    await page.fill('#general-note', 'Kitchen table, holder lid on.');
    await until(
      () => document.getElementById('general-state').textContent === 'Saved',
      'the session note saves'
    );
    await shot('1366-results');
    for (const [name, type] of [
      ['report.html', 'text/html'],
      ['readings.csv', 'text/csv'],
      ['everything.json', 'application/json'],
      ['summary.md', 'text/markdown']
    ]) {
      const reply = await get(
        server.base + '/api/benchtest/' + name + (name === 'report.html' ? '?save=1' : '')
      );
      check(
        reply.status === 200 &&
          reply.headers['content-type'].startsWith(type) &&
          reply.body.length > 200,
        name + ' downloads'
      );
    }

    await page.click('#tab-test');

    /* A reload picks the cable up again by itself, and another Deja Vu1 page gets out of the way while this one tests. */
    await page.reload({ waitUntil: 'load' });
    await until(
      () => ColourBridge.state.status === 'reading',
      'after a reload the cable is picked up again by itself'
    );
    const other = await context.newPage();

    await other.goto(server.base + '/bench.html', { waitUntil: 'load' });
    await until(
      () =>
        ColourBridge.state.status === 'off' && /bench test page/.test(ColourBridge.state.message),
      'a second page asks this one to let go of the cable'
    );
    await other.goto('about:blank');
    await other.close();
    await until(
      () => ColourBridge.state.status === 'reading',
      'and it takes the cable back when that page closes'
    );

    /* Closed and opened again, and the server restarted: nothing may be lost. */
    serverDown = true;
    server.child.kill();
    await sleep(500);
    server = await startServer(data);
    children.push(server.child);
    await page.goto(server.base + '/bench.html', { waitUntil: 'load' });
    serverDown = false;
    await until(
      () =>
        document.getElementById('chip-white').textContent === 'White: recorded' &&
        document.getElementById('progress-n').textContent === '3',
      'after a restart the references and every reading are still there'
    );
    const saved = await state();

    check(
      saved.general_note === 'Kitchen table, holder lid on.' &&
        saved.spools.some(
          s => s.my_note === 'Held it flat, 5 mm away.' && s.tags.includes('Looks right')
        ),
      'so are the notes and tags'
    );

    /* The program stops answering as a note is typed and the page is closed: the words are sent later, not lost. */
    await page.route('**/api/benchtest/note', route => route.abort('connectionrefused'));
    await page.locator('#list button[data-spool="R1"]').click();
    await page.fill('#note', 'Typed while it was not answering.');
    await until(
      () => document.getElementById('note-state').textContent.startsWith('Not saved yet'),
      'a note that cannot be saved says so'
    );
    await page.reload({ waitUntil: 'load' });
    await until(
      () => document.getElementById('note').value === 'Typed while it was not answering.',
      'it is still in the box after a reload'
    );
    await page.unroute('**/api/benchtest/note');
    await until(
      () => document.getElementById('note-state').textContent === 'Saved',
      'and it is saved once the program answers'
    );
    check(
      (await state()).spools.some(
        s => s.id === 'R1' && s.my_note === 'Typed while it was not answering.'
      ),
      'the note is in the bench file'
    );

    await page.setViewportSize({ width: 390, height: 844 });
    await sleep(800);
    check(
      await page.evaluate(() => document.documentElement.scrollWidth <= 390),
      'nothing is wider than a phone screen'
    );
    await shot('390-test');
    await page.click('#tab-results');
    await until(() => document.querySelectorAll('.bt-score').length === 6, 'results on a phone');
    check(
      await page.evaluate(() => document.documentElement.scrollWidth <= 390),
      'and they fit too'
    );
    await shot('390-results');
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.evaluate(() => window.DVTheme.set('dark'));
    await shot('1366-dark-results');
    await page.click('#tab-test');
    await sleep(800);
    await shot('1366-dark');
    check(
      errors.length === 0,
      'no script or console errors' + (errors.length ? ': ' + errors.slice(0, 4).join(' | ') : '')
    );
  } finally {
    await browser.close().catch(() => {});
    for (const child of children) child.kill();
    fs.rmSync(data, { recursive: true, force: true });
  }

  console.log(`${passed} passed, ${failed} failed`);
  process.exit(failed ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

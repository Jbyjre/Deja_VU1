#!/usr/bin/env node
// The colour checker's setup window in a real browser, end to end on this
// computer. The real server, a stand-in printer (tools/stand-in-printer.py)
// and the real firmware file on a stand-in Pico (tools/colour_pico_sim.py),
// which posts over a real socket. A second Pico without Wi-Fi is reached
// through a fake USB port (navigator.serial). What the sensor sees is a model,
// so this tests the chain and not a real sensor's accuracy. Exit code 1 on any
// failed check.
//
//     node tools/colour-setup-check.js [--shots <folder>] [--only wifi|usb|toml|first-run|entry]
//
// `--only entry` runs on its own, in a browser session of its own (the test
// starts it separately): it opens the window from the toolbar, the card, the
// search bar and Settings with the module off.
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, spawnSync } = require('child_process');
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  if (process.argv.includes('--probe')) process.exit(1);
  throw e;
}

const ROOT = path.resolve(__dirname, '..');

// The firmware version the checks expect, read from the firmware itself so a
// new version needs no edit here
const FIRMWARE = /^FIRMWARE = "([^"]+)"/m.exec(
  fs.readFileSync(path.join(ROOT, 'hardware', 'colour-checker', 'code.py'), 'utf8')
)[1];
const FIRMWARE_RE = FIRMWARE.replace(/\./g, '\\.');
const args = process.argv.slice(2);

const flag = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

const shots = flag('--shots');
const only = flag('--only');
if (shots) fs.mkdirSync(shots, { recursive: true });
const failures = [];

const check = (ok, text) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`);
  if (!ok) failures.push(text);
};

const sleep = ms => new Promise(r => setTimeout(r, ms));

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

function get(url) {
  return new Promise((resolve, reject) => {
    http
      .get(url, res => {
        let body = '';
        res.on('data', c => (body += c));
        res.on('end', () => resolve({ status: res.statusCode, body }));
      })
      .on('error', reject);
  });
}

async function startServer() {
  const port = await freePort();
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-colour-'));
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, port, child, data };
    } catch (e) {
      /* not up yet */
    }

    await sleep(200);
  }

  child.kill();
  throw new Error('the server did not answer');
}

function startStandIn() {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', [path.join(ROOT, 'tools', 'stand-in-printer.py')], {
      cwd: ROOT,
      stdio: ['ignore', 'pipe', 'ignore']
    });
    child.stdout.once('data', d => resolve({ child, url: String(d).trim() }));
    child.once('error', reject);
  });
}

// The firmware as a process: lines it prints go to `onLine`; `say` writes a
// line to it.
function startPico(env, onLine) {
  const child = spawn('python3', [path.join(ROOT, 'tools', 'colour_pico_sim.py')], {
    cwd: ROOT,
    stdio: ['pipe', 'pipe', 'inherit'],
    env: { ...process.env, DV1_SIM_PERIOD: '0.5', ...env }
  });
  let buffer = '';

  child.stdout.on('data', d => {
    buffer += d;
    let cut;
    while ((cut = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 1);
      if (onLine) onLine(line);
    }
  });

  return {
    child,
    say: line => child.stdin.write(line + '\n'),
    spool: name => child.stdin.write('SIM ' + JSON.stringify({ spool: name }) + '\n')
  };
}

async function probe() {
  try {
    const b = await chromium.launch({ args: ['--no-sandbox'] });
    await b.close();
    process.exit(0);
  } catch (e) {
    process.exit(1);
  }
}

// Waits for a text in the window's reference note. If it doesn't come, say
// what the window showed, which explains a failure on a slow computer.
async function waitCal(page, re, timeout) {
  try {
    await page.waitForFunction(
      src => new RegExp(src).test(document.getElementById('cs-cal-live').innerText),
      re.source,
      { timeout }
    );
  } catch (e) {
    const said = await page
      .evaluate(() => document.getElementById('cs-cal-live').innerText)
      .catch(() => '?');
    const lastRead = await page
      .evaluate(() => {
        const r = (ColourSetup.state.sensors[0] || {}).reading || {};
        return `flags ${(r.quality_flags || []).join('+') || 'none'}, ${r.captured_at ? Math.round(Date.now() / 1000 - r.captured_at) + ' s old' : 'no reading'}, raw ${JSON.stringify(r.raw || {})}`;
      })
      .catch(() => '?');

    console.log(
      '      waiting for ' +
        re +
        '; the window said: ' +
        said.replace(/\s+/g, ' ').slice(0, 300) +
        '; the last reading: ' +
        lastRead.slice(0, 260)
    );
    throw e;
  }
}

async function main() {
  if (args.includes('--probe')) return probe();
  const server = await startServer();
  const standIn = await startStandIn();
  const children = [server.child, standIn.child];
  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  try {
    const context = await browser.newContext({
      viewport: { width: 1366, height: 900 },
      reducedMotion: 'reduce',
      serviceWorkers: 'block',
      acceptDownloads: true
    });
    await context
      .grantPermissions(['clipboard-read', 'clipboard-write'], { origin: server.base })
      .catch(() => {});
    const page = await context.newPage();
    const errors = [];

    page.on('pageerror', e => errors.push('script error: ' + e.message));
    const refused = [];

    page.on('response', r => {
      if (r.status() === 400)
        refused.push(r.request().method() + ' ' + r.url().replace(server.base, '').split('?')[0]);
    });
    page.on('console', m => {
      if (m.type() === 'error' && !/favicon|status of 40[0134]|status of 502/.test(m.text()))
        errors.push('console: ' + m.text());
    });

    const post = (url, body, raw) =>
      page.evaluate(
        async ([u, b, r]) => {
          const res = await fetch(u, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: r || JSON.stringify(b || {})
          });
          return { status: res.status, body: await res.json().catch(() => ({})) };
        },
        [url, body, raw]
      );

    const getJson = url => page.evaluate(async u => (await fetch(u)).json(), url);

    // A returning person's browser: the first-run setup has been seen, so it
    // does not cover the page.
    await page.addInitScript(() => {
      try {
        localStorage.setItem('dejavu1.setup-seen', '1');
      } catch (e) {
        /* no storage */
      }
    });

    // A fake USB port wired to a stand-in Pico process: what the page writes
    // goes to the process, its lines come back.
    await page.addInitScript(() => {
      window.__serialQueue = [];
      let push = null;

      window.__serialPush = text => {
        if (push) push(new TextEncoder().encode(text));
        else window.__serialQueue.push(text);
      };
      const port = {
        getInfo: () => ({ usbVendorId: 0x239a, usbProductId: 0x8120 }),
        readable: null,
        writable: null,
        async open() {
          this.readable = new ReadableStream({
            start(controller) {
              push = chunk => controller.enqueue(chunk);
              window.__serialQueue.splice(0).forEach(t => window.__serialPush(t));
            }
          });

          this.writable = new WritableStream({
            write: chunk => window.__serialWrite(new TextDecoder().decode(chunk))
          });
        },
        async setSignals() {},
        async close() {
          this.readable = null;
          this.writable = null;
        }
      };

      Object.defineProperty(navigator, 'serial', {
        value: { getPorts: async () => [], requestPort: async () => port, addEventListener() {} },
        configurable: true
      });
    });

    let usbPico = null;
    let usbBuffer = '';

    await page.exposeFunction('__serialWrite', text => {
      usbBuffer += text;
      let cut;
      while ((cut = usbBuffer.indexOf('\n')) >= 0) {
        if (usbPico) usbPico.say(usbBuffer.slice(0, cut));
        usbBuffer = usbBuffer.slice(cut + 1);
      }
    });

    await page.goto(server.base + '/?nointro', { waitUntil: 'load' });
    await page.waitForFunction(
      () => typeof Workshop !== 'undefined' && typeof ColourSetup !== 'undefined',
      null,
      { timeout: 30000 }
    );
    const id = (
      await post('/api/fleet/registry', { name: 'Check stand-in', moonraker_url: standIn.url })
    ).body.id;

    check(!!id, 'the stand-in printer was added');
    await post('/api/modules/color_check/toggle', { enabled: true });
    await page.evaluate(() => {
      const t = document.getElementById('demo-toggle');
      if (t && t.checked) t.click();
    });
    await page.evaluate(pid => Workshop.selectPrinter(pid), id);
    await page.waitForTimeout(1200);
    const q = '?printer=' + id;

    const openCard = async () => {
      await page.evaluate(() => {
        location.hash = '#/filament';
      });
      await page.waitForTimeout(600);
      await page.evaluate(() => Sections.reveal(document.getElementById('colors')));
    };

    if (!only || only === 'toml') {
      const out = await page.evaluate(() => ({
        tricky: ColourSetup.tomlString('pa"ss\\w\nrd é'),
        file: ColourSetup.tomlFor({
          ssid: 'Home Net',
          password: 'p"w\\',
          servers: ['192.168.1.23:8000', 'laptop.local:8000'],
          printer: 'abc',
          code: ''
        }),
        bad: ColourSetup.problems({
          ssid: '',
          password: 'short',
          servers: [],
          printer: '',
          code: 'x'
        }).length,
        good: ColourSetup.problems({
          ssid: 'Home',
          password: '12345678',
          servers: ['1.2.3.4:8000'],
          printer: 'p',
          code: ''
        }).length,
        long: ColourSetup.problems({
          ssid: 'x'.repeat(33),
          password: '',
          servers: ['a'],
          printer: 'p'
        })[0]
      }));
      check(
        out.tricky === '"pa\\"ss\\\\w\\u000ard é"',
        'a password with a quote, a backslash, a newline and an accent is written as a TOML string'
      );
      check(
        out.file.includes('CIRCUITPY_WIFI_PASSWORD = "p\\"w\\\\"') &&
          out.file.includes('DV1_SERVER = "192.168.1.23:8000, laptop.local:8000"') &&
          !out.file.includes('DV1_PAIR_CODE'),
        'settings.toml holds the name, password, addresses and printer'
      );
      check(
        out.bad === 5 && out.good === 0,
        'incomplete Wi-Fi details are listed in words and complete ones are not'
      );
      check(/32 characters/.test(out.long), 'a Wi-Fi name over 32 bytes is refused in words');
    }

    if (only === 'entry') {
      // The setup is easy to find: with the module off, every place that
      // offers it is there and opens the window.
      await post('/api/modules/color_check/toggle', { enabled: false });
      await page.evaluate(() => {
        location.hash = '#/filament';
      });
      const toolbar = page.locator('[data-pb="colour-setup"]');

      await toolbar.waitFor({ state: 'visible', timeout: 20000 });
      check(
        /Set up the colour checker/.test(await toolbar.innerText()),
        'the toolbar of the Filament screen offers Set up the colour checker with the module off'
      );
      await toolbar.click();
      await page.locator('#colour-setup[open]').waitFor({ timeout: 10000 });
      check(
        await page
          .locator('#cs-module-live [data-turn-on]')
          .waitFor({ timeout: 10000 })
          .then(
            () => true,
            () => false
          ),
        'the toolbar button opens the window, which offers to turn the module on'
      );
      await page.locator('#colour-setup-close').click();
      await page.evaluate(() => Sections.reveal(document.getElementById('colors')));
      await page.waitForTimeout(500);
      check(
        await page.locator('#colour-setup-open').isVisible(),
        'the Right colour loaded? card shows Set up the colour checker with the module off'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-entry-filament.png') });
      await page.locator('#feature-search').fill('colour checker');
      const hit = page.locator('.fx-item', { hasText: 'Set up the colour checker' }).first();

      await hit.waitFor({ timeout: 10000 });
      check(
        await hit.isVisible(),
        'the search bar (Ctrl+K) lists Set up the colour checker for "colour checker"'
      );
      await hit.click();
      await page.locator('#colour-setup[open]').waitFor({ timeout: 10000 });
      check(true, 'choosing it in the search bar opens the window');
      await page.locator('#colour-setup-close').click();
      await page.evaluate(() => {
        location.hash = '#/settings';
      });
      await page.waitForTimeout(800);
      const row = page.locator('[data-mod-row="color_check"] [data-colour-setup]');

      await row.waitFor({ state: 'attached', timeout: 20000 });
      await page.evaluate(() => Sections.reveal(document.getElementById('module-list')));
      await page.waitForTimeout(500);
      await row.scrollIntoViewIfNeeded();
      check(
        await row.isVisible(),
        'Settings, Optional extras has a Set up button on the colour checker row'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-entry-settings.png') });
      await row.click();
      await page.locator('#colour-setup[open]').waitFor({ timeout: 10000 });
      check(true, 'the Optional extras button opens the window');
      await page.locator('#colour-setup-close').click();

      await post('/api/modules/color_check/toggle', { enabled: true });
      await page.evaluate(() => {
        modGate.off.delete('color_check');
      });

      // A dialog's close event arrives as a late task. Closing the window and
      // opening it again in one go must leave the new one refreshing every two
      // seconds: the late event used to stop its timer, and Turn it on stayed
      // on "Turning on…".
      let asked = 0;

      const countAsked = r => {
        if (/\/api\/colorcheck\/sensors/.test(r.url())) asked += 1;
      };

      page.on('request', countAsked);
      await page.evaluate(() => {
        ColourSetup.open(null);
        document.getElementById('colour-setup-close').click();
        ColourSetup.open(null);
      });
      await page.waitForTimeout(1000);
      const askedBefore = asked;

      await page.waitForTimeout(4500);
      page.off('request', countAsked);
      check(
        asked - askedBefore >= 1 && (await page.locator('#colour-setup').evaluate(d => d.open)),
        'a window closed and opened again in one go keeps refreshing (the late close event does not stop its timer)'
      );
      await page.locator('#colour-setup-close').click();
    }

    if (!only || only === 'first-run') {
      // The module starts switched off: the window says so and turns it on in
      // one press.
      await post('/api/modules/color_check/toggle', { enabled: false });
      await page.evaluate(() => ColourSetup.open(null));
      await page.locator('#colour-setup[open]').waitFor();
      await page.locator('#cs-module-live [data-turn-on]').waitFor({ timeout: 15000 });
      check(
        /switched off/.test(await page.locator('#cs-module-live').innerText()) &&
          (await page.locator('#cs-module-live').isVisible()),
        'with the module off the top of the window says so and offers Turn it on'
      );
      const quiet = await page.locator('#cs-problems').innerText();

      check(
        !/printer|address/i.test(quiet) &&
          /Looking/.test(await page.locator('#cs-addresses').innerText()),
        'a window opened with the module off does not complain about an address or a printer nobody could have chosen'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-setup-module-off.png') });
      await page.locator('#cs-module-live [data-turn-on]').click();
      await page.waitForFunction(
        () => !document.querySelector('#cs-module-live [data-turn-on]'),
        null,
        { timeout: 15000 }
      );
      check(
        await page.locator('#colour-setup').evaluate(d => d.open),
        'the window stays open after the switch is turned on'
      );
      check(
        /Waiting for the Pico/.test(await page.locator('#cs-find-live').innerText()),
        'after the switch the window waits for the Pico'
      );
      await page.locator('#colour-setup-close').click();

      // A VPN or a virtual adapter can put a wrong address first, so up to
      // three of this computer's addresses are offered ticked.
      await page.route('**/api/colorcheck/connection*', route =>
        route.fulfill({
          contentType: 'application/json',
          body: JSON.stringify({
            printer_id: id,
            physical: true,
            port: 8000,
            addresses: [
              '10.8.0.2:8000',
              '192.168.1.23:8000',
              '172.20.48.1:8000',
              '172.17.0.1:8000'
            ],
            name: 'laptop.local:8000',
            device_lock: false
          })
        })
      );
      await page.evaluate(() => ColourSetup.open(null));
      await page.waitForFunction(
        () => document.querySelectorAll('#cs-addresses input[type=checkbox]').length === 5,
        null,
        { timeout: 15000 }
      );
      const ticks = await page.$$eval('#cs-addresses input[type=checkbox]', boxes =>
        boxes.map(b => b.checked)
      );

      check(
        JSON.stringify(ticks) === '[true,true,true,false,false]',
        'three of four home-network addresses start ticked, the fourth and the .local name do not'
      );
      await page.fill('#cs-ssid', 'HomeNet');
      await page.fill('#cs-pass', 'correct-horse');
      await page.waitForTimeout(200);
      const file = await page.locator('#cs-toml').innerText();

      check(
        file.includes('DV1_SERVER = "10.8.0.2:8000, 192.168.1.23:8000, 172.20.48.1:8000"'),
        'the file lists the ticked addresses in order'
      );
      await page.fill('#cs-address-typed', '1.1.1.1:8000, 2.2.2.2:8000');
      await page.waitForTimeout(200);
      check(
        /at most four addresses/.test(await page.locator('#cs-problems').innerText()) &&
          (await page.locator('#cs-download').isDisabled()),
        'five addresses are refused in words, because the Pico keeps four'
      );
      await page.fill('#cs-address-typed', '');
      await page.fill('#cs-ssid', '');
      await page.fill('#cs-pass', '');
      await page.locator('#colour-setup-close').click();
      await page.unroute('**/api/colorcheck/connection*');
    }

    if (!only || only === 'wifi') {
      /* The Pico on Wi-Fi: it posts before it is assigned, so the app lists it. */
      const wifiPico = startPico(
        {
          CIRCUITPY_WIFI_SSID: 'HomeNet',
          CIRCUITPY_WIFI_PASSWORD: 'correct-horse',
          DV1_SERVER: '127.0.0.1:' + server.port,
          DV1_PRINTER: id
        },
        null
      );
      children.push(wifiPico.child);
      wifiPico.spool('none');
      await openCard();
      await page
        .waitForFunction(() => /waiting/i.test(document.getElementById('colors').innerText), null, {
          timeout: 30000
        })
        .catch(() => {});
      check(
        /waiting/i.test(await page.locator('#colors').innerText()),
        'the card says a colour checker is waiting before it has a head'
      );
      if (shots && process.env.CHECK_DEBUG)
        await page.screenshot({ path: path.join(shots, 'debug-card.png') });
      if (process.env.CHECK_DEBUG)
        console.log(
          await page.evaluate(() =>
            JSON.stringify({
              hash: location.hash,
              bar: document.getElementById('colour-setup-bar').hidden,
              state: document.getElementById('colour-sensor-state').textContent,
              colors: document.getElementById('colors').innerText.slice(0, 160),
              vis: !!document.getElementById('colour-setup-open').offsetParent,
              tab:
                document.querySelector('.tab-panel.active, .tab-panel:not([hidden])') &&
                document.querySelector('.tab-panel.active, .tab-panel:not([hidden])').id
            })
          )
        );

      await page.locator('#colour-setup-open').click();
      await page.locator('#colour-setup[open]').waitFor();
      check(
        await page.locator('#cs-ssid').isVisible(),
        'the setup window opens with the Wi-Fi details ready to fill in'
      );
      check(
        (await page.locator('.cs-step h3').allInnerTexts()).length === 7 &&
          /^Print the holder/.test((await page.locator('.cs-step h3').first().innerText()).trim()),
        'the window has seven steps and starts with building it'
      );
      check(
        (await page.locator('.cs-need li').count()) === 4 &&
          (await page.locator('.cs-wires tr').count()) === 5,
        'it lists what you need and the five wires'
      );
      if (shots)
        await page
          .locator('#colour-setup .dialog-panel')
          .screenshot({ path: path.join(shots, 'colour-setup-top.png') });

      /* Step 1: the details and the four ways. */
      await page.fill('#cs-ssid', 'HomeNet');
      await page.fill('#cs-pass', 'correct-horse');
      await page.fill('#cs-address-typed', '127.0.0.1:' + server.port);
      await page.waitForTimeout(300);
      const preview = await page.locator('#cs-toml').innerText();

      check(
        /CIRCUITPY_WIFI_SSID = "HomeNet"/.test(preview) &&
          !/correct-horse/.test(preview) &&
          new RegExp(`DV1_PRINTER = "${id}"`).test(preview),
        'the preview shows the lines with the password hidden'
      );
      await page.check('#cs-showpass');
      check(
        /correct-horse/.test(await page.locator('#cs-toml').innerText()),
        'the password shows when asked'
      );
      const [download] = await Promise.all([
        page.waitForEvent('download'),
        page.locator('#cs-download').click()
      ]);
      const text = fs.readFileSync(await download.path(), 'utf8');

      check(
        download.suggestedFilename() === 'settings.toml' &&
          text.includes('CIRCUITPY_WIFI_PASSWORD = "correct-horse"') &&
          text.includes(`DV1_SERVER = "127.0.0.1:${server.port}"`),
        'the download is settings.toml with the real password and address'
      );
      await page.locator('#cs-copy').click();
      await page.waitForTimeout(300);
      const clip = await page.evaluate(() => navigator.clipboard.readText()).catch(() => null);

      check(
        clip === null || clip.includes('CIRCUITPY_WIFI_SSID = "HomeNet"'),
        'copy puts the same lines on the clipboard'
      );
      await page.fill('#cs-ssid', '');
      await page.waitForTimeout(200);
      check(
        (await page.locator('#cs-download').isDisabled()) &&
          /Wi-Fi name/.test(await page.locator('#cs-problems').innerText()),
        'with the Wi-Fi name missing the buttons are off and the words say why'
      );
      await page.fill('#cs-ssid', 'HomeNet');
      check(
        !(await server.child.killed) &&
          JSON.stringify(await getJson('/api/colorcheck/sensors' + q)).indexOf('correct-horse') < 0,
        'the password never reached the server'
      );

      /* Step 2: the Pico announces itself and is given a head. */
      await page.locator('#cs-find-live [data-cs-assign]').waitFor({ timeout: 40000 });
      const found = await page.locator('#cs-find-live').innerText();

      check(
        /Wi-Fi, signal -58 dBm/.test(found) && /pico-deadbeef00000001/.test(found),
        'the found Pico shows how it connects and its signal'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-setup-1366-found.png') });
      await page.locator('#cs-find-live [data-cs-assign]').click();
      await page.locator('#cs-find-live [data-cs-pick]').waitFor({ timeout: 20000 });
      check(
        /Head T0/.test(await page.locator('#cs-find-live').innerText()),
        'the Pico is assigned to head T0'
      );

      /* Step 3: the channel test. */
      await page.waitForFunction(
        () => document.querySelectorAll('#cs-bars .cs-bar').length === 8,
        null,
        { timeout: 20000 }
      );
      check(true, 'eight band bars are drawn from the latest reading');
      await page.locator('[data-cs-test="start"]').click();
      wifiPico.spool('none');
      await page.locator('[data-cs-test="dark"]').click();
      await page.locator('[data-cs-test="light"]').waitFor({ timeout: 30000 });
      wifiPico.spool('white');
      await page.waitForTimeout(1500);
      await page.locator('[data-cs-test="light"]').click();
      await page.waitForFunction(
        () => /reacted/i.test(document.getElementById('cs-test-live').innerText),
        null,
        { timeout: 30000 }
      );
      check(
        /All eight bands/.test(await page.locator('#cs-test-live').innerText()),
        'the channel test passes when every band reacts'
      );
      wifiPico.spool('none');
      await page.locator('[data-cs-test="start"]').click();
      await page.locator('[data-cs-test="dark"]').click();
      await page.locator('[data-cs-test="light"]').waitFor({ timeout: 30000 });
      await page.waitForTimeout(1500);
      await page.locator('[data-cs-test="light"]').click();
      await page.waitForFunction(
        () => /did not react/i.test(document.getElementById('cs-test-live').innerText),
        null,
        { timeout: 30000 }
      );
      check(
        /did not react/.test(await page.locator('#cs-test-live').innerText()),
        'the channel test names the bands that did not move'
      );

      /* Step 4: brightness, by command through the app to the Wi-Fi sensor. */
      wifiPico.spool('white');
      await page.waitForTimeout(1200);

      /* By hand first: a gain and a light chosen in the window reach the sensor. */
      await page.locator('.cs-way summary', { hasText: 'Or set the gain' }).click();
      await page.locator('#cs-g-gain').selectOption('4');
      await page.fill('#cs-g-led', '12');
      await page.locator('#cs-g-apply').click();
      await page.waitForFunction(
        () => /Done: the sensor uses/.test(document.getElementById('cs-g-note').innerText),
        null,
        { timeout: 60000 }
      );
      await page.waitForFunction(
        () => {
          const s = ColourSetup.state.sensors[0];
          return (
            s &&
            s.reading &&
            s.reading.settings &&
            s.reading.settings.gain === 4 &&
            s.reading.settings.led_ma === 12
          );
        },
        null,
        { timeout: 30000 }
      );
      check(true, 'a gain and a light chosen by hand reach the Wi-Fi sensor');
      await page.locator('[data-cs-gain="auto"]').click();
      await page.waitForFunction(
        () =>
          /keeps the brightest channel/i.test(document.getElementById('cs-gain-live').innerText),
        null,
        { timeout: 60000 }
      );
      check(
        /keeps the brightest channel/.test(await page.locator('#cs-gain-live').innerText()),
        'Find the right brightness reaches the Wi-Fi sensor and its answer comes back'
      );

      /* Step 5: references, then a colour. */
      await page.waitForTimeout(2500);
      await page.locator('[data-cs-cal="white"]').click();
      await page.waitForFunction(
        () =>
          /Calibrated against a white reference/i.test(
            document.getElementById('cs-cal-live').innerText
          ),
        null,
        { timeout: 30000 }
      );
      check(true, 'the white reference is recorded from the Wi-Fi sensor');
      wifiPico.spool('orange');
      await page.waitForFunction(
        () => /measured on head T0/.test(document.getElementById('cs-done-live').innerText),
        null,
        { timeout: 40000 }
      );
      const hex = await page.locator('#cs-done-live [data-hex]').first().getAttribute('data-hex');
      const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

      check(
        /^#[0-9a-f]{6}$/.test(hex) && r > b + 80 && r > g,
        `an orange spool reads as an orange (${hex})`
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'colour-setup-1366-measured.png') });

      // The report to copy: what the app and the Pico say, without the Wi-Fi
      // name or the password.
      await page.fill('#cs-ssid', 'HomeNet');
      await page.fill('#cs-pass', 'correct-horse');
      await page.locator('summary', { hasText: 'If nothing works' }).click();
      await page.locator('#cs-report').scrollIntoViewIfNeeded();
      await page.locator('#cs-report-text').evaluate(el => {
        el.hidden = true;
      });
      await page.locator('#cs-report').click();
      await page.waitForFunction(() => !document.getElementById('cs-report-text').hidden, null, {
        timeout: 15000
      });
      const message = await page.locator('#cs-report-text').innerText();

      if (
        !/- T0: pico-deadbeef00000001 \/ inlet-0 \/ as7341-1; (unreadable, )?reading/.test(message)
      )
        console.log('--- the report as the window wrote it:\n' + message + '---');
      check(
        /Sensors with a head: 1/.test(message) &&
          /- T0: pico-deadbeef00000001 \/ inlet-0 \/ as7341-1; (unreadable, )?reading/.test(
            message
          ) &&
          new RegExp('via wifi -58 dBm, firmware ' + FIRMWARE_RE).test(message),
        'the report names the sensor, how it connects, its signal and its firmware'
      );
      check(
        /Right colour loaded\? switched on/.test(message) &&
          /Window steps: build ok, connect ok, find ok, test (ok|todo), gain ok, cal ok, done ok/.test(
            message
          ) &&
          new RegExp('the colour checker firmware this build offers: ' + FIRMWARE_RE).test(message),
        'the report says the module is on, which steps are done and which firmware this build offers'
      );
      check(
        !/correct-horse|HomeNet/.test(message),
        'the report holds neither the Wi-Fi name nor the password'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-setup-report.png') });
      await page.fill('#cs-ssid', 'HomeNet');

      // The bench: three readings of a spool whose colour is known, the file
      // for the report tool, and the report.
      await page.locator('#cs-bench summary').click();
      await page.fill('#cs-b-brand', 'Acme');
      await page.fill('#cs-b-material', 'PLA');
      await page.fill('#cs-b-name', 'Signal orange');
      await page.locator('#cs-b-take').click();
      await page.waitForFunction(
        () => /Recorded 3 readings/.test(document.getElementById('cs-b-note').innerText),
        null,
        { timeout: 90000 }
      );
      await page
        .waitForFunction(
          () => /3 readings/.test(document.getElementById('cs-bench-list').innerText),
          null,
          { timeout: 30000 }
        )
        .catch(() => {});

      check(
        /Acme PLA Signal orange/.test(await page.locator('#cs-bench-list').innerText()) &&
          /3 readings/.test(await page.locator('#cs-bench-list').innerText()),
        'the bench lists the spool with its three readings'
      );
      check(
        (await page.locator('#cs-b-mode').boundingBox()).width >= 150,
        'the bench\'s How list is wide enough to show "Strand in the holder"'
      );
      const [benchFile] = await Promise.all([
        page.waitForEvent('download'),
        page.locator('#cs-b-download').click()
      ]);
      const benchPath = await benchFile.path();
      const benchData = JSON.parse(fs.readFileSync(benchPath, 'utf8'));

      check(
        benchFile.suggestedFilename() === 'colour-bench.json' &&
          benchData.samples.length === 3 &&
          benchData.samples[0].raw &&
          benchData.samples[0].reference,
        'the download holds the readings with their raw counts and the references in force'
      );
      const report = spawnSync(
        'python3',
        [path.join(ROOT, 'tools', 'colour-bench.py'), 'report', benchPath],
        { encoding: 'utf8' }
      );

      check(
        report.status === 0 &&
          /Not enough data to quote a rate/.test(report.stdout) &&
          /Acme PLA Signal orange/.test(report.stdout) &&
          !/SYNTHETIC/.test(report.stdout),
        'the report tool reads the download and refuses to quote a rate from one spool'
      );

      /* A changed brightness drops the colour and says why. */
      const before = (await getJson('/api/colorcheck/sensors' + q)).sensors[0].reading.settings
        .gain;
      const other = before === 4 ? 8 : 4;

      await post('/api/colorcheck/command' + q, { toolhead: 'T0', cmd: 'set', gain: other });
      await page.waitForFunction(
        () => /settings changed/i.test(document.getElementById('cs-cal-live').innerText),
        null,
        { timeout: 40000 }
      );
      check(
        new RegExp(`gain ${before}.*gain ${other}`).test(
          await page.locator('#cs-cal-live').innerText()
        ),
        'after the gain changes the window says what changed and that the white reference must be recorded again'
      );
      await post('/api/colorcheck/command' + q, { toolhead: 'T0', cmd: 'set', gain: before });
      await page.waitForFunction(
        () =>
          /Calibrated against a white reference/i.test(
            document.getElementById('cs-cal-live').innerText
          ),
        null,
        { timeout: 40000 }
      );
      check(true, 'putting the gain back brings the calibration back');

      // Steps 5 and 6: the window waits for a steady reading, fixes a clipped
      // white itself, keeps a colour from flickering and says where to go
      // next. The sensor's answers are rewritten where the stand-in can't be
      // made to misbehave.
      const calEntries = () => {
        const found = [];

        const walk = o => {
          if (o && typeof o === 'object') {
            if ('white' in o && 'dark' in o) found.push(o);
            else Object.values(o).forEach(walk);
          }
        };

        try {
          walk(
            JSON.parse(fs.readFileSync(path.join(server.data, 'colour_calibrations.json'), 'utf8'))
          );
        } catch (e) {
          /* nothing saved yet */
        }

        return found;
      };

      const peakOf = reference =>
        Math.max(
          ...['f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8'].map(n => reference.raw[n] || 0)
        );

      let rewrite = null;

      await page.route('**/api/colorcheck/sensors*', async route => {
        if (!rewrite) return route.continue();
        const res = await route.fetch();
        const body = await res.json();
        rewrite(body);
        await route.fulfill({
          response: res,
          body: JSON.stringify(body),
          contentType: 'application/json'
        });
      });

      await page.evaluate(() => {
        ColourSetup.state.settleMs = 90000;
        ColourSetup.state.holdMs = 3000;
      });
      const clearRefs = () =>
        post('/api/colorcheck/calibration' + q, { toolhead: 'T0', step: 'clear' });
      const calText = () => page.locator('#cs-cal-live').innerText();

      // A white target that is too bright: the window sets the brightness
      // itself, then records.
      await clearRefs();
      wifiPico.spool('white');
      await post('/api/colorcheck/command' + q, {
        toolhead: 'T0',
        cmd: 'set',
        gain: 512,
        led_ma: 20
      });

      await page.waitForFunction(
        () => {
          const s = ColourSetup.state.sensors[0];
          return s && s.reading && (s.reading.quality_flags || []).includes('saturated');
        },
        null,
        { timeout: 40000 }
      );
      check(
        true,
        'a white target at the highest gain and a strong light makes the sensor flag clipping'
      );
      await page.locator('[data-cs-cal="white"]').click();
      await waitCal(page, /Hold still|sets the brightness/, 20000);
      check(true, 'pressing White reference while it clips shows what the window is waiting for');
      await waitCal(page, /White reference recorded/, 120000);
      const clipped = await calText();

      check(
        /The brightness was set first\./.test(clipped),
        'a clipped white is fixed by the window itself and the note says so'
      );
      const entry = calEntries().find(e => e.white);

      check(
        !!entry && peakOf(entry.white) < 0.9 * (entry.white.settings.full_scale || 65535),
        "the white reference it recorded is below the chip's limit"
      );
      check(
        /brightest band read \d+(\.\d+)? % of the chip's range/.test(clipped),
        'the note says how bright the white reference was'
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'colour-setup-1366-references.png') });

      // A steady target is recorded without any help, and the dark one with
      // the target taken away.
      await clearRefs();
      wifiPico.spool('white');
      await page.waitForTimeout(1500);
      await page.locator('[data-cs-cal="white"]').click();
      await waitCal(page, /White reference recorded/, 150000);
      check(
        !/brightness was set first/.test(await calText()),
        'a white target that is already fine is recorded without touching the brightness'
      );
      wifiPico.spool('none');
      await page.waitForTimeout(1500);
      await page.locator('[data-cs-cal="dark"]').click();
      await waitCal(page, /Dark reference recorded/, 150000);
      check(
        calEntries().some(e => e.white && e.dark),
        'the dark reference is saved next to the white one'
      );
      check(
        /Calibrated against a white and a dark reference|dark reference/i.test(await calText()),
        'the window now reports both references'
      );

      /* Moving: the window says why it waits, then records once the target is still. */
      await clearRefs();
      wifiPico.spool('white');
      await page.waitForTimeout(1500);

      rewrite = body => {
        const s = body.sensors && body.sensors[0];
        if (s && s.reading) {
          s.reading.quality_flags = ['unstable'];
          s.status = 'unreadable';
        }
      };

      await page.locator('[data-cs-cal="white"]').click();
      await waitCal(page, /Hold still\. The reading kept moving/, 30000);
      check(true, 'while the sensor reports a moving reading the window says "Hold still" and why');
      rewrite = null;
      await waitCal(page, /White reference recorded/, 150000);
      check(true, 'once the target is still the window records the white reference by itself');

      /* The colour in step 6 does not flash to an error when a reading wobbles. */
      wifiPico.spool('orange');
      await page.waitForFunction(
        () => /measured on head T0/.test(document.getElementById('cs-done-live').innerText),
        null,
        { timeout: 60000 }
      );
      const steady = await page
        .locator('#cs-done-live [data-hex]')
        .first()
        .getAttribute('data-hex');

      rewrite = body => {
        const s = body.sensors && body.sensors[0];
        if (s && s.reading) {
          s.reading.quality_flags = ['unstable'];
          s.status = 'unreadable';
          s.detected_hex = null;
        }
      };

      await page.waitForFunction(
        () =>
          /last steady reading on head T0/.test(document.getElementById('cs-done-live').innerText),
        null,
        { timeout: 15000 }
      );
      check(
        (await page.locator('#cs-done-live [data-hex]').first().getAttribute('data-hex')) ===
          steady,
        'a wobbling reading keeps the last steady colour on screen, labelled as that'
      );
      await page.waitForFunction(
        () =>
          /hold the strand still/i.test(document.getElementById('cs-done-live').innerText) &&
          !/last steady/.test(document.getElementById('cs-done-live').innerText),
        null,
        { timeout: 15000 }
      );
      check(true, 'after a few seconds the held colour goes and the reason is in plain words');
      rewrite = null;

      /* Quiet: the pointer says the Pico stopped, and what to check. */
      rewrite = body => {
        const s = body.sensors && body.sensors[0];
        if (s) {
          s.age_s = 40;
          s.status = 'stale';
        }
      };

      await page.waitForFunction(
        () => /The Pico has gone quiet/.test(document.getElementById('cs-next').innerText),
        null,
        { timeout: 15000 }
      );
      check(
        /40 seconds/.test(await page.locator('#cs-next').innerText()),
        'a Pico that has sent nothing for 40 seconds is named at the top of the window'
      );
      rewrite = null;
      await page.waitForFunction(
        () => !/gone quiet/.test(document.getElementById('cs-next').innerText),
        null,
        { timeout: 15000 }
      );
      check(true, 'the quiet warning goes away when readings come again');

      // The pointer: after the references are forgotten it says to record
      // them, and its button goes to that step.
      await clearRefs();
      await page.waitForFunction(
        () => /Next, step 6/.test(document.getElementById('cs-next').innerText),
        null,
        { timeout: 15000 }
      );
      check(
        (await page.locator('.cs-step[data-next]').count()) === 1 &&
          (await page.locator('#cs-next [data-cs-goto="cal"]').isVisible()),
        'the pointer names step 6 once the references are gone, with a button to go there'
      );
      await page.locator('#cs-next [data-cs-goto="cal"]').click();
      check(
        await page.locator('[data-cs-cal="white"]').isVisible(),
        'its button brings step 6 into view'
      );
      wifiPico.spool('white');
      await page.waitForTimeout(1500);
      await page.locator('[data-cs-cal="white"]').click();
      await waitCal(page, /White reference recorded/, 150000);
      await page.waitForFunction(
        () => /Next, step 7|Set up/.test(document.getElementById('cs-next').innerText),
        null,
        { timeout: 15000 }
      );
      check(true, 'after the white reference the pointer moves on to step 7');

      // The window on a phone and in the dark: nothing wider than the window,
      // every button big enough, and readable text on the pointer, the meter
      // and the held colour.
      const fit = () =>
        page.evaluate(() => {
          const d = document.getElementById('colour-setup');
          const small = [...d.querySelectorAll('button, summary, select, input:not([type=hidden])')]
            .filter(el => el.offsetParent && !el.disabled)
            .map(el => {
              const r = el.getBoundingClientRect();
              return r.width > 0 &&
                r.height > 0 &&
                (r.height < 24 || r.width < 24) &&
                !(el.type === 'checkbox' || el.type === 'radio')
                ? (el.textContent || el.id || el.tagName).trim().slice(0, 30)
                : null;
            })
            .filter(Boolean);
          const wide = [
            ...d.querySelectorAll(
              '.cs-step, .cs-next, #cs-cal-meter, #cs-cal-live, #cs-done-live, .cs-refs'
            )
          ]
            .filter(el => el.scrollWidth > el.clientWidth + 1)
            .map(el => el.className || el.id);
          const edge = d.getBoundingClientRect().right + 1;
          const out = [...d.querySelectorAll('*')]
            .filter(
              el =>
                el.offsetParent &&
                el.getBoundingClientRect().right > edge &&
                !el.closest('pre, code, .cs-toml, [hidden]')
            )
            .slice(0, 4)
            .map(
              el =>
                `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''}`
            );

          return { over: d.scrollWidth - d.clientWidth, small, wide, out };
        });

      await page.setViewportSize({ width: 390, height: 844 });
      await page.waitForTimeout(500);
      await page.locator('#cs-cal-live').scrollIntoViewIfNeeded();
      const phone = await fit();

      check(
        phone.over <= 1 && phone.wide.length === 0,
        `on a 390 px screen nothing in the window is wider than the window (${phone.over} px over${phone.out.length ? '; ' + phone.out.join(', ') : ''}${phone.wide.length ? '; ' + phone.wide.join(', ') : ''})`
      );
      check(
        phone.small.length === 0,
        `every button and field is at least 24 px both ways${phone.small.length ? ' (' + phone.small.join(', ') + ')' : ''}`
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'colour-setup-390-references.png') });
      await page.setViewportSize({ width: 1366, height: 900 });
      await page.evaluate(() => DVTheme.set('dark'));
      await page.waitForTimeout(600);
      await page.locator('#cs-cal-live').scrollIntoViewIfNeeded();
      const middle = await page.evaluate(() => {
        const r = document.querySelector('#colour-setup .dialog-panel').getBoundingClientRect();
        return Math.abs((r.left + r.right) / 2 - window.innerWidth / 2);
      });

      check(
        middle <= 2,
        `the window sits in the middle of the screen (${middle.toFixed(1)} px off)`
      );
      const dark = await fit();

      check(
        dark.over <= 1 && dark.small.length === 0,
        `in the dark look the window fits the same way (${dark.over} px over${dark.out.length ? '; ' + dark.out.join(', ') : ''}${dark.small.length ? '; small: ' + dark.small.join(', ') : ''})`
      );
      const ink = await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 1;
        const ctx = canvas.getContext('2d', { willReadFrequently: true });

        const rgba = css => {
          ctx.clearRect(0, 0, 1, 1);
          ctx.fillStyle = css;
          ctx.fillRect(0, 0, 1, 1);
          const d = ctx.getImageData(0, 0, 1, 1).data;
          return [d[0], d[1], d[2], d[3] / 255];
        };

        const lum = c => {
          const f = v => {
            v /= 255;
            return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
          };

          return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
        };

        const probe = selector => {
          const el = document.querySelector(selector);
          const chain = [];

          for (let node = el; node; node = node.parentElement) chain.push(node);
          let base = [0, 0, 0];
          const body = rgba(getComputedStyle(document.body).backgroundColor);
          if (body[3] > 0) base = body.slice(0, 3);
          for (const node of chain.reverse()) {
            const c = rgba(getComputedStyle(node).backgroundColor);
            if (c[3] > 0) base = [0, 1, 2].map(i => c[i] * c[3] + base[i] * (1 - c[3]));
          }
          const text = rgba(getComputedStyle(el).color);
          const a = lum(text),
            b = lum(base);

          return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        };

        return Math.min(
          probe('#cs-next strong'),
          probe('#cs-cal-live .cs-line'),
          probe('#cs-cal-meter .cs-line')
        );
      });

      check(
        ink >= 4.5,
        `the pointer's words read against their background in the dark look (contrast ${ink.toFixed(1)}:1)`
      );
      if (shots)
        await page.screenshot({ path: path.join(shots, 'colour-setup-1366-references-dark.png') });
      await page.evaluate(() => DVTheme.set('light'));
      await page.waitForTimeout(400);
      await page.unroute('**/api/colorcheck/sensors*');
      wifiPico.spool('orange');
      await page.locator('#colour-setup-close').click();

      // Confirm Print: the file's colour, the printer's report and the sensor
      // side by side, and the record of a start that went ahead against the
      // sensor.
      wifiPico.spool('red');
      await sleep(6000); // a few new readings, so none of the orange ones is left
      let seen = null;

      for (let i = 0; i < 40 && !seen; i++) {
        await sleep(1000);
        const head = (await getJson('/api/colorcheck/sensors' + q)).sensors[0];
        if (
          head.status === 'reading' &&
          head.detected_hex &&
          head.reading.raw.f7 > 2 * head.reading.raw.f3
        )
          seen = head.detected_hex;
      }

      check(!!seen, `a red spool gives a measured colour (${seen})`);
      await post(
        '/api/files/upload?name=check_sensor.gcode',
        null,
        `; filament_colour = ${seen}\n; filament_type = PLA\nG28\nT0\nG1 X20 Y20 Z0.2 E1\nM104 S0\n`
      );

      const confirmText = async () => {
        await page.evaluate(async () => {
          location.hash = '#/files';
          await Workshop.loadFiles();
          await Workshop.openFile('check_sensor.gcode');
        });
        await page.locator('#fd-print').first().click();
        await page.locator('#confirm-body .gate-banner').waitFor({ timeout: 20000 });
        return page.locator('#confirm-body').innerText();
      };

      let gate = '';

      for (let attempt = 0; attempt < 3; attempt++) {
        // a reading may move by a unit of noise between the file and the check
        gate = await confirmText();
        if (
          /colour sensor sees [a-z][a-z -]* \(#[0-9a-f]{6}\), which matches the file's colour/i.test(
            gate
          )
        )
          break;

        await page.locator('#confirm-cancel').click();
        await sleep(3000);
      }

      if (process.env.CHECK_DEBUG) console.log('CONFIRM:', gate.replace(/\s+/g, ' ').slice(0, 900));
      if (process.env.CHECK_DEBUG) {
        const h = (await getJson('/api/colorcheck/sensors' + q)).sensors[0];
        console.log(
          'SENSOR1:',
          JSON.stringify({
            status: h.status,
            flags: h.reading && h.reading.quality_flags,
            hex: h.detected_hex,
            raw: h.reading && h.reading.raw,
            settings: h.reading && h.reading.settings
          })
        );
      }

      check(
        /colour sensor sees [a-z][a-z -]* \(#[0-9a-f]{6}\), which matches the file's colour/i.test(
          gate
        ),
        'Confirm Print says the sensor matches the file when the right spool is in'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-confirm-match.png') });
      await page.locator('#confirm-cancel').click();
      wifiPico.spool('blue');
      for (let i = 0; i < 40; i++) {
        await sleep(1000);
        const h = (await getJson('/api/colorcheck/sensors' + q)).sensors[0];
        if (h.detected_hex && h.detected_hex !== seen && h.reading.raw.f2 > h.reading.raw.f7) break;
      }

      for (let attempt = 0; attempt < 3; attempt++) {
        // a reading may be flagged for a moment between the spool and the check
        gate = await confirmText();
        if (
          /colour sensor sees [a-z][a-z -]* \(#[0-9a-f]{6}\)(, but the file asks for [a-z][a-z -]* \(#[0-9a-f]{6}\)|\. Look at the spool)/i.test(
            gate
          ) &&
          /look at the spool/i.test(gate)
        )
          break;

        await page.locator('#confirm-cancel').click();
        await sleep(3000);
      }

      if (process.env.CHECK_DEBUG)
        console.log('CONFIRM2:', gate.replace(/\s+/g, ' ').slice(0, 900));
      if (process.env.CHECK_DEBUG) {
        const h = (await getJson('/api/colorcheck/sensors' + q)).sensors[0];
        console.log(
          'SENSOR2:',
          JSON.stringify({
            status: h.status,
            flags: h.reading && h.reading.quality_flags,
            hex: h.detected_hex,
            raw: h.reading && h.reading.raw,
            settings: h.reading && h.reading.settings
          })
        );
      }

      check(
        /colour sensor sees [a-z][a-z -]* \(#[0-9a-f]{6}\)(, but the file asks for [a-z][a-z -]* \(#[0-9a-f]{6}\)|\. Look at the spool)/i.test(
          gate
        ) && /look at the spool/i.test(gate),
        'Confirm Print asks for a look at the spool, as advice, when a blue spool is in for a red file'
      );
      if (shots) await page.screenshot({ path: path.join(shots, 'colour-confirm-mismatch.png') });
      await page.locator('#confirm-go').click();
      let records = [];

      for (let i = 0; i < 30 && !records.length; i++) {
        await sleep(1000);
        records = (await getJson('/api/colorcheck/overrides' + q)).overrides || [];
      }
      check(
        records.length >= 1 && /check_sensor/.test(JSON.stringify(records[0])),
        'a start that goes ahead against the sensor is recorded'
      );
      await page.evaluate(() => {
        const d = document.getElementById('confirm-dialog');
        if (d && d.open) d.close();
      });
      await openCard();
      await page
        .waitForFunction(() => /Head T0/i.test(document.getElementById('colors').innerText), null, {
          timeout: 30000
        })
        .catch(() => {});
      check(
        /Head T0/i.test(await page.locator('#colors').innerText()),
        'the card shows the head with the sensor'
      );

      // What the checker sees beside the printer's report, and the button that
      // fills the spool form.
      // the checker's tile in the comparison: its name and its code
      const checkerTile = () =>
        [...document.querySelectorAll('#colors .cl-tile')].find(t =>
          /checker sees/i.test((t.querySelector('.cl-who') || {}).textContent || '')
        );

      await page
        .waitForFunction(`(${checkerTile})()?.querySelector('code')`, null, { timeout: 30000 })
        .catch(() => {});
      const { looks, shownHex } = await page.evaluate(
        `(() => { const t = (${checkerTile})(); return { looks: t ? t.querySelector('strong').textContent.trim() : '', shownHex: t && t.querySelector('code') ? t.querySelector('code').textContent.trim() : '' }; })()`
      );

      check(
        /^[a-z][a-z -]*$/i.test(looks) && /^#[0-9a-f]{6}$/.test(shownHex),
        `the card says in words what the sensor sees, with its hex (${looks}, ${shownHex})`
      );
      check(
        /The printer reports/.test(await page.locator('#colors .crow').first().innerText()),
        'the card says what the printer reports for that head'
      );
      if (
        await page
          .locator('#spool-form')
          .evaluate(el => !!el.offsetParent)
          .catch(() => false)
      ) {
        // The card redraws with every sensor reading, so read what it shows
        // and press its button in one step.
        const pressed = await page.evaluate(`(() => {
          const button = document.querySelector('#colors [data-use-colour]');
          const tile = (${checkerTile})();
          const words = tile ? tile.querySelector('strong').textContent.trim() : '';
          button.click();
          return { asked: button.dataset.useColour, words, hex: document.getElementById('spool-color-hex').value, name: document.getElementById('spool-color-name').value };
        })()`);
        check(
          !!pressed.words &&
            pressed.hex === pressed.asked &&
            pressed.name.toLowerCase() === pressed.words.toLowerCase(),
          `Use this colour for a new spool fills the spool form (${pressed.hex}, ${pressed.name})`
        );
        check(
          ((await getJson('/api/filament' + q).catch(() => ({}))).spools || []).length === 0,
          'that press added no spool: the person still presses Add spool'
        );
      }

      // The Printer screen's spool card gets a Colour checker line from the
      // same server answer.
      const cardFacts = await page.evaluate(async () => {
        // the stand-in's reading is flagged now and then on a busy computer:
        // wait for one the checker can read
        let colour = await getJSON(api('/api/colorcheck'));
        for (
          let i = 0;
          i < 40 && !(colour.sensors || []).some(s => s.status === 'reading' && s.detected_hex);
          i++
        ) {
          await new Promise(r => setTimeout(r, 500));
          colour = await getJSON(api('/api/colorcheck'));
        }

        const v = TwinTouch.view('spool:T0', lastPrinterState, { job: null, unit: 'C', colour });
        const out = v ? Object.fromEntries(v.facts) : null;

        if (out && !out['Colour checker'])
          out['_why'] = JSON.stringify(
            (colour.sensors || []).map(s => ({
              t: s.toolhead,
              st: s.status,
              hex: s.detected_hex,
              age: s.age_s
            }))
          );

        return out;
      });

      check(
        !!cardFacts && /^Looks [a-z ]+ \(#[0-9a-f]{6}\)/.test(cardFacts['Colour checker'] || ''),
        `the spool card has a Colour checker line (${cardFacts && (cardFacts['Colour checker'] || cardFacts._why)})`
      );
      if (shots) {
        await page.evaluate(() => Sections.reveal(document.getElementById('colors')));
        await page.waitForTimeout(400);
        await page
          .locator('#colors')
          .screenshot({ path: path.join(shots, 'colour-card-reading.png') });
      }

      if (shots) {
        await page.setViewportSize({ width: 390, height: 844 });
        await page.locator('#colour-setup-open').click();
        await page.locator('#colour-setup[open]').waitFor();
        await page.waitForTimeout(600);
        await page.screenshot({ path: path.join(shots, 'colour-setup-390.png') });
        await page.locator('#colour-setup-close').click();
        await page.setViewportSize({ width: 1366, height: 900 });
      }

      wifiPico.child.kill();
    }

    if (!only || only === 'usb') {
      /* The USB route: a second Pico, no Wi-Fi, reached through the fake port. */
      await post('/api/colorcheck/sensors' + q, { version: 1, simulated: false, bindings: [] });
      usbPico = startPico(
        { DV1_SIM_UID: '00000000000000aa', DV1_PRINTER: id, CIRCUITPY_WIFI_SSID: '' },
        line => {
          page.evaluate(t => window.__serialPush(t), line + '\n').catch(() => {});
        }
      );
      children.push(usbPico.child);
      usbPico.spool('white');
      await openCard();
      await page.locator('#colour-setup-open').click();
      await page.locator('#colour-setup[open]').waitFor();
      await page.locator('.cs-way summary', { hasText: 'USB cable' }).click();
      await page.locator('#cs-usb-connect').click();
      await page.waitForFunction(
        () =>
          ColourBridge.state.hello &&
          ColourBridge.state.hello.device_id === 'pico-00000000000000aa',
        null,
        { timeout: 20000 }
      );
      check(true, 'the page connects to the Pico over USB and it says hello');
      check(
        /No Wi-Fi saved on it/.test(await page.locator('#cs-usb-live').innerText()),
        'the window says the Pico has no Wi-Fi saved'
      );
      await page.locator('#cs-find-live [data-cs-assign]').waitFor({ timeout: 30000 });
      check(
        /USB cable/.test(await page.locator('#cs-find-live').innerText()),
        'a USB Pico is listed as found, with how it connects'
      );
      await page.locator('#cs-find-live [data-cs-assign]').click();
      await page.locator('#cs-find-live [data-cs-pick]').waitFor({ timeout: 20000 });

      // Six readings at once, as a busy computer hands them over, with replies
      // that come back slowly at first. Sent side by side, the app refuses the
      // ones that overtake each other.
      const before = refused.length;
      let wait = 500;
      await page.route('**/api/colorcheck/readings*', async route => {
        const pause = wait;
        wait = Math.max(0, wait - 100);
        await new Promise(r => setTimeout(r, pause));
        await route.continue();
      });
      await page.evaluate(async () => {
        await ColourBridge.refreshAssignments();
        const line = `DV1 ${JSON.stringify(ColourBridge.state.lastReading)}\n`;
        window.__serialPush(line.repeat(6));
      });
      await page.waitForTimeout(2500);
      await page.unroute('**/api/colorcheck/readings*');
      check(refused.length === before, 'readings that arrive all at once are not refused');

      /* Send the Wi-Fi details down the cable: the Pico keeps them and joins. */
      await page.fill('#cs-ssid', 'HomeNet');
      await page.fill('#cs-pass', 'correct-horse');
      await page.fill('#cs-address-typed', '127.0.0.1:' + server.port);
      await page.waitForFunction(() => !document.getElementById('cs-send').disabled, null, {
        timeout: 5000
      });
      await page.locator('#cs-send').click();
      await page.waitForFunction(
        () => /Works:/.test(document.getElementById('cs-usb-result').innerText),
        null,
        { timeout: 60000 }
      );
      check(
        !/correct-horse/.test(await page.locator('#cs-usb-result').innerText()),
        'sending Wi-Fi details over USB reports the result and never repeats the password'
      );
      await page.waitForFunction(
        () => /Wi-Fi saved: HomeNet/.test(document.getElementById('cs-usb-live').innerText),
        null,
        { timeout: 15000 }
      );
      check(true, 'the Pico reports the Wi-Fi it saved (name only) and joined it');

      /* A command over the cable is answered at once. */
      await page.locator('[data-cs-gain="auto"]').click();
      await page.waitForFunction(
        () =>
          /keeps the brightest channel/i.test(document.getElementById('cs-gain-live').innerText),
        null,
        { timeout: 40000 }
      );
      check(true, 'Find the right brightness over USB is answered by the Pico');
      const view = await getJson('/api/colorcheck/sensors' + q);

      check(
        view.sensors.length === 1 && view.sensors[0].reading.captured_at > 1.7e9,
        "USB readings are stamped on the app's clock in whole seconds"
      );
      check(
        Number.isInteger(view.sensors[0].reading.captured_at),
        'the capture time is a whole number of seconds'
      );
      usbPico.child.kill();
    }

    const ours = refused.filter(r => /colorcheck/.test(r));

    check(
      ours.length === 0,
      'the page was never refused on a colour checker route' +
        (ours.length ? ': ' + ours.join(', ') : '')
    );
    check(
      errors.length === 0,
      'no script or console errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await browser.close();
    children.forEach(c => {
      try {
        c.kill();
      } catch (e) {
        /* gone */
      }
    });
  }

  console.log(
    failures.length ? `\n${failures.length} check(s) failed` : '\nAll colour setup checks passed'
  );
  process.exit(failures.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

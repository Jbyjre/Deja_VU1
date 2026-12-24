#!/usr/bin/env node
/*
 * In a real browser: the Printer screen's safe controls.
 *
 * Runs on demo data (the practice printers), so nothing here reaches a printer. It checks:
 *   - the bed suggestion on the idle practice printer (two spools, PLA and PETG, loaded through the app's own route first): the number, the
 *     range it comes from, the source link over https, and that nothing is sent to the printer until Set bed is pressed;
 *   - the plate choice: another plate gives no suggestion, and the choice comes back after a redraw;
 *   - the lock line in the Move card on a printing printer (which controls wait, which still work) and on a paused one (extruding is open);
 *   - the printer's own buttons and Motors off being off while a print runs and on again when the printer is idle;
 *   - that nothing runs outside its card on a phone and every control is at least 24 px.
 * Light, dark and a phone.
 *
 *   node tools/safe-controls-check.js [--shots <folder>]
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

const post = (port, route, body) =>
  new Promise(resolve => {
    const data = JSON.stringify(body);
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
      },
      r => {
        let text = '';
        r.on('data', c => {
          text += c;
        });
        r.on('end', () => resolve({ status: r.statusCode, text }));
      }
    );

    req.on('error', e => resolve({ status: 0, text: String(e) }));
    req.end(data);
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-safe-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: {
      ...process.env,
      PORT: String(port),
      DEJAVU_DATA_DIR: data,
      DEJAVU_NO_BROWSER: '1',
      DEJAVU_DEMO_TROUBLE: '1'
    }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  const base = `http://localhost:${port}`;

  // The idle practice printer holds a PLA and a PETG spool: Snapmaker's rows overlap at 60 to 65, so the suggestion is 63.
  for (const [head, colour, material] of [
    ['T0', '#e03a3e', 'PLA'],
    ['T1', '#2c6fd6', 'PETG']
  ]) {
    const r = await post(port, '/api/printer/control/filament?demo=1&printer=u1-garage', {
      toolhead: head,
      color_hex: colour,
      material
    });
    check(r.status === 200, `setup: ${head} holds ${material} on the idle practice printer`);
  }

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
        } catch (e) {
          /* no storage */
        }
      }, theme);
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST')
          posts.push({
            url: r
              .url()
              .replace(/^.*\/api\//, '')
              .replace(/\?.*$/, ''),
            body: r.postData() || ''
          });
      });

      const sent = name => posts.filter(p => p.url === name);

      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const text = sel => page.$eval(sel, n => n.textContent.replace(/\s+/g, ' ').trim());
      const open = name => page.locator(`#cp-dock [data-open="${name}"]`);

      const openSheet = async name => {
        await open(name).waitFor({ state: 'visible', timeout: 30000 });
        await waitFor(async () => !(await open(name).isDisabled()), 20000);
        await open(name).click();
      };

      // ---- the idle printer: a suggestion, a source and nothing sent until a press ----
      await openSheet('temps');
      const bed = page.locator('#pp-safe-bed');

      await bed.locator('.psb-title').waitFor({ state: 'visible', timeout: 25000 });
      const title = await text('#pp-safe-bed .psb-title');
      const why = await text('#pp-safe-bed .psb-why');

      check(
        /^Suggested bed: 63°C$/.test(title),
        `${label}: the suggestion is the middle of the overlap of the two spools (${title})`
      );
      check(
        /PLA, PETG/.test(why) && /textured PEI plate/.test(why) && /60°C to 65°C/.test(why),
        `${label}: the words name both materials, the plate and the range they come from`
      );
      const href = await bed
        .locator('.psb-source a')
        .first()
        .getAttribute('href')
        .catch(() => null);

      check(
        !!href && /^https:\/\/wiki\.snapmaker\.com\//.test(href),
        `${label}: the source link goes to Snapmaker's page over https`
      );
      const rel = await bed
        .locator('.psb-source a')
        .first()
        .getAttribute('rel')
        .catch(() => '');

      check(/noopener/.test(rel || ''), `${label}: the source link opens with noopener`);
      check(
        /Deja Vu1 stops the heads at 300°C and the bed at 120°C\. This printer did not give its own limits\./.test(
          await text('#pp-safe-bed .psb-source')
        ),
        `${label}: the limits held to are said in words, and that this printer gave none`
      );
      const setButton = bed.locator('[data-safe-bed]');

      check(
        (await setButton.count()) === 1 && /Set bed to 63°C/.test(await setButton.textContent()),
        `${label}: one button sets the bed to the suggestion`
      );
      await sleep(600);
      check(
        sent('printer/control/bed-temperature').length === 0,
        `${label}: nothing was sent to the printer by showing the suggestion`
      );

      // The plate: another plate has no row in the table, so there is no number.
      const plate = bed.locator('#pp-safe-plate');

      check(
        (await plate.count()) === 1 && (await plate.inputValue()) === 'textured_pei',
        `${label}: the plate starts as the textured PEI plate`
      );
      await plate.selectOption('other');
      await waitFor(
        async () => /No bed suggestion for this plate/.test(await text('#pp-safe-bed .psb-title')),
        10000
      );
      check(
        /No bed suggestion for this plate/.test(await text('#pp-safe-bed .psb-title')) &&
          (await bed.locator('[data-safe-bed]').count()) === 0,
        `${label}: another plate gives no number and no button`
      );
      check(
        sent('printer/safety/plate').length === 1 &&
          /other/.test(sent('printer/safety/plate')[0].body),
        `${label}: the choice was saved by the server`
      );
      check(
        (await page.evaluate(() => document.activeElement && document.activeElement.id)) ===
          'pp-safe-plate',
        `${label}: the keyboard focus stays on the plate list after it redraws`
      );
      await bed.locator('#pp-safe-plate').selectOption('textured_pei');
      await waitFor(
        async () => /Suggested bed: 63/.test(await text('#pp-safe-bed .psb-title')),
        10000
      );
      check(
        /Suggested bed: 63/.test(await text('#pp-safe-bed .psb-title')),
        `${label}: choosing the textured plate again brings the suggestion back`
      );

      // Fit.
      const fit = await page.evaluate(() => {
        const host = document.getElementById('pp-safe-bed');
        const h = host.getBoundingClientRect();
        const wide = [...host.querySelectorAll('*')]
          .filter(n => {
            const r = n.getBoundingClientRect();
            return r.width > 0 && (r.right > h.right + 1 || r.left < h.left - 1);
          })
          .map(n => n.className || n.tagName);
        const small = [...host.querySelectorAll('button, select, input')]
          .filter(n => {
            const r = n.getBoundingClientRect();
            return r.width > 0 && r.height < 24;
          })
          .map(n => n.id || n.className || n.tagName);

        return { wide, small, page: document.documentElement.scrollWidth <= window.innerWidth + 1 };
      });

      check(
        fit.wide.length === 0,
        `${label}: nothing runs outside the card (${fit.wide.slice(0, 3).join(', ')})`
      );
      check(
        fit.small.length === 0,
        `${label}: every control is at least 24 px high (${fit.small.slice(0, 3).join(', ')})`
      );
      check(fit.page, `${label}: the page does not scroll sideways`);
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, `bed-${label.replace(/ /g, '-')}.png`) });

      // The press is the only thing that sends.
      await setButton.click();
      await waitFor(async () => sent('printer/control/bed-temperature').length === 1, 8000);
      const sentBed = sent('printer/control/bed-temperature');

      check(
        sentBed.length === 1 && JSON.parse(sentBed[0].body).target === 63,
        `${label}: pressing Set bed sends exactly the suggested 63`
      );

      // ---- the idle printer's own buttons are on ----
      await page.keyboard.press('Escape');
      await sleep(300);
      await openSheet('macros');
      const motorsOff = page.locator('#pp-macros-body [data-act="motors-off"]');

      await motorsOff.waitFor({ state: 'visible', timeout: 15000 });
      check(
        !(await motorsOff.isDisabled()),
        `${label}: Motors off is on while the printer is idle`
      );
      await page.keyboard.press('Escape');
      await sleep(300);

      // ---- a printing printer: the lock line and the printer's own buttons ----
      await page.evaluate(() => Workshop.selectPrinter('u1-workshop'));
      const lock = '#pp-safe-lock';

      await waitFor(async () => /Locked while the print runs/.test(await text(lock)), 15000);
      const printing = await text(lock);

      check(
        /^Locked while the print runs or is paused:/.test(printing),
        `${label}: a running print says which controls are locked`
      );
      check(
        /homing/.test(printing) &&
          /moving the head/.test(printing) &&
          /extruding/.test(printing) &&
          /the printer's own buttons/.test(printing),
        `${label}: homing, moving, extruding and the printer's own buttons are named`
      );
      check(
        /Heating, fans, speed, flow, pressure advance and the nozzle height nudge still work/.test(
          printing
        ),
        `${label}: it also says what still works`
      );
      check(await page.locator(lock).evaluate(n => !n.hidden), `${label}: the lock line shows`);
      check(
        await page.locator('#pp-safe-bed').evaluate(n => n.hidden),
        `${label}: no bed suggestion while a print runs`
      );
      await openSheet('macros');
      await page
        .locator('#pp-macros-body [data-act="motors-off"]')
        .waitFor({ state: 'visible', timeout: 15000 });
      check(
        await page.locator('#pp-macros-body [data-act="motors-off"]').isDisabled(),
        `${label}: Motors off waits while a print runs`
      );
      const macros = page.locator('#pp-macros-body .mc-macro');
      const total = await macros.count();
      const disabled = await macros.evaluateAll(list => list.filter(b => b.disabled).length);

      check(
        disabled === total,
        `${label}: every one of the printer's own buttons waits while a print runs (${disabled} of ${total})`
      );
      check(
        /wait until the print ends/.test(await text('#pp-macros-body')),
        `${label}: the buttons sheet says why`
      );
      check(
        !(await page
          .locator('#pp-macros-body')
          .evaluate(n => /while the printer is printing\?/.test(n.textContent))),
        `${label}: no "run it anyway" question is left`
      );
      await page.keyboard.press('Escape');
      await sleep(300);

      // ---- a paused printer: extruding is open (the printer is waiting for a filament change) ----
      await page.evaluate(() => Workshop.selectPrinter('u1-studio'));
      await waitFor(async () => {
        const t = await text(lock);
        return (
          /Locked while the print runs or is paused/.test(t) &&
          !/extruding/.test(t) &&
          /moving the head/.test(t)
        );
      }, 30000);
      const paused = await text(lock);

      check(
        /Locked while the print runs or is paused/.test(paused) &&
          !/extruding/.test(paused) &&
          /moving the head/.test(paused),
        `${label}: a paused print keeps extruding open and moving shut`
      );

      // ---- back to idle: the line goes ----
      await page.evaluate(() => Workshop.selectPrinter('u1-garage'));
      await waitFor(async () => !/Locked while/.test(await text(lock)), 15000);
      check(
        !/Locked while/.test(await text(lock)),
        `${label}: an idle printer shows no print lock`
      );
      check(
        sent('printer/control/bed-temperature').length === 1,
        `${label}: no other bed command was sent during the whole walk`
      );
      check(
        !posts.some(p => /control\/(home|jog|move|extrude|gcode|macro)/.test(p.url)),
        `${label}: no motion command was sent either`
      );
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
  console.log('\nAll safe controls checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

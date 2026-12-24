#!/usr/bin/env node
/*
 * In a real browser: the Calibrate sheet (heater tuning, vibration compensation, head offsets, flow and pressure advance).
 *
 * Runs on demo data (simulated printers), so nothing here reaches a printer. It opens the Calibrate sheet on the idle practice printer and
 * checks: five heaters with their own readings, a heater tuning run from start to a kept record (its steps, the controls held while it runs,
 * the numbers kept with their date), a vibration compensation run that stays off until "The plate is clear" is ticked and ends with each axis
 * in words, reading the shaper in use, the head offsets read back and a copy kept (the same figures twice are one copy, forgetting asks twice),
 * pressure advance read per head, the way into the Slicer's calibration prints, the guide link opening safely and naming its source, buttons big
 * enough and named by their words, nothing wider than the screen. On the printing practice printer every run is held with the reason in words.
 * Light, dark and a phone.
 *
 *   node tools/calibrate-check.js [--shots <folder>]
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-calibrate-'));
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
    // [width, label, theme, phone, printer, what to do]. u1-garage is the idle practice printer; u1-workshop is printing. What is recorded is kept per
    // printer and the server keeps it between looks, so the first look makes the records and the others read them.
    const looks = [
      [1366, 'desktop', 'light', false, 'u1-garage', 'full'],
      [1366, 'dark desktop', 'dark', false, 'u1-garage', 'kept'],
      [390, 'phone', 'light', true, 'u1-garage', 'kept'],
      [390, 'phone printing', 'light', true, 'u1-workshop', 'held']
    ];
    for (const [width, label, theme, phone, printer, mode] of looks) {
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
      await page.addInitScript(
        ([t, p]) => {
          try {
            localStorage.setItem('dejavu1.setup-seen', '1');
            localStorage.setItem('dejavu1.pref.theme', t);
            localStorage.setItem('dejavu1.printer', p);
          } catch (e) {
            /* no storage */
          }
        },
        [theme, printer]
      );
      const posts = [];

      page.on('request', r => {
        if (
          r.method() === 'POST' &&
          /\/api\/printer\/(calibrate|control\/(pid-tune|shaper))/.test(r.url())
        )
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
      const open = page.locator('#cp-dock [data-open="calibrate"]');

      await open.waitFor({ state: 'visible', timeout: 30000 });
      await waitFor(async () => !(await open.isDisabled()), 20000);
      await sleep(1500);
      await open.click();
      const body = page.locator('#pp-calibrate-body');

      await body
        .locator('#ccal-heat .ccal-row')
        .first()
        .waitFor({ state: 'visible', timeout: 20000 });
      const text = sel => page.$eval(sel, n => n.textContent.replace(/\s+/g, ' ').trim());

      // 1. What the printer reports: five heaters, each with its own reading.
      check(
        (await page.locator('#ccal-heat .ccal-row').count()) === 5,
        `${label}: four heads and the bed are listed`
      );
      check(
        /Head 0/.test(await text('#ccal-heat')) && /Bed/.test(await text('#ccal-heat')),
        `${label}: the heaters are named Head 0 and Bed`
      );
      check(
        /°[CF] now/.test(await text('#ccal-heat .ccal-row')),
        `${label}: a heater shows its own temperature`
      );
      check(
        (await page.locator('#ccal-offsets tbody tr').count()) === 4,
        `${label}: the offsets table has a row for each head`
      );
      const cells = await page.$$eval('#ccal-offsets tbody tr:first-child td', tds =>
        tds.slice(0, 3).map(t => t.textContent.trim())
      );

      check(
        cells.length === 3 && cells.every(c => /^-?\d+\.\d{3}$/.test(c)),
        `${label}: each offset is three numbers in millimetres (${JSON.stringify(cells)})`
      );
      check(
        (await page.locator('#ccal-flow tbody tr').count()) === 4,
        `${label}: pressure advance is read for each head`
      );
      check(
        /Demo values, made up/.test(await text('#ccal-source')),
        `${label}: demo figures are labelled`
      );

      // 2. Buttons: named by their words, big enough.
      const small = await page.$$eval(
        '#pp-calibrate-body button, #pp-calibrate-body input, #pp-calibrate-body select, #pp-calibrate-body summary, #pp-calibrate-body a',
        els =>
          els
            .filter(e => {
              const r = e.getBoundingClientRect();
              return r.width && (r.height < 24 || r.width < 24);
            })
            .map(e => e.outerHTML.slice(0, 60))
      );

      check(small.length === 0, `${label}: every control is at least 24 px (${small.join(' | ')})`);

      if (mode === 'held') {
        // A printing printer: every run is held, with the reason in words, and the readings still show.
        check(
          await page.locator('[data-ccal="pid-start"]').isDisabled(),
          `${label}: tuning a heater is held while it prints`
        );
        check(
          /printing or paused/.test(await text('#ccal-heat')),
          `${label}: the heater block says why`
        );
        await page.locator('#ccal-clear').check();
        check(
          await page.locator('[data-ccal="shaper-start"]').isDisabled(),
          `${label}: the vibration run stays held with the plate ticked clear`
        );
        check(
          await page.locator('[data-ccal="shaper-read"]').isDisabled(),
          `${label}: reading the shaper waits for the print too`
        );
        check(
          /printing or paused/.test(await text('#ccal-shaper')),
          `${label}: the vibration block says why`
        );
        check(!posts.length, `${label}: nothing was sent to the printer (${posts.join(', ')})`);
        const over = await page.evaluate(() => {
          const sheet = document.querySelector('#pp-calibrate');
          return sheet ? sheet.scrollWidth - sheet.clientWidth : -1;
        });

        check(over <= 1, `${label}: the card is not wider than its sheet (${over} px over)`);
        if (shotsAt)
          await page.screenshot({
            path: path.join(shotsAt, `calibrate-${label.replace(/ /g, '-')}.png`)
          });
        await context.close();
        continue;
      }

      if (mode === 'full') {
        // 3. Nothing tuned yet: said once, never a made-up date.
        check(
          (await text('#ccal-heat')).split('Not tuned from here yet').length === 6,
          `${label}: every heater says it was not tuned from here yet`
        );
        check(
          /The printer keeps the result itself\./.test(await text('#ccal-heat .ccal-row')),
          `${label}: it says whether the printer keeps the result by itself`
        );
        check(
          /It runs to the end: only Halt stops it\./.test(await text('#ccal-heat')),
          `${label}: the heater block says only Halt stops a run`
        );

        // 4. A heater tuning, start to a kept record.
        await page.selectOption('#ccal-heater', 'extruder');
        await page.fill('#ccal-target', '200');
        await page.locator('[data-ccal="pid-start"]').click();
        check(
          await waitFor(async () => /Tuning Head 0 at 200/.test(await text('#ccal-run')), 5000),
          `${label}: the run names the heater and the target`
        );
        check(
          await waitFor(
            async () => (await page.locator('#ccal-run .ccal-step').count()) === 4,
            5000
          ),
          `${label}: the run shows its four steps`
        );
        check(
          (await page.locator('[data-ccal="pid-start"]').isDisabled()) &&
            /A calibration is running\./.test(await text('#ccal-heat')),
          `${label}: a second run cannot start while one goes`
        );
        check(
          await page.locator('[data-ccal="shaper-start"]').isDisabled(),
          `${label}: the vibration run waits for the heater run`
        );
        check(
          /Halt on this screen is the only thing that stops it/.test(await text('#ccal-run')),
          `${label}: it says only Halt stops a run in progress`
        );
        check(
          await waitFor(
            async () =>
              /Last run/.test(await text('#ccal-run')) &&
              /Tuning Head 0 at 200°C: done/.test(await text('#ccal-run')),
            30000
          ),
          `${label}: the run ends done`
        );
        check(
          await waitFor(
            async () =>
              /Last tuned .* at 200°C: Kp \d+\.\d{3}, Ki \d+\.\d{3}, Kd \d+\.\d{3}/.test(
                await text('#ccal-heat .ccal-row')
              ),
            8000
          ),
          `${label}: the numbers are kept against the head with their date`
        );
        check(
          !(await page.locator('[data-ccal="pid-start"]').isDisabled()),
          `${label}: the next run can start once it ended`
        );
        check(
          posts.includes('printer/control/pid-tune'),
          `${label}: the press went to the heater tuning route (${posts.join(', ')})`
        );

        // 5. Vibration compensation stays off until the plate is ticked clear.
        check(
          await page.locator('[data-ccal="shaper-start"]').isDisabled(),
          `${label}: the vibration run is off until "The plate is clear" is ticked`
        );
        await page.locator('#ccal-clear').check();
        check(
          !(await page.locator('[data-ccal="shaper-start"]').isDisabled()),
          `${label}: ticking it turns the run on`
        );
        await page.locator('[data-ccal="shaper-start"]').click();
        check(
          await waitFor(async () => /Vibration compensation/.test(await text('#ccal-run')), 5000),
          `${label}: the vibration run shows its own steps`
        );
        check(
          await waitFor(
            async () => (await page.locator('#ccal-shaper .ccal-axis').count()) === 2,
            30000
          ),
          `${label}: both axes end up in words`
        );
        const axes = await text('#ccal-shaper .ccal-axes');

        check(
          /X .* at \d+\.\d Hz/.test(axes) && /Y .* at \d+\.\d Hz/.test(axes),
          `${label}: each axis has its shaper and frequency (${axes.slice(0, 80)})`
        );
        check(
          /Calibrated .*\./.test(await text('#ccal-shaper')),
          `${label}: the result says it was calibrated and when`
        );
        check(
          !(await page.locator('#ccal-clear').isChecked()),
          `${label}: the plate box is cleared again after a run`
        );

        // 6. Reading the shaper in use.
        await page.locator('[data-ccal="shaper-read"]').click();
        check(
          await waitFor(
            async () =>
              /Read from the printer|confirmed/.test(
                await page.evaluate(() => document.body.innerText)
              ),
            8000
          ),
          `${label}: reading the shaper says what it did`
        );

        // 7. Head offsets: a copy, the same figures twice, forgetting asks twice.
        await page.locator('[data-ccal="keep-offsets"]').click();
        check(
          await waitFor(async () => /1 kept/.test(await text('#ccal-offsets')), 8000),
          `${label}: a copy of the offsets is kept`
        );
        check(
          /The first copy\./.test(await text('#ccal-offsets')),
          `${label}: the first copy says it is the first`
        );
        await page.locator('[data-ccal="keep-offsets"]').click();
        await sleep(900);
        check(
          /1 kept/.test(await text('#ccal-offsets')),
          `${label}: the same figures twice are still one copy`
        );
        check(
          /no change|—/.test(await text('#ccal-offsets tbody tr:first-child td:last-child')),
          `${label}: the table says nothing moved since the copy`
        );
        await page.locator('#ccal-offsets [data-ccal="forget"]').click();
        check(
          /Forget this copy\?/.test(await text('#ccal-offsets')),
          `${label}: forgetting asks first`
        );
        await page.locator('#ccal-offsets [data-ccal="forget-no"]').click();
        check(/1 kept/.test(await text('#ccal-offsets')), `${label}: No keeps the copy`);
        await page.locator('#ccal-offsets [data-ccal="forget"]').click();
        await page.locator('#ccal-offsets [data-ccal="forget-yes"]').click();
        check(
          await waitFor(async () => /0 kept/.test(await text('#ccal-offsets')), 8000),
          `${label}: Yes, forget it removes the record only`
        );
        await page.locator('[data-ccal="keep-offsets"]').click();
        check(
          await waitFor(async () => /1 kept/.test(await text('#ccal-offsets')), 8000),
          `${label}: a copy is kept again for the next looks`
        );

        // 8. The record is on the server, not just on the page.
        const rec = await page.evaluate(
          async p => (await fetch(`/api/printer/calibrate?demo=1&printer=${p}`)).json(),
          printer
        );

        check(
          rec.records.pid.length === 1 &&
            rec.records.shaper.length >= 1 &&
            rec.records.offsets.length === 1,
          `${label}: the server holds one tuning, a vibration record and one offsets copy`
        );
        check(
          rec.records.pid[0].values &&
            rec.records.pid[0].values.kp > 0 &&
            rec.records.pid[0].demo === true,
          `${label}: the tuning record carries the numbers and says it is demo`
        );
      }

      if (mode === 'kept') {
        check(
          /Last tuned .* at 200°C: Kp/.test(await text('#ccal-heat .ccal-row')),
          `${label}: the kept tuning is still there`
        );
        check(
          (await page.locator('#ccal-shaper .ccal-axis').count()) === 2,
          `${label}: the kept vibration result is still there`
        );
        check(
          /1 kept/.test(await text('#ccal-offsets')),
          `${label}: the kept offsets copy is still there`
        );
      }

      // 9. The guide, its source, and the way into the Slicer.
      const links = await page.$$eval('#pp-calibrate-body a', as =>
        as.map(a => [a.getAttribute('href'), a.getAttribute('rel'), a.getAttribute('target')])
      );

      check(
        links.length === 1 &&
          links.every(
            ([h, rel, t]) =>
              /^https:\/\/forum\.snapmaker\.com\//.test(h) &&
              /noopener/.test(rel) &&
              /noreferrer/.test(rel) &&
              t === '_blank'
          ),
        `${label}: the guide link is https, Snapmaker's forum, and opens safely`
      );
      await page.locator('#ccal-offsets .ccal-guide summary').click();
      check(
        /hot end has been replaced/.test(await text('#ccal-offsets .ccal-guide')),
        `${label}: it quotes when Snapmaker says to run the offset calibration`
      );
      check(
        /Settings, Maintenance, Device Calibration/.test(await text('#ccal-shaper')),
        `${label}: it says where on the touchscreen the vibration compensation starts`
      );
      check(
        /Dynamic Flow Calibration/.test(await text('#ccal-flow')),
        `${label}: it names the printer's own flow calibration`
      );

      // 10. Nothing wider than the screen, and a picture.
      const over = await page.evaluate(() => {
        const sheet = document.querySelector('#pp-calibrate');
        return sheet ? sheet.scrollWidth - sheet.clientWidth : -1;
      });

      check(over <= 1, `${label}: the card is not wider than its sheet (${over} px over)`);
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `calibrate-${label.replace(/ /g, '-')}.png`)
        });
      if (shotsAt) {
        await page.evaluate(() =>
          document
            .querySelector('#ccal-run:not([hidden]), #ccal-heat')
            .scrollIntoView({ block: 'start' })
        );
        await sleep(300);
        await page.screenshot({
          path: path.join(shotsAt, `calibrate-${label.replace(/ /g, '-')}-top.png`)
        });
      }

      if (mode === 'full') {
        await page.locator('[data-ccal="slicer"]').click();
        check(
          await waitFor(
            async () => /#\/slice/.test(await page.evaluate(() => location.hash)),
            5000
          ),
          `${label}: the button opens the Slicer`
        );
      }

      await context.close();
    }

    check(errors.length === 0, 'no script errors on any screen');
    if (errors.length) console.log(errors.join('\n'));
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} calibrate check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll calibrate checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

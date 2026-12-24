#!/usr/bin/env node
/*
 * What happens around a print that stopped, in a real browser: the black box, Print only the rest, sounds and radio, and the card for your own AI app.
 *
 * Runs on demo data (a simulated printer) and answers for the radio directory itself, so nothing here reaches a printer or the internet. It makes an
 * example recording, opens it and moves through it with the arrow keys; cuts a stopped print by
 * height and by layer and saves the rest; switches sounds on and checks one stop is said once and quiet hours are kept; searches, keeps and removes a
 * station; and switches the AI card. Light, dark and a phone, and nothing may overflow sideways.
 *
 *   node tools/print-care-check.js [--shots <folder>]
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

async function waitFor(fn, ms = 60000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

async function look(browser, base, errors, [width, label, theme, phone]) {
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
      localStorage.setItem('dejavu1.printer', 'u1-workshop');
    } catch (e) {
      /* no storage */
    }
  }, theme);
  const stations = [
    {
      name: 'Night <b>Jazz</b>',
      url: 'https://radio.example/jazz',
      country: 'Norway',
      codec: 'MP3',
      kbps: 128,
      tags: ['jazz']
    },
    {
      name: 'Second',
      url: 'https://radio.example/two',
      country: '',
      codec: '',
      kbps: null,
      tags: []
    }
  ];

  await page.route('**/api/radio/search**', r => r.fulfill({ json: { stations } }));
  await page.goto(`${base}/?demo=1&nointro=1#control`, { waitUntil: 'domcontentloaded' });
  const say = (ok, text) => check(ok, `${label}: ${text}`);
  const has = sel => page.evaluate(s => !!document.querySelector(s), sel);

  const words = sel =>
    page.evaluate(
      s =>
        (document.querySelector(s) || { textContent: '' }).textContent.replace(/\s+/g, ' ').trim(),
      sel
    );

  const press = async sel => {
    if (!(await waitFor(() => has(sel)))) throw new Error(`${label}: nothing to press at ${sel}`);
    return page.evaluate(s => {
      const b = document.querySelector(s);
      if (b) b.click();
      return !!b;
    }, sel);
  };

  const fits = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth <= 1);

  const shot = async name => {
    if (shotsAt)
      await page.screenshot({
        path: path.join(shotsAt, `${name}-${label.replace(/ /g, '-')}.png`)
      });
  };

  await waitFor(() =>
    page.evaluate(
      () => !!(window.BlackBox && window.Sounds && window.AiApps && typeof showTab === 'function')
    )
  );
  if (!(await page.evaluate(() => $('demo-toggle').checked))) await press('label[for=demo-toggle]');
  await waitFor(() =>
    page.evaluate(
      () => /printing|ready|paused/i.test(document.body.textContent) && $('demo-toggle').checked
    )
  );
  await sleep(1200);

  // The black box: an example, opened, moved through, kept, deleted.
  await page.evaluate(() => {
    showTab('control');
    Cockpit.open('box');
    return BlackBox.load();
  });
  await waitFor(() => has('#pp-box [data-bbx=example], #pp-box [data-bbx=open]'));
  if (!(await has('#pp-box [data-bbx=open]'))) await press('#pp-box [data-bbx=example]');
  say(
    await waitFor(() => has('#pp-box [data-bbx=open], #pp-box .bbx-title')),
    'the black box holds an example recording'
  );

  // The example opens by itself once it is made; a recording from before is opened here. Either way the recording ends up open.
  await waitFor(
    async () =>
      (await has('#pp-box .bbx-title')) ||
      page.evaluate(() => {
        const b = document.querySelector('#pp-box [data-bbx=open]');
        if (b) b.click();
        return false;
      }),
    60000,
    1500
  );
  say(
    await waitFor(() => has('#pp-box .bbx-signs')),
    'a recording opens and says what its readings show'
  );
  say(/example/i.test(await words('#pp-box')), 'a drawn example says it is one');
  await page.focus('#bbx-time');
  await page.evaluate(() => {
    $('bbx-time').value = 0;
    $('bbx-time').dispatchEvent(new Event('input', { bubbles: true }));
  });
  for (let i = 0; i < 12; i++) await page.keyboard.press('ArrowLeft');
  say(
    await page.evaluate(
      () => +$('bbx-time').value === -6 && /-6.0 s/.test($('bbx-read').textContent)
    ),
    'the arrow keys move through the recording'
  );
  await shot('box');
  say(await fits(), 'the black box fits the screen');
  say(await has('#pp-box [data-finish-file]'), 'the recording offers to print only the rest');

  // Print only the rest.
  await press('#pp-box [data-finish-file]');
  say(
    await waitFor(() => page.evaluate(() => $('finish-dialog').open && !!$('fin-range')), 90000),
    'the layer picker opens'
  );
  const before = await words('#fin-layer-words');

  await page.fill('#fin-mm', '20');
  await page.evaluate(() => $('fin-mm').dispatchEvent(new Event('change', { bubbles: true })));
  say(
    await waitFor(async () => (await words('#fin-layer-words')) !== before),
    'a height in mm picks a layer'
  );
  await shot('finish');
  say(await fits(), 'the layer picker fits the screen');
  await press('[data-fin=make]');
  say(
    await waitFor(() => has('#finish-dialog .fin-done, #finish-dialog [data-fin=print]'), 90000),
    'the rest is saved as a new file'
  );
  say(
    await page.evaluate(async () =>
      (await (await fetch('/api/files?demo=1')).json()).files.some(f =>
        / from layer \d+\.gcode$/.test(f.name)
      )
    ),
    'the new file is in Files'
  );
  await press('[data-fin=close]');

  // Sounds: one stop is said once, and not in quiet hours.
  await page.evaluate(() => {
    showTab('modules');
    Sections.choose('modules', 'alerts');
  });
  await sleep(500);
  await page.evaluate(() => {
    const on = $('sounds-on');
    if (!on.checked) on.click();
  });

  const spoken = quiet =>
    page.evaluate(async q => {
      const said = [];
      speechSynthesis.speak = u => said.push(u.text);
      Object.assign(
        Sounds.settings,
        q ? { from: '00:00', to: '24:00', urgent: false } : { from: '', to: '', urgent: true }
      );
      const time = new Date(Date.now()).toISOString();
      const events = [
        { id: `a${q}`, time, type: 'print_event', event: 'paused', printer_name: 'Workshop' },
        {
          id: `b${q}`,
          time,
          type: 'printer_problem',
          printer_name: 'Workshop',
          problem: { title: 'Filament ran out' }
        }
      ];

      for (const e of events) window.dispatchEvent(new CustomEvent('dv-live-event', { detail: e }));
      await new Promise(r => setTimeout(r, 3200));

      return said;
    }, quiet);

  const said = await spoken(false);

  say(
    said.length <= 1 && (!said.length || /ran out/i.test(said[0])),
    `one stop is said once at most (${said.length ? said[0] : 'no voice here'})`
  );
  say((await spoken(true)).length === 0, 'nothing is said in quiet hours');
  await shot('sounds');
  await page.fill('#radio-q', 'jazz');
  await press('#radio-form button');
  say(await waitFor(() => has('[data-radio=keep]')), 'the radio finds stations');
  say(
    !(await has('.rad-list b b, #radio-found b b')) && /<b>Jazz<\/b>/.test(await words('body')),
    'a station name is shown as plain text'
  );
  await press('[data-radio=keep]');
  say(await waitFor(() => has('[data-radio=remove]')), 'a station is kept');
  await press('[data-radio=remove]');
  say(await waitFor(async () => !(await has('[data-radio=remove]'))), 'and removed again');
  say(await fits(), 'sounds and radio fit the screen');

  // Your own AI app.
  await page.evaluate(() => {
    Sections.choose('modules', 'advanced');
    return AiApps.load();
  });
  await waitFor(() => has('#ai-apps-body input'));
  say(
    await page.evaluate(
      () => document.querySelector('#ai-apps-body input:checked').value === 'off'
    ),
    'other AI apps are off until switched on'
  );
  await press('#ai-apps-body input[value=look]');
  say(
    (await waitFor(() => has('.ai-apps-config'))) && /--mcp/.test(await words('.ai-apps-config')),
    'switching it on shows what to paste'
  );
  say(
    await page.evaluate(() =>
      [...document.querySelectorAll('.ai-apps-note')].some(
        n => n.offsetHeight > 0 && /camera pictures/.test(n.textContent)
      )
    ),
    'it says in plain sight where pictures go'
  );
  await shot('ai');
  await press('#ai-apps-body input[value=off]');
  await waitFor(async () => !(await has('.ai-apps-config')));
  say(await fits(), 'the AI card fits the screen');
  await context.close();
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

  // Each look has its own server and data, so the three run side by side.
  const errors = [];
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });

  const one = async view => {
    const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-care-'));
    const port = await freePort();
    const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
      cwd: ROOT,
      stdio: 'ignore',
      env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
    });

    try {
      await waitFor(() => probe(port), 40000);
      await look(browser, `http://localhost:${port}`, errors, view);
    } finally {
      server.kill();
      await sleep(300);
      fs.rmSync(data, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    }
  };

  const ends = await Promise.allSettled(
    [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ].map(one)
  );

  await browser.close();
  ends.forEach(e => {
    if (e.status === 'rejected') errors.push(String((e.reason && e.reason.stack) || e.reason));
  });
  errors.forEach(e => check(false, e));
  console.log(failures.length ? `\n${failures.length} FAILED` : '\nAll good');
  process.exit(failures.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

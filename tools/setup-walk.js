#!/usr/bin/env node
// The setup screens a new user sees, in a real browser, on an empty data
// folder with a stand-in printer (tools/stand-in-printer.py).
//
//     node tools/setup-walk.js            runs the walk and prints one line per check
//     node tools/setup-walk.js --probe    only says whether Playwright and a Chromium are available
//     node tools/setup-walk.js --shots DIR   also saves a screenshot of each step into DIR
//
// A typed address is kept, a bad one is explained and can be skipped,
// replaying setup doesn't add the printer twice, a phone gets its own short
// list of steps, and a browser that blocks saved settings doesn't bring setup
// back on every reload.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { execFileSync, spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const flag = name => args.includes(name);

const option = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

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
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-setup-'));
  const env = { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' };

  delete env.DEJAVU_TESTER;
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child, data };
    } catch (e) {
      /* not up yet */
    }

    await new Promise(r => setTimeout(r, 200));
  }

  child.kill();
  throw new Error('The server did not answer /api/health within 20 seconds');
}

function startStandIn() {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', [path.join(ROOT, 'tools', 'stand-in-printer.py')], {
      cwd: ROOT,
      stdio: ['ignore', 'pipe', 'ignore']
    });
    child.stdout.once('data', d => resolve({ child, url: String(d).trim() }));
    child.once('error', reject);
    child.once('exit', code => reject(new Error('the stand-in printer exited with ' + code)));
  });
}

const results = { passed: 0, failed: [] };

function check(ok, text) {
  if (ok) {
    results.passed += 1;
    console.log('ok   ' + text);
  } else {
    results.failed.push(text);
    console.log('FAIL ' + text);
  }
}

const LAPTOP = { viewport: { width: 1366, height: 800 } };
const PHONE = {
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
  deviceScaleFactor: 2
};

async function visit(browser, server, options, init) {
  // This visit has already chosen English. The language visits at the end
  // start with nothing chosen.
  const { freshLanguage, initArg, ...contextOptions } = options;
  const context = await browser.newContext(contextOptions);

  if (!freshLanguage)
    await context.addInitScript(() => {
      try {
        localStorage.setItem('dejavu1.lang', 'en');
      } catch (e) {
        /* blocked */
      }
    });

  if (init) await context.addInitScript(init, initArg);
  const page = await context.newPage();

  page.errors = [];
  page.on('pageerror', e => page.errors.push(String(e).slice(0, 200)));
  await page.goto(server.base + '/');
  await page.waitForSelector('#setup-dialog[open]', { timeout: 15000 });

  return page;
}

const stepText = page => page.textContent('#setup-step');
const printerCount = async server =>
  JSON.parse((await get(server.base + '/api/fleet/registry')).body).printers.length;

// A real code (http://192.168.1.20:8000/?pair=123456), a row per string.
const QR = JSON.parse(
  execFileSync('python3', [
    '-c',
    'import json, sys; sys.path.insert(0, sys.argv[1]); import qr; ' +
      'print(json.dumps(qr.rows(sys.argv[2])))',
    path.join(ROOT, 'backend'),
    'http://192.168.1.20:8000/?pair=123456'
  ])
);

// Whether an element ends above the buttons at the bottom.
const fits = (page, selector) =>
  page.evaluate(
    s =>
      document.querySelector(s).getBoundingClientRect().bottom <=
      document.querySelector('.setup-footer').getBoundingClientRect().top,
    selector
  );

const typeAddress = async (page, address) => {
  if (!(await page.isVisible('#setup-url'))) await page.click('#setup-manual > summary');
  await page.fill('#setup-url', address);
};

const toStep = async (page, n) => {
  for (let i = 1; i < n; i++) await page.click('#setup-next');
};

async function walk(browser, server, address, shots) {
  const shot = async (page, name) => {
    if (shots) await page.screenshot({ path: path.join(shots, name + '.png') });
  };

  // Setup skipped: the first page has the way back to the printer step.
  let page = await visit(browser, server, LAPTOP);
  await page.click('#setup-skip');
  await page.evaluate(() => showTab('overview'));
  await page.locator('[data-connect-printer]:visible').first().click();
  check(
    /Step 2 of 5/.test(await stepText(page)),
    'Without a printer, Connect your U1 on the page opens the printer step'
  );
  await page.context().close();

  // The demo is one press away until a printer is added.
  page = await visit(browser, server, LAPTOP);
  await toStep(page, 2);
  await page.click('#setup-demo');
  check(
    /Step 3 of 5/.test(await stepText(page)) && (await page.isChecked('#demo-toggle')),
    'Try the demo turns demo data on and goes on'
  );
  await page.context().close();

  // A laptop: every step opens, the printer step has room around its parts,
  // the picker's checkbox is not stretched.
  page = await visit(browser, server, LAPTOP);

  check(/Step 1 of 5/.test(await stepText(page)), 'A laptop sees five setup steps');
  await shot(page, 'step1-welcome');
  await page.click('#setup-next');
  check(
    /Step 2 of 5 · Your printer/.test(await stepText(page)),
    'The printer is the second step: ' + (await stepText(page))
  );
  await page.waitForTimeout(150);
  await shot(page, 'step2-looking');
  check(
    (await page.textContent('#setup-next')) === 'Skip for now',
    'Without a printer the button says Skip for now'
  );
  await page.waitForSelector('#setup-find', { timeout: 40000 });
  await shot(page, 'step2-nothing-found');
  check(
    await page.isVisible('#setup-trouble'),
    'A search that finds nothing lists what is usually wrong'
  );

  // A found printer connects with one press.
  await page.route('**/api/printers/discover', route =>
    route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({
        printers: [
          { name: 'Workshop U1', ip: '127.0.0.1', port: Number(address.split(':').pop()), u1: true }
        ]
      })
    })
  );
  // A Mac first asks whether Deja Vu1 may use the network.
  let allowed = false;
  await page.route('**/api/printers/network', route =>
    route.fulfill({ contentType: 'application/json', body: JSON.stringify({ blocked: !allowed }) })
  );
  await page.click('#setup-find');
  await page.waitForSelector('#setup-network');
  await shot(page, 'step2-mac-asks');
  check(
    /Press Allow/.test(await page.textContent('#setup-found')) &&
      (await page.isHidden('#setup-trouble')) &&
      (await fits(page, '#setup-found')),
    'While macOS asks about the network, setup says to press Allow'
  );
  allowed = true;
  await page.waitForSelector('[data-setup-found]');
  check(!(await page.$('#setup-network')), 'After Allow the search goes on by itself');
  await page.evaluate(() => (document.getElementById('setup-manual').open = false));
  await shot(page, 'step2-found');
  await page.click('[data-setup-found]');
  await page.waitForSelector('[data-setup-added]', { timeout: 15000 }).catch(() => {});
  check((await printerCount(server)) === 1, 'One press on a found printer adds it, once');
  await page
    .waitForFunction(
      () =>
        /the bed is at \d+/.test(
          (document.querySelector('[data-setup-added]') || {}).textContent || ''
        ),
      null,
      { timeout: 12000 }
    )
    .catch(() => {});
  await shot(page, 'step2-connected');
  const line = await page.textContent('[data-setup-added]').catch(() => '');

  check(/bed is at \d+ °C/.test(line), 'It shows a live reading from the printer: ' + line);
  check(
    (await page.textContent('#setup-next')) === 'Continue' &&
      (await page.isHidden('#setup-trouble')) &&
      (await page.isHidden('#setup-demo-line')),
    'Then the button says Continue, and the list of problems and the demo offer are gone'
  );
  await page.click('#setup-next');
  await shot(page, 'step3-make-it-yours');
  check(
    (await page.locator('#setup-backdrop fieldset:visible').count()) === 2 &&
      (await fits(page, '#setup-backdrop')),
    'The look step asks two things, the background and its colours, without scrolling'
  );
  await page.click('#setup-back');
  check(
    (await page.locator('[data-setup-added]').count()) === 1,
    'Back on the printer step the printer is still there'
  );
  // The computer running this may have no home network, so the code is a
  // stand-in.
  await page.route('**/api/pairing/link', route =>
    route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({
        origin: 'http://192.168.1.20:8000',
        code: '123456',
        others: [],
        qr: QR
      })
    })
  );
  await toStep(page, 3);
  await page.waitForSelector('#setup-phone svg', { timeout: 10000 }).catch(() => {});
  await shot(page, 'step4-your-phone');
  check(
    (await page.locator('#setup-phone svg').count()) === 1 &&
      /192\.168\.1\.20:8000/.test(await page.textContent('#setup-phone')) &&
      (await fits(page, '#setup-phone .phone-grid')),
    'The phone step shows the code and the address without a press'
  );
  await page.click('#setup-next');
  await page.waitForTimeout(600);
  await shot(page, 'step5-ready');
  check(
    /Next time, /.test(await page.textContent('#setup-again')),
    'The last step says how to open it again: ' +
      (await page.textContent('#setup-again')).slice(0, 60)
  );
  check(
    (await page.locator('.setup-extras + .setup-ways > .setup-way').count()) === 4 &&
      (await page.locator('#setup-content .btn.primary').count()) === 0 &&
      (await fits(page, '#setup-content')),
    'The tour, the engine, an AI and a window are cards on the last step, and only Finish is blue'
  );
  await page.click('#setup-next');
  check(!(await page.isVisible('#setup-dialog')), 'Finish setup closes it');
  check(
    page.errors.length === 0,
    'No script errors on a laptop' + (page.errors.length ? ': ' + page.errors[0] : '')
  );
  await page.context().close();

  // Replaying setup with the same printer uses it and adds nothing, with Enter
  // in the address field and with Continue.
  for (const [how, act] of [
    ['Enter in the address field', p => p.press('#setup-url', 'Enter')],
    ['Continue with a typed address', p => p.click('#setup-next')]
  ]) {
    page = await visit(browser, server, LAPTOP);
    await toStep(page, 2);
    await typeAddress(page, address);
    await act(page);
    await page.waitForSelector('[data-setup-added]', { timeout: 15000 }).catch(() => {});
    check(
      (await page.locator('[data-setup-added]').count()) === 1,
      how + ' connects, and a printer already in the list is reused'
    );
    check((await printerCount(server)) === 1, how + ' does not add the printer a second time');
    await page.context().close();
  }

  // A bad address stays on the step with the reason, and a second Continue
  // skips it.
  page = await visit(browser, server, LAPTOP);
  await toStep(page, 2);
  await typeAddress(page, '127.0.0.1:1');
  await page.click('#setup-next');
  await page
    .waitForFunction(
      () =>
        /refused|Press Continue again/.test(document.getElementById('setup-status').textContent),
      null,
      { timeout: 15000 }
    )
    .catch(() => {});

  const status = await page.textContent('#setup-status');

  check(
    /Step 2 of 5/.test(await stepText(page)) && /Press Continue again to skip/.test(status),
    'A bad address stays on the step and says how to go on: ' + status.slice(0, 60)
  );
  await page.click('#setup-next');
  check(/Step 3 of 5/.test(await stepText(page)), 'Continue a second time skips the printer');
  await page.context().close();

  // Enter in the name field goes on.
  page = await visit(browser, server, LAPTOP);
  await page.fill('#setup-name', 'Sam');
  await page.press('#setup-name', 'Enter');
  check(/Step 2 of 5/.test(await stepText(page)), 'Enter in the name field goes to the next step');
  await page.context().close();

  // A phone: four steps, none about showing a code for a phone or the desktop app.
  page = await visit(browser, server, PHONE);
  const seen = [];

  for (let i = 0; i < 7; i++) {
    seen.push((await stepText(page)).replace(/^Step \d+ of \d+ · /, ''));
    if ((await page.textContent('#setup-next')) === 'Finish setup') break;
    await page.click('#setup-next');
  }

  await shot(page, 'phone-last-step');
  check(
    seen.join(',') === 'Welcome,Your printer,Make it yours,Home Screen',
    'A phone sees four steps ending with the Home Screen step: ' + seen.join(', ')
  );
  check(
    !(await page.textContent('#setup-content')).includes('Show the code to scan'),
    'The phone is not asked to scan a code for a phone'
  );
  check(
    page.errors.length === 0,
    'No script errors on a phone' + (page.errors.length ? ': ' + page.errors[0] : '')
  );
  await page.context().close();

  // A browser that blocks saved settings: setup still closes for good where
  // the tab can remember, and nothing throws.
  const blockLocal = () =>
    Object.defineProperty(window, 'localStorage', {
      get() {
        throw new DOMException('blocked', 'SecurityError');
      }
    });

  page = await visit(browser, server, LAPTOP, blockLocal);
  await page.fill('#setup-name', 'Sam');
  check(
    /only kept until this tab closes/.test(await page.textContent('#setup-status')),
    'With saved settings blocked, the name field says it is kept only for this tab'
  );
  await page.click('#setup-skip');
  await page.reload();
  await page.waitForTimeout(1500);
  check(
    !(await page.evaluate(() => document.getElementById('setup-dialog').open)),
    'With localStorage blocked, setup stays closed after a reload'
  );
  check(page.errors.length === 0, 'No script errors with localStorage blocked');
  await page.context().close();

  // The Language step comes first while a translation is installed and none
  // was chosen. Another language is saved and the page reloads in it. The
  // browser's own language is suggested and not applied by itself.
  page = await visit(browser, server, { ...LAPTOP, freshLanguage: true });
  check(
    /Step 1 of 6 · Language/.test(await stepText(page)),
    'A first visit sees a Language step first, six steps in all: ' + (await stepText(page))
  );
  const labels = await page.$$eval('[data-setup-lang]', els => els.map(e => e.textContent.trim()));

  check(
    labels.includes('English') && labels.includes('Español (Spanish)'),
    'It offers English and Spanish by their own names: ' + labels.join(' | ')
  );
  check(
    !(await page.textContent('#setup-content')).includes('Your browser is set to'),
    'With an English browser it suggests nothing'
  );
  await shot(page, 'language-step');
  await page.click('[data-setup-lang="es"]');
  await page
    .waitForFunction(
      () => /Paso 1 de 5/.test((document.getElementById('setup-step') || {}).textContent || ''),
      null,
      { timeout: 15000 }
    )
    .catch(() => {});

  check(
    /Paso 1 de 5/.test(await stepText(page)),
    'Choosing Spanish reloads the page in Spanish, and setup goes on at its first step: ' +
      (await stepText(page))
  );
  check(
    (await page.evaluate(() => localStorage.getItem('dejavu1.lang'))) === 'es',
    'The choice is saved in this browser'
  );
  check(
    (await page.textContent('#setup-content')).includes('Configura tu espacio de trabajo'),
    'The welcome step is in Spanish'
  );
  await shot(page, 'welcome-in-spanish');
  check(
    page.errors.length === 0,
    'No script errors in Spanish' + (page.errors.length ? ': ' + page.errors[0] : '')
  );
  await page.context().close();

  page = await visit(browser, server, { ...LAPTOP, freshLanguage: true, locale: 'es-ES' });
  const hint = await page.textContent('#setup-content');

  check(
    /Your browser is set to Spanish/.test(hint) &&
      (await page.getAttribute('[data-setup-lang="es"]', 'class')).includes('primary'),
    'A Spanish browser sees Spanish suggested, but English still on screen until it is pressed'
  );
  check(
    (await page.evaluate(() => localStorage.getItem('dejavu1.lang'))) === null,
    'Nothing is saved until a language is pressed'
  );
  await page.click('#setup-next');
  check(
    /Step 2 of 6 · Welcome/.test(await stepText(page)) &&
      (await page.evaluate(() => localStorage.getItem('dejavu1.lang'))) === 'en',
    'Continue stays in English and remembers it'
  );
  await page.reload();
  await page.waitForSelector('#setup-dialog[open]', { timeout: 15000 });
  check(
    /Step 1 of 5/.test(await stepText(page)),
    'After a language was chosen the Language step does not come back'
  );
  await page.context().close();

  // The header in every language: the title, the strip of steps and the Skip
  // button must not overlap, and the page must not scroll sideways. Longer
  // texts (French, German, Spanish, the pseudo language) push the strip out of
  // its column. On a phone the strip has its own row and only has to stay
  // inside the window. The first and the last step are measured.
  const setLanguage = code => localStorage.setItem('dejavu1.lang', code);

  const headerProblem = () => {
    const box = e => e.getBoundingClientRect();
    const brand = box(document.querySelector('.setup-brand')),
      skip = box(document.getElementById('setup-skip'));
    const items = [...document.querySelectorAll('#setup-steps li')].map(box);
    const left = Math.min(...items.map(b => b.left)),
      right = Math.max(...items.map(b => b.right));
    const own = items[0].top >= brand.bottom - 1;
    if (document.documentElement.scrollWidth > innerWidth + 1) return 'the page scrolls sideways';
    if (left < -1 || right > innerWidth + 1)
      return `the steps run ${Math.round(left)} to ${Math.round(right)} px in a ${innerWidth} px window`;
    if (!own && left < brand.right - 1)
      return `the steps start at ${Math.round(left)} px, over the title that ends at ${Math.round(brand.right)} px`;
    if (!own && right > skip.left + 1)
      return `the steps end at ${Math.round(right)} px, over the Skip button that starts at ${Math.round(skip.left)} px`;

    return '';
  };

  for (const code of ['en', 'fr', 'de', 'es', 'zh-CN', 'pseudo']) {
    for (const width of [1366, 1280, 1024, 390]) {
      const phone = width < 700;
      page = await visit(
        browser,
        server,
        {
          viewport: { width, height: phone ? 844 : 800 },
          isMobile: phone,
          hasTouch: phone,
          initArg: code
        },
        setLanguage
      );
      const problems = [];
      const first = await page.evaluate(headerProblem);
      if (first) problems.push('step 1: ' + first);
      const last = phone ? 4 : 5;

      for (let i = 1; i < last; i++) await page.click('#setup-next');
      const later = await page.evaluate(headerProblem);
      if (later) problems.push(`step ${last}: ` + later);
      check(
        problems.length === 0,
        `The setup header in ${code} at ${width} px keeps the title, the steps and Skip apart` +
          (problems.length ? ': ' + problems.join('; ') : '')
      );
      await page.context().close();
    }
  }
}

(async () => {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (e) {
    console.error('Playwright for Node is not installed.');
    process.exit(2);
  }

  const exe = findChromium(playwright);

  if (!exe) {
    console.error('No Chromium found. Set DEJAVU_BROWSER to the file.');
    process.exit(2);
  }
  if (flag('--probe')) {
    console.log('ready: ' + exe);
    process.exit(0);
  }
  const shots = option('--shots');
  if (shots) fs.mkdirSync(shots, { recursive: true });
  const server = await startServer();
  const standIn = await startStandIn();
  const browser = await playwright.chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });

  try {
    await walk(browser, server, standIn.url.replace(/^http:\/\//, ''), shots);
  } catch (e) {
    results.failed.push(
      'The walk stopped: ' + (e && e.stack ? e.stack.split('\n').slice(0, 3).join(' | ') : e)
    );
    console.log('FAIL ' + results.failed[results.failed.length - 1]);
  } finally {
    await browser.close();
    server.child.kill();
    standIn.child.kill();
    fs.rmSync(server.data, { recursive: true, force: true });
  }

  console.log(
    results.failed.length
      ? `FAILED: ${results.failed.length} of ${results.passed + results.failed.length} checks`
      : `PASSED: ${results.passed} checks`
  );
  process.exit(results.failed.length ? 1 : 0);
})();

#!/usr/bin/env node
// Adding and keeping several printers, in a real browser on an empty data
// folder, with three stand-in printers (tools/stand-in-printer.py). The third
// asks for a sign-in.
//
//     node tools/printers-check.js            one line per check
//     node tools/printers-check.js --probe    only says whether a browser is there
//     node tools/printers-check.js --shots DIR
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const kit = require('./sweep-kit');

const args = process.argv.slice(2);
const shots = args.includes('--shots') ? args[args.indexOf('--shots') + 1] : null;
const failed = [];
let passed = 0;

function check(ok, text) {
  if (ok) passed++;
  else failed.push(text);
  console.log((ok ? 'ok   ' : 'FAIL ') + text);
}

const standIns = () =>
  new Promise((resolve, reject) => {
    const child = spawn(
      'python3',
      [path.join(kit.ROOT, 'tools', 'stand-in-printer.py'), '--count', '3', '--sign-in'],
      { cwd: kit.ROOT, stdio: ['ignore', 'pipe', 'ignore'] }
    );
    child.stdout.once('data', d => resolve({ child, urls: String(d).trim().split('\n') }));
    child.once('error', reject);
    child.once('exit', code => reject(new Error(`the stand-in printers exited with ${code}`)));
  });

// What a search of the network would find. Two of them are U1s that answer and
// one asks for a sign-in.
const foundOn = urls =>
  urls.map((url, i) => ({
    ip: '127.0.0.1',
    port: Number(url.split(':').pop()),
    ok: i < 2,
    u1: i < 2,
    needs_key: i === 2,
    name: i < 2 ? `Stand-in ${i + 1}` : '',
    serial: i < 2 ? `STANDIN000${i + 1}` : ''
  }));

async function open(browser, server, urls, size) {
  const context = await browser.newContext(size);
  await context.addInitScript(() => localStorage.setItem('dejavu1.lang', 'en'));
  const page = await context.newPage();
  page.errors = [];
  page.on('pageerror', e => page.errors.push(String(e).slice(0, 200)));
  await page.route('**/api/printers/discover', route =>
    route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({ printers: foundOn(urls) })
    })
  );
  page.shot = async name => {
    if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) });
  };
  await page.goto(server.base + '/');
  return page;
}

const text = (page, selector) =>
  page.evaluate(s => (document.querySelector(s) || {}).innerText || '', selector);
const has = (page, selector, words) =>
  page
    .waitForFunction(
      ([s, w]) => ((document.querySelector(s) || {}).innerText || '').includes(w),
      [selector, words],
      { timeout: 15000 }
    )
    .then(() => true)
    .catch(() => false);
const registry = async server =>
  (await (await fetch(server.base + '/api/fleet/registry')).json()).printers;

async function setup(browser, server, urls) {
  const page = await open(browser, server, urls, { viewport: { width: 1366, height: 800 } });
  await page.waitForSelector('#setup-dialog[open]');
  await page.click('#setup-next');
  await page.waitForSelector('#setup-all');
  await page.click('#setup-all');
  await page
    .waitForFunction(() => document.querySelectorAll('[data-setup-added]').length === 2)
    .catch(() => {});
  check(
    (await registry(server)).length === 2,
    'Setup connects every U1 it found with one press, and leaves out the one that wants a sign-in'
  );
  check(await has(page, '#setup-found', 'the bed is at'), 'Each shows a live reading');

  const third = `[data-setup-found="${urls[2]}"]`;
  // The third printer's first reading waits until somebody is typing.
  let letItCome;
  const typing = new Promise(resolve => (letItCome = resolve));
  await page.route('**/api/printer?printer=*', async route => {
    await typing;
    await route.continue();
  });
  await page.click(third);
  await page.fill('#setup-user', 'admin');
  await page.fill('#setup-pass', 'wrong');
  await page.press('#setup-pass', 'Enter');
  check(
    await has(page, '#setup-found', "didn't accept that username and password"),
    'A wrong password is explained on the printer it belongs to'
  );
  await page.fill('#setup-pass', 'secret');
  await page.click('#setup-next');
  await page
    .waitForFunction(() => document.querySelectorAll('[data-setup-added]').length === 3)
    .catch(() => {});
  check((await registry(server)).length === 3, 'Continue signs in with what was typed');

  await page.click('[data-setup-rename] >> nth=1');
  await page.fill('#setup-rename', 'By the win');
  letItCome();
  await page
    .waitForFunction(
      () => document.querySelectorAll('#setup-found .is-added i').length === 3,
      null,
      { timeout: 15000 }
    )
    .catch(() => {});
  await page.keyboard.type('dow');
  await page.keyboard.press('Enter');
  check(
    await has(page, '#setup-found', 'By the window'),
    'A printer can be renamed in setup, also when a reading arrives halfway'
  );
  await page.shot('setup');

  while (await page.$('#setup-dialog[open]')) {
    await page.click('#setup-next');
    await page.waitForTimeout(300);
  }
  await page.waitForTimeout(800);
  check(
    (await page.evaluate(() => Workshop.printerName(currentPrinter))) === 'Stand-in 1',
    'After setup the dashboard shows the first printer connected there'
  );
  check(page.errors.length === 0, `No script errors in setup ${page.errors[0] || ''}`);
  await page.context().close();
}

async function list(browser, server, urls, size, label) {
  const page = await open(browser, server, urls, size);
  await page.evaluate(() => showTab('fleet'));
  if (await page.$('#setup-dialog[open]')) await page.click('#setup-skip');
  await page.waitForSelector('[data-reg-edit]');

  await page.click('[data-reg-edit] >> nth=0');
  await page.fill('#reg-name', `Garage ${label}`);
  await page.press('#reg-name', 'Enter');
  check(await has(page, '#fleet-registry', `Garage ${label}`), `${label}: Edit renames a printer`);
  check(
    await has(page, '.fleet-card .fc-name', `Garage ${label}`),
    `${label}: its card shows the new name`
  );

  await page.click('[data-reg-edit] >> nth=1');
  await page.fill('#reg-url', '127.0.0.1:1');
  await page.click('.reg-edit [type=submit]');
  check(
    await has(page, '.reg-edit [type=submit]', 'Save anyway'),
    `${label}: an address that doesn't answer is saved only with a second press`
  );
  check(/refused/.test(await text(page, '#reg-problem')), `${label}: and the form says why`);
  await page.shot(`${label}-edit`);
  await page.click('[data-reg-cancel]');

  if (!(await page.isVisible('#fleet-find'))) await page.click('#add-printer-form > summary');
  await page.click('#fleet-find');
  await page.waitForSelector('.found');
  const known = await page.locator('.found-added').count();
  check(known === 3, `${label}: a search marks the printers that are in the list (${known} of 3)`);

  await page.fill('#fleet-add-url', urls[0]);
  await page.press('#fleet-add-url', 'Enter');
  await page.waitForTimeout(1200);
  check((await registry(server)).length === 3, `${label}: the same printer isn't added twice`);

  await page.fill('#fleet-add-url', 'my printer');
  await page.click('#fleet-add-test');
  check(
    await has(page, '#fleet-test-result', "That isn't an address"),
    `${label}: something that isn't an address gets an example of one`
  );

  await page.click('[data-reg-remove] >> nth=2');
  check(
    (await has(page, '[data-reg-remove].is-armed', 'Press again to remove')) &&
      (await registry(server)).length === 3,
    `${label}: Remove asks for a second press`
  );
  await page.click('[data-reg-remove].is-armed');
  await page
    .waitForFunction(() => document.querySelectorAll('[data-reg-remove]').length === 2)
    .catch(() => {});
  check((await registry(server)).length === 2, `${label}: the second press removes it`);

  await page.fill('#fleet-add-url', urls[2]);
  await page.press('#fleet-add-url', 'Enter');
  await page.waitForSelector('#fleet-login:not([hidden])');
  await page.fill('#fleet-login-user', 'admin');
  await page.fill('#fleet-login-pass', 'secret');
  await page.press('#fleet-login-pass', 'Enter');
  check(await has(page, '#fleet-registry', 'Stand-in 3'), `${label}: signing in adds it again`);
  await page.shot(`${label}-list`);

  const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  check(over <= 0, `${label}: nothing runs past the side of the window`);
  check(page.errors.length === 0, `${label}: no script errors ${page.errors[0] || ''}`);
  await page.context().close();
}

(async () => {
  const playwright = kit.loadPlaywright();
  const exe = playwright && kit.findChromium(playwright);
  if (!exe) {
    console.error('This needs Playwright for Node and a Chromium.');
    process.exit(2);
  }
  if (args.includes('--probe')) process.exit(0);
  if (shots) fs.mkdirSync(shots, { recursive: true });

  const server = await kit.startServer();
  const printers = await standIns();
  const browser = await playwright.chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
  try {
    await setup(browser, server, printers.urls);
    await list(
      browser,
      server,
      printers.urls,
      { viewport: { width: 1366, height: 800 } },
      'computer'
    );
    await list(
      browser,
      server,
      printers.urls,
      { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true },
      'phone'
    );
  } catch (e) {
    check(false, `The check stopped: ${String(e.stack || e).slice(0, 500)}`);
  } finally {
    await browser.close();
    server.child.kill();
    printers.child.kill();
    fs.rmSync(server.data, { recursive: true, force: true });
  }

  console.log(failed.length ? `FAILED: ${failed.length}` : `PASSED: ${passed} checks`);
  process.exit(failed.length ? 1 : 0);
})();

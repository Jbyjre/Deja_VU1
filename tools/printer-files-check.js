#!/usr/bin/env node
/* The On the printer part of Files (frontend/printer-files.js, backend/moonraker_files.py), in a real browser.
 *
 *   node tools/printer-files-check.js [--shots <folder>]
 *   node tools/printer-files-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder, and the Moonraker stand-in (tests/fake_moonraker_serve.py, a
 * pretend printer, not a real U1) with five G-code files, four of them with the pictures a slicer leaves inside. It adds the stand-in as a
 * printer, opens Files > On the printer and checks that the list and the pictures show, that search and sort work and are remembered, that the
 * grid stays chosen, that choosing files shows the bar and Rename only for one, that a taken name is refused in words without replacing
 * anything, that a rename and a delete reach the printer, that the file being printed is marked, cannot be chosen, and is never deleted,
 * that Print copies the file and opens Confirm Print, that Download starts a real download, that a practice printer and no printer say so in
 * words, and that the text is readable in light and dark and nothing scrolls sideways at 1366 and 390 px. Prints one line per check; exits 0 only
 * when all passed. tests/test_printer_files_browser.py runs it. It never contacts a real printer.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  if (process.argv.includes('--probe')) process.exit(1);
  throw e;
}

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

const call = (port, method, route, body) =>
  new Promise((resolve, reject) => {
    const data = body === undefined ? null : JSON.stringify(body);
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method,
        headers: {
          Host: `localhost:${port}`,
          ...(data
            ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
            : {})
        }
      },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json = null;
          try {
            json = JSON.parse(text);
          } catch (e) {
            /* not JSON */
          }

          resolve({ status: res.statusCode, json, text });
        });
      }
    );

    req.on('error', reject);
    if (data) req.write(data);
    req.end();
  });

const waitUp = async port => {
  for (let i = 0; i < 120; i++) {
    try {
      if ((await call(port, 'GET', '/api/health')).status === 200) return;
    } catch (e) {
      /* not yet */
    }

    await sleep(200);
  }

  throw new Error('Deja Vu1 did not start');
};

const startApp = async data => {
  const port = await freePort();
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  await waitUp(port);
  return { port, child };
};

const startPrinter = () =>
  new Promise((resolve, reject) => {
    const child = spawn('python3', [path.join(ROOT, 'tests', 'fake_moonraker_serve.py'), '0.01'], {
      cwd: ROOT,
      stdio: ['pipe', 'pipe', 'ignore']
    });
    child.stdout.once('data', d =>
      resolve({
        child,
        url: String(d).trim(),
        tell: obj => child.stdin.write(JSON.stringify(obj) + '\n')
      })
    );
    child.once('error', reject);
  });

async function waitFor(fn, ms = 20000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

async function newPage(browser, base, { width, height = 900, theme = 'light', seen = [] }) {
  const context = await browser.newContext({
    viewport: { width, height },
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    acceptDownloads: true
  });
  const page = await context.newPage();

  page.on('pageerror', e => seen.push(`script error: ${e.message}`));
  page.on('response', r => {
    if (r.status() >= 400 && /\/api\//.test(r.url()))
      seen.push(
        `HTTP ${r.status()} ${r
          .url()
          .replace(/^https?:\/\/[^/]+/, '')
          .slice(0, 120)}`
      );
  });

  page.on('console', m => {
    if (m.type() === 'error' || m.type() === 'warning') seen.push(m.text().slice(0, 200));
  });
  await page.addInitScript(t => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      localStorage.setItem('dejavu1.pref.theme', t);
    } catch (e) {
      /* no storage */
    }
  }, theme);

  return { page, context };
}

const rows = page =>
  page.evaluate(() =>
    [...document.querySelectorAll('#prf-list .prf-item')].map(li => ({
      path: li.dataset.path,
      name: li.querySelector('.prf-name').textContent,
      picked: li.classList.contains('is-picked'),
      printing: li.classList.contains('is-printing'),
      disabled: li.querySelector('.prf-check').disabled,
      tag: !!li.querySelector('.prf-tag'),
      imgLoaded: (() => {
        const i = li.querySelector('img');
        return !!(i && i.complete && i.naturalWidth > 0);
      })()
    }))
  );

const names = async page => (await rows(page)).map(r => r.name);
const sub = page => page.locator('#prf-sub').innerText();

const overflow = page =>
  page.evaluate(() => ({
    x: document.documentElement.scrollWidth - innerWidth,
    body: document.body.scrollWidth - innerWidth
  }));

async function contrast(page) {
  return page.evaluate(() => {
    const px = css => {
      const c = document.createElement('canvas');
      c.width = c.height = 1;
      const g = c.getContext('2d', { willReadFrequently: true });
      g.clearRect(0, 0, 1, 1);
      g.fillStyle = css;
      g.fillRect(0, 0, 1, 1);
      return [...g.getImageData(0, 0, 1, 1).data];
    };

    const lum = ([r, g, b]) =>
      [r, g, b]
        .map(v => {
          v /= 255;
          return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        })
        .reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);

    // The panel is glass over the room: lay each translucent layer over the next one out, and the room's own colour at the end.
    const bgOf = el => {
      const layers = [];
      for (let e = el; e; e = e.parentElement) {
        const c = px(getComputedStyle(e).backgroundColor);
        if (c[3] > 0) layers.push(c);
        if (c[3] >= 250) break;
      }

      let base = px(
        getComputedStyle(document.documentElement).getPropertyValue('--bg') || '#ffffff'
      );

      if (base[3] < 250)
        base =
          getComputedStyle(document.documentElement).getAttribute('data-theme') === 'dark'
            ? [14, 18, 28, 255]
            : [244, 246, 250, 255];

      let out = layers.length && layers[layers.length - 1][3] >= 250 ? layers.pop() : base;

      for (const c of layers.reverse()) {
        const a = c[3] / 255;
        out = [0, 1, 2].map(i => c[i] * a + out[i] * (1 - a)).concat([255]);
      }

      return out;
    };

    const ratio = el => {
      const a = lum(px(getComputedStyle(el).color)),
        b = lum(bgOf(el));
      return Math.round(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)) * 100) / 100;
    };

    const q = s => document.querySelector(s);
    const out = {};

    for (const [key, sel] of [
      ['name', '.prf-name'],
      ['meta', '.prf-meta'],
      ['sub', '#prf-sub'],
      ['print', '.prf-print']
    ]) {
      const el = q('#printer-files-card ' + sel);
      if (el) out[key] = ratio(el);
    }

    const tag = q('#printer-files-card .prf-tag');
    if (tag) out.tag = ratio(tag);

    return out;
  });
}

async function openPart(page, base) {
  await page.goto(base + '/?nointro#/printerfiles', { waitUntil: 'load' });
  await page.waitForSelector('#printer-files-card', { state: 'visible', timeout: 15000 });
  // A new page leaves the pointer in the top left corner, which opens the sidebar over the first column of the list.
  await page.mouse.move(Math.round(page.viewportSize().width / 2), 450);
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-printerfiles-'));
  const data2 = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-printerfiles2-'));
  const app = await startApp(data);
  const bare = await startApp(data2); // no printer at all: practice printers and demo data only
  const printer = await startPrinter();
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];
  const base = `http://localhost:${app.port}`;

  try {
    // Files, oldest first: the stand-in dates a file by the order it was added. One has no picture on purpose.
    printer.tell({ add_file: ['plain-bracket.gcode', 'G1 X1\n', null] });
    printer.tell({ add_file: ['sliced/gearbox-cover.gcode', 'G1 X2\nG1 X3\n', [40, 120, 200]] });
    printer.tell({ add_file: ['benchy.gcode', 'G1 X4\n'.repeat(400), [200, 80, 40]] });
    printer.tell({ add_file: ['sliced/phone-stand.gcode', 'G1 X5\n'.repeat(2000), [60, 160, 90]] });
    printer.tell({ add_file: ['calibration-cube.gcode', 'G1 X6\n', [150, 60, 170]] });
    const added = await call(app.port, 'POST', '/api/fleet/registry', {
      name: 'Kitchen U1',
      moonraker_url: printer.url
    });

    check(added.status === 200, `the stand-in printer was added (${added.status})`);
    const listed = await waitFor(async () => {
      const r = await call(app.port, 'GET', '/api/printer/files?limit=500');
      return r.json && Array.isArray(r.json.files) && r.json.files.length >= 5 ? r.json : null;
    }, 30000);

    check(
      !!listed,
      `the server lists the printer's files (${listed ? listed.files.length : 'none'})`
    );
    if (listed)
      check(
        listed.files.every(f => f.name && f.path && typeof f.printing === 'boolean'),
        'every row carries its name, its path and whether it is printing'
      );

    // ---- a computer, light and dark ----
    for (const [width, label, theme] of [
      [1366, 'dark desktop', 'dark'],
      [1366, 'desktop', 'light']
    ]) {
      const { page, context } = await newPage(browser, base, { width, theme, seen: errors });
      await openPart(page, base);
      const got = await waitFor(async () => {
        const r = await rows(page);
        return r.length >= 5 ? r : null;
      }, 20000);

      check(!!got, `${label}: the list shows the five files`);
      if (!got) {
        await context.close();
        continue;
      }
      check(
        (await names(page)).join('|') ===
          'calibration-cube.gcode|phone-stand.gcode|benchy.gcode|gearbox-cover.gcode|plain-bracket.gcode',
        `${label}: newest first (${(await names(page)).join(', ')})`
      );
      check(
        /5 files on the printer/.test(await sub(page)),
        `${label}: the line above the list counts them (${await sub(page)})`
      );
      const pics = await waitFor(async () => {
        const r = await rows(page);
        return r.filter(x => x.imgLoaded).length >= 4 ? r : null;
      }, 15000);

      check(
        !!pics,
        `${label}: the four pictures a slicer left inside show (${(await rows(page)).filter(x => x.imgLoaded).length} of 4)`
      );
      const plain = (await rows(page)).find(r => r.name === 'plain-bracket.gcode');

      check(
        plain && !plain.imgLoaded,
        `${label}: the file with no picture keeps its G-code tile and no broken image`
      );
      check(
        await page.evaluate(
          () =>
            !document.querySelector('#prf-list img') ||
            [...document.querySelectorAll('#prf-list img')].every(i => i.isConnected)
        ),
        `${label}: nothing is left half drawn`
      );
      const o = await overflow(page);

      check(o.x <= 0 && o.body <= 0, `${label}: nothing scrolls sideways (${JSON.stringify(o)})`);
      const wide = await contrast(page);

      check(
        Object.values(wide).length >= 3 && Object.values(wide).every(v => v >= 4.5),
        `${label}: the names, figures and buttons are readable (${JSON.stringify(wide)}; 4.5 needed)`
      );
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, `printer-files-${theme}.png`) });

      if (theme === 'light') {
        // search
        await page.fill('#prf-q', 'GEAR');
        check(
          (await names(page)).join('|') === 'gearbox-cover.gcode' &&
            /Showing 1 of 5/.test(await sub(page)),
          `search finds a part of a name without case or folder (${await names(page)})`
        );
        await page.fill('#prf-q', 'sliced/');
        check((await names(page)).length === 2, 'search also reads the folder');
        await page.fill('#prf-q', 'zzz-nothing');
        check(
          /No file matches/.test(await page.locator('#prf-list').innerText()),
          'a search with no match says so in words'
        );
        await page.fill('#prf-q', '');

        // sort
        await page.selectOption('#prf-sort', 'name');
        check(
          (await names(page))[0] === 'benchy.gcode',
          `sorted by name (${(await names(page))[0]} first)`
        );
        await page.selectOption('#prf-sort', 'big');
        check(
          (await names(page))[0] === 'phone-stand.gcode',
          `sorted by size, biggest first (${(await names(page))[0]})`
        );
        await page.reload({ waitUntil: 'load' });
        await page.waitForSelector('#prf-list .prf-item', { timeout: 15000 });
        check(
          (await page.inputValue('#prf-sort')) === 'big' &&
            (await names(page))[0] === 'phone-stand.gcode',
          'the sort is still chosen after a reload'
        );
        await page.selectOption('#prf-sort', 'new');

        // grid
        await page.click('#printer-files-card [data-prf-view=grid]');
        check(
          (await page.evaluate(
            () => document.getElementById('printer-files-card').dataset.prfView
          )) === 'grid',
          'the grid view opens'
        );
        const cols = await page.evaluate(
          () =>
            new Set(
              [...document.querySelectorAll('#prf-list .prf-item')].map(li =>
                Math.round(li.getBoundingClientRect().left)
              )
            ).size
        );

        check(cols >= 2, `the grid has more than one column (${cols})`);
        if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'printer-files-grid.png') });
        await page.reload({ waitUntil: 'load' });
        await page.waitForSelector('#prf-list .prf-item', { timeout: 15000 });
        check(
          (await page.evaluate(
            () => document.getElementById('printer-files-card').dataset.prfView
          )) === 'grid',
          'the grid stays chosen after a reload'
        );
        await page.click('#printer-files-card [data-prf-view=list]');

        // choosing
        check(await page.locator('#prf-bar').isHidden(), 'no bar until a file is chosen');
        await page.check('[data-pick="benchy.gcode"]');
        const barOne = await page.locator('#prf-bar').innerText();

        check(
          /1 chosen/i.test(barOne) &&
            /Rename/.test(barOne) &&
            /Download/.test(barOne) &&
            /Delete/.test(barOne),
          `one chosen: the bar offers Rename, Download and Delete (${barOne.replace(/\s+/g, ' ')})`
        );
        await page.check('[data-pick="calibration-cube.gcode"]');
        const barTwo = await page.locator('#prf-bar').innerText();

        check(
          /2 chosen/i.test(barTwo) && !/Rename/.test(barTwo) && /Download 2/.test(barTwo),
          `two chosen: Rename goes away, Download counts (${barTwo.replace(/\s+/g, ' ')})`
        );
        await page.click('#prf-bar [data-act=clear]');
        check(
          (await page.locator('#prf-bar').isHidden()) && !(await rows(page)).some(r => r.picked),
          'Clear takes every choice back'
        );
        await page.check('#prf-all');
        check(
          (await rows(page)).every(r => r.picked),
          'the All box chooses every file in view'
        );
        await page.uncheck('#prf-all');
        check(!(await rows(page)).some(r => r.picked), 'and takes them back');

        // rename: a taken name is refused in words and nothing is replaced
        await page.check('[data-pick="plain-bracket.gcode"]');
        await page.click('#prf-bar [data-act=rename]');
        await page.waitForSelector('#prf-dialog[open]');
        const selected = await page.evaluate(() => {
          const i = document.getElementById('prf-newname');
          return i.value.slice(i.selectionStart, i.selectionEnd);
        });

        check(
          selected === 'plain-bracket',
          `the dialog opens with the name picked and the ending left alone (${selected})`
        );
        await page.fill('#prf-newname', 'benchy');
        await page.click('#prf-rename-go');
        const refused = await waitFor(async () => {
          const t = await page
            .locator('#prf-dialog-error')
            .innerText()
            .catch(() => '');
          return t || null;
        }, 8000);

        check(
          /already has a file called/.test(refused || ''),
          `a name the printer already holds is refused in words (${refused})`
        );
        check(
          await page.locator('#prf-dialog').evaluate(d => d.open),
          'the dialog stays open so the name can be changed'
        );
        check(
          (await call(app.port, 'GET', '/api/printer/files?limit=500')).json.files.some(
            f => f.path === 'benchy.gcode' && f.size > 1000
          ),
          'nothing was replaced on the printer'
        );
        await page.fill('#prf-newname', 'bracket-v2');
        await page.click('#prf-rename-go');
        await page
          .waitForSelector('#prf-dialog[open]', { state: 'detached', timeout: 1500 })
          .catch(() => {});
        const renamed = await waitFor(
          async () => (await names(page)).includes('bracket-v2.gcode'),
          10000
        );

        check(
          !!renamed && !(await names(page)).includes('plain-bracket.gcode'),
          `a rename reaches the printer and the list (${(await names(page)).join(', ')})`
        );
        check(
          (await call(app.port, 'GET', '/api/printer/files?limit=500')).json.files.some(
            f => f.path === 'bracket-v2.gcode'
          ),
          'the printer lists the new name'
        );

        // delete: Keep them first, then really
        await page.check('[data-pick="bracket-v2.gcode"]');
        await page.check('[data-pick="calibration-cube.gcode"]');
        await page.click('#prf-bar [data-act=delete]');
        await page.waitForSelector('#prf-dialog[open]');
        const dtext = await page.locator('#prf-dialog').innerText();

        check(
          /Delete 2 files from the printer\?/.test(dtext) &&
            /bracket-v2\.gcode/.test(dtext) &&
            /no bin/.test(dtext),
          'the delete question names the files and says there is no bin'
        );
        check(
          (await page.evaluate(
            () => document.activeElement && document.activeElement.textContent.trim()
          )) === 'Keep them',
          'the safe button has the focus'
        );
        await page.click('#prf-dialog [data-dlg=cancel]');
        check((await names(page)).length === 5, 'Keep them leaves every file');
        await page.click('#prf-bar [data-act=delete]');
        await page.waitForSelector('#prf-dialog[open]');
        await page.click('#prf-dialog [data-dlg=delete]');
        const gone = await waitFor(async () => (await names(page)).length === 3, 10000);

        check(
          !!gone && !(await names(page)).includes('calibration-cube.gcode'),
          `deleting reaches the printer (${(await names(page)).join(', ')})`
        );
        const after = (await call(app.port, 'GET', '/api/printer/files?limit=500')).json.files
          .map(f => f.path)
          .sort();

        check(
          after.join('|') === 'benchy.gcode|sliced/gearbox-cover.gcode|sliced/phone-stand.gcode',
          `the printer lost exactly those two (${after.join(', ')})`
        );

        // download
        await page.check('[data-pick="benchy.gcode"]');
        const [dl] = await Promise.all([
          page.waitForEvent('download', { timeout: 15000 }),
          page.click('#prf-bar [data-act=download]')
        ]);
        const savedAt = await dl.path();

        check(
          dl.suggestedFilename() === 'benchy.gcode' &&
            fs.statSync(savedAt).size === 'G1 X4\n'.length * 400,
          `Download saves the file itself (${dl.suggestedFilename()}, ${fs.statSync(savedAt).size} bytes)`
        );
        await page.click('#prf-bar [data-act=clear]');

        // print: copy, then Confirm Print
        const copy = page.locator('[data-print="sliced/gearbox-cover.gcode"]');

        await copy.click();
        const dialogUp = await waitFor(
          async () =>
            page.evaluate(() => {
              const d = document.getElementById('confirm-dialog');
              return !!(d && d.open);
            }),
          15000
        );

        check(!!dialogUp, 'Print copies the file and opens Confirm Print');
        const asked = await page.evaluate(
          () => document.getElementById('confirm-dialog').innerText
        );

        check(/gearbox-cover/.test(asked), 'Confirm Print is about the file that was pressed');
        const lib = await call(app.port, 'GET', '/api/files');

        check(
          JSON.stringify(lib.json || lib.text).includes('gearbox-cover.gcode'),
          'the copy is in your Files'
        );
        await page.keyboard.press('Escape');
        await page
          .waitForFunction(() => !document.getElementById('confirm-dialog').open, null, {
            timeout: 5000
          })
          .catch(() => {});
      }

      if (theme === 'dark' && shotsAt)
        await page.screenshot({ path: path.join(shotsAt, 'printer-files-dark-after.png') });
      await context.close();
    }

    // ---- a print starts: the file is marked and held, and nothing can delete it ----
    {
      const { page, context } = await newPage(browser, base, { width: 1366, seen: errors });
      await openPart(page, base);
      await waitFor(async () => (await rows(page)).length >= 3, 20000);
      printer.tell({ print: 'benchy.gcode' });
      const marked = await waitFor(async () => {
        const r = await rows(page);
        const b = r.find(x => x.name === 'benchy.gcode');
        return b && b.printing && b.tag ? b : null;
      }, 30000);

      check(!!marked, 'the file being printed shows "Printing now"');
      check(!!marked && marked.disabled, 'and cannot be chosen');
      check(
        await page.locator('[data-print]').first().isDisabled(),
        'Print is held while a print runs'
      );
      const del = await call(app.port, 'POST', '/api/printer/files/delete', {
        paths: ['benchy.gcode']
      });

      check(
        del.status === 200 &&
          del.json.deleted.length === 0 &&
          del.json.refused.length === 1 &&
          /running that file|printing/.test(del.json.refused[0].reason),
        `the server will not delete it either (${JSON.stringify(del.json && del.json.refused)})`
      );
      const ren = await call(app.port, 'POST', '/api/printer/files/rename', {
        path: 'benchy.gcode',
        name: 'other'
      });

      check(
        ren.status === 409 || ren.status === 400,
        `or rename it (${ren.status}: ${ren.json && ren.json.error})`
      );
      check(
        (await call(app.port, 'GET', '/api/printer/files?limit=500')).json.files.some(
          f => f.path === 'benchy.gcode'
        ),
        'the file is still on the printer'
      );
      await page.check('#prf-all');
      const picked = (await rows(page)).filter(r => r.picked).map(r => r.name);

      check(
        !picked.includes('benchy.gcode') && picked.length === 2,
        `the All box skips it (${picked.join(', ')})`
      );
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, 'printer-files-printing.png') });
      printer.tell({ finish: 1 });
      const freed = await waitFor(async () => {
        const b = (await rows(page)).find(x => x.name === 'benchy.gcode');
        return b && !b.printing && !b.disabled ? b : null;
      }, 30000);

      check(!!freed, 'when the print ends the file can be chosen again');
      await context.close();
    }

    // ---- a phone ----
    {
      const { page, context } = await newPage(browser, base, {
        width: 390,
        height: 844,
        seen: errors
      });
      await openPart(page, base);
      const got = await waitFor(async () => (await rows(page)).length >= 3, 20000);

      check(!!got, 'phone: the list shows');
      const o = await overflow(page);

      check(o.x <= 0 && o.body <= 0, `phone: nothing scrolls sideways (${JSON.stringify(o)})`);
      const small = await page.evaluate(() =>
        [
          ...document.querySelectorAll(
            '#printer-files-card button, #printer-files-card input, #printer-files-card select'
          )
        ]
          .filter(el => el.offsetParent && !el.hidden)
          .map(el => {
            const r = el.getBoundingClientRect();
            return {
              n: el.textContent.trim() || el.getAttribute('aria-label') || el.id,
              w: r.width,
              h: r.height
            };
          })
          .filter(r => r.w < 24 || r.h < 24)
      );

      check(
        small.length === 0,
        `phone: every control is at least 24 px (${JSON.stringify(small.slice(0, 3))})`
      );
      await page.check('[data-pick="benchy.gcode"]');
      const barBox = await page.locator('#prf-bar').boundingBox();

      check(
        barBox && barBox.x >= -1 && barBox.x + barBox.width <= 391,
        `phone: the bar stays inside the window (${JSON.stringify(barBox)})`
      );
      const tall = await page.evaluate(() =>
        Math.max(
          ...[...document.querySelectorAll('#prf-list .prf-item')].map(li =>
            Math.round(li.getBoundingClientRect().height)
          )
        )
      );

      check(
        tall <= 130,
        `phone: each file is a compact row, with its name beside its picture (tallest ${tall} px)`
      );
      const beside = await page.evaluate(() => {
        const li = document.querySelector('#prf-list .prf-item');
        const t = li.querySelector('.prf-thumb').getBoundingClientRect();
        const n = li.querySelector('.prf-name').getBoundingClientRect();
        return n.left >= t.right - 1 && n.top < t.bottom;
      });

      check(beside, 'phone: the name sits to the right of the picture');
      if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'printer-files-phone.png') });
      await page.click('#printer-files-card [data-prf-view=grid]');
      const og = await overflow(page);

      check(
        og.x <= 0 && og.body <= 0,
        `phone grid: nothing scrolls sideways (${JSON.stringify(og)})`
      );
      if (shotsAt)
        await page.screenshot({ path: path.join(shotsAt, 'printer-files-phone-grid.png') });
      await page.click('#printer-files-card [data-prf-view=list]');
      await context.close();
    }

    // ---- no printer, and a practice printer ----
    {
      const barePage = await newPage(browser, `http://localhost:${bare.port}`, {
        width: 1366,
        seen: errors
      });
      await openPart(barePage.page, `http://localhost:${bare.port}`);
      const none = await waitFor(
        async () =>
          /No printer connected/.test(await barePage.page.locator('#prf-list').innerText()),
        15000
      );

      check(!!none, 'no printer: the part says so and invents no files');
      check((await rows(barePage.page)).length === 0, 'no printer: the list is empty');
      const route = await call(bare.port, 'GET', '/api/printer/files');

      check(
        JSON.stringify(route.json) === JSON.stringify({ connected: false, demo: false }),
        `no printer: the route answers exactly {connected: false, demo: false} (${route.text.slice(0, 80)})`
      );
      await barePage.context.close();
      const practice = await call(bare.port, 'GET', '/api/printer/files?demo=1');

      check(
        practice.json &&
          practice.json.demo === true &&
          Array.isArray(practice.json.files) &&
          practice.json.files.length === 0,
        `a practice printer holds no files (${practice.text.slice(0, 80)})`
      );
      const demo = await newPage(browser, `http://localhost:${bare.port}`, {
        width: 1366,
        seen: errors
      });

      await demo.page.goto(`http://localhost:${bare.port}/?nointro#/printerfiles`, {
        waitUntil: 'load'
      });
      await demo.page.evaluate(() => {
        const t = document.getElementById('demo-toggle');
        if (t && !t.checked) {
          t.checked = true;
          t.dispatchEvent(new Event('change', { bubbles: true }));
        }
      });

      await demo.page.waitForSelector('#printer-files-card', { state: 'visible', timeout: 15000 });
      await demo.page.mouse.move(683, 450);
      await demo.page.evaluate(() => window.PrinterFiles && PrinterFiles.load());
      const words = await waitFor(
        async () =>
          /keeps no files|holds no files/.test(
            await demo.page.locator('#printer-files-card').innerText()
          ),
        15000
      );

      check(!!words, 'practice printer: the part says it holds no files, in words');
      await demo.context.close();
    }

    for (const m of [...new Set(errors)].filter(m => /^HTTP /.test(m))) console.log('NOTE  ' + m);
    check(
      !errors.some(m =>
        /script error|Refused to|Content Security Policy|Permissions-Policy/.test(m)
      ),
      `no script error and no policy warning${errors.length ? ' (' + errors.slice(0, 2).join(' | ') + ')' : ''}`
    );
  } finally {
    await browser.close().catch(() => {});
    for (const c of [app.child, bare.child, printer.child]) {
      try {
        c.kill();
      } catch (e) {
        /* gone */
      }
    }
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll printer files checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

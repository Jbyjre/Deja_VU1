#!/usr/bin/env node
/* Library folders (frontend/file-folders.js, backend/file_library.py), in a real browser.
 *
 *   node tools/folders-check.js [--shots <folder>]
 *   node tools/folders-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder with three library files. In Files > Library it makes
 * a folder from the bar, puts a file in it from the file's own Folder list (and makes a second folder there), shows a folder's files
 * and its count, shows an empty folder in words, refuses a taken name in words, renames a folder and deletes one with a question first,
 * and checks that every file kept its name and its place on the shelf through all of it, that the server kept what the page shows, that
 * Escape closes a form and puts the focus back, that the bar fits at 1366 and 390 px in light and dark and that no script failed.
 * Prints one line per check; exits 0 only when all passed. tests/test_file_folders_browser.py runs it. It never contacts a printer.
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
const NAMES = ['benchy.gcode', 'gear.gcode', 'vase.gcode'];
const TEXT = 'G28\nG1 X10 Y10 E1\n'.repeat(40);

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });

const call = (port, route, method = 'GET', body = null) =>
  new Promise((resolve, reject) => {
    const data = body == null ? null : typeof body === 'string' ? body : JSON.stringify(body);
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: route,
        method,
        headers: {
          Host: `localhost:${port}`,
          ...(data == null
            ? {}
            : { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) })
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

          resolve({ status: res.statusCode, text, json });
        });
      }
    );

    req.on('error', reject);
    req.end(data);
  });

const children = [];

process.on('exit', () => {
  for (const c of children) {
    try {
      c.kill();
    } catch (e) {
      /* already gone */
    }
  }
});

async function startApp(data) {
  const port = await freePort();
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  children.push(child);
  for (let i = 0; i < 120; i++) {
    try {
      if ((await call(port, '/api/health')).status === 200) return { port, child };
    } catch (e) {
      /* not yet */
    }

    await sleep(200);
  }

  throw new Error('Deja Vu1 did not start');
}

async function waitFor(fn, ms = 15000, every = 100) {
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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-folders-'));
  const app = await startApp(data);

  for (const name of NAMES)
    await call(app.port, '/api/files/upload?name=' + encodeURIComponent(name), 'POST', TEXT);
  const base = `http://localhost:${app.port}`;

  const shelf = () =>
    fs.existsSync(path.join(data, 'files'))
      ? fs
          .readdirSync(path.join(data, 'files'))
          .filter(n => NAMES.includes(n))
          .sort()
      : [];

  const library = async () => (await call(app.port, '/api/files')).json;
  const seen = [];
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });

  try {
    for (const [label, width, theme] of [
      ['desktop', 1366, 'light'],
      ['phone', 390, 'light'],
      ['dark desktop', 1366, 'dark']
    ]) {
      const first = label === 'desktop';
      const context = await browser.newContext({
        viewport: { width, height: width < 600 ? 844 : 900 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      const page = await context.newPage();

      page.on('pageerror', e => seen.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error' && !/status of 4\d\d/.test(m.text()))
          seen.push(m.text().slice(0, 200));
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro#/library', { waitUntil: 'load' });
      await page.mouse.move(Math.round(width / 2), 450); // a pointer in the corner rests on the sidebar's edge strip and opens it
      const cards = page.locator('#file-grid .file-card');

      await cards.first().waitFor({ state: 'visible', timeout: 30000 });
      const bar = page.locator('#file-folders');

      const chips = () =>
        bar
          .locator('.fo-chip')
          .evaluateAll(els => els.map(e => e.textContent.replace(/\s+/g, ' ').trim()));

      // the page draws again a moment after the server has answered, so a count is read until it settles
      const chipsAre = async want => {
        const t = Date.now();
        let got;
        do {
          got = (await chips()).join('|');
          if (got === want) return true;
          await sleep(100);
        } while (Date.now() - t < 5000);

        return false;
      };

      const names = async () =>
        (await page.locator('#file-grid .fcd-name').allInnerTexts())
          .map(t => t.replace(/​/g, ''))
          .sort();

      if (first) {
        // No folders yet: the bar offers one and the files are all shown.
        check(
          !(await bar.getAttribute('hidden')) && (await chips()).join('|') === 'All files 3',
          `${label}: with no folder the bar shows All files 3 and a New folder button (${JSON.stringify(await chips())})`
        );
        check(
          (await bar.locator('[data-fo-new]').count()) === 1,
          `${label}: a New folder button is there`
        );
        check(
          (await bar.locator('[data-fo-rename], [data-fo-delete]').count()) === 0,
          `${label}: Rename and Delete folder wait until a folder is open`
        );
        check(
          (await names()).join('|') === NAMES.join('|'),
          `${label}: every file is shown (${(await names()).join(', ')})`
        );

        // Make a folder from the bar. The form takes the focus; Escape closes it and gives the focus back.
        await bar.locator('[data-fo-new]').click();
        check(
          (await page.evaluate(() => document.activeElement && document.activeElement.id)) ===
            'fo-name',
          `${label}: New folder puts the cursor in the name field`
        );
        await page.keyboard.press('Escape');
        check(
          (await page.locator('#fo-name').count()) === 0 &&
            (await page.evaluate(
              () => document.activeElement && document.activeElement.hasAttribute('data-fo-new')
            )),
          `${label}: Escape closes the form and the focus goes back to New folder`
        );
        await bar.locator('[data-fo-new]').click();
        await page.fill('#fo-name', '   ');
        await page.keyboard.press('Enter');

        // the answer comes from the server, and a form whose button is still busy does not take a second Enter
        await page.waitForFunction(
          () => {
            const m = document.getElementById('fo-msg');
            return m && m.textContent.trim();
          },
          null,
          { timeout: 10000 }
        );
        check(
          /name/i.test(await page.locator('#fo-msg').innerText()),
          `${label}: an empty name is refused in words (${await page.locator('#fo-msg').innerText()})`
        );
        await page.fill('#fo-name', '  Test   prints ');
        await page.keyboard.press('Enter');
        await bar
          .locator('[data-fo-name="Test prints"]')
          .waitFor({ state: 'visible', timeout: 10000 });
        check(
          await chipsAre('All files 3|Test prints 0|No folder 3'),
          `${label}: the new folder shows with its name tidied and no files (${JSON.stringify(await chips())})`
        );
        check(
          (await bar.locator('[data-fo-name="Test prints"][aria-pressed="true"]').count()) === 1,
          `${label}: the new folder is the one open`
        );
        check(
          /This folder is empty/.test(await page.locator('#file-grid').innerText()),
          `${label}: an empty folder says so in words`
        );
        check(
          (await bar.locator('[data-fo-rename]').count()) === 1 &&
            (await bar.locator('[data-fo-delete]').count()) === 1,
          `${label}: with a folder open Rename and Delete folder show`
        );
        check(
          ((await library()).folders || []).join('|') === 'Test prints',
          `${label}: the server kept the empty folder`
        );
        if (shotsAt)
          await page
            .locator('.files-library')
            .screenshot({ path: path.join(shotsAt, `folders-${label}-empty.png`) });

        // Put a file in it from the file's own panel, then make a second folder there.
        await bar.locator('[data-fo-all]').click();
        await cards.filter({ hasText: 'benchy' }).first().click();
        const pick = page.locator('#fd-folder-pick');

        await pick.waitFor({ state: 'visible', timeout: 15000 });
        check(
          (await pick.locator('option').allInnerTexts()).join('|') ===
            'No folder|Test prints|New folder…',
          `${label}: the file's Folder list offers No folder, each folder and New folder (${(await pick.locator('option').allInnerTexts()).join('|')})`
        );
        await pick.selectOption({ label: 'Test prints' });
        await waitFor(
          async () =>
            (await library()).files.find(f => f.name === 'benchy.gcode').folder === 'Test prints'
        );
        check(
          (await library()).files.find(f => f.name === 'benchy.gcode').folder === 'Test prints',
          `${label}: choosing a folder in the file's panel moves the file there`
        );
        check(
          await chipsAre('All files 3|Test prints 1|No folder 2'),
          `${label}: the counts follow (${JSON.stringify(await chips())})`
        );
        await page.locator('#fd-folder-pick').waitFor({ state: 'visible' });
        check(
          (await page.locator('#fd-folder-pick').inputValue()) === 'Test prints',
          `${label}: the file's panel shows the folder it is in`
        );
        await cards.filter({ hasText: 'gear' }).first().click();
        await page.locator('#fd-folder-pick').selectOption({ label: 'New folder…' });
        await page.fill('#fd-folder-new', 'Spare parts');
        await page.keyboard.press('Enter');
        await waitFor(
          async () =>
            (await library()).files.find(f => f.name === 'gear.gcode').folder === 'Spare parts'
        );
        check(
          (await library()).files.find(f => f.name === 'gear.gcode').folder === 'Spare parts' &&
            (await library()).folders.join('|') === 'Spare parts|Test prints',
          `${label}: New folder in a file's panel makes the folder and puts the file in it`
        );
        check(
          await chipsAre('All files 3|Spare parts 1|Test prints 1|No folder 1'),
          `${label}: both folders show with their counts, in order (${JSON.stringify(await chips())})`
        );
        await waitFor(
          async () => (await page.locator('#file-grid .fo-tag').allInnerTexts()).length === 2
        );
        check(
          (
            await page
              .locator('#file-grid .fo-tag')
              .evaluateAll(els => els.map(e => e.textContent.trim()))
          )
            .sort()
            .join('|') === 'In Spare parts|In Test prints',
          `${label}: in All files each filed card says which folder it is in`
        );

        // A folder's files.
        await bar.locator('[data-fo-name="Test prints"]').click();
        check(
          (await names()).join('|') === 'benchy.gcode',
          `${label}: a folder shows only its files (${(await names()).join(', ')})`
        );
        check(
          (await page.locator('#file-grid .fo-tag').count()) === 0,
          `${label}: inside a folder the cards do not repeat the folder name`
        );
        await bar.locator('[data-fo-none]').click();
        check(
          (await names()).join('|') === 'vase.gcode',
          `${label}: No folder shows the files in none (${(await names()).join(', ')})`
        );
        await page.fill('#file-q', 'zzzz');
        check(
          /No file outside a folder matches "zzzz"/.test(
            await page.locator('#file-grid').innerText()
          ),
          `${label}: a search with no match inside a view says so in words`
        );
        await page.fill('#file-q', 'spare');
        await bar.locator('[data-fo-all]').click();
        check(
          (await names()).join('|') === 'gear.gcode',
          `${label}: search also finds a file by its folder name (${(await names()).join(', ')})`
        );
        await page.fill('#file-q', '');

        // Names: a taken name is refused in words, capitals do not make a second folder.
        await bar.locator('[data-fo-new]').click();
        await page.fill('#fo-name', 'SPARE PARTS');
        await page.keyboard.press('Enter');
        await bar
          .locator('[data-fo-name="Spare parts"][aria-pressed="true"]')
          .waitFor({ state: 'visible', timeout: 10000 });
        check(
          (await library()).folders.join('|') === 'Spare parts|Test prints',
          `${label}: a name that differs only in capitals opens the folder that exists instead of making another`
        );
        await bar.locator('[data-fo-rename]').click();
        check(
          (await page.inputValue('#fo-name')) === 'Spare parts',
          `${label}: Rename starts with the folder's own name`
        );
        await page.fill('#fo-name', 'test PRINTS');
        await page.keyboard.press('Enter');
        await page
          .locator('#fo-msg')
          .filter({ hasText: /already a folder called Test prints/ })
          .waitFor({ state: 'visible', timeout: 10000 })
          .catch(() => {});
        check(
          /already a folder called Test prints/.test(
            await page
              .locator('#fo-msg')
              .innerText()
              .catch(() => '')
          ),
          `${label}: renaming to a taken name is refused in words`
        );
        await page.fill('#fo-name', 'Spares');
        await page.keyboard.press('Enter');
        await bar
          .locator('[data-fo-name="Spares"][aria-pressed="true"]')
          .waitFor({ state: 'visible', timeout: 10000 });
        check(
          (await library()).files.find(f => f.name === 'gear.gcode').folder === 'Spares' &&
            (await names()).join('|') === 'gear.gcode',
          `${label}: renaming a folder takes its files with it`
        );
        if (shotsAt)
          await page
            .locator('.files-library')
            .screenshot({ path: path.join(shotsAt, `folders-${label}-folders.png`) });

        // Delete asks first, and keeps every file.
        await bar.locator('[data-fo-delete]').click();
        check(
          /Delete the folder "Spares"\? Its file stays in the library\./.test(
            await bar.innerText()
          ),
          `${label}: Delete folder asks first and says the file stays (${(await bar.innerText()).replace(/\s+/g, ' ').slice(0, 120)})`
        );
        await bar.locator('[data-fo-cancel]').click();
        check(
          (await library()).folders.includes('Spares'),
          `${label}: Keep it leaves the folder alone`
        );
        await bar.locator('[data-fo-delete]').click();
        await bar.locator('[data-fo-delete-yes]').click();
        await waitFor(async () => !(await library()).folders.includes('Spares'));
        const after = await library();

        check(
          !after.folders.includes('Spares') &&
            after.files.length === 3 &&
            after.files.every(f => f.folder !== 'Spares'),
          `${label}: deleting a folder keeps all three files and shows them in no folder`
        );
        check(
          (await chipsAre('All files 3|Test prints 1|No folder 2')) &&
            (await bar.locator('[data-fo-all][aria-pressed="true"]').count()) === 1,
          `${label}: the page goes back to All files (${JSON.stringify(await chips())})`
        );
      } else {
        // The folder from the first pass is still there: the server kept it.
        check(
          await chipsAre('All files 3|Test prints 1|No folder 2'),
          `${label}: the folders are still there on a new page (${JSON.stringify(await chips())})`
        );
      }

      // The shelf is untouched, and the bar fits.
      check(
        shelf().join('|') === NAMES.join('|'),
        `${label}: every file kept its name on the shelf (${shelf().join(', ')})`
      );
      const fit = await page.evaluate(() => {
        const root = document.documentElement,
          box = document.getElementById('file-folders').getBoundingClientRect();
        const kids = [...document.querySelectorAll('#file-folders button')].map(b =>
          b.getBoundingClientRect()
        );
        return {
          sideways: root.scrollWidth > root.clientWidth + 1,
          outside: kids.some(k => k.right > box.right + 1 || k.left < box.left - 1),
          small: kids.some(k => k.height < 24 || k.width < 24)
        };
      });

      check(
        !fit.sideways && !fit.outside && !fit.small,
        `${label}: the folder bar fits the window and every button is big enough (${JSON.stringify(fit)})`
      );
      if (shotsAt)
        await page
          .locator('.files-library')
          .screenshot({ path: path.join(shotsAt, `folders-${label}-end.png`) });
      await context.close();
    }

    check(
      seen.length === 0,
      'no script errors' + (seen.length ? ': ' + seen.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await browser.close();
    app.child.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll folder checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

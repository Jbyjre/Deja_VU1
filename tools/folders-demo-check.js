#!/usr/bin/env node
/* Library folders on the online demo (the recording played from a static host, frontend/app-demo.js `tourFolders`), in a real browser.
 *
 *   node tools/folders-demo-check.js
 *   node tools/folders-demo-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Serves frontend/ from disk on a spare port with no Deja Vu1 server behind it (so the page plays the recording), opens Files > Library
 * and makes a folder, puts a file in it from the file's panel, renames the folder, refuses a taken name in words and deletes the folder,
 * checking each step on the page. Prints one line per check; exits 0 only when all passed. It never contacts anything but itself.
 */
const fs = require('fs');
const path = require('path');
const http = require('http');
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  if (process.argv.includes('--probe')) process.exit(1);
  throw e;
}

const ROOT = path.resolve(__dirname, '..', 'frontend');
const failures = [];

const check = (ok, text) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`);
  if (!ok) failures.push(text);
};

const sleep = ms => new Promise(r => setTimeout(r, ms));
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.jpg': 'image/jpeg',
  '.woff2': 'font/woff2',
  '.webmanifest': 'application/manifest+json'
};
const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  let file = path.join(ROOT, decodeURIComponent(url.pathname));

  if (!file.startsWith(ROOT)) {
    res.writeHead(403);
    return res.end();
  }
  if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
  fs.readFile(file, (err, data) => {
    if (err) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      return res.end('not found');
    }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  });
});

(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || '/opt/pw-browsers/chromium',
    args: ['--no-sandbox']
  });
  const problems = [];

  try {
    const page = await (
      await browser.newContext({ viewport: { width: 1366, height: 900 }, reducedMotion: 'reduce' })
    ).newPage();
    page.on('pageerror', e => problems.push(String(e)));
    await page.addInitScript(() => {
      try {
        localStorage.setItem('dejavu1.intro.seen', '1');
      } catch (_) {
        /* no storage */
      }
    });

    await page.goto(`${base}/index.html?demo#/library`, { waitUntil: 'domcontentloaded' });
    const cards = page.locator('#file-grid .file-card');

    await cards.first().waitFor({ state: 'visible', timeout: 45000 });
    const total = await cards.count();

    check(total >= 2, `the demo library shows its files (${total})`);
    const bar = page.locator('#file-folders');

    const chips = () =>
      bar
        .locator('.fo-chip')
        .evaluateAll(els => els.map(e => e.textContent.replace(/\s+/g, ' ').trim()));

    const chipsAre = async want => {
      const t = Date.now();
      while (Date.now() - t < 6000) {
        if ((await chips()).join('|') === want) return true;
        await sleep(100);
      }
      return false;
    };

    check(await bar.locator('[data-fo-new]').isVisible(), 'the folder bar offers New folder');

    await bar.locator('[data-fo-new]').click();
    await page.fill('#fo-name', 'Demo box');
    await page.keyboard.press('Enter');
    check(
      await chipsAre(`All files ${total}|Demo box 0|No folder ${total}`),
      `a new folder shows with no files (${JSON.stringify(await chips())})`
    );

    await bar.locator('[data-fo-all]').click(); // a new folder opens on itself, and it is empty
    await cards.first().click();
    const pick = page.locator('#fd-folder-pick');

    await pick.waitFor({ state: 'visible', timeout: 15000 });
    await pick.selectOption({ label: 'Demo box' });
    check(
      await chipsAre(`All files ${total}|Demo box 1|No folder ${total - 1}`),
      `a file put in the folder is counted there (${JSON.stringify(await chips())})`
    );
    check(
      (await page.locator('#fd-folder-pick').inputValue()) === 'Demo box',
      "the file's panel shows its folder"
    );

    await page
      .locator('#fd-close, [data-fd-close], .fd-back')
      .first()
      .click({ timeout: 3000 })
      .catch(() => page.keyboard.press('Escape'));
    await bar.locator('[data-fo-name="Demo box"]').click();
    check((await cards.count()) === 1, `the folder shows only its file (${await cards.count()})`);
    await bar.locator('[data-fo-rename]').click();
    await page.fill('#fo-name', 'Demo shelf');
    await page.keyboard.press('Enter');
    check(
      await chipsAre(`All files ${total}|Demo shelf 1|No folder ${total - 1}`),
      `a renamed folder keeps its file (${JSON.stringify(await chips())})`
    );

    // A name that differs only in capitals opens the folder that exists, as the real server does; renaming onto a taken name is refused.
    await bar.locator('[data-fo-new]').click();
    await page.fill('#fo-name', 'demo SHELF');
    await page.keyboard.press('Enter');
    check(
      await chipsAre(`All files ${total}|Demo shelf 1|No folder ${total - 1}`),
      `a name that differs only in capitals makes no second folder (${JSON.stringify(await chips())})`
    );
    await bar.locator('[data-fo-new]').click();
    await page.fill('#fo-name', 'Spare box');
    await page.keyboard.press('Enter');
    check(
      await chipsAre(`All files ${total}|Demo shelf 1|Spare box 0|No folder ${total - 1}`),
      `a second folder shows (${JSON.stringify(await chips())})`
    );
    await bar.locator('[data-fo-rename]').click();
    await page.fill('#fo-name', 'demo SHELF');
    await page.keyboard.press('Enter');
    await page
      .waitForFunction(
        () => {
          const m = document.getElementById('fo-msg');
          return m && m.textContent.trim();
        },
        null,
        { timeout: 8000 }
      )
      .catch(() => {});

    const refusal = await page
      .locator('#fo-msg')
      .innerText()
      .catch(() => '');

    check(
      /already a folder called Demo shelf/i.test(refusal),
      `renaming onto a taken name is refused in words (${refusal})`
    );
    await page.keyboard.press('Escape');
    await bar.locator('[data-fo-delete]').click();
    await bar.locator('[data-fo-delete-yes]').click();
    check(
      await chipsAre(`All files ${total}|Demo shelf 1|No folder ${total - 1}`),
      `the empty folder is deleted (${JSON.stringify(await chips())})`
    );

    await bar.locator('[data-fo-name="Demo shelf"]').click();
    await bar.locator('[data-fo-delete]').click();
    await bar.locator('[data-fo-delete-yes]').click();
    check(
      (await chipsAre(`All files ${total}`)) ||
        (await chipsAre(`All files ${total}|No folder ${total}`)),
      `deleting the folder keeps every file (${JSON.stringify(await chips())})`
    );
    check((await cards.count()) === total, `every file is shown again (${await cards.count()})`);
    check(
      problems.length === 0,
      `no script errors${problems.length ? ': ' + problems.join(' | ').slice(0, 300) : ''}`
    );
  } finally {
    await browser.close();
    server.close();
  }

  console.log(
    failures.length ? `\n${failures.length} check(s) failed` : '\nAll demo folder checks passed'
  );
  process.exit(failures.length ? 1 : 0);
})().catch(e => {
  console.error(e);
  server.close();
  process.exit(1);
});

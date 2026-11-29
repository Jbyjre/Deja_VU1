#!/usr/bin/env node
/* The "Colours on the U1's heads" panel in Files (workshop-part4.js renderColours), in a real browser.
 *
 *   node tools/colour-plan-check.js [--shots <folder>]
 *   node tools/colour-plan-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder and puts a five-colour project (the same one
 * tests/test_colour_map.py builds: five colours used, four heads) into the library. Then it checks what the panel says when
 * colours have to share a head: how many colours the model uses against the heads, and for each colour that prints as another one how
 * different the two look, in words, which changes as the person picks other heads. Prints one line per check; exits 0 only when all
 * passed. tests/test_colour_plan_browser.py runs it. It never contacts a printer.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, spawnSync } = require('child_process');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { if (process.argv.includes('--probe')) process.exit(1); throw e; }

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const shotsAt = args.indexOf('--shots') >= 0 ? args[args.indexOf('--shots') + 1] : null;
if (shotsAt) fs.mkdirSync(shotsAt, { recursive: true });
const failures = [];
const check = (ok, text) => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`); if (!ok) failures.push(text); };
const sleep = ms => new Promise(r => setTimeout(r, ms));

const freePort = () => new Promise((resolve, reject) => {
  const s = net.createServer();
  s.once('error', reject);
  s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
});
const get = url => new Promise((resolve, reject) => {
  http.get(url, res => { res.resume(); res.on('end', () => resolve(res.statusCode)); }).on('error', reject);
});

async function main() {
  if (args.includes('--probe')) {
    try { const b = await chromium.launch({ args: ['--no-sandbox'] }); await b.close(); process.exit(0); } catch (e) { process.exit(1); }
  }
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-colourplan-'));
  const made = spawnSync('python3', ['-c',
    'import sys; sys.path.insert(0, "tests"); from test_colour_map import five_colour_project as p; sys.stdout.buffer.write(p())'],
  { cwd: ROOT, maxBuffer: 1 << 24 });
  if (made.status !== 0) throw new Error('could not build the test project: ' + made.stderr);

  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], { cwd: ROOT, stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' } });
  const base = 'http://127.0.0.1:' + port;
  let up = false;
  for (let i = 0; i < 100 && !up; i++) { try { up = (await get(base + '/api/health')) === 200; } catch (e) { await sleep(200); } }
  if (!up) { server.kill(); throw new Error('the server did not answer'); }
  // The library lists a file only when it came in through the upload route, as a person's drop does.
  const upload = await fetch(base + '/api/files/upload?name=five-colours.3mf', { method: 'POST', body: made.stdout, headers: { Origin: base } });
  if (!upload.ok) { server.kill(); throw new Error('the test project was not accepted: ' + upload.status + ' ' + await upload.text()); }
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  try {
    const errors = [];
    for (const [width, label] of [[1366, 'desktop'], [390, 'phone']]) {
      const context = await browser.newContext({ viewport: { width, height: width > 500 ? 900 : 844 }, reducedMotion: 'reduce', serviceWorkers: 'block' });
      const page = await context.newPage();
      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      await page.addInitScript(() => { try { localStorage.setItem('dejavu1.setup-seen', '1'); } catch (e) { /* no storage */ } });
      await page.goto(base + '/?nointro', { waitUntil: 'load' });
      await page.waitForFunction(() => typeof Workshop !== 'undefined' && Workshop.openFile, null, { timeout: 30000 });
      await page.evaluate(() => { location.hash = '#/files'; });
      await page.locator('#tab-files').waitFor({ state: 'visible', timeout: 20000 });
      await page.evaluate(async () => { await Workshop.loadFiles(); Workshop.openFile('five-colours.3mf'); });
      const panel = page.locator('.cm');
      const shown = await panel.first().waitFor({ timeout: 20000 }).then(() => true, () => false);
      check(shown, `${label}: the colours panel opens for a five-colour project`);
      if (!shown) {
        console.log('      the file panel says: ' + JSON.stringify(await page.evaluate(() => { const d = document.getElementById('file-detail'); return d ? (d.hidden ? 'hidden: ' : '') + d.innerText.replace(/\s+/g, ' ').slice(0, 400) : 'no file panel'; })));
        await context.close();
        continue;
      }
      await panel.first().scrollIntoViewIfNeeded();

      const over = (await page.locator('.cm-over').innerText().catch(() => '')).trim();
      check(over === '5 colours are used and the U1 has 4 heads, so some colours share a head.', `${label}: it says five colours need to share four heads`);

      let merges = await page.locator('.cm-merges li').allInnerTexts();
      check(merges.length === 1 && merges[0] === 'Filament 4 (dark blue) will print as filament 3 (dark blue): a visible difference.',
        `${label}: the suggested grouping says what sharing costs (blue and navy: a visible difference)`);
      check(await page.locator('.cm-merges li.is-near').count() === 1, `${label}: the line carries the "near" level for its dot`);
      if (shotsAt) await panel.first().screenshot({ path: path.join(shotsAt, `colour-plan-${label}-suggested.png`) });

      // Filament 2 (red) onto head 1 beside filament 1 (white): the head prints the colour painted most (red), so white is the one that changes: a big difference.
      await page.locator('select[data-i="1"]').selectOption('0');
      merges = await page.locator('.cm-merges li').allInnerTexts();
      check(merges.some(t => t === 'Filament 1 (white) will print as filament 2 (red): a big difference.')
        && await page.locator('.cm-merges li.is-far').count() === 1, `${label}: choosing another head updates the cost at once (white onto red: a big difference)`);
      if (shotsAt) await panel.first().screenshot({ path: path.join(shotsAt, `colour-plan-${label}-far.png`) });

      // Green (filament 5) onto head 1 as well: a second cost line joins the first, and heads 2 and 4 are left with nothing.
      await page.locator('select[data-i="4"]').selectOption('0');
      merges = await page.locator('.cm-merges li').allInnerTexts();
      check(merges.length === 3 && await page.locator('.cm-merges li.is-near').count() === 1 && await page.locator('.cm-merges li.is-far').count() === 2,
        `${label}: every change adds or removes its own line (now two big differences and one visible one)`);
      check(await page.locator('.cm-headcard.is-idle').count() === 2, `${label}: the two heads nothing goes to read as not used`);

      // The grouping button brings the suggestion back.
      await page.locator('[data-cm="suggest"]').click();
      merges = await page.locator('.cm-merges li').allInnerTexts();
      check(merges.length === 1 && /filament 4 \(dark blue\)/i.test(merges[0]), `${label}: "Group alike colours" brings the suggested grouping and its cost back`);

      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      check(overflow <= 0, `${label}: no sideways scroll`);
      await context.close();
    }
    check(errors.length === 0, 'no script errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''));
  } finally {
    await browser.close();
    server.kill();
  }
  if (failures.length) { console.log(`\n${failures.length} check(s) failed`); process.exit(1); }
  console.log('\nAll colour plan checks passed');
}
main().catch(e => { console.error(e); process.exit(1); });

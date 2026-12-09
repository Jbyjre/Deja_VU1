#!/usr/bin/env node
/*
 * The Printers screen's camera pictures and wall of cameras (COCKPIT.2) in a real browser.
 *
 * It adds a stand-in Moonraker printer (tests/fake_moonraker_serve.py), then turns on demo data for three more, and checks that every
 * printer card has a picture area; that a real picture is drawn at its own shape and a drawn demo picture is called a demo picture;
 * that pressing the picture opens that printer's screen; that the Wall lays the pictures out large with a progress bar, a state and the
 * heads under each, in one column on a phone; that the layout and the pictures switch are remembered; that nothing is asked for while
 * pictures are off, the screen is hidden or the page is the recording; that a camera that cannot start says why in the server's words
 * and a switched-off Camera module is named; that no more than three pictures are ever on their way at once; and that the words
 * read in light and dark. Needs Node, Playwright for Node and a Chromium.
 *
 *   node tools/wall-check.js [--shots <folder>]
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
const check = (ok, text) => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`); if (!ok) failures.push(text); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const freePort = () => new Promise((resolve, reject) => {
  const s = net.createServer(); s.once('error', reject);
  s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
});
const call = (port, method, route, body) => new Promise((resolve, reject) => {
  const data = body === undefined ? null : JSON.stringify(body);
  const req = http.request({ host: '127.0.0.1', port, path: route, method, headers: { Host: `localhost:${port}`,
    ...(data ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) } : {}) } }, res => {
    const chunks = []; res.on('data', c => chunks.push(c));
    res.on('end', () => { const text = Buffer.concat(chunks).toString('utf8'); let json = null; try { json = JSON.parse(text); } catch (e) { /* not JSON */ } resolve({ status: res.statusCode, json }); });
  });
  req.on('error', reject); if (data) req.write(data); req.end();
});
const waitUp = async port => { for (let i = 0; i < 120; i++) { try { if ((await call(port, 'GET', '/api/health')).status === 200) return; } catch (e) { /* not yet */ } await sleep(200); } throw new Error('the server did not answer'); };
const startApp = async data => {
  const port = await freePort();
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], { cwd: ROOT, stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' } });
  await waitUp(port);
  return { port, child };
};
const startPrinter = () => new Promise((resolve, reject) => {
  const child = spawn('python3', [path.join(ROOT, 'tests', 'fake_moonraker_serve.py'), '0.01'], { cwd: ROOT, stdio: ['pipe', 'pipe', 'ignore'] });
  child.stdout.once('data', d => resolve({ child, url: String(d).trim() }));
  child.once('error', reject);
});
async function waitFor(fn, ms = 20000, every = 250) { const end = Date.now() + ms; let v; while (Date.now() < end) { v = await fn(); if (v) return v; await sleep(every); } return v; }

async function main() {
  if (args.includes('--probe')) {
    try { const b = await chromium.launch({ executablePath: process.env.DEJAVU_BROWSER || undefined, args: ['--no-sandbox'] }); await b.close(); process.exit(0); } catch (e) { process.exit(1); }
  }
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-wall-'));
  const app = await startApp(data);
  const printer = await startPrinter();
  const browser = await chromium.launch({ executablePath: process.env.DEJAVU_BROWSER || undefined, args: ['--no-sandbox'] });
  const seen = [];
  const base = `http://localhost:${app.port}`;
  try {
    const context = await browser.newContext({ viewport: { width: 1366, height: 900 }, reducedMotion: 'reduce', serviceWorkers: 'block' });
    const page = await context.newPage();
    page.on('pageerror', e => seen.push(`script error: ${e.message}`));
    // A camera that cannot answer is a failed request the browser logs by itself (the check makes some on purpose), and the stand-in
    // printer has no time-lapse folder to list: those answers are not script errors, every other failed load is.
    page.on('console', m => { if (m.type() === 'error' && !/status of (400|403|404)|favicon/.test(m.text()) && !(/status of \d+/.test(m.text()) && /\/api\/(camera\/snapshot|timelapse\/printer)/.test(m.location().url || ''))) seen.push(m.text().slice(0, 140) + ' @ ' + (m.location().url || '').replace(/^https?:\/\/[^/]+/, '').slice(0, 80)); });
    await page.addInitScript(() => { try { localStorage.setItem('dejavu1.setup-seen', '1'); localStorage.setItem('dejavu1.pref.theme', 'light'); } catch (e) { /* no storage */ } });

    // Every picture request is counted, timed and (for a printer) answered from here when a scenario says so.
    const asked = [];
    const answers = {};
    let inflight = 0;
    let top = 0;
    await page.route('**/api/camera/snapshot*', async route => {
      const url = new URL(route.request().url());
      const id = url.searchParams.get('printer');
      asked.push({ at: Date.now(), id });
      inflight++; top = Math.max(top, inflight);
      try {
        if (answers[id]) return await route.fulfill(answers[id]);
        const reply = await route.fetch();
        await route.fulfill({ response: reply });
      } catch (e) { await route.abort().catch(() => {}); } finally { inflight--; }
    });
    const since = t => asked.filter(a => a.at >= t);

    // A 640 x 360 picture, so a tile has to take its shape from the picture (the demo's drawings have their own shape).
    await page.goto(`${base}/?nointro`, { waitUntil: 'load' });
    await page.waitForFunction(() => typeof Workshop !== 'undefined' && typeof Wall !== 'undefined', null, { timeout: 30000 });
    const png = Buffer.from((await page.evaluate(() => {
      const c = document.createElement('canvas'); c.width = 640; c.height = 360;
      const g = c.getContext('2d'); g.fillStyle = '#2d6a4f'; g.fillRect(0, 0, 640, 360); g.fillStyle = '#f4a261'; g.fillRect(200, 80, 240, 200);
      return c.toDataURL('image/png').split(',')[1];
    })), 'base64');

    // ---- a real (stand-in) printer: its card has a picture area and says what the camera did ----
    const added = await call(app.port, 'POST', '/api/fleet/registry', { name: 'Kitchen U1', moonraker_url: printer.url });
    check(added.status === 200, `the stand-in printer was added (${added.status})`);
    const realId = added.json && added.json.id;
    await page.goto(`${base}/?nointro#/printers`, { waitUntil: 'load' });
    await page.waitForFunction(() => typeof Wall !== 'undefined', null, { timeout: 30000 });
    await page.locator(`.fleet-card[data-printer="${realId}"]`).waitFor({ timeout: 40000 });
    check(await page.locator(`.fleet-card[data-printer="${realId}"] .fc-cam`).count() === 1, 'a real printer\'s card has a picture area');
    const realState = await waitFor(() => page.evaluate(id => { const el = document.querySelector(`.fc-cam[data-cam="${id}"]`); return el && el.dataset.camState !== 'waiting' ? { state: el.dataset.camState, text: el.textContent.trim() } : null; }, realId), 30000);
    console.log('      (the stand-in printer\'s camera area reads: ' + JSON.stringify(realState) + ')');
    check(!!realState && !!realState.text && /^(error|lost|live|old|module)$/.test(realState.state), 'a real printer with no camera says in words why there is no picture, and does not pretend to have one');
    check(await page.locator('.fc-cam[data-cam="' + realId + '"] .fc-cam-img').isHidden() || await page.$eval('.fc-cam[data-cam="' + realId + '"] .fc-cam-img', i => i.naturalWidth > 0), 'no broken picture is drawn: either nothing, or a picture that really loaded');

    // ---- demo data: three more printers, drawn pictures ----
    await page.evaluate(() => { const t = document.getElementById('demo-toggle'); if (t && !t.checked) t.click(); });
    await page.waitForFunction(() => document.querySelectorAll('#fleet-grid .fleet-card').length >= 3, null, { timeout: 30000 });
    const allIds = await page.$$eval('#fleet-grid .fleet-card', cards => cards.map(c => c.dataset.printer));
    const demoIds = allIds.filter(id => id !== realId);
    check(demoIds.length >= 3, `demo data shows its printers (${demoIds.length}) beside the stand-in`);
    // A picture is only asked for while its tile is on screen, so look at each one in turn, as a person scrolling would.
    for (const id of allIds) await page.locator(`.fc-cam[data-cam="${id}"]`).scrollIntoViewIfNeeded();
    await page.waitForFunction(() => [...document.querySelectorAll('.fc-cam')].every(el => el.classList.contains('has-picture')), null, { timeout: 30000 }).catch(() => {});
    const states = (await page.$$eval('.fc-cam', els => els.map(el => ({ id: el.dataset.cam, state: el.dataset.camState, has: el.classList.contains('has-picture'), tag: (el.querySelector('.fc-cam-tag') || {}).textContent })))).filter(x => x.id !== realId);
    check(states.length >= 3 && states.every(s => s.has && s.state === 'demo' && s.tag === 'Demo picture, not a photo'), 'every demo printer shows its picture, called a demo picture and not a photo' + (states.some(s => s.state !== 'demo') ? ' ' + JSON.stringify(states) : ''));
    const askedIds = new Set(asked.map(a => a.id));
    check(allIds.every(id => askedIds.has(id)), 'each printer\'s picture was asked for by its own id');
    const swatch = await page.$eval(`.fc-cam[data-cam="${demoIds[0]}"] .fc-cam-img`, img => ({ src: img.src.slice(0, 5), shown: !img.hidden, w: img.getBoundingClientRect().width }));
    check(swatch.src === 'blob:' && swatch.shown && swatch.w > 150, 'the picture is a loaded image at a usable size, not a link that was left unfetched');

    // ---- a real photograph at its own shape ----
    const first = demoIds[0];
    answers[first] = { status: 200, contentType: 'image/png', body: png };
    await page.locator(`.fc-cam[data-cam="${first}"]`).scrollIntoViewIfNeeded();
    await page.waitForFunction(id => { const el = document.querySelector(`.fc-cam[data-cam="${id}"]`); return el && el.dataset.camState === 'live'; }, first, { timeout: 15000 });
    const ratios = id => page.$eval(`.fc-cam[data-cam="${id}"]`, el => { const r = el.getBoundingClientRect(); const i = el.querySelector('img'); return { tile: r.width / r.height, own: i.naturalWidth / i.naturalHeight }; });
    const shape = await ratios(first);
    const other = await ratios(demoIds[1]);
    check(Math.abs(shape.tile - 16 / 9) < 0.06 && Math.abs(other.tile - other.own) < 0.06 && Math.abs(shape.tile - other.tile) > 0.2,
      `a picture takes its own shape: 16:9 for the photograph (${shape.tile.toFixed(2)}), ${other.own.toFixed(2)} for a demo drawing (${other.tile.toFixed(2)})`);
    if (Math.abs(shape.tile - 16 / 9) >= 0.06) console.log('      ' + JSON.stringify(await page.$$eval('.fc-cam', els => els.map(el => ({ id: el.dataset.cam, ar: el.style.getPropertyValue('--cam-ar'), st: el.dataset.camState, r: +(el.getBoundingClientRect().width / el.getBoundingClientRect().height).toFixed(2), css: getComputedStyle(el).aspectRatio })))));
    check(/^Picture (just now|\d+ s ago)$/.test(await page.$eval(`.fc-cam[data-cam="${first}"] .fc-cam-tag`, t => t.textContent)), 'a fresh photograph is labelled with its age');

    // ---- half a frame: the last good picture stays on show and is not called new ----
    answers[first] = { status: 200, contentType: 'image/jpeg', body: Buffer.from('half a frame') };
    await sleep(7500);
    const kept = await page.$eval(`.fc-cam[data-cam="${first}"]`, el => { const i = el.querySelector('img'); return { shown: !i.hidden && i.naturalWidth > 0, tag: el.querySelector('.fc-cam-tag').textContent, has: el.classList.contains('has-picture') }; });
    check(kept.shown && kept.has && /^Picture \d+ s ago$/.test(kept.tag), `a frame that cannot be read leaves the last good picture, labelled with its real age (${kept.tag})`);
    answers[first] = { status: 200, contentType: 'image/png', body: png };

    // ---- one press opens that printer ----
    await page.locator(`.fc-cam[data-cam="${first}"]`).click();
    await page.waitForFunction(id => currentPrinter === id && !document.getElementById('tab-control').hidden, first, { timeout: 15000 });
    check(true, 'pressing a printer\'s picture opens that printer\'s own screen');
    await page.evaluate(() => { location.hash = '#/printers'; });
    await page.locator(`.fc-cam[data-cam="${first}"]`).waitFor({ timeout: 15000 });

    // ---- the wall ----
    await page.locator('[data-fw-view="wall"]').click();
    check(await page.locator('#fleet-grid.is-wall').count() === 1 && await page.locator('[data-fw-view="wall"]').getAttribute('aria-pressed') === 'true', 'the Wall of cameras switch lays the grid out as a wall');
    const wall = await page.evaluate(() => {
      const g = document.getElementById('fleet-grid');
      const cols = getComputedStyle(g).gridTemplateColumns.split(' ').length;
      const card = g.querySelector('.fleet-card');
      const hidden = ['.fc-ring', '.fc-temps', '.fc-foot'].map(s => getComputedStyle(card.querySelector(s)).display);
      const bars = [...g.querySelectorAll('.fw-bar')].filter(b => !b.hidden && getComputedStyle(b).display !== 'none');
      const widths = [...g.querySelectorAll('.fc-cam')].map(el => Math.round(el.getBoundingClientRect().width));
      const camTop = card.querySelector('.fc-cam').getBoundingClientRect().top;
      const headTop = card.querySelector('.fc-head').getBoundingClientRect().top;
      return { cols, hidden, bars: bars.length, barNow: bars[0] && bars[0].getAttribute('aria-valuenow'), widths, pictureFirst: camTop < headTop, over: document.documentElement.scrollWidth - innerWidth };
    });
    check(wall.cols >= 3 && Math.min(...wall.widths) >= 300, `at 1366 px the wall has ${wall.cols} columns and pictures at least 300 px wide (${wall.widths.join(', ')})`);
    check(wall.hidden.every(d => d === 'none'), 'in the wall the ring, the temperatures and the Open printer row give way to the picture');
    check(wall.bars >= 1 && /^\d+$/.test(wall.barNow || ''), `a printing printer shows a progress bar with its percent (${wall.barNow})`);
    check(wall.pictureFirst, 'the picture is drawn first in a tile and the name and state under it');
    check(wall.over <= 1, 'the wall adds nothing wider than the window');
    if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'wall-1366.png') });

    await page.reload({ waitUntil: 'load' });
    await page.locator('#fleet-grid.is-wall').waitFor({ timeout: 30000 });
    check(await page.locator('#fw-pictures').isChecked() && await page.locator('#fleet-grid.is-wall').count() === 1, 'the layout is remembered after a reload');

    // ---- the rhythm: asking at a steady pace, never more than three at once ----
    await page.waitForFunction(() => [...document.querySelectorAll('.fc-cam')].some(el => el.classList.contains('has-picture')), null, { timeout: 30000 });
    let mark = Date.now();
    await sleep(9000);
    const n = since(mark).length;
    check(n >= 4 && n <= 4 * Math.max(3, demoIds.length + 1), `over 9 seconds ${n} pictures were asked for: a steady pace, not a flood and not a stall`);
    check(top <= 3, `never more than three pictures were on their way at once (${top})`);

    // ---- switching the pictures off, hiding the screen and the recording ask for nothing ----
    await page.locator('#fw-pictures').uncheck();
    await sleep(800);
    mark = Date.now();
    await sleep(5000);
    check(since(mark).length === 0, 'with Camera pictures off nothing is asked for');
    check(/Camera pictures are off\./.test(await page.locator('.fc-cam .fc-cam-note').first().innerText()), 'each tile says the pictures are off');
    check(await page.locator('.fc-cam.has-picture').count() === 0, 'the held pictures are dropped when the pictures are switched off');
    mark = Date.now() - 50;
    await page.locator('#fw-pictures').check();
    await page.waitForFunction(() => [...document.querySelectorAll('.fc-cam')].some(el => el.classList.contains('has-picture')), null, { timeout: 15000 });
    check(since(mark).length >= 1, 'switching them on again brings the pictures back');
    await page.evaluate(() => { location.hash = '#/settings'; });
    await sleep(1200);
    mark = Date.now();
    await sleep(5000);
    check(since(mark).length === 0, 'while another screen is open no picture is asked for');
    await page.evaluate(() => { location.hash = '#/printers'; });
    mark = Date.now();
    await waitFor(async () => since(mark).length >= 1, 10000, 300);
    check(since(mark).length >= 1, 'coming back to the printers asks again');
    await page.evaluate(() => { tour.on = true; });
    await sleep(1500);
    mark = Date.now();
    await sleep(4500);
    check(since(mark).length === 0 && /online demo is a recording/.test(await page.locator('.fc-cam .fc-cam-note').first().innerText()), 'the online demo is a recording: no picture is asked for and the tile says why');
    await page.evaluate(() => { tour.on = false; });

    // ---- failures in words ----
    const bad = demoIds[1];
    answers[bad] = { status: 400, contentType: 'application/json', body: JSON.stringify({ error: 'The printer is not connected. Check its address and power' }) };
    await page.reload({ waitUntil: 'load' });
    await page.locator(`.fc-cam[data-cam="${bad}"]`).waitFor({ timeout: 30000 });
    await page.waitForFunction(id => { const el = document.querySelector(`.fc-cam[data-cam="${id}"]`); return el && el.dataset.camState === 'error'; }, bad, { timeout: 20000 });
    check(/The printer is not connected\. Check its address and power/.test(await page.locator(`.fc-cam[data-cam="${bad}"] .fc-cam-note`).innerText()), 'a camera that cannot start shows the server\'s own words in its tile');
    check(await page.locator(`.fc-cam[data-cam="${demoIds[2]}"].has-picture`).count() === 1 || await page.locator(`.fc-cam[data-cam="${demoIds[2]}"]`).evaluate(el => el.dataset.camState) !== 'error', 'one printer\'s failure does not spoil the others\' pictures');
    delete answers[bad];
    delete answers[first];
    await call(app.port, 'POST', '/api/modules/camera/toggle', { enabled: false });
    const named = await waitFor(() => page.evaluate(() => [...document.querySelectorAll('.fc-cam')].every(el => el.dataset.camState === 'module')), 25000, 500);
    if (!named) console.log('      ' + JSON.stringify(await page.$$eval('.fc-cam', els => els.map(el => ({ id: el.dataset.cam, st: el.dataset.camState, t: el.textContent.trim().slice(0, 60) })))));
    check(!!named && /Camera module is switched off/.test(await page.locator('.fc-cam .fc-cam-note').first().innerText()), 'a switched-off Camera module is named in every tile');
    await call(app.port, 'POST', '/api/modules/camera/toggle', { enabled: true });
    await page.reload({ waitUntil: 'load' });
    await page.waitForFunction(() => [...document.querySelectorAll('.fc-cam')].some(el => el.classList.contains('has-picture')), null, { timeout: 30000 });
    check(true, 'with the module back on the pictures return');

    // ---- the colours and words, on a phone and in the dark ----
    const fit = () => page.evaluate(() => {
      const small = [...document.querySelectorAll('#tab-fleet button, #tab-fleet input, #tab-fleet label.fw-pics')].filter(el => el.offsetParent).map(el => {
        const r = el.getBoundingClientRect(); return (r.height < 24 || r.width < 24) && el.type !== 'checkbox' ? (el.textContent || el.id).trim().slice(0, 30) : null; }).filter(Boolean);
      const cols = getComputedStyle(document.getElementById('fleet-grid')).gridTemplateColumns.split(' ').length;
      const tags = [...document.querySelectorAll('.fc-cam-tag:not([hidden])')].filter(t => t.scrollWidth > t.clientWidth + 1).length;
      return { small, cols, over: document.documentElement.scrollWidth - innerWidth, tags };
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await sleep(700);
    const phone = await fit();
    check(phone.cols === 1 && phone.over <= 1, `on a 390 px screen the wall is one column and nothing is wider than the window (${phone.cols} column, ${phone.over} px over)`);
    check(phone.small.length === 0, `every control on the screen is at least 24 px both ways${phone.small.length ? ' (' + phone.small.join(', ') + ')' : ''}`);
    if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'wall-390.png') });
    await page.locator('[data-fw-view="cards"]').click();
    await sleep(500);
    const cards = await fit();
    check(cards.over <= 1, 'the cards layout with pictures fits a phone too');
    if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'cards-390.png') });
    await page.setViewportSize({ width: 1366, height: 900 });
    await page.locator('[data-fw-view="wall"]').click();
    await page.evaluate(() => DVTheme.set('dark'));
    await sleep(800);
    const ink = await page.evaluate(() => {
      const c = document.createElement('canvas'); c.width = c.height = 1; const g = c.getContext('2d', { willReadFrequently: true });
      const px = css => { g.clearRect(0, 0, 1, 1); g.fillStyle = css; g.fillRect(0, 0, 1, 1); const d = g.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
      const lum = ([r, gg, b]) => [r, gg, b].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
      const solid = el => { let base = [0, 0, 0]; const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e); for (const e of chain.reverse()) { const c2 = px(getComputedStyle(e).backgroundColor); if (c2[3] > 0) base = [0, 1, 2].map(i => c2[i] * c2[3] + base[i] * (1 - c2[3])); } return base; };
      const ratio = el => { const a = lum(px(getComputedStyle(el).color)), b = lum(solid(el)); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); };
      const out = {};
      const tag = document.querySelector('.fc-cam-tag:not([hidden])'); if (tag) out.tag = ratio(tag);
      const name = document.querySelector('.fleet-card .fc-name'); if (name) out.name = ratio(name);
      const pics = document.querySelector('.fw-pics span'); if (pics) out.pics = ratio(pics);
      return out;
    });
    check(Object.values(ink).length >= 2 && Object.values(ink).every(v => v >= 4.5), `in the dark look the labels read at 4.5:1 or better (${Object.entries(ink).map(([k, v]) => `${k} ${v.toFixed(1)}`).join(', ')})`);
    if (shotsAt) await page.screenshot({ path: path.join(shotsAt, 'wall-1366-dark.png') });

    // ---- the public demo: frontend/ served as plain files, no server behind it, so the page plays its recording ----
    {
      const staticPort = await freePort();
      const staticServer = spawn('python3', ['-m', 'http.server', String(staticPort), '--bind', '127.0.0.1', '--directory', path.join(ROOT, 'frontend')], { stdio: 'ignore' });
      try {
        for (let i = 0; i < 50; i++) { try { if ((await call(staticPort, 'GET', '/welcome.html')).status === 200) break; } catch (e) { /* not yet */ } await sleep(100); }
        const demoPage = await context.newPage();
        const picturesAsked = [];
        demoPage.on('request', r => { if (/\/api\/camera\//.test(r.url())) picturesAsked.push(r.url()); });
        demoPage.on('pageerror', e => seen.push(`demo script error: ${e.message}`));
        await demoPage.goto(`http://127.0.0.1:${staticPort}/?demo&nointro#/printers`, { waitUntil: 'load' });
        await demoPage.waitForFunction(() => document.querySelectorAll('#fleet-grid .fc-cam').length >= 1, null, { timeout: 30000 });
        await sleep(3500);
        const note = await demoPage.locator('.fc-cam .fc-cam-note').first().innerText();
        check(/online demo is a recording/.test(note) && picturesAsked.length === 0, 'the online demo shows each printer with a note that it is a recording and asks for no camera picture');
        const strip = await demoPage.$$eval('.fc-cam', els => els.map(el => Math.round(el.getBoundingClientRect().height)));
        check(strip.length >= 3 && Math.max(...strip) <= 120, `in the recording the note is a slim strip, not an empty picture box (${strip.join(', ')} px high)`);
        if (shotsAt) await demoPage.screenshot({ path: path.join(shotsAt, 'demo-static.png') });
        await demoPage.close();
      } finally { try { staticServer.kill(); } catch (e) { /* gone */ } }
    }

    check(seen.length === 0, 'no script or console errors' + (seen.length ? ': ' + seen.slice(0, 3).join(' | ') : ''));
    await context.close();
  } finally {
    await browser.close();
    for (const c of [app.child, printer.child]) { try { c.kill(); } catch (e) { /* gone */ } }
  }
  if (failures.length) { console.log(`\n${failures.length} wall check(s) failed`); process.exit(1); }
  console.log('\nAll wall checks passed');
}
main().catch(e => { console.error(e); process.exit(1); });

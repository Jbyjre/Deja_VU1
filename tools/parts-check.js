#!/usr/bin/env node
/* The Parts card on the AI screen (frontend/parts.js, backend/part_versions.py), in a real browser.
 *
 *   node tools/parts-check.js                   every check
 *   node tools/parts-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/parts-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder. A part is made the way the assistant makes one (its own shape, edit and hole
 * functions), a second part is a model with a gap in its shell, and a stand-in local AI is marked as connected, so the AI screen shows the card.
 * No AI is ever asked anything: the chat route is answered by the check. tests/test_parts_browser.py runs it.
 *
 *   card       the parts, the versions (newest first), the size, volume, weight and shell for each, the 3D view drawing the model
 *   weight     changing the material changes the weight by that material's density
 *   go back    "Build on this version" moves the mark and the server remembers it; nothing is deleted
 *   shell      a model with a gap says so, in the badge and in words
 *   ask        a change asked for on the card reaches the assistant with the part and version named, and the card travels as context
 *   slicer     Open in Slicer puts that version's file on the plate
 *   keep       Rename and Forget change the list only; the files stay in the library
 *   start      a library model becomes version 1 of a new part
 *   chat       the chat's model card names the version and offers See it in 3D and Open in Slicer
 *   phone      at 390 px the card fits and nothing scrolls sideways; light and dark are both readable
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const flag = name => args.includes(name);

const opt = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

const sleep = ms => new Promise(r => setTimeout(r, ms));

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

const getJSON = async url => JSON.parse((await get(url)).body);

/* What the assistant would have left behind: a bracket made, made taller, then drilled (three versions of one part), a box with its lid missing
 * (a part whose shell has gaps) and a closed cube that is only a library file. Python, because the real functions make them. */
const SEED = `
import os, sys, time
sys.path.insert(0, os.path.join(sys.argv[1], 'backend'))
import ai_assistant, ai_providers, file_library, mesh_tools, part_versions, storage
ai_providers.save_key('ollama', '', 'http://127.0.0.1:9')
storage.save_json(ai_assistant._SETTINGS_PATH, {'provider': 'ollama', 'tested': {'ollama': 1}})
def cube(s, skip=()):
    v = [(0,0,0),(s,0,0),(s,s,0),(0,s,0),(0,0,s),(s,0,s),(s,s,s),(0,s,s)]
    f = [(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    return [tuple(v[i] for i in t) for n, t in enumerate(f) if n not in skip]
file_library.save('open-box.stl', mesh_tools.to_binary_stl(cube(20, skip=(2, 3))), origin='upload')
part_versions.start('open-box.stl', 'open box')
file_library.save('plain-cube.stl', mesh_tools.to_binary_stl(cube(15)), origin='upload')
time.sleep(1.2)
v1 = ai_assistant._make_shape('box', width=40, depth=20, height=10, name='bracket')
v2 = ai_assistant._edit_model(v1['saved_as'], scale=2)
v3 = ai_assistant._cut_holes(v2['saved_as'], [{'x': 20, 'y': 20, 'diameter': 6}])
print(v1['saved_as'], v2['saved_as'], v3['saved_as'])
`;

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-parts-'));
  const data = path.join(tmp, 'data');
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: data,
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0'
  };
  const files = execFileSync('python3', ['-c', SEED, ROOT], { env, cwd: ROOT })
    .toString()
    .trim()
    .split(/\s+/);
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child, tmp, files };
    } catch (e) {
      /* not up yet */
    }

    await sleep(200);
  }

  child.kill();
  throw new Error('The server did not answer /api/health within 20 seconds');
}

const results = { passed: 0, failed: [] };

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (ok) results.passed++;
  else results.failed.push(what);
};

/* One browser window on the AI screen. `sent` collects what the page sends to the assistant; the assistant's route is answered here. */
async function openPage(browser, base, size, dark, thread) {
  const context = await browser.newContext({ viewport: size, serviceWorkers: 'block' });
  await context.addInitScript(d => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      localStorage.setItem('dejavu1.printer', 'u1-studio');
      if (d) localStorage.setItem('dejavu1.pref.theme', 'dark');
    } catch (e) {
      /* no storage */
    }
  }, !!dark);
  const page = await context.newPage();
  const errors = [];
  const sent = [];

  page.on('pageerror', e => errors.push(String(e && e.message ? e.message : e)));
  page.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
      errors.push('console: ' + m.text().slice(0, 200));
  });
  await page.route('**/api/assistant/chat**', route => {
    try {
      sent.push(JSON.parse(route.request().postData() || '{}'));
    } catch (e) {
      sent.push({});
    }

    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ messages: [], busy: false, seq: 0 })
    });
  });

  await page.route('**/api/assistant/thread**', route => {
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        messages: thread || [],
        busy: false,
        seq: thread && thread.length ? 1 : 0
      })
    });
  });

  await page.goto(base + '/?nointro#/ai', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(
    () => document.readyState === 'complete' && window.Parts && document.getElementById('ai-parts'),
    null,
    { timeout: 40000 }
  );
  await page.waitForFunction(
    () => {
      const b = document.getElementById('pt-body');
      return b && !b.hidden && document.querySelector('#pt-list .pt-v');
    },
    null,
    { timeout: 20000 }
  );

  return { context, page, errors, sent };
}

const text = (page, sel) => page.$eval(sel, n => n.textContent.replace(/\s+/g, ' ').trim());

const stat = (page, label) =>
  page.evaluate(l => {
    const cell = [...document.querySelectorAll('#pt-facts .pt-stats > div')].find(
      d => d.querySelector('dt').textContent.trim() === l
    );
    return cell
      ? {
          value: cell.querySelector('dd').textContent.replace(/\s+/g, ' ').trim(),
          note: cell.querySelector('.pt-under').textContent.replace(/\s+/g, ' ').trim()
        }
      : null;
  }, label);

const versions = page =>
  page.$$eval('#pt-list .pt-v', rows =>
    rows.map(r => ({
      n: r.querySelector('.pt-v-n').textContent.trim(),
      how: r.querySelector('.pt-v-how').textContent.trim(),
      on: r.classList.contains('is-on'),
      badges: [...r.querySelectorAll('.pt-badge')].map(b => b.textContent.trim())
    }))
  );

const canvasShot = async page => {
  await page.waitForTimeout(900);
  return page.locator('#pt-canvas').screenshot();
};

/* The ratio of each kind of text on the card to the room behind it (the card is translucent, so the colour of the room stands in for what is behind). */
function contrastProbe(room) {
  const probe = document.createElement('canvas').getContext('2d');

  const rgb = c => {
    probe.fillStyle = '#000';
    probe.fillStyle = c;
    probe.fillRect(0, 0, 1, 1);
    const d = probe.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };

  const lum = ([r, g, b]) => {
    const f = v => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    };

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };

  const out = [];

  for (const sel of [
    '.pt-v-how',
    '.pt-v-when',
    '.pt-stats dt',
    '.pt-stats dd',
    '.pt-stats .pt-under',
    '.pt-chip',
    '.pt-badge.is-ok',
    '.pt-badge.is-info',
    '.pt-badge.is-warn',
    '.pt-hint',
    '.pt-more summary'
  ]) {
    const el = document.querySelector('#ai-parts ' + sel);
    if (!el) continue;
    const fg = rgb(getComputedStyle(el).color),
      bg = rgb(room);
    const a = fg[3],
      mix = [0, 1, 2].map(i => fg[i] * a + bg[i] * (1 - a));
    const l1 = lum(mix),
      l2 = lum(bg),
      hi = Math.max(l1, l2),
      lo = Math.min(l1, l2);
    out.push({ sel, ratio: +((hi + 0.05) / (lo + 0.05)).toFixed(1) });
  }

  return out;
}

/* A closed tetrahedron (4 triangles, all facing outward) as a binary STL: a different size from any seeded file, so a replacement would show. */
function tetrahedronStl() {
  const A = [0, 0, 0],
    B = [10, 0, 0],
    C = [0, 10, 0],
    D = [0, 0, 10];
  const faces = [
    [A, C, B],
    [A, B, D],
    [A, D, C],
    [B, C, D]
  ];
  const buf = Buffer.alloc(84 + faces.length * 50);

  buf.write('tetrahedron', 0, 'latin1');
  buf.writeUInt32LE(faces.length, 80);
  faces.forEach((f, i) => {
    let o = 84 + i * 50 + 12;
    for (const v of f)
      for (const c of v) {
        buf.writeFloatLE(c, o);
        o += 4;
      }
  });

  return buf;
}

async function main() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (e) {
    if (flag('--probe')) process.exit(1);
    console.error('Playwright for Node is not installed');
    process.exit(2);
  }

  const executablePath = findChromium(playwright);
  if (flag('--probe')) process.exit(executablePath ? 0 : 1);
  if (!executablePath) {
    console.error('No Chromium found (set DEJAVU_BROWSER)');
    process.exit(2);
  }
  const shots = opt('--shots');
  if (shots) fs.mkdirSync(shots, { recursive: true });

  const server = await startServer();
  const browser = await playwright.chromium.launch({ executablePath, args: ['--no-sandbox'] });

  try {
    const api = await getJSON(server.base + '/api/parts');
    const bracket = api.parts.find(p => p.name === 'bracket');
    const openBox = api.parts.find(p => p.name === 'open box');
    const density = api.materials;

    check(
      api.parts.length === 2 && bracket && bracket.versions.length === 3 && openBox,
      'the server lists the bracket (three versions) and the open box before the page is opened'
    );

    const { context, page, errors, sent } = await openPage(browser, server.base, {
      width: 1366,
      height: 900
    });
    const names = await page.$$eval('#pt-parts .pt-chip', c =>
      c.map(b => b.firstChild.textContent.trim())
    );

    check(
      names.length === 2 && names.includes('bracket') && names.includes('open box'),
      `the card lists both parts: ${names.join(', ')}`
    );
    check(
      await text(page, '#pt-parts .pt-chip.is-on').then(t => t.startsWith('bracket')),
      'the newest part is the one shown'
    );

    /* ---- the card ---- */
    let rows = await versions(page);

    check(
      rows.length === 3 && rows[0].n === 'v3' && rows[2].n === 'v1',
      `three versions, newest first: ${rows.map(r => r.n).join(' ')}`
    );
    check(
      rows[0].on && rows[0].badges.some(b => /next change/i.test(b)),
      'the newest is shown and marked as the one the next change builds on'
    );
    check(
      /hole/.test(rows[0].how) && /scaled/.test(rows[1].how) && /box/.test(rows[2].how),
      `each version says how it came about: "${rows[0].how}" / "${rows[1].how}" / "${rows[2].how}"`
    );
    const v3 = bracket.versions.find(v => v.n === 3),
      v1 = bracket.versions.find(v => v.n === 1);
    const size = await stat(page, 'Size');

    check(
      size &&
        size.value.replace(/\s/g, '') ===
          v3.check.size_mm.map(x => String(Math.round(x * 10) / 10)).join('×') + 'mm',
      `the size shown is the file's own: ${size && size.value}`
    );
    const w = await stat(page, 'Weight if solid');
    const expected = v3.check.volume_cm3 * density.PLA;

    check(
      w && Math.abs(parseFloat(w.value) - expected) < 0.06,
      `the weight is volume times PLA's density: ${w && w.value} (expected ${expected.toFixed(1)} g)`
    );
    check(/a print uses less/.test(w.note), 'it says a print uses less than the solid weight');
    const shell = await stat(page, 'Shell');

    check(
      shell && /Closed/.test(shell.value),
      `a closed model says Closed (${shell && shell.value}: ${shell && shell.note})`
    );
    check(await page.$eval('#pt-note', n => n.hidden), 'no error note over the 3D view');
    const shotV3 = await canvasShot(page);

    check(
      shotV3.length > 6000,
      `the 3D view drew the model (${shotV3.length} bytes of picture, a blank view is a few hundred)`
    );

    /* ---- go back, weights by material ---- */
    await page.click('#pt-list .pt-v[data-v="1"]');
    await page.waitForFunction(() =>
      document.querySelector('#pt-list .pt-v[data-v="1"]').classList.contains('is-on')
    );
    const size1 = await stat(page, 'Size');

    check(
      size1.value.replace(/\s/g, '') ===
        v1.check.size_mm.map(x => String(Math.round(x * 10) / 10)).join('×') + 'mm',
      `choosing version 1 shows its size: ${size1.value}`
    );
    const shotV1 = await canvasShot(page);

    check(
      !shotV1.equals(shotV3) && shotV1.length > 6000,
      'and the 3D view draws that version instead'
    );
    const change = await text(page, '#pt-facts .pt-change').catch(() => '');

    check(
      change === '' || /From v/.test(change),
      'a version made from another says what changed: ' + (change || 'none for the first')
    );
    await page.selectOption('#pt-material', 'PETG');
    const wp = await stat(page, 'Weight if solid');
    const exp1 = v1.check.volume_cm3 * density.PETG;

    check(
      Math.abs(parseFloat(wp.value) - exp1) < 0.06,
      `PETG changes the weight by its density: ${wp.value} (expected ${exp1.toFixed(1)} g)`
    );
    check(
      (await page.evaluate(() => localStorage.getItem('dejavu1.parts.material'))) === 'PETG',
      'the material is remembered'
    );
    await page.selectOption('#pt-material', 'PLA');

    await page.click('[data-use]');
    await page.waitForFunction(() =>
      document.querySelector('#pt-list .pt-v[data-v="1"] .pt-badge.is-now')
    );
    const after = await getJSON(server.base + '/api/parts');
    const kept = after.parts.find(p => p.name === 'bracket');

    check(
      kept.current === 1 && kept.versions.length === 3,
      'Build on this version moves the mark to version 1 and the server remembers it; all three versions are still there'
    );
    check(
      (await page.$('[data-use]')) === null,
      'there is nothing to build on once the shown version is the one in use'
    );
    const files = (await getJSON(server.base + '/api/files')).files.map(f => f.name);

    check(
      server.files.every(f => files.includes(f)),
      'every file of every version is still in the library'
    );

    /* ---- a model with a gap ---- */
    await page.click('#pt-parts .pt-chip:not(.is-on)');
    await page.waitForFunction(() =>
      /open box/.test(document.querySelector('#pt-parts .pt-chip.is-on').textContent)
    );
    const gap = await stat(page, 'Shell');

    check(
      gap && /\d+ gaps?/.test(gap.value) && /gap|open|hole/i.test(gap.note),
      `a model with a missing face says so: "${gap && gap.value}", "${gap && gap.note}"`
    );
    check(
      (await versions(page))[0].badges.some(b => /gaps/.test(b)),
      'and the version row carries the same badge'
    );
    check(
      await page.$eval(
        '#pt-actions',
        a => /Open in Slicer/.test(a.textContent) && /Download/.test(a.textContent)
      ),
      'its actions are Open in Slicer and Download'
    );
    await page.click('#pt-parts .pt-chip:not(.is-on)');
    await page.waitForFunction(() =>
      /bracket/.test(document.querySelector('#pt-parts .pt-chip.is-on').textContent)
    );

    /* ---- ask for a change ---- */
    await page.fill('#pt-ask-text', 'make it 5 mm taller');
    await page.click('#pt-ask button[type=submit]');
    await page
      .waitForFunction(
        () => document.querySelector('.ai-panel') && !document.querySelector('.ai-panel').hidden,
        null,
        { timeout: 10000 }
      )
      .catch(() => {});

    for (let i = 0; i < 30 && !sent.length; i++) await sleep(100);
    const asked = sent[sent.length - 1] || {};

    check(
      /^Change the part bracket, version 1 \(file [^)]+\): make it 5 mm taller$/.test(
        asked.text || ''
      ),
      `the request names the part, version and file: ${asked.text}`
    );
    check(
      /The Parts card shows the part bracket, version 1/.test(asked.context || ''),
      `and the card travels with it: ${asked.context}`
    );
    check((await page.$eval('#pt-ask-text', t => t.value)) === '', 'the box is emptied');
    await page.keyboard.press('Escape');

    /* ---- open in the Slicer, download ---- */
    const href = await page.$eval('#pt-actions a[download]', a => a.getAttribute('href'));

    check(
      /\/api\/files\/raw\?name=bracket-shape\.stl&download=1/.test(href),
      `Download points at the version's own file: ${href}`
    );
    await page.click('#pt-actions [data-slicer]');
    await page.waitForFunction(
      () => window.SL && SL.state && SL.state.model && SL.state.model.onPlate().length === 1,
      null,
      { timeout: 30000 }
    );
    const onPlate = await page.evaluate(() =>
      SL.state.model.onPlate().map(o => o.sourceName || o.name)
    );

    check(
      onPlate.length === 1 &&
        String(onPlate[0]).includes(
          bracket.versions.find(v => v.n === 1).file.replace(/\.stl$/, '')
        ),
      `Open in Slicer puts version 1 on the plate: ${onPlate.join(', ')}`
    );
    const shown = await page.evaluate(() => ({
      hash: location.hash,
      panel: !document.getElementById('tab-slicer').hidden
    }));

    check(shown.panel, `and shows the Slicer (${shown.hash})`);
    await page.evaluate(() => {
      location.hash = '#/ai';
    });
    await page.waitForFunction(
      () => document.getElementById('pt-body') && document.querySelector('#pt-list .pt-v')
    );

    /* ---- the chat's model card ---- */
    const sample = bracket.versions.find(v => v.n === 2);
    const card = {
      kind: 'model',
      file: sample.file,
      size: sample.check.size_mm,
      part: bracket.id,
      part_name: 'bracket',
      version: 2,
      check: {
        volume_cm3: sample.check.volume_cm3,
        weight_g: sample.check.volume_cm3 * density.PLA,
        material: 'PLA',
        watertight: true,
        pieces: 1,
        verdict: 'Closed, 1 piece.'
      }
    };
    const chat = await openPage(browser, server.base, { width: 1366, height: 900 }, false, [
      {
        n: 1,
        role: 'step',
        status: 'done',
        level: 'safe',
        label: 'Edit a model',
        detail: 'Scaled it',
        card
      }
    ]);

    await chat.page.evaluate(() => Assistant.open());
    await chat.page.waitForSelector('.ai-card-model', { timeout: 15000 });
    const cardText = await text(chat.page, '.ai-card-model');

    check(
      /bracket, version 2/.test(cardText) &&
        /Closed shell/.test(cardText) &&
        /g if solid/.test(cardText),
      `the chat card names the version and what the check found: ${cardText}`
    );
    const labels = await chat.page.$$eval('.ai-card-model button', b =>
      b.map(x => x.textContent.trim())
    );

    check(
      ['Open it', 'See it in 3D', 'Open in Slicer', 'Slice it'].every(l => labels.includes(l)),
      `and offers ${labels.join(', ')}`
    );
    await chat.page.click('.ai-card-model [data-parts]');
    await chat.page.waitForFunction(
      () => document.querySelector('#pt-list .pt-v.is-on[data-v="2"]'),
      null,
      { timeout: 10000 }
    );
    check(true, 'See it in 3D brings that version up in the Parts card');
    await chat.page.click('.ai-card-model [data-slicer]');
    await chat.page.waitForFunction(
      () => window.SL && SL.state && SL.state.model && SL.state.model.onPlate().length === 1,
      null,
      { timeout: 30000 }
    );
    check(true, 'Open in Slicer on the chat card opens that model');
    check(
      chat.errors.length === 0,
      `no page errors on the chat card${chat.errors.length ? ': ' + chat.errors.slice(0, 3).join(' | ') : ''}`
    );
    await chat.context.close();

    /* ---- rename, forget, start ---- */
    page.once('dialog', d => d.accept('Support clip'));
    await page.click('#pt-actions [data-rename]');
    await page.waitForFunction(() =>
      /Support clip/.test(document.querySelector('#pt-parts .pt-chip.is-on').textContent)
    );
    const renamed = (await getJSON(server.base + '/api/parts')).parts.map(p => p.name);

    check(
      renamed.includes('Support clip') && !renamed.includes('bracket'),
      `Rename changes the part's name: ${renamed.join(', ')}`
    );
    page.once('dialog', d => {
      check(
        /Forget Support clip/.test(d.message()) && /stay in the library/.test(d.message()),
        `Forget asks first and says the files stay: "${d.message()}"`
      );
      d.accept();
    });

    await page.click('#pt-actions [data-forget]');
    await page.waitForFunction(
      () => !/Support clip/.test(document.getElementById('pt-parts').textContent)
    );
    const left = (await getJSON(server.base + '/api/parts')).parts.map(p => p.name);
    const filesNow = (await getJSON(server.base + '/api/files')).files.map(f => f.name);

    check(
      left.length === 1 && left[0] === 'open box' && server.files.every(f => filesNow.includes(f)),
      'Forget takes the part off the list and leaves all three files in the library'
    );
    await page.click('#pt-more summary');
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll('#pt-pick option')].some(o => o.value === 'plain-cube.stl'),
      null,
      { timeout: 10000 }
    );
    check(await page.$eval('[data-start]', b => b.disabled), 'Start a part waits for a choice');
    await page.selectOption('#pt-pick', 'plain-cube.stl');
    await page.click('[data-start]');
    await page.waitForFunction(
      () =>
        /plain-cube/.test(document.querySelector('#pt-parts .pt-chip.is-on')?.textContent || ''),
      null,
      { timeout: 10000 }
    );
    rows = await versions(page);
    check(
      rows.length === 1 && /model as it was/i.test(rows[0].how),
      `a library model becomes version 1 of a new part: "${rows[0].how}"`
    );
    check((await stat(page, 'Shell')).value.includes('Closed'), 'and it is measured on the way in');

    /* a model from this computer: added under a name nothing has, never over a file the library already holds, then version 1 of a new part */
    const rawSize = name =>
      page.evaluate(
        async n =>
          (await (await fetch('/api/files/raw?name=' + encodeURIComponent(n))).arrayBuffer())
            .byteLength,
        name
      );

    const cubeBefore = await rawSize('plain-cube.stl');

    check(
      cubeBefore > 0,
      `plain-cube.stl holds ${cubeBefore} bytes before an upload of the same name`
    );
    await page.setInputFiles('#pt-upload', {
      name: 'plain-cube.stl',
      mimeType: 'model/stl',
      buffer: tetrahedronStl()
    });
    await page.waitForFunction(
      () =>
        /plain-cube-2/.test(document.querySelector('#pt-parts .pt-chip.is-on')?.textContent || ''),
      null,
      { timeout: 15000 }
    );
    const listed = (await getJSON(server.base + '/api/files')).files.map(f => f.name);

    check(
      listed.includes('plain-cube-2.stl') && listed.includes('plain-cube.stl'),
      `a file with a taken name is added as plain-cube-2.stl: ${listed.filter(n => /plain-cube/.test(n)).join(', ')}`
    );
    check(
      (await rawSize('plain-cube.stl')) === cubeBefore,
      'and the file that was there is untouched'
    );
    rows = await versions(page);
    check(
      rows.length === 1 &&
        /model as it was/i.test(rows[0].how) &&
        (await stat(page, 'Shell')).value.includes('Closed'),
      'the new file is version 1 of a new part, measured as a closed shell'
    );
    await page.setInputFiles('#pt-upload', {
      name: 'notes.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from('not a model')
    });
    await page.waitForFunction(
      () => /Choose an STL, 3MF or OBJ model/.test(document.body.textContent),
      null,
      { timeout: 5000 }
    );
    check(
      !(await getJSON(server.base + '/api/files')).files.some(f => f.name === 'notes.txt'),
      'a file that is not a model is refused in words and never reaches the library'
    );
    check(
      errors.length === 0,
      `no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'parts-1366-light.png') });
    await context.close();

    /* ---- phone and dark ---- */
    const phone = await openPage(browser, server.base, { width: 390, height: 844 });

    await phone.page.evaluate(() => document.getElementById('ai-parts').scrollIntoView());
    await phone.page.waitForTimeout(700);
    const fit = await phone.page.evaluate(() => {
      const c = document.getElementById('ai-parts').getBoundingClientRect();
      return {
        l: c.left,
        r: c.right,
        w: innerWidth,
        sx: document.documentElement.scrollWidth,
        v: document.getElementById('pt-view').getBoundingClientRect().height
      };
    });

    check(
      fit.l >= 0 && fit.r <= fit.w + 0.5 && fit.sx <= fit.w + 1,
      `at 390 px the card fits the screen and nothing scrolls sideways (${Math.round(fit.l)}-${Math.round(fit.r)} of ${fit.w})`
    );
    check(fit.v >= 180, `and the 3D view keeps a usable height (${Math.round(fit.v)} px)`);
    const small = await phone.page.$$eval(
      '#ai-parts button, #ai-parts select, #ai-parts a.btn, #ai-parts summary',
      els =>
        els
          .filter(e => e.offsetParent !== null)
          .map(e => {
            const r = e.getBoundingClientRect();
            return { t: (e.textContent || e.id).trim().slice(0, 24), w: r.width, h: r.height };
          })
          .filter(r => r.h < 24 || r.w < 24)
    );

    check(
      small.length === 0,
      `every control on the card is at least 24 px: ${JSON.stringify(small.slice(0, 3))}`
    );
    const lightContrast = await phone.page.evaluate(contrastProbe, '#f1f5fb');

    check(
      lightContrast.length >= 5 && lightContrast.every(c => c.ratio >= 4.5),
      `and in light mode: ${lightContrast.map(c => c.sel + ' ' + c.ratio).join(', ')}`
    );
    if (shots) await phone.page.screenshot({ path: path.join(shots, 'parts-390-light.png') });
    check(phone.errors.length === 0, 'no page errors on the phone layout');
    await phone.context.close();

    const dark = await openPage(browser, server.base, { width: 1366, height: 900 }, true);

    await dark.page.evaluate(() => document.getElementById('ai-parts').scrollIntoView());
    await dark.page.waitForTimeout(700);
    const contrast = await dark.page.evaluate(contrastProbe, '#0b1220');

    check(
      contrast.length >= 5 && contrast.every(c => c.ratio >= 4.5),
      `text on the card reads in dark mode against the room: ${contrast.map(c => c.sel + ' ' + c.ratio).join(', ')}`
    );
    if (shots) await dark.page.screenshot({ path: path.join(shots, 'parts-1366-dark.png') });
    check(dark.errors.length === 0, 'no page errors in dark mode');
    await dark.context.close();
  } finally {
    await browser.close();
    server.child.kill();
    try {
      fs.rmSync(server.tmp, { recursive: true, force: true });
    } catch (e) {
      /* left behind */
    }
  }

  console.log(`\n${results.passed} passed, ${results.failed.length} failed`);
  process.exit(results.failed.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

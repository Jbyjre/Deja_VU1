#!/usr/bin/env node
/* A Slicer plan from the assistant (frontend/slicer-plan.js, backend/assistant_create.py), run in a real browser against the stand-in engine.
 *
 *   node tools/plan-check.js                   every check
 *   node tools/plan-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/plan-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder with the stand-in engine (tools/stand-in-engine.py, slices take 3 s so Stop can be pressed)
 * and demo data. The plans are made by the real `slicer_plan` tool, so the browser reads exactly what the server would send; the chat route answers
 * with them and no AI is asked. tests/test_plan_browser.py runs it.
 *
 *   card      the steps in words, a button, and what it will and will not do
 *   run       clear, add three, arrange, orient, settings, slice, Confirm Print: each step ticks, the plate and settings are what the plan said, a slice exists,
 *             Confirm Print is open and nothing started a print
 *   queue     a plan ending in the queue puts the G-code there, waiting; the Slicer's own "Add to the queue" works too
 *   stop      a step that cannot work stops the plan with its reason and the later steps never run; Stop ends a slice; no engine says so in words
 *   context   while the Slicer is on screen a message carries the plate; elsewhere it does not
 *   phone     at 390 px the card fits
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
const QUEUE = '/api/queue?demo=1&printer=u1-studio';

/* A bracket in the library, a connected stand-in AI, and the plans the real tool makes for it (the ghost plan is made by hand: the tool refuses a missing file). */
const SEED = `
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], 'backend'))
import ai_assistant, ai_providers, assistant_create, storage
ai_providers.save_key('ollama', '', 'http://127.0.0.1:9')
storage.save_json(ai_assistant._SETTINGS_PATH, {'provider': 'ollama', 'tested': {'ollama': 1}})
made = ai_assistant._make_shape('box', width=40, depth=20, height=10, name='bracket')
full = assistant_create.slicer_plan([{'do': 'clear'}, {'do': 'add', 'part': 'bracket', 'copies': 3}, {'do': 'arrange'}, {'do': 'orient'},
    {'do': 'set', 'settings': {'layer_height': 0.16, 'sparse_infill_density': 25, 'enable_support': True}}, {'do': 'slice'}, {'do': 'send', 'to': 'confirm'}],
    'Three brackets with finer layers, more infill and supports.')
queue = assistant_create.slicer_plan([{'do': 'clear'}, {'do': 'add', 'file': made['saved_as']}, {'do': 'arrange'}, {'do': 'slice'}, {'do': 'send', 'to': 'queue'}], 'One bracket, queued.')
ghost = {'proposal': 'slicer', 'why': 'A file that is gone by the time the plan runs.', 'steps': [
    {'do': 'clear', 'words': 'Start with an empty plate'}, {'do': 'add', 'file': 'ghost.stl', 'copies': 1, 'words': 'Put ghost.stl on the plate'}, {'do': 'slice', 'words': 'Slice the plate'}]}
stopper = assistant_create.slicer_plan([{'do': 'clear'}, {'do': 'add', 'file': made['saved_as']}, {'do': 'slice'}], 'Slice one, then stop it.')
print(json.dumps({'file': made['saved_as'], 'plans': [full, queue, ghost, stopper]}))
`;

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-plan-'));
  const engine = path.join(tmp, 'engine');

  execFileSync(
    'python3',
    [path.join(ROOT, 'tools', 'stand-in-engine.py'), '--make-engine', engine],
    { stdio: 'ignore' }
  );
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: path.join(tmp, 'data'),
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0',
    DEJAVU_SLICER_PATH: path.join(engine, 'bin', 'snapmaker-orca'),
    STAND_IN_DELAY: '3'
  };
  const seeded = JSON.parse(
    execFileSync('python3', ['-c', SEED, ROOT], { env, cwd: ROOT })
      .toString()
      .trim()
      .split('\n')
      .pop()
  );
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child, tmp, seeded };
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

async function openPage(browser, base, size, dark, plans) {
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
  const errors = [],
    posts = [],
    sent = [];

  page.on('pageerror', e => errors.push(String(e && e.message ? e.message : e)));
  page.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
      errors.push('console: ' + m.text().slice(0, 200));
  });
  page.on('request', r => {
    if (r.method() === 'POST')
      posts.push(
        r
          .url()
          .replace(/^https?:\/\/[^/]+/, '')
          .split('?')[0]
      );
  });

  const thread = plans.map((p, i) => ({
    n: i + 1,
    role: 'step',
    status: 'done',
    level: 'proposal',
    label: 'Plan the Slicer',
    detail: p.why || '',
    proposal: { kind: 'slicer', steps: p.steps, why: p.why }
  }));

  await page.route('**/api/assistant/chat**', route => {
    try {
      sent.push(JSON.parse(route.request().postData() || '{}'));
    } catch (e) {
      sent.push({});
    }

    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ messages: [], busy: false, seq: thread.length })
    });
  });

  await page.route('**/api/assistant/thread**', route => {
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ messages: thread, busy: false, seq: thread.length })
    });
  });

  await page.goto(base + '/?nointro#/ai', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(
    () =>
      document.readyState === 'complete' &&
      window.Assistant &&
      window.SlicerPlan &&
      typeof showTab === 'function',
    null,
    { timeout: 40000 }
  );
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) {
      t.checked = true;
      t.dispatchEvent(new Event('change'));
    }
  });

  await page.waitForTimeout(1500);
  await page.evaluate(() => Assistant.open());
  await page.waitForFunction(
    n => document.querySelectorAll('.ai-plan').length === n,
    plans.length,
    { timeout: 20000 }
  );

  return { context, page, errors, posts, sent };
}

const cardText = (page, n) =>
  page.$eval(`.ai-plan[data-plan="${n}"]`, c => c.textContent.replace(/\s+/g, ' ').trim());

const marks = (page, n) =>
  page.$$eval(`.ai-plan[data-plan="${n}"] .ai-plan-steps li`, li =>
    li.map(x => x.className.replace('is-', ''))
  );

const button = (page, n) =>
  page.$eval(`.ai-plan[data-plan="${n}"] .ai-approve button`, b => b.textContent.trim());

const settled = (page, n) =>
  page.waitForFunction(
    k => {
      const b = document.querySelector(`.ai-plan[data-plan="${k}"] .ai-approve button`);
      return b && !b.hasAttribute('data-plan-stop');
    },
    n,
    { timeout: 150000 }
  );

const press = (page, n) => page.click(`.ai-plan[data-plan="${n}"] [data-plan-run]`);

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
    const { plans } = server.seeded;
    const { context, page, errors, posts, sent } = await openPage(
      browser,
      server.base,
      { width: 1366, height: 900 },
      false,
      plans
    );

    /* ---- the card ---- */
    const first = await cardText(page, 1);

    check(
      /Start with an empty plate/.test(first) &&
        /Put bracket-shape\.stl on the plate 3 times/.test(first) &&
        /Arrange everything/.test(first) &&
        /Slice the plate/.test(first) &&
        /Confirm Print/.test(first),
      'the card lists every step in words'
    );
    check(
      /Layer height 0\.16 mm/.test(first) &&
        /Sparse infill density 25%/.test(first) &&
        !/\.0\b/.test(first.replace(/0\.16|v\d+\.\d+/g, '')),
      'a settings step reads as plain figures with no stray ".0"'
    );
    check(
      (await button(page, 1)) === 'Run this in the Slicer' &&
        /Nothing changes until you press this/.test(first) &&
        /only your tap there starts a print/.test(first),
      'one button, and the card says nothing changes until it is pressed and that only your tap starts a print'
    );
    check(
      (await marks(page, 1)).every(m => m === 'wait'),
      'no step is marked before it runs'
    );
    check(
      await page.evaluate(
        () => !(window.SL && SL.state && SL.state.model && SL.state.model.onPlate().length)
      ),
      'and the plate has not been touched'
    );

    /* ---- run the whole plan ---- */
    await press(page, 1);
    await page.waitForFunction(
      () => document.querySelector('.ai-plan[data-plan="1"] [data-plan-stop]'),
      null,
      { timeout: 15000 }
    );
    check(true, 'while it runs the button becomes Stop');
    await settled(page, 1);
    const m1 = await marks(page, 1);

    check(m1.length === 7 && m1.every(m => m === 'done'), `every step is ticked: ${m1.join(' ')}`);
    const plate = await page.evaluate(() => {
      const s = SL.state;
      return {
        n: s.model.onPlate().length,
        names: s.model.onPlate().map(o => o.name),
        lh: s.overrides.layer_height,
        inf: s.overrides.sparse_infill_density,
        sup: s.overrides.enable_support,
        slice: s.slice.state,
        result: s.slice.result && s.slice.result.name,
        outside: s.model.onPlate().some(o => s.model.isOutside(o))
      };
    });

    check(
      plate.n === 3 && plate.names.every(n => /bracket/.test(n)),
      `three brackets are on the plate: ${plate.names.join(', ')}`
    );
    check(!plate.outside, 'and every one is inside the printable area after Arrange');
    check(
      plate.lh === 0.16 && plate.inf === 25 && plate.sup === true,
      `the settings are what the plan said: layer height ${plate.lh}, infill ${plate.inf}, supports ${plate.sup}`
    );
    check(
      plate.slice === 'done' && /\.gcode$/.test(plate.result || ''),
      `the stand-in engine sliced it: ${plate.result}`
    );
    const dialog = await page.evaluate(() => {
      const d = document.getElementById('confirm-dialog');
      return { open: d.open, sub: document.getElementById('confirm-sub').textContent };
    });

    check(
      dialog.open && dialog.sub.includes(plate.result),
      `Confirm Print is open for that file: ${dialog.sub}`
    );
    check(
      /Confirm Print is open for .*Only your tap there starts the print/.test(
        await cardText(page, 1)
      ) && (await button(page, 1)) === 'Run it again',
      'and the card says so, with a button to run it again'
    );
    check(
      !posts.some(u => /\/start\b|print\/start|start-next/.test(u)),
      `no request started a print: ${[...new Set(posts)].join(', ')}`
    );
    const printer = await getJSON(server.base + '/api/printer?demo=1&printer=u1-studio');

    check(
      !JSON.stringify(printer).includes(plate.result),
      'and the printer is not working on that file'
    );
    await page.evaluate(() => document.getElementById('confirm-cancel').click());
    await page.waitForFunction(() => !document.getElementById('confirm-dialog').open);

    /* ---- what a message carries ---- */
    const ctx = await page.evaluate(() => SlicerPlan.context());

    check(
      /holds 3 objects/.test(ctx) &&
        /layer_height 0\.16/.test(ctx) &&
        /The last slice/.test(ctx) &&
        ctx.length < 1200,
      `the plate in words while the Slicer shows: "${ctx}"`
    );
    await page.evaluate(() => Assistant.ask('Why is this print so slow?'));
    for (let i = 0; i < 30 && !sent.length; i++) await sleep(100);
    check(
      sent.length &&
        /The Slicer is open\. Its plate holds 3 objects/.test(sent[sent.length - 1].context || ''),
      'a message sent from the Slicer carries that'
    );
    await page.evaluate(() => {
      location.hash = '#/ai';
    });
    await page.waitForFunction(() => document.getElementById('tab-slicer').hidden);
    check(
      (await page.evaluate(() => SlicerPlan.context())) === '',
      'and nothing about the plate is sent from another screen'
    );
    if (shots) await page.screenshot({ path: path.join(shots, 'plan-1366-light.png') });

    /* ---- a plan that ends in the queue, and the Slicer's own queue button ---- */
    await press(page, 2);
    await settled(page, 2);
    const m2 = await marks(page, 2);

    check(
      m2.length === 5 && m2.every(m => m === 'done'),
      `the queue plan ticks all five steps: ${m2.join(' ')}`
    );
    let queue = await getJSON(server.base + QUEUE);
    const queued = queue.items.filter(i => /\.gcode$/.test(i.filename));

    check(
      queued.length === 1 && queued[0].status === 'queued',
      `the G-code is waiting in the queue, not started: ${queued.map(i => i.filename + ' ' + i.status).join(', ')}`
    );
    check(/is in the print queue/.test(await cardText(page, 2)), 'and the card says so');
    await page.evaluate(() => Assistant.close());
    await page.click('#sl-more');
    await page.click('#sl-m-queue');
    await page.waitForTimeout(800);
    queue = await getJSON(server.base + QUEUE);
    check(
      queue.items.filter(i => /\.gcode$/.test(i.filename)).length === 2,
      'the Slicer\'s own "Add to the queue" button now works too (it sent the wrong key before)'
    );
    await page.evaluate(() => Assistant.open());

    /* ---- a step that cannot work ---- */
    const before = posts.filter(u => u === '/api/slicer/slice').length;

    await page.evaluate(() => {
      location.hash = '#/ai';
    });
    await press(page, 3);
    await settled(page, 3);
    const m3 = await marks(page, 3);

    check(
      m3.join(' ') === 'done failed wait',
      `a missing file stops the plan at that step and the next never runs: ${m3.join(' ')}`
    );
    const t3 = await cardText(page, 3);

    check(
      /ghost\.stl did not go on the plate/.test(t3) &&
        /Nothing after it ran/.test(t3) &&
        (await button(page, 3)) === 'Try again',
      'the reason is under the step, with Try again'
    );
    check(
      posts.filter(u => u === '/api/slicer/slice').length === before,
      'and no slice was started'
    );
    check(
      (await page.evaluate(() => SL.state.model.onPlate().length)) === 0,
      'the first step had run: the plate is empty'
    );

    /* ---- no engine ---- */
    await page.evaluate(() => {
      window.__engineReady = SL.engineReady;
      SL.engineReady = () => false;
    });
    await press(page, 2);
    await settled(page, 2);
    const m2b = await marks(page, 2);

    check(
      m2b.join(' ') === 'done done done failed wait' &&
        /slicing engine is not installed/.test(await cardText(page, 2)),
      `without an engine it stops at Slice and says what to do: ${m2b.join(' ')}`
    );
    await page.evaluate(() => {
      SL.engineReady = window.__engineReady;
    });

    /* ---- Stop ---- */
    await press(page, 4);
    await page.waitForFunction(() => SL.state && SL.state.slice.state === 'slicing', null, {
      timeout: 60000
    });
    await page.click('.ai-plan[data-plan="4"] [data-plan-stop]');
    await settled(page, 4);
    const m4 = await marks(page, 4);

    check(
      m4.join(' ') === 'done done failed' &&
        /Stopped\. The slice was cancelled/.test(await cardText(page, 4)),
      `Stop during a slice cancels it: ${m4.join(' ')}`
    );
    const jobs = (await getJSON(server.base + '/api/slicer/jobs')).jobs;

    check(
      jobs.some(j => j.status === 'cancelled') && !jobs.some(j => j.status === 'running'),
      `the engine's job is really cancelled, not left running: ${jobs.map(j => j.status).join(', ')}`
    );
    check(
      (await page.evaluate(() => SL.state.slice.state)) === 'idle',
      'and the Slicer is idle again'
    );
    const stopped = await page.evaluate(async () => {
      const done = await SlicerPlan.run(
        [
          { do: 'clear', words: 'x' },
          { do: 'clear', words: 'y' }
        ],
        { stopped: () => true }
      );
      return done;
    });

    check(
      !stopped.ok && stopped.failedAt === 0 && /Stopped before this step/.test(stopped.said),
      'a plan stopped before a step runs nothing from there on'
    );

    /* the card promises Ctrl Z brings back what an Empty-the-plate step removed: hold it to that */
    const undone = await page.evaluate(async () => {
      const m = SL.state.model;
      const before = m.onPlate().length;
      const ran = await SlicerPlan.run([{ do: 'clear', words: 'Start with an empty plate' }], {});
      const after = m.onPlate().length;
      m.undo();
      return { before, after, back: m.onPlate().length, ok: ran.ok, said: ran.said };
    });

    check(
      undone.before > 0 && undone.after === 0 && undone.back === undone.before,
      `Ctrl Z brings back what the empty-the-plate step removed: ${undone.before} on the plate, ${undone.after} after, ${undone.back} after undo`
    );
    check(
      errors.length === 0,
      `no page errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`
    );
    await context.close();

    /* ---- phone, dark ---- */
    const phone = await openPage(browser, server.base, { width: 390, height: 844 }, false, plans);
    const fit = await phone.page.evaluate(() => {
      const c = document.querySelector('.ai-plan').getBoundingClientRect();
      return {
        l: c.left,
        r: c.right,
        w: innerWidth,
        sx: document.documentElement.scrollWidth,
        small: [...document.querySelectorAll('.ai-plan button')].filter(
          b => b.offsetParent && b.getBoundingClientRect().height < 24
        ).length
      };
    });

    check(
      fit.l >= 0 && fit.r <= fit.w + 0.5 && fit.sx <= fit.w + 1 && fit.small === 0,
      `at 390 px the card fits the screen and its button is big enough (${Math.round(fit.l)}-${Math.round(fit.r)} of ${fit.w})`
    );
    if (shots) await phone.page.screenshot({ path: path.join(shots, 'plan-390-light.png') });
    check(phone.errors.length === 0, 'no page errors on the phone layout');
    await phone.context.close();
    if (shots) {
      const dark = await openPage(browser, server.base, { width: 1366, height: 900 }, true, plans);
      await dark.page.screenshot({ path: path.join(shots, 'plan-1366-dark.png') });
      await dark.context.close();
    }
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

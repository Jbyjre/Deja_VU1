#!/usr/bin/env node
/* The AI settings card (frontend/assistant-part1.js `settingsCard`, assistant-part2.js, backend/ai_assistant_part3.py), run in a real browser.
 *
 *   node tools/ai-settings-check.js                   every check
 *   node tools/ai-settings-check.js --shots <folder>  also writes pictures at 1366 and 390 px, light and dark
 *   node tools/ai-settings-check.js --probe           only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 on a spare port in a temporary data folder with two stand-in AIs connected (two local services, no key and no
 * network). No AI is asked: the checks press the settings and read back what the server kept. tests/test_ai_settings_browser.py runs it.
 *
 *   card      the card is the first of the set-up cards, holds a row for print watch and one for making parts, each with "Same as chat" and
 *             both AIs, and three hint choices with "All of them" chosen
 *   jobs      choosing an AI for a job and typing a model reaches the server and shows under "Using:"; "Same as chat" clears both
 *   hints     "Only when something is wrong" leaves exactly the shortcuts that explain a problem and takes the rule writer away; "None" takes
 *             every shortcut away; "All of them" brings them back; the choice survives a reload
 *   jump      the buttons for the other settings open their cards
 *   fit       at 1366 and 390 px nothing runs past the window and every control is at least 24 px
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

const SEED = `
import os, sys
sys.path.insert(0, os.path.join(sys.argv[1], 'backend'))
import ai_assistant, ai_providers, storage
ai_providers.save_key('ollama', '', 'http://127.0.0.1:9')
ai_providers.save_key('lmstudio', '', 'http://127.0.0.1:9')
storage.save_json(ai_assistant._SETTINGS_PATH, {'provider': 'ollama', 'tested': {'ollama': 1, 'lmstudio': 2}})
`;

async function startServer() {
  const port = await freePort();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-aiset-'));
  const env = {
    ...process.env,
    PORT: String(port),
    DEJAVU_DATA_DIR: path.join(tmp, 'data'),
    DEJAVU_NO_BROWSER: '1',
    DEJAVU_TESTER: '0'
  };

  execFileSync('python3', ['-c', SEED, ROOT], { env, cwd: ROOT });
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    env,
    stdio: 'ignore'
  });
  const base = 'http://127.0.0.1:' + port;

  for (let i = 0; i < 100; i++) {
    try {
      if ((await get(base + '/api/health')).status === 200) return { base, child, tmp };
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

async function openPage(browser, base, size, dark) {
  const context = await browser.newContext({ viewport: size, serviceWorkers: 'block' });
  await context.addInitScript(d => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
      if (d) localStorage.setItem('dejavu1.pref.theme', 'dark');
    } catch (e) {
      /* no storage */
    }
  }, !!dark);
  const page = await context.newPage();
  const errors = [],
    posts = [];

  page.on('pageerror', e => errors.push(String(e && e.message ? e.message : e)));
  page.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
      errors.push('console: ' + m.text().slice(0, 200));
  });
  page.on('request', r => {
    if (r.method() === 'POST' && /assistant\/select/.test(r.url())) posts.push(r.postData() || '');
  });
  await page.goto(base + '/?nointro#/ai', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(
    () =>
      document.readyState === 'complete' &&
      window.Assistant &&
      document.getElementById('ai-settings'),
    null,
    { timeout: 40000 }
  );

  return { context, page, errors, posts };
}

/* A picture of the open card on its own (the toast that announces an update is taken away first so it never covers it). */
async function cardShot(page, file) {
  await page.evaluate(() => {
    document.querySelectorAll('button').forEach(b => {
      if (/See what.s new/.test(b.textContent)) {
        const t = b.closest('[class*="toast"], [role="status"], [role="alert"]');
        if (t) t.remove();
      }
    });

    document.getElementById('ai-settings').scrollIntoView({ block: 'start' });
  });

  await page.waitForTimeout(300);
  await page.locator('#ai-settings').screenshot({ path: file });
}

const kept = base => getJSON(base + '/api/assistant');

const settle = async (page, ms = 700) => {
  await page.waitForTimeout(ms);
};

/* Opens the card if a redraw or a reload closed it, then chooses where hints show the way a person does. */
async function chooseHints(page, level) {
  await page.evaluate(() => {
    window.location.hash = '#/ai';
  });
  await page.waitForSelector('#ai-settings', { state: 'attached' });
  await page.evaluate(() => {
    const s = document.getElementById('ai-settings');
    if (!s.open) s.querySelector('summary').click();
  });
  await page.check(`input[name=ai-hints-page][value=${level}]`, { force: true });
  await settle(page);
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

  const exe = findChromium(playwright);
  if (flag('--probe')) process.exit(exe ? 0 : 1);
  if (!exe) {
    console.error('No Chromium found (set DEJAVU_BROWSER)');
    process.exit(2);
  }
  const shots = opt('--shots');
  if (shots) fs.mkdirSync(shots, { recursive: true });

  const server = await startServer();
  const browser = await playwright.chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });

  try {
    const { context, page, errors, posts } = await openPage(
      browser,
      server.base,
      { width: 1366, height: 900 },
      false
    );

    // card
    const first = await page.evaluate(() => {
      const s = document.getElementById('ai-setup');
      return s && s.firstElementChild && s.firstElementChild.id;
    });

    check(first === 'ai-settings', 'the AI settings card is the first of the set-up cards');
    await page.click('#ai-settings > summary');

    // prettier-ignore
    const view = await page.evaluate(() => ({
      rows: [...document.querySelectorAll('#ai-settings .ai-job[data-job]')].map(r => r.dataset.job),
      options: [...document.querySelectorAll('#ai-job-parts option')].map(o => o.textContent.trim()),
      hints: [...document.querySelectorAll('input[name=ai-hints-page]')].map(i => i.value + (i.checked ? '*' : '')),
      model: (document.getElementById('ai-job-parts-model') || {}).disabled
    }));

    check(view.rows.join() === 'watch,parts', 'a row for print watch and one for making parts');
    check(
      view.options.length === 3 && view.options[0] === 'Same as chat',
      'each row offers "Same as chat" and both connected AIs: ' + view.options.join(' | ')
    );
    check(
      view.hints.join() === 'all*,few,none',
      'three hint choices, "All of them" chosen: ' + view.hints.join()
    );
    check(view.model === true, 'the model box waits until a job has its own AI');
    if (shots) await cardShot(page, path.join(shots, 'ai-settings-1366-light.png'));

    // jobs
    await page.selectOption('#ai-job-parts', 'lmstudio');
    await settle(page);
    let st = await kept(server.base);

    check(
      st.jobs.parts.ai === 'lmstudio' && st.jobs.parts.using.id === 'lmstudio',
      'choosing an AI for making parts reaches the server'
    );
    check(
      st.jobs.chat.using.id === 'ollama' && st.provider === 'ollama',
      'the AI in use did not change'
    );
    await page.fill('#ai-job-parts-model', 'small-one');
    await page.press('#ai-job-parts-model', 'Enter');
    await page.dispatchEvent('#ai-job-parts-model', 'change');
    await settle(page);
    st = await kept(server.base);
    check(st.jobs.parts.model === 'small-one', 'a typed model name is kept');
    const using = await page.evaluate(
      () => document.querySelector('#ai-settings .ai-job[data-job=parts] .ai-job-using').textContent
    );

    check(/small-one/.test(using), 'the row says which model will answer: ' + using.trim());
    await page.selectOption('#ai-job-watch', 'lmstudio');
    await settle(page);
    st = await kept(server.base);
    check(
      st.jobs.watch.ai === 'lmstudio' && st.watch.ai === 'lmstudio',
      'print watch can have its own AI, and the watch card agrees'
    );
    await page.selectOption('#ai-job-parts', '');
    await page.selectOption('#ai-job-watch', '');
    await settle(page);
    st = await kept(server.base);
    check(
      st.jobs.parts.ai === '' && st.jobs.parts.model === '' && st.jobs.watch.ai === '',
      '"Same as chat" clears the choice and its model'
    );

    // hints
    await page.evaluate(() => {
      window.location.hash = '#/automations';
    });
    await page.waitForTimeout(800);
    const hasRule = () => page.evaluate(() => document.querySelectorAll('.ai-rule-maker').length);

    const shortcuts = () =>
      page.evaluate(() =>
        [...document.querySelectorAll('.ai-ask')].map(b => +b.dataset.spot).sort((a, b) => a - b)
      );

    const wanted = level =>
      page.evaluate(
        lv =>
          AssistantPart1.SPOTS.map((s, i) => [i, !!document.querySelector(s[0]), !!s[3]])
            .filter(([, there, problem]) => there && (lv === 'all' || (lv === 'few' && problem)))
            .map(([i]) => i),
        level
      );

    await page.evaluate(() => AssistantPart2.decorate());
    check((await hasRule()) === 1, 'the rule writer is on the Automations screen with every hint');
    await chooseHints(page, 'few');
    st = await kept(server.base);
    check(st.hints === 'few', '"Only when something is wrong" reaches the server');
    await page.evaluate(() => {
      window.location.hash = '#/automations';
    });
    await page.waitForTimeout(600);
    check((await hasRule()) === 0, 'the rule writer is gone when only warnings get a hint');
    let now = await shortcuts(),
      want = await wanted('few');

    check(
      now.join() === want.join(),
      'the shortcuts left are the ones that explain a problem: ' + now.join() + ' of ' + want.join()
    );
    await chooseHints(page, 'none');
    await page.evaluate(() => {
      window.location.hash = '#/automations';
    });
    await page.waitForTimeout(600);
    check(
      (await shortcuts()).length === 0 && (await hasRule()) === 0,
      '"None" leaves no shortcut and no rule writer'
    );
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.Assistant && AssistantPart1.aiState.st, null, {
      timeout: 30000
    });
    check(
      (await page.evaluate(() => AssistantPart1.aiState.st.hints)) === 'none',
      'the choice survives a reload'
    );
    await chooseHints(page, 'all');
    await page.evaluate(() => {
      window.location.hash = '#/automations';
    });
    await page.waitForTimeout(600);
    const back = {
      rule: await hasRule(),
      now: (await shortcuts()).join(),
      want: (await wanted('all')).join()
    };

    check(
      back.rule === 1 && back.now === back.want,
      '"All of them" brings every hint back: ' + JSON.stringify(back)
    );

    // jump
    await page.evaluate(() => {
      window.location.hash = '#/ai';
    });
    await page.waitForSelector('#ai-settings', { state: 'attached' });
    const open = await page.evaluate(() => {
      const s = document.getElementById('ai-settings');
      if (!s.open) s.querySelector('summary').click();
      const out = {};
      for (const id of ['ai-may', 'ai-talk', 'ai-watch-more']) {
        const card = document.getElementById(id);
        if (card) card.open = false;
        s.querySelector(`[data-ai-jump="${id}"]`).click();
        out[id] = !!(document.getElementById(id) && document.getElementById(id).open);
      }

      return out;
    });

    check(
      open['ai-may'] && open['ai-talk'] && open['ai-watch-more'],
      'the jump buttons open the other settings: ' + JSON.stringify(open)
    );

    check(
      posts.every(p => /hints|jobs/.test(p)),
      'the page sent only the settings it was asked to change'
    );
    check(
      errors.length === 0,
      'no script or console errors' + (errors.length ? ': ' + errors.join(' | ') : '')
    );
    await context.close();

    // fit
    for (const [label, size, dark] of [
      ['1366-dark', { width: 1366, height: 900 }, true],
      ['390-light', { width: 390, height: 844 }, false]
    ]) {
      const run = await openPage(browser, server.base, size, dark);
      await run.page.evaluate(() => {
        const s = document.getElementById('ai-settings');
        if (!s.open) s.querySelector('summary').click();
      });
      await run.page.waitForTimeout(400);
      const fit = await run.page.evaluate(() => {
        const card = document.getElementById('ai-settings').getBoundingClientRect();
        const small = [
          ...document.querySelectorAll(
            '#ai-settings select, #ai-settings input, #ai-settings button'
          )
        ]
          .filter(
            n =>
              n.offsetParent !== null &&
              !(n.type === 'radio') &&
              n.getBoundingClientRect().height < 24
          )
          .map(n => n.id || n.textContent.trim());

        return {
          over: document.documentElement.scrollWidth - window.innerWidth,
          left: card.left,
          right: card.right,
          width: window.innerWidth,
          small
        };
      });

      check(
        fit.over <= 0 && fit.left >= 0 && fit.right <= fit.width + 0.5,
        `${label}: the card fits the window`
      );
      check(
        fit.small.length === 0,
        `${label}: every control is at least 24 px tall` +
          (fit.small.length ? ': ' + fit.small.join(', ') : '')
      );
      if (shots) await cardShot(run.page, path.join(shots, `ai-settings-${label}.png`));
      check(
        run.errors.length === 0,
        `${label}: no script or console errors` +
          (run.errors.length ? ': ' + run.errors.join(' | ') : '')
      );
      await run.context.close();
    }
  } finally {
    await browser.close();
    server.child.kill();
    try {
      fs.rmSync(server.tmp, { recursive: true, force: true });
    } catch (e) {
      /* a temp folder */
    }
  }

  console.log(`\n${results.passed} passed, ${results.failed.length} failed`);

  return results.failed.length ? 1 : 0;
}

main().then(
  code => process.exit(code),
  e => {
    console.error((e && e.stack) || e);
    process.exit(2);
  }
);

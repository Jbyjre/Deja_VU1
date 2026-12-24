#!/usr/bin/env node
/* "Every colour, more than four heads" in Files (frontend/colour-split.js), in a real browser.
 *
 *   node tools/colour-split-check.js [--shots <folder>]
 *   node tools/colour-split-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder and uploads two six-colour projects that
 * tests/test_colour_split.py builds: a tower painted in six bands (one object, so it can only be printed with hand swaps)
 * and three animals (Cat in two colours, Dog in three, Owl in one: two jobs of at most four colours, but five colours at one
 * height, so no hand swap helps). It checks what each way says and that its sentences match the server's plan, saves the
 * hand-swap copy and the job files, opens the copy and checks it shows its pauses and slices as it is. At 1366 px light,
 * 390 px and 1366 px dark. Prints one line per check; exits 0 only when all passed. tests/test_colour_split_browser.py
 * runs it. It never contacts a printer.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, spawnSync } = require('child_process');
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

const get = url =>
  new Promise((resolve, reject) => {
    http
      .get(url, res => {
        res.resume();
        res.on('end', () => resolve(res.statusCode));
      })
      .on('error', reject);
  });

/* One project from the unit tests' builders, as bytes. */
function build(expr) {
  const made = spawnSync(
    'python3',
    [
      '-c',
      'import sys; sys.path.insert(0, "tests"); sys.path.insert(0, "backend"); import test_colour_split as t; ' +
        `sys.stdout.buffer.write(${expr})`
    ],
    { cwd: ROOT, maxBuffer: 1 << 24 }
  );
  if (made.status !== 0) throw new Error('could not build a test project: ' + made.stderr);
  return made.stdout;
}

/* Contrast of an element's text against what is behind it (the translucent layers up to the first solid one). */
function contrastOf(selectors) {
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

  const solid = el => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const c = px(getComputedStyle(e).backgroundColor);
      if (c[3] === 0) continue;
      layers.push(c);
      if (c[3] >= 250) break;
    }

    let out = [255, 255, 255];
    if (layers.length && layers[layers.length - 1][3] >= 250) out = layers.pop().slice(0, 3);
    while (layers.length) {
      const c = layers.pop(),
        a = c[3] / 255;
      out = out.map((v, i) => c[i] * a + v * (1 - a));
    }

    return out;
  };

  // Text drawn at partial opacity (a dimmed way) is mixed with what is behind it before it is compared.
  const ratio = el => {
    const bg = solid(el);
    let fg = px(getComputedStyle(el).color),
      alpha = fg[3] / 255;
    for (let e = el; e; e = e.parentElement) alpha *= parseFloat(getComputedStyle(e).opacity);
    fg = fg.slice(0, 3).map((v, i) => v * alpha + bg[i] * (1 - alpha));
    const a = lum(fg),
      b = lum(bg);
    return Math.round(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)) * 100) / 100;
  };

  return selectors.map(sel => {
    const el = document.querySelector(sel);
    return el ? ratio(el) : 0;
  });
}

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({ args: ['--no-sandbox'] });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-coloursplit-'));
  const tower = build('t.project([t.banded(states=(0, 2, 3, 4, 5, 6))], 6)');
  const animals = build('t.TestJobs().three_objects()');

  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });
  const base = 'http://127.0.0.1:' + port;
  let up = false;

  for (let i = 0; i < 100 && !up; i++) {
    try {
      up = (await get(base + '/api/health')) === 200;
    } catch (e) {
      await sleep(200);
    }
  }

  if (!up) {
    server.kill();
    throw new Error('the server did not answer');
  }
  for (const [name, body] of [
    ['tower.3mf', tower],
    ['animals.3mf', animals]
  ]) {
    const upload = await fetch(base + '/api/files/upload?name=' + name, {
      method: 'POST',
      body,
      headers: { Origin: base }
    });
    if (!upload.ok) {
      server.kill();
      throw new Error(`${name} was not accepted: ${upload.status} ${await upload.text()}`);
    }
  }

  const plan = name =>
    fetch(base + '/api/colours/split?name=' + encodeURIComponent(name)).then(r => r.json());
  const towerPlan = await plan('tower.3mf');
  const animalPlan = await plan('animals.3mf');

  check(
    towerPlan.swaps && towerPlan.swaps.possible && towerPlan.swaps.pauses.length === 1,
    'the server plans one pause for the six-band tower'
  );
  check(
    animalPlan.jobs && animalPlan.jobs.possible && animalPlan.jobs.jobs.length === 2,
    'the server plans two jobs for the three animals'
  );

  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  try {
    const errors = [];
    let copyName = null;

    for (const [width, label, theme] of [
      [1366, 'desktop', 'light'],
      [390, 'phone', 'light'],
      [1366, 'dark desktop', 'dark']
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: width > 500 ? 900 : 844 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro', { waitUntil: 'load' });
      await page.waitForFunction(
        () => typeof Workshop !== 'undefined' && Workshop.openFile && window.ColourSplit,
        null,
        { timeout: 30000 }
      );
      await page.evaluate(() => {
        location.hash = '#/files';
      });
      await page.locator('#tab-files').waitFor({ state: 'visible', timeout: 20000 });

      const open = async name => {
        await page.evaluate(async n => {
          await Workshop.loadFiles();
          Workshop.openFile(n);
        }, name);
        return page
          .locator('#fd-split-host .cs')
          .waitFor({ timeout: 20000 })
          .then(
            () => true,
            () => false
          );
      };

      // The tower: one object, so only hand swaps.
      let shown = await open('tower.3mf');

      check(shown, `${label}: the section opens under the colours panel for the six-band tower`);
      if (!shown) {
        await context.close();
        continue;
      }
      const section = page.locator('#fd-split-host .cs');

      await section.scrollIntoViewIfNeeded();
      check(
        (await section.locator('#cs-title').innerText()).trim() ===
          'Every colour, more than four heads',
        `${label}: it is titled "Every colour, more than four heads"`
      );
      const ways = section.locator('.cs-way');

      check((await ways.count()) === 2, `${label}: it offers the two ways`);
      check(
        (await ways.nth(0).evaluate(e => e.classList.contains('is-off'))) &&
          (await ways.nth(0).locator('.cs-cost').innerText()).trim() ===
            "Tower uses more than 4 colours by itself, so splitting the plate into jobs can't give it every colour.",
        `${label}: "Split into jobs" is dimmed and says why (the tower alone has six colours)`
      );
      check(
        (await ways.nth(1).locator('.cs-cost').innerText()).trim() ===
          'One print that stops once for you to swap 2 spools.',
        `${label}: hand swaps say how often the print stops and how many spools change`
      );
      const rows = (await ways.nth(1).locator('.cs-list li').allInnerTexts()).map(t => t.trim());

      check(
        JSON.stringify(rows) === JSON.stringify(towerPlan.swaps.sentences),
        `${label}: each swap reads the same as the server's plan (${rows.length} lines)`
      );
      const startLine = (await ways.nth(1).locator('.cm-sub').first().innerText()).trim();

      check(
        startLine ===
          'Load to start: head 1: white PLA, head 2: red PLA, head 3: ' +
            towerPlan.swaps.heads[2].first_name +
            ', head 4: ' +
            towerPlan.swaps.heads[3].first_name +
            '.',
        `${label}: it says which spool to load on each head to start`
      );
      if (shotsAt)
        await section.screenshot({ path: path.join(shotsAt, `colour-split-${label}-tower.png`) });

      if (!copyName) {
        await ways.nth(1).locator('[data-cs="swaps"]').click();
        const status = section.locator('.cm-status');

        await page
          .waitForFunction(
            () =>
              /Saved the hand-swap copy/.test(
                (document.querySelector('#fd-split-host .cm-status') || {}).textContent || ''
              ),
            null,
            { timeout: 20000 }
          )
          .catch(() => {});

        copyName = await status
          .locator('[data-open-file]')
          .first()
          .getAttribute('data-open-file')
          .catch(() => null);
        check(
          copyName === 'tower (hand swaps).3mf',
          `${label}: "Save the hand-swap copy" saves it and names it (${copyName})`
        );
      }

      if (copyName) {
        shown = await open(copyName);
        const title = shown ? (await page.locator('#cs-title').innerText()).trim() : '';

        check(
          title === 'Hand swaps in this copy',
          `${label}: the copy shows "Hand swaps in this copy"`
        );
        const copyRows = (await page.locator('#fd-split-host .cs-list li').allInnerTexts()).map(t =>
          t.trim()
        );

        check(
          JSON.stringify(copyRows) === JSON.stringify(towerPlan.swaps.sentences),
          `${label}: the copy lists the same swaps it was saved with`
        );
        check(
          (await page.locator('[data-cs="slice"]').innerText()) === 'Slice with the pauses',
          `${label}: the copy offers "Slice with the pauses"`
        );
        if (shotsAt)
          await page
            .locator('#fd-split-host .cs')
            .screenshot({ path: path.join(shotsAt, `colour-split-${label}-copy.png`) });
      }

      // The animals: two jobs, no hand swap.
      shown = await open('animals.3mf');
      check(shown, `${label}: the section opens for the three animals`);
      if (shown) {
        const way = page.locator('#fd-split-host .cs-way');
        const jobs = (await way.nth(0).locator('.cs-list li').allInnerTexts()).map(t => t.trim());

        check(
          JSON.stringify(jobs) === JSON.stringify(animalPlan.jobs.sentences) &&
            jobs.includes('Job 2 prints Dog and Owl in 4 colours.'),
          `${label}: each job says which objects it prints and in how many colours`
        );
        check(
          (await way.nth(1).evaluate(e => e.classList.contains('is-off'))) &&
            /5 colours at the same height/.test(await way.nth(1).locator('.cs-cost').innerText()),
          `${label}: hand swaps are dimmed and say why (five colours at one height)`
        );
        if (label === 'desktop') {
          await way.nth(0).locator('[data-cs="jobs"]').click();
          await page
            .waitForFunction(
              () =>
                /Saved 2 job files/.test(
                  (document.querySelector('#fd-split-host .cm-status') || {}).textContent || ''
                ),
              null,
              { timeout: 20000 }
            )
            .catch(() => {});

          const chips = await page
            .locator('#fd-split-host .cm-status [data-open-file]')
            .allInnerTexts();

          check(
            chips.length === 2 &&
              chips[0] === 'animals (job 1 of 2).3mf' &&
              chips[1] === 'animals (job 2 of 2).3mf',
            `${label}: "Save 2 job files" saves both (${chips.join(', ')})`
          );
        }

        await page.locator('#fd-split-host .cs').scrollIntoViewIfNeeded();
        const [cost, off, line] = await page.evaluate(contrastOf, [
          '#fd-split-host .cs-way:not(.is-off) .cs-cost',
          '#fd-split-host .cs-way.is-off .cs-cost',
          '#fd-split-host .cs-list li'
        ]);

        check(
          cost >= 4.5 && off >= 4.5 && line >= 4.5,
          `${label}: the ways, the dimmed way and the lists are readable (contrast ${cost}, ${off}, ${line}; 4.5 needed)`
        );
        if (shotsAt)
          await page
            .locator('#fd-split-host .cs')
            .screenshot({ path: path.join(shotsAt, `colour-split-${label}-animals.png`) });
      }

      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);

      check(overflow <= 0, `${label}: no sideways scroll`);
      await context.close();
    }

    check(
      errors.length === 0,
      'no script errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll colour split checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

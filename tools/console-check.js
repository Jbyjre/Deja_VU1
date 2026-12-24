#!/usr/bin/env node
/*
 * In a real browser: the G-code console and the printer's own buttons.
 *
 * Runs on demo data (a simulated printer), so nothing here reaches a printer. The console's log is fed server-shaped entries (the shape
 * is fixed by backend/moonraker_client.py and mock_moonraker.py and checked in tests/test_console_log.py) by answering the one route
 * the page reads them from, so every kind of line can be shown: a typed command, a button's action, Klipper's own notes (//), a plain
 * reply, an error (!!) and a refusal. It checks the colours and tags, the four filters (remembered), Copy, Clear, a refused command in
 * words, saved commands (kept across a reload, removed, the limit), suggestions as you type (with the printer's own descriptions,
 * arrows, Tab, Enter, Escape, and the arrows still walking the history when the list is closed), the log refreshing by itself, and
 * on the buttons sheet: groups, the printer's description, "asks first" and the question it puts. Light, dark and a phone.
 *
 *   node tools/console-check.js [--shots <folder>]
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

const probe = port =>
  new Promise(resolve => {
    http
      .get({ host: '127.0.0.1', port, path: '/api/health' }, r => {
        r.resume();
        resolve(r.statusCode === 200);
      })
      .on('error', () => resolve(false));
  });

async function waitFor(fn, ms = 15000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

// Type into the console box until the suggestion list shows. After a reload the box is enabled before the first printer reading has arrived,
// and the suggestions are handed to it with that reading (gcodeSuggestions in app-modules.js), so keys typed in that gap show no list (seen
// on 11 December: the box was enabled, held "G2", and the list stayed hidden). Type again until it shows; a retry is printed as a NOTE.
async function typeUntilListed(page, text, label) {
  for (let attempt = 1; attempt <= 4; attempt++) {
    await waitFor(async () => !(await page.locator('#gcode-input').isDisabled()), 20000);
    await page.fill('#gcode-input', '');
    await page.locator('#gcode-input').pressSequentially(text, { delay: 20 });
    try {
      await page.locator('#gcode-suggest').waitFor({ state: 'visible', timeout: 3000 });
      return;
    } catch (e) {
      const state = await page.evaluate(() => {
        const i = document.getElementById('gcode-input');
        return { disabled: i.disabled, value: i.value };
      });
      console.log(
        `NOTE  ${label}: typing ${text} showed no list on try ${attempt} (box ${JSON.stringify(state)})`
      );
    }
  }

  await page.locator('#gcode-suggest').waitFor({ state: 'visible', timeout: 3000 });
}

// Entries as the server lists them: newest first.
const at = s => `2026-12-02T14:03:${String(s).padStart(2, '0')}`;

const entries = () => [
  { time: at(50), kind: 'response', detail: '!! Move out of range: 300.000 0.000 0.000 [0.000]' },
  { time: at(49), kind: 'response', detail: '// Klipper state: Ready' },
  { time: at(48), kind: 'response', detail: 'ok T0:210.0 /210.0 B:60.0 /60.0' },
  { time: at(47), kind: 'gcode', detail: 'M105' },
  { time: at(46), kind: 'pause', detail: 'Print paused' }
];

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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-console-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  const base = `http://localhost:${port}`;
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];

  try {
    for (const [width, label, theme, phone] of [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 800 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error') errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }
      }, theme);
      let served = entries();

      await page.route('**/api/printer/control/console*', route =>
        route.fulfill({ json: { log: served, connected: false, demo: true } })
      );
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /\/api\/printer\/control\/(macro|gcode)/.test(r.url()))
          posts.push(`${r.url().split('/').pop()}:${r.postData()}`);
      });
      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450); // a pointer at the window's left edge opens the sidebar over what is being pressed
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());

      // On a phone the console is left out on purpose (typing G-code is a job for the computer; printer.css), so only a computer runs this part.
      if (!phone) {
        await page
          .locator('#cp-dock button', { hasText: 'Console' })
          .first()
          .waitFor({ state: 'visible', timeout: 30000 });
        await page.locator('#cp-dock button', { hasText: 'Console' }).first().click();
        await page
          .locator('#gcode-log .con-row')
          .first()
          .waitFor({ state: 'visible', timeout: 15000 });
        await waitFor(async () => !(await page.locator('#gcode-input').isDisabled()), 20000);

        const rows = () =>
          page.locator('#gcode-log .con-row').evaluateAll(r =>
            r.map(e => ({
              cls: e.className.replace('con-row ', ''),
              tag: e.querySelector('.con-tag').textContent,
              text: e.querySelector('.con-text').textContent,
              time: e.querySelector('time').textContent
            }))
          );

        // The lines, in time order, each in its own kind.
        const first = await rows();

        check(
          first.map(r => r.cls).join() === 'is-action,is-command,is-response,is-info,is-error',
          `${label}: five kinds of line, oldest first (${first.map(r => r.cls.replace('is-', '')).join(' ')})`
        );
        check(
          first[4].text === 'Move out of range: 300.000 0.000 0.000 [0.000]' &&
            first[4].tag === '!!',
          `${label}: an error loses its !! and keeps a !! tag`
        );
        check(
          first[3].text === 'Klipper state: Ready' && first[3].tag === '//' && first[1].tag === '>',
          `${label}: a note has a // tag and a typed command a > tag`
        );
        check(
          first.every(r => /^\d\d:\d\d:\d\d$/.test(r.time)),
          `${label}: every line has a time`
        );
        const colours = await page.evaluate(() => {
          const c = s =>
            getComputedStyle(document.querySelector(`#gcode-log .con-row.${s} .con-text`)).color;
          return {
            err: c('is-error'),
            cmd: c('is-command'),
            resp: c('is-response'),
            info: c('is-info')
          };
        });

        check(
          new Set(Object.values(colours)).size >= 3 &&
            colours.err !== colours.resp &&
            colours.cmd !== colours.resp,
          `${label}: kinds are told apart by colour as well as by tag (${JSON.stringify(colours)})`
        );

        // Filters.
        const count = async f => {
          await page.locator(`[data-con-filter=${f}]`).click();
          return (await rows()).length;
        };

        check(
          (await count('commands')) === 2 &&
            (await count('answers')) === 3 &&
            (await count('problems')) === 1 &&
            (await count('all')) === 5,
          `${label}: the filters show commands (2), answers (3), problems (1) and all (5)`
        );
        check(
          (await page.locator('[data-con-filter=all]').getAttribute('aria-pressed')) === 'true' &&
            (await page.locator('[data-con-filter=problems]').getAttribute('aria-pressed')) ===
              'false',
          `${label}: the pressed filter says so`
        );
        await page.locator('[data-con-filter=answers]').click();
        await page.reload({ waitUntil: 'load' });
        await sleep(800);
        await page.evaluate(
          () =>
            document.querySelector('label[for=demo-toggle]') &&
            !document.getElementById('demo-toggle').checked &&
            document.querySelector('label[for=demo-toggle]').click()
        );
        await page.locator('#cp-dock button', { hasText: 'Console' }).first().click();
        await page
          .locator('#gcode-log .con-row')
          .first()
          .waitFor({ state: 'visible', timeout: 20000 });
        check(
          (await page.locator('[data-con-filter=answers]').getAttribute('aria-pressed')) ===
            'true' && (await rows()).length === 3,
          `${label}: the chosen filter is remembered after a reload`
        );
        await page.locator('[data-con-filter=all]').click();
        await waitFor(async () => !(await page.locator('#gcode-input').isDisabled()), 20000);

        // Copy.
        await page.evaluate(() => {
          window.__copied = null;
          navigator.clipboard.writeText = t => {
            window.__copied = t;
            return Promise.resolve();
          };
        });

        await page.locator('#gcode-copy').click();
        const copied = await waitFor(() => page.evaluate(() => window.__copied), 3000);

        check(
          !!copied &&
            copied.split('\n').length === 5 &&
            /> M105/.test(copied) &&
            /!! Move out of range/.test(copied) &&
            /\/\/ Klipper state: Ready/.test(copied),
          `${label}: Copy puts the lines in view on the clipboard as plain text`
        );

        // A command that is turned down is said in words.
        await page.fill('#gcode-input', 'G28');
        await page.press('#gcode-input', 'Enter');
        const refused = await waitFor(
          async () => (await rows()).find(r => r.cls === 'is-refused'),
          10000
        );

        check(
          !!refused && /^Refused: G28/.test(refused.text) && refused.text.length > 20,
          `${label}: a refused command is in the log, in words (${refused ? refused.text.slice(0, 80) : 'none'})`
        );
        await page.locator('[data-con-filter=problems]').click();
        check(
          (await rows()).length === 2,
          `${label}: the Problems filter lists the error and the refusal`
        );
        await page.locator('[data-con-filter=all]').click();
        check(
          (await page.locator('#gcode-input').inputValue()) === 'G28',
          `${label}: and the refused command stays in the box to edit`
        );

        // The log refreshes by itself.
        served = [
          {
            time: at(55),
            kind: 'response',
            detail: '!! Heater extruder not heating at expected rate'
          },
          ...served
        ];
        const live = await waitFor(
          async () => (await rows()).some(r => /not heating/.test(r.text)),
          12000,
          300
        );

        check(!!live, `${label}: a new line from the printer appears without pressing anything`);

        // Clear.
        await page.locator('#gcode-clear').click();
        await sleep(200);
        check(
          (await rows()).length === 0 &&
            /Cleared from this view/.test(await page.locator('#gcode-log').innerText()),
          `${label}: Clear empties the view and says the printer keeps its own log`
        );
        check(
          (await page.locator('#gcode-copy').isDisabled()) &&
            (await page.locator('#gcode-clear').isDisabled()),
          `${label}: and Copy and Clear wait for something to copy`
        );
        served = [
          {
            time: new Date(Date.now() + 2000).toISOString().slice(0, 19),
            kind: 'response',
            detail: 'ok after the clear'
          },
          ...served
        ];
        check(
          !!(await waitFor(
            async () => (await rows()).some(r => /after the clear/.test(r.text)),
            12000,
            300
          )),
          `${label}: new lines after a Clear show again`
        );

        // Saved commands.
        await page.fill('#gcode-input', 'M105');
        await page.locator('#gcode-save').click();
        check(
          (await page.locator('#gcode-snippets .con-snip').count()) === 1,
          `${label}: Save keeps the typed command as a chip`
        );
        await page.fill('#gcode-input', 'M105');
        await page.locator('#gcode-save').click();
        check(
          (await page.locator('#gcode-snippets .con-snip').count()) === 1,
          `${label}: the same command is not saved twice`
        );
        await page.fill('#gcode-input', '');
        await page.locator('#gcode-snippets [data-snip]').first().click();
        check(
          (await page.locator('#gcode-input').inputValue()) === 'M105',
          `${label}: pressing a chip puts the command back in the box`
        );
        await page.evaluate(() =>
          localStorage.setItem(
            'dejavu1.gcode.snippets',
            JSON.stringify(Array.from({ length: 30 }, (_, i) => `M${100 + i}`))
          )
        );
        await page.reload({ waitUntil: 'load' });
        await sleep(600);
        await page.evaluate(
          () =>
            !document.getElementById('demo-toggle').checked &&
            document.querySelector('label[for=demo-toggle]').click()
        );
        await page.locator('#cp-dock button', { hasText: 'Console' }).first().click();
        await page
          .locator('#gcode-snippets .con-snip')
          .first()
          .waitFor({ state: 'attached', timeout: 20000 });
        check(
          (await page.locator('#gcode-snippets .con-snip').count()) === 30,
          `${label}: saved commands are kept across a reload (30)`
        );
        await waitFor(async () => !(await page.locator('#gcode-input').isDisabled()), 20000);
        await page.fill('#gcode-input', 'M999');
        await page.locator('#gcode-save').click();
        check(
          (await page.locator('#gcode-snippets .con-snip').count()) === 30,
          `${label}: at most 30 are kept`
        );
        await page.locator('#gcode-snippets [data-snip-remove]').first().click();
        check(
          (await page.locator('#gcode-snippets .con-snip').count()) === 29 &&
            (
              await page
                .locator('#gcode-snippets [data-snip-remove]')
                .first()
                .getAttribute('aria-label')
            ).startsWith('Remove the saved command'),
          `${label}: a saved command can be removed, and its button says which`
        );
        await page.evaluate(() => localStorage.removeItem('dejavu1.gcode.snippets'));

        // Suggestions.
        await typeUntilListed(page, 'G2', label);

        // The list is visible from the first letter; wait for it to narrow to what was typed before reading it (a busy computer redraws late).
        const optionsNow = () =>
          page
            .locator('#gcode-suggest li')
            .evaluateAll(l => l.map(e => e.querySelector('b').textContent));

        await waitFor(
          async () => {
            const o = await optionsNow();
            return o.length >= 3 && o.every(x => x.startsWith('G2'));
          },
          5000,
          100
        );
        await sleep(150);
        const opts = await optionsNow();

        check(
          opts.length >= 3 &&
            opts.every(o => o.startsWith('G2')) &&
            (await page.locator('#gcode-input').getAttribute('aria-expanded')) === 'true',
          `${label}: typing G2 offers commands that begin with it (${opts.slice(0, 3).join(', ')})`
        );
        await page.keyboard.press('ArrowDown');
        const act = await page.evaluate(() => {
          const i = document.getElementById('gcode-input');
          const li = document.getElementById(i.getAttribute('aria-activedescendant'));
          return li && li.getAttribute('aria-selected');
        });

        check(act === 'true', `${label}: the arrow key picks one and says which`);
        await page.keyboard.press('Enter');
        check(
          /^G28 $/.test(await page.locator('#gcode-input').inputValue()) &&
            (await page.locator('#gcode-suggest').isHidden()),
          `${label}: Enter takes the pick (it does not send) and the list closes`
        );
        await typeUntilListed(page, 'PREH', label);
        await waitFor(
          async () =>
            /PREHEAT_PLA/.test(
              await page
                .locator('#gcode-suggest li')
                .first()
                .innerText()
                .catch(() => '')
            ),
          5000,
          100
        );
        const macro = await page.locator('#gcode-suggest li').first().innerText();

        check(
          /PREHEAT_PLA/.test(macro) && /Warm the active head/.test(macro),
          `${label}: a macro is offered with the printer's own description (${macro.replace(/\s+/g, ' ').slice(0, 70)})`
        );
        await page.keyboard.press('Tab');
        check(
          (await page.locator('#gcode-input').inputValue()) === 'PREHEAT_PLA ',
          `${label}: Tab takes the first one`
        );
        await page.fill('#gcode-input', '');
        await page.locator('#gcode-input').pressSequentially('M1', { delay: 20 });
        await page.keyboard.press('Escape');
        check(await page.locator('#gcode-suggest').isHidden(), `${label}: Escape closes the list`);
        await page.fill('#gcode-input', 'M114');
        await page.press('#gcode-input', 'Enter');
        await sleep(600);
        await page.fill('#gcode-input', '');
        await page.locator('#gcode-input').focus();
        await page.keyboard.press('ArrowUp');
        check(
          ['M114', 'G28'].includes(await page.locator('#gcode-input').inputValue()),
          `${label}: with the list closed the arrow keys still walk the history (${await page.locator('#gcode-input').inputValue()})`
        );
        const ro = await page.evaluate(() => {
          const i = document.getElementById('gcode-input');
          return [
            i.getAttribute('role'),
            i.getAttribute('aria-controls'),
            document.getElementById('gcode-suggest').getAttribute('role')
          ].join();
        });

        check(
          ro === 'combobox,gcode-suggest,listbox',
          `${label}: the box is a combobox over a listbox (${ro})`
        );
        if (shotsAt) {
          await page.fill('#gcode-input', 'G2');
          await sleep(300);
          await page.screenshot({
            path: path.join(shotsAt, `console-${label.replace(/ /g, '-')}.png`)
          });
        }

        check(
          (await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0,
          `${label}: no sideways scroll`
        );
      } else {
        await page.locator('#cp-dock button').first().waitFor({ state: 'visible', timeout: 30000 });
        check(
          (await page.locator('#pp-console').evaluate(e => getComputedStyle(e).display)) === 'none',
          `${label}: the console stays out of the phone, as before`
        );
      }

      // The printer's own buttons.
      if (!phone) await page.fill('#gcode-input', '');
      await page.route('**/api/printer/macros*', async route => {
        const res = await route.fetch();
        const body = await res.json();
        (body.macros || []).forEach(m => {
          if (m.name === 'CLEAN_NOZZLE')
            m.description = 'Resets the nozzle wipe counter and wipes the nozzle';
        });
        await route.fulfill({ response: res, json: body });
      });

      await page.keyboard.press('Escape');
      await sleep(300);
      await page.locator('#cp-dock button', { hasText: 'Buttons' }).first().click();
      await page
        .locator('#pp-macros-body .mc-macro')
        .first()
        .waitFor({ state: 'visible', timeout: 15000 });

      // The practice printer on screen is printing, so the printer's own buttons are held (a macro can move the head); the form below is for an idle one.
      const heldInPrint = await waitFor(
        () =>
          page
            .locator('#pp-macros-body .mc-macro')
            .evaluateAll(b => b.length > 0 && b.every(e => e.disabled)),
        8000,
        150
      );

      check(
        !!heldInPrint,
        `${label}: while a print runs every one of the printer's buttons is held`
      );
      await page.evaluate(() => Workshop.selectPrinter('u1-garage'));
      await sleep(1200);
      await page.evaluate(() => PrinterExtras.loadMacros());
      await page
        .locator('#pp-macros-body .mc-macro:not([disabled])')
        .first()
        .waitFor({ state: 'visible', timeout: 15000 });
      await sleep(900);
      const groups = await page.locator('#pp-macros-body .mc-group-h').allInnerTexts();

      check(
        groups.length >= 2 &&
          groups[0].toLowerCase() === 'heating' &&
          groups.map(g => g.toLowerCase()).includes('lights and fans'),
        `${label}: the macros are in groups (${groups.join(', ')})`
      );
      const heat = await page.locator('#pp-macros-body [data-macro=PREHEAT_PLA]').innerText();

      check(
        /preheat pla/i.test(heat) && /Warm the active head/.test(heat) && !/PREHEAT_PLA/.test(heat),
        `${label}: each is named in words with the printer's own description (${heat.replace(/\s+/g, ' ')})`
      );
      const risky = await page
        .locator('#pp-macros-body .mc-macro')
        .evaluateAll(b =>
          b.filter(e => !e.querySelector('.mc-risk').hidden).map(e => e.dataset.macro)
        );

      check(
        risky.join() === 'CLEAN_NOZZLE',
        `${label}: only a macro whose description says reset asks first (${risky.join()})`
      );
      const asked = [];

      page.on('dialog', d => {
        asked.push(d.message());
        d.dismiss();
      });
      const before = posts.length;

      await page.locator('#pp-macros-body button[data-macro=CLEAN_NOZZLE]').click(); // it takes settings: its form opens first
      await page.locator('#pp-macros-body .macro-form button[type=submit]').click();
      await sleep(500);
      check(
        asked.length === 1 &&
          /its description says resets/.test(asked[0]) &&
          posts.length === before,
        `${label}: it asks first at Run and says why, and a No sends nothing (${asked[0] || 'no question'})`
      );
      page.removeAllListeners('dialog');
      page.on('dialog', d => d.accept());
      await page.locator('#pp-macros-body .macro-form button[type=submit]').click();
      check(
        !!(await waitFor(() => posts.length > before, 8000, 100)) &&
          posts[posts.length - 1].includes('CLEAN_NOZZLE'),
        `${label}: a Yes runs it`
      );
      const plain = await page.evaluate(
        () =>
          PrinterExtras.macroTraits('PREHEAT_PLA', 'Warm the active head and the bed for PLA')
            .risky === '' &&
          PrinterExtras.macroTraits('FACTORY_RESET', '').risky.length > 0 &&
          PrinterExtras.macroTraits('Z_OFFSET_SAVE', '').risky.includes('save') &&
          PrinterExtras.macroTraits('EXECUTE_ROUTINE', '').group === 'Other'
      );

      check(
        plain,
        `${label}: the rules read names word by word (EXECUTE is not CUT; FACTORY_RESET and a save ask first)`
      );
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `buttons-${label.replace(/ /g, '-')}.png`)
        });
      await context.close();
    }

    check(
      !errors.some(m => /script error|Refused to|Content Security Policy/.test(m)),
      `no script error and no policy warning${errors.length ? ' (' + errors.slice(0, 2).join(' | ') + ')' : ''}`
    );
  } finally {
    await browser.close().catch(() => {});
    try {
      server.kill();
    } catch (e) {
      /* gone */
    }
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll console and macro checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

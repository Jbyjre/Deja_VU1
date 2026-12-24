#!/usr/bin/env node
/* Two checks of every screen with demo data: settings that stick after a reload, and edits kept while the screen refreshes.
 *
 *   node tools/settings-check.js                 starts its own server on a scratch data folder, 1366 px, both checks
 *   node tools/settings-check.js --width 390     a phone-width window
 *   node tools/settings-check.js --only stick    only the first check (or --only edits)
 *   node tools/settings-check.js --view modules  only the screens and parts whose name has this text (several: a,b)
 *   node tools/settings-check.js --list          only lists the controls each check would use, changes nothing
 *   node tools/settings-check.js --wait 6000     how long the edits check leaves the screen refreshing (milliseconds)
 *   node tools/settings-check.js --json FILE     also writes the findings as JSON
 *   node tools/settings-check.js --probe         only says whether Playwright and a Chromium are available
 *
 * A view is a screen, or one part of it where a screen shows one part at a time (Settings, the Printer, Files).
 *
 * Settings that stick. On each view every visible switch, choice, slider, number and text field outside the sidebar is
 * changed once, the way a person would (a press on a switch, another option, the next step of a slider). A control is a
 * setting when that change writes to the browser's storage or sends a change to the server within a short wait, beyond
 * what the page writes and sends by itself in the same time. Then the page is reloaded, the view opened again, and every
 * setting is read back: one that shows its old value is listed as "did not stick". At the end each setting is put back.
 * A control that stores nothing (a search box, a field with a Save button) is counted, not judged.
 *
 * Edits kept. On each view every visible text, number and search field gets new words typed in, the first field keeps the
 * focus, and the screen is left alone for --wait while its live readings come in. A field that no longer holds what was
 * typed is listed as "edit lost" (with "redrawn" when the field itself was replaced), and the first field losing the focus
 * as "focus lost". The page is reloaded after each view, and anything the typing saved is put back.
 *
 * Left alone on purpose: demo data, the language, who may use the app, password fields, file pickers, colour pickers and
 * dates. Findings are leads to read, not verdicts. Exit code 1 when anything is listed.
 * Needs Playwright for Node and a Chromium (DEJAVU_BROWSER names the file if it is somewhere unusual). */
'use strict';
const fs = require('fs');
const {
  readPlaces,
  startServer,
  loadPlaywright,
  openBrowser,
  openDashboard,
  findChromium
} = require('./sweep-kit');

const args = process.argv.slice(2);

const option = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

const WIDTH = Number(option('--width') || 1366);
const ONLY = option('--only');
const VIEW = option('--view');
const LIST = args.includes('--list');
const WAIT = Number(option('--wait') || 6000);
const JSON_OUT = option('--json');

/* Controls that change what the check itself relies on: demo data, the page's language, who may use the app. */
const LEAVE = [
  '#demo-toggle',
  '#demo-setting',
  '#language-choice',
  '#setup-language',
  '[name="pair-mode"]',
  '#pair-mode',
  '[data-mode-choice]',
  '#security-mode',
  '[name="sec-mode"]',
  '[data-sec]',
  '.t3-tag',
  '#feature-search',
  '#set-search'
];

/* In the page: number every control a person can change outside the sidebar, and describe it. `kind` is 'stick' (every
 * control) or 'edits' (fields that take typing). The key of a control is its id, or its name and value, or its place
 * under the nearest element with an id, so it can be found again after a reload or a redraw. */
function markControls({ kind, leave }) {
  const typing = ['text', 'search', 'number', 'url', 'email', 'tel', ''];
  const out = [];
  const seen = new Map();

  const pathOf = node => {
    const parts = [];
    for (let p = node; p && p !== document.body; p = p.parentElement) {
      if (p.id) {
        parts.unshift('#' + p.id);
        break;
      }
      const same = p.parentElement
        ? [...p.parentElement.children].filter(c => c.tagName === p.tagName)
        : [p];
      parts.unshift(p.tagName.toLowerCase() + ':' + same.indexOf(p));
    }

    return parts.join('>');
  };

  const groupOf = el => pathOf(el.closest('[role="radiogroup"]') || el.parentElement);

  const visible = el => {
    if (el.closest('[hidden], [inert]')) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    return (
      !el.checkVisibility ||
      el.checkVisibility({
        opacityProperty: true,
        visibilityProperty: true,
        contentVisibilityAuto: true
      })
    );
  };

  const selector =
    kind === 'edits'
      ? 'input, textarea'
      : 'input, select, textarea, [role="radio"], button[aria-pressed]';

  for (const el of document.querySelectorAll(selector)) {
    if (
      el.closest(
        '#rail, .rail, nav[aria-label="Places"], #pagebar, #pagebar-tabs, .topbar, header.top'
      )
    )
      continue;

    if (leave.some(sel => el.matches(sel))) continue;
    if (el.disabled || el.readOnly || el.getAttribute('aria-disabled') === 'true') continue;

    // A button that keeps a choice: one of a row of round choices (role=radio) or a switch button (aria-pressed).
    const button = el.tagName !== 'INPUT' && el.tagName !== 'SELECT' && el.tagName !== 'TEXTAREA';

    // Switch buttons side by side (°C and °F, a row of colours) keep one choice between them, like round choices.
    const row =
      button && el.parentElement
        ? el.parentElement.querySelectorAll(':scope > [aria-pressed]').length
        : 0;
    const type = button
      ? el.getAttribute('role') === 'radio' || row > 1
        ? 'choice'
        : 'toggle'
      : el.tagName === 'INPUT'
        ? (el.getAttribute('type') || '').toLowerCase()
        : el.tagName.toLowerCase();

    if (
      [
        'password',
        'file',
        'color',
        'date',
        'time',
        'datetime-local',
        'month',
        'week',
        'hidden',
        'submit',
        'button',
        'reset',
        'image'
      ].includes(type)
    )
      continue;

    if (
      kind === 'edits' &&
      !(el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && typing.includes(type)))
    )
      continue;

    // A switch hides its own box and shows a drawn track: the label is what a person sees and presses.
    const shown = visible(el) || [...(el.labels || [])].some(visible);
    if (!shown) continue;
    if (el.closest('dialog') && !el.closest('dialog[open]')) continue;
    let path = '';

    if (el.id) path = '#' + el.id;
    else {
      const parts = [];
      for (let p = el; p && p !== document.body; p = p.parentElement) {
        if (p.id) {
          parts.unshift('#' + p.id);
          break;
        }
        const same = p.parentElement
          ? [...p.parentElement.children].filter(c => c.tagName === p.tagName)
          : [p];
        parts.unshift(p.tagName.toLowerCase() + ':' + same.indexOf(p));
      }

      path =
        parts.join('>') +
        (el.name ? `[${el.name}]` : '') +
        (type === 'radio' || type === 'checkbox' ? `=${el.value}` : '');
      if (button) {
        const data = [...el.attributes].find(
          a => a.name.startsWith('data-') && a.name !== 'data-check'
        );
        if (data)
          path =
            (el.closest('[id]') ? '#' + el.closest('[id]').id + '>' : '') +
            `[${data.name}="${data.value}"]`;
      }
    }

    const n = (seen.get(path) || 0) + 1;

    seen.set(path, n);
    const key = n > 1 ? `${path}#${n}` : path;
    const words = (
      (el.labels && el.labels[0] && el.labels[0].innerText) ||
      el.getAttribute('aria-label') ||
      (button ? el.innerText : '') ||
      el.placeholder ||
      el.title ||
      el.name ||
      ''
    )
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 60);

    el.setAttribute('data-check', key);
    const group = type === 'radio' ? el.name || path : type === 'choice' ? groupOf(el) : '';
    const value =
      type === 'checkbox' || type === 'radio'
        ? el.checked
        : button
          ? el.getAttribute(
              el.getAttribute('role') === 'radio' ? 'aria-checked' : 'aria-pressed'
            ) === 'true'
          : el.value;

    out.push({ key, type, words, group, value });
  }

  return out;
}

/* In the page: change one control as a person would, or put a value back. Returns the value it now shows, or null. */
function changeControl({ key, to }) {
  const el = [...document.querySelectorAll('[data-check]')].find(
    e => e.getAttribute('data-check') === key
  );
  if (!el) return null;

  const fire = () => {
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  };

  const type =
    el.tagName === 'INPUT'
      ? (el.getAttribute('type') || 'text').toLowerCase()
      : el.tagName.toLowerCase();

  if (el.getAttribute('role') === 'radio' || el.hasAttribute('aria-pressed')) {
    const attr = el.getAttribute('role') === 'radio' ? 'aria-checked' : 'aria-pressed';
    const now = () => el.getAttribute(attr) === 'true';
    const want = to === undefined ? (attr === 'aria-checked' ? true : !now()) : to;
    if (now() !== want) el.click();
    const after = [...document.querySelectorAll('[data-check]')].find(
      e => e.getAttribute('data-check') === key
    );
    return after ? after.getAttribute(attr) === 'true' : want;
  }

  if (type === 'checkbox' || type === 'radio') {
    const want = to === undefined ? (type === 'radio' ? true : !el.checked) : to;
    if (el.checked !== want) el.click();
    return el.checked;
  }

  if (type === 'select') {
    if (to !== undefined) el.value = to;
    else {
      const options = [...el.options].filter(o => !o.disabled && o.value !== el.value);
      if (!options.length) return null;
      el.value = options[0].value;
    }

    fire();
    return el.value;
  }

  if (type === 'range' || type === 'number') {
    if (to !== undefined) el.value = to;
    else {
      const step = Number(el.step) > 0 ? Number(el.step) : 1;
      const min = el.min !== '' ? Number(el.min) : -Infinity;
      const max = el.max !== '' ? Number(el.max) : Infinity;
      const now = el.value === '' ? (Number.isFinite(min) ? min : 0) : Number(el.value);
      let next = now + step <= max ? now + step : now - step;
      if (next < min) next = min;
      el.value = String(Math.round(next * 1e6) / 1e6);
    }

    fire();
    return el.value;
  }

  el.value = to !== undefined ? to : el.value ? el.value + ' kept' : 'Kept 42';
  fire();
  el.dispatchEvent(new Event('blur'));

  return el.value;
}

async function main() {
  const playwright = loadPlaywright();
  if (args.includes('--probe')) {
    const exe = findChromium(playwright);
    console.log(exe ? `Ready: ${exe}` : 'No Chromium found');
    process.exit(exe ? 0 : 2);
  }

  const server = await startServer();
  const { browser, context } = await openBrowser(playwright, WIDTH);

  // Count every write to the browser's storage, with its key.
  await context.addInitScript(() => {
    window.__writes = [];
    const set = Storage.prototype.setItem;
    const remove = Storage.prototype.removeItem;
    Storage.prototype.setItem = function (k, v) {
      window.__writes.push(String(k));
      return set.call(this, k, v);
    };
    Storage.prototype.removeItem = function (k) {
      window.__writes.push(String(k));
      return remove.call(this, k);
    };
  });

  const page = await context.newPage();
  const errors = [];

  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.dismiss().catch(() => {}));
  page.on('popup', p => p.close().catch(() => {}));
  let sent = [];

  // Reports of where the person is (the hand-off to another device) and the tester record are not settings.
  const REPORTS = /^\/api\/(handoff|tester)\b/;

  page.on('request', r => {
    const route = r.url().replace(server.base, '').split('?')[0];
    if (
      !['GET', 'HEAD', 'OPTIONS'].includes(r.method()) &&
      route.startsWith('/api/') &&
      !REPORTS.test(route)
    )
      sent.push(r.method() + ' ' + route);
  });

  await openDashboard(page, server.base);
  const sections = await page.evaluate(() =>
    typeof SECTIONS === 'object'
      ? Object.fromEntries(Object.entries(SECTIONS).map(([t, g]) => [t, g.map(x => x[0])]))
      : {}
  );
  const tabs = [...new Set(readPlaces().map(p => p.tab))];
  const views = [];

  for (const tab of tabs) {
    if (sections[tab])
      for (const part of sections[tab]) views.push({ name: `${tab}/${part}`, tab, part });
    else views.push({ name: tab, tab, part: null });
  }

  const chosen = views.filter(v => !VIEW || VIEW.split(',').some(w => v.name.includes(w)));

  const open = async view => {
    await page.evaluate(v => {
      if (typeof showTab === 'function') showTab(v.tab);
      if (v.part && typeof Sections === 'object') Sections.choose(v.tab, v.part, false);
    }, view);
    await page.waitForTimeout(900);
    await page.keyboard.press('Escape').catch(() => {});
  };

  const reload = async () => {
    await page.reload({ waitUntil: 'load' });
    await page.waitForSelector('body[data-tab]', { timeout: 15000 });
    await page.keyboard.press('Escape');
    await page.waitForTimeout(600);
  };

  const writesNow = () => page.evaluate(() => window.__writes.splice(0));

  const report = { width: WIDTH, views: [], errors: [] };

  for (const view of chosen) {
    const found = {
      name: view.name,
      settings: 0,
      notStored: 0,
      stuck: [],
      gone: [],
      lost: [],
      focus: null,
      fields: 0
    };
    await open(view);

    if (LIST) {
      const s = await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
      const e = await page.evaluate(markControls, { kind: 'edits', leave: LEAVE });
      console.log(`${view.name}: ${s.length} control(s), ${e.length} typing field(s)`);
      for (const c of s) console.log(`    ${c.type.padEnd(9)} ${c.key}  "${c.words}"`);
      continue;
    }

    if (ONLY !== 'edits') {
      // What the page writes and sends by itself in a moment, so it is not taken for a setting.
      await writesNow();
      sent = [];
      await page.waitForTimeout(3500);
      const background = new Set([...(await writesNow()), ...sent]);
      const settings = [];
      const others = [];
      const done = new Set();

      for (let round = 0; round < 80; round++) {
        const controls = await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
        const c = controls.find(x => !done.has(x.key));
        if (!c) break;
        done.add(c.key);

        // One choice per group of round buttons: the one that is not chosen yet. The chosen one is what goes back.
        if (c.type === 'radio' || c.type === 'choice') {
          for (const x of controls) if (x.group === c.group) done.add(x.key);
          const pick = controls.find(x => x.group === c.group && !x.value);
          const was = controls.find(x => x.group === c.group && x.value);
          if (!pick) continue;
          Object.assign(c, pick, { restoreKey: was ? was.key : null });
        }

        await writesNow();
        sent = [];
        const now = await page.evaluate(changeControl, { key: c.key });
        if (now === null) continue;
        await page.waitForTimeout(800);
        const wrote = [...(await writesNow()), ...sent].filter(w => !background.has(w));

        // What the control shows once the screen has answered the change (a redraw may have replaced it).
        const shown = (await page.evaluate(markControls, { kind: 'stick', leave: LEAVE })).find(
          x => x.key === c.key
        );

        if (wrote.length)
          settings.push({
            ...c,
            set: shown ? shown.value : now,
            wrote: [...new Set(wrote)].slice(0, 3)
          });
        else {
          found.notStored++;
          others.push(c);
        }

        await page.keyboard.press('Escape').catch(() => {});
      }

      found.settings = settings.length;

      // Read every setting back after a reload, then put them all back. A setting that a later change hid (a colour set
      // that only the Glass look shows) is tried once more on its own, with the others back as they were.
      const readBack = async (list, alsoBack = []) => {
        await reload();
        await open(view);
        await page.waitForTimeout(1200);
        await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
        const hidden = [];

        for (const s of list) {
          const after = await page.evaluate(key => {
            const el = [...document.querySelectorAll('[data-check]')].find(
              e => e.getAttribute('data-check') === key
            );
            if (!el) return { missing: true };
            if (el.getAttribute('role') === 'radio')
              return { value: el.getAttribute('aria-checked') === 'true' };
            if (el.hasAttribute('aria-pressed'))
              return { value: el.getAttribute('aria-pressed') === 'true' };
            return { value: el.type === 'checkbox' || el.type === 'radio' ? el.checked : el.value };
          }, s.key);
          if (after.missing) hidden.push(s);
          else if (String(after.value) !== String(s.set))
            found.stuck.push({
              key: s.key,
              words: s.words,
              was: s.value,
              set: s.set,
              after: after.value,
              wrote: s.wrote
            });
        }

        // Put everything back, the last change first, so one setting that hides another comes back in order.
        for (const s of [...alsoBack, ...list].reverse()) {
          await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
          if (s.type === 'radio' || s.type === 'choice') {
            if (s.restoreKey) await page.evaluate(changeControl, { key: s.restoreKey, to: true });
          } else await page.evaluate(changeControl, { key: s.key, to: s.value });
          await page.waitForTimeout(150);
        }

        await page.waitForTimeout(400);
        await reload();
        await open(view);

        return hidden;
      };

      // A control that stored nothing is put back too, in case it stored something later than the wait.
      if (others.length && !settings.length) {
        for (const s of others.slice().reverse()) {
          await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
          if (s.type === 'radio' || s.type === 'choice') {
            if (s.restoreKey) await page.evaluate(changeControl, { key: s.restoreKey, to: true });
          } else await page.evaluate(changeControl, { key: s.key, to: s.value });
        }

        await page.waitForTimeout(900);
        await reload();
        await open(view);
      }

      if (settings.length) {
        const hidden = await readBack(settings, others);
        const again = [];

        for (const s of hidden) {
          await page.evaluate(markControls, { kind: 'stick', leave: LEAVE });
          const now = await page.evaluate(changeControl, {
            key: s.key,
            to: s.type === 'radio' || s.type === 'choice' ? true : s.set
          });
          if (now === null) found.gone.push({ key: s.key, words: s.words });
          else {
            await page.waitForTimeout(450);
            again.push(s);
          }
        }

        if (again.length)
          for (const s of await readBack(again)) found.gone.push({ key: s.key, words: s.words });
      }
    }

    if (ONLY !== 'stick') {
      const fields = await page.evaluate(markControls, { kind: 'edits', leave: LEAVE });
      found.fields = fields.length;
      if (fields.length) {
        const typed = [];
        for (const [i, f] of fields.entries()) {
          const value =
            f.type === 'number'
              ? await page.evaluate(key => {
                  const el = [...document.querySelectorAll('[data-check]')].find(
                    e => e.getAttribute('data-check') === key
                  );
                  if (!el) return null;
                  const step = Number(el.step) > 0 ? Number(el.step) : 1;
                  const min = el.min !== '' ? Number(el.min) : 0;
                  const max = el.max !== '' ? Number(el.max) : min + 100 * step;
                  const now = el.value === '' ? null : Number(el.value);
                  let v = Math.round((min + (max - min) * 0.37) / step) * step;
                  if (v === now) v = v + step <= max ? v + step : v - step;
                  return String(Math.round(v * 1e6) / 1e6);
                }, f.key)
              : `Typed ${i + 1}`;
          if (value === null) continue;

          // Typed with the keyboard into the focused field, as a person would: a screen that redraws on focus or Tab
          // and puts the focus back gets the keys in its new field.
          const focused = await page.evaluate(key => {
            const el = [...document.querySelectorAll('[data-check]')].find(
              e => e.getAttribute('data-check') === key
            );
            if (!el) return false;
            el.focus();
            return document.activeElement === el;
          }, f.key);
          if (!focused) continue;
          await page.keyboard.press('ControlOrMeta+A');
          await page.keyboard.type(value, { delay: 10 });
          typed.push({ ...f, typed: value });
        }

        if (typed.length) {
          await page.evaluate(key => {
            const el = [...document.querySelectorAll('[data-check]')].find(
              e => e.getAttribute('data-check') === key
            );
            if (el) {
              el.__checkFirst = true;
              el.focus();
            }
          }, typed[0].key);
          await page.waitForTimeout(WAIT);
          const result = await page.evaluate(list => {
            const marked = new Map(
              [...document.querySelectorAll('[data-check]')].map(e => [
                e.getAttribute('data-check'),
                e
              ])
            );
            const a = document.activeElement;
            const lost = [];

            for (const f of list) {
              const el = marked.get(f.key);
              if (!el)
                lost.push({ key: f.key, words: f.words, typed: f.typed, now: null, redrawn: true });
              else if (el.value !== f.typed)
                lost.push({
                  key: f.key,
                  words: f.words,
                  typed: f.typed,
                  now: el.value,
                  redrawn: false
                });
            }

            const first = marked.get(list[0].key);
            const focus =
              first && first.__checkFirst && a === first
                ? null
                : a
                  ? a.tagName.toLowerCase() + (a.id ? '#' + a.id : '')
                  : 'nothing';

            return { lost, focus };
          }, typed);

          // A field the screen replaced is found again by its key: when the new one shows the typed words, nothing was lost.
          await page.evaluate(markControls, { kind: 'edits', leave: LEAVE });
          for (const l of result.lost) {
            const again = await page.evaluate(key => {
              const el = [...document.querySelectorAll('[data-check]')].find(
                e => e.getAttribute('data-check') === key
              );
              return el ? el.value : null;
            }, l.key);
            if (l.redrawn && again === l.typed) continue;
            found.lost.push({ ...l, now: again });
          }

          found.focus = result.focus;
          found.typed = typed.length;

          // Anything the typing saved is put back to what it was.
          await reload();
          await open(view);
          await page.evaluate(markControls, { kind: 'edits', leave: LEAVE });
          for (const f of typed)
            await page.evaluate(changeControl, { key: f.key, to: String(f.value) });
          await page.waitForTimeout(400);
          await reload();
        }
      }
    }

    report.views.push(found);
    const parts = [];

    if (ONLY !== 'edits')
      parts.push(
        `settings ${found.settings} (did not stick ${found.stuck.length}, gone ${found.gone.length}), stores nothing ${found.notStored}`
      );
    if (ONLY !== 'stick')
      parts.push(
        `typed into ${found.typed || 0} (lost ${found.lost.length}${found.focus ? ', focus lost' : ''})`
      );
    console.log(`${view.name.padEnd(22)} ${parts.join('; ')}`);
    for (const s of found.stuck)
      console.log(
        `    did not stick: "${s.words}" ${s.key}: set ${JSON.stringify(s.set)}, after a reload ${JSON.stringify(s.after)} (wrote ${s.wrote.join(', ')})`
      );
    for (const g of found.gone) console.log(`    gone after a reload: "${g.words}" ${g.key}`);
    for (const l of found.lost)
      console.log(
        `    edit lost${l.redrawn ? ' (redrawn)' : ''}: "${l.words}" ${l.key}: typed ${JSON.stringify(l.typed)}, now ${JSON.stringify(l.now)}`
      );
    if (found.focus) console.log(`    focus lost: the first field gave it up to ${found.focus}`);
  }

  report.errors = [...new Set(errors)];
  if (errors.length) {
    console.log('\nScript errors:');
    for (const e of report.errors.slice(0, 20)) console.log('  ' + e);
  }
  if (JSON_OUT) fs.writeFileSync(JSON_OUT, JSON.stringify(report, null, 2));
  await browser.close();
  server.child.kill();
  const count = report.views.reduce(
    (n, v) => n + v.stuck.length + v.lost.length + (v.focus ? 1 : 0),
    0
  );
  if (!LIST) console.log(`\n${count} finding(s), ${report.errors.length} script error(s).`);
  process.exit(!LIST && (count || report.errors.length) ? 1 : 0);
}

main().catch(e => {
  console.error(e.stack || String(e));
  process.exit(2);
});

#!/usr/bin/env node
// Presses every button on every screen and lists the ones that do nothing.
// Needs Playwright for Node and a Chromium (DEJAVU_BROWSER names the file).
// Exit code 1 when any dead button is found.
//
//     node tools/button-sweep.js               its own server on a scratch data folder, demo data, 1366 px
//     node tools/button-sweep.js --with one    none, one, several, or gone (a printer that went off) instead of demo data
//     node tools/button-sweep.js --with site   the online demo, without an app server
//     node tools/button-sweep.js --deep        also the buttons in the windows, sheets and menus the first press opens
//     node tools/button-sweep.js --width 390   a phone-width window
//     node tools/button-sweep.js --place files only the places whose id has this text (=files: that one)
//     node tools/button-sweep.js --part 1/3    every third place, to run three at once
//     node tools/button-sweep.js --json FILE   also writes the findings as JSON
//
// In each place from frontend/rail.js every visible, enabled button,
// role=button and in-page link outside the sidebar is pressed once. It did
// something if, within a short wait, the page changes in a part that doesn't
// redraw by itself, the address changes, a new request goes out, a dialog,
// file chooser, download or window opens, or the focus moves. Then the screen
// is put back (Escape, the dialog closed, the place opened again).
//
// Buttons that say they end, delete or restart something aren't pressed, only
// counted. Read the findings as leads: a button may answer later than the
// wait, or change something on another screen.
const fs = require('fs');
const {
  readPlaces,
  startServer,
  startSite,
  loadPlaywright,
  openBrowser,
  addPrinter,
  openDashboard
} = require('./sweep-kit');

const args = process.argv.slice(2);

const option = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};

const WIDTH = Number(option('--width') || 1366);
const ONLY = option('--place');
const JSON_OUT = option('--json');
const WITH = option('--with') || 'demo';
const DEEP = args.includes('--deep');
const [PART, PARTS] = (option('--part') || '1/1').split('/').map(Number);

// Words of a button that ends, deletes or restarts something: not pressed, so
// later presses meet the same screen.
const RISKY =
  /\b(delete|remove|forget|reset|erase|halt|emergency|stop|cancel print|abort|sign out|log out|restart|shut ?down|update now|install|uninstall|clear (all|everything|history)|wipe|unpair|revoke)\b/i;

// In the page: mark every pressable thing outside the sidebar with a number,
// and describe it.
function markButtons(risky) {
  const re = new RegExp(risky, 'i');
  const seen = [];
  // a mark left on a button that is hidden now would be pressed in its place
  for (const el of document.querySelectorAll('[data-sweep]')) el.removeAttribute('data-sweep');
  const all = document.querySelectorAll('button, [role="button"], a[href^="#"]');
  let n = 0;

  for (const el of all) {
    if (el.closest('#rail, .rail, nav[aria-label="Places"], #pagebar-tabs')) continue;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
    if (el.closest('[hidden], [inert]')) continue;
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);

    if (
      r.width < 2 ||
      r.height < 2 ||
      style.visibility === 'hidden' ||
      style.display === 'none' ||
      Number(style.opacity) === 0
    )
      continue;

    // A see-through or hidden parent hides the button from a person too.
    if (
      el.checkVisibility &&
      !el.checkVisibility({
        opacityProperty: true,
        visibilityProperty: true,
        contentVisibilityAuto: true
      })
    )
      continue;

    const words = (
      el.getAttribute('aria-label') ||
      el.innerText ||
      el.getAttribute('title') ||
      el.getAttribute('data-tip') ||
      ''
    )
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 70);
    const id = 'b' + n++;

    el.setAttribute('data-sweep', id);
    const where = [];

    for (let p = el; p && p !== document.body && where.length < 3; p = p.parentElement) {
      if (p.id) {
        where.unshift('#' + p.id);
        break;
      }
      if (p.classList && p.classList.length) where.unshift('.' + p.classList[0]);
    }

    // figures change while the sweep runs, so they don't tell buttons apart
    const base = words.replace(/\d+/g, '#') + ' | ' + where.join(' ');
    const ordinal = seen.filter(x => x.base === base).length;

    seen.push({
      id,
      words,
      where: where.join(' '),
      base,
      key: base + ' | ' + ordinal,
      ordinal,
      chosen: el.matches(
        '.active, .is-on, [aria-pressed="true"], [aria-selected="true"], [aria-checked="true"], [aria-current]'
      ),
      risky: re.test(words)
    });
  }

  return seen;
}

// In the page: a key for each node that changes, so the parts that change by
// themselves can be left out.
function startWatching() {
  const keyOf = node => {
    const el = node.nodeType === 1 ? node : node.parentElement;
    const parts = [];

    for (let p = el; p && p !== document.documentElement && parts.length < 6; p = p.parentElement) {
      parts.unshift(
        p.id
          ? '#' + p.id
          : p.tagName +
              ':' +
              Array.prototype.indexOf.call(p.parentElement ? p.parentElement.children : [], p)
      );
      if (p.id) break;
    }

    return parts.join('>');
  };

  window.__sweep = { keys: new Set() };
  if (window.__sweepObs) window.__sweepObs.disconnect();
  window.__sweepObs = new MutationObserver(list => {
    for (const m of list) {
      if (m.type === 'attributes' && m.attributeName === 'data-sweep') continue;
      window.__sweep.keys.add(keyOf(m.target));
    }
  });

  window.__sweepObs.observe(document.documentElement, {
    subtree: true,
    childList: true,
    attributes: true,
    characterData: true
  });
}

async function main() {
  const playwright = loadPlaywright();
  const server = WITH === 'site' ? await startSite() : await startServer();
  const { browser, context } = await openBrowser(playwright, WIDTH, { acceptDownloads: true });
  const page = await context.newPage();
  const errors = [];
  let events = [];

  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => {
    events.push('dialog');
    d.dismiss().catch(() => {});
  });
  page.on('filechooser', () => events.push('file chooser'));
  page.on('download', () => events.push('download'));
  page.on('popup', p => {
    events.push('window');
    p.close().catch(() => {});
  });
  let requests = [];

  page.on('request', r =>
    requests.push(
      r.method() +
        ' ' +
        r
          .url()
          .replace(server.base, '')
          .replace(/[?&]_=\d+/, '')
    )
  );

  const printers = [];
  const count = { one: 1, gone: 1, several: 3 }[WITH] || 0;
  for (let n = 1; n <= count; n++) printers.push(await addPrinter(server.base, 'Printer ' + n));
  if (WITH === 'gone') {
    printers[0].stop();
    await new Promise(r => setTimeout(r, 4000));
  }
  await openDashboard(page, server.base, WITH === 'demo' || (WITH === 'site' && 'site'));

  const places = readPlaces()
    .filter(p => !ONLY || (ONLY[0] === '=' ? p.id === ONLY.slice(1) : p.id.includes(ONLY)))
    .filter((p, i) => i % PARTS === PART - 1);
  const report = { width: WIDTH, places: [] };

  const goPlace = async place => {
    await page.evaluate(id => {
      if (location.hash !== '#/' + id) location.hash = '#/' + id;
    }, place.id);
    await page
      .waitForFunction(tab => document.body.dataset.tab === tab, place.tab, { timeout: 8000 })
      .catch(() => {});
  };

  const tidy = async place => {
    await page.keyboard.press('Escape').catch(() => {});
    await page
      .evaluate(() => {
        for (const d of document.querySelectorAll('dialog[open]')) d.close();
      })
      .catch(() => {});
    await goPlace(place);
  };

  const mark = () => page.evaluate(markButtons, RISKY.source);

  const click = id =>
    page
      .evaluate(id => {
        const el = document.querySelector(`[data-sweep="${id}"]`);
        if (!el) return false;
        el.click();
        return true;
      }, id)
      .catch(() => false);

  // Presses one button and says what came of it: null when it was gone.
  // The element's own click() doesn't wait for animations or a cover, so a
  // slow screen doesn't stall the sweep. It also presses a button under a
  // cover, which a person couldn't.
  const byItself = new Set();
  const press = async key => {
    let target = (await mark()).find(x => x.key === key);
    if (!target) return null;
    await page.evaluate(id => {
      const el = document.querySelector(`[data-sweep="${id}"]`);
      if (el) el.scrollIntoView({ block: 'center' });
    }, target.id);

    // What changes by itself: watch for a moment without pressing anything,
    // longer the first time on a screen.
    await page.evaluate(startWatching);
    requests = [];
    await page.waitForTimeout(byItself.size ? 150 : 700);
    for (const k of await page.evaluate(() => [...window.__sweep.keys])) byItself.add(k);
    const repeating = new Set(requests);
    target = (await mark()).find(x => x.key === key);
    if (!target) return null;

    const now = id =>
      page.evaluate(id => {
        const f = document.activeElement;
        return {
          url: location.href,
          changed: [...window.__sweep.keys],
          focus:
            f && f.getAttribute('data-sweep') !== id
              ? f.outerHTML.replace(/ data-sweep="[^"]*"/, '').slice(0, 80)
              : 'self'
        };
      }, id);

    const before = await now(target.id);
    await page.evaluate(startWatching);
    requests = [];
    events = [];
    if (!(await click(target.id))) return null;

    // most answer at once, the slowest get 1.2 seconds
    let moved, changed, alive;
    for (let i = 0; i < 6 && !alive; i++) {
      await page.waitForTimeout(200);
      const after = await now(target.id).catch(() => ({ url: 'navigated', changed: ['page'] }));
      changed = after.changed.filter(k => !byItself.has(k)).length;
      moved = after.url !== before.url;
      alive =
        changed > 0 ||
        moved ||
        requests.some(r => !repeating.has(r)) ||
        events.length > 0 ||
        (after.focus !== before.focus && after.focus !== 'self' && !/^<body/.test(after.focus));
    }
    await page.waitForTimeout(150);
    // the option that is chosen already has nothing to do
    alive = alive || target.chosen;
    return { button: target, alive, moved, messy: moved || events.length > 0 || changed > 0 };
  };

  for (const place of places) {
    byItself.clear();
    await goPlace(place);
    await page.waitForTimeout(700);
    await page.keyboard.press('Escape');
    const found = { id: place.id, pressed: 0, skipped: 0, gone: 0, dead: [], missed: [] };
    const seen = new Set(); // every button met, by its text and place
    const skipped = new Set();
    const inside = []; // [the button that opened it, the button in it]
    const tries = new Map();
    const done = new Set();

    const note = (got, key) => {
      found.pressed++;
      if (!got.alive)
        found.dead.push({
          words: got.button.words || '(no words)',
          where: got.button.where,
          after: key
        });
    };

    // Mark the screen again before every press, because a press or the tidy-up
    // can redraw it. The next button is the first whose text and place haven't
    // been pressed yet.
    for (let round = 0; round < 160; round++) {
      const buttons = await mark();
      for (const x of buttons) {
        seen.add(x.key);
        if (x.risky) skipped.add(x.key);
      }
      const b = buttons.find(x => !x.risky && !done.has(x.key) && !(DEEP && x.ordinal > 2));
      if (!b) break;

      // A screen that redraws on every reading replaces its buttons: one that
      // vanished is tried again, three times at most.
      tries.set(b.key, (tries.get(b.key) || 0) + 1);
      if (tries.get(b.key) >= 3) done.add(b.key);
      const got = await press(b.key);
      if (!got) {
        if (done.has(b.key)) found.gone++;
        continue;
      }
      done.add(b.key);
      note(got, '');
      if (DEEP && got.messy && !got.moved)
        for (const x of await mark().catch(() => [])) {
          if (seen.has(x.key) || x.ordinal > 2) continue;
          seen.add(x.key);
          if (x.risky) skipped.add(x.key);
          else inside.push([b.key, x.key]);
        }
      if (got.messy) await tidy(place);
    }

    for (const [opener, key] of inside) {
      await tidy(place);
      const now = await mark();
      // The opener's words can change once it was pressed ("3 new"), its place doesn't.
      const o =
        now.find(x => x.key === opener) ||
        now.find(x => x.where && x.where === opener.split(' | ')[1]);
      if (o && !now.some(x => x.key === key)) {
        await click(o.id);
        await page.waitForTimeout(700);
      }
      const got = await press(key);
      if (got) note(got, opener.split(' | ')[0]);
      else {
        found.gone++;
        found.missed.push(`${o ? '' : 'not found: '}${opener} > ${key}`);
      }
    }

    found.skipped = skipped.size;
    report.places.push(found);
    const line = `${place.id.padEnd(12)} pressed ${String(found.pressed).padStart(3)}, not pressed ${found.skipped}, gone ${found.gone}, dead ${found.dead.length}`;

    console.log(line);
    for (const d of found.dead)
      console.log(`    dead: "${d.words}" at ${d.where}${d.after ? `, after "${d.after}"` : ''}`);
  }

  if (errors.length) {
    console.log('\nScript errors while pressing:');
    for (const e of [...new Set(errors)].slice(0, 20)) console.log('  ' + e);
  }
  report.errors = [...new Set(errors)];
  if (JSON_OUT) fs.writeFileSync(JSON_OUT, JSON.stringify(report, null, 2));
  await browser.close();
  server.child.kill();
  for (const p of printers) p.stop();
  const dead = report.places.reduce((n, p) => n + p.dead.length, 0);

  console.log(`\n${dead} dead button(s), ${report.errors.length} script error(s).`);
  process.exit(dead || report.errors.length ? 1 : 0);
}

main().catch(e => {
  console.error(e.stack || String(e));
  process.exit(2);
});

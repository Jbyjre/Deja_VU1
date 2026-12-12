#!/usr/bin/env node
/* Press every button on every screen with demo data, and list the ones that do nothing.
 *
 *   node tools/button-sweep.js               starts its own server on a scratch data folder, 1366 px
 *   node tools/button-sweep.js --width 390   a phone-width window
 *   node tools/button-sweep.js --place files only the places whose id has this text
 *   node tools/button-sweep.js --json FILE   also writes the findings as JSON
 *
 * For each place in the sidebar (read from frontend/rail.js), every visible, enabled button, role=button and in-page
 * link outside the sidebar is pressed once. A press counts as doing something when, within a short wait, any of these
 * happens (the press is the element's own click(), after scrolling it into view): the page changes in a part that did not change by itself in the moment before (live readings redraw all the
 * time, so those parts are measured first and left out), the address changes, a request goes out that was not already
 * repeating, a dialog, file chooser, download or new window opens, or focus moves to another element. A press that does
 * none of these is listed as dead, with its words and where it is. After each press the screen is put back (Escape, an
 * open dialog closed, the place opened again). Buttons whose words say they end, delete or restart something are not
 * pressed, and the report counts them. Findings are leads to read, not verdicts: a button may answer only after a longer
 * wait, or change something only a later screen shows. Exit code 1 when any dead button is found.
 * Needs Playwright for Node and a Chromium (DEJAVU_BROWSER names the file if it is somewhere unusual). */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const option = name => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : null;
};
const WIDTH = Number(option('--width') || 1366);
const ONLY = option('--place');
const JSON_OUT = option('--json');
/* Words of a button that ends, deletes or restarts something: not pressed, so later presses meet the same screen. */
const RISKY = /\b(delete|remove|forget|reset|erase|halt|emergency|stop|cancel print|abort|sign out|log out|restart|shut ?down|update now|install|uninstall|clear (all|everything|history)|wipe|unpair|revoke)\b/i;

function findChromium(playwright) {
  const candidates = [process.env.DEJAVU_BROWSER, '/usr/bin/chromium', '/opt/pw-browsers/chromium', '/usr/bin/chromium-browser'];
  try {
    candidates.push(playwright.chromium.executablePath());
  } catch (e) {
    /* no bundled browser */
  }
  return candidates.find(p => p && fs.existsSync(p)) || null;
}

function readPlaces() {
  const src = fs.readFileSync(path.join(ROOT, 'frontend', 'rail.js'), 'utf8');
  const block = src.slice(src.indexOf('const DEST = ['), src.indexOf('].map(([id, label, place, tab, part, sep, hide])'));
  const rows = [...block.matchAll(/\['([a-z]+)',\s*'([^']+)',\s*'([a-z]+)',\s*'([a-z]+)'/g)];
  return rows.map(m => ({ id: m[1], label: m[2], tab: m[4] }));
}

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

function healthy(url) {
  return new Promise(resolve => {
    http.get(url, res => {
      res.resume();
      resolve(res.statusCode === 200);
    }).on('error', () => resolve(false));
  });
}

async function startServer() {
  const port = await freePort();
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-sweep-'));
  const env = { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1', DEJAVU_TESTER: '0' };
  const child = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], { cwd: ROOT, env, stdio: 'ignore' });
  const base = 'http://127.0.0.1:' + port;
  for (let i = 0; i < 100; i++) {
    if (await healthy(base + '/api/health')) return { base, child };
    await new Promise(r => setTimeout(r, 200));
  }
  child.kill();
  throw new Error('The server did not answer /api/health within 20 seconds');
}

/* In the page: mark every pressable thing outside the sidebar with a number, and describe it. */
function markButtons(risky) {
  const re = new RegExp(risky, 'i');
  const seen = [];
  const all = document.querySelectorAll('button, [role="button"], a[href^="#"]');
  let n = 0;
  for (const el of all) {
    if (el.closest('#rail, .rail, nav[aria-label="Places"], #pagebar-tabs')) continue;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
    if (el.closest('[hidden], [inert]')) continue;
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (r.width < 2 || r.height < 2 || style.visibility === 'hidden' || style.display === 'none' || Number(style.opacity) === 0) continue;
    // A parent that is see-through, hidden or not drawn hides the button from a person too.
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true })) continue;
    const words = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.getAttribute('data-tip') || '')
      .replace(/\s+/g, ' ').trim().slice(0, 70);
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
    const base = words + ' | ' + where.join(' ');
    const ordinal = seen.filter(x => x.base === base).length;
    seen.push({ id, words, where: where.join(' '), base, key: base + ' | ' + ordinal, risky: re.test(words) });
  }
  return seen;
}

/* In the page: a key for each node that changes, so the parts that change by themselves can be left out. */
function startWatching() {
  const keyOf = node => {
    const el = node.nodeType === 1 ? node : node.parentElement;
    const parts = [];
    for (let p = el; p && p !== document.documentElement && parts.length < 6; p = p.parentElement) {
      parts.unshift(p.id ? '#' + p.id : p.tagName + ':' + Array.prototype.indexOf.call(p.parentElement ? p.parentElement.children : [], p));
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
  window.__sweepObs.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
}

async function main() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (e) {
    console.log('Playwright for Node is not installed: nothing was checked.');
    process.exit(2);
  }
  const exe = findChromium(playwright);
  const server = await startServer();
  const browser = await playwright.chromium.launch({ executablePath: exe || undefined, args: ['--no-sandbox'] });
  const context = await browser.newContext({
    viewport: { width: WIDTH, height: WIDTH <= 720 ? 844 : 900 },
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    acceptDownloads: true
  });
  await context.addInitScript(() => {
    try {
      localStorage.setItem('dejavu1.setup-seen', '1');
    } catch (e) {
      /* storage refused */
    }
  });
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
  page.on('request', r => requests.push(r.method() + ' ' + r.url().replace(server.base, '').replace(/[?&]_=\d+/, '')));

  await page.goto(server.base + '/?dashboard', { waitUntil: 'load' });
  await page.waitForSelector('body[data-tab]', { timeout: 15000 });
  await page.keyboard.press('Escape');
  await page.evaluate(() => {
    const t = document.getElementById('demo-toggle');
    if (t && !t.checked) t.click();
  });
  await page.waitForTimeout(800);

  const places = readPlaces().filter(p => !ONLY || p.id.includes(ONLY));
  const report = { width: WIDTH, places: [] };
  const goPlace = async place => {
    await page.evaluate(id => {
      if (location.hash !== '#/' + id) location.hash = '#/' + id;
    }, place.id);
    await page.waitForFunction(tab => document.body.dataset.tab === tab, place.tab, { timeout: 8000 }).catch(() => {});
  };
  const tidy = async place => {
    await page.keyboard.press('Escape').catch(() => {});
    await page.evaluate(() => {
      for (const d of document.querySelectorAll('dialog[open]')) d.close();
    }).catch(() => {});
    await goPlace(place);
  };

  for (const place of places) {
    await goPlace(place);
    await page.waitForTimeout(700);
    await page.keyboard.press('Escape');
    const found = { id: place.id, pressed: 0, skipped: 0, gone: 0, dead: [] };
    const done = new Set();
    const skipped = new Set();
    const tries = new Map();
    // Mark the screen again before every press: a press or the tidy-up after it can redraw the screen, and the next
    // button is the first one whose words and place have not been pressed yet.
    for (let round = 0; round < 160; round++) {
      const buttons = await page.evaluate(markButtons, RISKY.source);
      for (const x of buttons) if (x.risky) skipped.add(x.key);
      const b = buttons.find(x => !x.risky && !done.has(x.key));
      if (!b) break;
      // A screen that redraws on every reading replaces its buttons: one that vanished is tried again, three times at most.
      tries.set(b.key, (tries.get(b.key) || 0) + 1);
      if (tries.get(b.key) >= 3) done.add(b.key);
      // Pressed with the element's own click(): no wait for animations or for a cover to move, so a slow screen does not
      // stall the sweep (a button under a cover is pressed too, which a person could not do).
      await page.evaluate(id => {
        const el = document.querySelector(`[data-sweep="${id}"]`);
        if (el) el.scrollIntoView({ block: 'center' });
      }, b.id);
      // What changes by itself: watch for a moment without pressing anything.
      await page.evaluate(startWatching);
      requests = [];
      await page.waitForTimeout(350);
      const quiet = await page.evaluate(() => [...window.__sweep.keys]);
      const repeating = new Set(requests);
      const fresh = await page.evaluate(markButtons, RISKY.source);
      const target = fresh.find(x => x.key === b.key);
      if (!target) {
        if (done.has(b.key)) found.gone++;
        continue;
      }
      const before = await page.evaluate(id => ({ url: location.href, focus: document.activeElement && document.activeElement.getAttribute('data-sweep') !== id ? document.activeElement.outerHTML.replace(/ data-sweep="[^"]*"/, "").slice(0, 80) : 'self' }), target.id);
      await page.evaluate(startWatching);
      requests = [];
      events = [];
      const clicked = target && await page.evaluate(id => {
        const el = document.querySelector(`[data-sweep="${id}"]`);
        if (!el) return false;
        el.click();
        return true;
      }, target.id).catch(() => false);
      if (!clicked) {
        if (done.has(b.key)) found.gone++;
        continue;
      }
      done.add(b.key);
      found.pressed++;
      await page.waitForTimeout(500);
      const after = await page.evaluate(
        args => {
          const changed = [...window.__sweep.keys].filter(k => !args.quiet.includes(k));
          const f = document.activeElement;
          const focus = f && f.getAttribute('data-sweep') !== args.id ? f.outerHTML.replace(/ data-sweep="[^"]*"/, "").slice(0, 80) : 'self';
          return { url: location.href, changed: changed.length, focus };
        },
        { quiet, id: target.id }
      ).catch(() => ({ url: 'navigated', changed: 1, focus: '' }));
      const newRequests = requests.filter(r => !repeating.has(r));
      const alive = after.changed > 0 || after.url !== before.url || newRequests.length > 0 || events.length > 0
        || (after.focus !== before.focus && after.focus !== 'self' && !/^<body/.test(after.focus));
      if (!alive) found.dead.push({ words: b.words || '(no words)', where: b.where });
      if (after.url !== before.url || events.length || after.changed) await tidy(place);
    }
    found.skipped = skipped.size;
    report.places.push(found);
    const line = `${place.id.padEnd(12)} pressed ${String(found.pressed).padStart(3)}, not pressed ${found.skipped}, gone ${found.gone}, dead ${found.dead.length}`;
    console.log(line);
    for (const d of found.dead) console.log(`    dead: "${d.words}" at ${d.where}`);
  }
  if (errors.length) {
    console.log('\nScript errors while pressing:');
    for (const e of [...new Set(errors)].slice(0, 20)) console.log('  ' + e);
  }
  report.errors = [...new Set(errors)];
  if (JSON_OUT) fs.writeFileSync(JSON_OUT, JSON.stringify(report, null, 2));
  await browser.close();
  server.child.kill();
  const dead = report.places.reduce((n, p) => n + p.dead.length, 0);
  console.log(`\n${dead} dead button(s), ${report.errors.length} script error(s).`);
  process.exit(dead || report.errors.length ? 1 : 0);
}

main().catch(e => {
  console.error(e.stack || String(e));
  process.exit(2);
});

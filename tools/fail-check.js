#!/usr/bin/env node
// Presses every button, switch and menu while the server says no, and lists
// the ones that keep quiet about it, stay stuck or throw an error. A pretend
// printer is connected, so the screens look like a real owner's. Needs
// Playwright for Node and a Chromium (DEJAVU_BROWSER names the file). Exit
// code 1 when anything is listed.
//
//     node tools/fail-check.js                  every screen (about 10 minutes)
//     node tools/fail-check.js --place files    screens whose id has this text
//     node tools/fail-check.js --mode gone      the server is away instead
//     node tools/fail-check.js --json FILE      also writes every press as JSON
//
// No POST reaches the server during a sweep, so nothing is heated, deleted or
// restarted. Reads that a screen repeats by itself still get their answer:
// only what a press asks for fails.
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { ROOT, readPlaces, startServer, loadPlaywright, openBrowser } = require('./sweep-kit');

const args = process.argv.slice(2);
const option = name => (args.includes(name) ? args[args.indexOf(name) + 1] : null);
const MODE = option('--mode') || 'error';
const ONLY = option('--place');
const JSON_OUT = option('--json');
const WORKERS = Number(option('--workers') || 3);

const REASON = 'The pretend server said no';
const SECTIONS = [
  'connection look prefs phone security alerts',
  'tester updates plugins yours advanced help'
]
  .join(' ')
  .split(' ');

// Any of these in text that wasn't there before the press counts as an answer.
const SAYS_SO = new RegExp(
  REASON +
    "|couldn['’]t|could not|can['’]t|cannot|didn['’]t|wasn['’]t|isn['’]t|not (saved|sent|reach|answer)|fail|refused|try again|no answer|went wrong|error",
  'i'
);

// What the screens read again by themselves every now and then.
const BACKGROUND =
  /^(GET|POST) \/api\/handoff$|^GET \/api\/(slicer\/(jobs|engine)|timelapse\/jobs|connection|leds|colorcheck|cost\/\w+|chamber|health|layercheck|print\/next-stop|fleet\/queues|app\/(info|alive)|modules|updates|maintenance|sanity|compare|filament|printer)$/;

// Panels that float over every screen: pressed on the first screen only.
const EVERYWHERE = /in #(ai|orb|lo|link|strip)\b/;

function startPrinter() {
  const child = spawn('python3', [path.join(ROOT, 'tools', 'stand-in-printer.py')], {
    stdio: ['ignore', 'pipe', 'ignore']
  });
  return new Promise(resolve =>
    child.stdout.once('data', line => resolve({ child, address: String(line).trim() }))
  );
}

// In the page: number everything that can be pressed, and describe it.
function markControls() {
  const list = [];
  const count = {};
  const open = [...document.querySelectorAll('dialog[open]')].pop();
  const scope = open || document;

  document.querySelectorAll('[data-try]').forEach(e => e.removeAttribute('data-try'));
  for (const el of scope.querySelectorAll(
    'button, [role="button"], [role="switch"], input[type=checkbox], input[type=radio], select'
  )) {
    if (el.closest('#rail, #pb-parts, #toasts, .set-nav, [hidden], [inert]') || el.disabled)
      continue;
    if (el.id === 'language-choice') continue; // the answers are looked for in English
    const box = (el.matches('input') && el.closest('label')) || el;
    if (!box.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    if (box.getBoundingClientRect().width < 2) continue;
    if (el.matches('input[type=radio]') && el.checked) continue;
    const words = (el.getAttribute('aria-label') || box.innerText || el.title || el.name || el.id)
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 60);
    const near = el.closest('[id]');
    const base = `${el.matches('select') ? 'menu ' : ''}"${words}" in #${near ? near.id : ''}`;

    count[base] = (count[base] || 0) + 1;
    el.dataset.try = list.length;
    list.push({ n: list.length, key: count[base] > 1 ? `${base} (${count[base]})` : base });
  }

  return list;
}

// In the page: the visible text, one entry for each piece.
function visibleText() {
  const seen = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);

  while (walk.nextNode()) {
    const text = walk.currentNode.data.trim();
    const el = walk.currentNode.parentElement;
    if (text && !el.closest('script,style,template') && el.checkVisibility()) seen.push(text);
  }

  return seen;
}

// In the page: take what an earlier press was told off the screen.
function wipe(words) {
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const old = [];

  while (walk.nextNode())
    if (words.some(w => walk.currentNode.data.includes(w))) old.push(walk.currentNode);
  old.forEach(node => (node.data = ''));
}

// In the page: press it, with something typed in the empty boxes beside it.
function press(n) {
  const el = document.querySelector(`[data-try="${n}"]`);
  if (!el) return false;
  const form = el.closest('form, dialog, .card, section') || document.body;

  for (const box of form.querySelectorAll('input:not([type]), input[type=text], input[type=url]')) {
    if (box.value || box.disabled || !box.checkVisibility()) continue;
    const hint = box.placeholder;
    box.value = /^\d+\.\d+\.\d+/.test(hint) ? '192.168.1.50' : /^http/.test(hint) ? hint : 'test';
    box.dispatchEvent(new Event('input', { bubbles: true }));
  }

  if (el.matches('select')) {
    el.selectedIndex = (el.selectedIndex + 1) % el.options.length;
    el.dispatchEvent(new Event('change', { bubbles: true }));
  } else el.click();

  return true;
}

const toLookAt = r => r.silent || r.stuck || r.thrown.length > 0;

function tell(r) {
  const why = [r.silent && 'says nothing', r.stuck && 'stays stuck', ...r.thrown].filter(Boolean);

  console.log(`  ${r.opener ? r.opener + ' > ' : ''}${r.control}`);
  console.log(`      ${why.join('; ')}   ${r.asked.join(', ').slice(0, 300)}`);
  if (r.said.length) console.log(`      new on screen: ${r.said.join(' / ').slice(0, 160)}`);
}

async function sweep(context, base, next, report, floating) {
  const page = await context.newPage();
  const errors = [];
  let failing = false;
  let blocked = [];
  let repeats = new Set();
  const nameOf = request => request.method() + ' ' + new URL(request.url()).pathname;

  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', d => d.accept('test').catch(() => {}));
  page.on('popup', p => p.close().catch(() => {}));
  await page.route('**/api/**', route => {
    const name = nameOf(route.request());
    const post = route.request().method() !== 'GET';
    if (!post && (!failing || repeats.has(name) || BACKGROUND.test(name))) return route.continue();
    blocked.push(name);
    if (MODE === 'gone') return route.abort();
    return route.fulfill({ status: 500, json: { ok: false, error: REASON } });
  });

  const fresh = async () => {
    failing = false;
    await page.goto('about:blank');
    await page.goto(base + '/?dashboard');
    await page.waitForSelector('body[data-tab]');
    await page.waitForTimeout(500);
  };

  const open = async (place, opener) => {
    failing = false;
    await page.keyboard.press('Escape');
    await page.evaluate(
      ([hash, section]) => {
        document.querySelectorAll('dialog[open]').forEach(d => d.close());
        document.querySelectorAll('#toasts > *').forEach(t => t.remove());
        location.hash = hash;
        if (section) Sections.choose('modules', section);
      },
      ['#/' + place.go, place.section]
    );
    await page.waitForTimeout(250);
    if (!opener) return true;
    const at = (await page.evaluate(markControls)).find(c => c.key === opener);
    if (!at) return false;
    await page.evaluate(press, at.n);
    await page.waitForTimeout(450);
    return true;
  };

  const attempt = async (place, control, opener) => {
    // An answer to an earlier press would hide the same answer to this one.
    await page.evaluate(wipe, [REASON, 'didn’t answer', 'isn’t answering']);
    const before = new Set(await page.evaluate(visibleText));
    const thrown = errors.length;

    blocked = [];
    failing = true;
    await page.evaluate(press, control.n);
    let said = [];

    for (let i = 0; i < 24; i++) {
      await page.waitForTimeout(i < 3 ? 100 : 200);
      if (i === 2 && !blocked.length) break;
      said = (await page.evaluate(visibleText)).filter(t => !before.has(t));
      if (said.some(t => SAYS_SO.test(t))) break;
    }

    const asked = [...new Set(blocked)].filter(n => !repeats.has(n) && !BACKGROUND.test(n));
    const held = n => {
      const el = document.querySelector(`[data-try="${n}"]`);
      return !!el && (el.disabled || el.getAttribute('aria-busy') === 'true');
    };
    let stuck = asked.length > 0 && (await page.evaluate(held, control.n));

    // one press can send two commands, and the second is still on its way
    for (let i = 0; stuck && i < 8; i++) {
      await page.waitForTimeout(250);
      stuck = await page.evaluate(held, control.n);
    }

    failing = false;
    report.push({
      place: place.id,
      opener,
      control: control.key,
      asked,
      said: said.slice(0, 6),
      silent: asked.length > 0 && !said.some(t => SAYS_SO.test(t)),
      stuck,
      thrown: errors.slice(thrown)
    });
  };

  await fresh();
  for (let place = next(); place; place = next()) {
    await open(place);
    const seen = new Set();
    const watch = r => seen.add(nameOf(r));

    page.on('request', watch);
    await page.waitForTimeout(2600);
    page.off('request', watch);
    repeats = new Set([...seen].filter(name => name.startsWith('GET')));

    const done = new Set();
    const left = list =>
      list.find(c => !done.has(c.key) && !(EVERYWHERE.test(c.key) && floating.has(c.key)));
    const walk = async opener => {
      for (;;) {
        if (!(await open(place, opener))) return;
        const control = left(await page.evaluate(markControls));
        if (!control) return;
        done.add(control.key);
        if (EVERYWHERE.test(control.key)) floating.add(control.key);
        await attempt(place, control, opener);
      }
    };

    // Some buttons load the page again. That ends what was running in it, so
    // the walk starts over and goes on with the next control.
    const steady = async run => {
      for (let i = 0; i < 20; i++) {
        try {
          return await run();
        } catch (e) {
          if (
            !/context was destroyed|navigation|Cannot find context|createTreeWalker/i.test(
              e.message
            )
          )
            throw e;
          await fresh();
        }
      }

      throw new Error(`${place.id} keeps loading the page again`);
    };

    await steady(() => walk(null));
    for (const opener of [...done])
      await steady(async () => {
        if (!(await open(place, opener))) return;
        if (left(await page.evaluate(markControls))) await walk(opener);
      });

    const here = report.filter(r => r.place === place.id && toLookAt(r));
    console.log(`${place.id}: ${done.size} pressed`);
    here.forEach(tell);
    if (JSON_OUT) fs.writeFileSync(JSON_OUT, JSON.stringify(report, null, 1));
    await fresh();
  }

  await page.close();
}

async function main() {
  const playwright = loadPlaywright();
  const server = await startServer();
  const printer = await startPrinter();
  const { browser, context } = await openBrowser(playwright, 1440);
  const report = [];
  const floating = new Set();

  const added = await context.request.post(server.base + '/api/fleet/registry', {
    data: { moonraker_url: printer.address, name: 'Pretend U1' }
  });
  if (!added.ok()) throw new Error('The pretend printer was not added: ' + (await added.text()));
  // Settings comes a section at a time, below
  const places = readPlaces()
    .filter(p => p.tab !== 'modules')
    .map(p => ({ id: p.id, go: p.id }));

  for (const s of SECTIONS) places.push({ id: 'settings-' + s, go: 'settings', section: s });
  const queue = places.filter(p => p.go !== 'games' && (!ONLY || p.id.includes(ONLY)));
  const next = () => queue.shift();

  try {
    await Promise.all(
      Array.from({ length: Math.min(WORKERS, queue.length) }, () =>
        sweep(context, server.base, next, report, floating)
      )
    );
  } finally {
    await browser.close();
    server.child.kill();
    printer.child.kill();
  }

  const asked = report.filter(r => r.asked.length).length;
  const bad = report.filter(toLookAt).length;
  console.log(`\n${report.length} pressed, ${asked} asked the server, ${bad} to look at`);
  process.exit(bad ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

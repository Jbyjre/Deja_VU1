#!/usr/bin/env node
// Changes every switch, slider and list on every screen while the server
// refuses each change. The control has to go back to what it was, and the page
// has to say that it was refused.
//
//     node tools/refused-check.js               a stand-in printer
//     node tools/refused-check.js --demo        demo data
//     node tools/refused-check.js --probe       only looks whether it can run
//
// Sheets and windows that open from a button aren't covered.
const {
  readPlaces,
  SETTINGS_SECTIONS,
  startServer,
  addPrinter,
  loadPlaywright,
  findChromium,
  openBrowser,
  openDashboard
} = require('./sweep-kit');

const PAGES = 4;
const REFUSAL = 'Refused for the check';
// sent by the page without a press
const BACKGROUND = /\/api\/(tester|handoff|presence|app\/alive)/;

// In the page: marks what can be changed and answers how many there are.
function findControls() {
  // a switch may be drawn by its label, with the input itself hidden
  const shown = el => [el, ...(el.labels || [])].some(part => part.getClientRects().length > 0);
  const all = document.querySelectorAll(
    'main :is(input[type=checkbox], input[type=radio], input[type=range], select, [role=switch])'
  );

  window.refusedCheck = {
    controls: [...all]
      .filter(el => !el.disabled && !el.closest('[inert]') && shown(el))
      .map(el => ({ el, id: el.id })),
    // a redraw may have put a new one in its place
    now(i) {
      const { el, id } = this.controls[i];
      return el.isConnected ? el : id && document.getElementById(id);
    },
    value(el) {
      if (el.matches('select, [type=range]')) return el.value;
      return String(el.matches('input') ? el.checked : el.getAttribute('aria-checked'));
    }
  };
  return window.refusedCheck.controls.length;
}

// In the page: changes one control the way a person would.
function change(i) {
  const check = window.refusedCheck;
  const el = check.now(i);
  if (!el || el.disabled || (el.type === 'radio' && el.checked)) return null;
  document.querySelectorAll('#toasts > *').forEach(message => message.remove());
  const before = check.value(el);
  const words = (el.labels && el.labels[0] && el.labels[0].textContent) || el.id;
  const name = (el.getAttribute('aria-label') || words).trim().replace(/\s+/g, ' ').slice(0, 50);

  if (el.matches('select, [type=range]')) {
    if (el.type === 'range') el.value = +el.value > (+el.min + +el.max) / 2 ? el.min : el.max;
    else {
      const other = [...el.options].find(o => o.value !== el.value && !o.disabled);
      // a new language loads the page again
      if (!other || [...el.options].some(o => o.value === 'pt-BR')) return null;
      el.value = other.value;
    }
    el.focus();
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  } else el.click();
  return { name, before };
}

// In the page: what the control shows after the refusal.
function look([i, refusal]) {
  const check = window.refusedCheck;
  const el = check.now(i);
  const open = [...document.querySelectorAll('main, dialog[open]')];

  return {
    after: el ? check.value(el) : null,
    said: !!document.querySelector('#toasts > *') || open.some(o => o.innerText.includes(refusal))
  };
}

async function work(context, base, demo, queue, wrong) {
  const page = await context.newPage();
  let sent = 0,
    refuse = false,
    changed = 0;

  await page.route('**/api/**', route => {
    const request = route.request();
    if (!refuse || request.method() !== 'POST' || BACKGROUND.test(request.url()))
      return route.continue();
    sent++;
    return route.fulfill({ status: 500, json: { error: REFUSAL } });
  });
  await openDashboard(page, base, demo);

  for (let next = queue.shift(); next; next = queue.shift()) {
    const open = () =>
      page.evaluate(([id, section]) => {
        location.hash = '#/' + id;
        if (section) Sections.choose('modules', section);
        document.querySelectorAll('main details:not([open])').forEach(d => (d.open = true));
      }, next);

    await open();
    await page.waitForTimeout(2200);
    await open();
    await page.waitForTimeout(300);
    const count = await page.evaluate(findControls);

    for (let i = 0; i < count; i++) {
      sent = 0;
      refuse = true;
      const did = await page.evaluate(change, i);
      if (did) await page.waitForTimeout(700);
      if (sent) {
        changed++;
        await page.waitForTimeout(700);
        const { after, said } = await page.evaluate(look, [i, REFUSAL]);
        const where = `${next.join(' ').trim()}: ${did.name}`;
        if (after !== null && after !== did.before)
          wrong.push(`${where} was ${did.before} and still shows ${after}`);
        if (!said) wrong.push(`${where} was refused and nothing says so`);
      }
      refuse = false;
      await page.evaluate(() => document.querySelectorAll('dialog[open]').forEach(d => d.close()));
    }
  }

  await page.close();
  return changed;
}

async function main() {
  const playwright = loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(findChromium(playwright) ? 0 : 1);
  const demo = process.argv.includes('--demo');
  const server = await startServer();
  const printer = demo ? null : await addPrinter(server.base, 'My U1');
  const { browser, context } = await openBrowser(playwright, 1366);
  const queue = readPlaces()
    .filter(place => place.tab !== 'modules')
    .map(place => [place.id, ''])
    .concat(SETTINGS_SECTIONS.map(section => ['settings', section]));
  const wrong = [];

  try {
    const pages = Array.from({ length: PAGES }, () =>
      work(context, server.base, demo, queue, wrong)
    );
    const changed = (await Promise.all(pages)).reduce((sum, n) => sum + n, 0);

    wrong.forEach(line => console.log('FAIL ' + line));
    if (!changed) console.log('FAIL nothing was changed');
    else console.log(`${changed} changes refused, ${wrong.length} wrong`);
    process.exitCode = wrong.length || !changed ? 1 : 0;
  } finally {
    await browser.close();
    if (printer) printer.stop();
    server.child.kill();
  }
}

main()
  .then(() => process.exit())
  .catch(error => {
    console.error(error);
    process.exit(1);
  });

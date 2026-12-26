#!/usr/bin/env node
// Chooses every entry of "Find anything" and lists the ones that go nowhere
// and say nothing. Once without a printer and once with one.
//
//     node tools/finder-check.js
//     node tools/finder-check.js --printer   only with a printer (2 minutes)
//     node tools/finder-check.js --probe     only looks whether it can run
const {
  startServer,
  loadPlaywright,
  findChromium,
  openBrowser,
  addPrinter,
  openDashboard
} = require('./sweep-kit');

const PAGES = 3;
const QUERIES = [
  '',
  ...'abcdefghijklmnopqrstuvwxyz',
  'se',
  'pr',
  'ho',
  'ca',
  'st',
  'up',
  'fi',
  're'
];

// In the page: types in the search box and gives the rows it lists.
function listed(query) {
  document.querySelectorAll('dialog[open]').forEach(d => d.close());
  const box = document.getElementById('feature-search');
  if (!box) return []; // a page of its own, such as the bench test
  box.blur();
  box.focus();
  box.value = query;
  box.dispatchEvent(new Event('input', { bubbles: true }));
  return [...document.querySelectorAll('#feature-results [role=option]')];
}

const titleOf = row => row.querySelector('.fx-title').textContent;

// In the page: presses a row in the same moment as the search, because the
// list is drawn again when the files come in.
function choose(title) {
  const row = listed(title).find(r => titleOf(r) === title);
  if (row) row.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
  return !!row;
}

// In the page: what a choice can change.
function look() {
  const root = document.documentElement;
  const demo = document.getElementById('demo-toggle');
  const open = [...document.querySelectorAll('dialog[open], .guide:not([hidden]), #intro')];
  return [
    location.pathname + location.hash,
    open.map(e => e.id || e.className).join(),
    root.className.replace('has-printer', ''),
    JSON.stringify(root.dataset),
    demo && demo.checked,
    [...document.querySelectorAll('.ob-text')].map(e => e.textContent).join()
  ].join(' | ');
}

const HELPERS = `${listed}\nconst titleOf = ${titleOf};\n${choose}\n${look}
Object.assign(window, { listed, titleOf, choose, look });`;

async function run(playwright, name) {
  const server = await startServer();
  const { browser, context } = await openBrowser(playwright, 1366);
  const label = name ? 'one printer' : 'no printer';
  const failed = new Map();
  const titles = new Set();

  try {
    const printer = name && (await addPrinter(server.base, name));
    const first = await context.newPage();

    await first.addInitScript(HELPERS);
    await openDashboard(first, server.base, false);
    for (const q of QUERIES)
      for (const title of await first.evaluate(q => listed(q).map(titleOf), q)) titles.add(title);
    const queue = [...titles];

    const work = async calm => {
      // its own context: some entries change the look or switch demo data on
      const own = await browser.newContext({ viewport: { width: 1366, height: 900 } });
      const page = await own.newPage();
      const thrown = [];

      await own.addInitScript(HELPERS);
      page.on('pageerror', e => thrown.push(e.message));
      page.on('dialog', d => d.dismiss().catch(() => {}));
      page.on('popup', p => p.close().catch(() => {}));
      for (let entry = queue.shift(); entry; entry = queue.shift()) {
        failed.delete(entry);
        const from = entry === 'Games' ? 'models' : 'games';

        await page.goto('about:blank'); // or only the part after # changes
        await page.goto(`${server.base}/?dashboard#/${from}`);
        await page.waitForSelector('body[data-tab]');
        await page.waitForTimeout(900);
        thrown.length = 0;
        const before = await page.evaluate(() => {
          document.querySelectorAll('dialog[open]').forEach(d => d.close()); // setup, the first time
          return look();
        });
        const found = await page
          .waitForFunction(title => choose(title), entry, { timeout: calm, polling: 300 })
          .catch(() => new URL(page.url()).pathname !== '/'); // it left for another page
        if (!found) {
          failed.set(entry, 'not listed any more');
          continue;
        }
        const same = await page
          .waitForFunction(was => look() !== was, before, { timeout: calm })
          .then(
            () => false,
            e => !/navigation|destroyed/.test(e.message)
          );
        if (thrown.length) failed.set(entry, thrown[0]);
        else if (same) failed.set(entry, 'nothing happens');
      }
      await own.close();
    };

    await Promise.all(Array.from({ length: PAGES }, () => work(8000)));
    // On a busy computer some are only slow: those get a second look, one by one.
    queue.push(...failed.keys());
    await work(30000);
    if (printer) printer.stop();
  } finally {
    await browser.close();
    server.child.kill();
  }

  console.log(`${label}: ${titles.size} entries, ${failed.size} dead`);
  failed.forEach((why, entry) => console.log(`  ${entry}: ${why}`));
  return failed.size + (titles.size < 100 ? 1 : 0);
}

async function main() {
  const playwright = loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(findChromium() ? 0 : 1);

  let dead = await run(playwright, 'Pretend U1');
  if (!process.argv.includes('--printer')) dead += await run(playwright, null);
  process.exit(dead ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

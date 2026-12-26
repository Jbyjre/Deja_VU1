#!/usr/bin/env node
// Leaves every screen alone for a few seconds and lists the buttons that are
// thrown away and built again meanwhile. A press that such a redraw falls into
// is lost. Then it presses Cancel slowly while the slicing engine downloads,
// a card that has to redraw every second.
//
//     node tools/steady-check.js
//     node tools/steady-check.js --probe     only looks whether it can run
const {
  readPlaces,
  SETTINGS_SECTIONS,
  startServer,
  loadPlaywright,
  findChromium,
  openBrowser,
  openDashboard
} = require('./sweep-kit');

const PAGES = 4;
const WATCH_MS = 6000;

// In the page: {"#card button": how often it was replaced}
function rebuilt(ms) {
  const seen = {};
  const watcher = new MutationObserver(changes => {
    for (const { target, removedNodes } of changes) {
      if (!target.getClientRects().length || target.closest('#toasts')) continue;
      for (const node of removedNodes) {
        if (node.nodeType !== 1) continue;
        for (const el of [node, ...node.querySelectorAll('*')]) {
          if (!el.matches('button, a[href], input, select, textarea, summary')) continue;
          const name = el.id || el.textContent.trim().slice(0, 30) || el.className;
          const where = `#${(target.closest('[id]') || {}).id} "${name}"`;
          seen[where] = (seen[where] || 0) + 1;
        }
      }
    }
  });

  watcher.observe(document.body, { childList: true, subtree: true });
  return new Promise(done =>
    setTimeout(() => {
      watcher.disconnect();
      done(seen);
    }, ms)
  );
}

async function screens(context, base) {
  const queue = readPlaces()
    .filter(place => place.tab !== 'modules')
    .map(place => [place.id, ''])
    .concat(SETTINGS_SECTIONS.map(section => ['settings', section]));
  const count = queue.length;
  const lost = [];

  const work = async () => {
    const page = await context.newPage();
    await openDashboard(page, base, true);
    for (let next = queue.shift(); next; next = queue.shift()) {
      const [id, section] = next;
      await page.evaluate(
        ([to, part]) => {
          location.hash = '#/' + to;
          if (part) Sections.choose('modules', part);
        },
        [id, section]
      );
      await page.waitForTimeout(3500);
      const found = Object.entries(await page.evaluate(rebuilt, WATCH_MS));
      // once is an answer that came in; more often is a redraw that goes on
      for (const [what, times] of found)
        if (times > 1) lost.push(`${id} ${section} ${what}, ${times} times`);
    }
    await page.close();
  };

  await Promise.all(Array.from({ length: PAGES }, work));
  console.log(`${count} screens left alone, ${lost.length} button(s) rebuilt`);
  lost.forEach(line => console.log('  ' + line));
  return lost.length;
}

async function slowPresses(context, base) {
  const page = await context.newPage();
  let asked = 0;
  let cancelled = 0;

  const answer = await (await fetch(base + '/api/slicer/engine')).json();
  const installing = route => {
    const job = {
      state: 'running',
      stage: 'downloading',
      progress: Math.min(0.99, ++asked / 60),
      bytes: asked * 2e6,
      total: 274e6
    };
    return route.fulfill({ json: { ...answer, job } });
  };

  await page.route('**/api/slicer/engine', installing);
  await page.route('**/api/slicer/engine/*', route => {
    cancelled++;
    return installing(route);
  });
  await openDashboard(page, base, false);
  await page.evaluate(() => (location.hash = '#/slicer'));
  await page.click('#sl-engine-btn');
  for (let i = 0; i < 4; i++) {
    let at = null;
    // no place while it is being redrawn
    while (!at) at = await page.locator('#sl-e-cancel').boundingBox({ timeout: 15000 });
    await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2);
    await page.mouse.down();
    await page.waitForTimeout(1100);
    await page.mouse.up();
    await page.waitForTimeout(500);
  }
  console.log(`${cancelled} of 4 slow presses on Cancel arrived`);
  return 4 - cancelled;
}

async function main() {
  const playwright = loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(findChromium() ? 0 : 1);

  const server = await startServer();
  const { browser, context } = await openBrowser(playwright, 1366);
  let lost = 0;

  try {
    lost = (await slowPresses(context, server.base)) + (await screens(context, server.base));
  } finally {
    await browser.close();
    server.child.kill();
  }

  process.exit(lost ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

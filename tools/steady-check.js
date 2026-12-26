#!/usr/bin/env node
// Leaves every screen alone for a few seconds and lists the buttons that are
// thrown away and built again meanwhile. A press that such a redraw falls into
// is lost. It also presses Cancel slowly while the slicing engine downloads, a
// card that has to redraw every second, and types in cards that are refreshed.
//
//     node tools/steady-check.js
//     node tools/steady-check.js --probe     only looks whether it can run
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
const WATCH_MS = 6000;

// In the page: {"#card button": how often it was replaced}
function rebuilt(ms) {
  const seen = {};
  const watcher = new MutationObserver(changes => {
    const once = new Set(); // eight buttons "Done today" in one redraw count as one
    for (const { target, removedNodes } of changes) {
      if (!target.getClientRects().length || target.closest('#toasts')) continue;
      for (const node of removedNodes) {
        if (node.nodeType !== 1) continue;
        for (const el of [node, ...node.querySelectorAll('*')]) {
          if (!el.matches('button, a[href], input, select, textarea, summary')) continue;
          const name = el.id || el.textContent.trim().slice(0, 30) || el.className;
          const where = `#${(target.closest('[id]') || {}).id} "${name}"`;
          once.add(where);
        }
      }
    }
    once.forEach(where => (seen[where] = (seen[where] || 0) + 1));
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
      // Once is an answer that came in. More often is a redraw that goes on, or a
      // busy computer that is still loading the screen: that one ends.
      const again = async () =>
        Object.entries(await page.evaluate(rebuilt, WATCH_MS)).filter(([, times]) => times > 1);
      const first = await again();
      const still = first.length ? new Map(await again()) : new Map();
      for (const [what, times] of first)
        if (still.has(what)) lost.push(`${id} ${section} ${what}, ${times} times`);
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

const TYPED = [
  ['calibrate', 'ccal-target', '215'],
  ['heads', 'hcare-limit', '9000']
];

async function halfTyped(context, base) {
  const page = await context.newPage();
  let lost = 0;

  // the cards refresh every 20 seconds or 5 minutes; here every 2 seconds
  await page.addInitScript(() => {
    const every = window.setInterval;
    window.setInterval = (run, ms, ...rest) => every(run, ms >= 20000 ? 2000 : ms, ...rest);
  });
  await openDashboard(page, base, false);
  await page.evaluate(() => (location.hash = '#/printer'));

  for (const [sheet, field, text] of TYPED) {
    await page.locator(`[data-open="${sheet}"]`).first().click();
    await page.locator('#' + field).click();
    await page.keyboard.press('ControlOrMeta+A');
    await page.keyboard.type(text.slice(0, -1));
    await page.waitForTimeout(5000);
    await page.keyboard.type(text.slice(-1));
    const now = await page.locator('#' + field).inputValue();
    if (now !== text) {
      lost++;
      console.log(`  ${sheet}: "${text}" became "${now}" while the card refreshed`);
    }
    await page.keyboard.press('Escape');
    await page.waitForTimeout(600);
  }
  await page.close();
  console.log(`${TYPED.length - lost} of ${TYPED.length} half typed fields kept their text`);
  return lost;
}

async function main() {
  const playwright = loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(findChromium() ? 0 : 1);

  const server = await startServer();
  const { browser, context } = await openBrowser(playwright, 1366);
  let printer = null;
  let lost = 0;

  try {
    lost = (await slowPresses(context, server.base)) + (await screens(context, server.base));
    printer = await addPrinter(server.base, 'My U1');
    lost += await halfTyped(context, server.base);
  } finally {
    await browser.close();
    if (printer) printer.stop();
    server.child.kill();
  }

  process.exit(lost ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

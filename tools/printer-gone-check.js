#!/usr/bin/env node
// Switches the chosen printer off while its screens are open, and on again.
// Fails when a screen says "No printer connected" about a printer that was
// added, keeps an old "Ready to go", or doesn't pick up when it is back. Then
// it restarts Deja Vu1 with a field half typed: nothing typed may get lost.
//
//     node tools/printer-gone-check.js
//     node tools/printer-gone-check.js --probe     only looks whether it can run
const net = require('net');
const {
  readPlaces,
  startServer,
  loadPlaywright,
  findChromium,
  openBrowser,
  addPrinter,
  openDashboard
} = require('./sweep-kit');

const WRONG =
  /No printer(s| is)? (connected|yet)|[Cc]onnect (a|your) (own|printer|U1)|[Aa]dd (a|your) printer(?! by)|turn on demo data|Nothing is in the way/;

let failed = 0;

function check(ok, what, detail) {
  if (!ok) failed++;
  console.log(`${ok ? 'ok  ' : 'FAIL'}  ${what}${ok || !detail ? '' : '\n      ' + detail}`);
}

// A plug between the app and the stand-in printer: pulled, nothing answers at
// that address, and later the same printer is back at it.
async function plug(target) {
  const lines = new Set();
  const server = net.createServer(a => {
    const b = net.connect(Number(target.port), target.hostname);
    for (const [one, other] of [
      [a, b],
      [b, a]
    ]) {
      lines.add(one);
      one.pipe(other);
      one.on('error', () => other.destroy());
      one.on('close', () => {
        lines.delete(one);
        other.destroy();
      });
    }
  });
  const listen = port => new Promise(done => server.listen(port, '127.0.0.1', done));

  await listen(0);
  const { port } = server.address();
  return {
    url: `http://127.0.0.1:${port}`,
    pull() {
      server.close();
      lines.forEach(s => s.destroy());
    },
    back: () => listen(port)
  };
}

// In the page: the visible pieces of text that match, with where they are.
function find(source) {
  const wrong = new RegExp(source);
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const found = new Set();

  while (walk.nextNode()) {
    const el = walk.currentNode.parentElement;
    const text = walk.currentNode.data.trim();
    if (!wrong.test(text) || el.closest('script, style, template')) continue;
    if (!el.checkVisibility({ visibilityProperty: true })) continue;
    found.add(`#${(el.closest('[id]') || {}).id}: ${text.slice(0, 90)}`);
  }

  return [...found];
}

async function run(playwright, names) {
  const server = await startServer();
  const { browser, context } = await openBrowser(playwright, 1366);
  const page = await context.newPage();
  const thrown = [];
  const label = names.length === 1 ? 'one printer' : 'two printers';

  page.on('pageerror', e => thrown.push(e.message));
  try {
    const plugs = [];
    const printers = [];

    for (const name of names) {
      printers.push(
        await addPrinter(server.base, name, async url => {
          plugs.push(await plug(new URL(url)));
          return plugs[plugs.length - 1].url;
        })
      );
    }

    const health = words =>
      page
        .waitForFunction(w => document.getElementById('health-host').innerText.includes(w), words, {
          timeout: 40000
        })
        .then(
          () => true,
          () => false
        );
    const go = id => page.evaluate(to => (location.hash = '#/' + to), id);

    await openDashboard(page, server.base, false);
    await go('history');
    check(await health('Ready to go'), `${label}: it says when the printer is ready`);
    plugs[0].pull();
    check(
      await health(`${names[0]} isn't answering`),
      `${label}: "Ready to go" ends when the printer is off`
    );

    const wrong = [];
    // with a second printer these can be about that one
    const alone =
      names.length === 1 ? '|· Idle$|^Idle$|1 ready|Ready for a print|nothing queued' : '';

    for (const place of readPlaces()) {
      await go(place.id);
      await page.waitForTimeout(900);
      for (const text of await page.evaluate(find, WRONG.source + alone))
        wrong.push(place.id + ' ' + text);
    }
    check(
      !wrong.length,
      `${label}: every screen names the printer that is off`,
      wrong.join('\n      ')
    );

    // A rule somebody is writing outlives the screen's own reading.
    await go('automations');
    const field = page.locator('main input[type=text]:visible').first();
    await field.fill('half a rule');
    await plugs[0].back();
    await page.waitForFunction(() => !lastPrinterState.link_lost, null, { timeout: 40000 });
    await page.waitForTimeout(2500);
    check(
      (await field.count()) && (await field.inputValue()) === 'half a rule',
      `${label}: what is half typed stays`
    );

    await go('history');
    check(await health('Ready to go'), `${label}: the screen picks up when it is back`);

    // An update restarts Deja Vu1: the page reloads, after what is half typed.
    await page.waitForTimeout(4500); // the page asks who answers every 4 seconds
    await page.route('**/api/app/alive', async route => {
      const answer = await (await route.fetch()).json();
      await route.fulfill({ json: { ...answer, server_pid: -1 } });
    });
    await go('automations');
    await field.fill('half a rule');
    await page.evaluate(() => {
      document.activeElement.blur();
      window.before = true;
    });
    await page.waitForTimeout(9000);
    check(await page.evaluate(() => window.before), `${label}: a restart waits for the typing`);
    await field.fill('');
    await page.evaluate(() => document.activeElement.blur());
    check(
      await page
        .waitForFunction(() => !window.before, null, { timeout: 20000 })
        .then(
          () => true,
          () => false
        ),
      `${label}: then the page reloads`
    );
    check(!thrown.length, `${label}: no script error`, thrown.join('\n      '));
    printers.forEach(p => p.stop());
    plugs.slice(1).forEach(p => p.pull());
  } finally {
    await browser.close();
    server.child.kill();
  }
}

async function main() {
  const playwright = loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(findChromium() ? 0 : 1);

  await Promise.all([run(playwright, ['Left']), run(playwright, ['Left', 'Right'])]);
  console.log(`\n${failed} failed`);
  process.exit(failed ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

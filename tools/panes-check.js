// Docked side panes and floating, pinned panels in a real browser, on demo
// data. Needs Playwright for Node and a Chromium (DEJAVU_BROWSER names the
// file).
//
//     node tools/panes-check.js          all of it (about 2 minutes)
//     node tools/panes-check.js --probe  only says whether Playwright and a Chromium are available
//
// - All printers, Files › Projects and the AI screen are a main pane and a
//   side pane with a divider at 1366 by 900. The screen itself doesn't scroll,
//   and the divider sizes, folds and remembers the side pane.
// - The G-code console floats on the Printer screen, stays over every screen
//   and across a reload once pinned, moves with the arrow keys, and goes back
//   to its sheet.
// - The Slicer's object list floats over the plate and goes back to the dock.
// - Settings › Preferences says what floats, and Reset layout puts everything
//   back.
// - At 390 px the panes stack without a divider.
'use strict';
const path = require('path');
const { execFileSync } = require('child_process');
const kit = require('./sweep-kit.js');

let failed = 0;

function check(name, cond, extra) {
  console.log((cond ? 'PASS  ' : 'FAIL  ') + name + (!cond && extra ? '  ' + extra : ''));
  if (!cond) failed++;
}

async function go(page, dest, wait = 1400) {
  await page.evaluate(d => {
    location.hash = '#/' + d;
  }, dest);
  await page.waitForTimeout(wait);
  await page.mouse.move(1300, 500);
}

const box = (page, sel) =>
  page.evaluate(s => {
    const e = document.querySelector(s);
    if (!e) return null;
    const r = e.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height, shown: r.width > 0 && r.height > 0 };
  }, sel);

const CONSOLE_BAR = '.fp-win[data-float="console"] .fp-bar';

// Drags a bar by its left part and gives where it ended.
async function drag(page, sel, right, down) {
  const from = await box(page, sel);
  await page.mouse.move(from.x + 150, from.y + 12);
  await page.mouse.down();
  await page.mouse.move(from.x + 150 + right, from.y + 12 + down, { steps: 6 });
  await page.mouse.up();
  return box(page, sel);
}

// Nothing in a side pane may reach past its right edge (the pane hides what
// does): every fold inside it is opened first.
const spill = (page, sel) =>
  page.evaluate(s => {
    const side = document.querySelector(s);
    if (!side) return { side: false, out: [] };
    side.querySelectorAll('details:not([open])').forEach(d => {
      d.open = true;
    });
    const edge = side.getBoundingClientRect().right;
    const out = [...side.querySelectorAll('*')]
      .filter(n => {
        const r = n.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && r.right > edge + 1;
      })
      .slice(0, 5)
      .map(
        n =>
          n.tagName.toLowerCase() +
          (n.id ? '#' + n.id : '') +
          (n.className && typeof n.className === 'string'
            ? '.' + n.className.trim().split(/\s+/).join('.')
            : '')
      );

    return { side: true, out };
  }, sel);

const scrolls = page =>
  page.evaluate(() => {
    const p = document.querySelector('.wrap > .tab-panel:not([hidden])');
    return {
      page: document.scrollingElement.scrollHeight - innerHeight,
      panel: p ? p.scrollHeight - p.clientHeight : 0
    };
  });

async function computer(playwright, base) {
  const { browser, context } = await kit.openBrowser(playwright, 1366);
  const page = await context.newPage();
  const errors = [];

  page.on('pageerror', e => errors.push(String(e.message || e)));
  await kit.openDashboard(page, base);

  // All printers
  await go(page, 'fleet', 1800);
  let s = await scrolls(page);
  const main = await box(page, '#fleet-main'),
    side = await box(page, '#fleet-side');

  check(
    'All printers: the screen does not scroll at 1366 by 900',
    s.page === 0 && s.panel === 0,
    JSON.stringify(s)
  );
  check(
    'All printers: Add a printer is a side pane right of the printers',
    main && side && side.shown && side.x > main.x + main.w - 2,
    JSON.stringify({ main, side })
  );
  const cards = await page.evaluate(() =>
    [...document.querySelectorAll('#fleet-grid .fleet-card')].map(c =>
      Math.round(c.getBoundingClientRect().top)
    )
  );

  check(
    'All printers: three practice printers sit side by side',
    cards.length >= 3 && new Set(cards.slice(0, 3)).size === 1,
    JSON.stringify(cards)
  );
  const fsp = await spill(page, '#fleet-side');

  check(
    'All printers: nothing in the Add a printer pane reaches past its edge',
    fsp.side && !fsp.out.length,
    JSON.stringify(fsp)
  );
  const split = '#fleet-dock > .dock-split';
  const sep = await page.evaluate(s => {
    const e = document.querySelector(s);
    return (
      e && {
        role: e.getAttribute('role'),
        now: +e.getAttribute('aria-valuenow'),
        label: e.getAttribute('aria-label')
      }
    );
  }, split);

  check(
    'All printers: the divider is a named window splitter',
    sep && sep.role === 'separator' && sep.label && sep.now > 200,
    JSON.stringify(sep)
  );
  await page.focus(split);
  await page.keyboard.press('ArrowLeft');
  const grown = await box(page, '#fleet-side');

  check(
    'All printers: ArrowLeft on the divider widens the side pane by 12 px',
    Math.abs(grown.w - side.w - 12) <= 1,
    `${side.w} -> ${grown.w}`
  );
  await page.keyboard.press('Enter');
  const folded = await page.evaluate(
    () => getComputedStyle(document.getElementById('fleet-side')).visibility
  );

  check('All printers: Enter folds the side pane to the edge', folded === 'hidden', folded);
  await page.keyboard.press('Enter');
  const back = await box(page, '#fleet-side');

  check(
    'All printers: Enter brings it back at its size',
    Math.abs(back.w - grown.w) <= 1,
    `${grown.w} -> ${back.w}`
  );

  // a mouse drag on the divider
  const d = await box(page, split);

  await page.mouse.move(d.x + 1, d.y + d.h / 2);
  await page.mouse.down();
  await page.mouse.move(d.x - 40, d.y + d.h / 2, { steps: 4 });
  await page.mouse.up();
  const dragged = await box(page, '#fleet-side');

  check(
    'All printers: dragging the divider 40 px left widens the side pane',
    dragged.w > back.w + 30,
    `${back.w} -> ${dragged.w}`
  );
  await page.reload({ waitUntil: 'load' });
  await page.waitForTimeout(1800);
  await go(page, 'fleet', 1200);
  const kept = await box(page, '#fleet-side');

  check(
    'All printers: the side pane keeps its size after a reload',
    Math.abs(kept.w - dragged.w) <= 2,
    `${dragged.w} -> ${kept.w}`
  );

  // Files › Projects
  await go(page, 'library', 1000);
  await page.click('#file-samples').catch(() => {});
  await page.waitForTimeout(2500);
  await go(page, 'files', 2200);
  s = await scrolls(page);
  check(
    'Projects: the screen does not scroll at 1366 by 900',
    s.page === 0 && s.panel === 0,
    JSON.stringify(s)
  );
  const pjSplitHidden = await page.evaluate(() => {
    const pv = document.getElementById('pj-preview'),
      e = document.querySelector('#projects-card .pj-body > .dock-split');
    const was = pv.hidden;
    pv.hidden = true;
    const gone = !!e && getComputedStyle(e).display === 'none';
    pv.hidden = was;
    return gone;
  });

  check('Projects: while the project pane is hidden the divider is not shown', pjSplitHidden);
  await page
    .locator('#pj-list .pj-item')
    .first()
    .click({ position: { x: 30, y: 20 } })
    .catch(() => {});
  await page.waitForTimeout(800);
  const list = await box(page, '#pj-list'),
    pv = await box(page, '#pj-preview');

  check(
    'Projects: the chosen project shows in a side pane right of the list',
    list && pv && pv.shown && pv.x >= list.x + list.w,
    JSON.stringify({ list, pv })
  );
  const pjSplit = await page.evaluate(() => {
    const e = document.querySelector('#projects-card .pj-body > .dock-split');
    return !!e && getComputedStyle(e).display !== 'none' && e.getAttribute('role') === 'separator';
  });

  check('Projects: a divider sits between the list and the project', pjSplit);

  // the details pane scrolls instead of squeezing: the picture keeps its 4 by
  // 3 shape and the name its full line height
  const squeeze = await page.evaluate(() => {
    const pic = document.querySelector('#pj-preview .pj-pv-pic'),
      name = document.querySelector('#pj-preview .pj-pv-name');
    const r = pic && pic.getBoundingClientRect(),
      n = name && name.getBoundingClientRect();
    return {
      pic: r && !pic.matches(':empty') ? +(r.height / r.width).toFixed(2) : null,
      name: n ? Math.round(n.height) : null,
      nameScroll: name ? name.scrollHeight - name.clientHeight : null
    };
  });

  check(
    'Projects: the project picture and name keep their size in the side pane',
    (squeeze.pic === null || Math.abs(squeeze.pic - 0.75) < 0.03) &&
      squeeze.name >= 16 &&
      squeeze.nameScroll <= 1,
    JSON.stringify(squeeze)
  );

  let sp = await spill(page, '#projects-card > .pj-body > .dock-side');

  check(
    'Projects: nothing in the side pane reaches past its edge',
    sp.side && !sp.out.length,
    JSON.stringify(sp)
  );

  // AI (a stand-in local AI is marked as connected)
  await go(page, 'ai', 2200);
  const ai = await page.evaluate(() => {
    const m = document.getElementById('ai-main'),
      sd = document.getElementById('ai-side'),
      sp = document.querySelector('#ai-page > .dock-split');
    const r = e => e && e.getBoundingClientRect();
    return {
      main: !!m,
      side: !!sd,
      split: !!sp,
      beside: !!(m && sd && r(sd).left >= r(m).right - 1),
      setup: !!(sd && sd.querySelector('#ai-setup'))
    };
  });

  check(
    'AI: the features and the set-up are two panes with a divider',
    ai.main && ai.side && ai.split && ai.beside && ai.setup,
    JSON.stringify(ai)
  );
  s = await scrolls(page);
  check('AI: the screen itself does not scroll', s.page === 0 && s.panel === 0, JSON.stringify(s));
  sp = await spill(page, '#ai-side');
  check(
    'AI: nothing in the side pane reaches past its edge, its folds open (the AI settings card included)',
    sp.side && !sp.out.length,
    JSON.stringify(sp)
  );

  // the console floats
  await go(page, 'control', 2000);
  await page.evaluate(() => {
    const b = document.querySelector('#cp-dock [data-open="console"]');
    if (b) b.click();
  });
  await page.waitForTimeout(700);
  await page.click('#gcode-float');
  await page.waitForTimeout(500);
  let fw = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="console"]');
    return {
      win: !!w,
      holds: !!(w && w.querySelector('#pp-console')),
      shown: !!(w && !w.hidden),
      sheet: !!(window.Deck && Deck.anyOpen()),
      focus: !!(w && w.contains(document.activeElement))
    };
  });

  check(
    'Console: Float takes the card into a window and closes the sheet',
    fw.win && fw.holds && fw.shown && !fw.sheet,
    JSON.stringify(fw)
  );
  check('Console: the window takes the keyboard focus', fw.focus);
  const clear = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="console"]').getBoundingClientRect();

    const hit = s => {
      const e = document.querySelector(s);
      if (!e) return false;
      const r = e.getBoundingClientRect();
      return (
        r.width > 0 && r.left < w.right && r.right > w.left && r.top < w.bottom && r.bottom > w.top
      );
    };

    return { halt: hit('#strip-halt'), job: hit('#tile-job'), cam: hit('#tile-cam') };
  });

  check(
    'Console: a first float covers neither Halt, the print card nor the camera window',
    !clear.halt && !clear.job && !clear.cam,
    JSON.stringify(clear)
  );
  const before = await box(page, '.fp-win[data-float="console"]');

  await page.focus('.fp-win[data-float="console"] .fp-bar');
  await page.keyboard.press('ArrowLeft');
  const moved = await box(page, '.fp-win[data-float="console"]');

  check(
    'Console: ArrowLeft on its bar moves it 12 px',
    Math.abs(before.x - moved.x - 12) <= 1,
    `${before.x} -> ${moved.x}`
  );
  const bar = await box(page, '.fp-win[data-float="console"] .fp-title');

  await page.mouse.move(bar.x + 10, bar.y + 5);
  await page.mouse.down();
  await page.mouse.move(bar.x - 90, bar.y + 65, { steps: 5 });
  await page.mouse.up();
  const dragged2 = await box(page, '.fp-win[data-float="console"]');

  check(
    'Console: dragging its bar moves it',
    dragged2.x < moved.x - 80 && dragged2.y > moved.y + 50,
    JSON.stringify({ moved, dragged2 })
  );
  await go(page, 'files', 900);
  fw = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="console"]');
    return !!w && w.hidden;
  });
  check('Console: unpinned, it hides on another screen', fw);
  await go(page, 'control', 900);
  await page.click('.fp-win[data-float="console"] [data-fp="pin"]');
  await go(page, 'files', 900);
  fw = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="console"]');
    return !!w && !w.hidden && !!w.querySelector('#gcode-input');
  });
  check('Console: pinned, it stays over another screen', fw);
  await page.reload({ waitUntil: 'load' });
  await page.waitForTimeout(2200);
  await go(page, 'maintenance', 1200);
  fw = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="console"]');
    return { here: !!w && !w.hidden, pinned: !!w && w.classList.contains('fp-pinned') };
  });
  check(
    'Console: after a reload it floats again, pinned',
    fw.here && fw.pinned,
    JSON.stringify(fw)
  );
  await go(page, 'control', 1500);
  await page.evaluate(() => {
    const b = document.querySelector('#cp-dock [data-open="console"]');
    if (b) b.click();
  });
  await page.waitForTimeout(600);
  fw = await page.evaluate(() => ({
    sheet: !!(window.Deck && Deck.anyOpen()),
    holds: !!document.querySelector('.fp-win[data-float="console"] #pp-console')
  }));
  check(
    'Console: the Console button brings the window forward instead of an empty sheet',
    !fw.sheet && fw.holds,
    JSON.stringify(fw)
  );

  // Settings says so
  await go(page, 'prefs', 1500);
  const said = await page.evaluate(
    () => (document.getElementById('layout-floats') || {}).textContent || ''
  );

  check(
    'Settings: Preferences says the console floats over every screen',
    /G-code console floats over every screen/.test(said),
    said
  );

  // the Slicer's objects
  await go(page, 'slicer', 2500);

  // The pinned console lies over the list, so it is dragged out of the way.
  const at = await drag(page, CONSOLE_BAR, 350, 150);
  check('Console: its bar drags it over the Slicer', at.x > 500, JSON.stringify(at));
  await page.click('#sl-obj-float').catch(() => {});
  await page
    .waitForSelector('.fp-win[data-float="objects"] #sl-objs', { timeout: 15000 })
    .catch(() => {});
  const ob = await page.evaluate(() => {
    const w = document.querySelector('.fp-win[data-float="objects"]');
    return {
      win: !!w,
      inside: !!(w && w.closest('#sl-prepare')),
      list: !!(w && w.querySelector('#sl-objs')),
      shown: !!(w && w.getBoundingClientRect().width > 0)
    };
  });

  check(
    'Slicer: the object list floats over the plate with its list inside',
    ob.win && ob.inside && ob.list && ob.shown,
    JSON.stringify(ob)
  );
  await page.click('.fp-win[data-float="objects"] [data-fp="back"]');
  await page.waitForTimeout(400);
  const home = await page.evaluate(() => ({
    win: !!document.querySelector('.fp-win[data-float="objects"]'),
    docked: !!document.querySelector('#sl-dock > #sl-blk-objects')
  }));

  check(
    'Slicer: Put back returns the object list to the dock',
    !home.win && home.docked,
    JSON.stringify(home)
  );

  // Reset layout
  await drag(page, CONSOLE_BAR, -350, -150);
  await go(page, 'prefs', 1200);
  await page.click('#layout-reset');
  await page.click('#layout-yes');
  await page.waitForTimeout(600);
  const reset = await page.evaluate(() => ({
    win: document.querySelectorAll('.fp-win').length,
    console:
      !!document.querySelector('#cp-hold > #pp-console') ||
      !!document.querySelector('.cp-sheet #pp-console'),
    said: (document.getElementById('layout-floats') || {}).textContent || '',
    keys: Object.keys(localStorage).filter(k => k.startsWith('dejavu1.layout.')).length
  }));

  check(
    'Reset layout: every floating window goes back',
    reset.win === 0 && reset.console,
    JSON.stringify(reset)
  );
  check(
    'Reset layout: no layout key is left in this browser',
    reset.keys === 0,
    String(reset.keys)
  );
  check(
    'Reset layout: Preferences says nothing floats',
    /^Nothing floats\./.test(reset.said),
    reset.said
  );
  await go(page, 'fleet', 1200);
  const def = await page.evaluate(
    () => +document.querySelector('#fleet-dock > .dock-split').getAttribute('aria-valuenow')
  );

  check(
    'Reset layout: the All printers side pane is back at its default width',
    def === 300,
    String(def)
  );

  check('1366: no script errors on the way', errors.length === 0, errors.join(' | '));
  await browser.close();
}

async function phone(playwright, base) {
  const { browser, context } = await kit.openBrowser(playwright, 390);
  const page = await context.newPage();
  const errors = [];

  page.on('pageerror', e => errors.push(String(e.message || e)));
  await kit.openDashboard(page, base);
  for (const [dest, sel] of [
    ['fleet', '#fleet-dock > .dock-split'],
    ['ai', '#ai-page > .dock-split']
  ]) {
    await go(page, dest, 1800);
    const st = await page.evaluate(s => {
      const e = document.querySelector(s);
      return { split: e ? getComputedStyle(e).display : 'none' };
    }, sel);
    check(
      `390 ${dest}: the divider is gone and the panes stack`,
      st.split === 'none',
      JSON.stringify(st)
    );
  }

  const stacked = await page.evaluate(() => {
    const m = document.getElementById('fleet-main'),
      sd = document.getElementById('fleet-side');
    return !!(m && sd);
  });

  await go(page, 'fleet', 800);
  const order = await page.evaluate(() => {
    const m = document.getElementById('fleet-main').getBoundingClientRect(),
      sd = document.getElementById('fleet-side').getBoundingClientRect();
    return sd.top >= m.bottom - 1;
  });

  check('390 fleet: Add a printer comes under the printers', stacked && order);
  check('390: no script errors on the way', errors.length === 0, errors.join(' | '));
  await browser.close();
}

async function main() {
  const playwright = kit.loadPlaywright();
  if (process.argv.includes('--probe')) process.exit(kit.findChromium(playwright) ? 0 : 2);
  const srv = await kit.startServer();

  try {
    // A stand-in local AI marked as connected, so the AI screen shows its
    // features and set-up (as tools/parts-check.js does)
    execFileSync(
      'python3',
      [
        '-c',
        "import ai_assistant, storage; storage.save_json(ai_assistant._SETTINGS_PATH, {'provider': 'ollama', 'tested': {'ollama': 1}})"
      ],
      { cwd: path.join(kit.ROOT, 'backend'), env: { ...process.env, DEJAVU_DATA_DIR: srv.data } }
    );
    await computer(playwright, srv.base);
    await phone(playwright, srv.base);
  } finally {
    srv.child.kill();
  }

  console.log(failed ? `${failed} panes check(s) failed` : 'All panes checks passed');
  process.exit(failed ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

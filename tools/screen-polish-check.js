/* The final polish of the screens in a real browser, on demo data and a server of its own:
 *   - the "continue on this computer" offer is one message in the notification orb, with an Open here button that works,
 *     and no row of its own in the dock (at 1366 and 390 px);
 *   - the Automations builder fits a screen without scrolling at 1366 px, an example fills it, Save adds a rule;
 *   - the Photo studio shows a dashed empty preview until an image is chosen;
 *   - the connection orb's Connection settings button opens Settings from any screen, on a group that finds, tests and adds a printer;
 *   - text on the Slicer's main buttons and the numbers on the plate drawing keep 4.5 to 1 in light and dark.
 * Run: node tools/screen-polish-check.js          all of it (about 2 minutes)
 *      node tools/screen-polish-check.js --probe  only says whether Playwright and a Chromium are available
 * Needs Playwright for Node and a Chromium (DEJAVU_BROWSER names the file if it is somewhere unusual). */
'use strict';
const http = require('http');
const kit = require('./sweep-kit.js');

function post(base, route, body) {
  return new Promise((resolve, reject) => {
    const u = new URL(base + route);
    const data = JSON.stringify(body);
    const req = http.request(
      {
        hostname: u.hostname,
        port: u.port,
        path: u.pathname,
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) }
      },
      res => {
        let out = '';
        res.on('data', c => (out += c));
        res.on('end', () => resolve({ status: res.statusCode, out }));
      }
    );

    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

let failed = 0;

function check(name, cond, extra) {
  console.log((cond ? 'PASS  ' : 'FAIL  ') + name + (!cond && extra ? '  ' + extra : ''));
  if (!cond) failed++;
}

/* Contrast of one element's text over the colour behind it, read the way the browser paints it (a 1x1 canvas turns
 * any colour notation into red, green, blue). Runs in the page. */
const CONTRAST_IN_PAGE = `
  (sel) => {
    const c = document.createElement('canvas'); c.width = c.height = 1;
    const g = c.getContext('2d', { willReadFrequently: true });
    const rgba = v => { g.clearRect(0, 0, 1, 1); g.fillStyle = '#000'; g.fillStyle = v; g.fillRect(0, 0, 1, 1); const d = g.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
    const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    const lum = ([r, gg, b]) => 0.2126 * lin(r) + 0.7152 * lin(gg) + 0.0722 * lin(b);
    const out = [];
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      const cs = getComputedStyle(el);
      let fg = rgba(cs.color), bg = null, bgImage = false;
      for (let n = el; n && !bg; n = n.parentElement) {
        const s = getComputedStyle(n);
        if (s.backgroundImage !== 'none') bgImage = true;
        const b = rgba(s.backgroundColor);
        if (b[3] > 0.95) bg = b;
      }
      bg = bg || [255, 255, 255, 1];
      const L1 = lum(fg), L2 = lum(bg);
      out.push({ text: (el.textContent || '').trim().slice(0, 24), ratio: (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05), image: bgImage });
    }
    return out;
  }`;

async function main() {
  const playwright = kit.loadPlaywright();
  if (process.argv.includes('--probe')) {
    process.exit(kit.findChromium(playwright) ? 0 : 2);
  }
  const srv = await kit.startServer();

  try {
    // The offer: a phone says where it was, then each width opens the dashboard.
    await post(srv.base, '/api/handoff', {
      device_id: 'phone-1',
      device_name: 'Phone',
      view: { tab: 'games' }
    });
    for (const width of [1366, 390]) {
      const { browser, context } = await kit.openBrowser(playwright, width);
      const page = await context.newPage();
      const errors = [];

      page.on('pageerror', e => errors.push(String(e.message || e)));
      await kit.openDashboard(page, srv.base);
      await page
        .waitForFunction(
          () =>
            [...document.querySelectorAll('.orb-bubble-wrap button')].some(
              b => b.textContent.trim() === 'Open here'
            ),
          null,
          { timeout: 12000 }
        )
        .catch(() => {});

      const seen = await page.evaluate(() => ({
        row: !!document.getElementById('handoff'),
        messages: [...document.querySelectorAll('.orb-bubble-wrap')].map(w => ({
          text: w.textContent.replace(/\s+/g, ' ').trim(),
          buttons: [...w.querySelectorAll('button')].map(b => b.textContent.trim())
        }))
      }));
      const offers = seen.messages.filter(m => m.buttons.includes('Open here'));

      check(`${width}: the dock has no row of its own for the offer`, !seen.row);
      check(
        `${width}: the offer is one message in the orb`,
        offers.length === 1,
        JSON.stringify(seen.messages)
      );

      // The second window sees the first one (now on Games after Open here) as the newest other device.
      check(
        `${width}: it names the device and the place`,
        offers.length === 1 &&
          /(Phone|other computer) was on Games\. Open the same here\?/.test(offers[0].text),
        offers[0] && offers[0].text
      );
      if (offers.length) {
        await page
          .locator('.orb-bubble-wrap button.ob-action', { hasText: 'Open here' })
          .first()
          .click();
        await page.waitForTimeout(700);
        check(
          `${width}: Open here goes to the same place`,
          /games/.test(await page.evaluate(() => location.hash))
        );
      }

      check(`${width}: no script errors on the way`, errors.length === 0, errors.join(' | '));
      await browser.close();
    }

    // Automations: fits one screen on a computer, an example fills the form, Save adds a rule.
    for (const width of [1366, 390]) {
      const { browser, context } = await kit.openBrowser(playwright, width);
      const page = await context.newPage();
      const errors = [];

      page.on('pageerror', e => errors.push(String(e.message || e)));
      await kit.openDashboard(page, srv.base);
      await page.evaluate(() => (location.hash = '#/automations'));
      await page.waitForSelector('#rule-form [data-preset]', { timeout: 10000 });
      await page.waitForTimeout(600);
      if (width >= 1100) {
        const over = await page.evaluate(() => {
          let worst = 0;
          for (const el of document.querySelectorAll(
            '#tab-automations, #tab-automations *, main.wrap'
          )) {
            const cs = getComputedStyle(el);
            if (!/(auto|scroll)/.test(cs.overflowY)) continue;
            const r = el.getBoundingClientRect();
            if (r.width < 60 || r.height < 60) continue;
            worst = Math.max(worst, el.scrollHeight - el.clientHeight);
          }

          return worst;
        });
        check(
          `${width}: Automations fits the window without scrolling`,
          over <= 4,
          `scrolls ${over} px`
        );
        const grid = await page.evaluate(() => {
          const f = document.getElementById('rule-form');
          return (
            getComputedStyle(f).display +
            ' / ' +
            getComputedStyle(f).gridTemplateColumns.split(' ').length +
            ' columns'
          );
        });

        check(`${width}: the four steps sit side by side`, /^grid \/ 4 columns$/.test(grid), grid);
      }

      const first = page.locator('#rule-form [data-preset]').first();
      const label = (await first.textContent()).trim();

      await first.click();
      await page.waitForTimeout(300);
      const filled = await page.evaluate(() => document.getElementById('rf-name').value);

      check(`${width}: an example fills the name`, filled === label, filled);
      const boxes = await page.evaluate(() =>
        ['#rf-trigger', '#rf-condition', '#rf-action', '#rf-printer', '#rf-name', '#rf-save'].map(
          sel => {
            const e = document.querySelector(sel);
            if (!e) return { sel, bad: true };
            const b = e.getBoundingClientRect();
            return {
              sel,
              bad: !(b.width > 40 && b.height > 20 && b.left >= 0 && b.right <= innerWidth + 0.5)
            };
          }
        )
      );

      check(
        `${width}: every step and the Save button are inside the window`,
        boxes.every(b => !b.bad),
        JSON.stringify(boxes.filter(b => b.bad))
      );
      const before = await page.locator('#rule-list .rule-row').count();

      await page.locator('#rf-save').scrollIntoViewIfNeeded();
      await page.locator('#rf-save').click();
      await page
        .waitForFunction(
          n => document.querySelectorAll('#rule-list .rule-row').length > n,
          before,
          { timeout: 8000 }
        )
        .catch(() => {});

      const after = await page.locator('#rule-list .rule-row').count();

      check(
        `${width}: Save adds the rule to the list`,
        after === before + 1,
        `${before} to ${after}`
      );
      await page.selectOption('#rf-trigger', 'temperature');
      check(
        `${width}: a trigger brings its own fields`,
        (await page.locator('#rf-sensor').count()) === 1
      );
      check(`${width}: no script errors`, errors.length === 0, errors.join(' | '));
      await browser.close();
    }

    // Photo studio: the empty preview says what to do, and goes away once there is a picture.
    {
      const { browser, context } = await kit.openBrowser(playwright, 1366);
      const page = await context.newPage();

      await kit.openDashboard(page, srv.base);
      await page.evaluate(() => (location.hash = '#/studio'));
      await page.waitForSelector('#mk-empty', { state: 'attached', timeout: 10000 });
      await page.waitForTimeout(400);
      const empty = await page.evaluate(() => {
        const p = document.getElementById('mk-empty');
        const r = p.getBoundingClientRect();
        return {
          shown: r.width > 100 && r.height > 20,
          dashed:
            /dashed/.test(getComputedStyle(p).borderTopStyle) ||
            /dashed/.test(getComputedStyle(p.closest('figure')).borderTopStyle)
        };
      });

      check(
        'Photo studio: the empty preview shows a dashed box with words',
        empty.shown && empty.dashed,
        JSON.stringify(empty)
      );
      await page.locator('#mk-test').click();
      await page.waitForTimeout(800);
      const gone = await page.evaluate(() => {
        const p = document.getElementById('mk-empty');
        return { cls: p.closest('figure').className, shown: p.getBoundingClientRect().width > 0 };
      });

      check(
        'Photo studio: the empty preview goes once a test image is chosen',
        !/is-empty/.test(gone.cls) && !gone.shown,
        JSON.stringify(gone)
      );
      await browser.close();
    }

    // The connection orb's details card has a way into Settings that works from any screen (the button sweep found it did nothing).
    {
      const { browser, context } = await kit.openBrowser(playwright, 1366);
      const page = await context.newPage();
      const errors = [];

      page.on('pageerror', e => errors.push(String(e.message || e)));
      await kit.openDashboard(page, srv.base);
      await page.evaluate(() => (location.hash = '#/readings'));
      await page.waitForTimeout(1000);
      await page.evaluate(() =>
        document.querySelectorAll('.orb-bubble-wrap').forEach(w => w.remove())
      );
      await page.locator('#link-orb').click({ force: true });
      await page.waitForSelector('#lo-card .lo-actions [data-lo=settings]', { timeout: 8000 });
      await page.locator('#lo-card .lo-actions [data-lo=settings]').click({ force: true });
      await page.waitForTimeout(900);
      const at = await page.evaluate(() => ({
        tab: document.body.dataset.tab,
        part: window.Sections && Sections.current('modules')
      }));

      check(
        'Connection settings in the connection orb opens Settings',
        at.tab === 'modules',
        JSON.stringify(at)
      );
      check('and shows the Connection group', at.part === 'connection', JSON.stringify(at));

      // The group holds the real controls: find, test and add a printer (the card of All printers, lent while Settings is open).
      const card = () =>
        page.evaluate(() => {
          const c = document.getElementById('fleet-add-card'),
            r = c && c.getBoundingClientRect();
          return {
            inSettings: !!(c && c.closest('#set-body')),
            shown: !!(r && r.height > 0 && !c.closest('.sec-off')),
            tab: document.body.dataset.tab
          };
        });

      const lent = await card();

      check(
        'the Connection group shows Find, Test and Add a printer',
        lent.inSettings && lent.shown,
        JSON.stringify(lent)
      );
      await page.locator('#add-printer-form summary').click();
      await page.waitForTimeout(300);
      const parts = await page.evaluate(() =>
        ['fleet-find', 'fleet-find-wider', 'fleet-add-test'].map(
          id => !!document.getElementById(id).offsetParent
        )
      );

      check(
        'its find and test buttons can be pressed there',
        parts.every(Boolean),
        JSON.stringify(parts)
      );
      await page.evaluate(() => (location.hash = '#/printers'));
      await page.waitForTimeout(900);
      const home = await card();

      check(
        'and the card is back in All printers when that opens',
        home.tab === 'fleet' && !home.inSettings && home.shown,
        JSON.stringify(home)
      );
      check('no script errors in the orb card', errors.length === 0, errors.join(' | '));
      await browser.close();
    }

    // Contrast of what the audit found: the Slicer's main buttons and the numbers on the plate drawing.
    for (const theme of ['light', 'dark']) {
      for (const width of [1366, 390]) {
        const { browser, context } = await kit.openBrowser(playwright, width);
        await context.addInitScript(t => {
          try {
            localStorage.setItem('dejavu1.pref.theme', t);
          } catch (e) {
            /* storage refused */
          }
        }, theme);
        const page = await context.newPage();

        await kit.openDashboard(page, srv.base);
        await page.evaluate(() => (location.hash = '#/slice'));
        await page
          .waitForSelector('#sl-e-add, .sl-btn.sl-primary', { timeout: 10000 })
          .catch(() => {});
        await page.waitForTimeout(800);
        const rows = await page.evaluate(`(${CONTRAST_IN_PAGE})('.sl-btn.sl-primary')`);
        const worst = rows.length ? Math.min(...rows.map(r => r.ratio)) : 0;

        check(
          `${theme} ${width}: the Slicer's main buttons keep 4.5 to 1 (${rows.length} found)`,
          rows.length > 0 && worst >= 4.5,
          rows.map(r => `${r.text} ${r.ratio.toFixed(2)}`).join(', ')
        );
        if (width === 1366) {
          await page.evaluate(() => (location.hash = '#/printer'));
          await page.waitForTimeout(1200);
          await page.evaluate(() =>
            document.querySelectorAll('.orb-bubble-wrap').forEach(w => w.remove())
          );
          await page.locator('[data-open="job"]').first().click({ force: true });
          await page.waitForTimeout(1200);
          const dots = await page.evaluate(`(${CONTRAST_IN_PAGE})('.plate-dot')`);

          if (dots.length) {
            check(
              `${theme}: the object numbers on the plate keep 4.5 to 1 (${dots.length} found)`,
              Math.min(...dots.map(r => r.ratio)) >= 4.5,
              dots.map(r => r.ratio.toFixed(2)).join(', ')
            );
          } else {
            check(
              `${theme}: the plate drawing has numbered objects to check`,
              false,
              'no .plate-dot on the sheet'
            );
          }

          if (theme === 'dark') {
            const fills = await page.evaluate(() => {
              const f = sel =>
                [...document.querySelectorAll(sel)].map(e => getComputedStyle(e).fill);
              return { sheet: f('.plate-sheet')[0], objects: f('.plate-obj') };
            });
            check(
              'dark: the plate objects are drawn light on the white sheet, not black',
              fills.objects.length > 0 &&
                fills.objects.every(v => v !== 'rgb(0, 0, 0)' && v !== 'none'),
              JSON.stringify(fills)
            );
          }
        }

        await browser.close();
      }
    }
  } finally {
    srv.child.kill();
  }

  console.log(failed ? `${failed} check(s) failed` : 'All screen polish checks passed');
  process.exit(failed ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

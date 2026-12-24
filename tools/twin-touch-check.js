#!/usr/bin/env node
/*
 * In a real browser: touching the twin.
 *
 * Runs on demo data (a simulated printer), so nothing here reaches a printer. It presses real parts of the picture with a real pointer (each part is
 * found by asking the twin what a press at its anchor would pick), the tags on the machine with the mouse and with the keyboard, and checks:
 * the card opens beside the part with its readings and a ring where it points, the Printer screen does not also open a sheet, a press on bare
 * picture still opens the twin and a press that only closes a card does nothing more, the readings follow the printer while what is being typed is
 * left alone, a target outside what the printer takes is explained and never sent, what each control sends, a dropped link and a print in progress
 * switch the controls that cannot work off and say why in words, Escape closes it and puts the keyboard back on the tag, and that it fits at 1366 and
 * 390 px in light and dark.
 *
 *   node tools/twin-touch-check.js [--shots <folder>] [--probe]
 */
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const shotsAt = args.indexOf('--shots') >= 0 ? args[args.indexOf('--shots') + 1] : null;
if (shotsAt) fs.mkdirSync(shotsAt, { recursive: true });
const failures = [];

const check = (ok, text) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${text}`);
  if (!ok) failures.push(text);
};

const sleep = ms => new Promise(r => setTimeout(r, ms));

const freePort = () =>
  new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });

const probe = port =>
  new Promise(resolve => {
    http
      .get({ host: '127.0.0.1', port, path: '/api/health' }, r => {
        r.resume();
        resolve(r.statusCode === 200);
      })
      .on('error', () => resolve(false));
  });

async function waitFor(fn, ms = 15000, every = 120) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({
        executablePath: process.env.DEJAVU_BROWSER || undefined,
        args: ['--no-sandbox']
      });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-touch-'));
  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: { ...process.env, PORT: String(port), DEJAVU_DATA_DIR: data, DEJAVU_NO_BROWSER: '1' }
  });

  for (let i = 0; i < 100 && !(await probe(port)); i++) await sleep(200);
  const base = `http://localhost:${port}`;
  const browser = await chromium.launch({
    executablePath: process.env.DEJAVU_BROWSER || undefined,
    args: ['--no-sandbox']
  });
  const errors = [];

  try {
    const only = args.indexOf('--only') >= 0 ? args[args.indexOf('--only') + 1] : null;
    for (const [width, label, theme, phone] of [
      [1366, 'desktop', 'light', false],
      [1366, 'dark desktop', 'dark', false],
      [390, 'phone', 'light', true]
    ].filter(v => !only || v[1] === only)) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 800 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error') errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
        } catch (e) {
          /* no storage */
        }

        window.addEventListener('dv-state', e => {
          window.__state = e.detail;
        });
      }, theme);
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /\/api\/printer\/control\//.test(r.url()))
          posts.push({
            path: r
              .url()
              .replace(/^.*\/api\/printer\/control\//, '')
              .replace(/\?.*$/, ''),
            body: JSON.parse(r.postData() || '{}')
          });
      });

      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450); // a pointer at the window's left edge opens the sidebar over what is being pressed
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      await page.waitForSelector('.t3-tag', { state: 'attached', timeout: 40000 });
      await waitFor(
        () => page.evaluate(() => !!window.__state && !!window.__state.toolheads),
        20000
      );
      await sleep(1200);
      await page.evaluate(() => {
        window.__toasts = [];
        const was = window.toast;
        window.toast = (m, ...rest) => {
          window.__toasts.push(String(m));
          return was(m, ...rest);
        };
      });

      const card = () =>
        page.evaluate(() => {
          const c = document.querySelector('.tt-card'),
            p = document.querySelector('.tt-pin');
          if (!c || c.hidden) return null;
          const r = c.getBoundingClientRect(),
            host = c.parentElement.getBoundingClientRect();

          return {
            title: c.querySelector('.tt-title').textContent,
            sub: c.querySelector('.tt-sub').textContent,
            facts: Object.fromEntries(
              [...c.querySelectorAll('.tt-facts > div')].map(d => [
                d.children[0].textContent,
                d.children[1].textContent
              ])
            ),
            controls: [...c.querySelectorAll('.tt-controls button, .tt-controls input')].map(e => ({
              tag: e.tagName,
              id: e.dataset.c || e.dataset.act || e.dataset.set || '',
              disabled: e.disabled,
              checked: e.getAttribute('aria-checked'),
              value: e.value,
              text: e.textContent.trim(),
              w: e.getBoundingClientRect().width,
              h: e.getBoundingClientRect().height
            })),
            why: c.querySelector('.tt-why').textContent,
            links: [...c.querySelectorAll('.tt-link')].map(l => l.textContent),
            inside:
              r.left >= host.left - 0.5 &&
              r.right <= host.right + 0.5 &&
              r.top >= host.top - 0.5 &&
              r.bottom <= host.bottom + 0.5,
            box: { x: r.x, y: r.y, w: r.width, h: r.height },
            sheet: c.classList.contains('tt-sheet'),
            pin: p && !p.hidden,
            focusIn: c.contains(document.activeElement),
            overHalt: (() => {
              const h = document.getElementById('strip-halt');
              if (!h || h.offsetParent === null) return false;
              const q = h.getBoundingClientRect();
              return !(
                q.right <= r.left ||
                q.left >= r.right ||
                q.bottom <= r.top ||
                q.top >= r.bottom
              );
            })(),
            covered:
              [
                [0.06, 0.06],
                [0.5, 0.06],
                [0.94, 0.06],
                [0.06, 0.5],
                [0.5, 0.5],
                [0.94, 0.5],
                [0.06, 0.94],
                [0.5, 0.94],
                [0.94, 0.94]
              ]
                .map(([fx, fy]) => {
                  const e = document.elementFromPoint(r.left + r.width * fx, r.top + r.height * fy);
                  return !e || !(c.contains(e) || e.closest('.orb-bubble-wrap'))
                    ? `${fx},${fy}: ${e ? (e.id ? '#' + e.id : '') + '.' + String(e.className).split(' ').join('.') : 'nothing'}`
                    : '';
                })
                .filter(Boolean)
                .join(' | ') || false,
            selected: [...document.querySelectorAll('.t3-tag.sel')].map(t => t.dataset.id),
            overflow: document.documentElement.scrollWidth - window.innerWidth
          };
        });

      const sheetOpen = () =>
        page.evaluate(() => document.querySelector('.cockpit').classList.contains('has-sheet'));

      const closeSheet = async () => {
        if (await sheetOpen()) {
          await page.keyboard.press('Escape');
          await sleep(250);
        }
      };

      const tagBox = async id =>
        page.evaluate(i => {
          const t = document.querySelector(`.t3-tag[data-id="${i}"]`);
          if (!t) return null;
          const r = t.getBoundingClientRect();
          return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
        }, id);

      // The tags move as the heads do: press where a tag is now, and say so when something else is over it.
      // Where the tag is and what is over it are read in one go: two reads apart let a moving head's tag slip away from the point between them.
      const pressTag = async id => {
        const at = await page.evaluate(i => {
          const t = document.querySelector(`.t3-tag[data-id="${i}"]`);
          if (!t) return null;
          const r = t.getBoundingClientRect(),
            x = r.x + r.width / 2,
            y = r.y + r.height / 2;
          const e = document.elementFromPoint(x, y),
            over = e && e.closest('.t3-tag');
          return { x, y, topmost: over ? over.dataset.id : e ? e.className || e.tagName : null };
        }, id);
        if (!at) return false;
        await page.mouse.click(at.x, at.y);
        await sleep(400);

        return at.topmost === id ? true : `covered by ${at.topmost}`;
      };

      // The page's own pick of a point near a part's anchor, then a real press there.
      const pressPart = async id => {
        const pt = await page.evaluate(i => {
          const c = document.querySelector('.twin3d-canvas'),
            r = c.getBoundingClientRect(),
            a = Workshop.twinAnchor(i);
          if (!a) return null;
          for (const [dx, dy] of [
            [0, 0],
            [8, 0],
            [-8, 0],
            [0, 8],
            [0, -8],
            [16, 0],
            [-16, 0],
            [0, 16],
            [0, -16],
            [24, 12],
            [-24, 12],
            [0, 28],
            [0, -28]
          ]) {
            if (Workshop.twinPickAt(a[0] + dx, a[1] + dy) === i)
              return { x: r.left + a[0] + dx, y: r.top + a[1] + dy };
          }

          return null;
        }, id);
        if (!pt) return false;
        await page.mouse.click(pt.x, pt.y);
        await sleep(350);

        return true;
      };

      const feed = mutate =>
        page.evaluate(
          m => {
            const s = JSON.parse(JSON.stringify(window.__state));
            new Function('s', m)(s);
            Workshop.applyState(s, true);
            const c = document.querySelector('.tt-card');

            return c && !c.hidden
              ? {
                  facts: Object.fromEntries(
                    [...c.querySelectorAll('.tt-facts > div')].map(d => [
                      d.children[0].textContent,
                      d.children[1].textContent
                    ])
                  ),
                  why: c.querySelector('.tt-why').textContent,
                  controls: [...c.querySelectorAll('.tt-controls button, .tt-controls input')].map(
                    e => ({
                      id: e.dataset.c || e.dataset.act || e.dataset.set || '',
                      disabled: e.disabled,
                      value: e.value
                    })
                  )
                }
              : null;
          },
          mutate.toString().replace(/^[^{]*\{|\}\s*$/g, '')
        );

      // ---- the tags are buttons the keyboard reaches ----
      const tags = await page.evaluate(() =>
        [...document.querySelectorAll('.t3-tag')].map(t => ({
          id: t.dataset.id,
          role: t.getAttribute('role'),
          tab: t.tabIndex
        }))
      );

      check(
        tags.length >= 5 && tags.every(t => t.role === 'button' && t.tab === 0),
        `${label}: every reading on the machine is a button the keyboard reaches (${tags.map(t => t.id).join(' ')})`
      );
      check(
        await page.evaluate(
          () =>
            !document.querySelector('.twin3d-tags').closest('[aria-hidden="true"]') &&
            document.querySelector('.twin3d-tags').getAttribute('aria-hidden') !== 'true'
        ),
        `${label}: the readings are not hidden from screen readers`
      );

      // ---- a press on bare picture opens the twin, as before ----
      if (!phone) {
        const bare = await page.evaluate(() => {
          const c = document.querySelector('.twin3d-canvas').getBoundingClientRect();
          return { x: c.left + c.width * 0.33, y: c.top + 150 };
        });
        check(
          await page.evaluate(b => {
            const e = document.elementFromPoint(b.x, b.y);
            return !!e && !!e.closest('.twin3d');
          }, bare),
          `${label}: the bare spot to press is the picture itself`
        );
        await page.mouse.click(bare.x, bare.y);
        await sleep(450);
        check(
          (await sheetOpen()) && !(await card()),
          `${label}: a press on bare picture still opens the twin's sheet and no card`
        );
        await closeSheet();
      }

      // ---- a head: by its tag ----
      const pressed = await pressTag('head:T0');

      check(pressed === true, `${label}: the head's tag is on top and can be pressed (${pressed})`);
      let c = await card();

      check(
        !!c && c.title === 'T0',
        `${label}: pressing a head's tag opens its card (${c && c.title})`
      );
      check(!(await sheetOpen()), `${label}: the same press does not also open a sheet`);
      check(!!c && c.inside, `${label}: the card sits inside the picture`);
      check(
        !!c && !c.covered,
        `${label}: nothing floats over the card (it can be pressed everywhere)${c && c.covered ? ' (' + c.covered + ')' : ''}`
      );
      check(!!c && !c.overHalt, `${label}: the card keeps clear of the Halt button`);
      check(
        !!c && c.pin !== false && (phone || c.pin),
        `${label}: a ring marks the part the card points at`
      );
      check(
        !!c &&
          ['Temperature', 'Filament', 'Nozzle'].every(k => k in c.facts) &&
          /°[CF]/.test(c.facts.Temperature),
        `${label}: it shows the head's own readings (${c && JSON.stringify(c.facts.Temperature)})`
      );
      check(
        !!c && c.selected.join() === 'head:T0',
        `${label}: the touched part is marked on the picture`
      );
      const printing = await page.evaluate(() => window.__state.state === 'printing');

      if (printing && c) {
        const load = c.controls.find(x => x.id === 'load'),
          pick = c.controls.find(x => x.id === 'pickup');
        check(
          load &&
            load.disabled &&
            (!pick || pick.disabled) &&
            /waits until the print ends/.test(c.why),
          `${label}: during a print, loading and changing heads are off and the card says why (${c.why})`
        );
      }

      check(
        !!c && c.controls.filter(x => x.tag === 'BUTTON').every(x => x.h >= 24 && x.w >= 24),
        `${label}: every button is at least 24 px`
      );
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `touch-head-${label.replace(/ /g, '-')}.png`)
        });

      // ---- the readings follow the printer; what is being typed is left alone ----
      let fed = await feed(function (s) {
        s.toolheads.T0.temperature = 201.4;
        s.toolheads.T0.target_temperature = 205;
      });

      check(
        !!fed && /^201°[CF]|^3\d\d°F/.test(fed.facts.Temperature || ''),
        `${label}: a new reading reaches the open card (${fed && fed.facts.Temperature})`
      );
      await page.locator('.tt-card input[data-c="heat"]').click();
      await page.keyboard.press('Control+A');
      await page.keyboard.type('233');
      fed = await feed(function (s) {
        s.toolheads.T0.temperature = 202.2;
      });
      check(
        !!fed && fed.controls.find(x => x.id === 'heat').value === '233',
        `${label}: a reading that arrives while a target is being typed does not wipe it`
      );

      // ---- a target outside what the printer takes is explained and never sent ----
      posts.length = 0;
      await page.evaluate(() => {
        window.__toasts.length = 0;
      });
      await page
        .locator('.tt-card input[data-c="heat"]')
        .fill(
          String(
            await page.evaluate(() =>
              typeof tempUnit === 'string' && tempUnit === 'F' ? 700 : 400
            )
          )
        );
      await page.locator('.tt-card [data-set="heat"]').click();
      await sleep(300);
      const toasts = await page.evaluate(() => window.__toasts.slice());

      check(
        posts.length === 0 && toasts.some(t => /can be set from/.test(t)),
        `${label}: 400 °C is explained in words and nothing is sent (${toasts.join(' | ').slice(0, 90)})`
      );

      // ---- a good target is sent as typed, once, and the printer's answer is waited for ----
      await page.locator('.tt-card input[data-c="heat"]').fill('215');
      await page.locator('.tt-card [data-set="heat"]').click();
      await waitFor(() => posts.length > 0, 8000);
      const heat = posts.find(p => p.path === 'temperature');

      check(
        !!heat && heat.body.toolhead === 'T0' && heat.body.target === 215,
        `${label}: Set sends the head and the target (${JSON.stringify(heat)})`
      );
      await sleep(600);

      // ---- a dropped link switches everything off and says so ----
      fed = await feed(function (s) {
        s.link_lost = true;
      });
      check(
        !!fed && fed.controls.every(x => x.disabled) && /not answering/.test(fed.why),
        `${label}: with the link down every control is off (${fed && fed.why})`
      );
      fed = await feed(function (s) {
        s.link_lost = false;
      });

      // ---- Escape closes it and clears the part ----
      await page.locator('.tt-card input[data-c="heat"]').focus();
      await page.keyboard.press('Escape');
      await sleep(250);
      check(
        !(await card()) && !(await page.evaluate(() => document.querySelector('.t3-tag.sel'))),
        `${label}: Escape closes the card and clears the marked part`
      );

      // ---- the keyboard: Tab to a tag, Enter opens, Escape closes and puts the focus back ----
      await page.evaluate(() => document.querySelector('.t3-tag[data-id="bed"]').focus());
      await page.keyboard.press('Enter');
      await sleep(300);
      c = await card();
      check(
        !!c && c.title === 'Bed' && c.focusIn,
        `${label}: Enter on the bed's tag opens its card and moves the keyboard into it`
      );
      check(
        !!c &&
          c.controls.some(x => x.id === 'bedheat') &&
          c.controls.find(x => x.id === 'bedheat').value !== undefined,
        `${label}: the bed card has its heat control`
      );
      await page.keyboard.press('Escape');
      await sleep(250);
      check(
        !(await card()) &&
          (await page.evaluate(
            () =>
              document.activeElement &&
              document.activeElement.dataset &&
              document.activeElement.dataset.id
          )) === 'bed',
        `${label}: Escape gives the keyboard back to the tag it came from`
      );

      // ---- the chamber: the light switch sends the printer's own light with every channel ----
      await pressTag('chamber');
      c = await card();
      check(
        !!c && c.title === 'Chamber' && c.controls.some(x => x.id === 'light'),
        `${label}: the chamber card holds the light switch (${c && c.controls.map(x => x.id).join(',')})`
      );
      check(
        !!c && !c.covered,
        `${label}: the chamber card is not under the camera or a tile${c && c.covered ? ' (' + c.covered + ')' : ''}`
      );
      if (c && c.controls.some(x => x.id === 'light')) {
        posts.length = 0;
        const before = c.controls.find(x => x.id === 'light').checked;

        await page.locator('.tt-card [data-c="light"]').click();
        await waitFor(() => posts.length > 0, 8000);
        const led = posts.find(p => p.path === 'led');
        const want = before === 'true' ? 0 : 1;

        check(
          !!led &&
            ['red', 'green', 'blue', 'white'].every(k => led.body[k] === want) &&
            /led/i.test(led.body.name),
          `${label}: the light switch sends every channel of the printer's own light (${JSON.stringify(led)})`
        );
      }

      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `touch-chamber-${label.replace(/ /g, '-')}.png`)
        });
      await page.keyboard.press('Escape');
      await sleep(200);
      await page.evaluate(() => {
        const c = document.querySelector('.tt-card');
        if (c && !c.hidden) c.querySelector('[data-close]').click();
      });

      // ---- a spool, pressed on the picture itself ----
      if (!phone) {
        const hit = await pressPart('spool:T0');
        c = await card();
        check(
          hit && !!c && c.title === 'Spool T0' && 'Runout check' in c.facts,
          `${label}: pressing a spool opens the spool's card (${c && c.title})`
        );
        check(!(await sheetOpen()), `${label}: a press that picked a part opens no sheet`);
        if (c && c.controls.some(x => x.id === 'runout' && !x.disabled)) {
          posts.length = 0;
          const was = c.controls.find(x => x.id === 'runout').checked === 'true';
          await page.locator('.tt-card [data-c="runout"]').click();
          await waitFor(() => posts.length > 0, 8000);
          const run = posts.find(p => p.path === 'runout');
          check(
            !!run && run.body.enabled === !was && /^e\d_filament$/.test(run.body.name),
            `${label}: the runout switch sends the sensor's own name (${JSON.stringify(run)})`
          );
        }

        // the spool card links to its head
        await page.locator('.tt-card .tt-link', { hasText: 'Its head' }).click();
        await sleep(350);
        c = await card();
        check(!!c && c.title === 'T0', `${label}: "Its head" goes to the head's card`);

        // A press on bare picture while a card is open only closes it.
        const bare = await page.evaluate(() => {
          const r = document.querySelector('.twin3d-canvas').getBoundingClientRect();
          return { x: r.left + r.width * 0.33, y: r.top + 150 };
        });

        await page.mouse.click(bare.x, bare.y);
        await sleep(450);
        check(
          !(await card()) && !(await sheetOpen()),
          `${label}: a press on bare picture with a card open closes it and opens nothing`
        );

        // "All temperatures" opens the Temperatures sheet.
        await pressTag('head:T0');
        await page.locator('.tt-card .tt-link', { hasText: 'All temperatures' }).click();
        await sleep(600);
        check(await sheetOpen(), `${label}: "All temperatures" opens the Temperatures sheet`);
        await closeSheet();
      }

      // ---- the part is gone: a card for a head the printer no longer lists closes by itself ----
      // The card gives way: with the pointer off it, it leaves a tag that a moving head slid under it, so the tag can be pressed.
      await page.mouse.move(2, 2);
      await waitFor(
        () =>
          page.evaluate(() => {
            const t = document.querySelector('.t3-tag[data-id="head:T1"]'),
              r = t && t.getBoundingClientRect();
            const e = r && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return !!e && !e.closest('.tt-card');
          }),
        4000
      );
      const second = await pressTag('head:T1');

      c = await card();
      check(
        second === true && !!c && c.title === 'T1',
        `${label}: another head's tag moves the card to that head (${second}; ${c && c.title})`
      );
      await page.evaluate(() => {
        const s = JSON.parse(JSON.stringify(window.__state));
        delete s.toolheads.T1;
        Workshop.applyState(s, true);
      });
      await sleep(500);
      const gone = await page.evaluate(() => {
        const c = document.querySelector('.tt-card');
        return { open: !!c && !c.hidden, sel: !!document.querySelector('.t3-tag.sel') };
      });

      check(
        !gone.open && !gone.sel,
        `${label}: when the printer stops listing a head its card closes and nothing stays marked`
      );

      // ---- the Feed button sends its command and the picture waits for the printer: no animation starts until a reading changes ----
      if (label === 'desktop') {
        const feedPosts = [];
        await page.route(/\/api\/printer\/control\/feed/, route => {
          feedPosts.push(route.request().postData());
          route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ ok: true })
          });
        });

        page.on('dialog', d => d.accept());
        const found = await page.evaluate(() => {
          const b = document.querySelector('[data-feed="T0"]');
          if (!b) return false;
          b.disabled = false;
          b.click();
          return true;
        });

        await sleep(1800);
        const feeding = await page.evaluate(() => (Workshop.twinFx() || {}).feeding);

        check(
          found && feedPosts.length === 1 && Array.isArray(feeding) && feeding.length === 0,
          `${label}: pressing Feed sends the command and starts no animation until the printer's own reading changes (found ${found}, sent ${feedPosts.length}, feeding ${JSON.stringify(feeding)})`
        );
      }

      // ---- the phone: the card is a sheet along the foot of the picture, inside the window ----
      if (phone) {
        await sleep(1500);
        await pressTag('head:T0');
        c = await card();
        check(
          !!c && c.sheet && c.inside && c.overflow <= 0,
          `${label}: the card is a sheet inside the window and nothing scrolls sideways (${c && JSON.stringify({ sheet: c.sheet, inside: c.inside, overflow: c.overflow })})`
        );
        if (shotsAt)
          await page.screenshot({
            path: path.join(shotsAt, `touch-head-${label.replace(/ /g, '-')}.png`)
          });
      }

      await context.close();
    }
  } finally {
    await browser.close();
    server.kill();
    try {
      fs.rmSync(data, { recursive: true, force: true });
    } catch (e) {
      /* left behind */
    }
  }

  check(errors.length === 0, `no script errors (${errors.slice(0, 3).join(' | ')})`);
  console.log(failures.length ? `\n${failures.length} check(s) failed` : '\nAll checks passed');
  process.exit(failures.length ? 1 : 0);
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

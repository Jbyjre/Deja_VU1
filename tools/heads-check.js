#!/usr/bin/env node
/*
 * In a real browser: the Head care sheet (what each head has done, the two care jobs, Done, your own tool change limit, the twin's care
 * notes) and the Heads across your printers card on the Farm desk.
 *
 * Runs on demo data (simulated printers), so nothing here reaches a printer. It opens the Head care sheet and checks: four heads with the
 * printer's own counts, eight jobs with no record yet, Done today, Done on another day (the day field cannot be set past today), a job due soon
 * and an overdue one with their words, the twin's tags saying "care due soon" and "care overdue", the limit saved and removed, the guide and
 * video links being https and opening safely, buttons with names that start with what they show, nothing wider than the phone, and the desk
 * card ranking heads by tool changes. Light, dark and a phone.
 *
 *   node tools/heads-check.js [--shots <folder>]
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

async function waitFor(fn, ms = 15000, every = 150) {
  const end = Date.now() + ms;
  let v;
  while (Date.now() < end) {
    v = await fn();
    if (v) return v;
    await sleep(every);
  }

  return v;
}

const pad = n => String(n).padStart(2, '0');

const daysAgo = n => {
  const d = new Date(Date.now() - n * 86400000);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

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

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-heads-'));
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
    // Each look uses its own practice printer, because what is recorded is kept per printer and the server keeps it between looks.
    const looks = [
      [1366, 'desktop', 'light', false, 'u1-garage'],
      [1366, 'dark desktop', 'dark', false, 'u1-studio'],
      [390, 'phone', 'light', true, 'u1-workshop']
    ];
    for (const [width, label, theme, phone, printer] of looks) {
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 900 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block',
        ...(phone ? { hasTouch: true, isMobile: true } : {})
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error' && !/Failed to load resource|WebSocket|net::ERR/.test(m.text()))
          errors.push(`${label}: ${m.text().slice(0, 200)}`);
      });
      await page.addInitScript(
        ([t, p]) => {
          try {
            localStorage.setItem('dejavu1.setup-seen', '1');
            localStorage.setItem('dejavu1.pref.theme', t);
            localStorage.setItem('dejavu1.printer', p);
          } catch (e) {
            /* no storage */
          }
        },
        [theme, printer]
      );
      const posts = [];

      page.on('request', r => {
        if (r.method() === 'POST' && /\/api\/printer\/heads/.test(r.url()))
          posts.push(
            r
              .url()
              .replace(/^.*\/api\//, '')
              .replace(/\?.*$/, '')
          );
      });

      await page.goto(base + '/?nointro#/printer', { waitUntil: 'load' });
      await sleep(1200);
      await page.mouse.move(Math.round(width / 2), 450);
      await page.evaluate(() => document.querySelector('label[for=demo-toggle]').click());
      const open = page.locator('#cp-dock [data-open="heads"]');

      await open.waitFor({ state: 'visible', timeout: 30000 });
      await waitFor(async () => !(await open.isDisabled()), 20000);
      await sleep(1500);
      await open.click();
      const body = page.locator('#pp-heads-body');

      await body.locator('.hcare-head').first().waitFor({ state: 'visible', timeout: 20000 });
      const text = sel => page.$eval(sel, n => n.textContent.replace(/\s+/g, ' ').trim());

      const chip = (head, task) =>
        page
          .locator(
            `.hcare-head[data-head="${head}"] .hcare-task:nth-child(${task === 'pogo' ? 1 : 2}) .hcare-chip`
          )
          .textContent();

      // 1. The heads and the printer's own counts.
      check((await page.locator('.hcare-head').count()) === 4, `${label}: four heads are drawn`);
      const figures = await page.$$eval('.hcare-head', heads =>
        heads.map(h =>
          [...h.querySelectorAll('.hcare-figs dd')].map(d =>
            (d.firstChild ? d.firstChild.textContent : '').trim()
          )
        )
      );

      check(
        figures.every(f => /^[\d,]+$/.test(f[0]) && /^[\d,]+$/.test(f[1]) && /^[\d,]+$/.test(f[2])),
        `${label}: each head shows tool changes, retries and errors as numbers (${JSON.stringify(figures[0])})`
      );
      check(
        /counted by the printer/.test(await text('#pp-heads-body')),
        `${label}: the tool change count says who counted it`
      );

      // 2. Nothing recorded yet: said once, never a made-up date.
      check(
        /8 care jobs have no record yet\./.test(await text('.hcare-sum')),
        `${label}: eight jobs have no record yet`
      );
      check(
        (await page.locator('.hcare-chip[data-status="unrecorded"]').count()) >= 8,
        `${label}: every job says Not recorded`
      );
      check(
        (await page.locator('.hcare-reason').count()) === 0,
        `${label}: a job with no record does not repeat a sentence about a date it does not have`
      );

      // 3. Buttons are named by what they show and are big enough.
      const names = await page.$$eval('[data-hcare="done"]', bs =>
        bs.map(b => [b.textContent.trim(), b.getAttribute('aria-label')])
      );

      check(
        names.length === 8 && names.every(([shown, name]) => name.startsWith(shown)),
        `${label}: each Done button's name starts with the words on it`
      );
      const small = await page.$$eval(
        '#pp-heads-body button, #pp-heads-body input, #pp-heads-body summary, #pp-heads-body a',
        els =>
          els
            .filter(e => {
              const r = e.getBoundingClientRect();
              return r.width && (r.height < 24 || r.width < 24);
            })
            .map(e => e.outerHTML.slice(0, 60))
      );

      check(small.length === 0, `${label}: every control is at least 24 px (${small.join(' | ')})`);

      // 4. Done today.
      await page.locator('.hcare-head[data-head="T2"] [data-hcare="done"]').first().click();
      check(
        await waitFor(async () => (await chip('T2', 'pogo')) === 'Up to date', 8000),
        `${label}: Done today makes the job Up to date`
      );
      check(
        /7 care jobs have no record yet\./.test(await text('.hcare-sum')),
        `${label}: the summary counts one job fewer without a record`
      );
      check(
        posts.includes('printer/heads/done'),
        `${label}: the press was a record, sent to the heads route`
      );
      check(
        /0 tool changes since you recorded it/.test(
          await text('.hcare-head[data-head="T2"] .hcare-reason')
        ),
        `${label}: it says how many tool changes have passed since`
      );

      // 5. Done on another day: no day past today, then a job that is due soon.
      await page.locator('.hcare-head[data-head="T0"] [data-hcare="day"]').first().click();
      const dayField = page.locator('#hcare-day');

      await dayField.waitFor({ state: 'visible', timeout: 5000 });
      check(
        (await dayField.getAttribute('max')) === daysAgo(0),
        `${label}: the day field cannot go past today`
      );
      await dayField.fill(daysAgo(130));
      await page.locator('[data-hcare="save-day"]').click();
      check(
        await waitFor(async () => (await chip('T0', 'pogo')) === 'Due soon', 8000),
        `${label}: a pogo job done 130 days ago is Due soon`
      );
      check(
        /130 days since/.test(await text('.hcare-head[data-head="T0"] .hcare-reason')),
        `${label}: the words give the days since`
      );
      check(
        /4 to 6 months/.test(await text('.hcare-head[data-head="T0"] .hcare-reason')),
        `${label}: the words say where the interval comes from`
      );

      // 6. An overdue job, and the twin saying so.
      await page.locator('.hcare-head[data-head="T1"] [data-hcare="day"]').nth(1).click();
      await page.locator('#hcare-day').fill(daysAgo(95));
      await page.locator('[data-hcare="save-day"]').click();
      check(
        await waitFor(async () => (await chip('T1', 'steel')) === 'Overdue', 8000),
        `${label}: a steel pin job done 95 days ago is Overdue`
      );
      check(
        /1 care job is overdue\./.test(await text('.hcare-sum')) &&
          /1 care job is due soon\./.test(await text('.hcare-sum')),
        `${label}: the summary names the overdue and the due soon job`
      );
      const tags = await waitFor(async () => {
        const t = await page.$$eval('.t3-tag.care', els =>
          els.map(e => e.textContent.replace(/\s+/g, ' ').trim())
        );
        return t.length === 2 ? t : null;
      }, 8000);

      check(
        Boolean(tags) &&
          tags.some(t => /^T0.*care due soon$/.test(t)) &&
          tags.some(t => /^T1.*care overdue$/.test(t)),
        `${label}: the twin's tags say care due soon on T0 and care overdue on T1 (${JSON.stringify(tags)})`
      );
      if (shotsAt)
        await page.screenshot({
          path: path.join(shotsAt, `heads-${label.replace(/ /g, '-')}.png`)
        });

      // 7. Your own limit.
      check(
        /No limit is set/.test(await text('#pp-heads-body .hcare-limit + .field-hint')),
        `${label}: with no limit it says none is built in`
      );
      await page.fill('#hcare-limit', '100');
      await page.locator('#hcare-limit-form button[type="submit"]').click();
      check(
        await waitFor(
          async () => /Your limit is 100 tool changes/.test(await text('#pp-heads-body')),
          8000
        ),
        `${label}: the limit is saved and said in words`
      );
      await page.locator('[data-hcare="clear-limit"]').click();
      check(
        await waitFor(async () => /No limit is set/.test(await text('#pp-heads-body')), 8000),
        `${label}: the limit can be removed`
      );

      // 8. The record is kept: a fresh read of the page still has it.
      const again = await page.evaluate(
        async p => (await fetch(`/api/printer/heads?demo=1&printer=${p}`)).json(),
        printer
      );
      const t0 = again.heads.find(h => h.head === 'T0').tasks.find(t => t.id === 'pogo');

      check(
        t0.done_on === daysAgo(130) && t0.status === 'due_soon',
        `${label}: the server kept T0's pogo job as done on the day typed`
      );

      // 9. Links open safely and the sources are named.
      const links = await page.$$eval('#pp-heads-body a', as =>
        as.map(a => [a.getAttribute('href'), a.getAttribute('rel'), a.getAttribute('target')])
      );

      check(
        links.length === 2 &&
          links.every(
            ([h, rel, t]) =>
              /^https:\/\//.test(h) &&
              /noopener/.test(rel) &&
              /noreferrer/.test(rel) &&
              t === '_blank'
          ),
        `${label}: the guide and video links are https and open safely`
      );
      check(
        links.some(([h]) => /^https:\/\/wiki\.snapmaker\.com\//.test(h)),
        `${label}: the guide is Snapmaker's wiki`
      );

      // 10. Nothing wider than the screen.
      const wide = await page.evaluate(() => {
        const sheet = document.querySelector('#pp-heads');
        return sheet ? sheet.scrollWidth - sheet.clientWidth : -1;
      });

      check(wide <= 1, `${label}: the card is not wider than its sheet (${wide} px over)`);

      // 11. The Farm desk ranks the heads of every printer by tool changes.
      await page.keyboard.press('Escape');
      await page.goto(base + '/?nointro#/fleet', { waitUntil: 'load' });
      const card = page.locator('#dk-heads');

      await card.waitFor({ state: 'attached', timeout: 20000 });
      const ranked = await waitFor(async () => {
        const rows = await page.$$eval('#dk-heads tbody tr', trs =>
          trs.map(tr =>
            Number(((tr.children[1].firstChild || {}).textContent || '').replace(/,/g, ''))
          )
        );
        return rows.length >= 4 ? rows : null;
      }, 20000);

      check(
        Boolean(ranked) && ranked.every((n, i) => i === 0 || n <= ranked[i - 1]),
        `${label}: the desk lists heads with the most tool changes first (${JSON.stringify((ranked || []).slice(0, 6))})`
      );
      check(
        /Snapmaker publishes no number of tool changes/.test(await text('#dk-heads')),
        `${label}: the desk says a high count is not proof of wear`
      );
      await context.close();
    }

    check(errors.length === 0, 'no script errors on any screen');
    if (errors.length) console.log(errors.join('\n'));
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} head care check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll head care checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(2);
});

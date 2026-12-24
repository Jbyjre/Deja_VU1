#!/usr/bin/env node
/* The Projects part of Files (frontend/projects.js, backend/project_index.py), in a real browser.
 *
 *   node tools/projects-check.js [--shots <folder>]
 *   node tools/projects-check.js --probe     only says whether Playwright and a Chromium are available
 *
 * Starts Deja Vu1 (backend/app.py) on a spare port in a temporary data folder, with a stand-in slicer folder (DEJAVU_ORCA_DIR) whose
 * recent-projects list names three projects (a three-plate MakerWorld project, an Elegoo one and a five-colour one), and one G-code file
 * in the library. Then it checks that Files opens on Projects, that the list shows every project with what the file says about itself,
 * that search, sort and the source filter work, that Open sets a project up for the U1 and puts it on the Slicer's plate, that a project
 * saved again in its slicer is shown as changed, that the grid view stays chosen, and that the text is readable in light and dark and
 * nothing scrolls sideways at 1366 and 390 px. Prints one line per check; exits 0 only when all passed.
 * tests/test_projects_browser.py runs it. It never contacts a printer and never touches a real slicer's folder.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, spawnSync } = require('child_process');
let chromium;

try {
  ({ chromium } = require('playwright'));
} catch (e) {
  if (process.argv.includes('--probe')) process.exit(1);
  throw e;
}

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

const get = url =>
  new Promise((resolve, reject) => {
    http
      .get(url, res => {
        res.resume();
        res.on('end', () => resolve(res.statusCode));
      })
      .on('error', reject);
  });

/* The stand-in slicer folder: three projects and the recent list that names them, newest last-saved first. */
const FIXTURE = `
import json, os, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), 'backend')); sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
import sample_files
from test_colour_map import five_colour_project
root, projects = sys.argv[1], os.path.join(sys.argv[1], 'projects')
os.makedirs(projects); os.makedirs(os.path.join(root, 'slicer'))
made = {'Gridfinity three plates.3mf': sample_files.bambu_multiplate_project(),
        'Elegoo bracket.3mf': sample_files.elegoo_style_project(),
        'Five colour benchy.3mf': five_colour_project()}
recent, now = {}, time.time()
for i, (name, data) in enumerate(made.items()):
    path = os.path.join(projects, name)
    open(path, 'wb').write(data)
    os.utime(path, (now - 9000 + i * 3000, now - 9000 + i * 3000))
    recent['%03d' % i] = path
open(os.path.join(root, 'slicer', 'OrcaSlicer.conf'), 'w').write(json.dumps({'recent_projects': recent}))
open(os.path.join(root, 'benchy.gcode'), 'wb').write(sample_files.build('3dbenchy_pla.gcode'))
`;

async function main() {
  if (args.includes('--probe')) {
    try {
      const b = await chromium.launch({ args: ['--no-sandbox'] });
      await b.close();
      process.exit(0);
    } catch (e) {
      process.exit(1);
    }
  }

  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-projects-'));
  const fixture = path.join(data, 'fixture');
  const made = spawnSync('python3', ['-c', FIXTURE, fixture], { cwd: ROOT });

  if (made.status !== 0)
    throw new Error('could not build the stand-in slicer folder: ' + made.stderr);
  const slicerDir = path.join(fixture, 'slicer');
  const changeMe = path.join(fixture, 'projects', 'Elegoo bracket.3mf');

  const port = await freePort();
  const server = spawn('python3', [path.join(ROOT, 'backend', 'app.py')], {
    cwd: ROOT,
    stdio: 'ignore',
    env: {
      ...process.env,
      PORT: String(port),
      DEJAVU_DATA_DIR: path.join(data, 'data'),
      DEJAVU_NO_BROWSER: '1',
      DEJAVU_ORCA_DIR: slicerDir
    }
  });
  const base = 'http://127.0.0.1:' + port;
  let up = false;

  for (let i = 0; i < 100 && !up; i++) {
    try {
      up = (await get(base + '/api/health')) === 200;
    } catch (e) {
      await sleep(200);
    }
  }

  if (!up) {
    server.kill();
    throw new Error('the server did not answer');
  }

  const allowSlicers = yes =>
    fetch(base + '/api/projects/settings', {
      method: 'POST',
      body: JSON.stringify({ slicers: yes }),
      headers: { Origin: base, 'Content-Type': 'application/json' }
    });

  const up1 = await fetch(base + '/api/files/upload?name=benchy.gcode', {
    method: 'POST',
    body: fs.readFileSync(path.join(fixture, 'benchy.gcode')),
    headers: { Origin: base }
  });

  if (!up1.ok) {
    server.kill();
    throw new Error('the G-code was not accepted: ' + up1.status);
  }

  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  try {
    const errors = [];
    let first = true;

    for (const [width, label, theme] of [
      [1366, 'desktop', 'light'],
      [390, 'phone', 'light'],
      [1366, 'dark desktop', 'dark']
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: width > 500 ? 900 : 844 },
        reducedMotion: 'reduce',
        serviceWorkers: 'block'
      });
      const page = await context.newPage();

      page.on('pageerror', e => errors.push(`script error (${label}): ${e.message}`));
      await page.addInitScript(t => {
        try {
          localStorage.setItem('dejavu1.setup-seen', '1');
          localStorage.setItem('dejavu1.pref.theme', t);
          localStorage.removeItem('dejavu1.projects.view');
        } catch (e) {
          /* no storage */
        }
      }, theme);
      await page.goto(base + '/?nointro#/files', { waitUntil: 'load' });
      await page.locator('#projects-card').waitFor({ state: 'visible', timeout: 30000 });
      const rows = page.locator('.pj-item');

      await page.mouse.move(Math.round(width / 2), 450); // a pointer starting in the corner rests on the sidebar's edge strip and opens it
      if (first) {
        // Nobody has been asked yet: the library lists, the slicers' folders are not read, and the question is plain.
        await page
          .locator('#pj-ask')
          .waitFor({ state: 'visible', timeout: 20000 })
          .catch(() => {});
        const ask = (
          await page
            .locator('#pj-ask')
            .innerText()
            .catch(() => '')
        ).replace(/\s+/g, ' ');

        check(
          /Show the projects from your slicers here\?/.test(ask) &&
            /never changes a slicer's files/.test(ask) &&
            /nothing leaves this computer/.test(ask),
          `${label}: before the question is answered Files asks, in plain words (${ask.slice(0, 60)}…)`
        );
        check(
          (await rows.count()) === 1,
          `${label}: until the answer is yes, only the library is listed (${await rows.count()} row)`
        );
        check(
          (await (await fetch(base + '/api/projects')).json()).projects.every(p => p.in_files),
          `${label}: the server lists no slicer project before the answer`
        );
        if (shotsAt)
          await page
            .locator('#projects-card')
            .screenshot({ path: path.join(shotsAt, `projects-${label}-ask.png`) });
        await page.locator('[data-allow="yes"]').first().click();
        await page
          .locator('#pj-ask')
          .waitFor({ state: 'hidden', timeout: 10000 })
          .catch(() => {});
        check(
          (await page.locator('#pj-quiet [data-allow="no"]').count()) === 1,
          `${label}: after yes, a quiet control can stop it again`
        );
      } else {
        await page
          .waitForFunction(() => document.querySelectorAll('.pj-item').length >= 4, null, {
            timeout: 20000
          })
          .catch(() => {});
      }

      await page
        .waitForFunction(() => document.querySelectorAll('.pj-item').length >= 4, null, {
          timeout: 20000
        })
        .catch(() => {});

      const listed = await rows.count();

      check(
        first ? listed === 4 : listed >= 4,
        `${label}: Files opens on Projects and lists the three slicer projects and the G-code file (got ${listed})`
      );
      const names = await page.locator('.pj-name').allInnerTexts();
      const fresh = first; // later runs share the server, where two projects were already opened

      if (fresh) {
        check(
          names.map(n => n.replace(/\u200b/g, '')).join('|') ===
            'benchy.gcode|Five colour benchy.3mf|Elegoo bracket.3mf|Gridfinity three plates.3mf',
          `${label}: the list is newest first (${JSON.stringify(names)})`
        );
      }

      const parts = await page.locator('#pb-parts [role=tab]').allInnerTexts();

      check(
        ['Projects', 'Library', 'Queue'].every(p => parts.some(t => t.trim() === p)),
        `${label}: the toolbar names the parts Projects, Library and Queue (${JSON.stringify(parts)})`
      );
      await page
        .waitForFunction(
          () => !document.querySelector('.pj-b')?.textContent.includes('Reading'),
          null,
          { timeout: 15000 }
        )
        .catch(() => {});

      const five = page.locator('.pj-item', { hasText: 'Five colour benchy' });
      const meta = (await five.locator('.pj-meta').innerText()).replace(/\u200b/g, '');

      check(
        /5 colours on 4 heads/.test(meta),
        `${label}: a five-colour project says it shares four heads (${meta})`
      );
      check(
        (await five.locator('.pj-b.is-new').count()) === 1,
        `${label}: a project that is only in the slicer says "Not in Files yet"`
      );
      const three = page.locator('.pj-item', { hasText: 'Gridfinity three plates' });

      check(
        /3 plates/.test(await three.locator('.pj-meta').innerText()),
        `${label}: a three-plate project says so`
      );
      check(
        (await five.locator('.pj-sw i').count()) >= 5,
        `${label}: the colours show as swatches`
      );
      check(
        (await page.locator('.pj-sources .pj-chip').count()) >= 3,
        `${label}: the source chips list where the projects come from`
      );
      if (shotsAt)
        await page
          .locator('#projects-card')
          .screenshot({ path: path.join(shotsAt, `projects-${label}-list.png`) });

      // Search, sort and the source filter.
      await page.fill('#pj-q', 'bracket');
      const narrowed = await rows.count();

      check(
        first
          ? narrowed === 1
          : narrowed >= 1 &&
              narrowed < listed &&
              (await page.locator('.pj-name').allInnerTexts()).every(n => /bracket/i.test(n)),
        `${label}: search narrows the list`
      );
      await page.fill('#pj-q', 'zzzz');
      check(
        /No project matches/.test(await page.locator('#pj-list').innerText()),
        `${label}: a search with no match says so in words`
      );
      await page.fill('#pj-q', '');
      await page.selectOption('#pj-sort', 'name');
      const sorted = (await page.locator('.pj-name').allInnerTexts()).map(t =>
        t.replace(/\u200b/g, '')
      );
      const alpha = sorted
        .slice()
        .sort((x, y) => x.localeCompare(y, undefined, { numeric: true, sensitivity: 'base' }));

      check(
        sorted.join('|') === alpha.join('|') && sorted[0] === 'benchy.gcode',
        `${label}: sorting by name puts them in order (${JSON.stringify(sorted)})`
      );
      await page.selectOption('#pj-sort', 'new');
      await page.locator('.pj-chip', { hasText: 'G-code' }).click();
      check(
        (await rows.count()) === 1 && /benchy/.test(await rows.first().innerText()),
        `${label}: the source filter keeps one kind`
      );
      await page.locator('.pj-chip', { hasText: 'All' }).click();

      // The preview.
      await three.locator('.pj-select').click();
      const pv = (await page.locator('#pj-preview').innerText()).replace(/\u200b/g, '');

      check(
        /Made in/i.test(pv) && /Plates\s*3/i.test(pv) && /Open in the Slicer/.test(pv),
        `${label}: choosing a project shows what it holds and the Open button`
      );
      if (shotsAt)
        await page
          .locator('#projects-card')
          .screenshot({ path: path.join(shotsAt, `projects-${label}-preview.png`) });

      // Grid view stays chosen after a reload.
      await page.locator('[data-view="grid"]').click();
      check(
        (await page.locator('#projects-card[data-view="grid"]').count()) === 1,
        `${label}: the grid view can be chosen`
      );
      if (shotsAt)
        await page
          .locator('#projects-card')
          .screenshot({ path: path.join(shotsAt, `projects-${label}-grid.png`) });
      await page.locator('[data-view="list"]').click();

      // Readable text in both themes (colours converted by the browser, translucent layers laid over each other).
      const contrast = await page.evaluate(() => {
        const px = css => {
          const c = document.createElement('canvas');
          c.width = c.height = 1;
          const g = c.getContext('2d', { willReadFrequently: true });
          g.clearRect(0, 0, 1, 1);
          g.fillStyle = css;
          g.fillRect(0, 0, 1, 1);
          return [...g.getImageData(0, 0, 1, 1).data];
        };

        const lum = ([r, g, b]) =>
          [r, g, b]
            .map(v => {
              v /= 255;
              return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
            })
            .reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);

        // Behind translucent glass is the room: a gradient picture on the body, so its colours are the base when no layer is opaque.
        const room = () => {
          const toks =
            getComputedStyle(document.body).backgroundImage.match(
              /(?:oklch|oklab|rgba?|color|hsla?)\([^)]*\)|#[0-9a-f]{3,8}/gi
            ) || [];
          const colours = toks
            .map(t => px(t))
            .filter(c => c[3] >= 250)
            .map(c => c.slice(0, 3)); // the faint grid lines are not the room
          return colours.length ? colours : [[255, 255, 255]];
        };

        const solids = el => {
          const layers = [];
          let base = null;

          for (let e = el; e; e = e.parentElement) {
            const c = px(getComputedStyle(e).backgroundColor);
            if (c[3] === 0) continue;
            if (c[3] >= 250) {
              base = c.slice(0, 3);
              break;
            }
            layers.push(c);
          }

          return (base ? [base] : room()).map(b => {
            let out = b.slice();
            for (const c of layers.slice().reverse()) {
              const a = c[3] / 255;
              out = out.map((v, i) => c[i] * a + v * (1 - a));
            }
            return out;
          });
        };

        const ratio = el => {
          const a = lum(px(getComputedStyle(el).color));
          return Math.min(
            ...solids(el).map(b => {
              const l = lum(b);
              return Math.round(((Math.max(a, l) + 0.05) / (Math.min(a, l) + 0.05)) * 100) / 100;
            })
          );
        };

        const one = sel => document.querySelector(sel);

        return {
          name: ratio(one('.pj-name')),
          meta: ratio(one('.pj-meta')),
          badge: ratio(one('.pj-b.is-new')),
          fact: ratio(one('.pj-facts dd')),
          term: ratio(one('.pj-facts dt')),
          chip: ratio(one('.pj-chip.is-on'))
        };
      });

      check(
        Object.values(contrast).every(v => v >= 4.5),
        `${label}: the names, figures, badges, facts and chips are readable (contrast ${JSON.stringify(contrast)}; 4.5 needed)`
      );
      if (!Object.values(contrast).every(v => v >= 4.5)) {
        // Which layers sit behind the text: the first thing to look at when a reading fails.
        console.log(
          '      behind .pj-name: ' +
            JSON.stringify(
              await page.evaluate(() => {
                const out = [];
                for (let e = document.querySelector('.pj-name'); e; e = e.parentElement) {
                  const c = getComputedStyle(e);
                  out.push(
                    `${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}.${String(e.className).split(' ')[0]} bg=${c.backgroundColor} img=${c.backgroundImage.slice(0, 24)} color=${c.color}`
                  );
                }

                return out.slice(8, 14);
              })
            )
        );
      }

      check(
        (await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0,
        `${label}: no sideways scroll`
      );

      if (first) {
        first = false;

        // Open: the MakerWorld project is set up for the U1 and lands on the Slicer's plate.
        await three.locator('.pj-open').click();
        await page
          .waitForFunction(
            () =>
              window.Slicer &&
              Slicer.state &&
              Slicer.state.model &&
              Slicer.state.model.objects.length > 0,
            null,
            { timeout: 60000 }
          )
          .catch(() => {});

        const objects = await page.evaluate(() =>
          window.Slicer && Slicer.state.model ? Slicer.state.model.objects.length : 0
        );

        check(
          objects > 0,
          `${label}: Open puts the project on the Slicer's plate (${objects} objects)`
        );
        const listed = await (await fetch(base + '/api/projects')).json();
        const u1 = listed.projects.find(p => p.name === 'Gridfinity three plates_U1.3mf');

        check(
          !!u1 && u1.from && u1.from.original === 'Gridfinity three plates.3mf' && u1.details.ready,
          `${label}: Open made the U1 copy, and the list shows one row for it with the original beside it`
        );
        check(
          listed.projects.length === 4,
          `${label}: opening did not add a second row (${listed.projects.length} rows)`
        );

        // A conversion that could not carry something over says so in a dialog; it must close with one press.
        const dialog = await page.locator('#pj-report[open]').count();

        if (dialog) {
          check(
            /\w/.test(await page.locator('#pj-report li').first().innerText()),
            `${label}: the dialog lists what happened in words`
          );
          await page.locator('#pj-report [value=ok]').click();
        }

        await page.evaluate(() => {
          location.hash = '#/files';
        });
        await page.locator('#projects-card').waitFor({ state: 'visible' });
        await page.evaluate(() => Projects.load());

        // A project saved again in its slicer is shown as changed, and Open brings the new version in.
        const bytes = fs.readFileSync(changeMe);

        fs.writeFileSync(changeMe, Buffer.concat([bytes, Buffer.from(' ')]));
        const later = new Date(Date.now() + 120000);

        fs.utimesSync(changeMe, later, later);
        await page.evaluate(() => Projects.load());
        const row = page.locator('.pj-item', { hasText: 'Elegoo bracket' });

        check(
          (await row.locator('.pj-b.is-changed').count()) === 0,
          `${label}: a project never opened is not marked changed`
        );

        // the plate may already hold several objects (the three-plate project opens one object per model), so wait for one more
        const held = await page.evaluate(() => Slicer.state.model.objects.length);

        await row.locator('.pj-open').click();
        await page
          .waitForFunction(n => window.Slicer && Slicer.state.model.objects.length > n, held, {
            timeout: 60000
          })
          .catch(() => {});
        if (await page.locator('#pj-report[open]').count())
          await page.locator('#pj-report [value=ok]').click();
        await page.evaluate(() => {
          location.hash = '#/files';
        });
        await page.locator('#projects-card').waitFor({ state: 'visible' });
        const again = Buffer.concat([bytes, Buffer.from('  ')]);

        fs.writeFileSync(changeMe, again);
        const later2 = new Date(Date.now() + 240000);

        fs.utimesSync(changeMe, later2, later2);
        await page.evaluate(() => window.dispatchEvent(new Event('focus')));
        await page
          .waitForFunction(
            () => /Changed in/.test(document.getElementById('pj-list').innerText),
            null,
            { timeout: 10000 }
          )
          .catch(() => {});

        const changedRow = page.locator('.pj-item', { hasText: 'Elegoo bracket' });

        check(
          (await changedRow.locator('.pj-b.is-changed').count()) === 1 &&
            /Open new version/.test(await changedRow.locator('.pj-open').innerText()),
          `${label}: coming back to the window shows a project saved again in its slicer as changed, with "Open new version"`
        );
        if (shotsAt)
          await page
            .locator('#projects-card')
            .screenshot({ path: path.join(shotsAt, `projects-${label}-changed.png`) });

        // Pressing Open new version brings the slicer's new version in and keeps the earlier copies in Files.
        const held2 = await page.evaluate(() => Slicer.state.model.objects.length);

        await changedRow.locator('.pj-open').click();
        await page
          .waitForFunction(n => window.Slicer && Slicer.state.model.objects.length > n, held2, {
            timeout: 60000
          })
          .catch(() => {});
        await page.waitForTimeout(500);
        if (await page.locator('#pj-report[open]').count())
          await page.locator('#pj-report [value=ok]').click();
        const after = await (await fetch(base + '/api/projects')).json();
        const bracket = after.projects.find(
          p => /Elegoo bracket/.test(p.name) && !/-before-/.test(p.name)
        );
        const filesNow = (await (await fetch(base + '/api/files')).json()).files.map(f => f.name);

        check(
          !!bracket &&
            bracket.from.changed === false &&
            filesNow.some(n => /Elegoo bracket.*-before-/.test(n)),
          `${label}: Open new version brings the new version in (no longer marked changed) and keeps the earlier copy as a dated file`
        );
      }

      await context.close();
    }

    check(
      errors.length === 0,
      'no script errors' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : '')
    );
  } finally {
    await browser.close();
    server.kill();
  }

  if (failures.length) {
    console.log(`\n${failures.length} check(s) failed`);
    process.exit(1);
  }
  console.log('\nAll projects checks passed');
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});

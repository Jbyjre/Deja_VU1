// The README's pictures by task ("What you can do"): connect, find, slice,
// many printers, care and colour. From the real app on demo data, in the
// default look (Glass, light) at 1366 by 860, deviceScaleFactor 2. Watch and
// print use readme-printer.jpg and readme-confirm.jpg from capture-readme.js.
//
//     node tools/readme-images/capture-features.js [output-directory]
//
// The Slicer gets the stand-in engine (tools/stand-in-engine.py) so its dock
// shows a ready engine. Its picture is the Prepare page before any slice, so
// no engine output is in it.
const { chromium } = require('playwright');
const { findChromium } = require('../sweep-kit');
const { spawn, execFileSync } = require('child_process');
const fs = require('fs'),
  path = require('path'),
  os = require('os');
const root = path.resolve(__dirname, '../..');
const out = path.resolve(process.argv[2] || path.join(__dirname, 'out/features'));
const port = 8798,
  base = `http://127.0.0.1:${port}`;
const wait = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dejavu-features-'));
  const engine = path.join(tmp, 'engine');

  execFileSync(
    'python3',
    [path.join(root, 'tools', 'stand-in-engine.py'), '--make-engine', engine],
    { stdio: 'ignore' }
  );
  const server = spawn('python3', ['backend/app.py'], {
    cwd: root,
    stdio: 'ignore',
    env: {
      ...process.env,
      PORT: String(port),
      DEJAVU_DATA_DIR: path.join(tmp, 'data'),
      DEJAVU_NO_BROWSER: '1',
      DEJAVU_TESTER: '0',
      DEJAVU_SLICER_PATH: path.join(engine, 'bin', 'snapmaker-orca')
    }
  });
  let browser;
  const errors = [];

  try {
    for (let i = 0; i < 100; i++) {
      if (server.exitCode !== null) throw new Error('Capture server exited');
      try {
        if ((await fetch(base + '/api/health')).ok) break;
      } catch (_) {
        /* not up yet */
      }

      await wait(200);
    }

    browser = await chromium.launch({
      executablePath: findChromium({ chromium }),
      args: ['--no-sandbox', '--enable-unsafe-swiftshader', '--use-angle=swiftshader']
    });
    const ctx = await browser.newContext({
      viewport: { width: 1366, height: 860 },
      deviceScaleFactor: 2
    });

    await ctx.addInitScript(() => {
      localStorage.setItem('dejavu1.setup-seen', '1');
    });
    const page = await ctx.newPage();

    page.setDefaultTimeout(30000);
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/?nointro#/overview');
    await page.waitForFunction(
      () => window.showTab && document.querySelector('label[for="demo-toggle"]')
    );
    await page.evaluate(() => document.querySelector('label[for="demo-toggle"]').click());
    await page
      .waitForFunction(
        () => document.querySelectorAll('#fleet-grid .fleet-card').length >= 3,
        null,
        { timeout: 30000 }
      )
      .catch(() => {});

    await page.evaluate(() => document.fonts.ready);

    // messages come and go, and the pointer starts in the corner that opens
    // the sidebar: keep both out of the pictures
    await page.addStyleTag({ content: '.orb-bubble-wrap,#toasts{visibility:hidden!important}' });
    await page.mouse.move(900, 500);

    const go = async (hash, ms = 2500) => {
      await page.evaluate(h => {
        location.hash = h;
      }, hash);
      await wait(ms);
      await page.mouse.move(900, 500);
      await wait(400);
    };

    const save = async name => {
      await page.screenshot({ path: path.join(out, name), type: 'jpeg', quality: 86 });
      console.log('saved', name);
    };

    // Many printers: All printers with the Add a printer pane docked beside the cards
    await go('#/fleet', 4000);
    await save('readme-printers.jpg');

    // Connect: Settings › Printers & connection, where Find, test and add a
    // printer is lent
    await page.evaluate(() => {
      showTab('modules');
      if (window.Sections) Sections.choose('modules', 'connection');
    });
    await wait(1500);
    await page.evaluate(() => {
      const f = document.getElementById('add-printer-form');
      if (f) f.open = true;
    });
    await wait(1000);
    await page.mouse.move(900, 500);
    await wait(300);
    await save('readme-connect.jpg');

    // Find: Files › Library with the sample files (Projects asks before it
    // reads your slicers' folders)
    await go('#/library', 2000);
    const samples = page.locator('#file-samples');

    if (await samples.count()) {
      await samples.click().catch(() => {});
      await page
        .waitForFunction(
          () => {
            const b = document.getElementById('file-samples');
            return !b || !b.disabled;
          },
          null,
          { timeout: 120000 }
        )
        .catch(() => {});
    }

    await go('#/files', 3000);
    // the five-colour MakerWorld sample is the newest
    const row = page.locator('#projects-card .pj-item').first();

    if (await row.count()) {
      await row.click().catch(() => {});
      await wait(1500);
      await page.mouse.move(900, 500);
    }

    await save('readme-files.jpg');

    // Colour: a five-colour project on four heads in Files › Library, with the
    // ways to keep every colour
    await go('#/library', 1500);
    await page.evaluate(async () => {
      await Workshop.openFile('sample_makerworld_five_colours.3mf');
    });
    await wait(4000);
    await page.evaluate(() => {
      // the coloured model and the heads' colours together: the viewer row at
      // the top of the window
      const h = document.getElementById('file-detail');
      if (!h) return;
      h.scrollIntoView({ block: 'start' });
      let box = h.parentElement;

      while (
        box &&
        !(
          box.scrollHeight > box.clientHeight + 4 &&
          /auto|scroll/.test(getComputedStyle(box).overflowY)
        )
      )
        box = box.parentElement;

      (box || document.scrollingElement).scrollBy(0, 205);
    });

    await wait(1500);
    await page.mouse.move(900, 500);
    await wait(300);
    await save('readme-colour.jpg');

    // Slice: the Slicer's Prepare page with the sample 3DBenchy on the U1's plate
    await go('#/slicer', 3000);
    await page.evaluate(async () => {
      await SL.openFromLibrary('3dbenchy.stl');
    });
    await page.waitForFunction(
      () => SL.state.model && SL.state.model.onPlate().length === 1,
      null,
      { timeout: 20000 }
    );
    await page.evaluate(() => {
      const m = SL.state.model;
      m.selected = new Set([m.objects[0].id]);
      SL.state.view.select([...m.selected]);
      SL.prepare.afterChange('select', []);
    });

    await wait(3000);
    await page.mouse.move(1300, 120);
    await wait(400);
    await save('readme-slicer.jpg');

    // Care: Maintenance with its readouts band and the task list beside the
    // error codes and the logbook
    await go('#/care', 3500);
    await save('readme-care.jpg');
  } finally {
    if (browser) await browser.close();
    server.kill();
    fs.rmSync(tmp, { recursive: true, force: true });
    if (errors.length) console.log('page errors:', errors.slice(0, 5));
  }
})().catch(e => {
  console.error(e);
  process.exit(1);
});

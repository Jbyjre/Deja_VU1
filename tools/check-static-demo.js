// Checks the recorded demo from disk, without an app server.
const { chromium } = require('playwright'),
  fs = require('fs'),
  path = require('path'),
  assert = require('assert');
(async () => {
  const b = await chromium.launch({
    executablePath:
      process.env.DEJAVU_BROWSER ||
      (fs.existsSync('/usr/bin/chromium') ? '/usr/bin/chromium' : undefined),
    args: ['--no-sandbox']
  });
  const root = path.resolve('frontend'),
    origin = 'http://127.0.0.1:8795',
    out = process.argv[2] || '/tmp/dejavu-round3-evidence',
    result = { widths: [], errors: [] };

  fs.mkdirSync(out, { recursive: true });
  try {
    for (const width of [1366, 390]) {
      const context = await b.newContext({
        viewport: { width, height: width === 390 ? 844 : 900 },
        reducedMotion: 'reduce'
      });
      await context.route(origin + '/**', async route => {
        const url = new URL(route.request().url());
        let file = path.resolve(root, '.' + decodeURIComponent(url.pathname));
        if (url.pathname === '/') file = path.join(root, 'index.html');
        if (
          !file.startsWith(root + path.sep) ||
          !fs.existsSync(file) ||
          !fs.statSync(file).isFile()
        )
          return route.fulfill({ status: 404, body: 'Not found' });

        return route.fulfill({ path: file });
      });

      const p = await context.newPage();

      p.on('pageerror', e => result.errors.push(e.message));
      await p.goto(origin + '/?demo');
      await p.mouse.move(width / 2, 400); // on the left edge it would open the sidebar
      await p.waitForFunction(() => typeof tourOn === 'function' && tourOn());
      await p.keyboard.press('Escape');
      await p.evaluate(async () => {
        showTab('files');
        await Workshop.loadFiles();
        await Workshop.openFile('hex_coaster_three_colour.gcode');
      });
      await p.locator('#gv-range').waitFor();
      await p.locator('#sw-header').evaluate(e => e.scrollIntoView({ block: 'start' }));
      if (width === 1366) {
        await p.locator('#gv-markers').check();
        await p.locator('#gv-style').selectOption('tool');
        await p.waitForTimeout(500);
        const max = Number(await p.locator('#gv-range').getAttribute('max'));
        for (let i = 1; i <= 8; i++) {
          await p.locator('#gv-range').fill(String(Math.floor((max * i) / 8)));
          await p.waitForTimeout(550);
          await p.screenshot({ path: out + '/layer-frame-' + String(i).padStart(2, '0') + '.png' });
        }

        await p.screenshot({ path: out + '/static-demo-preview-1366.png' });
      } else await p.screenshot({ path: out + '/static-demo-preview-390.png' });

      await p.evaluate(async () => {
        await Workshop.openFile('sample_makerworld_three_plates.3mf');
      });
      await p.locator('#fd-choose-plate').waitFor();
      assert.equal(await p.locator('#fd-choose-plate option').count(), 3);
      await p.locator('#fd-extract-plate').click();
      assert.match(await p.locator('#fd-plate-status').textContent(), /Not in the online demo/);
      assert.equal(
        await p.evaluate(() => document.documentElement.scrollWidth > innerWidth),
        false
      );
      result.widths.push({
        width,
        recordedDemo: true,
        gcodeLayers: true,
        plateChoices: 3,
        writeRequiresLocalApp: true,
        overflow: false
      });

      const video = p.video();

      await context.close();
      if (video) result.video = await video.path();
    }
  } finally {
    await b.close();
    fs.writeFileSync(out + '/static-demo-results.json', JSON.stringify(result, null, 2));
  }

  assert.deepEqual(result.errors, []);
  console.log(JSON.stringify(result));
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});

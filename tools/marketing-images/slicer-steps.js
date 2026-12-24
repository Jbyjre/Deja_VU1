#!/usr/bin/env node
/* Takes the product page's pictures of a sliced plate from the online demo, each one the whole window: the Preview and Confirm Print
 * (frontend/img/slicer-preview.jpg and slicer-confirm.jpg). The other slicer pictures come from shots.js.
 *
 *   node tools/marketing-images/slicer-steps.js            both
 *   node tools/marketing-images/slicer-steps.js preview    one of them
 *
 * The slice is the demo's own: it slices in the browser, so no engine is needed here. */
const fs = require('fs'),
  http = require('http'),
  path = require('path');
const { chromium } = require('playwright');
const FRONT = path.resolve(__dirname, '../../frontend'),
  only = process.argv.slice(2);
const TYPES = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.jpg': 'image/jpeg'
};
const server = http.createServer((req, res) => {
  const file = path.join(
    FRONT,
    decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/\/$/, '/index.html')
  );
  if (!file.startsWith(FRONT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.writeHead(404).end();
    return;
  }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
const wait = ms => new Promise(done => setTimeout(done, ms));

// What belongs to the demo or floats over every screen, and is not part of the slicer.
const HIDE =
  '#tour-bar, #ai-launch, #tester-dock, #link-orb, .orb-dock, #demo-deck, #demo-guide, .toast, .act-btn, #act-btn { display: none !important }';

const slice = async page => {
  await page.evaluate(() => {
    SL.preview.slicePlate();
  });
  await page.waitForFunction(() => SL.state.slice.state === 'done', null, { timeout: 60000 });
  await wait(2500);
};

const STEPS = {
  preview: async page => {
    await slice(page);
    await page.evaluate(() => {
      const path = SL.path.state;
      path.setLayers(1, Math.round(path.data.layers.length * 0.56));
    });
    await wait(1500);
  },
  confirm: async page => {
    await slice(page);
    await page.evaluate(() => Workshop.selectPrinter('u1-garage', null, true));
    await wait(800);
    await page.getByRole('button', { name: 'Print plate' }).click();
    await page.locator('#confirm-dialog[open]').waitFor();
    await wait(1800);
  }
};

(async () => {
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const base = `http://127.0.0.1:${server.address().port}`,
    names = only.length ? only : Object.keys(STEPS);
  const wrong = names.filter(n => !STEPS[n]);

  if (wrong.length)
    throw new Error(
      `No picture is called ${wrong.join(', ')}. There are ${Object.keys(STEPS).join(', ')}.`
    );
  const browser = await chromium.launch({
    args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--ignore-gpu-blocklist']
  });
  const failed = [];

  await Promise.all(
    names.map(async name => {
      const page = await browser.newPage({
        viewport: { width: 1440, height: 900 },
        deviceScaleFactor: 1600 / 1440
      });
      page.setDefaultTimeout(20000);
      page.on('pageerror', e => failed.push(`${name}: ${e.message}`));
      try {
        await page.goto(`${base}/?demo#/slice`);
        await page.addStyleTag({ content: HIDE });
        await page
          .waitForFunction(
            () =>
              window.SL &&
              SL.state &&
              SL.state.model &&
              SL.state.model.onPlate(SL.state.plate || 0).length,
            null,
            { timeout: 30000 }
          )
          .catch(() => {});

        await page.mouse.move(720, 860);
        await wait(4500);
        await STEPS[name](page);
        await page.mouse.move(720, 890);
        await wait(900);
        await page.screenshot({
          path: path.join(FRONT, 'img', `slicer-${name}.jpg`),
          type: 'jpeg',
          quality: 84
        });
        console.log('saved', `frontend/img/slicer-${name}.jpg`);
      } catch (e) {
        failed.push(`${name}: ${e.message.split('\n')[0]}`);
      }

      await page.close();
    })
  );
  await browser.close();
  server.close();
  if (failed.length) {
    console.error(failed.join('\n'));
    process.exit(1);
  }
})().catch(e => {
  console.error(e);
  process.exit(1);
});

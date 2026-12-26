// Renders the README explainer boards from the HTML in this folder into out/;
// README.md here says how to resize and copy them. Needs Playwright with a
// Chromium. Run from the repository root:
//
//     node tools/readme-images/render.js
const { chromium } = require('playwright');
const { findChromium } = require('../sweep-kit');
const fs = require('fs');
const path = require('path');
const here = __dirname;
const out = path.join(here, 'out');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({
    executablePath: findChromium({ chromium }),
    args: ['--no-sandbox']
  });

  try {
    // Answer loopback requests from disk, because managed browsers can block
    // file://. No server is needed.
    const root = path.resolve(here, '../..'),
      origin = 'http://127.0.0.1:8794';

    async function localPage(viewport, deviceScaleFactor = 1) {
      const context = await browser.newContext({ viewport, deviceScaleFactor });
      await context.route(origin + '/**', async route => {
        const file = path.resolve(
          root,
          '.' + decodeURIComponent(new URL(route.request().url()).pathname)
        );
        if (
          !file.startsWith(root + path.sep) ||
          !fs.existsSync(file) ||
          !fs.statSync(file).isFile()
        )
          return route.abort();

        await route.fulfill({ path: file });
      });

      return context.newPage();
    }

    const page = await localPage({ width: 1200, height: 900 }, 4 / 3);

    await page.goto(origin + '/tools/readme-images/boards.html');
    await page.evaluate(() => document.fonts.ready);
    for (const id of ['b-problem', 'b-confirm', 'b-arch', 'b-features', 'b-numbers']) {
      await page.locator('#' + id).screenshot({ path: path.join(out, id + '.png') });
      await page
        .locator('#' + id)
        .screenshot({ path: path.join(out, id + '.jpg'), type: 'jpeg', quality: 90 });
      console.log('wrote', id + '.png');
    }

    const vision = await page.context().newCDPSession(page);

    for (const type of ['protanopia', 'deuteranopia', 'tritanopia']) {
      await vision.send('Emulation.setEmulatedVisionDeficiency', { type });
      await page
        .locator('#b-features')
        .screenshot({ path: path.join(out, 'palette-' + type + '.png') });
    }

    await vision.send('Emulation.setEmulatedVisionDeficiency', { type: 'none' });
  } finally {
    await browser.close();
  }
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});

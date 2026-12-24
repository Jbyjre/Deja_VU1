// Check the shipped product page and recorded demo using files from this checkout.
// No app server or external website is required.
const { chromium } = require('playwright');
const fs = require('fs'),
  path = require('path'),
  assert = require('assert');
const root = path.resolve(__dirname, '../../frontend');
const out = path.resolve(process.argv[2] || '/tmp/dejavu-marketing-review');
const origin = 'http://127.0.0.1:8797';

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({
    executablePath:
      process.env.DEJAVU_BROWSER ||
      ['/usr/bin/chromium', '/opt/pw-browsers/chromium'].find(f => fs.existsSync(f)),
    args: ['--no-sandbox']
  });
  const results = { widths: [], errors: [], failedAssets: [] };

  try {
    for (const width of [1366, 390]) {
      const ctx = await browser.newContext({
        viewport: { width, height: width === 390 ? 844 : 900 },
        reducedMotion: 'reduce'
      });
      await ctx.route(origin + '/**', async route => {
        const url = new URL(route.request().url());
        const file = path.resolve(
          root,
          '.' + (url.pathname === '/' ? '/index.html' : decodeURIComponent(url.pathname))
        );

        if (
          !file.startsWith(root + path.sep) ||
          !fs.existsSync(file) ||
          !fs.statSync(file).isFile()
        )
          return route.fulfill({ status: 404, body: 'Not found' });

        await route.fulfill({ path: file });
      });

      const p = await ctx.newPage();

      p.on('pageerror', e => results.errors.push(e.message));
      p.on('response', r => {
        if (r.url().includes('/img/') && r.status() !== 200) results.failedAssets.push(r.url());
      });
      await p.goto(origin + '/welcome.html');
      await p.evaluate(async () => {
        await document.fonts.ready;
        for (const img of document.querySelectorAll('img[src]')) {
          img.loading = 'eager';
          await img.decode();
        }
      });

      assert.equal(await p.locator('h1').count(), 1);
      const wide = () => p.evaluate(() => document.documentElement.scrollWidth > innerWidth);

      assert.equal(await wide(), false, 'Product page overflow');
      const anchors = await p
        .locator('a[href^="#"]')
        .evaluateAll(as => as.map(a => a.getAttribute('href')).filter(h => h.length > 1));

      for (const hash of anchors)
        assert.equal(await p.locator(hash).count(), 1, 'Missing section ' + hash);
      for (const img of await p.locator('img[src]').all()) {
        // An empty alternative is right only for a picture inside a control that already says its name, or hidden from screen readers.
        const named = await img.evaluate(
          i =>
            !!i.closest('[aria-hidden="true"]') ||
            (!!i.closest('button, a, label') &&
              i.closest('button, a, label').textContent.trim().length > 0)
        );
        assert(
          named || ((await img.getAttribute('alt')) || '').length > 10,
          'Image needs a useful alternative: ' + (await img.getAttribute('src'))
        );
        assert(await img.evaluate(i => i.naturalWidth > 0), 'Image missing');
      }

      await p.screenshot({ path: path.join(out, 'product-top-' + width + '.png') });

      // Every look of the printer's screen shows its own picture and its own sentence.
      const seen = new Set();

      for (const look of await p.locator('button[data-look]').all()) {
        await look.scrollIntoViewIfNeeded();
        await look.click();
        await p.waitForTimeout(500);
        assert.equal(
          await look.getAttribute('aria-pressed'),
          'true',
          'A look does not stay chosen'
        );
        seen.add(
          await p.evaluate(() => {
            const i = document.querySelector('#looks img'),
              c = document.querySelector('#looks canvas');
            return i.hidden ? c.toDataURL() : i.src;
          })
        );
        assert.equal(await wide(), false, 'A look widens the page');
      }

      assert.equal(
        seen.size,
        await p.locator('button[data-look]').count(),
        'Two looks show the same picture'
      );

      // The screen can be pressed: Pause pauses it, in the page only.
      await p.locator('button[data-look="dashboard"]').click();
      await p.locator('#looks .ds-hits button[aria-label="Pause"]').first().click();
      await p.waitForTimeout(400);
      assert.equal(await p.locator('#looks .ds-said').textContent(), 'Pausing');
      await p.screenshot({ path: path.join(out, 'product-screen-' + width + '.png') });

      // Nothing waits for a scroll: every section shows before the page has moved.
      assert.deepEqual(
        await p.evaluate(() =>
          [...document.querySelectorAll('section')]
            .filter(s => getComputedStyle(s).opacity !== '1')
            .map(s => s.id)
        ),
        [],
        'A section is hidden until you scroll'
      );
      await p.goto(origin + '/index.html?demo&welcome');
      await p.waitForFunction(() => typeof tourOn === 'function' && tourOn());
      await p.locator('[data-dw-run]').click();
      await p.locator('#demo-deck').waitFor();
      assert.equal(
        await p.locator('#demo-deck .dk-say.is-bad').count(),
        0,
        'The demo starts with something wrong'
      );
      assert.equal(await wide(), false, 'Demo overflow');
      await p.screenshot({ path: path.join(out, 'demo-' + width + '.png') });
      results.widths.push({
        width,
        imagesLoaded: true,
        sectionLinks: true,
        screenLooks: true,
        calmDemo: true,
        overflow: false
      });

      await ctx.close();
    }

    assert.deepEqual(results.errors, []);
    assert.deepEqual(results.failedAssets, []);
  } finally {
    await browser.close();
    fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify(results, null, 2) + '\n');
  }

  console.log(JSON.stringify(results));
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});

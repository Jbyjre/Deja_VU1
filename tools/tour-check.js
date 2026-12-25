#!/usr/bin/env node
// Walks the quick tour, every "Show me this screen" and the tours of older
// versions with demo data, on a computer and on a phone: each stop that names
// something has to light it up. Cards that move elsewhere leave a tour
// pointing at nothing.
//
//     node tools/tour-check.js            what failed, and a count
//     node tools/tour-check.js --probe    only says whether a browser is there
'use strict';
const fs = require('fs');
const path = require('path');
const kit = require('./sweep-kit');

const SIZES = {
  computer: { viewport: { width: 1366, height: 768 } },
  phone: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }
};
const failed = [];
let stops = 0;

// The stop that is open: its title, the note that says something is missing,
// and what the spotlight lies on.
const reading = () => {
  const card = document.querySelector('.guide-card');
  if (!card) return null;
  const ring = document.querySelector('.guide-ring');
  const box = card.getBoundingClientRect();
  return {
    title: card.querySelector('.guide-title').textContent,
    missing: !!card.querySelector('.guide-note'),
    lit: ring.hidden ? null : [ring.offsetWidth, ring.offsetHeight],
    fits: box.left >= 0 && box.top >= 0 && box.right <= innerWidth && box.bottom <= innerHeight + 1
  };
};

async function walk(page, name) {
  for (let stop = 1; stop < 40; stop++) {
    await page.waitForTimeout(700);
    const now = await page.evaluate(reading);
    if (!now) return;
    stops++;
    const bad = [];
    if (now.missing) bad.push('points at nothing');
    if (now.lit && (now.lit[0] < 30 || now.lit[1] < 30)) bad.push(`lights up ${now.lit.join('x')}`);
    if (!now.fits) bad.push('its card runs off the window');
    if (bad.length) failed.push(`${name}, stop ${stop} "${now.title}": ${bad.join(', ')}`);
    await page.click('.guide-card [data-act="next"]');
  }
}

async function open(browser, server, size) {
  const context = await browser.newContext({ ...size, reducedMotion: 'reduce' });
  await context.addInitScript(() => localStorage.setItem('dejavu1.lang', 'en'));
  const page = await context.newPage();
  page.on('pageerror', e => failed.push(`script error: ${String(e).slice(0, 200)}`));
  await page.goto(server.base);
  await page.waitForFunction(() => window.Guide);
  await page.waitForTimeout(800);
  await page.evaluate(() => {
    const setup = document.getElementById('setup-dialog');
    if (setup && setup.open) document.getElementById('setup-skip').click();
    const demo = document.getElementById('demo-toggle');
    if (!demo.checked) demo.click();
  });
  await page.waitForTimeout(1500);
  return page;
}

(async () => {
  const playwright = kit.loadPlaywright();
  const exe = playwright && kit.findChromium(playwright);
  if (!exe) {
    console.error('This needs Playwright for Node and a Chromium.');
    process.exit(2);
  }
  if (process.argv.includes('--probe')) process.exit(0);

  const source = fs.readFileSync(path.join(kit.ROOT, 'frontend', 'guide.js'), 'utf8');
  const screens = [
    ...source.slice(source.indexOf('const SCREENS = {')).matchAll(/^ {4}(\w+): \[/gm)
  ].map(m => m[1]);
  const { versions } = JSON.parse(
    fs.readFileSync(path.join(kit.ROOT, 'frontend', 'versions.json'), 'utf8')
  );
  const older = versions
    .flatMap(v => v.highlights.map(h => ({ ...h, title: `${v.version}: ${h.title}` })))
    .filter(h => h.target && h.target !== '#version-history');

  const server = await kit.startServer();
  const browser = await playwright.chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
  try {
    for (const [size, options] of Object.entries(SIZES)) {
      const page = await open(browser, server, options);
      await page.evaluate(() => Guide.everything());
      await walk(page, `${size}, quick tour`);
      for (const screen of screens) {
        await page.evaluate(name => Guide.screen(name), screen);
        await walk(page, `${size}, ${screen}`);
      }
      if (size === 'computer') {
        for (let at = 0; at < older.length; at += 30) {
          await page.evaluate(list => Guide.start(list), older.slice(at, at + 30));
          await walk(page, 'older versions');
        }
      }
      await page.context().close();
    }
  } catch (e) {
    failed.push(`The check stopped: ${String(e.stack || e).slice(0, 500)}`);
  } finally {
    await browser.close();
    server.child.kill();
    fs.rmSync(server.data, { recursive: true, force: true });
  }

  failed.forEach(line => console.log('FAIL ' + line));
  console.log(failed.length ? `FAILED: ${failed.length}` : `PASSED: ${stops} stops`);
  process.exit(failed.length || !stops ? 1 : 0);
})();

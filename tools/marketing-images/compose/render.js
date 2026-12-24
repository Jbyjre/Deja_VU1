#!/usr/bin/env node
// Draws the marketing pictures from photos.js.
//
//   node tools/marketing-images/compose/render.js                  every picture
//   node tools/marketing-images/compose/render.js --only hero,twin one or more (by name)
//   node tools/marketing-images/compose/render.js --list           names and sizes
//
// A picture is HTML on a canvas of a known size, drawn by Chromium and written to out/img/<name>.png (and a copy at a
// second scale when the picture asks for one). Before it draws, the words are checked: no curly quotes or long dashes,
// none of the stock marketing words, and nothing that says demo, simulated or practice. A picture that fails is not written.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const kit = require('./kit.js');
const photos = require('./photos.js');
const scenes = photos;

const arg = name => {
  const i = process.argv.indexOf('--' + name);
  return i < 0
    ? null
    : process.argv[i + 1] && !process.argv[i + 1].startsWith('--')
      ? process.argv[i + 1]
      : true;
};

if (arg('list')) {
  for (const s of scenes)
    console.log(s.name.padEnd(22), s.w + 'x' + s.h, s.theme || 'ink', (s.scales || [1]).join(','));
  process.exit(0);
}

const only = arg('only') && arg('only') !== true ? String(arg('only')).split(',') : null;
const wanted = scenes.filter(s => !only || only.includes(s.name));

if (only) {
  const unknown = only.filter(n => !scenes.some(s => s.name === n));
  if (unknown.length) {
    console.error(
      'No picture called ' + unknown.join(', ') + '. Names: ' + scenes.map(s => s.name).join(', ')
    );
    process.exit(1);
  }
}

// Advertising words, and the labels that must not appear on a picture.
const BANNED = [
  /\u2014/,
  /\u2013/,
  /[\u2018\u2019\u201c\u201d]/,
  /\b(seamless(ly)?|robust|powerful|leverag\w*|elevat\w*|unleash\w*|supercharg\w*|revolution\w*|game[- ]chang\w*|cutting[- ]edge|next[- ]level|effortless(ly)?|streamlin\w*|empower\w*|ecosystem|journey|unlock\w*|crafted|meticulous\w*|vibrant|comprehensive|holistic|synerg\w*|best[- ]in[- ]class|world[- ]class|innovative|state[- ]of[- ]the[- ]art|all[- ]in[- ]one|ai[- ]powered|powered by ai|lightning|blazing)\b/i,
  /\b(not just|more than just|not only|isn't just)\b/i,
  /\b(demo|demos|simulat\w*|practice printer\w*|pretend\w*|mock)\b/i
];

const outDir = path.join(kit.out, 'img');

fs.mkdirSync(outDir, { recursive: true });
fs.mkdirSync(path.join(kit.out, 'html'), { recursive: true });

(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.DEJAVU_BROWSER ||
      ['/opt/pw-browsers/chromium', '/usr/bin/chromium'].find(p => fs.existsSync(p)),
    args: ['--no-sandbox']
  });
  let failed = 0;

  try {
    for (const s of wanted) {
      const html = kit.doc(
        { w: s.w, h: s.h, theme: s.theme || 'ink', layers: s.layers !== false },
        s.body()
      );
      const file = path.join(kit.out, 'html', s.name + '.html');

      fs.writeFileSync(file, html);
      const scales = s.scales || [1];

      for (const scale of scales) {
        const ctx = await browser.newContext({
          viewport: { width: s.w, height: s.h },
          deviceScaleFactor: scale
        });
        const page = await ctx.newPage();
        const problems = [];

        page.on('pageerror', e => problems.push('page error: ' + e.message));
        page.on('requestfailed', r =>
          problems.push('did not load: ' + r.url().split('/').slice(-2).join('/'))
        );
        await page.goto('file://' + file);
        await page.evaluate(async () => {
          await document.fonts.ready;
          await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
        });
        const words = await page.evaluate(() => document.body.innerText);

        for (const re of BANNED) {
          const m = words.match(re);
          if (m) problems.push('banned wording: "' + m[0] + '"');
        }

        // Text must stay on the canvas, off its edges, and no two pieces of text may sit on top of each other.
        const layout = await page.evaluate(() => {
          const c = document.querySelector('.canvas').getBoundingClientRect();
          const els = [
            ...document.querySelectorAll(
              '.h1,.h2,.sub,.mono,.call,.chip,.big,.legend,.note,.brand,.steps,.cap,.pane,.pen'
            )
          ].filter(e => e.getBoundingClientRect().width > 0);
          const name = e => (e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 34);

          const ink = e => {
            const r = document.createRange();
            r.selectNodeContents(e);
            return r.getBoundingClientRect();
          };

          const spill = els
            .filter(e => {
              const r = e.getBoundingClientRect();
              return (
                r.left < c.left - 1 ||
                r.right > c.right + 1 ||
                r.top < c.top - 1 ||
                r.bottom > c.bottom + 1
              );
            })
            .map(name);
          const edge = els
            .filter(e => {
              const r = ink(e);
              return (
                r.width > 0 &&
                (r.left < c.left + 36 ||
                  r.right > c.right - 36 ||
                  r.top < c.top + 24 ||
                  r.bottom > c.bottom - 24)
              );
            })
            .map(name);
          const over = [];

          for (let i = 0; i < els.length; i++) {
            for (let j = i + 1; j < els.length; j++) {
              if (els[i].contains(els[j]) || els[j].contains(els[i])) continue;
              if (els[i].classList.contains('big') || els[j].classList.contains('big')) continue; // tall numerals: ink is smaller than the box
              const a = ink(els[i]);
              const b = ink(els[j]);
              const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
              const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
              if (w > 4 && h > 9) over.push(name(els[i]) + ' / ' + name(els[j]));
            }
          }

          return { spill, edge, over };
        });

        if (layout.spill.length)
          problems.push('text outside the picture: ' + layout.spill.join(' | '));
        if (layout.edge.length)
          problems.push('text too close to the edge: ' + layout.edge.join(' | '));
        if (layout.over.length) problems.push('text on top of text: ' + layout.over.join(' | '));
        if (problems.length) {
          failed++;
          console.error('FAILED ' + s.name + ' (x' + scale + '):\n  ' + problems.join('\n  '));

          // --draft writes it all the same, to out/draft/, so the problem can be seen.
          if (arg('draft') && scale === 1) {
            fs.mkdirSync(path.join(kit.out, 'draft'), { recursive: true });
            await page.screenshot({
              path: path.join(kit.out, 'draft', s.name + '.png'),
              type: 'png'
            });
          }

          await ctx.close();
          continue;
        }

        const target = path.join(outDir, s.name + (scale === 1 ? '' : '@' + scale + 'x') + '.png');

        await page.screenshot({ path: target, type: 'png' });
        console.log('drew', path.basename(target), s.w * scale + 'x' + s.h * scale);
        await ctx.close();
      }
    }
  } finally {
    await browser.close();
  }

  if (failed) process.exit(1);
})().catch(e => {
  console.error(e);
  process.exit(1);
});

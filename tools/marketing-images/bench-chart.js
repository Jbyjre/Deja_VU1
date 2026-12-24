#!/usr/bin/env node
/* Takes the bench chart (frontend/benchmark/chart.js) as pictures: the README's, light and dark, and the benchmark page's link card.

   node tools/marketing-images/bench-chart.js

   Every figure comes from frontend/benchmark/data.js, which tools/bench-score.py writes from the bench file. */
const fs = require('fs'),
  path = require('path'),
  { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../..'),
  at = p => path.join(ROOT, p),
  read = p => fs.readFileSync(at(p), 'utf8');

const font = f =>
  `url(data:font/woff2;base64,${fs.readFileSync(at('frontend/fonts/' + f)).toString('base64')}) format("woff2")`;

global.window = {};
eval(read('frontend/benchmark/data.js'));
const B = window.BENCHMARK,
  day = new Date(B.date + 'T12:00').toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });

const LIGHT =
  '--card:#fff;--ink:#15181d;--ink-2:#565e6a;--rule:#dfe3e9;--grid:#eef1f4;--now:#0b56c4';
const DARK =
  '--card:#0d1117;--ink:#f0f3f6;--ink-2:#a3adb9;--rule:#2b323c;--grid:#1c222b;--now:#4d93f5';

const page = o => `<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: Inst; src: ${font('InstrumentSans-var.woff2')}; font-weight: 400 700; font-stretch: 75% 100%; }
:root { ${o.dark ? DARK : LIGHT}; --sans: Inst; }
* { box-sizing: border-box; } body { margin: 0; background: var(--card); }
main { width: ${o.w}px; padding: ${o.pad}; zoom: ${o.zoom || 1}; }
h1 { margin: 0 0 4px; font: 650 21px/1.3 Inst; color: var(--ink); } .about { margin: 0 0 22px; font: 450 15.5px/1.45 Inst; color: var(--ink-2); }
.foot { margin: 20px 0 0; font: 450 14px/1.45 Inst; color: var(--ink-2); }
.bc-told { display: none; }
${read('frontend/benchmark/chart.css')}</style><main><h1>${o.title}</h1><p class="about">${o.about}</p><div id="c"></div>${o.foot ? `<p class="foot">${o.foot}</p>` : ''}</main>
<script>${read('frontend/benchmark/data.js')}\n${read('frontend/benchmark/chart.js')}\nwindow.drawBenchChart(document.getElementById('c'), window.BENCHMARK, { spools: ${o.spools} });</script>`;

const title = 'Colour checker bench test';
const about = `${B.counts.spools} spools and ${B.counts.readings} readings on one AS7341 sensor, ${day}.`;
const readme = { w: 860, pad: '22px 24px 24px', spools: true, title, about };
const JOBS = [
  ['docs/img/marketing/benchmark.png', readme],
  ['docs/img/marketing/benchmark-dark.png', { ...readme, dark: true }],
  [
    'frontend/img/benchmark-card.png',
    {
      w: 1040,
      zoom: 1600 / 1040,
      h: 900,
      pad: '24px 40px 0',
      spools: false,
      title,
      about,
      scale: 1
    }
  ]
];

(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  for (const [out, o] of JOBS) {
    const wide = Math.round(o.w * (o.zoom || 1)),
      p = await b.newPage({
        viewport: { width: wide, height: o.h || 600 },
        deviceScaleFactor: o.scale || 2
      });
    p.on('pageerror', e => {
      throw e;
    });
    await p.setContent(page(o));
    await p.evaluate(() => document.fonts.ready);
    if (!(await p.$('.bc-table'))) throw new Error(`${out}: the chart did not draw`);
    const tall = await p.evaluate(() =>
      Math.ceil(document.querySelector('main').getBoundingClientRect().height)
    );
    if (o.h && tall > o.h) throw new Error(`${out}: ${tall - o.h} px too tall`);
    await p.screenshot({
      path: at(out),
      clip: { x: 0, y: 0, width: wide, height: o.h || tall },
      fullPage: !o.h
    });
    console.log(out, wide, o.h || tall);
  }

  await b.close();
})();

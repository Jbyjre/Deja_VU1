#!/usr/bin/env node
/* Draws the colour checker's results grid as pictures, from the figures the benchmark page uses.

   node tools/marketing-images/bench-grid.js              the README picture and the link card
   node tools/marketing-images/bench-grid.js --film DIR   the same grid for the film: 3840 by 2160, whole and in steps

   Every figure comes from frontend/benchmark/data.js, which tools/bench-score.py writes from the bench file. */
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '../..'), at = p => path.join(ROOT, p);
const film = process.argv.includes('--film') ? process.argv[process.argv.indexOf('--film') + 1] : null;
if (process.argv.includes('--film') && !film) { console.error('--film needs a folder'); process.exit(1); }

global.window = {};
eval(fs.readFileSync(at('frontend/benchmark/data.js'), 'utf8'));
eval(fs.readFileSync(at('frontend/benchmark/grid.js'), 'utf8'));
const B = window.BENCHMARK, GRID = window.benchGrid(B);
const font = f => `url(data:font/woff2;base64,${fs.readFileSync(at('frontend/fonts/' + f)).toString('base64')}) format("woff2")`;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const spools = B.order.map(id => B.spools.find(s => s.id === id).hex);

const CSS = `
@font-face { font-family: Bric; src: ${font('BricolageGrotesque-var.woff2')}; font-weight: 200 800; font-stretch: 75% 100%; }
@font-face { font-family: Inst; src: ${font('InstrumentSans-var.woff2')}; font-weight: 400 700; font-stretch: 75% 100%; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: var(--w); height: var(--h); overflow: hidden; }
body { font-family: Inst; color: #14171b; background: linear-gradient(160deg, #f4f7fb, #e6ecf5); -webkit-font-smoothing: antialiased; }
body.clear { background: none; }
.wrap { position: absolute; inset: var(--pad); display: flex; flex-direction: column; }
h1 { font: 750 var(--h1)/1 Bric; letter-spacing: -.035em; }
.sub { font-size: var(--sub); color: #4a525e; margin-top: .45em; }
.shelf { position: absolute; right: 0; top: .1em; display: flex; }
.shelf i { width: 15px; height: 52px; box-shadow: inset 0 0 0 1px rgba(20,23,27,.12); }
.shelf i:first-child { border-radius: 8px 0 0 8px; } .shelf i:last-child { border-radius: 0 8px 8px 0; }
.card { position: relative; flex: 1; margin-top: var(--gap); background: #fff; border-radius: 26px; box-shadow: 0 0 0 1px rgba(20,40,80,.09), 0 24px 60px -30px rgba(20,40,80,.35); display: grid; grid-template-rows: auto; padding: 0 0 10px; }
.row { display: grid; grid-template-columns: 1fr var(--now) var(--col) var(--col); align-items: center; padding: 0 34px; }
.row + .row { border-top: 1px solid #e6eaf0; }
.head { font-size: var(--small); color: #4a525e; text-align: center; padding-block: 16px 14px; }
.head b { display: block; color: #14171b; font: 700 var(--name)/1.15 Bric; letter-spacing: -.015em; }
.head .n b, .head .n { color: #fff; }
.grp { display: block; font: 700 var(--small)/1 Inst; color: #0b56c4; padding-top: 15px; padding-bottom: 0; }
.grp + .row { border-top: 0; }
.name { font-size: var(--name); font-weight: 650; line-height: 1.15; letter-spacing: -.01em; }
.name small { display: block; font-size: var(--small); font-weight: 450; color: #5a6270; margin-top: 4px; letter-spacing: 0; }
.v { text-align: center; font-size: var(--val); color: #59616d; }
.n { position: relative; z-index: 1; }
.v.n { font: 750 var(--big)/1 Bric; letter-spacing: -.03em; color: #14171b; display: grid; grid-template-columns: 1fr auto auto 1fr; align-items: center; gap: 12px; align-self: stretch; }
.v.n b { grid-column: 2; font-weight: inherit; }
.tag { grid-column: 3; font: 700 var(--tag)/1 Inst; letter-spacing: 0; padding: .36em .55em; border-radius: 99px; background: #0b56c4; color: #fff; }
.tag.fix { background: #14733f; }
.tag.flat { background: #e4e9f0; color: #4a525e; }
.lit { position: absolute; z-index: 0; border-radius: 20px; background: #e4effe; box-shadow: 0 0 0 4px #0b56c4, 0 20px 44px -18px rgba(11,86,196,.6); }
.lit i { position: absolute; inset: 0 0 auto; background: #0b56c4; border-radius: 16px 16px 0 0; }
.foot { margin-top: 18px; font-size: var(--small); color: #4a525e; display: flex; justify-content: space-between; gap: 40px; }
.hide-now .lit, .hide-now .n { visibility: hidden; }
`;
const tag = r => `<span class="tag${r.tag === 'fixed' ? ' fix' : r.better ? '' : ' flat'}">${r.tag === 'fixed' ? 'Fixed' : esc(r.tag)}</span>`;
function page(o) {
  const groups = GRID.map(g => ({ ...g, rows: g.rows.filter(r => !o.only || o.only.includes(r.id)) })).filter(g => g.rows.length);
  const rows = groups.map(g => (o.groups === false ? '' : `<div class="row grp">${esc(g.title)}</div>`) + g.rows.map(r => {
    const name = o.names && o.names[r.id] ? o.names[r.id] : [r.name, r.about];
    return `<div class="row"><div class="name">${esc(name[0])}<small>${esc(name[1])}</small></div><div class="v n"><b>${r.now}</b>${tag(r)}</div><div class="v">${r.before}</div><div class="v">${r.guess || '<span style="opacity:.45">–</span>'}</div></div>`;
  }).join('')).join('');
  const vars = Object.entries(o.size).map(([k, v]) => `--${k}:${typeof v === 'number' ? v + 'px' : v}`).join(';');
  return `<!doctype html><meta charset="utf-8"><style>${CSS}</style><body class="${o.cls || ''}" style="${vars}"><div class="wrap">
  <header style="position:relative"><h1>${esc(o.title)}</h1><p class="sub">${esc(o.sub)}</p>${o.shelf === false ? '' : `<div class="shelf">${spools.map(c => `<i style="background:${c}"></i>`).join('')}</div>`}</header>
  <div class="card"><div class="lit"><i></i></div><div class="row head"><span></span><span class="n"><b>Now</b>Deja Vu1 0.23.5</span><span><b>Before the test</b>Deja Vu1 0.23.4</span><span><b>Guessing</b>no sensor</span></div>${rows}</div>
  ${o.foot ? `<p class="foot"><span>${esc(o.foot[0])}</span><span>${esc(o.foot[1])}</span></p>` : ''}</div>
  <script>const c = document.querySelector('.card'), l = document.querySelector('.lit'), R = c.getBoundingClientRect(), h = c.querySelector('.head .n').getBoundingClientRect(), H = c.querySelector('.head').getBoundingClientRect();
  Object.assign(l.style, { left: h.left - R.left + 'px', width: h.width + 'px', top: '-12px', bottom: '-12px' }); l.firstChild.style.height = H.height + 12 + 'px';</script>`;
}
const FOOT = ['Measured on a bench with a real sensor, 22 December 2026. Main tests use the 15 solid spools with a published colour.', 'Every reading: deja-vu1.pages.dev/benchmark'];
const SUB = `${B.counts.spools} real spools, ${B.counts.readings} readings. How often the U1’s colour checker gets it right.`;
const BIG = { w: 1280, h: 940, pad: '46px 44px 34px', gap: 38, h1: 60, sub: 25, now: 306, col: 214, name: 26, small: 19, val: 27, big: 42, tag: 20 };
const README = { four: ['Names the right spool', 'Four loaded, 1,365 different loads'], all: ['Gets all four heads right at once', 'One mistake fails the whole load'], label: ['All four, labelled colours', 'The label says red, and it is red'], hard: ['Names it on the hard shelf', 'See-through and marble spools too'], false: ['False alarms', 'Right spool, flagged anyway'], caught: ['Wrong spools caught', 'Of every wrong pairing tried'] };
const FILM = { w: 1920, h: 1080, pad: '70px 110px', gap: 44, h1: 84, sub: 34, now: 430, col: 330, name: 40, small: 25, val: 42, big: 66, tag: 30 };
const NAMES = { four: ['Names the right spool', 'Four loaded, 1,365 different loads'], all: ['All four heads right at once', 'One mistake fails the whole load'], false: ['False alarms', 'Right spool, flagged anyway'], label: ['All four, labelled colours', 'The label says red, and it is red'] };
const short = { title: 'Tested on 22 real spools', sub: '244 readings, all published', only: ['four', 'all', 'label', 'false'], groups: false, names: NAMES, size: FILM, shelf: true };
const JOBS = film ? [
  ['bench-grid-short', short], ['bench-grid-short-clear', { ...short, cls: 'clear' }],
  ['bench-grid-short-step1', { ...short, cls: 'hide-now' }], ['bench-grid-short-step1-clear', { ...short, cls: 'clear hide-now' }],
  ['bench-grid-full', { title: 'Colour checker results', sub: SUB, foot: FOOT, size: { ...FILM, pad: '38px 90px 30px', gap: 28, h1: 58, sub: 24, name: 24, small: 17, val: 27, big: 36, tag: 18, now: 330, col: 260 } }]
] : [
  ['docs/img/marketing/benchmark.jpg', { title: 'Colour checker results', sub: `${B.counts.spools} real spools, ${B.counts.readings} readings, every one published`, only: Object.keys(README), names: README, groups: false, foot: ['Bench test with a real sensor, 22 December 2026', 'deja-vu1.pages.dev/benchmark'], size: BIG }],
  ['frontend/img/benchmark-card.png', { ...short, title: 'Colour checker, tested on 22 spools', size: { ...FILM, w: 1600, h: 900, pad: '58px 80px', gap: 40, h1: 66, sub: 28, now: 380, col: 280, name: 33, small: 22, val: 35, big: 56, tag: 25 } }]
];
(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  await Promise.all(JOBS.map(async ([out, o]) => {
    const p = await b.newPage({ viewport: { width: o.size.w, height: o.size.h }, deviceScaleFactor: film ? 2 : out.endsWith('.png') ? 1 : 2 });
    await p.setContent(page(o)); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(150);
    const over = await p.evaluate(() => { const c = document.querySelector('.card').getBoundingClientRect(), l = [...document.querySelectorAll('.row')].pop().getBoundingClientRect(), w = document.querySelector('.wrap').getBoundingClientRect(); return [l.bottom - c.bottom, Math.max(...[...document.querySelectorAll('.wrap *')].map(e => e.getBoundingClientRect().bottom)) - innerHeight].map(Math.round); });
    if (over.some(v => v > 0)) console.log('OVERFLOW', out, over);
    const file = film ? path.join(film, out + '.png') : at(out); fs.mkdirSync(path.dirname(file), { recursive: true });
    await p.screenshot({ path: file, type: file.endsWith('.jpg') ? 'jpeg' : 'png', ...(file.endsWith('.jpg') ? { quality: 90 } : {}), omitBackground: /clear/.test(o.cls || '') });
    console.log(path.relative(process.cwd(), file));
  }));
  if (film) fs.writeFileSync(path.join(film, 'bench-grid.json'), JSON.stringify(GRID, null, 1) + '\n');
  await b.close();
})();

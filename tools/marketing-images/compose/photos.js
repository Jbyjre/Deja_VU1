'use strict';
// The pictures the README, the product page's link cards and the posts use. One real photo or one real screen fills each picture, a
// short line sits where the photo is empty, and a paint pen points at things: the way a maker marks up a photo for a friend.
// Figures come from docs/colour-checker-benchmark.md. Coordinates are CSS pixels on the canvas. render.js checks the words.
const path = require('path');
const K = require('./kit.js');

const YELLOW = '#ffe04a';
const BLUE = '#1a4fd0';
const src = name => 'file://' + path.join(__dirname, '..', 'src', name);
const site = name => 'file://' + path.join(K.root, 'frontend', 'img', name);

const CSS = `<style>
@font-face { font-family: "Pen"; src: url("file://${path.join(K.root, 'frontend', 'fonts', 'CoveredByYourGrace-400.woff2')}") format("woff2"); }
.canvas { background: #14171b; color: #fff; }
.pic { position: absolute; display: block; max-width: none; object-fit: cover; }
.pen { position: absolute; font: 48px/.98 "Pen"; white-space: nowrap; }
.h1 { letter-spacing: -.024em; line-height: .94; font-stretch: 82%; }
.sub { color: inherit; opacity: .84; }
.marks { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.marks path { fill: none; stroke-width: 7; stroke-linecap: round; stroke-linejoin: round; filter: url(#hand); }
.bar { position: absolute; border-radius: 0 6px 6px 0; }
</style>`;

const pic = (url, x, y, w, h, focus = '50% 50%') => `<img class="pic" src="${url}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;object-position:${focus}">`;
// A cut of a picture whose own size is given: `cut` is [left, top, width] in the picture's own pixels.
const cut = (url, [bw, bh], [cx, cy, cw], x, y, w, h) => {
  const k = w / cw;
  return `<div style="position:absolute;overflow:hidden;left:${x}px;top:${y}px;width:${w}px;height:${h}px"><img src="${url}" style="position:absolute;max-width:none;width:${bw * k}px;height:${bh * k}px;left:${-cx * k}px;top:${-cy * k}px"></div>`;
};
const shot = (name, box, x, y, w, h) => cut(K.shotUrl(name), [2880, 1800], box, x, y, w, h);
const pen = (text, x, y, { size = 48, turn = -2, color = YELLOW } = {}) => `<div class="pen" style="left:${x}px;top:${y}px;font-size:${size}px;color:${color};transform:rotate(${turn}deg);transform-origin:0 50%">${text}</div>`;
// A ring drawn in one go: it overshoots where it started, as a hand does.
const ring = (cx, cy, rx, ry, color = YELLOW) =>
  `<path stroke="${color}" d="M${cx + rx * 0.22} ${cy - ry * 0.99}C${cx - rx * 0.5} ${cy - ry * 1.12} ${cx - rx * 1.06} ${cy - ry * 0.55} ${cx - rx} ${cy + ry * 0.06}` +
  `C${cx - rx * 0.95} ${cy + ry * 0.66} ${cx - rx * 0.4} ${cy + ry * 1.03} ${cx + rx * 0.1} ${cy + ry}C${cx + rx * 0.7} ${cy + ry * 0.95} ${cx + rx * 1.04} ${cy + ry * 0.5} ${cx + rx} ${cy - ry * 0.08}` +
  `C${cx + rx * 0.95} ${cy - ry * 0.66} ${cx + rx * 0.45} ${cy - ry * 1.02} ${cx - rx * 0.14} ${cy - ry * 0.9}"/>`;
// An arrow from one point to another; `bend` pushes its middle sideways.
const arrow = (x1, y1, x2, y2, bend = 40, color = YELLOW) => {
  const dx = x2 - x1, dy = y2 - y1, l = Math.hypot(dx, dy);
  const mx = (x1 + x2) / 2 - (dy / l) * bend, my = (y1 + y2) / 2 + (dx / l) * bend;
  const a = Math.atan2(y2 - my, x2 - mx);
  const head = t => `${(x2 - 27 * Math.cos(a + t)).toFixed(1)} ${(y2 - 27 * Math.sin(a + t)).toFixed(1)}`;
  return `<path stroke="${color}" d="M${x1} ${y1}Q${mx.toFixed(1)} ${my.toFixed(1)} ${x2} ${y2}M${head(0.55)}L${x2} ${y2}L${head(-0.5)}"/>`;
};
const marks = (...m) => `<svg class="marks"><filter id="hand"><feTurbulence type="fractalNoise" baseFrequency=".018" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="5"/></filter>${m.join('')}</svg>`;
const block = (x, y, w, h, color) => `<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:${color}"></div>`;
const cap = (text, x, y, w, size = 24, color) => K.sub(text, { x, y, w, size, color });

const LINE = 'Give your U1 an AI, a new screen and an eye for colour.';
// How often the checker names the right spool: 15 solid spools with a published colour, 22 December 2026.
const ROWS = [
  ['Two spools loaded', 50, 95.7, 99.0],
  ['Three', 33.3, 93.0, 98.1],
  ['Four', 25, 91.3, 97.1]
];

const link = (w, h) => () => {
  const split = Math.round(w * 0.535);
  return CSS + pic(K.photoUrl('checker-on-printer'), split, 0, w - split, h, '50% 40%') +
    K.h1(LINE, { x: 56, y: 56, w: split - 90, size: Math.round(h * 0.133) }) +
    K.h2('Deja Vu1', { x: 56, y: h - 118, w: 400, size: 44 }) +
    cap('Free app for the Snapmaker U1, slicer included', 56, h - 66, split - 80, 24);
};

const W = 1600, H = 900, big = { w: W, h: H, theme: 'ink', layers: false, scales: [1, 1.2] };
module.exports = [
  { name: 'social-preview', w: 1280, h: 640, theme: 'ink', layers: false, body: link(1280, 640) },
  { name: 'social-card', w: 1200, h: 630, theme: 'ink', layers: false, body: link(1200, 630) },
  {
    ...big, name: 'hero',
    body: () => CSS + pic(K.photoUrl('printer'), 0, 0, W, H) +
      marks(ring(1384, 330, 142, 112, BLUE), arrow(1168, 316, 1230, 322, -8, BLUE), ring(600, 88, 176, 76), ring(268, 594, 92, 92, BLUE), arrow(1290, 716, 1246, 800, -22)) +
      pen('new screen', 912, 292, { color: BLUE, size: 58 }) + pen('all four heads', 118, 62, { size: 58 }) +
      pen('checks the spool\'s colour', 384, 560, { color: BLUE, size: 58, turn: -3 }) + pen('your AI<br>watches from<br>in here', 1130, 594, { size: 52, turn: -2 }) +
      K.h1('Deja Vu1', { x: 690, y: 684, w: 640, size: 132 }) + cap('A free app for the Snapmaker U1.', 696, 822, 600, 34)
  },
  {
    ...big, name: 'colour-checker',
    body: () => CSS + pic(K.photoUrl('checker-on-printer'), 0, 0, 780, H, '50% 40%') +
      marks(arrow(650, 704, 548, 626, 24, BLUE)) + pen('reads the<br>plastic as<br>it goes in', 572, 712, { size: 48, turn: -3, color: BLUE }) +
      K.h1('Load four spools. It names the right one 97 times in 100.', { x: 840, y: 66, w: 700, size: 100 }) +
      [['Guessing', 25, '#6b747e'], ['Before', 91.3, '#6b747e'], ['Now', 97.1, YELLOW]].map(([n, v, c], i) =>
        cap(n, 840, 488 + i * 84, 160, 30) + `<div class="bar" style="left:984px;top:${480 + i * 84}px;width:${v * 4.4}px;height:54px;background:${c}"></div>` +
        `<div class="cap" style="position:absolute;left:${984 + v * 4.4 + 14}px;top:${488 + i * 84}px;font:700 32px/1.2 Instrument;color:#fff">${v}%</div>`).join('') +
      cap('244 readings of 22 real spools on 22 December 2026. The sums use the 15 solid ones with a published colour, in all 1,365 sets of four.', 840, 768, 690, 25)
  },
  {
    ...big, name: 'benchmark',
    body: () => CSS + block(0, 0, W, H, '#fbfbfa') + pic(src('spools.jpg'), 1090, 0, 510, H, '58% 50%') +
      K.h1('Which spool is that?', { x: 64, y: 56, w: 980, size: 104, color: '#14171b' }) +
      cap('How often Deja Vu1\'s colour checker names the right one.', 68, 168, 980, 32, '#14171b') +
      ROWS.map(([n, guess, before, now], i) => {
        const y = 246 + i * 172;
        return cap(n, 68, y, 400, 29, '#14171b') + [[guess, '#c3c7cb', 'guessing'], [before, '#8d959d', 'before'], [now, BLUE, 'now']].map(([v, c, word], k) =>
          `<div class="bar" style="left:68px;top:${y + 42 + k * 38}px;width:${v * 7.7}px;height:34px;background:${c}"></div>` +
          `<div class="cap" style="position:absolute;left:${68 + v * 7.7 + 12}px;top:${y + 42 + k * 38}px;font:${k === 2 ? 700 : 500} 25px/34px Instrument;color:#14171b">${v.toFixed(1).replace('.0', '')}% <span style="color:#474d55;font-weight:500">${word}</span></div>`).join('');
      }).join('') +
      cap('Measured 22 December 2026 on a real bench: 22 spools, five makers, 244 readings. Scored on the 15 solid spools with a published colour, every set of two, three and four. Data and method: docs/colour-checker-benchmark.md', 68, 782, 960, 23, '#474d55')
  },
  {
    ...big, name: 'print-watch',
    body: () => CSS + pic(K.photoUrl('strand'), 0, 0, W, H) + block(0, 0, W, H, 'linear-gradient(90deg, rgba(8,9,11,.82) 0 24%, rgba(8,9,11,0) 46%)') +
      `<div style="position:absolute;left:1160px;top:330px;width:380px;height:380px;border-radius:50%;border:7px solid ${YELLOW};background:url(${K.photoUrl('strand')}) ${190 - 832 * 3.1}px ${190 - 552 * 3.1}px/${W * 3.1}px auto"></div>` +
      marks(ring(830, 560, 66, 92), arrow(906, 540, 1144, 516, -40)) + pen('one loose hair of plastic', 1050, 744, { size: 58, turn: -2 }) +
      K.h1('Your AI checks the print while you\'re at work.', { x: 60, y: 384, w: 560, size: 100 })
  },
  {
    ...big, name: 'ai-design',
    body: () => CSS + block(0, 0, W, H, '#fbfbfa') + `<img src="${src('stand.png')}" style="position:absolute;left:836px;top:176px;height:690px">` +
      marks(arrow(800, 812, 960, 772, 24, BLUE), arrow(1540, 380, 1540, 190, 0, BLUE)) +
      K.h1('Design a phone stand for me, with a slot for the charging cable.', { x: 64, y: 70, w: 770, size: 98, color: '#14171b' }) +
      cap('Say it to your AI. It builds the part, measures it and tells you if it will print.', 68, 480, 640, 34, '#474d55') +
      pen('there\'s the slot', 392, 776, { color: BLUE, size: 64 }) + pen('5 mm taller?<br>just ask', 1240, 58, { color: BLUE, size: 58, turn: -3 })
  },
  {
    ...big, name: 'ai-code',
    body: () => CSS + shot('mine-light', [1000, 40, 1880], 640, 0, 960, H) +
      marks(arrow(1392, 456, 1400, 556, 12, BLUE)) + pen('it built this', 1240, 384, { color: BLUE, size: 66 }) +
      block(0, 0, 640, H, '#14171b') + K.h1('Add a card with my four heads. Make it all orange.', { x: 60, y: 66, w: 540, size: 98 }) +
      cap('Tell Claude Code, Codex or your own AI how the app should look and work. Updates leave your changes alone.', 62, 646, 500, 32)
  },
  {
    ...big, name: 'printer-screen',
    body: () => CSS + pic(K.photoUrl('screen'), 0, 0, 1144, H, '40% 82%') +
      [['dashboard', 0], ['my-sunset', 1], ['twin', 2]].map(([n, i]) => pic(site(`looks/${n}.webp`), 1150, i * 302, 450, 296)).join('') +
      K.h1('A new screen for the U1.', { x: 56, y: 790, w: 740, size: 78, color: '#14171b' }) + pen('photo of a real one', 748, 808, { color: BLUE, size: 48, turn: -2 })
  },
  {
    ...big, name: 'screen-video',
    body: () => CSS + pic(K.photoUrl('screen-video'), 0, 0, 1036, H, '50% 100%') +
      marks(ring(376, 720, 96, 48), arrow(500, 838, 424, 776, 18, BLUE)) + pen('a real printer, playing YouTube', 506, 812, { color: BLUE, size: 45 }) +
      K.h1('Stuck? Watch the fix on the printer.', { x: 1086, y: 70, w: 470, size: 100 }) +
      cap('165 error codes come with Snapmaker\'s own video. You can also send it any YouTube link.', 1090, 640, 440, 31) + cap('Video: Snapmaker on YouTube', 1090, 826, 440, 23)
  },
  {
    ...big, name: 'slicer',
    body: () => CSS + shot('slicer-light', [900, 560, 1200], 0, 0, W, H) +
      K.h1('The slicer<br>is built in.', { x: 60, y: 54, w: 700, size: 96 }) +
      marks(arrow(1330, 196, 1150, 372, -50)) + pen('Snapmaker Orca\'s<br>own slicing engine', 1140, 70, { size: 56, turn: -2 })
  },
  {
    ...big, name: 'twin',
    body: () => CSS + pic(K.photoUrl('heads'), 0, 0, 796, 716, '42% 50%') + shot('twin-light', [778, 330, 1300], 804, 0, 796, 716) +
      pen('the real one', 60, 504, { size: 68 }) + pen('its twin', 832, 44, { size: 66, color: BLUE }) +
      K.h1('Tap a head. The real one heats up.', { x: 60, y: 764, w: 1480, size: 104 })
  },
  {
    ...big, name: 'layer-check',
    body: () => CSS + cut(K.shotUrl('layer-light'), [1344, 1362], [190, 140, 1112], 0, 0, W, H) +
      marks(ring(694, 250, 334, 122), ring(688, 776, 350, 112), arrow(1066, 572, 962, 376, 22), arrow(1130, 676, 1044, 746, -24)) +
      pen('these two are swapped', 1030, 588, { size: 58 }) +
      K.h1('It looks at layer one before layer two.', { x: 1050, y: 60, w: 500, size: 82 }) + cap('The camera\'s picture against your file, head by head. No AI needed.', 1052, 330, 470, 31)
  },
  {
    ...big, name: 'lenny',
    body: () => CSS + cut(K.shotUrl('lenny-light'), [3415, 1920], [655, 842, 2365], 0, 170, W, 730) +
      K.h1('Borrow Lenny.', { x: 60, y: 40, w: 640, size: 108 }) + cap('He\'s a U1 that lives in your browser.', 700, 78, 860, 36) +
      marks(arrow(270, 640, 470, 784, 36, BLUE), arrow(1380, 600, 1376, 742, -24, BLUE)) + pen('drag his print<br>back and forth', 70, 520, { color: BLUE, size: 60 }) + pen('jam a head.<br>he won\'t mind', 1220, 470, { color: BLUE, size: 60 })
  },
  {
    ...big, name: 'tested',
    body: () => CSS + pic(K.photoUrl('camera'), 0, 0, 1060, 442) + pic(K.photoUrl('moving'), 1068, 0, 532, 592, '50% 60%') + pic(K.photoUrl('app-connected'), 0, 450, 700, 450) +
      pic(K.photoUrl('checker-lit'), 708, 450, 352, 450) + K.h1('It runs on this one.', { x: 1100, y: 612, w: 470, size: 90 }) + cap('A real Snapmaker U1, stock firmware.', 1102, 800, 460, 29)
  }
];

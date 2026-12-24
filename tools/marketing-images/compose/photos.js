'use strict';

// The pictures the README, the link cards and the posts use. They match the product page and the bench chart (bench-chart.js): a pale
// page, one short line that says what the feature does, and the real thing beside it. A photo or a window of the app is shown whole,
// never cut to fill a box, and nothing is drawn on top of it. Coordinates are CSS pixels on the canvas. render.js checks the words.
const path = require('path');
const K = require('./kit.js');

const src = name => 'file://' + path.join(__dirname, '..', 'src', name);
const INK = '#14171b',
  DIM = '#48505c',
  BLUE = '#0b56c4';

const CSS = `<style>
.canvas { background: radial-gradient(900px 620px at 8% -8%, #cfe0fb, transparent 70%), radial-gradient(900px 640px at 104% 108%, #d3efe6, transparent 70%), linear-gradient(160deg, #f4f7fb, #e6ecf5); color: ${INK}; }
.h1 { letter-spacing: -.028em; line-height: .96; font-stretch: 84%; font-weight: 780; color: ${INK}; }
.sub { color: ${DIM}; line-height: 1.36; }
.shown { position: absolute; overflow: hidden; background: #fff; border-radius: 24px; box-shadow: 0 0 0 8px rgba(255, 255, 255, .72), 0 0 0 9px rgba(20, 40, 80, .1), 0 34px 70px -30px rgba(20, 40, 80, .5); }
.shown img { position: absolute; display: block; max-width: none; }
.card4 { position: absolute; overflow: hidden; background: rgba(255, 255, 255, .86); border-radius: 22px; box-shadow: 0 0 0 1px rgba(20, 40, 80, .09), 0 26px 60px -34px rgba(20, 40, 80, .5); }
.card4 img { position: absolute; display: block; border-radius: 13px; }
.card4 b { position: absolute; left: 0; right: 0; bottom: 2px; text-align: center; font-family: "Bricolage", sans-serif; font-weight: 700; font-stretch: 90%; letter-spacing: -.015em; color: ${INK}; }
.cap { position: absolute; white-space: normal; font-family: "Instrument", sans-serif; }
.cap b { display: block; font: 700 30px/1.12 "Bricolage", sans-serif; font-stretch: 90%; letter-spacing: -.018em; color: ${INK}; margin-bottom: 9px; }
.cap span { font-size: 24px; line-height: 1.32; color: ${DIM}; display: block; }
.say { position: absolute; padding: 24px 28px; border-radius: 26px 26px 26px 7px; background: #fff; color: ${INK}; font: 500 29px/1.36 "Instrument", sans-serif; box-shadow: 0 0 0 1px rgba(20, 40, 80, .1), 0 24px 50px -26px rgba(20, 40, 80, .6); }
.say.me { background: ${BLUE}; color: #fff; border-radius: 26px 26px 7px 26px; }
.say small { display: block; font: 650 21px/1 "Instrument", sans-serif; color: ${DIM}; margin-bottom: 11px; }
.say.me small { color: #dbe8ff; }
i.n { font: 780 92px/1 "Bricolage", sans-serif; font-stretch: 84%; letter-spacing: -.03em; color: ${BLUE}; }
.side { position: absolute; display: flex; flex-direction: column; gap: 30px; }
.side .h1, .side .sub { position: static; }
</style>`;

// A picture in a white frame, whole: the frame takes the picture's own shape. `size` is the picture's width and height.
const frame = (url, size, x, y, w, style = '') =>
  `<div class="shown" style="left:${x}px;top:${y}px;width:${w}px;height:${Math.round((w * size[1]) / size[0])}px;${style}"><img src="${url}" style="width:100%;height:100%"></div>`;
const SHOT = [2880, 1800],
  P32 = [1500, 1000];
const photo = K.photoUrl,
  shot = K.shotUrl;

const screen = (name, x, y, w) =>
  frame(
    K.screenUrl(name),
    [960, 640],
    x,
    y,
    w,
    'background:#000;box-shadow:0 0 0 12px #1b1e23, 0 30px 60px -28px rgba(20,40,80,.7)'
  );

const head = (text, x, y, w, size = 88) => K.h1(text, { x, y, w, size });
const body = (text, x, y, w, size = 32) => K.sub(text, { x, y, w, size });

// A heading and its line, one under the other.
const side = (title, words, x, y, w, size = 88, small = 32) =>
  `<div class="side" style="left:${x}px;top:${y}px;width:${w}px"><div class="h1" style="font-size:${size}px">${title}</div><div class="sub" style="font-size:${small}px">${words}</div></div>`;
const cap = (title, words, x, y, w) =>
  `<div class="cap" style="left:${x}px;top:${y}px;width:${w}px"><b>${title}</b><span>${words}</span></div>`;
const say = (who, words, x, y, w, me) =>
  `<div class="say${me ? ' me' : ''}" style="left:${x}px;top:${y}px;width:${w}px"><small>${who}</small>${words}</div>`;

// The four big features, each as one whole picture with its name under it.
const FEATURES = [
  [photo('checker-wired'), P32, 'Colour checker'],
  [photo('strand'), [1600, 900], 'Your own AI'],
  [photo('ui-dark'), P32, 'Custom UI'],
  [shot('slicer-paint-light'), SHOT, 'Bundled slicer']
];

// Two by two in a box: every picture is the same height, whole, on its own card.
const four = (x, y, w, h, gap, size) => {
  const cw = Math.round((w - gap) / 2),
    ch = Math.round((h - gap) / 2),
    foot = Math.round(size * 1.9);
  return FEATURES.map(([url, [pw, ph], name], i) => {
    const k = Math.min((cw - 20) / pw, (ch - foot - 10) / ph),
      iw = Math.round(pw * k),
      ih = Math.round(ph * k);
    return (
      `<div class="card4" style="left:${x + (i % 2) * (cw + gap)}px;top:${y + Math.floor(i / 2) * (ch + gap)}px;width:${cw}px;height:${ch}px">` +
      `<img src="${url}" style="left:${Math.round((cw - iw) / 2)}px;top:${Math.round((ch - foot - ih) / 2) + 5}px;width:${iw}px;height:${ih}px"><b style="font-size:${size}px;height:${foot}px;line-height:${foot}px">${name}</b></div>`
    );
  }).join('');
};

// The one line the README, the product page and the link cards share.
const LINE =
  'A <span style="white-space:nowrap">feature-packed</span> app for the Snapmaker&nbsp;U1';

const link = (w, h) => () =>
  CSS +
  head(LINE, 52, 56, 440, Math.round(h * 0.115)) +
  body('Free, and it runs on your own computer.', 54, h - 172, 420, 26) +
  K.brand({ x: 52, y: h - 90, size: 34, color: INK }) +
  four(532, 40, w - 532 - 40, h - 80, 18, 24);

const W = 1600,
  H = 900,
  big = { w: W, h: H, theme: 'paper', layers: false, scales: [1, 1.2] };

module.exports = [
  { name: 'social-preview', w: 1280, h: 640, theme: 'paper', layers: false, body: link(1280, 640) },
  { name: 'social-card', w: 1200, h: 630, theme: 'paper', layers: false, body: link(1200, 630) },
  {
    ...big,
    name: 'hero',
    body: () =>
      CSS +
      head(LINE, 64, 72, 500, 96) +
      body(
        "It checks the colour of every spool, lets your own AI watch the print, puts a custom UI on the touchscreen and comes with a slicer that runs Snapmaker Orca's own engine.",
        66,
        520,
        470,
        30
      ) +
      K.brand({ x: 64, y: 790, size: 44, color: INK }) +
      four(620, 56, 924, 788, 26, 32)
  },
  {
    ...big,
    name: 'colour-checker',
    body: () =>
      CSS +
      frame(photo('checker-wired'), P32, 60, 64, 840) +
      side(
        'It looks at the plastic, so any brand works.',
        'The filament runs past a small sensor on its way into the printer.',
        960,
        70,
        580,
        78,
        31
      ) +
      frame(photo('checker-sensor'), [720, 904], 960, 470, 294) +
      frame(photo('checker-strand'), [780, 812], 1290, 470, 250) +
      cap(`<i class="n">97.1%</i>`, 'names the right one of four loaded spools', 66, 676, 390) +
      cap(`<i class="n">0 of 16</i>`, 'right spools flagged by mistake', 500, 676, 400)
  },
  {
    ...big,
    name: 'print-watch',
    body: () =>
      CSS +
      frame(photo('strand'), [1600, 900], 60, 64, 1010) +
      side(
        'Your own AI watches the print.',
        "It looks through the printer's camera, tells you what it sees, and can pause if you said it may.",
        1120,
        70,
        430,
        74,
        30
      ) +
      say(
        'Your AI, about this picture',
        'A thin loose strand of filament arcs across the top of the duck print.',
        60,
        684,
        1010
      )
  },
  {
    // A real conversation with a Claude plan, on the app connected to a U1 (19 December 2026).
    ...big,
    name: 'ai-design',
    body: () =>
      CSS +
      frame(src('part-chat.jpg'), [1920, 1080], 60, 200, 1144) +
      head('Ask for a part, and it builds it.', 60, 62, 1400, 88) +
      body(
        'It checks the size and whether the shape will print, and keeps every version.',
        1250,
        210,
        300,
        31
      )
  },
  {
    ...big,
    name: 'ai-code',
    body: () =>
      CSS +
      frame(shot('mine-light'), SHOT, 500, 64, 1040) +
      side(
        'Change the app by asking.',
        'Claude Code or Codex makes the change on your computer, and it stays when the app updates.',
        60,
        70,
        390,
        72,
        30
      ) +
      say('You', 'Add a card with my four heads, and make it all orange.', 60, 640, 400, true)
  },
  {
    ...big,
    name: 'printer-screen',
    body: () =>
      CSS +
      frame(photo('ui-dark'), P32, 60, 64, 930) +
      side(
        'A custom UI for the U1.',
        'The same touchscreen, with your print, files, spools and temperatures on it. There are ten looks.',
        1046,
        70,
        500,
        78,
        30
      ) +
      frame(photo('ui-light'), P32, 1046, 470, 494)
  },
  {
    ...big,
    name: 'screen-video',
    body: () =>
      CSS +
      frame(photo('ui-video'), P32, 60, 64, 930) +
      side(
        'The repair video, on the printer.',
        "165 error codes come with a video from Snapmaker, and it plays right where you're doing the repair. Any YouTube link works too.",
        1046,
        70,
        500,
        78,
        30
      ) +
      body('Photo of a real U1. Video: Snapmaker on YouTube', 1048, 780, 480, 24)
  },
  {
    ...big,
    name: 'slicer',
    body: () =>
      CSS +
      frame(shot('slicer-paint-light'), SHOT, 500, 64, 1040) +
      side(
        'The slicer is bundled.',
        "Arrange, cut, paint, support, slice, look through the layers and print, in the same window. Snapmaker Orca's own engine does the slicing.",
        60,
        70,
        390,
        80,
        30
      )
  },
  {
    ...big,
    name: 'layer-check',
    body: () =>
      CSS +
      frame(shot('layer-light'), [1344, 1362], 60, 60, 770) +
      side(
        'It checks the first layer against your file.',
        "The printer's camera looks at layer one, head by head. These two boats came out in each other's colour, so it says which spools to swap.",
        890,
        70,
        640,
        86,
        32
      ) +
      body('Plate drawn by the app, not a photo.', 892, 790, 520, 24)
  },
  {
    ...big,
    name: 'tested',
    body: () =>
      CSS +
      head('It runs on a real U1.', 60, 56, 1000, 84) +
      frame(photo('app-laptop'), P32, 60, 190, 720) +
      frame(photo('ui-light'), P32, 820, 190, 720) +
      cap(
        'The app, connected',
        "On a laptop, over the home network, with Snapmaker's own firmware.",
        64,
        706,
        700
      ) +
      cap('The custom UI', "On the printer's own touchscreen.", 824, 706, 700)
  }
];

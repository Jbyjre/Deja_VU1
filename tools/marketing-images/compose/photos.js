'use strict';
// The pictures the README, the link cards and the posts use. They match the product page and the results grid (bench-grid.js): a pale page, one
// short line that says what the feature does, and the real thing beside it: a photo from the printer or a screen of the app, whole
// enough to read. Nothing is drawn on top of a photo. Coordinates are CSS pixels on the canvas. render.js checks the words.
const path = require('path');
const K = require('./kit.js');

const src = name => 'file://' + path.join(__dirname, '..', 'src', name);
const INK = '#14171b', DIM = '#48505c', BLUE = '#0b56c4';

const CSS = `<style>
.canvas { background: radial-gradient(900px 620px at 8% -8%, #cfe0fb, transparent 70%), radial-gradient(900px 640px at 104% 108%, #d3efe6, transparent 70%), linear-gradient(160deg, #f4f7fb, #e6ecf5); color: ${INK}; }
.h1 { letter-spacing: -.028em; line-height: .96; font-stretch: 84%; font-weight: 780; color: ${INK}; }
.sub { color: ${DIM}; line-height: 1.36; }
.shown { position: absolute; overflow: hidden; background: #fff; border-radius: 24px; box-shadow: 0 0 0 8px rgba(255, 255, 255, .72), 0 0 0 9px rgba(20, 40, 80, .1), 0 34px 70px -30px rgba(20, 40, 80, .5); }
.shown img { position: absolute; display: block; max-width: none; }
.tile { position: absolute; background: rgba(255, 255, 255, .82); border-radius: 30px; box-shadow: 0 0 0 1px rgba(20, 40, 80, .09), 0 26px 60px -34px rgba(20, 40, 80, .5); }
.tile .in { position: absolute; left: 14px; right: 14px; top: 14px; overflow: hidden; border-radius: 19px; background: #0b0d10; }
.tile .in img { position: absolute; display: block; max-width: none; }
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

// A picture in a white frame. `box` is the part of it to show, [left, top, width] in its own pixels; `size` is the picture's own size.
const frame = (url, size, box, x, y, w, h, style = '') => {
  const k = w / box[2];
  return `<div class="shown" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;${style}"><img src="${url}" style="width:${size[0] * k}px;height:${size[1] * k}px;left:${-box[0] * k}px;top:${-box[1] * k}px"></div>`;
};
const SHOT = [2880, 1800];
const photo = K.photoUrl, shot = K.shotUrl;
const screen = (name, x, y, w) => frame(K.screenUrl(name), [960, 640], [0, 0, 960], x, y, w, Math.round((w * 2) / 3), 'background:#000;box-shadow:0 0 0 12px #1b1e23, 0 30px 60px -28px rgba(20,40,80,.7)');
const head = (text, x, y, w, size = 88) => K.h1(text, { x, y, w, size });
const body = (text, x, y, w, size = 32) => K.sub(text, { x, y, w, size });
// A heading and its line, one under the other.
const side = (title, words, x, y, w, size = 88, small = 32) => `<div class="side" style="left:${x}px;top:${y}px;width:${w}px"><div class="h1" style="font-size:${size}px">${title}</div><div class="sub" style="font-size:${small}px">${words}</div></div>`;
const cap = (title, words, x, y, w) => `<div class="cap" style="left:${x}px;top:${y}px;width:${w}px"><b>${title}</b><span>${words}</span></div>`;
const say = (who, words, x, y, w, me) => `<div class="say${me ? ' me' : ''}" style="left:${x}px;top:${y}px;width:${w}px"><small>${who}</small>${words}</div>`;

// One feature on the cover: a picture, its name and one line.
const tile = (x, y, w, h, inside, [url, size, box], title, words) => {
  const k = Math.max((w - 28) / box[2], inside / (size[1] - box[1]));
  return `<div class="tile" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px"><div class="in" style="height:${inside}px"><img src="${url}" style="width:${size[0] * k}px;height:${size[1] * k}px;left:${-box[0] * k}px;top:${-box[1] * k}px"></div></div>` +
    cap(title, words, x + 26, y + inside + 36, w - 44);
};
const FEATURES = [
  [[photo('checker-on-printer'), [766, 888], [150, 130, 600]], 'It knows the colour', 'A sensor reads each spool, whatever the brand.'],
  [[photo('strand'), [1600, 900], [640, 330, 440]], 'Your AI watches', 'It spots trouble and tells you.'],
  [[photo('screen'), [1036, 921], [490, 120, 480]], 'A new touchscreen', 'Ten looks, or design your own.'],
  [[shot('slicer-light'), SHOT, [1000, 560, 1050]], 'The slicer inside', 'Snapmaker Orca\'s engine.']
];

const LINE = 'Give your U1 an AI, a new screen and an eye for colour.';
const link = (w, h) => () => {
  const side = Math.round(w * 0.4), x = w - side - 44;
  return CSS + head(LINE, 56, 60, x - 96, Math.round(h * 0.128)) + body('A free app for the Snapmaker U1', 58, h - 144, x - 110, 28) + K.brand({ x: 56, y: h - 88, size: 34, color: INK }) +
    frame(photo('checker-on-printer'), [766, 888], [0, 160, 766], x, 48, side, Math.round(h * 0.42)) + frame(photo('screen'), [1036, 921], [30, 90, 900], x, 48 + Math.round(h * 0.42) + 32, side, h - 128 - Math.round(h * 0.42));
};

const W = 1600, H = 900, big = { w: W, h: H, theme: 'paper', layers: false, scales: [1, 1.2] };
module.exports = [
  { name: 'social-preview', w: 1280, h: 640, theme: 'paper', layers: false, body: link(1280, 640) },
  { name: 'social-card', w: 1200, h: 630, theme: 'paper', layers: false, body: link(1200, 630) },
  {
    ...big, name: 'hero',
    body: () => CSS + head('Deja Vu1', 66, 60, 640, 148) + body('A free app for the Snapmaker U1. It runs on your computer, and your phone opens it.', 860, 84, 660, 36) +
      FEATURES.map(([p, t, d], i) => tile(56 + i * 378, 262, 354, 574, 402, p, t, d)).join('')
  },
  {
    ...big, name: 'colour-checker',
    body: () => CSS + frame(photo('checker-on-printer'), [766, 888], [0, 0, 766], 64, 68, 660, 764) +
      side('It reads the plastic, so any brand works.', 'A small sensor in a printed case hangs on the side of the printer. The filament runs past it on the way in.', 800, 84, 720, 90, 33) +
      cap(`<i class="n">97.1%</i>`, 'names the right one of four loaded spools', 804, 520, 320) + cap(`<i class="n">0 of 16</i>`, 'right spools flagged by mistake', 1180, 520, 320) +
      body('22 real spools, 244 readings, 22 December 2026', 804, 790, 700, 25)
  },
  {
    ...big, name: 'print-watch',
    body: () => CSS + frame(photo('strand'), [1600, 900], [330, 50, 990], 64, 64, 900, 772) +
      side('Your AI watches the print.', 'It looks through the printer\'s own camera, tells you what it sees, and pauses if you said it may.', 1030, 84, 510, 92, 33) +
      say('Your AI, about this picture', 'A thin loose strand of filament arcs across the top of the duck print.', 880, 590, 620)
  },
  {
    // A real conversation with a Claude plan, on the app connected to a U1 (19 December 2026).
    ...big, name: 'ai-design',
    body: () => CSS + head('Ask for a part. It builds it.', 66, 72, 960, 96) + body('It checks the size and whether the shape will print, and keeps every version.', 1000, 80, 530, 31) +
      frame(src('part-chat.jpg'), [1920, 1080], [303, 247, 724], 64, 226, 880, 610) + frame(src('part-chat.jpg'), [1920, 1080], [1378, 108, 522], 984, 226, 552, 610)
  },
  {
    ...big, name: 'ai-code',
    body: () => CSS + frame(shot('mine-light'), SHOT, [940, 60, 1880], 640, 64, 896, 772) +
      side('Change the app by asking.', 'Claude Code or Codex makes the change on your computer. It stays when the app updates.', 70, 84, 510, 92, 32) +
      say('You', 'Add a card with my four heads, and make it all orange.', 70, 628, 620, true)
  },
  {
    ...big, name: 'printer-screen',
    body: () => CSS + frame(photo('screen'), [1036, 921], [36, 62, 960], 64, 64, 900, 772) +
      side('A new screen for the U1.', 'A photo of it running, and two more of its ten looks.', 1030, 78, 510, 88, 31) +
      screen('dashboard-home-printing', 1036, 402, 346) + screen('daylight-home-printing', 1184, 604, 346)
  },
  {
    ...big, name: 'screen-video',
    body: () => CSS + frame(photo('screen-video'), [1036, 906], [30, 62, 980], 64, 64, 900, 772) +
      side('The repair video, on the printer.', '165 error codes come with a video from Snapmaker, and it plays where you\'re doing the repair. Any YouTube link works too.', 1030, 84, 510, 88, 33) + body('Photo of a real U1. Video: Snapmaker on YouTube', 1032, 764, 460, 24)
  },
  {
    ...big, name: 'slicer',
    body: () => CSS + head('The slicer is in there too.', 66, 58, 880, 90) + body('Snapmaker Orca\'s own engine. Pick a head for each part, slice it and send it.', 960, 66, 570, 31) +
      frame(shot('slicer-light'), SHOT, [150, 330, 2730], 64, 190, 1472, 646)
  },
  {
    ...big, name: 'layer-check',
    body: () => CSS + frame(shot('layer-light'), [1344, 1362], [0, 0, 1344], 64, 64, 856, 772) +
      side('It checks the first layer against your file.', 'The printer\'s camera looks at layer one, head by head. These two boats came out in each other\'s colour, so it says which spools to swap.', 990, 84, 545, 86, 32) +
      body('Plate drawn by the app, not a photo.', 992, 790, 520, 24)
  },
  {
    ...big, name: 'tested',
    body: () => CSS + head('It runs on a real U1.', 72, 56, 1000, 88) +
      [[photo('app-connected'), [1600, 900], [660, 110, 560], 'The app, connected', 'Stock firmware, on a home network.'], [photo('camera'), [1600, 667], [700, 0, 470], 'A two-colour print', 'Seen through the printer\'s camera.'],
        [photo('checker-lit'), [766, 888], [60, 180, 640], 'The colour checker', 'Lit, in its printed case.'], [photo('moving'), [490, 826], [0, 220, 490], 'Heads on the move', 'Homing and tool changes.']]
        .map(([url, size, box, t, d], i) => tile(56 + i * 378, 190, 354, 640, 460, [url, size, box], t, d)).join('')
  }
];

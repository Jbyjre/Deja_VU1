'use strict';

// Small helpers the picture layouts in photos.js share. Everything is absolutely positioned in CSS pixels on a canvas of
// a known size, so a layout reads like a drawing: x and y are the top left corner of a thing, w its width.
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..', '..', '..');
const out = path.join(__dirname, '..', 'out');
const fileUrl = p => 'file://' + p;
const css = fs
  .readFileSync(path.join(__dirname, 'base.css'), 'utf8')
  .replace(/FONTS\//g, fileUrl(path.join(root, 'frontend', 'fonts')) + '/');

const esc = s =>
  String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

const px = o =>
  Object.entries(o)
    .filter(([, v]) => v !== undefined && v !== null)
    .map(
      ([k, v]) =>
        `${k}:${typeof v === 'number' && !/^(opacity|z-index|font-weight|line-height|flex)$/.test(k) ? v + 'px' : v}`
    )
    .join(';');

const shotUrl = name => fileUrl(path.join(out, 'shots', name + '.png'));
const screenUrl = name => fileUrl(path.join(out, 'screens', name + '.png'));

// A whole page for one picture. theme: ink | paper | blue. Text in the pictures is checked by render.js.
const doc = ({ w, h, theme = 'ink', layers = true }, body) =>
  `<!doctype html><html lang="en"><head><meta charset="utf-8"><style>${css}</style></head>` +
  `<body><div class="canvas ${theme}${layers ? ' layers' : ''}" data-w="${w}" data-h="${h}" style="--w:${w}px;--h:${h}px">${body}</div></body></html>`;

const h1 = (text, { x, y, w, size = 96, color, align } = {}) =>
  `<div class="h1" style="${px({ left: x, top: y, width: w, 'font-size': size, color, 'text-align': align })}">${text}</div>`;
const h2 = (text, { x, y, w, size = 56, color, align } = {}) =>
  `<div class="h2" style="${px({ left: x, top: y, width: w, 'font-size': size, color, 'text-align': align })}">${text}</div>`;
const sub = (text, { x, y, w, size = 32, color, align } = {}) =>
  `<div class="sub" style="${px({ left: x, top: y, width: w, 'font-size': size, color, 'text-align': align })}">${text}</div>`;
const mono = (text, { x, y, size = 22, color, align, w, raw = false } = {}) =>
  `<div class="mono${raw ? ' raw' : ''}" style="${px({ left: x, top: y, width: w, 'font-size': size, color, 'text-align': align })}">${text}</div>`;
const big = (text, { x, y, size = 300, color, w } = {}) =>
  `<div class="big" style="${px({ left: x, top: y, width: w, 'font-size': size, color })}">${text}</div>`;

// The four head colours of a U1, used as a small mark.
const dots = ({ x, y }) =>
  `<div class="dots" style="left:${x}px;top:${y}px"><i></i><i></i><i></i><i></i></div>`;

// The app's own icon (frontend/icon.svg: a status ring around the toolhead) and the name.
const mark = size =>
  `<svg width="${size}" height="${size}" viewBox="0 0 512 512"><rect width="512" height="512" rx="112" fill="#141b26"/>` +
  `<circle cx="256" cy="256" r="150" fill="none" stroke="#6aa5ff" stroke-width="44"/><circle cx="256" cy="256" r="58" fill="#4a8df8"/>` +
  `<circle cx="236" cy="236" r="16" fill="#fff" opacity=".55"/></svg>`;

const brand = ({ x, y, size = 40, color } = {}) =>
  `<div class="brand" style="${px({ left: x, top: y, 'font-size': size, color })}">${mark(Math.round(size * 1.15))}<span>Deja Vu1</span></div>`;

// A cut out of a screenshot. crop = [x, y, width, height] in the screenshot's own points (1440 x 900 for desktop shots);
// w is how wide the cut is drawn. Returns the markup; plateHeight gives the height it takes.
const plateHeight = (crop, w) => Math.round((crop[3] * w) / crop[2]);

const plate = (name, { x, y, w, crop, base = [1440, 900], radius = 16, style = '' }) => {
  const [bw, bh] = base;
  const [cx, cy, cw, ch] = crop || [0, 0, bw, bh];
  const k = w / cw;
  const h = Math.round(ch * k);
  return (
    `<div class="plate" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;border-radius:${typeof radius === 'number' ? radius + 'px' : radius};${style}">` +
    `<img src="${shotUrl(name)}" style="width:${bw * k}px;left:${-cx * k}px;top:${-cy * k}px"></div>`
  );
};

// A photo or video frame from the printer (docs/img/u1/), cut to fill a box. focus is the part of the photo (0 to 1
// across and down) the cut keeps in view.
const photoUrl = name => fileUrl(path.join(root, 'docs', 'img', 'u1', name + '.jpg'));

const photo = (name, { x, y, w, h, focus = [0.5, 0.5], radius = 16 }) =>
  `<div class="plate" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;border-radius:${typeof radius === 'number' ? radius + 'px' : radius}">` +
  `<img src="${photoUrl(name)}" style="left:0;top:0;width:${w}px;height:${h}px;object-fit:cover;object-position:${focus[0] * 100}% ${focus[1] * 100}%"></div>`;

// The same cut for a picture kept in tools/marketing-images/src/ (real captures of the app that shots.js cannot take
// again, because they came from a session with a real printer and a real AI plan). crop is in the picture's own pixels.
const srcUrl = name => fileUrl(path.join(__dirname, '..', 'src', name + '.jpg'));

const src = (name, { x, y, w, crop, base, radius = 16 }) => {
  const [cx, cy, cw, ch] = crop;
  const k = w / cw;
  return (
    `<div class="plate" style="left:${x}px;top:${y}px;width:${w}px;height:${Math.round(ch * k)}px;border-radius:${typeof radius === 'number' ? radius + 'px' : radius}">` +
    `<img src="${srcUrl(name)}" style="width:${base[0] * k}px;left:${-cx * k}px;top:${-cy * k}px"></div>`
  );
};

// A pane of glass with a few words, a list of numbered steps, and a one-line caption.
const pane = (html, { x, y, w, style = '' }) =>
  `<div class="pane" style="left:${x}px;top:${y}px;width:${w}px;${style}">${html}</div>`;

const steps = (items, { x, y, w, gap = 26, cols = 1 }) =>
  `<div class="steps" style="left:${x}px;top:${y}px;width:${w}px;gap:${gap}px;grid-template-columns:repeat(${cols},1fr)">` +
  items
    .map((i, n) => `<div><b>${n + 1}</b><strong>${i[0]}</strong><span>${i[1] || ''}</span></div>`)
    .join('') +
  `</div>`;

const cap = (text, { x, y, size, color } = {}) =>
  `<div class="cap" style="${px({ left: x, top: y, 'font-size': size, color })}">${text}</div>`;

// A phone: the 390 x 844 shot inside a plain black body. w is the width of the glass.
const phone = (name, { x, y, w, crop }) => {
  const [cx, cy, cw, ch] = crop || [0, 0, 390, 844];
  const k = w / cw;
  const h = Math.round(ch * k);
  return (
    `<div class="phone" style="left:${x}px;top:${y}px"><div class="screen" style="width:${w}px;height:${h}px">` +
    `<img src="${shotUrl(name)}" style="width:${390 * k}px;left:${-cx * k}px;top:${-cy * k}px"></div></div>`
  );
};

const phoneHeight = (w, crop) => Math.round((crop ? crop[3] / crop[2] : 844 / 390) * w + 24);

// A picture of the printer's own 480 x 320 screen (made by printer_screens.py), in a dark bezel. w includes the bezel.
const bezel = (name, { x, y, w }) =>
  `<div class="bezel" style="left:${x}px;top:${y}px;width:${w}px"><img src="${screenUrl(name)}"></div>`;
const bezelHeight = w => Math.round(((w - 28) * 2) / 3) + 28;

// Numbered pins on a picture. Each item: { n, at: [x, y] the thing, to: [x, y] where the number sits }. A ring marks the
// thing, a short line joins it to the number.
const pins = (items, { w, h }) => {
  const lines = items
    .map(i => {
      const [ax, ay] = i.at;
      const [bx, by] = i.to;
      return (
        `<line x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" stroke="var(--pin)" stroke-width="3"/>` +
        `<circle cx="${ax}" cy="${ay}" r="9" fill="none" stroke="var(--pin)" stroke-width="3"/>` +
        `<circle cx="${bx}" cy="${by}" r="21" fill="var(--pin)"/>`
      );
    })
    .join('');
  const nums = items
    .map(
      i => `<div class="pin-n" style="left:${i.to[0] - 21}px;top:${i.to[1] - 21}px">${i.n}</div>`
    )
    .join('');

  return `<svg class="abs" style="left:0;top:0" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${lines}</svg>${nums}`;
};

// The numbered list that goes with the pins, in the left column. Each item: { n, title, text }.
const legend = (items, { x, y, w, gap = 34 }) =>
  `<div class="legend" style="left:${x}px;top:${y}px;width:${w}px;gap:${gap}px">` +
  items
    .map(
      i =>
        `<div class="li"><b>${i.n}</b><div><strong>${i.title}</strong><span>${i.text || ''}</span></div></div>`
    )
    .join('') +
  `</div>`;

// Turns a point in a screenshot's own points into a point on the canvas, for a plate drawn with the same settings.
const mapper = ({ x, y, w, crop, base = [1440, 900] }) => {
  const [cx, cy, cw] = crop || [0, 0, base[0], base[1]];
  const k = w / cw;
  return (px, py) => [Math.round(x + (px - cx) * k), Math.round(y + (py - cy) * k)];
};

// Three short captions in a row: a rule, a title and a line of text. Each item: { title, text }.
const notes = (items, { x, y, w, gap = 40 }) => {
  const cw = Math.floor((w - gap * (items.length - 1)) / items.length);
  return items
    .map(
      (i, n) =>
        `<div class="note" style="left:${x + n * (cw + gap)}px;top:${y}px;width:${cw}px"><strong>${i.title}</strong><span>${i.text || ''}</span></div>`
    )
    .join('');
};

const chip = (text, { x, y, color } = {}) =>
  `<div class="chip" style="${px({ left: x, top: y, color })}">${text}</div>`;

// A label that sits on top of a photo, so it needs its own dark backing.
const tag = (text, { x, y, size = 20 }) =>
  `<div class="chip" style="${px({ left: x, top: y, 'font-size': size })};background:rgba(8,12,18,.84);color:#eef3f9">${text}</div>`;

module.exports = {
  root,
  out,
  esc,
  px,
  doc,
  h1,
  h2,
  sub,
  mono,
  big,
  dots,
  mark,
  brand,
  plate,
  plateHeight,
  phone,
  phoneHeight,
  bezel,
  bezelHeight,
  pins,
  legend,
  notes,
  mapper,
  chip,
  tag,
  photo,
  src,
  pane,
  steps,
  cap,
  shotUrl,
  screenUrl,
  photoUrl
};

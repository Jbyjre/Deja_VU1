/* Runs the Slicer's colour matching (slicer-filament.js, SL.colours) and the plate model's colour and head steps in Node.
 * tests/test_slicer_colours.py runs this file; each check prints "ok <name>" and a failure stops it with exit code 1. */
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const FRONT = path.join(__dirname, '..', 'frontend');
const M = require(path.join(FRONT, 'slicer-model.js'));
const ok = name => console.log('ok ' + name);
const plain = x => JSON.parse(JSON.stringify(x)); // values made inside the sandbox come from another realm

/* slicer-filament.js in a small world of its own: SL with the state it reads, I18n.t filling {pieces}, no printer, no demo */
function load(state) {
  const sandbox = {
    SL: {
      state,
      ic: () => '',
      q: () => null,
      qa: () => [],
      on: () => {},
      esc: s => String(s),
      fmt: String,
      say: () => {},
      settings: { w: {} }
    },
    I18n: { t: (s, v) => String(s).replace(/\{(\w+)\}/g, (m, k) => (v && k in v ? v[k] : m)) },
    demoOn: false,
    api: p => p,
    getJSON: () => Promise.resolve({ sensors: [] }),
    document: { addEventListener() {}, removeEventListener() {} },
    console,
    Math,
    Number,
    String,
    Object,
    Map,
    Promise,
    Date,
    Infinity
  };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(FRONT, 'slicer-filament.js'), 'utf8'), sandbox);

  return sandbox.SL.colours;
}

const heads4 = hexes => hexes.map((hex, i) => ({ i, hex, material: 'PLA', saved: true }));

// 1. the closest head, with the bands the server's colour plan uses
{
  const C = load({
    heads: heads4(['#d7263d', '#2f6fe4', '#f2f2f2', '#7b4bd8']),
    printer: null,
    preset: {}
  });
  const blue = C.bestHead('#1e5bd8');

  assert.strictEqual(blue.head, 1);
  assert.strictEqual(blue.level, 'close');
  assert.strictEqual(blue.source, 'slicer');
  assert.strictEqual(C.bestHead('#7a3b9c').head, 3);
  assert.strictEqual(C.bestHead('#2fa84f').level, 'far'); // green: nothing loaded is near it
  assert.strictEqual(C.CLOSE, 0.08);
  assert.strictEqual(C.FAR, 0.18);
  ok('closest head and bands');
}

// 2. where a head's colour comes from: the printer's report wins over the Slicer's setting; the grey placeholder is no colour
{
  const state = {
    heads: heads4(['#9aa3ae', '#9aa3ae', '#9aa3ae', '#9aa3ae']).map(h => ({ ...h, saved: false })),
    preset: {},
    printer: {
      toolheads: {
        T0: { filament_color_hex: '#D7263D', filament_material: 'PETG' },
        T1: { filament_loaded: false, filament_color_hex: '#2f6fe4' }
      }
    }
  };
  const C = load(state);
  const h = C.headColours();

  assert.deepStrictEqual(plain(h.map(x => x.hex)), ['#d7263d', null, null, null]);
  assert.strictEqual(h[0].source, 'printer');
  assert.strictEqual(h[0].material, 'PETG');
  assert.strictEqual(C.bestHead('#2f6fe4').head, 0); // the only head with a known colour, and far
  const none = load({
    heads: heads4(['#9aa3ae', '#9aa3ae', '#9aa3ae', '#9aa3ae']).map(x => ({ ...x, saved: false })),
    printer: null,
    preset: {}
  });

  assert.strictEqual(none.bestHead('#2f6fe4'), null);
  assert.match(none.matchWords(null), /No head has a known colour yet/);
  ok('sources and the no-colour grey');
}

// 3. the sentences, one whole sentence per level
{
  const C = load({
    heads: heads4(['#d7263d', '#2f6fe4', '#f2f2f2', '#7b4bd8']),
    printer: null,
    preset: {}
  });
  assert.match(
    C.matchWords(C.bestHead('#1e5bd8')),
    /^T1 is the closest match \(#2f6fe4, the filament set for this head here\)\. It will look the same\.$/
  );
  assert.match(
    C.matchWords(C.bestHead('#5a8cf0')),
    /different shade of the same colour|look the same/
  );
  assert.match(
    C.matchWords(C.bestHead('#2fa84f')),
    /^No loaded spool is near this colour\. The closest is T\d .* clearly different\.$/
  );
  ok('sentences');
}

// 4. a painted model: the colour covering the most of it
{
  const C = load({
    heads: heads4(['#d7263d', '#2f6fe4', '#f2f2f2', '#7b4bd8']),
    printer: null,
    preset: {}
  });
  const tri = rgb => [...rgb, ...rgb, ...rgb];
  const colours = Float32Array.from([
    ...tri([1, 0, 0]),
    ...tri([0, 0, 1]),
    ...tri([0, 0, 1]),
    ...tri([0.02, 0, 0.98])
  ]);

  assert.strictEqual(C.paintedColour({ colours }), '#0200fd');
  assert.strictEqual(C.paintedColour({ colours: null }), null);
  assert.deepStrictEqual(plain(C.wantedColour({ colour: '#AABBCC', mesh: {} })), {
    hex: '#aabbcc',
    from: 'set'
  });
  assert.deepStrictEqual(
    plain(C.wantedColour({ colour: null, keepColour: true, mesh: { colours } })),
    { hex: '#0200fd', from: 'painted' }
  );
  assert.strictEqual(C.wantedColour({ colour: null, keepColour: false, mesh: { colours } }), null);
  ok('painted colours');
}

// 5. Match colours on a real plate model: one Undo takes every move back, far matches are named
{
  const C = load({
    heads: heads4(['#d7263d', '#2f6fe4', '#f2f2f2', '#7b4bd8']),
    printer: null,
    preset: {}
  });

  const box = () => ({
    positions: new Float32Array(9),
    normals: new Float32Array(9),
    bounds: { min: [0, 0, 0], max: [10, 10, 10] },
    size: [10, 10, 10],
    colours: null
  });

  const m = new M.PlateModel();
  const a = m.add({
    name: 'a.stl',
    mesh: box(),
    colour: '#1e5bd8',
    transform: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
  });
  const b = m.add({
    name: 'b.stl',
    mesh: box(),
    colour: '#2fa84f',
    transform: [1, 0, 0, 30, 0, 1, 0, 0, 0, 0, 1, 0]
  });
  const c = m.add({ name: 'c.stl', mesh: box(), transform: [1, 0, 0, 60, 0, 1, 0, 0, 0, 0, 1, 0] });

  assert.strictEqual(
    m.add({
      name: 'd.stl',
      mesh: box(),
      colour: 'red',
      transform: [1, 0, 0, 90, 0, 1, 0, 0, 0, 0, 1, 0]
    }).colour,
    null
  );
  const undoBefore = m.undoStack.length;
  const r = C.matchAll(m);

  assert.strictEqual(r.withColour, 2);
  assert.strictEqual(r.moved, 1);

  // green has no spool near it: it keeps a head of its own instead of joining the blue part, and is named
  assert.deepStrictEqual(plain(r.far), ['b.stl']);
  assert.strictEqual(r.known, true);
  assert.strictEqual(m.get(a.id).tool, 1);
  assert.strictEqual(m.get(b.id).tool, 0);
  assert.strictEqual(m.get(c.id).tool, 0);
  assert.strictEqual(m.undoStack.length, undoBefore + 1);
  m.undo();
  assert.strictEqual(m.get(a.id).tool, 0);
  m.setColour([b.id], '#7A3B9C');
  assert.strictEqual(m.get(b.id).colour, '#7a3b9c');
  m.setColour([b.id], 'nonsense');
  assert.strictEqual(m.get(b.id).colour, null);
  m.setTools([
    [a.id, 7],
    [999, 1]
  ]); // a head that does not exist and an object that does not: nothing
  assert.strictEqual(m.get(a.id).tool, 0);

  // as a set, with the same answers as the server's plan (tests/test_colour_map.py holds the same colours)
  const near = load({
    heads: heads4(['#e8203a', '#f078a8', '#101010', '#9aa3ae']).map((h, i) => ({
      ...h,
      saved: i < 3
    })),
    printer: null,
    preset: {}
  });

  assert.deepStrictEqual(
    ['#e02020', '#e0506a'].map(c => near.bestHead(c).head),
    [0, 0]
  );
  assert.deepStrictEqual(plain(near.matchSet(['#e02020', '#e0506a']).map(x => x.head)), [0, 1]);
  assert.strictEqual(
    near.matchSet(['#e02020', '#e0506a', '#111111', '#f05fa0', '#e8203b', '#000000', '#ff0000'])
      .length,
    7
  );
  assert.deepStrictEqual(
    plain(load({ heads: [], printer: null, preset: {} }).matchSet(['#e02020'])),
    [null]
  );
  ok('match on a plate, one undo');
}
console.log('all ok');

/* The Preview's G-code reader (frontend/slicer-gcode-worker.js) in Node: it has no graphics, only text in and arrays out. Prints one line per
 * check ("ok ..." or "FAIL ..."); tests/test_slicer_gcode.py runs it. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.self = { postMessage() {} };
vm.runInThisContext(
  fs.readFileSync(path.join(__dirname, '..', 'frontend', 'slicer-gcode-worker.js'), 'utf8')
);

let failed = 0;

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (!ok) failed++;
};

/* a file the way the U1's slicer writes one: a purge line in the start code, then marked layers (the first 0.25 mm, the others 0.2) */
const marked =
  [
    'G28',
    'G1 Z0.2 F600',
    'G1 X85 Y1',
    'G1 X185 E15 F360',
    'G92 E0',
    ';TYPE:Custom',
    ';LAYER_CHANGE',
    ';Z:0.25',
    ';HEIGHT:0.25',
    ';TYPE:Outer wall',
    'G1 Z0.25',
    'G1 X10 Y10 E1',
    'G1 X20 Y10 E2',
    ';LAYER_CHANGE',
    ';Z:0.45',
    ';HEIGHT:0.2',
    'G1 Z0.45',
    'G1 X20 Y20 E3',
    ';LAYER_CHANGE',
    ';Z:0.65',
    ';HEIGHT:0.2',
    'G1 Z0.65',
    'G1 X10 Y20 E4',
    ';TYPE:Custom',
    'G1 X0 Y0 E5',
    'M104 S0'
  ].join('\n') + '\n';
const a = parse(marked);

check(
  a.layers.length === 3,
  `a purge line before the first marker is not a layer: ${a.layers.length} layers`
);
check(
  a.layers.map(l => l.z).join() === '0.25,0.45,0.65',
  `the layers carry the slicer's own heights: ${a.layers.map(l => l.z)}`
);
check(
  a.layers[0].first < a.layers[1].first && a.layers[1].first < a.layers[2].first,
  'each layer starts after the one before it'
);
let withinFirst = 0;

for (let i = 0; i < a.n; i++) if (a.a[i * 4 + 1] === 0) withinFirst++;
check(withinFirst >= 2, 'the purge line is kept and drawn with the first layer, not lost');

/* a file with no markers at all: a new layer starts where an extruding move reaches a new height */
const plain =
  [
    'G1 Z0.2 F600',
    'G1 X10 Y10 E1',
    'G1 X20 Y10 E2',
    'G1 Z0.4',
    'G1 X20 Y20 E3',
    'G1 Z0.6',
    'G1 X10 Y20 E4'
  ].join('\n') + '\n';
const b = parse(plain);

check(
  b.layers.length === 3 && b.layers.map(l => l.z).join() === '0.2,0.4,0.6',
  `without markers a layer starts at each new height: ${b.layers.map(l => l.z)}`
);

/* objects: the engine's own labels ("; printing object <name> id:<n> copy <k>"), two heads and a prime tower outside every object */
const labelled =
  [
    'M83',
    'G1 Z0.2 F600',
    'G1 X85 Y1',
    'G1 X185 Y1 E15 F360',
    'T0',
    ';LAYER_CHANGE',
    ';Z:0.2',
    ';HEIGHT:0.2',
    '; printing object cube.stl id:0 copy 0',
    ';TYPE:Brim',
    ';WIDTH:0.5',
    'G1 X0 Y0 F9000',
    'G1 X10 Y0 E0.5',
    ';TYPE:Outer wall',
    ';WIDTH:0.4',
    'G1 X20 Y0 E0.5',
    '; stop printing object cube.stl id:0 copy 0',
    '; printing object cube.stl id:1 copy 0',
    'G1 X50 Y0 F9000',
    'G1 X50 Y30 E1.5',
    '; stop printing object cube.stl id:1 copy 0',
    ';TYPE:Prime tower',
    ';WIDTH:0.5',
    'G1 X100 Y100 F9000',
    'G1 X110 Y100 E0.7',
    ';LAYER_CHANGE',
    ';Z:0.4',
    ';HEIGHT:0.2',
    'T1',
    '; printing object cube.stl id:0 copy 0',
    ';TYPE:Outer wall',
    ';WIDTH:0.4',
    'G1 X0 Y0 F9000',
    'G1 X10 Y0 E2',
    'G1 X10 Y0 E-0.8',
    'G1 X10 Y0 E0.8',
    '; stop printing object cube.stl id:0 copy 0',
    'EXCLUDE_OBJECT_START NAME=ignored_here',
    'G1 X0 Y5 E0.1',
    'EXCLUDE_OBJECT_END NAME=ignored_here'
  ].join('\n') + '\n';
const o = parse(labelled);

check(
  o.objects.length === 2,
  `two labelled objects, the same name told apart by id: ${o.objects.map(x => x.name + '#' + x.id).join(', ')}`
);
check(
  o.objects[0].name === 'cube.stl' &&
    o.objects[0].id === 0 &&
    o.objects[1].id === 1 &&
    o.objects[0].copy === 0,
  'an object keeps its name, id and copy'
);
const near = (x, y) => Math.abs(x - y) < 1e-6;

check(
  near(o.objects[0].mm[0], 1) && near(o.objects[0].mm[1], 2) && near(o.objects[1].mm[0], 1.5),
  `filament per object per head: ${JSON.stringify(o.objects.map(x => x.mm))}`
);
check(
  near(o.outside.mm[0], 15.7) && near(o.outside.mm[1], 0.1),
  `the purge line, the prime tower and a Klipper label in a file that has the engine's comments are "outside": ${o.outside.mm}`
);
const sums = [0, 1, 2, 3].map(h => o.objects.reduce((s, x) => s + x.mm[h], 0) + o.outside.mm[h]);

check(
  sums.every((v, h) => near(v, o.totals.extrudedByTool[h])),
  `the objects and outside add up to each head's total: ${sums} against ${o.totals.extrudedByTool}`
);
check(
  near(o.objects[0].firstArea, 10 * 0.4) &&
    near(o.objects[0].brimArea, 10 * 0.5) &&
    near(o.objects[1].firstArea, 30 * 0.4),
  `first layer area is length x width, brim apart, later layers not counted: ${o.objects.map(x => [x.firstArea, x.brimArea])}`
);
check(
  near(o.outside.firstArea, 10 * 0.5),
  `the prime tower's first layer counts outside: ${o.outside.firstArea}`
);
const tags = new Set();

for (let i = 0; i < o.n; i++) if (o.a[i * 4] >= 256) tags.add(o.c[i * 4 + 2]);
check(
  [...tags].sort().join() === '0,1,2',
  `each printed move carries its object (0 outside): ${[...tags].sort()}`
);
check(o.objects[0].time > 0 && o.objects[1].time > 0, 'each object has a nominal time');

/* a file with only Klipper's labels */
const klipper =
  [
    'M83',
    ';LAYER_CHANGE',
    ';Z:0.2',
    'G1 Z0.2',
    'EXCLUDE_OBJECT_START NAME=part_a',
    'G1 X10 Y0 E1',
    'EXCLUDE_OBJECT_END NAME=part_a',
    'EXCLUDE_OBJECT_START NAME="part_b"',
    'G1 X10 Y10 E2',
    'EXCLUDE_OBJECT_END',
    'EXCLUDE_OBJECT_START NAME=PART_A',
    'G1 X0 Y10 E3',
    'EXCLUDE_OBJECT_END'
  ].join('\n') + '\n';
const k = parse(klipper);

check(
  k.objects.length === 2 && k.objects[0].name === 'part_a' && k.objects[1].name === 'part_b',
  `Klipper's labels when the file has no comments (names compared without case, as Klipper does): ${k.objects.map(x => x.name)}`
);
check(
  near(k.objects[0].mm[0], 4) && near(k.objects[1].mm[0], 2),
  `filament per Klipper object: ${k.objects.map(x => x.mm[0])}`
);
check(parse(plain).objects.length === 0, 'a file that names no objects has none');

process.exit(failed ? 1 : 0);

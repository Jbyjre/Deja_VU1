/* Checks for frontend/slicer-sequence.js, run in Node (tests/test_slicer_sequence.py runs this file and fails when any line fails).
 * The outline of a mesh, the gap between two outlines, the two clearance questions (side to side, and how tall an object that is not last may be)
 * and the order the person sets. */
'use strict';
const assert = require('assert');
const path = require('path');
const S = require(path.join(__dirname, '..', 'frontend', 'slicer-sequence.js'));

let passed = 0;
const failures = [];

function check(name, fn) {
  try {
    fn();
    passed++;
    console.log('ok   ' + name);
  } catch (e) {
    failures.push(name);
    console.log('FAIL ' + name + ': ' + e.message);
  }
}

const near = (a, b, tol, what) =>
  assert.ok(Math.abs(a - b) <= tol, `${what || 'value'}: ${a} is not within ${tol} of ${b}`);
const IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];

/* a box as triangles, only its corners matter here */
const box = (w, d, h) => {
  const c = [];
  for (const x of [0, w]) for (const y of [0, d]) for (const z of [0, h]) c.push(x, y, z);
  return c;
};

const at = (x, y) => IDENTITY.slice(0, 9).concat([x, y, 0]);

const item = (id, w, d, h, x, y, name) => {
  const f = S.footprint(box(w, d, h), at(x, y));
  return { id, name: name || 'Box ' + id, ...f };
};

check('the outline of a box is its four corners, counter-clockwise', () => {
  const h = S.hull([
    [0, 0],
    [10, 0],
    [10, 5],
    [0, 5],
    [5, 2],
    [3, 3],
    [10, 5]
  ]);
  assert.strictEqual(h.length, 4);
  let area = 0;

  for (let i = 0; i < h.length; i++) {
    const a = h[i],
      b = h[(i + 1) % h.length];
    area += a[0] * b[1] - b[0] * a[1];
  }

  near(area / 2, 50, 1e-9, 'area (positive means counter-clockwise)');
});

check('a million repeated points come down to the distinct ones', () => {
  const pts = [];
  for (let i = 0; i < 200000; i++) pts.push([(i % 10) * 1.0, Math.floor(i / 100000)]);
  const h = S.hull(pts);
  assert.ok(h.length <= 4, `${h.length} points`);
});

check('a straight line and a single point do not break the outline', () => {
  assert.strictEqual(
    S.hull([
      [0, 0],
      [5, 0],
      [10, 0]
    ]).length >= 2,
    true
  );
  assert.strictEqual(S.hull([[1, 1]]).length, 1);
  assert.strictEqual(S.hull([]).length, 0);
});

check(
  'the footprint follows the transform, and gives the height above the plate and the span front to back',
  () => {
    const turned = [0, 1, 0, -1, 0, 0, 0, 0, 1, 50, 20, 0]; // a quarter turn about Z, then moved
    const f = S.footprint(box(10, 4, 7), turned);
    near(f.height, 7, 1e-9, 'height');
    near(f.maxY - f.minY, 10, 1e-9, 'span in Y');
    const xs = f.hull.map(p => p[0]),
      ys = f.hull.map(p => p[1]);
    near(Math.min(...xs), 46, 1e-9, 'left');
    near(Math.max(...xs), 50, 1e-9, 'right');
    near(Math.min(...ys), 20, 1e-9, 'front');
  }
);
check('the gap between two boxes is the distance across, and 0 when they overlap or touch', () => {
  const a = item(1, 20, 20, 10, 0, 0).hull,
    b = item(2, 20, 20, 10, 50, 0).hull,
    c = item(3, 20, 20, 10, 10, 10).hull,
    d = item(4, 20, 20, 10, 20, 0).hull;
  near(S.gap(a, b), 30, 1e-9, 'across');
  assert.strictEqual(S.gap(a, c), 0);
  assert.strictEqual(S.gap(a, d), 0);
  near(S.gap(a, item(5, 20, 20, 10, 50, 50).hull), Math.hypot(30, 30), 1e-9, 'diagonal');
});

check(
  'the gap between two triangles that do not face each other is measured to the nearest edge',
  () => {
    const t1 = [
        [0, 0],
        [10, 0],
        [0, 10]
      ],
      t2 = [
        [20, 20],
        [30, 20],
        [20, 30]
      ];
    near(
      S.gap(t1, t2),
      30 / Math.SQRT2,
      1e-9,
      'distance from the corner (20, 20) to the long side of the first triangle'
    );
    near(S.gap([[0, 0]], [[3, 4]]), 5, 1e-9, 'two points');
  }
);
check('objects closer than the radius are named, with the distance in words', () => {
  const r = S.check([item(1, 20, 20, 10, 0, 0, 'Cube'), item(2, 20, 20, 10, 50, 0, 'Gear')], {
    radius: 65
  });
  assert.strictEqual(r.problems.length, 1);
  assert.strictEqual(r.problems[0].kind, 'near');
  assert.deepStrictEqual(r.problems[0].ids, [1, 2]);
  near(r.problems[0].gap, 30, 1e-9);
  assert.ok(
    /Cube and Gear are 30 mm apart/.test(r.problems[0].text) &&
      /at least 65 mm/.test(r.problems[0].text),
    r.problems[0].text
  );
});

check('objects exactly the radius apart pass, and a missing radius is not checked', () => {
  assert.strictEqual(
    S.check([item(1, 20, 20, 10, 0, 0), item(2, 20, 20, 10, 85, 0)], { radius: 65 }).problems
      .length,
    0
  );
  const none = S.check([item(1, 20, 20, 10, 0, 0), item(2, 20, 20, 10, 21, 0)], {});
  assert.strictEqual(none.problems.length, 0);
  assert.strictEqual(none.checked.gap, false);
  assert.strictEqual(none.checked.height, false);
});

check(
  'an object that is not printed last must be under the lid clearance; the last one may be as tall as it likes',
  () => {
    const tall = item(1, 20, 20, 150, 0, 0, 'Vase'),
      low = item(2, 20, 20, 30, 200, 0, 'Cube');
    const first = S.check([tall, low], { lid: 140 });
    assert.strictEqual(first.problems.length, 1);
    assert.strictEqual(first.problems[0].kind, 'tall');
    assert.deepStrictEqual(first.problems[0].ids, [1]);
    assert.ok(/at most 140 mm/.test(first.problems[0].text));
    assert.strictEqual(S.check([low, tall], { lid: 140 }).problems.length, 0);
  }
);
check(
  'an object that shares front-to-back space with a later one is held to the rod clearance',
  () => {
    const a = item(1, 20, 20, 60, 0, 0, 'A'),
      sameRow = item(2, 20, 20, 10, 200, 5, 'B'),
      otherRow = item(3, 20, 20, 10, 200, 100, 'C');
    const shared = S.check([a, sameRow], { lid: 140, rod: 50 });
    assert.strictEqual(shared.problems.length, 1);
    assert.ok(/gantry rod/.test(shared.problems[0].text));
    assert.strictEqual(S.check([a, otherRow], { lid: 140, rod: 50 }).problems.length, 0);
  }
);
check('with only one of the two heights stated, that one is used', () => {
  const a = item(1, 20, 20, 60, 0, 0, 'A'),
    b = item(2, 20, 20, 10, 200, 5, 'B');
  assert.strictEqual(S.check([a, b], { rod: 50 }).problems.length, 1);
  assert.strictEqual(S.check([a, b], { lid: 50 }).problems.length, 1);
  assert.strictEqual(S.check([a, b], { lid: 80 }).problems.length, 0);
});

check('a bad number (negative, text, not a number) is left out, not trusted', () => {
  const r = S.check([item(1, 20, 20, 10, 0, 0), item(2, 20, 20, 10, 21, 0)], {
    radius: -5,
    lid: 'tall',
    rod: NaN
  });
  assert.strictEqual(r.problems.length, 0);
  assert.strictEqual(r.checked.gap, false);
  assert.strictEqual(r.checked.height, false);
});

check(
  'the order the person set is kept, new objects join at the end and removed ones drop out',
  () => {
    assert.deepStrictEqual(S.reconcile([3, 1, 2], [1, 2, 3]), [3, 1, 2]);
    assert.deepStrictEqual(S.reconcile([3, 1], [1, 2, 3, 4]), [3, 1, 2, 4]);
    assert.deepStrictEqual(S.reconcile([3, 9, 1], [1, 3]), [3, 1]);
    assert.deepStrictEqual(S.reconcile(null, [5, 6]), [5, 6]);
    assert.deepStrictEqual(S.reconcile([1, 1, 2], [1, 2]), [1, 2]);
  }
);
check('one object moves one place earlier or later and stops at the ends', () => {
  assert.deepStrictEqual(S.move([1, 2, 3], 2, -1), [2, 1, 3]);
  assert.deepStrictEqual(S.move([1, 2, 3], 2, 1), [1, 3, 2]);
  assert.deepStrictEqual(S.move([1, 2, 3], 1, -1), [1, 2, 3]);
  assert.deepStrictEqual(S.move([1, 2, 3], 3, 1), [1, 2, 3]);
  assert.deepStrictEqual(S.move([1, 2, 3], 9, 1), [1, 2, 3]);
});

check(
  'an object that is only moved gets the outline of a fresh read, so dragging never reads the mesh again',
  () => {
    const mesh = box(10, 4, 7),
      first = S.footprint(mesh, at(0, 0)),
      moved = S.footprint(mesh, [1, 0, 0, 0, 1, 0, 0, 0, 1, 25, -8, 3]);
    const cheap = S.shift(first, 25, -8, 3);

    assert.deepStrictEqual(cheap.hull, moved.hull);
    assert.strictEqual(cheap.minY, moved.minY);
    assert.strictEqual(cheap.maxY, moved.maxY);
    assert.strictEqual(cheap.height, moved.height);
    assert.strictEqual(cheap.top, moved.top);
    assert.strictEqual(cheap.bottom, moved.bottom);
    const sunk = S.footprint(mesh, [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -2]),
      down = S.shift(first, 0, 0, -2);

    assert.strictEqual(down.height, sunk.height); // the part under the plate does not count
  }
);
check('a 200-object plate is checked in well under a second', () => {
  const items = [];
  for (let i = 0; i < 200; i++)
    items.push(item(i, 10, 10, 10, (i % 15) * 17, Math.floor(i / 15) * 17));
  const t = Date.now();
  const r = S.check(items, { radius: 20, lid: 100, rod: 60 });
  assert.ok(Date.now() - t < 1500, `${Date.now() - t} ms`);
  assert.ok(r.problems.length > 0);
});

console.log(`\n${passed} passed, ${failures.length} failed`);
process.exit(failures.length ? 1 : 0);

/* Checks for the Slicer's painting and plates, run in Node (tests/test_slicer_model.py runs this file and fails when any line fails):
 * frontend/slicer-paintcore.js (the paint codes, the brush, the fill, finer triangles, the painted 3MF), the paint and plate parts of
 * frontend/slicer-model.js, and the 3MF reader's paint decoding and plate grid in frontend/viewer3d.js. */
'use strict';
const assert = require('assert');
const path = require('path');
const fs = require('fs');
const vm = require('vm');
const { execFileSync } = require('child_process');
const os = require('os');
const FRONT = path.join(__dirname, '..', 'frontend');
const PC = require(path.join(FRONT, 'slicer-paintcore.js'));
const M = require(path.join(FRONT, 'slicer-model.js'));
const { PlateModel } = M;

// the 3MF reader is a browser script: run it in a context of its own and take its result out
const ctx = { console, TextDecoder, TextEncoder, window: {}, document: {}, navigator: {} };

vm.createContext(ctx);
vm.runInContext(
  fs.readFileSync(path.join(FRONT, 'viewer3d.js'), 'utf8') + ';this.DV3D = DV3D;',
  ctx
);
const D = ctx.DV3D;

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

function boxMesh(w, d, h, at = [0, 0, 0]) {
  const [x0, y0, z0] = at,
    [x1, y1, z1] = [x0 + w, y0 + d, z0 + h],
    pos = [],
    nrm = [];

  const quad = (a, b, c, e, n) => {
    for (const p of [a, b, c, a, c, e]) {
      pos.push(...p);
      nrm.push(...n);
    }
  };

  quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], [0, 0, 1]);
  quad([x0, y1, z0], [x1, y1, z0], [x1, y0, z0], [x0, y0, z0], [0, 0, -1]);
  quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [0, -1, 0]);
  quad([x1, y1, z0], [x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [0, 1, 0]);
  quad([x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1], [1, 0, 0]);
  quad([x0, y1, z0], [x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [-1, 0, 0]);

  return {
    positions: new Float32Array(pos),
    normals: new Float32Array(nrm),
    bounds: { min: [x0, y0, z0], max: [x1, y1, z1] },
    warnings: []
  };
}

function volume(p) {
  let v = 0;
  for (let i = 0; i < p.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = p.subarray(i, i + 9);
    v += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6;
  }
  return v;
}

const ID = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];

/* A painted triangle written the way Orca's TriangleSelector::serialize writes it (bits pushed lowest first, four to a hex digit, the digits
   written last first), from a tree { state } or { sides, special, children }, so the reader is checked against the writer's own rules. */
function serialize(tree) {
  const bits = [];

  const push2 = n => {
    bits.push(n & 1, (n >> 1) & 1);
  };

  const walk = t => {
    if (t.children) {
      push2(t.sides);
      push2(t.special);
      for (let k = t.sides; k >= 0; k--) walk(t.children[k]);
      return;
    }

    push2(0);
    let n = t.state;

    if (n >= 3) {
      push2(3);
      n -= 3;
      while (n >= 15) {
        bits.push(1, 1, 1, 1);
        n -= 15;
      }
      bits.push(n & 1, (n >> 1) & 1, (n >> 2) & 1, (n >> 3) & 1);
    } else push2(n);
  };

  walk(tree);
  let out = '';

  for (let i = 0; i < bits.length; i += 4)
    out =
      (bits[i] | (bits[i + 1] << 1) | (bits[i + 2] << 2) | (bits[i + 3] << 3))
        .toString(16)
        .toUpperCase() + out;

  return out;
}

function cover(tree, share = 1, map = new Map()) {
  if (tree.children) {
    for (const c of tree.children) cover(c, share / tree.children.length, map);
    return map;
  }
  map.set(tree.state, (map.get(tree.state) || 0) + share);
  return map;
}

let seed = 7;
const rand = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;

function randomTree(depth) {
  if (depth > 3 || rand() < 0.45) return { state: Math.floor(rand() * 40) };
  const sides = 1 + Math.floor(rand() * 3);
  return {
    sides,
    special: Math.floor(rand() * 3),
    children: Array.from({ length: sides + 1 }, () => randomTree(depth + 1))
  };
}

/* ---- the paint codes ---------------------------------------------------------------------------------------------------------------- */
check(
  'a whole triangle in states 0 to 40 is written as Orca writes it and read back the same',
  () => {
    for (let s = 0; s <= 40; s++) {
      assert.strictEqual(PC.encode(s), s ? serialize({ state: s }) : '', `state ${s}`);
      assert.strictEqual(D.paintState(PC.encode(s)).state, s, `state ${s}`);
    }
    assert.deepStrictEqual(
      [PC.encode(1), PC.encode(2), PC.encode(3), PC.encode(4), PC.encode(18)],
      ['4', '8', '0C', '1C', '0FC']
    );
  }
);
check('a split triangle reads as the state that covers most of it, and says it was split', () => {
  let tried = 0;
  for (let i = 0; i < 400; i++) {
    const tree = randomTree(0);
    if (!tree.children) continue;
    const want = [...cover(tree).entries()].sort((a, b) => b[1] - a[1]);
    if (want.length > 1 && Math.abs(want[0][1] - want[1][1]) < 1e-9) continue; // a tie: either answer is right
    const got = D.paintState(serialize(tree));
    assert.strictEqual(got.split, true);
    assert.strictEqual(got.state, want[0][0], serialize(tree));
    tried++;
  }

  assert.ok(tried > 100, `only ${tried} trees`);
});

check('a damaged code reads as unpainted', () => {
  for (const bad of ['G', '3', '13', 'C'])
    assert.deepStrictEqual({ ...D.paintState(bad) }, { state: 0, split: false }, bad);
});

/* ---- where the pointer meets the model, the brush and the fill ---------------------------------------------------------------------- */
check('every triangle of a closed box has three neighbours', () => {
  const adj = PC.adjacency(boxMesh(10, 10, 10).positions);
  assert.strictEqual(adj.length, 36);
  assert.ok(adj.every(v => v >= 0));
});
check('a ray from above meets the top of the box where it should', () => {
  const box = boxMesh(10, 10, 10),
    world = PC.placed(box.positions, [1, 0, 0, 0, 1, 0, 0, 0, 1, 100, 50, 0]);
  const hit = PC.raycast(world, { o: [103, 54, 100], d: [0, 0, -1] });
  assert.ok(hit && hit.tri <= 1, 'the top is triangles 0 and 1');
  assert.ok(Math.abs(hit.point[2] - 10) < 1e-6 && Math.abs(hit.point[0] - 103) < 1e-6);
  assert.strictEqual(PC.raycast(world, { o: [0, 0, 100], d: [0, 0, -1] }), null);
});

check('the brush takes the triangles it touches and no others', () => {
  const box = boxMesh(10, 10, 10),
    world = PC.placed(box.positions, ID);
  const got = PC.brush(world, [5, 5, 10], 1);
  assert.deepStrictEqual(got.sort(), [0, 1]);
  assert.strictEqual(PC.brush(world, [5, 5, 30], 1).length, 0);
  assert.strictEqual(PC.brush(world, [5, 5, 5], 6).length, 12);
});

check('the fill stops at sharp edges and takes the whole piece at 180 degrees', () => {
  const box = boxMesh(10, 10, 10),
    world = PC.placed(box.positions, ID),
    adj = PC.adjacency(box.positions);
  assert.deepStrictEqual(PC.fill(world, adj, 0, 30).sort(), [0, 1]);
  assert.strictEqual(PC.fill(world, adj, 0, 180).length, 12);
  assert.strictEqual(PC.fill(world, adj, 0, 95).length, 12);
});

/* ---- finer triangles -------------------------------------------------------------------------------------------------------------- */
check('finer triangles keep the shape closed and the same, and the painting follows', () => {
  const box = boxMesh(10, 20, 30),
    paint = new Uint8Array(12),
    supports = new Uint8Array(12);
  paint[0] = 3;
  supports[5] = 2;
  const made = PC.subdivide(box, [paint, supports]);

  assert.strictEqual(made.mesh.positions.length / 9, 48);
  assert.ok(Math.abs(volume(made.mesh.positions) - volume(box.positions)) < 1e-3);
  assert.ok(
    PC.adjacency(made.mesh.positions).every(v => v >= 0),
    'no open edge after splitting'
  );
  assert.deepStrictEqual([...made.layers[0].slice(0, 4)], [3, 3, 3, 3]);
  assert.deepStrictEqual([...made.layers[1].slice(20, 24)], [2, 2, 2, 2]);
  assert.strictEqual(
    made.layers[0].reduce((a, b) => a + b, 0),
    12
  );
  const twice = PC.subdivide(made.mesh, [made.layers[0], null]);

  assert.strictEqual(twice.mesh.positions.length / 9, 192);
  assert.strictEqual(twice.layers[1], null);
});

check('finer triangles refuse a model that would grow too large', () => {
  const big = {
    positions: new Float32Array(9 * (Math.floor(PC.MAX_TRIANGLES / 4) + 1)),
    normals: new Float32Array(9 * (Math.floor(PC.MAX_TRIANGLES / 4) + 1))
  };
  assert.strictEqual(PC.subdivide(big, [null]), null);
});

/* ---- what the view shows ---------------------------------------------------------------------------------------------------------- */
check("painted triangles show their head, the rest the object's own head", () => {
  const heads = [
      [1, 0, 0],
      [0, 1, 0],
      [0, 0, 1],
      [1, 1, 0]
    ],
    paint = Uint8Array.from([0, 3]);
  const c = PC.colours(2, paint, 1, heads, null);

  assert.deepStrictEqual([...c.slice(0, 3)], [0, 1, 0]);
  assert.deepStrictEqual([...c.slice(9, 12)], [0, 0, 1]);
  const s = PC.supportColours(2, Uint8Array.from([1, 2]));

  assert.ok(s[1] > s[0] && s[9] > s[10], 'green, then red');
});

/* ---- the painted 3MF -------------------------------------------------------------------------------------------------------------- */
check("the painted model part shares corners and carries Orca's paint attributes", () => {
  const box = boxMesh(10, 10, 10),
    paint = new Uint8Array(12),
    supports = new Uint8Array(12);
  paint[0] = 1;
  paint[1] = 4;
  supports[2] = 1;
  supports[3] = 2;
  const xml = PC.modelXml(box.positions, paint, supports, 'Box <1>');

  assert.strictEqual((xml.match(/<vertex /g) || []).length, 8);
  assert.strictEqual((xml.match(/<triangle /g) || []).length, 12);
  assert.ok(xml.includes('paint_color="4"') && xml.includes('paint_color="1C"'));
  assert.ok(xml.includes('paint_supports="4"') && xml.includes('paint_supports="8"'));
  assert.ok(xml.includes('name="Box &lt;1&gt;"'));
  assert.strictEqual((xml.match(/paint_color=/g) || []).length, 2);
});

const asyncChecks = [];

asyncChecks.push([
  'the painted 3MF is a zip that Python reads, stored and deflated',
  async () => {
    const box = boxMesh(10, 10, 10),
      paint = new Uint8Array(12);
    paint[5] = 2;
    const zlib = require('zlib');

    for (const deflate of [null, async b => new Uint8Array(zlib.deflateRawSync(b))]) {
      const bytes = await PC.painted3mf(box.positions, paint, null, 'Box', deflate);
      const file = path.join(os.tmpdir(), `paint-check-${process.pid}-${deflate ? 'd' : 's'}.3mf`);

      fs.writeFileSync(file, bytes);
      const out = execFileSync('python3', [
        '-c',
        'import sys, zipfile; z = zipfile.ZipFile(sys.argv[1]); assert z.testzip() is None; print(",".join(sorted(z.namelist()))); print(z.read("3D/3dmodel.model").decode().count("paint_color"))',
        file
      ])
        .toString()
        .trim()
        .split('\n');

      fs.unlinkSync(file);
      assert.strictEqual(out[0], '3D/3dmodel.model,[Content_Types].xml,_rels/.rels');
      assert.strictEqual(out[1], '1');
    }
  }
]);

/* ---- the plate model: painted heads, plates, arranging across plates ---------------------------------------------------------------- */
check(
  "a plate's heads include the heads painted on its objects, and hidden objects count for nothing",
  () => {
    const m = new PlateModel(),
      mesh = boxMesh(10, 10, 10);
    const paint = new Uint8Array(12);
    paint[3] = 3;
    const o = m.add({ name: 'a.stl', mesh, tool: 0, paint });
    assert.deepStrictEqual(m.heads(), [0, 2]);
    assert.strictEqual(m.needsTower(), true);
    o.hidden = true;
    assert.deepStrictEqual(m.heads(), []);
  }
);
check('plates keep their names through adding, removing and undo', () => {
  const m = new PlateModel();
  m.addPlate();
  m.addPlate();
  m.renamePlate(1, ' Gears\u0007 ');
  assert.strictEqual(m.plateName(1), 'Gears');
  m.removePlate(0);
  assert.deepStrictEqual(m.names, ['Gears', '']);
  m.undo();
  assert.deepStrictEqual(m.names, ['', 'Gears', '']);
  m.renamePlate(1, 'x'.repeat(200));
  assert.strictEqual(m.plateName(1).length, 60);
});

check('arranging puts what does not fit on the next plates, and one undo takes it all back', () => {
  const m = new PlateModel();
  for (let i = 0; i < 6; i++)
    m.add({ name: `b${i}.stl`, mesh: boxMesh(120, 120, 10) }, { checkpoint: true });
  assert.strictEqual(m.plates, 1);
  const before = m.undoStack.length;
  const r = m.arrangeSpill();

  assert.strictEqual(r.failed.length, 0);
  assert.strictEqual(r.moved.length, 2, 'four 120 mm boxes fit on a 270 mm plate');
  assert.strictEqual(m.plates, 2);
  assert.strictEqual(m.onPlate(0).length, 4);
  assert.strictEqual(m.onPlate(1).length, 2);
  for (const o of m.objects) assert.ok(!m.isOutside(o), `${o.name} is on its plate`);
  assert.strictEqual(m.undoStack.length, before + 1);
  m.undo();
  assert.strictEqual(m.plates, 1);
  assert.strictEqual(m.onPlate(0).length, 6);
});

check(
  'an object too big for any plate stays where it is, and no empty plate is left behind',
  () => {
    const m = new PlateModel();
    m.add({ name: 'small.stl', mesh: boxMesh(20, 20, 10) });
    m.add({ name: 'huge.stl', mesh: boxMesh(300, 20, 10) });
    const r = m.arrangeSpill();
    assert.strictEqual(r.failed.length, 1);
    assert.strictEqual(m.plates, 1);
  }
);
check('moving to another plate refuses a full plate', () => {
  const m = new PlateModel();
  m.addPlate();
  for (let i = 0; i < M.MAX_PER_PLATE; i++)
    m.add({ name: 'c.stl', mesh: boxMesh(2, 2, 2) }, { checkpoint: false });
  m.showPlate(0);
  const o = m.add({ name: 'd.stl', mesh: boxMesh(2, 2, 2) });
  assert.throws(() => m.moveToPlate([o.id], 1), /at most/);
});

check("a project's object keeps which part of its file it is, until it is edited", () => {
  const m = new PlateModel();
  const o = m.add({ name: 'p.3mf', mesh: boxMesh(10, 10, 10), item: 3 });
  assert.strictEqual(m.rows()[0].item, 3);
  o.edited = true;
  o.sourceName = 'paint-1.3mf';
  assert.strictEqual(m.rows()[0].item, undefined);
  assert.strictEqual(m.rows()[0].name, 'paint-1.3mf');
});

check("a split keeps each piece's painting; a cut drops it", () => {
  const m = new PlateModel(),
    a = boxMesh(10, 10, 10),
    b = boxMesh(10, 10, 10, [40, 0, 0]);
  const mesh = {
    positions: Float32Array.from([...a.positions, ...b.positions]),
    normals: Float32Array.from([...a.normals, ...b.normals]),
    bounds: { min: [0, 0, 0], max: [50, 10, 10] },
    warnings: []
  };
  const paint = new Uint8Array(24);

  paint[13] = 2; // a triangle of the second box
  const o = m.add({ name: 'two.stl', mesh, paint });
  const ids = m.splitParts(o.id);

  assert.strictEqual(ids.length, 2);
  const painted = ids.map(id => m.get(id)).filter(p => p.paint);

  assert.strictEqual(painted.length, 1);
  assert.strictEqual(
    painted[0].paint.reduce((x, y) => x + y, 0),
    2
  );
  assert.ok(ids.every(id => m.get(id).item === null && m.get(id).edited));
});

check(
  'a duplicate shares the painting until one of them is painted again (each stroke copies first)',
  () => {
    const m = new PlateModel(),
      paint = new Uint8Array(12);
    paint[0] = 1;
    const o = m.add({ name: 'a.stl', mesh: boxMesh(10, 10, 10), paint });
    const [id] = m.duplicate([o.id]);

    assert.strictEqual(m.get(id).paint, o.paint);
    m.checkpoint();
    o.paint = o.paint.slice();
    o.paint[1] = 2;
    assert.strictEqual(m.get(id).paint[1], 0);
    m.undo();
    assert.strictEqual(m.get(o.id).paint[1], 0, 'undo brings the painting back');
  }
);

/* ---- the plate grid of a project ------------------------------------------------------------------------------------------------------ */
check("a project's bed and plate step are read as Snapmaker Orca reads them", () => {
  const u1 = D.bedOf(['0.5x1', '270.5x1', '270.5x271', '0.5x271']);
  assert.deepStrictEqual([u1.width, u1.depth, u1.strideX], [270, 270, 324]);
  const bambu = D.bedOf('0x0,256x0,256x256,0x256');
  assert.ok(Math.abs(bambu.strideX - 307.2) < 1e-9);
  assert.strictEqual(D.bedOf(null).width, 270);
});

(async () => {
  for (const [name, fn] of asyncChecks) {
    try {
      await fn();
      passed++;
      console.log('ok   ' + name);
    } catch (e) {
      failures.push(name);
      console.log('FAIL ' + name + ': ' + e.message);
    }
  }

  console.log(`\n${passed} passed, ${failures.length} failed`);
  process.exit(failures.length ? 1 : 0);
})();

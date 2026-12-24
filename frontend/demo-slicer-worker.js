/* The online demo's slicer: cuts the models on the plate into layers in the visitor's browser. The installed app slices with Snapmaker Orca; a web page
 * cannot run that program, so the demo has this small one: walls, floors, roofs, straight infill, a prime tower and head changes. It adds no
 * supports, seams, bridges or painted colours, and its files say they are not for printing. The same idea as backend/sample_slicer.py.
 *
 * In:  { objects: [{ name, tool (0 to 3), positions: Float32Array of triangles where they stand on the plate }], opts, heads, changes, tower }
 * Out: { step } while it works, then { done: { gcode, preview, segments, stats } } or { error }. `preview` has the shape of
 * backend/print_preview.py's answer, so the twin and the camera draw a sliced plate like any other print. */
'use strict';
const FILAMENT = Math.PI * (1.75 / 2) ** 2,
  DENSITY = {
    PLA: 1.24,
    PETG: 1.27,
    ABS: 1.04,
    ASA: 1.07,
    TPU: 1.21,
    PC: 1.2,
    PA: 1.14,
    PET: 1.38
  };
const MAX_LAYERS = 1500,
  MAX_SEGMENTS = 60000,
  ACCEL = 8000,
  MIN_SOLID = 1.4,
  TRAVEL = 400,
  SWAP_SECONDS = 8;

/* ---- outlines ------------------------------------------------------------------------------------------ */
/* A cut point is worked out from its edge in the same direction every time, so neighbouring triangles give the same point and the loops close. */
const KEY = 8388608;
const keyOf = (x, y) => Math.round((x + 200) * 5000) * KEY + Math.round((y + 200) * 5000);
const point = k => [Math.floor(k / KEY) / 5000 - 200, (k % KEY) / 5000 - 200];

function outlines(p, zs, cuts) {
  const n = p.length / 9,
    low = new Float32Array(n),
    high = new Float32Array(n),
    order = new Uint32Array(n);
  for (let t = 0; t < n; t++) {
    const a = p[t * 9 + 2],
      b = p[t * 9 + 5],
      c = p[t * 9 + 8];
    low[t] = Math.min(a, b, c);
    high[t] = Math.max(a, b, c);
    order[t] = t;
  }

  order.sort((a, b) => low[a] - low[b]);
  const out = [];
  let active = [],
    next = 0;

  for (let l = 0; l < zs.length; l++) {
    const cut = cuts[l];
    while (next < n && low[order[next]] < cut) active.push(order[next++]);
    active = active.filter(t => high[t] > cut);
    const links = new Map();

    const link = (a, b) => {
      const had = links.get(a);
      if (had) had.push(b);
      else links.set(a, [b]);
    };

    for (const t of active) {
      let first = -1,
        second = -1;
      for (let e = 0; e < 3; e++) {
        let a = t * 9 + e * 3,
          b = t * 9 + ((e + 1) % 3) * 3;
        if (p[a + 2] < cut === p[b + 2] < cut) continue;
        if (
          p[a] > p[b] ||
          (p[a] === p[b] && (p[a + 1] > p[b + 1] || (p[a + 1] === p[b + 1] && p[a + 2] > p[b + 2])))
        )
          [a, b] = [b, a];

        const f = (cut - p[a + 2]) / (p[b + 2] - p[a + 2]),
          k = keyOf(p[a] + (p[b] - p[a]) * f, p[a + 1] + (p[b + 1] - p[a + 1]) * f);

        if (first < 0) first = k;
        else second = k;
      }

      if (first >= 0 && second >= 0 && first !== second) {
        link(first, second);
        link(second, first);
      }
    }

    out.push(join(links));
  }

  return out;
}

function join(links) {
  const loops = [],
    seen = new Set();
  for (const start of links.keys()) {
    if (seen.has(start)) continue;
    const keys = [start];
    let before = -1,
      at = start;

    seen.add(start);
    for (;;) {
      const go = links.get(at).find(k => k !== before && !seen.has(k));
      if (go === undefined) break;
      before = at;
      at = go;
      seen.add(at);
      keys.push(at);
    }

    let loop = keys.map(point);
    const a = loop[0],
      b = loop[loop.length - 1];

    if (
      loop.length < 3 ||
      (!links.get(at).includes(start) && Math.hypot(a[0] - b[0], a[1] - b[1]) > 1)
    )
      continue; // open: the model has a hole there

    loop = tidy(loop);
    if (loop.length >= 3 && Math.abs(area(loop)) > 0.3) loops.push(loop);
  }

  return loops;
}

/* Drops points closer than a quarter of a millimetre to the last one kept, then points on a straight run. */
function tidy(loop) {
  const kept = [loop[0]];
  for (const p of loop) {
    const q = kept[kept.length - 1];
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) >= 0.25) kept.push(p);
  }
  const out = [];

  kept.forEach((p, i) => {
    const a = out.length ? out[out.length - 1] : kept[kept.length - 1],
      b = kept[(i + 1) % kept.length];
    const ex = b[0] - a[0],
      ey = b[1] - a[1],
      len = Math.hypot(ex, ey);
    if (len < 1e-9 || Math.abs((p[0] - a[0]) * ey - (p[1] - a[1]) * ex) / len > 0.012) out.push(p);
  });

  return out;
}

function area(loop) {
  let s = 0;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++)
    s += loop[j][0] * loop[i][1] - loop[i][0] * loop[j][1];
  return s / 2;
}

function inside(x, y, loops) {
  let hit = false;
  for (const loop of loops) {
    for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
      const [x1, y1] = loop[j],
        [x2, y2] = loop[i];
      if (y1 > y !== y2 > y && x < x1 + ((y - y1) * (x2 - x1)) / (y2 - y1)) hit = !hit;
    }
  }

  return hit;
}

/* Which side of a loop is plastic: +1 to the left of its direction, -1 to the right. */
function sideOf(loop, loops) {
  const [a, b] = loop,
    ex = b[0] - a[0],
    ey = b[1] - a[1],
    len = Math.hypot(ex, ey) || 1;
  return inside((a[0] + b[0]) / 2 - (ey / len) * 0.05, (a[1] + b[1]) / 2 + (ex / len) * 0.05, loops)
    ? 1
    : -1;
}

/* A loop moved d into the plastic. Where the part is too thin for it, the pieces that would turn back on themselves are left out. */
function inset(loop, side, d) {
  const n = loop.length,
    moved = [],
    left = (a, b) => {
      const ex = b[0] - a[0],
        ey = b[1] - a[1],
        m = Math.hypot(ex, ey) || 1;
      return [-ey / m, ex / m];
    };

  for (let i = 0; i < n; i++) {
    const p = loop[i],
      n1 = left(loop[(i + n - 1) % n], p),
      n2 = left(p, loop[(i + 1) % n]);
    let nx = n1[0] + n2[0],
      ny = n1[1] + n2[1],
      m = Math.hypot(nx, ny);

    if (m < 1e-6) {
      [nx, ny] = n1;
      m = 1;
    }
    nx /= m;
    ny /= m;
    const c = Math.max(0.5, nx * n1[0] + ny * n1[1]);

    moved.push([p[0] + (side * nx * d) / c, p[1] + (side * ny * d) / c]);
  }

  const out = moved.filter((q, i) => {
    const j = (i + 1) % n,
      k = (i + n - 1) % n;
    const ahead =
      (moved[j][0] - q[0]) * (loop[j][0] - loop[i][0]) +
      (moved[j][1] - q[1]) * (loop[j][1] - loop[i][1]);
    const behind =
      (q[0] - moved[k][0]) * (loop[i][0] - loop[k][0]) +
      (q[1] - moved[k][1]) * (loop[i][1] - loop[k][1]);
    return ahead > 0 || behind > 0;
  });

  return out.length >= 3 && Math.abs(area(out)) > 0.2 && area(out) > 0 === area(loop) > 0
    ? out
    : null;
}

/* ---- infill: straight lines, worked out as spans along each line ---------------------------------------- */
function crossings(loops, angle, step) {
  const c = Math.cos(angle),
    s = Math.sin(angle),
    lines = new Map();
  for (const loop of loops) {
    for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
      const x1 = loop[j][0] * c + loop[j][1] * s,
        y1 = -loop[j][0] * s + loop[j][1] * c,
        x2 = loop[i][0] * c + loop[i][1] * s,
        y2 = -loop[i][0] * s + loop[i][1] * c;
      if (y1 === y2) continue;
      for (
        let k = Math.ceil(Math.min(y1, y2) / step), top = Math.max(y1, y2);
        k * step < top;
        k++
      ) {
        const at = x1 + ((k * step - y1) * (x2 - x1)) / (y2 - y1),
          row = lines.get(k);
        if (row) row.push(at);
        else lines.set(k, [at]);
      }
    }
  }

  const spans = new Map();

  for (const [k, row] of lines) {
    row.sort((a, b) => a - b);
    const out = [];
    for (let i = 0; i + 1 < row.length; i += 2) out.push([row[i], row[i + 1]]);
    spans.set(k, out);
  }

  return spans;
}

function common(a, b) {
  const out = [];
  for (let i = 0, j = 0; i < a.length && j < b.length;) {
    const lo = Math.max(a[i][0], b[j][0]),
      hi = Math.min(a[i][1], b[j][1]);
    if (lo < hi) out.push([lo, hi]);
    if (a[i][1] < b[j][1]) i++;
    else j++;
  }

  return out;
}

function without(a, b) {
  const out = [];
  for (const [lo, hi] of a) {
    let at = lo;
    for (const [l, h] of b) {
      if (h <= at || l >= hi) continue;
      if (l > at) out.push([at, l]);
      at = Math.max(at, h);
    }

    if (at < hi) out.push([at, hi]);
  }

  return out;
}

/* ---- the file and what the app draws from it ------------------------------------------------------------ */
class File {
  constructor(head) {
    this.text = head;
    this.bytes = head.reduce((n, l) => n + l.length + 1, 0);
    this.x = 5;
    this.y = 5;
    this.z = 0;
    this.t = 0;
    this.nominal = 0;
    this.tool = -1;
    this.feature = '';
    this.path = null;
    this.swaps = 0;
    this.mm = [0, 0, 0, 0];
    this.track = [];
    this.last = [0, 0, 0, 0, 0];
    this.runs = [];
    this.marks = [];
    this.tools = {};
    this.points = 0;
    this.kinds = { wall: 0, fill: 0, tower: 0 };
    this.segments = [];
    this.names = ['Unspecified'];
    this.moves = 0;
    this.lo = [Infinity, Infinity];
    this.hi = [-Infinity, -Infinity];
    this.layer = 0;
    this.object = -1;
  }
  line(s) {
    this.text.push(s);
    this.bytes += s.length + 1;
  }
  time(dist, v) {
    const ramp = (v * v) / ACCEL;
    this.t += dist > ramp ? dist / v + v / ACCEL : 2 * Math.sqrt(dist / ACCEL);
    this.nominal += dist / v;
  }
  step() {
    const now = [
      this.bytes,
      Math.round(this.nominal * 1000),
      Math.round(this.x * 100),
      Math.round(this.y * 100),
      Math.round(this.z * 100)
    ];
    for (let i = 0; i < 5; i++) this.track.push(now[i] - this.last[i]);
    this.last = now;
  }
  as(name) {
    if (name !== this.feature) {
      this.line(';TYPE:' + name);
      this.feature = name;
      if (!this.names.includes(name)) this.names.push(name);
    }
  }
  use(t, first) {
    if (t === this.tool) return;
    if (this.tool >= 0) {
      this.t += SWAP_SECONDS;
      this.swaps++;
    }
    this.line('T' + t);
    if (!first) this.marks.push([this.bytes, Math.round(this.nominal * 1000), t]);
    this.tool = t;
    this.feature = '';
  }
  keep(x, y, z, on, v) {
    this.moves++;
    if (this.segments.length < MAX_SEGMENTS)
      this.segments.push(
        [
          this.x,
          this.y,
          this.z,
          x,
          y,
          z,
          this.tool,
          on ? 1 : 0,
          v,
          this.layer,
          this.text.length,
          this.names.indexOf(this.feature)
        ].map(n => Math.round(n * 100) / 100)
      );
  }
  go(x, y, z = this.z) {
    const d = Math.hypot(x - this.x, y - this.y, z - this.z);
    if (d < 0.01) return;
    this.path = null;
    this.keep(x, y, z, false, TRAVEL);
    this.time(d, TRAVEL);
    this.line(
      `G0 X${x.toFixed(2)} Y${y.toFixed(2)}${z !== this.z ? ' Z' + z.toFixed(2) : ''} F${TRAVEL * 60}`
    );
    this.x = x;
    this.y = y;
    this.z = z;
    this.step();
  }
  lay(x, y, v, w, h, kind) {
    const d = Math.hypot(x - this.x, y - this.y);
    if (d < 0.01) return;
    const e = (d * w * h) / FILAMENT,
      from = Math.round(this.nominal * 1000);

    if (!this.path || this.path.kind !== kind) {
      const set =
        this.tools['T' + this.tool] ||
        (this.tools['T' + this.tool] = { walls: [], fill: [], walls_t: [], fill_t: [] });
      const name = kind === 'wall' ? 'walls' : kind;

      if (!set[name]) {
        set[name] = [];
        set[name + '_t'] = [];
      }
      this.path = {
        kind,
        at: [this.layer, this.object, Math.round(this.x * 100), Math.round(this.y * 100)],
        times: [from],
        x: Math.round(this.x * 100),
        y: Math.round(this.y * 100),
        t: from
      };
      set[name].push(this.path.at);
      set[name + '_t'].push(this.path.times);
      this.points++;
      this.kinds[kind]++;
    }

    this.keep(x, y, this.z, true, v);
    this.time(d, v);
    this.mm[this.tool] += e;
    this.line(`G1 X${x.toFixed(2)} Y${y.toFixed(2)} E${e.toFixed(5)} F${Math.round(v * 60)}`);
    this.x = x;
    this.y = y;
    this.lo = [Math.min(this.lo[0], x), Math.min(this.lo[1], y)];
    this.hi = [Math.max(this.hi[0], x), Math.max(this.hi[1], y)];
    const p = this.path,
      ix = Math.round(x * 100),
      iy = Math.round(y * 100),
      it = Math.round(this.nominal * 1000);

    p.at.push(ix - p.x, iy - p.y);
    p.times.push(it - p.t);
    p.x = ix;
    p.y = iy;
    p.t = it;
    this.points++;
    this.kinds[kind]++;
    const run = this.runs[this.runs.length - 1];

    if (run && from - run[1] <= 30) run[1] = it;
    else this.runs.push([from, it]);
    this.step();
  }
  loop(pts, v, w, h, kind = 'wall') {
    let s = 0;
    pts.forEach((p, i) => {
      if (p[1] < pts[s][1] || (p[1] === pts[s][1] && p[0] < pts[s][0])) s = i;
    });
    this.go(pts[s][0], pts[s][1]);
    for (let i = 1; i <= pts.length; i++) {
      const p = pts[(s + i) % pts.length];
      this.lay(p[0], p[1], v, w, h, kind);
    }
  }
}

const clock = s => {
  const m = Math.round(s / 60);
  return m >= 60
    ? `${Math.floor(m / 60)}h ${m % 60}m`
    : `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
};

function slice({ objects, opts, heads, changes, tower }) {
  const say = step => self.postMessage({ step });
  const { layer, first, walls, density, top, bottom, width, speed } = opts;
  let height = 0;

  for (const o of objects)
    for (let i = 2; i < o.positions.length; i += 3) height = Math.max(height, o.positions[i]);
  const zs = [],
    cuts = [];

  for (
    let z = first, h = first;
    z <= height + layer * 0.5 && zs.length <= MAX_LAYERS;
    h = layer, z = Math.round((z + layer) * 1000) / 1000
  ) {
    zs.push(z);
    cuts.push(Math.min(z - h / 2, height - 1e-3));
  }

  if (!zs.length) throw new Error('The models on this plate are flatter than one layer.');
  if (zs.length > MAX_LAYERS)
    throw new Error(`That is more than ${MAX_LAYERS} layers. Choose a thicker layer.`);

  const stands = objects.map((o, i) => {
    say(`Slicing with the demo's own slicer: ${o.name} (${i + 1} of ${objects.length})`);
    const layers = outlines(o.positions, zs, cuts);
    return { name: o.name, tool: o.tool, layers, spans: layers.map(() => []) };
  });

  objects.length = 0;
  if (!stands.some(o => o.layers.some(l => l.length)))
    throw new Error('No closed shape was found in these models, so there is nothing to print.');

  const angle = l => ((l % 2 ? -1 : 1) * Math.PI) / 4;

  const spansOf = (o, l, a) =>
    l < 0 || l >= zs.length
      ? null
      : o.spans[l][a] ||
        (o.spans[l][a] = crossings(o.layers[l], a ? -Math.PI / 4 : Math.PI / 4, width));

  const forced = z => {
    let t = null;
    for (const c of changes) if (c.kind === 'head' && z > c.z - 1e-6) t = c.head - 1;
    return t;
  };

  const plan = zs.map(z => stands.map(o => forced(z) ?? o.tool));
  const used = [
    ...new Set(plan.flatMap((row, l) => row.filter((_, i) => stands[i].layers[l].length)))
  ].sort();
  let towerTop = -1;
  let before = used[0];

  plan.forEach((row, l) => {
    const here = new Set(row.filter((_, i) => stands[i].layers[l].length));
    if (here.size > 1 || (here.size && !here.has(before))) towerTop = l;
    if (here.size) before = [...here].pop();
  });
  const withTower = tower.on && used.length > 1 && towerTop >= 0;

  const hex = t => heads[t].hex.toUpperCase(),
    headList = Array.from({ length: used[used.length - 1] + 1 }, (_, t) => t);

  const safe = s =>
    String(s)
      .replace(/[^\x20-\x7e]/g, '_')
      .replace(/;/g, ',')
      .slice(0, 80);

  const f = new File([]);

  say("Slicing with the demo's own slicer: writing the layers");
  f.line(';LAYER_CHANGE');
  const bands = [],
    pauses = [];

  zs.forEach((z, l) => {
    const h = l ? layer : first,
      slow = l ? 0 : speed.first;
    if (l) f.line(';LAYER_CHANGE');
    f.line(`;Z:${z.toFixed(2)}`);
    f.line(`;HEIGHT:${h}`);
    f.line(`;WIDTH:${width}`);
    f.layer = l;
    for (const c of changes)
      if (c.kind === 'pause' && z > c.z - 1e-6 && zs[l - 1] <= c.z - 1e-6) {
        f.line('M600');
        pauses.push({ layer: l + 1, z });
      }

    const rows = stands
      .map((o, i) => [o, i, plan[l][i]])
      .filter(([o]) => o.layers[l].length)
      .sort((a, b) => (b[2] === f.tool) - (a[2] === f.tool) || a[2] - b[2] || a[1] - b[1]);
    const here = [...new Set(rows.map(r => r[2]))];
    const band = bands[bands.length - 1],
      key = here.slice().sort();

    if (here.length) {
      if (band && band.key === key.join()) {
        band.to = l + 1;
        band.z1 = z;
      } else
        bands.push({
          key: key.join(),
          from: l + 1,
          to: l + 1,
          z0: l ? zs[l - 1] : 0,
          z1: z,
          tools: key.map(t => 'T' + t)
        });
    }

    let primed = false;

    const prime = () => {
      if (!withTower || l > towerTop) return;
      f.object = -1;
      f.as('Prime tower');
      const { x, y, w } = tower,
        v = slow || speed.sparse / 2,
        rings = primed ? [2.2, 2.7, 3.2] : [0, 0.45, 0.9];
      if (f.z !== z) f.go(x, y, z);
      for (const r of rings)
        f.loop(
          [
            [x + r, y + r],
            [x + w - r, y + r],
            [x + w - r, y + w - r],
            [x + r, y + w - r]
          ],
          v,
          0.5,
          h,
          'tower'
        );

      if (!primed)
        for (let k = 4; k < w - 3; k += 4) {
          f.go(x + 1.5, y + k);
          f.lay(x + w - 1.5, y + k, v, 0.5, h, 'tower');
        }

      primed = true;
    };

    rows.forEach(([o, id, t], n) => {
      const swap = t !== f.tool;
      f.use(t, !l && !n);
      if (swap || !n) prime();
      f.line(`; printing object ${safe(o.name)} id:${id} copy 0`);
      f.object = id;
      const loops = o.layers[l];
      if (f.z !== z) f.go(f.x, f.y, z);
      for (const loop of loops) {
        const side = sideOf(loop, loops);
        for (let k = walls - 1; k >= 0; k--) {
          const at = inset(loop, side, width * (k + 0.5)) || (k ? null : loop);
          if (!at) continue;
          f.as(k ? 'Inner wall' : 'Outer wall');
          f.loop(at, slow || (k ? speed.inner : speed.outer), width, h);
        }
      }

      // solid where a floor or a roof is near, sparse between
      const a = l % 2,
        mine = spansOf(o, l, a),
        trim = width * (walls + 0.1),
        c = Math.cos(angle(l)),
        s = Math.sin(angle(l)),
        groups = { bottom: [], solid: [], top: [], sparse: [] };
      const every = density >= 0.99 ? 1 : density > 0 ? Math.max(1, Math.round(1 / density)) : 0;

      for (const [k, spans] of [...mine].sort((p, q) => p[0] - q[0])) {
        const under = l ? spansOf(o, l - 1, a).get(k) || [] : [],
          over = l + 1 < zs.length ? spansOf(o, l + 1, a).get(k) || [] : [];
        let deep = spans;

        for (let d = 1; d <= Math.max(top, bottom) && deep.length; d++) {
          if (d <= bottom) deep = common(deep, (spansOf(o, l - d, a) || new Map()).get(k) || []);
          if (d <= top) deep = common(deep, (spansOf(o, l + d, a) || new Map()).get(k) || []);
        }

        const put = (list, spanned) => {
          for (const [lo, hi] of spanned) if (hi - lo > 0.5) list.push([lo, hi, k * width]);
        };

        const wide = rows => rows.filter(([lo, hi]) => hi - lo > MIN_SOLID); // a sliver left open by a leaning wall is covered by the wall itself
        const room = spans.map(([lo, hi]) => [lo + trim, hi - trim]).filter(([lo, hi]) => hi > lo);
        const solid = wide(without(room, deep)),
          floor = bottom ? wide(without(solid, under)) : [],
          roof = top ? wide(without(without(solid, floor), over)) : [];

        put(groups.bottom, floor);
        put(groups.top, roof);
        put(groups.solid, without(without(solid, floor), roof));
        if (every && k % every === 0) put(groups.sparse, without(room, solid));
      }

      const words = {
        bottom: ['Bottom surface', speed.solid],
        solid: ['Internal solid infill', speed.solid],
        top: ['Top surface', speed.top],
        sparse: ['Sparse infill', speed.sparse]
      };

      for (const g of ['bottom', 'solid', 'sparse', 'top']) {
        if (!groups[g].length) continue;
        f.as(words[g][0]);
        groups[g].forEach(([lo, hi, y], i) => {
          const from = i % 2 ? hi : lo,
            to = i % 2 ? lo : hi;
          f.go(from * c - y * s, from * s + y * c);
          f.lay(to * c - y * s, to * s + y * c, slow || words[g][1], width, h, 'fill');
        });
      }

      f.line(`; stop printing object ${safe(o.name)} id:${id} copy 0`);
      f.object = -1;
      for (const old of [l - Math.max(top, bottom) - 1]) if (old >= 0) o.spans[old] = null;
    });

    if (l % 40 === 39) say(`Slicing with the demo's own slicer: layer ${l + 1} of ${zs.length}`);
  });

  if (f.points > 1500000)
    throw new Error(
      'This plate has more moves than a browser tab can hold. Use a thicker layer or fewer copies.'
    );

  const grams = f.mm.map(
      (mm, t) => ((mm * FILAMENT) / 1000) * (DENSITY[heads[t].material] || 1.24)
    ),
    total = grams.reduce((a, b) => a + b, 0);
  const col = fn => headList.map(fn),
    list = zs.length;
  const head = [
    '; Sliced in the browser by the Deja Vu1 online demo. Not for printing.',
    '; The installed app slices with Snapmaker Orca. This file has no supports, seams or start-up moves.',
    '; HEADER_BLOCK_START',
    `; estimated printing time (normal mode) = ${clock(f.t)}`,
    `; total filament used [g] = ${total.toFixed(2)}`,
    `; filament used [g] = ${col(t => grams[t].toFixed(2)).join(', ')}`,
    `; filament used [mm] = ${col(t => f.mm[t].toFixed(2)).join(', ')}`,
    `; total layer number: ${list}`,
    `; filament_colour = ${col(hex).join(';')}`,
    `; filament_type = ${col(t => heads[t].material).join(';')}`,
    `; layer_height = ${layer}`,
    `; wall_loops = ${walls}`,
    `; sparse_infill_density = ${Math.round(density * 100)}%`,
    '; printer_model = Snapmaker U1',
    '; HEADER_BLOCK_END',
    'M83',
    'G90'
  ];
  const extra = head.reduce((n, s) => n + s.length + 1, 0);

  for (const m of f.marks) m[0] += extra;
  if (f.track.length) f.track[0] += extra;
  const runs = [];
  let last = 0;

  for (const [a, b] of f.runs) {
    runs.push(a - last, b - a);
    last = b;
  }
  const text = head.concat(f.text, ['; the end', '']).join('\n');
  const colour = {
    band_count: bands.length,
    bands: bands.map(({ key, ...b }) => (void key, b)),
    kind: used.length < 2 ? 'one' : bands.some(b => b.tools.length > 1) ? 'mixed' : 'by_height',
    layers: list,
    pauses,
    tool_changes: f.swaps,
    tools: used.map(t => 'T' + t),
    truncated: false
  };

  return {
    gcode: text,
    segments: {
      segments: f.segments,
      total_segments: f.moves,
      downsampled: f.moves > f.segments.length,
      feature_names: f.names,
      markers: [],
      markers_capped: false,
      layer_table: zs.map((z, i) => ({ index: i, z, line: 1 }))
    },
    preview: {
      colour,
      file_colours: col(hex),
      kinds: f.kinds,
      layers: zs.map((z, i) => ({ z, h: i ? layer : first })),
      objects: stands.map(o => o.name),
      points: f.points,
      simplified: false,
      source: 'sample',
      tagged: true,
      unit_mm: 0.01,
      tools: f.tools,
      connected: false,
      demo: true,
      timeline: {
        bytes: text.length,
        seconds: Math.round(f.nominal * 100) / 100,
        track: f.track,
        keyframes: f.track.length / 5,
        step_s: 0,
        tools: f.marks,
        first_extrusion_s: f.runs.length ? f.runs[0][0] / 1000 : null,
        extrusion: runs,
        nominal: true
      }
    },
    stats: {
      layers: list,
      hours: f.t / 3600,
      grams,
      total,
      mm: f.mm,
      used,
      swaps: f.swaps,
      lo: f.lo,
      hi: f.hi,
      height: zs[list - 1],
      tower: withTower,
      objects: stands
        .map(o => {
          const pts = o.layers.flat(2),
            x = pts.map(p => p[0]),
            y = pts.map(p => p[1]),
            min = a => a.reduce((m, v) => Math.min(m, v), Infinity),
            max = a => a.reduce((m, v) => Math.max(m, v), -Infinity);

          return pts.length ? { name: o.name, box: [min(x), min(y), max(x), max(y)] } : null;
        })
        .filter(Boolean)
    }
  };
}

self.onmessage = e => {
  try {
    self.postMessage({ done: slice(e.data) });
  } catch (err) {
    self.postMessage({ error: String((err && err.message) || err) });
  }
};

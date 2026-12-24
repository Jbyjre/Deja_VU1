/* Printing one object at a time: the geometry behind the Print order card. No graphics and no network, so Node can test it alone
 * (tests/slicer_sequence_check.js, run by tests/test_slicer_sequence.py).
 *
 * The slicing engine checks this itself when it slices (its own rule: every object's outline grown by half the extruder clearance radius must not touch
 * another's, and every object but the last must be lower than the printer's clearance height). This file asks the same two questions earlier, on the
 * plate, so the person sees which object is too close or too tall and can move it before waiting for a slice to fail. The numbers it uses come from the
 * printer settings in the slicing engine, or from what the person typed after measuring their own printer. It never invents one: a number that is
 * missing is left out of the check and the check says so.
 *
 * Objects are given in print order, each as { id, name, hull, minY, maxY, height }; `hull` is the convex outline on the plate (millimetres). */
'use strict';
(function (root) {
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);

  /* The convex outline of some points (Andrew's monotone chain), counter-clockwise. Points are rounded to 0.01 mm first, so a mesh of a million
     vertices comes down to a few thousand distinct ones before it is sorted. */
  function hull(points) {
    const seen = new Map();
    for (const p of points) {
      const k = Math.round(p[0] * 100) + ',' + Math.round(p[1] * 100);
      if (!seen.has(k)) seen.set(k, [p[0], p[1]]);
    }
    const p = [...seen.values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    if (p.length < 3) return p;
    const lo = [],
      up = [];

    for (const q of p) {
      while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop();
      lo.push(q);
    }
    for (let i = p.length - 1; i >= 0; i--) {
      const q = p[i];
      while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop();
      up.push(q);
    }

    lo.pop();
    up.pop();

    return lo.concat(up);
  }

  /* The outline on the plate of a mesh (flat positions) standing where a 12-number transform puts it (3 rows of turn and scale, then the move). */
  function footprint(positions, m) {
    const pts = [];
    let lo = Infinity,
      hi = -Infinity,
      top = -Infinity,
      bottom = Infinity;

    for (let i = 0; i < positions.length; i += 3) {
      const x = positions[i],
        y = positions[i + 1],
        z = positions[i + 2];
      const wx = x * m[0] + y * m[3] + z * m[6] + m[9],
        wy = x * m[1] + y * m[4] + z * m[7] + m[10],
        wz = x * m[2] + y * m[5] + z * m[8] + m[11];
      pts.push([wx, wy]);
      if (wy < lo) lo = wy;
      if (wy > hi) hi = wy;
      if (wz > top) top = wz;
      if (wz < bottom) bottom = wz;
    }

    return {
      hull: hull(pts),
      minY: lo,
      maxY: hi,
      top,
      bottom,
      height: Math.max(0, top - Math.max(0, bottom))
    };
  }

  /* The same outline after the object is only moved (no turn, no scale): worked out from the first one, so dragging a big model costs nothing. */
  function shift(fp, dx, dy, dz) {
    const top = fp.top + dz,
      bottom = fp.bottom + dz;
    return {
      hull: fp.hull.map(p => [p[0] + dx, p[1] + dy]),
      minY: fp.minY + dy,
      maxY: fp.maxY + dy,
      top,
      bottom,
      height: Math.max(0, top - Math.max(0, bottom))
    };
  }

  const segPoint = (p, a, b) => {
    const dx = b[0] - a[0],
      dy = b[1] - a[1],
      len2 = dx * dx + dy * dy;
    const t = len2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2)) : 0;
    return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
  };

  /* True when no line separates two convex outlines (they overlap or touch). */
  function overlaps(A, B) {
    for (const poly of [A, B]) {
      for (let i = 0; i < poly.length; i++) {
        const a = poly[i],
          b = poly[(i + 1) % poly.length],
          nx = b[1] - a[1],
          ny = a[0] - b[0];
        let aMin = Infinity,
          aMax = -Infinity,
          bMin = Infinity,
          bMax = -Infinity;

        for (const p of A) {
          const d = p[0] * nx + p[1] * ny;
          if (d < aMin) aMin = d;
          if (d > aMax) aMax = d;
        }

        for (const p of B) {
          const d = p[0] * nx + p[1] * ny;
          if (d < bMin) bMin = d;
          if (d > bMax) bMax = d;
        }

        if (aMax < bMin - 1e-9 || bMax < aMin - 1e-9) return false;
      }
    }

    return true;
  }

  /* The shortest distance between two convex outlines, 0 when they overlap. */
  function gap(A, B) {
    if (!A.length || !B.length) return Infinity;
    if (A.length >= 3 && B.length >= 3 && overlaps(A, B)) return 0;
    let best = Infinity;

    const edges = poly =>
      poly.length === 1
        ? [[poly[0], poly[0]]]
        : poly.map((p, i) => [p, poly[(i + 1) % poly.length]]);

    for (const p of A) for (const [a, b] of edges(B)) best = Math.min(best, segPoint(p, a, b));
    for (const p of B) for (const [a, b] of edges(A)) best = Math.min(best, segPoint(p, a, b));
    return best;
  }

  const num = v => (Number.isFinite(v) && v >= 0 ? v : null);
  const mm = v => (Math.round(v * 10) / 10).toString().replace(/\.0$/, '');

  /* What is wrong with printing these objects in this order. `clearance` is { radius, lid, rod } in millimetres; a missing one is not checked.
     Returns { problems: [{ kind, ids, text }], checked: { gap, height } } where `checked` says which of the two checks had a number to use. */
  function check(items, clearance) {
    const c = clearance || {},
      radius = num(c.radius),
      lid = num(c.lid),
      rod = num(c.rod);
    const problems = [];

    if (radius !== null && radius > 0) {
      for (let i = 0; i < items.length; i++)
        for (let j = i + 1; j < items.length; j++) {
          const g = gap(items[i].hull, items[j].hull);
          if (g < radius - 1e-6) {
            problems.push({
              kind: 'near',
              ids: [items[i].id, items[j].id],
              gap: g,
              text: `${items[i].name} and ${items[j].name} are ${mm(g)} mm apart. Objects printed one at a time need at least ${mm(radius)} mm between them, so the print head clears one while it prints the other.`
            });
          }
        }
    }

    if (lid !== null || rod !== null) {
      for (let i = 0; i < items.length - 1; i++) {
        const o = items[i],
          later = items.slice(i + 1);
        const shares = later.some(x => o.minY < x.maxY && x.minY < o.maxY);
        const limit = shares && rod !== null ? rod : lid !== null ? lid : rod;
        const why =
          shares && rod !== null
            ? 'the clearance to the gantry rod, because an object printed later shares front-to-back space with it'
            : 'the clearance to the top of the printer';

        if (limit !== null && o.height > limit + 1e-6) {
          problems.push({
            kind: 'tall',
            ids: [o.id],
            height: o.height,
            limit,
            text: `${o.name} is ${mm(o.height)} mm tall and prints before ${later[0].name}. An object that is not printed last can be at most ${mm(limit)} mm (${why}). Print it last, or print it on its own.`
          });
        }
      }
    }

    return {
      problems,
      checked: { gap: radius !== null && radius > 0, height: lid !== null || rod !== null }
    };
  }

  /* The ids in the order they will print: the order the person set first (ids that are gone are dropped), then any new object, in the order it was added. */
  function reconcile(order, ids) {
    const have = new Set(ids),
      out = [];
    for (const id of order || []) if (have.has(id) && !out.includes(id)) out.push(id);
    for (const id of ids) if (!out.includes(id)) out.push(id);
    return out;
  }

  /* Move one id one place earlier (-1) or later (+1); the order is returned unchanged at either end. */
  function move(order, id, by) {
    const i = order.indexOf(id),
      j = i + by,
      out = order.slice();
    if (i < 0 || j < 0 || j >= out.length) return out;
    out.splice(i, 1);
    out.splice(j, 0, id);
    return out;
  }

  root.SlicerSequence = { hull, footprint, shift, gap, check, reconcile, move };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.SlicerSequence;
})(typeof window !== 'undefined' ? window : globalThis);

#!/usr/bin/env node
// Bakes how much open sky each corner of the product page's phone stand sees
// (ambient occlusion, 0 to 255) into frontend/welcome-stand-shade.js.
//
//     node tools/marketing-images/stand-shade.js frontend
const fs = require('fs'),
  path = process.argv[2];
global.window = {};
eval(fs.readFileSync(path + '/welcome-stand.js', 'utf8'));
const m = window.Stand.meshOf(window.Stand.SHAPES.phone),
  n = m.pos.length / 3,
  T = m.idx.length / 3;
const tri = [];

for (let t = 0; t < T; t++) {
  const v = [0, 1, 2].map(k => {
    const i = m.idx[t * 3 + k] * 3;
    return [m.pos[i], m.pos[i + 1], m.pos[i + 2]];
  });
  const e1 = v[1].map((q, i) => q - v[0][i]),
    e2 = v[2].map((q, i) => q - v[0][i]);
  tri.push([v[0], e1, e2]);
}

let bad = 0; // winding against normals

for (let t = 0; t < T; t++) {
  const [, a, b] = tri[t],
    c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
    i = m.idx[t * 3] * 3;
  if (c[0] * m.nor[i] + c[1] * m.nor[i + 1] + c[2] * m.nor[i + 2] < -1e-6) bad++;
}

const hit = (o, d, far) => {
  if (d[1] < 0 && -o[1] / d[1] < far) return true;
  for (const [v, a, b] of tri) {
    const px = d[1] * b[2] - d[2] * b[1],
      py = d[2] * b[0] - d[0] * b[2],
      pz = d[0] * b[1] - d[1] * b[0],
      det = a[0] * px + a[1] * py + a[2] * pz;
    if (Math.abs(det) < 1e-9) continue;
    const inv = 1 / det,
      s0 = o[0] - v[0],
      s1 = o[1] - v[1],
      s2 = o[2] - v[2],
      u = (s0 * px + s1 * py + s2 * pz) * inv;
    if (u < 0 || u > 1) continue;
    const q0 = s1 * a[2] - s2 * a[1],
      q1 = s2 * a[0] - s0 * a[2],
      q2 = s0 * a[1] - s1 * a[0],
      w = (d[0] * q0 + d[1] * q1 + d[2] * q2) * inv;
    if (w < 0 || u + w > 1) continue;
    const t = (b[0] * q0 + b[1] * q1 + b[2] * q2) * inv;
    if (t > 0.05 && t < far) return true;
  }

  return false;
};

const R = 96,
  dirs = [];

for (let i = 0; i < R; i++) {
  const z = 1 - (i + 0.5) / R,
    r = Math.sqrt(1 - z * z),
    a = i * 2.399963;
  dirs.push([r * Math.cos(a), r * Math.sin(a), z]);
}

const seen = new Map(),
  out = Buffer.alloc(n);

for (let i = 0; i < n; i++) {
  const N = [m.nor[i * 3], m.nor[i * 3 + 1], m.nor[i * 3 + 2]],
    P = [m.pos[i * 3], m.pos[i * 3 + 1], m.pos[i * 3 + 2]],
    key = [...P, ...N].map(v => v.toFixed(2)).join();
  if (seen.has(key)) {
    out[i] = seen.get(key);
    continue;
  }
  const up = Math.abs(N[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
  let X = [up[1] * N[2] - up[2] * N[1], up[2] * N[0] - up[0] * N[2], up[0] * N[1] - up[1] * N[0]];
  const L = Math.hypot(...X);

  X = X.map(v => v / L);
  const Y = [N[1] * X[2] - N[2] * X[1], N[2] * X[0] - N[0] * X[2], N[0] * X[1] - N[1] * X[0]],
    o = P.map((v, k) => v + N[k] * 0.25);
  let s = 0,
    w = 0;

  for (const d of dirs) {
    const D = [0, 1, 2].map(k => X[k] * d[0] + Y[k] * d[1] + N[k] * d[2]);
    w += d[2];
    if (!hit(o, D, 90)) s += d[2];
  }

  out[i] = Math.round(255 * (0.18 + (0.82 * s) / w));
  seen.set(key, out[i]);
}

fs.writeFileSync(
  path + '/welcome-stand-shade.js',
  `/* How much open sky each corner of the phone stand sees, worked out once by tools/marketing-images/stand-shade.js: it makes the shade in its corners. */\nwindow.STAND_AO = '${out.toString('base64')}';\n`
);
console.log('corners', n, 'triangles', T, 'wrong way', bad, 'unique', seen.size);
for (const s of Object.values(window.Stand.SHAPES)) {
  const q = window.Stand.meshOf(s);
  let lo = [1e9, 1e9, 1e9],
    hi = [-1e9, -1e9, -1e9];
  q.pos.forEach((v, i) => {
    lo[i % 3] = Math.min(lo[i % 3], v);
    hi[i % 3] = Math.max(hi[i % 3], v);
  });
  console.log(
    q.pos.length / 3,
    hi.map((v, i) => (v - lo[i]).toFixed(1))
  );
}

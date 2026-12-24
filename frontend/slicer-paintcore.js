/* The Slicer's painting, the parts with no screen: Node tests them (tests/slicer_paint_check.js).
 *
 * A painted object keeps one number per triangle of its shape: for colours, 0 is the object's own head and 1 to 4 are heads T0 to T3; for
 * supports, 0 is nothing, 1 "put supports here" and 2 "never put supports here". These are the states Snapmaker Orca keeps for a triangle
 * (TriangleSelector, read in its 2.4.1 source; nothing copied), so a painted object is saved as a 3MF whose triangles carry `paint_color`
 * and `paint_supports`, the attributes Orca reads and writes, and the engine prints it as painted.
 *
 * Painting follows the model's own triangles: a large flat triangle is painted whole. "Finer triangles" splits every triangle into four
 * (the shape stays exactly the same) so a brush can paint smaller patches. */
'use strict';
(root => {
  const MAX_TRIANGLES = 1500000;

  /* ---- the code of one triangle's state ------------------------------------------------------------------------------------------ */
  /* A whole (unsplit) triangle in state n: one hex digit for n up to 2 (n times 4), else "C" followed by n - 3 in base-15 digits, F meaning
     "15 more", and the digits written from last to first. */
  function encode(state) {
    let n = state | 0;
    if (n <= 0) return '';
    if (n < 3) return (n << 2).toString(16).toUpperCase();
    const nib = [12];

    n -= 3;
    while (n >= 15) {
      nib.push(15);
      n -= 15;
    }
    nib.push(n);

    return nib
      .reverse()
      .map(v => v.toString(16).toUpperCase())
      .join('');
  }

  /* ---- the shape as triangles that share corners --------------------------------------------------------------------------------- */
  /* For each triangle, the triangles across its three edges (-1 at an open edge). Corners closer than a micron are the same corner. */
  function adjacency(positions) {
    const n = positions.length / 9,
      ids = new Int32Array(n * 3),
      corners = new Map();
    let next = 0;

    for (let i = 0; i < n * 3; i++) {
      const key =
        Math.round(positions[i * 3] * 1000) +
        ',' +
        Math.round(positions[i * 3 + 1] * 1000) +
        ',' +
        Math.round(positions[i * 3 + 2] * 1000);
      let id = corners.get(key);

      if (id === undefined) {
        id = next++;
        corners.set(key, id);
      }
      ids[i] = id;
    }

    const edges = new Map(),
      out = new Int32Array(n * 3).fill(-1);

    for (let t = 0; t < n; t++)
      for (let e = 0; e < 3; e++) {
        const a = ids[t * 3 + e],
          b = ids[t * 3 + ((e + 1) % 3)];
        if (a === b) continue;
        const key = a < b ? a * next + b : b * next + a,
          other = edges.get(key);
        if (other === undefined) edges.set(key, t * 3 + e);
        else if (other >= 0) {
          out[t * 3 + e] = Math.floor(other / 3);
          out[other] = t;
          edges.set(key, -1);
        }
      }

    return out;
  }

  /* ---- where the pointer meets the model ------------------------------------------------------------------------------------------ */
  /* The shape where it stands (no turning back of mirrored triangles: only distances are needed). */
  function placed(positions, m) {
    const out = new Float32Array(positions.length);
    for (let i = 0; i < positions.length; i += 3) {
      const x = positions[i],
        y = positions[i + 1],
        z = positions[i + 2];
      out[i] = x * m[0] + y * m[3] + z * m[6] + m[9];
      out[i + 1] = x * m[1] + y * m[4] + z * m[7] + m[10];
      out[i + 2] = x * m[2] + y * m[5] + z * m[8] + m[11];
    }

    return out;
  }

  /* The nearest triangle a ray { o, d } goes through, either side facing: { tri, t, point } or null. */
  function raycast(world, ray) {
    const [ox, oy, oz] = ray.o,
      [dx, dy, dz] = ray.d;
    let best = Infinity,
      tri = -1;

    for (let i = 0, t = 0; i < world.length; i += 9, t++) {
      const ax = world[i],
        ay = world[i + 1],
        az = world[i + 2];
      const e1x = world[i + 3] - ax,
        e1y = world[i + 4] - ay,
        e1z = world[i + 5] - az;
      const e2x = world[i + 6] - ax,
        e2y = world[i + 7] - ay,
        e2z = world[i + 8] - az;
      const px = dy * e2z - dz * e2y,
        py = dz * e2x - dx * e2z,
        pz = dx * e2y - dy * e2x;
      const det = e1x * px + e1y * py + e1z * pz;
      if (det > -1e-12 && det < 1e-12) continue;
      const inv = 1 / det,
        sx = ox - ax,
        sy = oy - ay,
        sz = oz - az;
      const u = (sx * px + sy * py + sz * pz) * inv;
      if (u < 0 || u > 1) continue;
      const qx = sy * e1z - sz * e1y,
        qy = sz * e1x - sx * e1z,
        qz = sx * e1y - sy * e1x;
      const v = (dx * qx + dy * qy + dz * qz) * inv;
      if (v < 0 || u + v > 1) continue;
      const d = (e2x * qx + e2y * qy + e2z * qz) * inv;

      if (d > 1e-9 && d < best) {
        best = d;
        tri = t;
      }
    }

    return tri < 0
      ? null
      : { tri, t: best, point: [ox + dx * best, oy + dy * best, oz + dz * best] };
  }

  /* The closest point of triangle abc to p, squared distance (Ericson, Real-Time Collision Detection, 5.1.5). */
  function distance2(w, i, p) {
    const ax = w[i],
      ay = w[i + 1],
      az = w[i + 2],
      bx = w[i + 3],
      by = w[i + 4],
      bz = w[i + 5],
      cx = w[i + 6],
      cy = w[i + 7],
      cz = w[i + 8];
    const abx = bx - ax,
      aby = by - ay,
      abz = bz - az,
      acx = cx - ax,
      acy = cy - ay,
      acz = cz - az;
    const apx = p[0] - ax,
      apy = p[1] - ay,
      apz = p[2] - az;
    const d1 = abx * apx + aby * apy + abz * apz,
      d2 = acx * apx + acy * apy + acz * apz;
    const sq = (x, y, z) => x * x + y * y + z * z;
    if (d1 <= 0 && d2 <= 0) return sq(apx, apy, apz);
    const bpx = p[0] - bx,
      bpy = p[1] - by,
      bpz = p[2] - bz;
    const d3 = abx * bpx + aby * bpy + abz * bpz,
      d4 = acx * bpx + acy * bpy + acz * bpz;
    if (d3 >= 0 && d4 <= d3) return sq(bpx, bpy, bpz);
    const vc = d1 * d4 - d3 * d2;

    if (vc <= 0 && d1 >= 0 && d3 <= 0) {
      const v = d1 / (d1 - d3);
      return sq(apx - v * abx, apy - v * aby, apz - v * abz);
    }
    const cpx = p[0] - cx,
      cpy = p[1] - cy,
      cpz = p[2] - cz;
    const d5 = abx * cpx + aby * cpy + abz * cpz,
      d6 = acx * cpx + acy * cpy + acz * cpz;
    if (d6 >= 0 && d5 <= d6) return sq(cpx, cpy, cpz);
    const vb = d5 * d2 - d1 * d6;

    if (vb <= 0 && d2 >= 0 && d6 <= 0) {
      const w2 = d2 / (d2 - d6);
      return sq(apx - w2 * acx, apy - w2 * acy, apz - w2 * acz);
    }
    const va = d3 * d6 - d5 * d4;

    if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
      const w3 = (d4 - d3) / (d4 - d3 + (d5 - d6));
      return sq(
        p[0] - (bx + w3 * (cx - bx)),
        p[1] - (by + w3 * (cy - by)),
        p[2] - (bz + w3 * (cz - bz))
      );
    }

    const den = 1 / (va + vb + vc),
      v = vb * den,
      w4 = vc * den;

    return sq(apx - abx * v - acx * w4, apy - aby * v - acy * w4, apz - abz * v - acz * w4);
  }

  /* Every triangle that the ball of `radius` mm round `centre` touches. */
  function brush(world, centre, radius) {
    const out = [],
      r2 = radius * radius,
      [x, y, z] = centre;
    for (let i = 0, t = 0; i < world.length; i += 9, t++) {
      // a quick test on the triangle's box first
      const minX = Math.min(world[i], world[i + 3], world[i + 6]),
        maxX = Math.max(world[i], world[i + 3], world[i + 6]);
      if (x < minX - radius || x > maxX + radius) continue;
      const minY = Math.min(world[i + 1], world[i + 4], world[i + 7]),
        maxY = Math.max(world[i + 1], world[i + 4], world[i + 7]);
      if (y < minY - radius || y > maxY + radius) continue;
      const minZ = Math.min(world[i + 2], world[i + 5], world[i + 8]),
        maxZ = Math.max(world[i + 2], world[i + 5], world[i + 8]);
      if (z < minZ - radius || z > maxZ + radius) continue;
      if (distance2(world, i, centre) <= r2) out.push(t);
    }

    return out;
  }

  function faceNormal(w, t) {
    const i = t * 9;
    const ux = w[i + 3] - w[i],
      uy = w[i + 4] - w[i + 1],
      uz = w[i + 5] - w[i + 2],
      vx = w[i + 6] - w[i],
      vy = w[i + 7] - w[i + 1],
      vz = w[i + 8] - w[i + 2];
    const nx = uy * vz - uz * vy,
      ny = uz * vx - ux * vz,
      nz = ux * vy - uy * vx,
      l = Math.hypot(nx, ny, nz) || 1;

    return [nx / l, ny / l, nz / l];
  }

  /* The surface the fill spreads over from triangle `seed`: across every edge where the two triangles meet at no more than `angle` degrees
     (180: the whole connected piece). */
  function fill(world, adj, seed, angle) {
    const n = world.length / 9,
      seen = new Uint8Array(n),
      out = [seed],
      limit = Math.cos((Math.min(180, Math.max(0, angle)) * Math.PI) / 180) - 1e-9;
    seen[seed] = 1;
    for (let k = 0; k < out.length; k++) {
      const t = out[k],
        a = faceNormal(world, t);
      for (let e = 0; e < 3; e++) {
        const u = adj[t * 3 + e];
        if (u < 0 || seen[u]) continue;
        const b = faceNormal(world, u);
        if (angle < 180 && a[0] * b[0] + a[1] * b[1] + a[2] * b[2] < limit) continue;
        seen[u] = 1;
        out.push(u);
      }
    }

    return out;
  }

  /* ---- finer triangles ----------------------------------------------------------------------------------------------------------- */
  /* Every triangle into four through the middles of its edges. Two triangles that share an edge share its middle exactly, so the shape stays
     closed. The states and the colours follow. Returns null when the result would be too large to paint. */
  function subdivide(mesh, layers) {
    const p = mesh.positions,
      n = p.length / 9;
    if (n * 4 > MAX_TRIANGLES) return null;
    const pos = new Float32Array(p.length * 4),
      nrm = new Float32Array(p.length * 4),
      src = mesh.colours || null,
      col = src ? new Float32Array(p.length * 4) : null;
    const out = layers.map(l => (l ? new Uint8Array(n * 4) : null));
    const mid = (a, b, k, arr) => (arr[a + k] + arr[b + k]) / 2;

    for (let t = 0; t < n; t++) {
      const i = t * 9,
        A = i,
        B = i + 3,
        C = i + 6;
      const corner = (arr, at) => [arr[at], arr[at + 1], arr[at + 2]];
      const half = (arr, a, b) => [mid(a, b, 0, arr), mid(a, b, 1, arr), mid(a, b, 2, arr)];
      const P = [
        corner(p, A),
        corner(p, B),
        corner(p, C),
        half(p, A, B),
        half(p, B, C),
        half(p, C, A)
      ];
      const K = src
        ? [
            corner(src, A),
            corner(src, B),
            corner(src, C),
            half(src, A, B),
            half(src, B, C),
            half(src, C, A)
          ]
        : null;
      const kids = [
        [0, 3, 5],
        [3, 1, 4],
        [5, 4, 2],
        [3, 4, 5]
      ];

      for (let k = 0; k < 4; k++) {
        const o = (t * 4 + k) * 9;
        kids[k].forEach((v, j) => {
          pos.set(P[v], o + j * 3);
          if (col) col.set(K[v], o + j * 3);
        });
        for (let j = 0; j < 3; j++) nrm.set(mesh.normals.subarray(i, i + 3), o + j * 3);
        out.forEach((arr, li) => {
          if (arr) arr[t * 4 + k] = layers[li][t];
        });
      }
    }

    // the faces are flat, so a corner's normal is the face's: recompute from the new corners
    for (let o = 0; o < pos.length; o += 9) {
      const ux = pos[o + 3] - pos[o],
        uy = pos[o + 4] - pos[o + 1],
        uz = pos[o + 5] - pos[o + 2],
        vx = pos[o + 6] - pos[o],
        vy = pos[o + 7] - pos[o + 1],
        vz = pos[o + 8] - pos[o + 2];
      let nx = uy * vz - uz * vy,
        ny = uz * vx - ux * vz,
        nz = ux * vy - uy * vx;
      const l = Math.hypot(nx, ny, nz);

      if (l > 0) {
        nx /= l;
        ny /= l;
        nz /= l;
        for (let j = 0; j < 3; j++) {
          nrm[o + j * 3] = nx;
          nrm[o + j * 3 + 1] = ny;
          nrm[o + j * 3 + 2] = nz;
        }
      }
    }

    const b = mesh.bounds || { min: [0, 0, 0], max: [0, 0, 0] };
    const made = {
      positions: pos,
      normals: nrm,
      colours: col,
      triangles: n * 4,
      bounds: { min: b.min.slice(), max: b.max.slice() },
      size: b.max.map((v, i) => v - b.min[i]),
      warnings: []
    };

    return { mesh: made, layers: out };
  }

  /* ---- what the view shows --------------------------------------------------------------------------------------------------------- */
  /* One colour per corner: a painted triangle in its head's colour, the rest in the object's own head's colour, or the colours the file
     had (`fileColours`) where nothing is painted. heads: [[r, g, b] x 4] from 0 to 1. */
  function colours(n, paint, tool, heads, fileColours) {
    const out = new Float32Array(n * 9),
      own = heads[tool] || [0.7, 0.7, 0.7];
    for (let t = 0; t < n; t++) {
      const s = paint ? paint[t] : 0;
      if (!s && fileColours) {
        out.set(fileColours.subarray(t * 9, t * 9 + 9), t * 9);
        continue;
      }
      const c = s ? heads[s - 1] || own : own;
      for (let j = 0; j < 3; j++) out.set(c, t * 9 + j * 3);
    }

    return out;
  }

  /* Support painting is shown over a quiet grey: green where supports are wanted, red where they are kept away. */
  const ENFORCE = [0.2, 0.75, 0.42],
    BLOCK = [0.86, 0.3, 0.3],
    PLAIN = [0.62, 0.65, 0.7];

  function supportColours(n, supports) {
    const out = new Float32Array(n * 9);
    for (let t = 0; t < n; t++) {
      const c =
        supports && supports[t] === 1 ? ENFORCE : supports && supports[t] === 2 ? BLOCK : PLAIN;
      for (let j = 0; j < 3; j++) out.set(c, t * 9 + j * 3);
    }

    return out;
  }

  /* ---- the painted object as a 3MF ------------------------------------------------------------------------------------------------- */
  const xmlEscape = s =>
    String(s).replace(
      /[<>&"']/g,
      c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' })[c]
    );

  /* The model part: one object, its corners shared (so the file is smaller and the engine sees one closed shape), each triangle with its
     paint. `tool` is the object's own head (0 to 3); `name` its name. Numbers keep 6 decimals: a micron. */
  function modelXml(positions, paint, supports, name) {
    const corners = new Map(),
      verts = [],
      tris = [];

    const id = i => {
      const x = positions[i],
        y = positions[i + 1],
        z = positions[i + 2],
        key = x + ',' + y + ',' + z;
      let v = corners.get(key);
      if (v === undefined) {
        v = verts.length;
        corners.set(key, v);
        verts.push(`<vertex x="${+x.toFixed(6)}" y="${+y.toFixed(6)}" z="${+z.toFixed(6)}"/>`);
      }

      return v;
    };

    const n = positions.length / 9;

    for (let t = 0; t < n; t++) {
      const a = id(t * 9),
        b = id(t * 9 + 3),
        c = id(t * 9 + 6);
      if (a === b || b === c || a === c) continue; // a triangle with no area: the engine would drop it anyway
      let extra = '';
      if (paint && paint[t]) extra += ` paint_color="${encode(paint[t])}"`;
      if (supports && supports[t]) extra += ` paint_supports="${encode(supports[t])}"`;
      tris.push(`<triangle v1="${a}" v2="${b}" v3="${c}"${extra}/>`);
    }

    return (
      '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">' +
      '<metadata name="Application">Deja Vu1</metadata><resources>' +
      `<object id="1" type="model" name="${xmlEscape(name || 'Painted model')}"><mesh><vertices>${verts.join('')}</vertices><triangles>${tris.join('')}</triangles></mesh></object>` +
      '</resources><build><item objectid="1"/></build></model>'
    );
  }

  const CONTENT_TYPES =
    '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>';
  const RELS =
    '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>';

  let crcTable = null;

  function crc32(bytes) {
    if (!crcTable) {
      crcTable = new Uint32Array(256);
      for (let i = 0; i < 256; i++) {
        let c = i;
        for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
        crcTable[i] = c >>> 0;
      }
    }

    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) c = crcTable[(c ^ bytes[i]) & 255] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  }

  /* A zip of [[name, bytes]]: each part deflated when `deflate(bytes)` is given (it returns raw deflate bytes, or null to store it). */
  async function zip(parts, deflate) {
    const enc = new TextEncoder(),
      chunks = [],
      dir = [];
    let at = 0;

    for (const [name, data] of parts) {
      const raw = typeof data === 'string' ? enc.encode(data) : data,
        nameBytes = enc.encode(name),
        crc = crc32(raw);
      let body = raw,
        method = 0;

      if (deflate) {
        const packed = await deflate(raw);
        if (packed && packed.length < raw.length) {
          body = packed;
          method = 8;
        }
      }

      const head = new DataView(new ArrayBuffer(30));

      head.setUint32(0, 0x04034b50, true);
      head.setUint16(4, 20, true);
      head.setUint16(6, 0x0800, true);
      head.setUint16(8, method, true);
      head.setUint32(14, crc, true);
      head.setUint32(18, body.length, true);
      head.setUint32(22, raw.length, true);
      head.setUint16(26, nameBytes.length, true);
      chunks.push(new Uint8Array(head.buffer), nameBytes, body);
      dir.push({ nameBytes, crc, size: body.length, raw: raw.length, method, at });
      at += 30 + nameBytes.length + body.length;
    }

    const start = at;

    for (const d of dir) {
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true);
      c.setUint16(4, 20, true);
      c.setUint16(6, 20, true);
      c.setUint16(8, 0x0800, true);
      c.setUint16(10, d.method, true);
      c.setUint32(16, d.crc, true);
      c.setUint32(20, d.size, true);
      c.setUint32(24, d.raw, true);
      c.setUint16(28, d.nameBytes.length, true);
      c.setUint32(42, d.at, true);
      chunks.push(new Uint8Array(c.buffer), d.nameBytes);
      at += 46 + d.nameBytes.length;
    }

    const end = new DataView(new ArrayBuffer(22));

    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, dir.length, true);
    end.setUint16(10, dir.length, true);
    end.setUint32(12, at - start, true);
    end.setUint32(16, start, true);
    chunks.push(new Uint8Array(end.buffer));
    const out = new Uint8Array(at + 22);
    let o = 0;

    for (const c of chunks) {
      out.set(c, o);
      o += c.length;
    }

    return out;
  }

  /* The browser's own deflate, where it has one. */
  async function browserDeflate(bytes) {
    if (typeof CompressionStream === 'undefined') return null;
    try {
      const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'));
      return new Uint8Array(await new Response(stream).arrayBuffer());
    } catch (_) {
      return null;
    }
  }

  async function painted3mf(positions, paint, supports, name, deflate = browserDeflate) {
    return zip(
      [
        ['[Content_Types].xml', CONTENT_TYPES],
        ['_rels/.rels', RELS],
        ['3D/3dmodel.model', modelXml(positions, paint, supports, name)]
      ],
      deflate
    );
  }

  const has = arr => !!arr && arr.some(v => v !== 0);
  const api = {
    encode,
    adjacency,
    placed,
    raycast,
    brush,
    fill,
    subdivide,
    colours,
    supportColours,
    modelXml,
    zip,
    crc32,
    painted3mf,
    has,
    MAX_TRIANGLES
  };

  root.SlicerPaint = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);

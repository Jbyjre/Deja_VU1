/* The phone stand on the product page, in 3D: put together piece by piece, turned with a finger or the arrow keys, and changed when somebody asks.
 * Every piece is an outline with rounded corners pushed to a thickness, which is how the app's AI builds its parts too. Plain WebGL, no library.
 *   Stand.mount(canvas) answers { build(u), shape(name), turn, sizes(), ... } or null when the browser has no 3D. */
window.Stand = (() => {
  'use strict';
  const SHAPES = {
    phone: { w: 78, h: 88, lean: 0.42 },
    tablet: { w: 150, h: 88, lean: 0.42 },
    back: { w: 78, h: 82, lean: 0.72 }
  };

  /* ---- outlines and pieces ---------------------------------------------------------------------------- */
  /* A polygon [x, y, radius] (anticlockwise) as points with the direction they face, corners rounded. */
  function outline(poly, steps = 6) {
    const out = [],
      n = poly.length;
    for (let i = 0; i < n; i++) {
      const [x, y, r = 0] = poly[i],
        a = poly[(i + n - 1) % n],
        b = poly[(i + 1) % n];
      const la = Math.hypot(x - a[0], y - a[1]),
        lb = Math.hypot(b[0] - x, b[1] - y),
        d1 = [(x - a[0]) / la, (y - a[1]) / la],
        d2 = [(b[0] - x) / lb, (b[1] - y) / lb];
      const cross = d1[0] * d2[1] - d1[1] * d2[0],
        dot = d1[0] * d2[0] + d1[1] * d2[1],
        turn = Math.atan2(cross, dot),
        n1 = [d1[1], -d1[0]],
        side = Math.sign(turn) || 1;
      const R = Math.max(r, 0.02),
        cut = R * Math.tan(Math.abs(turn) / 2),
        c = [x - d1[0] * cut - n1[0] * R * side, y - d1[1] * cut - n1[1] * R * side];

      for (let k = 0; k <= steps; k++) {
        const w = (turn * k) / steps,
          nx = n1[0] * Math.cos(w) - n1[1] * Math.sin(w),
          ny = n1[0] * Math.sin(w) + n1[1] * Math.cos(w);
        out.push([c[0] + nx * R * side, c[1] + ny * R * side, nx, ny]);
      }
    }

    return out;
  }

  function ears(p) {
    // a flat outline as triangles
    const left = p.map((_, i) => i),
      tris = [],
      area = (a, b, c) =>
        (p[b][0] - p[a][0]) * (p[c][1] - p[a][1]) - (p[b][1] - p[a][1]) * (p[c][0] - p[a][0]);

    let guard = 0;

    while (left.length > 3 && guard++ < 4000) {
      let cut = -1,
        best = -1;
      for (let i = 0; i < left.length; i++) {
        const a = left[(i + left.length - 1) % left.length],
          b = left[i],
          c = left[(i + 1) % left.length],
          s = area(a, b, c);
        if (s <= 1e-9) {
          if (s > -1e-9) {
            cut = i;
            best = 1e9;
          }
          continue;
        }

        if (
          left.some(
            q =>
              q !== a &&
              q !== b &&
              q !== c &&
              area(a, b, q) > -1e-9 &&
              area(b, c, q) > -1e-9 &&
              area(c, a, q) > -1e-9
          )
        )
          continue;

        const d = Math.hypot(p[a][0] - p[c][0], p[a][1] - p[c][1]),
          q = s / (d * d + 1e-6);

        if (q > best) {
          best = q;
          cut = i;
        }
      }

      if (cut < 0) break;
      const a = left[(cut + left.length - 1) % left.length],
        b = left[cut],
        c = left[(cut + 1) % left.length];
      if (area(a, b, c) > 1e-9) tris.push(a, b, c);
      left.splice(cut, 1);
    }

    if (left.length === 3) tris.push(...left);

    return tris;
  }

  /* The outline from z0 to z1 with its edges rounded by `e`. `place` turns (x, y, z) of the drawing into the stand's own directions. */
  function piece(poly, z0, z1, e, place, mesh, id) {
    const o = outline(poly),
      n = o.length,
      K = 4,
      rings = [],
      P = mesh.pos,
      N = mesh.nor,
      I = mesh.idx,
      base = () => P.length / 3;

    const add = (x, y, z, a, b, c) => {
      P.push(...place(x, y, z));
      const q = place(a, b, c, true);
      N.push(...q);
      mesh.of.push(id);
    };

    for (const end of [0, 1])
      for (let k = 0; k <= K; k++) {
        const w = (((end ? K - k : k) / K) * Math.PI) / 2,
          off = -e * (1 - Math.sin(w)),
          z = end ? z1 - e * (1 - Math.cos(w)) : z0 + e * (1 - Math.cos(w)),
          nz = (end ? 1 : -1) * Math.cos(w),
          ns = Math.sin(w);
        rings.push(base());
        for (const [x, y, a, b] of o) add(x + a * off, y + b * off, z, a * ns, b * ns, nz);
      }

    for (let r = 0; r + 1 < rings.length; r++)
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n,
          a = rings[r] + i,
          b = rings[r] + j,
          c = rings[r + 1] + j,
          d = rings[r + 1] + i;
        I.push(a, b, c, a, c, d);
      }

    const flat = o.map(([x, y, a, b]) => [x - a * e, y - b * e]),
      tris = ears(flat);

    for (const end of [0, 1]) {
      const at = base();
      flat.forEach(([x, y]) => add(x, y, end ? z1 : z0, 0, 0, end ? 1 : -1));
      for (let i = 0; i < tris.length; i += 3)
        end
          ? I.push(at + tris[i], at + tris[i + 1], at + tris[i + 2])
          : I.push(at + tris[i], at + tris[i + 2], at + tris[i + 1]);
    }
  }

  /* The stand, in millimetres: x to the back, y up, z across. Pieces: 0 base, 1 and 2 the lip, 3 the back, 4 and 5 the braces. */
  function meshOf({ w, h, lean }) {
    const m = { pos: [], nor: [], idx: [], of: [] },
      side = (x, y, z) => [x, y, z],
      flat = (x, y, z) => [x, z, -y],
      W = w / 2,
      top = 31 + h * lean;

    piece(
      [
        [0, -W, 4],
        [78, -W, 4],
        [78, W, 4],
        [0, W, 4],
        [0, 6.5, 2],
        [24, 6.5, 6.4],
        [24, -6.5, 6.4],
        [0, -6.5, 2]
      ],
      0,
      8,
      1.4,
      flat,
      m,
      0
    );
    for (const [k, a, b] of [
      [1, -W, -6.5],
      [2, 6.5, W]
    ])
      piece(
        [
          [0, 1, 0.5],
          [9, 1, 0.5],
          [9, 21, 3.4],
          [0, 21, 3.4]
        ],
        a,
        b,
        1.4,
        side,
        m,
        k
      );

    piece(
      [
        [23, 1, 1],
        [36, 1, 1],
        [top + 6, h + 4, 4.6],
        [top - 6, h + 4, 4.6]
      ],
      -W,
      W,
      1.6,
      side,
      m,
      3
    );
    const up = h * 0.64;

    for (const [k, a] of [
      [4, -W + 2],
      [5, W - 11]
    ])
      piece(
        [
          [33, 1, 0.5],
          [77, 1, 0.5],
          [77, 9, 2.4],
          [30 + up * lean + 5, up, 1.5]
        ],
        a,
        a + 9,
        1.3,
        side,
        m,
        k
      );

    return {
      pos: new Float32Array(m.pos),
      nor: new Float32Array(m.nor),
      idx: new Uint16Array(m.idx),
      of: new Float32Array(m.of)
    };
  }

  /* ---- a little matrix maths -------------------------------------------------------------------------- */
  const mul = (a, b) => {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++)
      for (let r = 0; r < 4; r++) {
        let s = 0;
        for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
        o[c * 4 + r] = s;
      }

    return o;
  };

  const persp = (fov, asp, n, f) => {
    const q = 1 / Math.tan(fov / 2);

    return new Float32Array([
      q / asp,
      0,
      0,
      0,
      0,
      q,
      0,
      0,
      0,
      0,
      (f + n) / (n - f),
      -1,
      0,
      0,
      (2 * f * n) / (n - f),
      0
    ]);
  };

  function lookAt(e, c) {
    const z = [e[0] - c[0], e[1] - c[1], e[2] - c[2]],
      lz = Math.hypot(...z);
    z.forEach((v, i) => {
      z[i] = v / lz;
    });
    const x = [z[2], 0, -z[0]],
      lx = Math.hypot(...x);

    x.forEach((v, i) => {
      x[i] = v / lx;
    });
    const y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]],
      d = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

    return new Float32Array([
      x[0],
      y[0],
      z[0],
      0,
      x[1],
      y[1],
      z[1],
      0,
      x[2],
      y[2],
      z[2],
      0,
      -d(x, e),
      -d(y, e),
      -d(z, e),
      1
    ]);
  }

  const VS = `attribute vec3 p, n; attribute float k, ao; uniform mat4 vp; uniform vec4 move[6]; uniform vec2 swing; uniform float set; varying vec3 P, N; varying float A, O;
    void main() { int i = int(k + .5); vec4 m = move[0]; if (i == 1) m = move[1]; if (i == 2) m = move[2]; if (i == 3) m = move[3]; if (i == 4) m = move[4]; if (i == 5) m = move[5];
      vec3 q = p, w = n; if (i == 3) { float c = cos(swing.x), s = sin(swing.x); vec2 d = q.xy - vec2(29., 4.); q.xy = vec2(29., 4.) + vec2(c * d.x + s * d.y, c * d.y - s * d.x); w.xy = vec2(c * w.x + s * w.y, c * w.y - s * w.x); }
      P = q; N = w; O = m.w; A = mix(1., ao, set); gl_Position = vp * vec4(q + m.xyz, 1.); }`;
  const FS = `precision highp float; varying vec3 P, N; varying float A, O; uniform vec3 eye, tint;
    void main() { vec3 n = normalize(N), v = normalize(eye - P), l = normalize(vec3(-.55, .78, .52)), f = normalize(vec3(.8, .25, -.6));
      float key = max(dot(n, l), 0.), fill = max(dot(n, f), 0.) * .22, sky = .5 + .5 * n.y, rim = pow(1. - max(dot(n, v), 0.), 3.), sp = pow(max(dot(n, normalize(l + v)), 0.), 38.);
      float z = P.z / .9, line = (1. - abs(fract(z) * 2. - 1.)), soft = clamp(1. - length(vec2(dFdx(z), dFdy(z))) * 1.6, 0., 1.);            /* printed on its side: fine layer lines across it */
      float layer = 1. - .05 * soft * line * (1. - abs(n.z));
      vec3 c = tint * (mix(vec3(.40, .46, .62), vec3(.98, 1.0, 1.05), sky) * .62 * A + (key * vec3(1.06, 1.02, .96) + fill * vec3(.7, .85, 1.)) * mix(.55, 1., A)) * layer;
      c += rim * vec3(.35, .5, .75) * .28 * A + sp * .16;
      gl_FragColor = vec4(pow(clamp(c, 0., 1.), vec3(.4545)), 1.) * clamp(O * 1.6, 0., 1.); }`;
  const FLOOR_VS =
    'attribute vec2 p; uniform mat4 vp; varying vec2 Q; void main() { Q = p * 260. + vec2(40., 0.); gl_Position = vp * vec4(Q.x, -.15, Q.y, 1.); }';
  const FLOOR_FS = `precision highp float; varying vec2 Q; uniform vec4 foot; uniform float shade;
    float box(vec2 p, vec2 b, float s) { vec2 a = smoothstep(-s, s, p + b), c = smoothstep(-s, s, b - p); return a.x * a.y * c.x * c.y; }
    void main() { vec2 d = Q - foot.xy; float s = box(d, foot.zw, 14.) * .34 + box(d - vec2(9., -9.), foot.zw * 1.02, 46.) * .3;
      vec2 g = abs(fract(Q / 10. - .5) - .5) / (fwidth(Q / 10.) * 1.1), G = abs(fract(Q / 50. - .5) - .5) / (fwidth(Q / 50.) * 1.2);
      float grid = (1. - min(min(g.x, g.y), 1.)) * .10 + (1. - min(min(G.x, G.y), 1.)) * .16, far = 1. - smoothstep(60., 215., length(Q - vec2(38., 0.)));
      float a = max(s * shade, grid * far * (1. - s * shade)); gl_FragColor = vec4(vec3(.08, .16, .34) * a, a); }`;

  function mount(canvas) {
    const gl = canvas.getContext('webgl', {
      alpha: true,
      antialias: true,
      premultipliedAlpha: true
    });
    if (!gl || !gl.getExtension('OES_standard_derivatives')) return null;

    const prog = (v, f) => {
      const p = gl.createProgram();
      for (const [t, s] of [
        [gl.VERTEX_SHADER, v],
        [gl.FRAGMENT_SHADER, '#extension GL_OES_standard_derivatives : enable\n' + f]
      ]) {
        const h = gl.createShader(t);
        gl.shaderSource(h, s);
        gl.compileShader(h);
        if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h));
        gl.attachShader(p, h);
      }

      gl.linkProgram(p);
      return p;
    };

    let body, floor;

    try {
      body = prog(VS, FS);
      floor = prog(FLOOR_VS, FLOOR_FS);
    } catch (_) {
      return null;
    }

    const made = {},
      meshFor = name => made[name] || (made[name] = meshOf(SHAPES[name]));
    const from = { mesh: meshFor('phone') },
      count = from.mesh.idx.length;
    let now = { pos: from.mesh.pos.slice(), nor: from.mesh.nor.slice() },
      goal = 'phone',
      base = null,
      morph = 1;

    const buf = (data, target = gl.ARRAY_BUFFER, use = gl.STATIC_DRAW) => {
      const b = gl.createBuffer();
      gl.bindBuffer(target, b);
      gl.bufferData(target, data, use);
      return b;
    };

    const bPos = buf(now.pos, gl.ARRAY_BUFFER, gl.DYNAMIC_DRAW),
      bNor = buf(now.nor, gl.ARRAY_BUFFER, gl.DYNAMIC_DRAW),
      bOf = buf(from.mesh.of),
      bIdx = buf(from.mesh.idx, gl.ELEMENT_ARRAY_BUFFER);
    const shade = new Float32Array(from.mesh.of.length).fill(1);

    if (window.STAND_AO) {
      const raw = atob(window.STAND_AO);
      for (let i = 0; i < shade.length; i++) shade[i] = raw.charCodeAt(i) / 255;
    }
    const bAo = buf(shade),
      bFloor = buf(new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]));

    const uni = (p, n) => gl.getUniformLocation(p, n),
      at = (p, n, b, size) => {
        const l = gl.getAttribLocation(p, n);
        if (l < 0) return;
        gl.bindBuffer(gl.ARRAY_BUFFER, b);
        gl.enableVertexAttribArray(l);
        gl.vertexAttribPointer(l, size, gl.FLOAT, false, 0, 0);
      };

    const state = { yaw: -0.72, pitch: 0.42, built: 1, zoom: 1 };
    let vp = null;

    const box = () => {
      const lo = [1e9, 1e9, 1e9],
        hi = [-1e9, -1e9, -1e9];
      for (let i = 0; i < now.pos.length; i++) {
        const v = now.pos[i],
          k = i % 3;
        if (v < lo[k]) lo[k] = v;
        if (v > hi[k]) hi[k] = v;
      }

      return { lo, hi };
    };

    let bounds = box();

    function draw() {
      const dpr = Math.min(2, devicePixelRatio || 1),
        w = Math.round(canvas.clientWidth * dpr),
        h = Math.round(canvas.clientHeight * dpr);
      if (!w || !h) return;
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      const asp = w / h,
        mid = [46, 38, 0],
        wide = (bounds.hi[2] - bounds.lo[2] - 78) / 72,
        dist = ((300 + wide * 70) * Math.max(1, 1.15 / asp)) / state.zoom,
        cp = Math.cos(state.pitch);
      const eye = [
        mid[0] + Math.sin(state.yaw) * cp * dist,
        mid[1] + Math.sin(state.pitch) * dist,
        mid[2] + Math.cos(state.yaw) * cp * dist
      ];

      vp = mul(persp(0.5, asp, 20, 1600), lookAt(eye, mid));
      gl.viewport(0, 0, w, h);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.disable(gl.DEPTH_TEST);

      const u = state.built,
        S = Show,
        part = (a, b, dx, dy, dz) => {
          const e = S.ramp(u, a, b, 'soft');
          return [
            dx * (1 - e),
            dy * (1 - e),
            dz * (1 - e),
            S.ramp(u, a, a + (b - a) * 0.55, 'lin')
          ];
        };

      gl.useProgram(floor);
      at(floor, 'p', bFloor, 2);
      gl.uniformMatrix4fv(uni(floor, 'vp'), false, vp);
      gl.uniform4f(uni(floor, 'foot'), 39, 0, 39, (bounds.hi[2] - bounds.lo[2]) / 2);
      gl.uniform1f(uni(floor, 'shade'), S.ramp(u, 0.02, 0.24));
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.enable(gl.DEPTH_TEST);
      gl.useProgram(body);
      at(body, 'p', bPos, 3);
      at(body, 'n', bNor, 3);
      at(body, 'k', bOf, 1);
      at(body, 'ao', bAo, 1);
      gl.uniformMatrix4fv(uni(body, 'vp'), false, vp);
      gl.uniform3fv(uni(body, 'eye'), eye);
      gl.uniform3f(uni(body, 'tint'), 0.055, 0.27, 0.86);
      gl.uniform1f(uni(body, 'set'), S.ramp(u, 0.72, 1, 'lin')); // the baked shade belongs to the finished part
      gl.uniform2f(uni(body, 'swing'), (1 - S.ramp(u, 0.42, 0.72, 'io')) * 1.12, 0);
      gl.uniform4fv(
        uni(body, 'move'),
        new Float32Array(
          [
            part(0, 0.2, -70, 0, 0),
            part(0.2, 0.38, 0, 0, -60),
            part(0.2, 0.38, 0, 0, 60),
            part(0.4, 0.5, 0, 16, 0),
            part(0.7, 0.88, 70, 0, 0),
            part(0.74, 0.92, 70, 0, 0)
          ].flat()
        )
      );
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bIdx);
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, 0);
    }

    /* Halfway between two shapes: every corner of one has its twin in the other. */
    function blend(u) {
      morph = u;
      const b = meshFor(goal),
        a = base || b;

      for (let i = 0; i < now.pos.length; i++) {
        now.pos[i] = a.pos[i] + (b.pos[i] - a.pos[i]) * u;
        now.nor[i] = a.nor[i] + (b.nor[i] - a.nor[i]) * u;
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, bPos);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, now.pos);
      gl.bindBuffer(gl.ARRAY_BUFFER, bNor);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, now.nor);
      bounds = box();
    }

    return {
      state,
      draw,
      blend,
      aim(name) {
        base = { pos: now.pos.slice(), nor: now.nor.slice() };
        goal = name;
      },
      get shape() {
        return goal;
      },
      get settled() {
        return morph >= 1;
      },
      sizes() {
        return bounds.hi.map((v, i) => v - bounds.lo[i]);
      },
      bounds: () => bounds,
      spot([x, y, z]) {
        if (!vp) return [0, 0];
        const w = vp[3] * x + vp[7] * y + vp[11] * z + vp[15];
        return [
          ((vp[0] * x + vp[4] * y + vp[8] * z + vp[12]) / w) * 0.5 + 0.5,
          0.5 - ((vp[1] * x + vp[5] * y + vp[9] * z + vp[13]) / w) * 0.5
        ];
      }
    };
  }

  return { mount, meshOf, SHAPES };
})();

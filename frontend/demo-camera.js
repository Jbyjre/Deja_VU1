/* The online demo's camera. A practice printer has no camera, so the picture is drawn: the real layers of the file on its plate, stacked up to
 * the layer it is printing, in the colours its heads are loaded with, under a white toolhead. The page labels it "Demo picture, not a photo".
 * Loaded by app-demo.js on the public demo only. */
window.DemoCamera = (() => {
  'use strict';
  const W = 1120,
    H = 630,
    BED = 270;
  const EYE = [28, -236, 206],
    LOOK = [139, 134, 26],
    FOCAL = 1230;
  const built = new Map(); // printer -> { file, colours, layer, canvas, ctx }

  /* ---- a plain pinhole camera, in printer millimetres (x right, y back, z up) ---- */
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

  const unit = a => {
    const l = Math.hypot(...a);
    return a.map(v => v / l);
  };

  const cross = (a, b) => [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0]
  ];

  const ahead = unit(sub(LOOK, EYE)),
    side = unit(cross(ahead, [0, 0, 1])),
    up = cross(side, ahead);

  function at(x, y, z) {
    const d = [x - EYE[0], y - EYE[1], z - EYE[2]],
      depth = dot(d, ahead);
    return [
      W / 2 + (FOCAL * dot(d, side)) / depth,
      H / 2 + 24 - (FOCAL * dot(d, up)) / depth,
      FOCAL / depth
    ];
  }

  const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

  /* Black filament under a lamp is not a hole in the picture: lift the darkest colours a little before shading. */
  const lit = (c, k) =>
    `rgb(${c.map(v => Math.max(0, Math.min(255, Math.round((v * 0.86 + 30) * k)))).join(',')})`;

  function room(ctx) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#2b3038');
    g.addColorStop(0.42, '#15181d');
    g.addColorStop(1, '#08090b');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    // The back wall with its light bar, then the plate.
    const quad = (pts, fill) => {
      ctx.beginPath();
      pts.forEach((p, i) => {
        const [x, y] = at(...p);
        if (i) ctx.lineTo(x, y);
        else ctx.moveTo(x, y);
      });
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
    };

    quad(
      [
        [-260, 330, 0],
        [560, 330, 0],
        [560, 330, 330],
        [-260, 330, 330]
      ],
      '#1b1f26'
    );
    for (let i = -4; i < 13; i++)
      quad(
        [
          [-10 + i * 36, 329, 30],
          [8 + i * 36, 329, 30],
          [8 + i * 36, 329, 74],
          [-10 + i * 36, 329, 74]
        ],
        '#12151a'
      );

    const bar = ctx.createLinearGradient(0, at(135, 329, 190)[1], 0, at(135, 329, 150)[1]);

    bar.addColorStop(0, 'rgba(255,248,232,.95)');
    bar.addColorStop(1, 'rgba(255,248,232,0)');
    quad(
      [
        [20, 329, 184],
        [250, 329, 184],
        [250, 329, 178],
        [20, 329, 178]
      ],
      '#fff8ea'
    );
    quad(
      [
        [0, 329, 178],
        [270, 329, 178],
        [290, 329, 120],
        [-20, 329, 120]
      ],
      'rgba(255,248,232,.07)'
    );
    quad(
      [
        [-4, -4, -3],
        [BED + 4, -4, -3],
        [BED + 4, BED + 4, -3],
        [-4, BED + 4, -3]
      ],
      '#0d0f12'
    );
    quad(
      [
        [0, 0, 0],
        [BED, 0, 0],
        [BED, BED, 0],
        [0, BED, 0]
      ],
      '#35322d'
    );
    const [cx, cy] = at(150, 170, 0),
      glow = ctx.createRadialGradient(cx, cy, 10, cx, cy, 460);

    glow.addColorStop(0, 'rgba(255,236,200,.42)');
    glow.addColorStop(0.5, 'rgba(255,226,180,.12)');
    glow.addColorStop(1, 'rgba(0,0,0,.45)');
    quad(
      [
        [0, 0, 0],
        [BED, 0, 0],
        [BED, BED, 0],
        [0, BED, 0]
      ],
      glow
    );

    // The grain of a textured plate, the same every time.
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

    for (let i = 0; i < 2600; i++) {
      const [x, y, s] = at(rnd() * BED, rnd() * BED, 0);
      ctx.fillStyle = rnd() > 0.5 ? 'rgba(255,240,215,.13)' : 'rgba(0,0,0,.22)';
      ctx.fillRect(x, y, 0.5 * s, 0.3 * s);
    }
  }

  /* One layer: its outline filled, then each side lit by which way it faces. Drawing from the plate up hides what is behind by itself. */
  function layerOf(ctx, model, n) {
    const z = model.z[n],
      k = model.unit;
    (model.rows[n] || []).forEach(({ line, tool }) => {
      const base = model.colours[tool] || [240, 120, 40],
        pts = [];
      let x = line[2],
        y = line[3];

      pts.push([x * k, y * k]);
      for (let i = 4; i + 1 < line.length; i += 2) {
        x += line[i];
        y += line[i + 1];
        pts.push([x * k, y * k]);
      }

      if (pts.length < 3) return;
      const flat = pts.map(p => at(p[0], p[1], z));

      ctx.beginPath();
      flat.forEach((p, i) => {
        if (i) ctx.lineTo(p[0], p[1]);
        else ctx.moveTo(p[0], p[1]);
      });
      ctx.closePath();
      ctx.fillStyle = lit(base, 0.98);
      ctx.fill();
      ctx.lineCap = 'round';
      const thick = Math.max(1.1, model.h * flat[0][2] * 1.5),
        stripe = n % 2 ? 0.97 : 1.03;

      for (let i = 1; i < pts.length; i++) {
        const dx = pts[i][0] - pts[i - 1][0],
          dy = pts[i][1] - pts[i - 1][1],
          l = Math.hypot(dx, dy) || 1;

        // Outlines run one way round, so the outside is to the right of the line. The lamp is up and to the left.
        const nx = dy / l,
          ny = -dx / l,
          turn = model.turn.get(line) || 1;
        const light =
          0.62 +
          0.42 * Math.max(0, turn * (nx * -0.62 + ny * -0.78)) +
          0.1 * Math.max(0, turn * nx * 0.8);

        ctx.strokeStyle = lit(base, light * stripe);
        ctx.lineWidth = thick;
        ctx.beginPath();
        ctx.moveTo(flat[i - 1][0], flat[i - 1][1]);
        ctx.lineTo(flat[i][0], flat[i][1]);
        ctx.stroke();
      }
    });
  }

  function modelFrom(body, colours) {
    const rows = [],
      turn = new Map(),
      z = body.layers.map(l => l.z);
    Object.entries(body.tools || {}).forEach(([tool, parts]) =>
      (parts.walls || []).forEach(line => {
        let x = line[2],
          y = line[3],
          area = 0;
        const x0 = x,
          y0 = y;

        for (let i = 4; i + 1 < line.length; i += 2) {
          const nx = x + line[i],
            ny = y + line[i + 1];
          area += x * ny - nx * y;
          x = nx;
          y = ny;
        }

        area += x * y0 - x0 * y;
        turn.set(line, area >= 0 ? 1 : -1);
        (rows[line[0]] || (rows[line[0]] = [])).push({ line, tool, size: Math.abs(area) });
      })
    );

    // The biggest outline of a layer first, so holes and inner walls are drawn on top of it.
    rows.forEach(r => r && r.sort((a, b) => b.size - a.size));

    return {
      rows,
      turn,
      z,
      h: (body.layers[1] || body.layers[0] || { h: 0.2 }).h || 0.2,
      unit: body.unit_mm || 0.01,
      colours
    };
  }

  function head(ctx, pos, tool, colour) {
    const [x, y, z] = pos,
      [px, py, s] = at(x, y, z);

    const box = (x0, y0, w, h, r, fill) => {
      ctx.beginPath();
      ctx.roundRect(px + x0 * s, py + y0 * s, w * s, h * s, r * s);
      ctx.fillStyle = fill;
      ctx.fill();
    };

    const [, ry] = at(135, y + 18, z + 46),
      [lx] = at(-160, y + 18, z + 46),
      [rx] = at(420, y + 18, z + 46);
    const rod = ctx.createLinearGradient(0, ry - 7, 0, ry + 7);

    rod.addColorStop(0, '#c9ced6');
    rod.addColorStop(0.5, '#7d8591');
    rod.addColorStop(1, '#3a3f48');
    ctx.fillStyle = rod;
    ctx.fillRect(lx, ry - 5, rx - lx, 9);
    ctx.fillStyle = 'rgba(0,0,0,.35)';
    ctx.beginPath();
    ctx.ellipse(px, py + 5, 15 * s, 4 * s, 0, 0, 7);
    ctx.fill();

    // Nozzle, heater block, then the white cover with its round window, as a U1's head looks.
    ctx.fillStyle = '#c8952f';
    ctx.beginPath();
    ctx.moveTo(px - 1.1 * s, py);
    ctx.lineTo(px + 1.1 * s, py);
    ctx.lineTo(px + 3.4 * s, py - 5 * s);
    ctx.lineTo(px - 3.4 * s, py - 5 * s);
    ctx.fill();
    box(-6, -11, 12, 6.5, 1.2, '#20242a');
    const cover = ctx.createLinearGradient(px - 17 * s, 0, px + 17 * s, 0);

    cover.addColorStop(0, '#ffffff');
    cover.addColorStop(0.62, '#e9ecef');
    cover.addColorStop(1, '#a9b0b9');
    box(-17, -76, 34, 66, 7, cover);
    box(-17, -22, 34, 12, 4, 'rgba(20,24,30,.13)');
    ctx.beginPath();
    ctx.arc(px, py - 45 * s, 10.5 * s, 0, 7);
    ctx.fillStyle = '#17191d';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(px, py - 45 * s, 7.6 * s, 0, 7);
    ctx.fillStyle = '#c28a12';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(px - 2.4 * s, py - 47.6 * s, 2.6 * s, 0, 7);
    ctx.fillStyle = 'rgba(255,255,255,.45)';
    ctx.fill();
    ctx.fillStyle = '#f0b400';
    ctx.fillRect(px - 5 * s, py - 82 * s, 10 * s, 7 * s);
    if (colour) {
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.9 * s;
      ctx.beginPath();
      ctx.moveTo(px, py - 82 * s);
      ctx.quadraticCurveTo(px + 4 * s, py - 130 * s, px + 18 * s, py - 190 * s);
      ctx.stroke();
    }
  }

  let bare = null;

  async function frame(pid, st, preview) {
    if (!bare) {
      bare = Object.assign(document.createElement('canvas'), { width: W, height: H });
      room(bare.getContext('2d'));
    }
    const heads = st.toolheads || {},
      colours = {};

    Object.entries(heads).forEach(([t, h]) => {
      colours[t] = /^#[0-9a-f]{6}$/i.test(h.filament_color_hex || '')
        ? rgb(h.filament_color_hex)
        : null;
    });
    const body = preview && Array.isArray(preview.layers) ? preview : null;
    const want =
      body && ['printing', 'paused', 'complete', 'error'].includes(st.state)
        ? Math.min(body.layers.length, (st.layer || {}).current || 0)
        : 0;
    const key = body ? body.file + JSON.stringify(colours) : 'empty';
    let plate = built.get(pid);

    if (!plate || plate.key !== key || plate.layer > want) {
      const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H });
      plate = {
        key,
        layer: 0,
        canvas,
        ctx: canvas.getContext('2d'),
        model: body ? modelFrom(body, colours) : null
      };
      plate.ctx.drawImage(bare, 0, 0);
      built.set(pid, plate);
    }

    for (; plate.layer < want; plate.layer++) layerOf(plate.ctx, plate.model, plate.layer);
    const out = Object.assign(document.createElement('canvas'), { width: W, height: H }),
      ctx = out.getContext('2d');

    ctx.drawImage(plate.canvas, 0, 0);
    const p = st.toolhead_position || [135, 135, 0],
      busy = st.state === 'printing' && want;
    const pos = busy
      ? [p[0], p[1], plate.model.z[want - 1] + 0.2]
      : want
        ? [40, 262, Math.max(60, plate.model.z[want - 1] + 30)]
        : [135, 262, 70];
    const active = heads[st.active_toolhead];

    head(ctx, pos, st.active_toolhead, active && active.filament_color_hex);
    const dark = ctx.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 0.95);

    dark.addColorStop(0, 'rgba(0,0,0,0)');
    dark.addColorStop(1, 'rgba(0,0,0,.55)');
    ctx.fillStyle = dark;
    ctx.fillRect(0, 0, W, H);

    // Wrapped in an SVG so every place that shows a camera knows it is a drawing.
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><image width="${W}" height="${H}" href="${out.toDataURL('image/jpeg', 0.84)}"/></svg>`;
  }

  return { frame };
})();

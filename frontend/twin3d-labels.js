/* twin3d-labels.js: the temperature tags on the 3D twin, the engineering drawing, and which part is under the pointer.
 *
 * create() in twin3d.js calls Twin3DLabels.install(shared) once per twin, with the same `shared` object twin3d-motion.js gets.
 * Loads after twin3d-motion.js and before twin3d.js. */
'use strict';

const Twin3DLabels = (() => {
  const { BED, BODY, DOCK, HEAD, PLATE, RAIL_Z, srgb, TIP } = Twin3DShapes;

  function install(shared) {
    const {
      allItems,
      canvas,
      drawItem,
      gbDepth,
      gbFb,
      gbTex,
      gl,
      inkSvg,
      liveScene,
      matrices,
      P,
      project,
      resize,
      sizeTargets,
      tags,
      withCase
    } = shared;

    // A temperature in the unit the person chose (formatTemp is the app's own; a bare degree sign where the twin runs on its own).
    const tagTemp = t =>
      typeof t === 'number' && isFinite(t)
        ? `<b class="t3-t">${esc(typeof formatTemp === 'function' ? formatTemp(t) : Math.round(t) + '°')}</b>`
        : '';

    function renderTags(M) {
      const placed = [];
      const list = shared.labels
        .map(l => ({ ...l, p: project(M.VP, ...l.at) }))
        .sort((a, b) => b.p[1] - a.p[1]);

      // How wide a tag is drawn, its care note included: the placing and the off-picture test must agree, or one tag lands on another.
      const wide = l =>
        26 +
        7.2 *
          (l.text.length +
            (typeof l.temp === 'number' ? 5 : 0) +
            (l.say ? 3 + l.say.length : 0) +
            (l.care ? 3 + l.care.length : 0));

      list.forEach(l => {
        const w = wide(l),
          h = 28;
        let y = l.p[1];

        for (let tries = 0; tries < 6; tries++) {
          const hit = placed.find(
            p => Math.abs(p.x - l.p[0]) < (p.w + w) / 2 && Math.abs(p.y - y) < h
          );
          if (!hit) break;
          y = hit.y - h - 2;
        }

        l.p = [l.p[0], y];
        placed.push({ x: l.p[0], y, w });
      });

      // A tag is a button: the keyboard reaches it (Tab), Enter or Space opens the part's card. A tag with less than half of it inside the
      // picture (the twin in a small sheet) is neither read out nor tabbed to: the keyboard would land on something nobody can see.
      const off = l => {
        const w = wide(l);
        const across =
          Math.max(0, Math.min(l.p[0] + w / 2, shared.W) - Math.max(l.p[0] - w / 2, 0)) / w;
        const down = Math.max(0, Math.min(l.p[1], shared.H) - Math.max(l.p[1] - 28, 0)) / 28;
        return across * down < 0.5;
      };

      const html = !shared.showTags
        ? ''
        : list
            .map(
              l =>
                `<span class="t3-tag${l.on ? ' on' : ''}${l.fault ? ' fault' : ''}${l.care ? ' care' : ''}${shared.selected === l.id ? ' sel' : ''}" data-id="${esc(l.id)}" role="button" ${off(l) ? 'tabindex="-1" aria-hidden="true"' : 'tabindex="0"'} aria-pressed="${shared.selected === l.id}" style="left:${l.p[0].toFixed(1)}px;top:${l.p[1].toFixed(1)}px">${l.env ? '' : `<i style="background:${/^#[0-9a-f]{6}$/i.test(l.colour) ? l.colour : '#999'}"></i>`}<span class="t3-n">${esc(l.text)}</span>${tagTemp(l.temp)}${l.say ? '<em>' + esc(l.say) + '</em>' : ''}${l.care ? '<em class="t3-care">' + esc(l.care) + '</em>' : ''}</span>`
            )
            .join('');

      if (tags._drawn !== html) {
        // what was drawn, not what the page shows now: a translated page shows other words
        // Tags are redrawn as the picture turns; a keyboard focus on one must survive that.
        const held =
          tags.contains(document.activeElement) && document.activeElement.dataset
            ? document.activeElement.dataset.id
            : '';
        tags._drawn = html;
        tags.innerHTML = html;
        if (held) {
          const again = [...tags.children].find(c => c.dataset.id === held);
          if (again) again.focus({ preventScroll: true });
        }
      }
    }

    /* ---- the engineering drawing ---- */
    function renderDrawing(M, items, live) {
      tags.innerHTML = '';
      tags._drawn = null;
      sizeTargets(canvas.width, canvas.height);

      // Pass 1: surface direction, part id and depth for every visible solid.
      // The case, door and spools are left out unless "Show the case" is on,
      // so the mechanism inside reads clearly.
      gl.bindFramebuffer(gl.FRAMEBUFFER, gbFb);
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0.5, 0.5, 1, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.useProgram(P.gbuf.p);
      gl.uniformMatrix4fv(P.gbuf.u.uVP, false, M.VP);
      const ids = new Map();
      let next = 1;

      const idOf = it => {
        if (it.printed) return 200 + Math.max(0, Math.min(3, it.tool || 0));
        const k = it.id || `m${items.indexOf(it)}`;
        if (!ids.has(k)) ids.set(k, 1 + (next++ % 190));
        return ids.get(k);
      };

      items.forEach(it => {
        if (it.mat.kind === 'glass' || it.rest) return;
        if (!shared.showCase && (it.shell || it.lining || (it.id >= 20 && it.id < 30))) return;
        gl.uniform1f(P.gbuf.u.uId, idOf(it));
        drawItem(P.gbuf, it);
      });

      gl.bindFramebuffer(gl.FRAMEBUFFER, null);

      // Pass 2: ink.
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.disable(gl.DEPTH_TEST);
      gl.useProgram(P.ink.p);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, gbTex);
      gl.uniform1i(P.ink.u.uG, 0);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, gbDepth);
      gl.uniform1i(P.ink.u.uD, 1);
      const px = Math.max(1, (canvas.width / shared.W) * 0.6);

      gl.uniform2f(P.ink.u.uPx, px / canvas.width, px / canvas.height);
      gl.uniform1f(P.ink.u.uDepthK, 1.0);
      const heads = shared.state.toolheads || {},
        toolCol = [];

      for (let t = 0; t < 4; t++) {
        const hc = srgb((heads[`T${t}`] || {}).filament_color_hex) || [0.6, 0.6, 0.62];
        toolCol.push(...hc.map(c => Math.pow(c, 1 / 2.2)));
      }
      gl.uniform3fv(P.ink.u.uToolCol, toolCol);
      const headNo = n => Object.keys(shared.state.toolheads || {}).indexOf(n);
      const selKey =
        shared.selected === 'bed'
          ? 2
          : shared.selected === 'chamber'
            ? 3
            : shared.selected.startsWith('head:')
              ? 10 + headNo(shared.selected.slice(5))
              : shared.selected.startsWith('spool:')
                ? 20 + headNo(shared.selected.slice(6))
                : shared.selected.startsWith('obj:')
                  ? 40 + shared.pickNames.indexOf(shared.selected.slice(4))
                  : -1;

      gl.uniform1f(P.ink.u.uSelId, ids.has(selKey) ? ids.get(selKey) : -1);
      gl.bindVertexArray(null);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      drawSheet(M, live);
    }

    /* The sheet over the ink, as SVG so its text stays sharp: a zoned
     * border, the build volume as a phantom line, the plate's centre lines,
     * live dimensions, the heads' balloons, numbered item balloons with
     * leaders, a parts list, notes and a title block. Narrow screens drop the
     * parts list and notes before anything else. */
    function drawSheet(M, live) {
      const P2 = (x, y, z) => project(M.VP, x, y, z);
      const f1 = v => v.toFixed(1);

      const line = (a, b, cls) => {
        const p = P2(...a),
          q = P2(...b);
        return `<line class="${cls}" x1="${f1(p[0])}" y1="${f1(p[1])}" x2="${f1(q[0])}" y2="${f1(q[1])}"/>`;
      };

      const T = live.bedTop,
        out = [],
        st = shared.state || {},
        nb = '\u00a0',
        [x, y, z] = shared.pos,
        v = shared.viewName;

      // The 270 mm cube the nozzle can reach, as a phantom (dash-dot) line.
      const c = [
        [0, 0],
        [BED, 0],
        [BED, BED],
        [0, BED]
      ];

      for (let i = 0; i < 4; i++) {
        const [a, b] = [c[i], c[(i + 1) % 4]];
        out.push(
          line([...a, TIP - BED], [...b, TIP - BED], 'ph'),
          line([...a, TIP], [...b, TIP], 'ph'),
          line([...a, TIP - BED], [...a, TIP], 'ph')
        );
      }

      // The plate's centre lines (chain lines), and the nozzle's position on it.
      out.push(line([135, -12, T], [135, 282, T], 'cl'), line([-12, 135, T], [282, 135, T], 'cl'));
      const tip = P2(x, y, T);

      out.push(
        `<circle class="mk" cx="${f1(tip[0])}" cy="${f1(tip[1])}" r="3.5"/><line class="mk" x1="${f1(tip[0] - 7)}" y1="${f1(tip[1])}" x2="${f1(tip[0] + 7)}" y2="${f1(tip[1])}"/><line class="mk" x1="${f1(tip[0])}" y1="${f1(tip[1] - 7)}" x2="${f1(tip[0])}" y2="${f1(tip[1] + 7)}"/>`
      );

      const dim = (a, b, off, label) => {
        const pa = P2(...a),
          pb = P2(...b),
          da = P2(a[0] + off[0], a[1] + off[1], a[2] + off[2]),
          db = P2(b[0] + off[0], b[1] + off[1], b[2] + off[2]);
        const horiz = Math.abs(db[0] - da[0]) > Math.abs(db[1] - da[1]),
          mx = (da[0] + db[0]) / 2,
          my = (da[1] + db[1]) / 2;

        out.push(
          `<line class="ext" x1="${f1(pa[0])}" y1="${f1(pa[1])}" x2="${f1(da[0])}" y2="${f1(da[1])}"/><line class="ext" x1="${f1(pb[0])}" y1="${f1(pb[1])}" x2="${f1(db[0])}" y2="${f1(db[1])}"/>`,
          `<line class="dl" x1="${f1(da[0])}" y1="${f1(da[1])}" x2="${f1(db[0])}" y2="${f1(db[1])}" marker-start="url(#t3a)" marker-end="url(#t3a)"/>`,
          `<text class="dt" x="${f1(mx + (horiz ? 0 : 7))}" y="${f1(my + (horiz ? -5 : 4))}" text-anchor="${horiz ? 'middle' : 'start'}">${label}</text>`
        );
      };

      if (v !== 'top') dim([BED + 8, 0, T], [BED + 8, 0, TIP], [40, 0, 0], `Z${nb}${z.toFixed(2)}`);
      if (v === 'front') dim([0, 0, T], [x, 0, T], [0, 0, -34], `X${nb}${x.toFixed(1)}`);
      if (v === 'top') {
        dim([0, -8, TIP], [x, -8, TIP], [0, -40, 0], `X${nb}${x.toFixed(1)}`);
        dim([0, 0, TIP], [0, y, TIP], [-46, 0, 0], `Y${nb}${y.toFixed(1)}`);
      }

      // The print's height so far, against its full height (from its own file).
      const pr = shared.print && shared.print.file === st.current_file ? shared.print : null;

      if (pr && v !== 'top' && ['printing', 'paused', 'complete'].includes(st.state)) {
        const L = pr.layers,
          cur = st.layer && st.layer.current ? Math.min(L.length, st.layer.current) : 0;
        const done = st.state === 'complete' ? pr.top : cur ? L[cur - 1].z : Math.min(z, pr.top);
        const px0 = pr.centre[0] - pr.size / 2 - 6;
        dim(
          [px0, pr.centre[1], T],
          [px0, pr.centre[1], T + done],
          [-30, 0, 0],
          `${done.toFixed(1)}/${pr.top.toFixed(1)}`
        );
      }

      // The case's size: estimated from Snapmaker's picture, hence the ≈.
      if (shared.showCase && v === 'front') {
        dim(
          [BODY.x0, BODY.y0, 0],
          [BODY.x1, BODY.y0, 0],
          [0, 0, -46],
          `≈${BODY.x1 - BODY.x0}${nb}mm`
        );
        dim([BODY.x0, BODY.y0, 0], [BODY.x0, BODY.y0, BODY.z1], [-150, 0, 0], `≈${BODY.z1}${nb}mm`);
      }

      if (shared.showCase && v === 'top') {
        dim(
          [BODY.x0, BODY.y0, BODY.z1],
          [BODY.x1, BODY.y0, BODY.z1],
          [0, -40, 0],
          `≈${BODY.x1 - BODY.x0}${nb}mm`
        );
        dim(
          [BODY.x1, BODY.y0, BODY.z1],
          [BODY.x1, BODY.yb, BODY.z1],
          [110, 0, 0],
          `≈${BODY.yb - BODY.y0}${nb}mm`
        );
      }

      // The heads' balloons: the drafting way of naming parts.
      shared.labels.forEach(l => {
        const p = P2(...l.at),
          sw = /^#[0-9a-f]{6}$/i.test(l.colour) ? l.colour : '#999';
        const cls = l.fault ? ' fault' : shared.selected === l.id ? ' sel' : '';
        out.push(
          `<g class="bal${cls}" data-id="${esc(l.id)}"><circle cx="${f1(p[0])}" cy="${f1(p[1] - 14)}" r="11"/><text x="${f1(p[0])}" y="${f1(p[1] - 10.5)}" text-anchor="middle">${esc(l.text)}</text><rect x="${f1(p[0] + 13)}" y="${f1(p[1] - 18)}" width="7" height="7" style="fill:${sw}"/></g>`
        );
        if (l.fault || (l.hot && !l.on))
          out.push(
            `<text class="note${l.fault ? ' fault' : ''}" x="${f1(p[0])}" y="${f1(p[1] - 30)}" text-anchor="middle">${l.fault ? 'FAULT' : Math.round(l.temp) + '°'}</text>`
          );
      });

      // Item balloons with leaders, matching the parts list.
      const heads = Object.entries(st.toolheads || {});
      const loaded = heads
        .map(([n, d]) =>
          `${n}${nb}${String(d.filament_color_name || d.filament_material || '').slice(0, 12)}`.trim()
        )
        .join(', ');
      const items = [
        {
          n: 1,
          what: 'Toolhead',
          qty: heads.length || 4,
          note: loaded || 'Tool changer, four heads',
          at: [DOCK.xs[3], DOCK.y, DOCK.tip + HEAD.h],
          pick: null
        },
        {
          n: 2,
          what: 'Build plate, PEI',
          qty: 1,
          note: `${PLATE.w}${nb}×${nb}${PLATE.d}`,
          at: [BED, 8, T],
          pick: 'bed'
        },
        {
          n: 3,
          what: 'X beam, carbon',
          qty: 2,
          note: 'Moves in Y with the gantry',
          at: [BED - 20, y, RAIL_Z + 7]
        },
        {
          n: 4,
          what: 'Frame extrusion ≈',
          qty: 10,
          note: '20×20, typical, not measured',
          at: [304, -68, 250],
          inside: true
        },
        {
          n: 5,
          what: 'XY motors ≈',
          qty: 2,
          note: 'CoreXY, position estimated',
          at: [304, 303, 421],
          inside: true
        },
        {
          n: 6,
          what: 'Z screw, motor ≈',
          qty: 1,
          note: 'Position estimated',
          at: [135, 305, 150],
          inside: true
        }
      ];

      if (pr)
        items.push({
          n: 7,
          what: 'Print',
          qty: pr.objects.length || 1,
          note: `${String(pr.file).slice(0, 26)}, ${pr.layers.length} layers, ${pr.top.toFixed(1)}${nb}mm`,
          at: [pr.centre[0] + pr.size / 2, pr.centre[1], T + Math.min(pr.top, z) * 0.6]
        });

      const placedB = [];

      items.forEach(it => {
        if (it.inside && shared.showCase) return;
        const a = P2(...it.at);
        if (a[0] < 0 || a[0] > shared.W || a[1] < 0 || a[1] > shared.H) return;
        const sx = a[0] > shared.W / 2 ? 1 : -1;
        let bx = a[0] + sx * 46,
          by = a[1] - 30;

        for (let k = 0; k < 6 && placedB.some(p => Math.hypot(p[0] - bx, p[1] - by) < 24); k++)
          by -= 24;
        placedB.push([bx, by]);
        const d = Math.hypot(bx - a[0], by - a[1]) || 1,
          ex = bx - ((bx - a[0]) / d) * 9.5,
          ey = by - ((by - a[1]) / d) * 9.5;

        out.push(
          `<g class="item${it.pick && shared.selected === it.pick ? ' sel' : ''}"${it.pick ? ` data-id="${it.pick}"` : ''}><line class="ld" x1="${f1(a[0])}" y1="${f1(a[1])}" x2="${f1(ex)}" y2="${f1(ey)}"/><circle class="dot" cx="${f1(a[0])}" cy="${f1(a[1])}" r="1.8"/><circle cx="${f1(bx)}" cy="${f1(by)}" r="9.5"/><text x="${f1(bx)}" y="${f1(by + 3.6)}" text-anchor="middle">${it.n}</text></g>`
        );
      });

      // Zoned border: numbers along the top and bottom, letters down the sides.
      const m = 14,
        cols = Math.max(4, Math.round(shared.W / 130)),
        rows = Math.max(3, Math.round(shared.H / 120));
      let zone = `<rect class="border" x="3.5" y="3.5" width="${shared.W - 7}" height="${shared.H - 7}"/><rect class="frame" x="${m + 0.5}" y="${m + 0.5}" width="${shared.W - 2 * m - 1}" height="${shared.H - 2 * m - 1}"/>`;

      for (let i = 0; i < cols; i++) {
        const cx = m + ((shared.W - 2 * m) * (i + 0.5)) / cols,
          xx = Math.round(m + ((shared.W - 2 * m) * i) / cols) + 0.5;
        if (i)
          zone += `<line class="zt" x1="${xx}" y1="3.5" x2="${xx}" y2="${m}"/><line class="zt" x1="${xx}" y1="${shared.H - m}" x2="${xx}" y2="${shared.H - 3.5}"/>`;
        zone += `<text class="zn" x="${f1(cx)}" y="${m - 3.5}" text-anchor="middle">${i + 1}</text><text class="zn" x="${f1(cx)}" y="${shared.H - 4.5}" text-anchor="middle">${i + 1}</text>`;
      }

      for (let j = 0; j < rows; j++) {
        const cy = m + ((shared.H - 2 * m) * (j + 0.5)) / rows,
          yy = Math.round(m + ((shared.H - 2 * m) * j) / rows) + 0.5,
          ch = String.fromCharCode(65 + j);
        if (j)
          zone += `<line class="zt" x1="3.5" y1="${yy}" x2="${m}" y2="${yy}"/><line class="zt" x1="${shared.W - m}" y1="${yy}" x2="${shared.W - 3.5}" y2="${yy}"/>`;
        zone += `<text class="zn" x="${m / 2 + 1.5}" y="${f1(cy + 3)}" text-anchor="middle">${ch}</text><text class="zn" x="${shared.W - m / 2 - 1.5}" y="${f1(cy + 3)}" text-anchor="middle">${ch}</text>`;
      }

      // Title block: two rows of cells, with the third-angle projection symbol.
      const layer = st.layer || { current: 0, total: 0 },
        scale = Math.max(1, Math.round(96 / 25.4 / M.pxPerMm));
      const wide = shared.W >= 560,
        bw = Math.min(shared.W - 2 * m - 8, wide ? 430 : 300),
        rh = 24,
        bx0 = shared.W - m - 4 - bw,
        by0 = shared.H - m - 4 - rh * 2;
      const today = new Date().toISOString().slice(0, 10);
      const viewWord = { iso: 'Angled', front: 'Front', top: 'Top', print: 'Print' }[v] || 'Turned';
      const row1 = wide
        ? [
            ['Title', 'U1 general arrangement, live', 0.46],
            ['Dwg no.', 'DV1-U1-GA-01', 0.26],
            ['Sheet', '1 of 1', 0.12],
            ['Rev', 'Live', 0.16]
          ]
        : [
            ['Title', 'U1 arrangement, live', 0.62],
            ['Dwg no.', 'DV1-GA-01', 0.38]
          ];
      const row2 = wide
        ? [
            ['Printer', st.printer_name || 'Printer', 0.3],
            ['View', viewWord, 0.14],
            ['Scale', `1:${scale}`, 0.12],
            ['Units', 'mm', 0.1],
            ['Layer', layer.total ? `${layer.current}/${layer.total}` : '-', 0.16],
            ['Date', today, 0.18]
          ]
        : [
            ['Printer', st.printer_name || 'Printer', 0.4],
            ['View', viewWord, 0.2],
            ['Scale', `1:${scale}`, 0.18],
            ['Layer', layer.total ? `${layer.current}/${layer.total}` : '-', 0.22]
          ];
      let tb = `<rect class="tb" x="${bx0 + 0.5}" y="${by0 + 0.5}" width="${bw}" height="${rh * 2}"/><line class="tl" x1="${bx0}" y1="${by0 + rh + 0.5}" x2="${bx0 + bw}" y2="${by0 + rh + 0.5}"/>`;

      [
        [row1, by0],
        [row2, by0 + rh]
      ].forEach(([cells, yy]) => {
        let cx = bx0;
        cells.forEach(([k, val, f], i) => {
          const w = f * bw,
            max = Math.max(4, Math.floor((w - 8) / 6.4));
          tb += `<text class="tk" x="${f1(cx + 4)}" y="${yy + 9}">${k}</text><text class="tv" x="${f1(cx + 4)}" y="${yy + 20}">${esc(String(val).slice(0, max))}</text>`;
          cx += w;
          if (i < cells.length - 1)
            tb += `<line class="tl" x1="${Math.round(cx) + 0.5}" y1="${yy}" x2="${Math.round(cx) + 0.5}" y2="${yy + rh}"/>`;
        });
      });

      // Third-angle projection symbol, left of the title block.
      const sx0 = bx0 - 52,
        sy0 = by0 + 10;

      if (wide)
        tb += `<g class="proj"><line x1="${sx0}" y1="${sy0 + 14}" x2="${sx0 + 46}" y2="${sy0 + 14}"/><line x1="${sx0 + 32}" y1="${sy0}" x2="${sx0 + 32}" y2="${sy0 + 28}"/><path d="M${sx0 + 2} ${sy0 + 8}L${sx0 + 20} ${sy0 + 5}L${sx0 + 20} ${sy0 + 23}L${sx0 + 2} ${sy0 + 20}Z"/><circle cx="${sx0 + 32}" cy="${sy0 + 14}" r="9"/><circle cx="${sx0 + 32}" cy="${sy0 + 14}" r="5"/></g>`;

      // Parts list, top left, and notes, bottom left, when there's room.
      let bom = '';

      if (shared.W >= 640) {
        const full = shared.W >= 1000,
          cw = full ? [24, 150, 34, 172] : [20, 132, 26],
          tw = cw.reduce((a, b) => a + b, 0),
          bx = m + 8,
          by = m + 8,
          lh = 15;
        const rowsB = items.map(it =>
          full ? [it.n, it.what, it.qty, it.note] : [it.n, it.what, it.qty]
        );

        bom += `<g class="bom"><rect class="tb" x="${bx + 0.5}" y="${by + 0.5}" width="${tw}" height="${lh * (rowsB.length + 1)}"/>`;
        [full ? ['Item', 'Description', 'Qty', 'Notes'] : ['Item', 'Description', 'Qty']]
          .concat(rowsB)
          .forEach((r, i) => {
            let cx = bx;
            r.forEach((val, j) => {
              const max = Math.floor((cw[j] - 6) / 6.1);
              bom += `<text class="${i ? 'bv' : 'tk'}" x="${cx + 4}" y="${by + lh * i + 11}">${esc(String(val)).slice(0, max)}</text>`;
              cx += cw[j];
              if (j < cw.length - 1)
                bom += `<line class="tl" x1="${cx + 0.5}" y1="${by}" x2="${cx + 0.5}" y2="${by + lh * (rowsB.length + 1)}"/>`;
            });

            if (i)
              bom += `<line class="tl" x1="${bx}" y1="${by + lh * i + 0.5}" x2="${bx + tw}" y2="${by + lh * i + 0.5}"/>`;
          });

        bom += '</g>';
      }

      if (shared.W >= 860) {
        const notes = [
          'Notes',
          '1. Dimensions in mm. Live: positions follow the printer.',
          "2. ≈ estimated from Snapmaker's product picture and specs.",
          '3. Frame, motors and lead screw: typical, not measured.',
          '4. Phantom line: the 270 mm build volume.'
        ];
        bom += `<g class="notes">${notes.map((t, i) => `<text class="${i ? 'nv' : 'tk'}" x="${m + 10}" y="${shared.H - m - 8 - (notes.length - 1 - i) * 13}">${esc(t)}</text>`).join('')}</g>`;
      }

      inkSvg.setAttribute('viewBox', `0 0 ${shared.W} ${shared.H}`);
      inkSvg.innerHTML =
        `<defs><marker id="t3a" viewBox="0 0 10 4" refX="10" refY="2" markerWidth="10" markerHeight="4" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L10 2L0 4z"/></marker></defs>` +
        out.join('') +
        zone +
        bom +
        tb;
    }

    /* ---- picking: draw ids into an offscreen buffer and read one pixel ---- */
    function pickAt(px, py) {
      if (!shared.state) return null;
      resize();
      sizeTargets(canvas.width, canvas.height);
      const live = liveScene(),
        all = allItems(live),
        M = matrices();
      const items = shared.style === 'drawing' ? all : withCase(all);

      gl.bindFramebuffer(gl.FRAMEBUFFER, gbFb);
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.useProgram(P.id.p);
      gl.uniformMatrix4fv(P.id.u.uVP, false, M.VP);
      items.forEach(it => {
        if (
          shared.style === 'drawing' &&
          !shared.showCase &&
          (it.shell || it.lining || (it.id >= 20 && it.id < 30))
        )
          return;

        if (it.mat.kind === 'glass' || it.rest || (it.mat.a != null && it.mat.a < 0.5)) return;
        gl.uniform1f(P.id.u.uId, it.id || 0);
        drawItem(P.id, it);
      });

      const out = new Uint8Array(4),
        k = canvas.width / shared.W;

      gl.readPixels(
        Math.round(px * k),
        Math.round(canvas.height - py * k),
        1,
        1,
        gl.RGBA,
        gl.UNSIGNED_BYTE,
        out
      );
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      const id = out[0],
        names = Object.keys(shared.state.toolheads || {});
      if (id === 2) return 'bed';
      if (id === 3) return 'chamber'; // the chamber's light bars
      if (id >= 10 && id < 14) return names[id - 10] ? `head:${names[id - 10]}` : null;
      if (id >= 20 && id < 24) return names[id - 20] ? `spool:${names[id - 20]}` : null;
      if (id >= 40 && shared.pickNames[id - 40]) return `obj:${shared.pickNames[id - 40]}`;

      return null;
    }

    return { pickAt, renderDrawing, renderTags };
  }

  return { install };
})();

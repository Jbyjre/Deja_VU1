/* The Slicer, the Cut tool and the files for shapes that were edited.
 *
 * Cut: a plane (flat, front or side, tilted if wanted) is placed with a height, the 3D view shows it and the line where it goes through the
 * model, and Cut makes the parts as objects of their own (slicer-model.js cutObject, the geometry is slicer-cut.js). The panel takes the place
 * of the object's numbers while the tool is on. The plane can also be dragged in the view: by the handle at its middle (an arrow along the way
 * it moves) or by its border, and only along the way it faces, so a drag never tilts it.
 *
 * Edited shapes: a cut or split piece holds a shape that is in no file, and a painted model holds paint its file does not have. Before the plate
 * is sliced, and before the project is remembered, each is saved to Files (cut-<code>.stl, or paint-<code>.3mf with its painting; the code
 * follows the bytes, so the same shape is one file) and the object points at it.
 * The engine then slices what is on the plate, not the model the piece came from. */
'use strict';
(() => {
  const { state, q, qa, on, esc, fmt, say, clamp } = SL;
  const M = window.SlicerModel,
    C = window.SlicerCut;
  const P = () => state.model,
    S = () => state.view;

  /* ---- edited shapes become files ----------------------------------------------------------------------------------------------- */
  /* A shape with no painting is an STL; a painted one is a 3MF whose triangles carry the paint (slicer-paintcore.js), named by a code that
     follows the shape and its paint, so the same thing is one file. */
  const files = new WeakMap(); // mesh -> the STL made for it, once
  const painted = new WeakMap(); // object -> { paint, supports, file }: the 3MF made for this painting, once
  const saved = new Map(); // key -> the name the library gave it, for this visit
  const P3 = () => window.SlicerPaint;
  const isPainted = o => !!P3() && (P3().has(o.paint) || P3().has(o.supports));

  async function shapeFile(o) {
    if (isPainted(o)) {
      const was = painted.get(o);
      if (was && was.paint === o.paint && was.supports === o.supports && was.mesh === o.mesh)
        return was.file;
      const bytes = await P3().painted3mf(o.mesh.positions, o.paint, o.supports, o.name);
      const file = { bytes, key: C.fingerprint(bytes), ext: '3mf', prefix: 'paint' };
      painted.set(o, { paint: o.paint, supports: o.supports, mesh: o.mesh, file });
      return file;
    }

    let f = files.get(o.mesh);

    if (!f) {
      const bytes = C.stlBytes(o.mesh.positions);
      f = { bytes, key: C.fingerprint(bytes), ext: 'stl', prefix: 'cut' };
      files.set(o.mesh, f);
    }

    return f;
  }

  async function ensure(objects) {
    for (const o of objects) {
      if (!o.edited) continue;
      const f = await shapeFile(o);
      if (o.sourceName && o.srcKey === f.key) continue;
      const wanted = `${f.prefix}-${f.key}.${f.ext}`;
      let name = saved.get(f.key);

      if (!name) {
        const res = await fetch('/api/files/upload?name=' + encodeURIComponent(wanted), {
          method: 'POST',
          body: f.bytes
        });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(body.error || `The shape of ${o.name} could not be saved`);
        name = body.name || wanted;
        saved.set(f.key, name);
      }

      o.sourceName = name;
      o.srcKey = f.key;
      o.local = null;
      o.file = name;
      o.item = null;
    }
  }

  SL.sources = { ensure, shapeFile };

  /* ---- the Cut tool ------------------------------------------------------------------------------------------------------------- */
  /* `up` is the part on the side the plane's normal points to. Every sentence is whole, one per case, so a translation can word each one. */
  const KINDS = {
    z: {
      label: 'Flat',
      tip: 'A flat cut: a top part and a bottom part',
      up: 'Top part',
      down: 'Bottom part',
      tilt: ['X', 'Y'],
      word: 'Height',
      sizes: (a, b) => `The top part is ${a} mm thick and the bottom part ${b} mm.`,
      both: 'Cut into a top part and a bottom part. Ctrl Z puts the model back.',
      gone: {
        upper: 'Cut. The top part was removed. Ctrl Z puts the model back.',
        lower: 'Cut. The bottom part was removed. Ctrl Z puts the model back.'
      },
      pins: {
        lower: 'The pins stand on the bottom part and the sockets go into the top part.',
        upper: 'The pins stand on the top part and the sockets go into the bottom part.'
      }
    },
    y: {
      label: 'Front',
      tip: 'An upright cut that runs left to right: a back part and a front part',
      up: 'Back part',
      down: 'Front part',
      tilt: ['Z', 'X'],
      word: 'Position',
      sizes: (a, b) => `The back part is ${a} mm deep and the front part ${b} mm.`,
      both: 'Cut into a back part and a front part. Ctrl Z puts the model back.',
      gone: {
        upper: 'Cut. The back part was removed. Ctrl Z puts the model back.',
        lower: 'Cut. The front part was removed. Ctrl Z puts the model back.'
      },
      pins: {
        lower: 'The pins stand on the front part and the sockets go into the back part.',
        upper: 'The pins stand on the back part and the sockets go into the front part.'
      }
    },
    x: {
      label: 'Side',
      tip: 'An upright cut that runs front to back: a right part and a left part',
      up: 'Right part',
      down: 'Left part',
      tilt: ['Y', 'Z'],
      word: 'Position',
      sizes: (a, b) => `The right part is ${a} mm wide and the left part ${b} mm.`,
      both: 'Cut into a right part and a left part. Ctrl Z puts the model back.',
      gone: {
        upper: 'Cut. The right part was removed. Ctrl Z puts the model back.',
        lower: 'Cut. The left part was removed. Ctrl Z puts the model back.'
      },
      pins: {
        lower: 'The pins stand on the left part and the sockets go into the right part.',
        upper: 'The pins stand on the right part and the sockets go into the left part.'
      }
    }
  };
  const prefs = {
    kind: 'z',
    keepUpper: true,
    keepLower: true,
    placeUpper: true,
    placeLower: false, // remembered from one cut to the next
    pins: false,
    pinD: 5,
    pinH: 6,
    pinGap: 0.2
  };
  const PIN_LIMITS = { pinD: [2, 20], pinH: [2, 30], pinGap: [0, 1] };

  /* Pins go on the part that stands with its cut face up, so they print upright; the part laid cut face down gets the sockets, which open
   * onto the plate. With both parts kept and neither laid down, the bottom (left, front) part takes the pins. */
  const pinSide = () => (prefs.placeLower && !prefs.placeUpper ? 'upper' : 'lower');
  const pinsDown = () => prefs.placeLower && prefs.placeUpper;

  const joints = () =>
    prefs.pins && prefs.keepUpper && prefs.keepLower
      ? { on: pinSide(), d: prefs.pinD, h: prefs.pinH, gap: prefs.pinGap }
      : null;

  let cs = null,
    registered = false; // the cut being set up: { id, mesh, world, box, kind, a, b, ratio, reach, quad, preview, stamp, timer }

  const normal = () => C.normalFor(cs.kind, cs.a, cs.b);
  const plane = () => ({ n: normal(), d: cs.reach.lo + cs.ratio * (cs.reach.hi - cs.reach.lo) });
  const extent = () => cs.reach.hi - cs.reach.lo;
  const heightNow = () => cs.ratio * extent();

  function load(o) {
    const world = M.worldShape(o),
      p = world.positions,
      lo = [Infinity, Infinity, Infinity],
      hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < p.length; i += 3)
      for (let k = 0; k < 3; k++) {
        if (p[i + k] < lo[k]) lo[k] = p[i + k];
        if (p[i + k] > hi[k]) hi[k] = p[i + k];
      }

    cs = {
      id: o.id,
      mesh: o.mesh,
      world,
      box: { lo, hi },
      kind: prefs.kind,
      a: 0,
      b: 0,
      ratio: 0.5,
      reach: null,
      quad: null,
      preview: null,
      stamp: 0,
      timer: 0
    };
    reach();
  }

  function reach() {
    cs.reach = C.reach(cs.world.positions, normal());
  }

  /* the plane as a square a little larger than the model, for the 3D view */
  function makeQuad() {
    const { n, d } = plane(),
      { lo, hi } = cs.box,
      mid = [0, 1, 2].map(k => (lo[k] + hi[k]) / 2);
    const off = n[0] * mid[0] + n[1] * mid[1] + n[2] * mid[2] - d,
      c = mid.map((v, k) => v - n[k] * off);
    const pick = Math.abs(n[0]) < 0.6 ? [1, 0, 0] : [0, 1, 0];
    let u = [
      n[1] * pick[2] - n[2] * pick[1],
      n[2] * pick[0] - n[0] * pick[2],
      n[0] * pick[1] - n[1] * pick[0]
    ];
    const ul = Math.hypot(...u);

    u = u.map(v => v / ul);
    const v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]];
    const h = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * 0.58 + 4;
    const at = (s, t) => [0, 1, 2].map(k => c[k] + u[k] * s * h + v[k] * t * h);
    const corners = [at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)];
    const tri = [corners[0], corners[1], corners[2], corners[0], corners[2], corners[3]];
    const L = Math.max(6, h * 0.22),
      handle = [c.map((x, k) => x - n[k] * L), c.map((x, k) => x + n[k] * L)];

    cs.quad = {
      corners,
      u,
      v,
      c,
      n,
      L,
      handle,
      pos: new Float32Array(tri.flat()),
      nrm: new Float32Array(tri.flatMap(() => n))
    };
  }

  /* ---- drawing it into the plate view ------------------------------------------------------------------------------------------- */
  const I4 = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1];

  function lines(v, m, pts, rgba) {
    if (!pts.length) return;
    const gl = v.gl,
      prog = v.lineProg,
      cols = new Float32Array((pts.length / 3) * 4);

    for (let i = 0; i < cols.length; i += 4) cols.set(rgba, i);

    const pos = v.buffer(pts instanceof Float32Array ? pts : new Float32Array(pts)),
      col = v.buffer(cols),
      u = n => gl.getUniformLocation(prog, n);

    gl.useProgram(prog);
    gl.uniformMatrix4fv(u('m'), false, m);
    gl.uniform1i(u('hideTravel'), false);
    gl.uniform1f(u('minZ'), -1e8);
    gl.uniform1f(u('maxZ'), 1e8);
    gl.uniform1f(u('minLayer'), -1e8);
    gl.uniform1f(u('maxLayer'), 1e8);
    const lq = gl.getAttribLocation(prog, 'q');

    gl.disableVertexAttribArray(lq);
    gl.vertexAttrib1f(lq, -1);
    const a = v.attrib(prog, 'p', pos, 3),
      b = v.attrib(prog, 'k', col, 4);

    gl.drawArrays(gl.LINES, 0, pts.length / 3);
    gl.disableVertexAttribArray(a);
    gl.disableVertexAttribArray(b);
    gl.deleteBuffer(pos);
    gl.deleteBuffer(col);
  }

  function circle(out, c, r, u, v) {
    const at = t => [0, 1, 2].map(k => c[k] + r * (Math.cos(t) * u[k] + Math.sin(t) * v[k]));
    for (let i = 0; i < 24; i++)
      out.push(...at((i / 24) * 2 * Math.PI), ...at(((i + 1) / 24) * 2 * Math.PI));
  }

  function drawPlane(v, m, light) {
    if (!cs || state.tool !== 'cut' || !cs.quad || state.page === 'preview') return;
    const gl = v.gl,
      u = v.uniforms(v.objProg, m, light),
      pos = v.buffer(cs.quad.pos),
      nrm = v.buffer(cs.quad.nrm);
    const entry = { pos, nrm, col: null, count: 6 };

    gl.depthMask(false);
    v.drawItem(u, entry, { model: I4, nmat: I3, base: v.accent, lit: 0, alpha: 0.24 }); // where the plane is in front of the model
    gl.disable(gl.DEPTH_TEST);
    v.drawItem(u, entry, { model: I4, nmat: I3, base: v.accent, lit: 0, alpha: 0.1 }); // and, fainter, where the model hides it
    const c = cs.quad.corners,
      edge = [];

    for (let i = 0; i < 4; i++) edge.push(...c[i], ...c[(i + 1) % 4]);
    lines(v, m, edge, [...v.accent, 0.95]);

    // the handle: a line along the way the plane moves with an arrowhead at each end, brighter while it is held or under the pointer
    const [a, b] = cs.quad.handle,
      U = cs.quad.u,
      N = cs.quad.n,
      L = cs.quad.L,
      arrow = [...a, ...b];

    for (const [tip, sgn] of [
      [b, -1],
      [a, 1]
    ])
      for (const side of [-1, 1])
        arrow.push(...tip, ...tip.map((x, k) => x + N[k] * sgn * L * 0.3 + U[k] * side * L * 0.18));

    lines(v, m, arrow, drag.on || drag.hover ? [1, 1, 1, 1] : [...v.accent, 1]);
    if (cs.preview && cs.preview.stamp === cs.stamp) {
      lines(v, m, cs.preview.outline, [1, 0.86, 0.25, 1]);
      const j = cs.preview.joints,
        ring = [];
      if (j) for (const s of j.spots) circle(ring, s, prefs.pinD / 2, cs.quad.u, cs.quad.v);
      lines(v, m, ring, [1, 0.86, 0.25, 1]);
    }

    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.deleteBuffer(pos);
    gl.deleteBuffer(nrm);
  }

  /* ---- dragging the plane in the view ------------------------------------------------------------------------------------------ */
  const drag = { on: false, hover: false, pointer: 0, t0: 0, d0: 0 };

  const segDist = (p, a, b) => {
    const ex = b[0] - a[0],
      ey = b[1] - a[1],
      l2 = ex * ex + ey * ey,
      t = l2 ? clamp(((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / l2, 0, 1) : 0;
    return Math.hypot(p[0] - a[0] - t * ex, p[1] - a[1] - t * ey);
  };

  /* is the pointer on the handle (14 px) or on the plane's border (8 px)? */
  function overPlane(x, y) {
    const v = S();
    if (!v || !cs || !cs.quad || state.tool !== 'cut' || state.page === 'preview') return false;
    const p = [x, y],
      hs = cs.quad.handle.map(w => v.toScreen(w)),
      cs4 = cs.quad.corners.map(w => v.toScreen(w));
    if (segDist(p, hs[0], hs[1]) <= 14) return true;
    for (let i = 0; i < 4; i++) if (segDist(p, cs4[i], cs4[(i + 1) % 4]) <= 8) return true;
    return false;
  }

  /* where the pointer's ray passes closest to the line through the plane's middle along its normal, as a distance along that line */
  function along(x, y) {
    const r = S().rayAt(x, y),
      c = cs.quad.c,
      n = cs.quad.n;
    const w = [r.o[0] - c[0], r.o[1] - c[1], r.o[2] - c[2]],
      b = n[0] * r.d[0] + n[1] * r.d[1] + n[2] * r.d[2];
    const dd = r.d[0] * r.d[0] + r.d[1] * r.d[1] + r.d[2] * r.d[2],
      den = dd - b * b;
    if (Math.abs(den) < 1e-6 * dd) return null; // looking straight along the normal: no way to tell how far
    const nw = n[0] * w[0] + n[1] * w[1] + n[2] * w[2],
      dw = r.d[0] * w[0] + r.d[1] * w[1] + r.d[2] * w[2];
    return (nw * dd - b * dw) / den;
  }

  function bindDrag() {
    const v = S();
    if (!v || bindDrag.done) return;
    bindDrag.done = true;
    const host = v.canvas.parentElement || v.canvas,
      grab = (ev, fn) => host.addEventListener(ev, fn, true);

    grab('pointerdown', e => {
      if (
        e.button !== 0 ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        e.shiftKey ||
        e.target !== v.canvas ||
        !overPlane(e.clientX, e.clientY)
      )
        return;

      const t = along(e.clientX, e.clientY);
      if (t === null) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      try {
        v.canvas.setPointerCapture(e.pointerId);
      } catch (_) {
        /* not capturable */
      }

      Object.assign(drag, { on: true, pointer: e.pointerId, t0: t, d0: plane().d });
      v.canvas.style.cursor = 'grabbing';
    });

    grab('pointermove', e => {
      if (drag.on && e.pointerId === drag.pointer) {
        e.stopImmediatePropagation();
        const t = along(e.clientX, e.clientY);
        if (t === null || !cs) return;
        cs.ratio =
          extent() > 0 ? clamp((drag.d0 + (t - drag.t0) - cs.reach.lo) / extent(), 0, 1) : 0;
        update(true);
        return;
      }

      if (e.buttons || state.tool !== 'cut') {
        if (drag.hover) {
          drag.hover = false;
          v.canvas.style.cursor = '';
        }
        return;
      }

      const over = overPlane(e.clientX, e.clientY);

      if (over !== drag.hover) {
        drag.hover = over;
        v.canvas.style.cursor = over ? 'grab' : '';
        v.draw();
      }
    });

    const stop = e => {
      if (!drag.on || e.pointerId !== drag.pointer) return;
      e.stopImmediatePropagation();
      drag.on = false;
      v.canvas.style.cursor = drag.hover ? 'grab' : '';
      update();
    };

    grab('pointerup', stop);
    grab('pointercancel', stop);
  }

  /* the exact line where the plane meets the model is worked out a moment after the plane stops moving */
  function schedule() {
    clearTimeout(cs.timer);
    const stamp = cs.stamp,
      big = cs.world.positions.length > 3e6;

    cs.timer = setTimeout(
      () => {
        if (!cs || cs.stamp !== stamp) return;
        const j = joints(),
          r = C.cut(cs.world.positions, null, j ? { ...plane(), joints: j } : plane());

        cs.preview = {
          stamp,
          outline: r.outline,
          area: r.capArea,
          through: r.upper.length >= 36 && r.lower.length >= 36,
          issues: r.issues,
          joints: r.joints
        };
        info();
        S() && S().draw();
      },
      big ? 320 : 120
    );
  }

  /* ---- the panel ---------------------------------------------------------------------------------------------------------------- */
  function panel(box, o, kind) {
    if (!registered && S()) {
      S().overlays.push(drawPlane);
      registered = true;
    }
    bindDrag();
    const fresh = !cs || cs.id !== o.id || cs.mesh !== o.mesh;

    if (fresh) load(o);
    else if (kind === 'transform') {
      const keep = { ...cs };
      load(o);
      Object.assign(cs, { kind: keep.kind, a: keep.a, b: keep.b, ratio: keep.ratio });
      reach();
    }

    if (fresh || !q('#sl-cut-go', box)) build(box, o);
    update();
  }

  function leave() {
    drag.on = drag.hover = false;
    if (S()) S().canvas.style.cursor = '';
    if (!cs) return;
    clearTimeout(cs.timer);
    cs = null;
    if (S()) S().draw();
  }

  function build(box, o) {
    const k = KINDS[cs.kind];

    const part = (side, name, keepKey, placeKey) => `<div class="sl-cut-part"><b>${esc(name)}</b>
        <span class="sl-heads" role="group" aria-label="${esc(name)}"><button type="button" class="sl-hc" data-keep="${side}:1" aria-pressed="${prefs[keepKey]}">Keep</button><button type="button" class="sl-hc" data-keep="${side}:0" aria-pressed="${!prefs[keepKey]}">Remove</button></span>
        <label class="sl-switch" title="Turn the part so its flat cut face lies on the plate"><input type="checkbox" data-place="${side}" ${prefs[placeKey] ? 'checked' : ''}><span class="sl-sw" aria-hidden="true"></span>Cut face down</label></div>`;

    box.innerHTML = `
      <div class="sl-ih"><b>Cut</b><span class="sl-cut-name">${esc(o.name)}</span><button type="button" class="sl-ix" id="sl-cut-x" aria-label="Cancel the cut" data-tip="Cancel · Esc">×</button></div>
      <div class="sl-heads" role="group" aria-label="Which way the plane goes">${Object.entries(
        KINDS
      )
        .map(
          ([id, v]) =>
            `<button type="button" class="sl-hc" data-kind="${id}" aria-pressed="${id === cs.kind}" data-tip="${esc(v.tip)}">${esc(v.label)}</button>`
        )
        .join('')}</div>
      <div class="sl-cut-row"><b id="sl-cut-hword">${esc(k.word)}</b><input type="range" id="sl-cut-range" min="0" step="0.1" aria-label="${esc(k.word)}" title="Or drag the arrow on the plane in the view"><input type="number" id="sl-cut-h" step="0.1" aria-label="${esc(k.word)} in millimetres"><i>mm</i></div>
      <div class="sl-cut-row"><b>Tilt</b><label class="sl-cut-t"><span id="sl-cut-al">${k.tilt[0]}</span><input type="number" id="sl-cut-a" min="-89" max="89" step="1" aria-label="Tilt about ${k.tilt[0]}, in degrees"></label>
        <label class="sl-cut-t"><span id="sl-cut-bl">${k.tilt[1]}</span><input type="number" id="sl-cut-b" min="-89" max="89" step="1" aria-label="Tilt about ${k.tilt[1]}, in degrees"></label><i>°</i>
        <button type="button" class="sl-btn sl-mini sl-quiet" id="sl-cut-t0" aria-label="Reset the tilt">Reset</button></div>
      ${part('upper', k.up, 'keepUpper', 'placeUpper')}${part('lower', k.down, 'keepLower', 'placeLower')}
      <div class="sl-cut-row sl-cut-pins"><b>Pins</b><label class="sl-switch" title="Pins on one part and sockets in the other, so the parts line up when you glue them"><input type="checkbox" id="sl-cut-pins" ${prefs.pins ? 'checked' : ''}><span class="sl-sw" aria-hidden="true"></span>Join with pins</label></div>
      <div class="sl-cut-row sl-cut-pinsize" id="sl-cut-pinsize" ${prefs.pins ? '' : 'hidden'}><b>Size</b>
        <label class="sl-cut-t"><span>Ø</span><input type="number" id="sl-cut-pd" min="2" max="20" step="0.5" value="${prefs.pinD}" aria-label="Pin diameter in millimetres"></label>
        <label class="sl-cut-t"><span>H</span><input type="number" id="sl-cut-ph" min="2" max="30" step="0.5" value="${prefs.pinH}" aria-label="Pin height in millimetres"></label>
        <label class="sl-cut-t" title="How much wider and deeper each socket is than its pin"><span>Gap</span><input type="number" id="sl-cut-pg" min="0" max="1" step="0.05" value="${prefs.pinGap}" aria-label="Gap around each pin in millimetres"></label><i>mm</i></div>
      <p class="sl-hint" id="sl-cut-info" role="status" aria-live="polite"></p>
      <div class="sl-ia"><button type="button" class="sl-btn sl-primary" id="sl-cut-go">Cut</button><button type="button" class="sl-btn" id="sl-cut-no">Cancel</button></div>`;
    bind(box);
  }

  function bind(box) {
    for (const b of qa('[data-kind]', box))
      on(b, 'click', () => {
        prefs.kind = cs.kind = b.dataset.kind;
        cs.a = cs.b = 0;
        reach();
        build(box, P().get(cs.id));
        update();
        const again = q(`[data-kind="${cs.kind}"]`, box);
        if (again) again.focus();
      });

    on(q('#sl-cut-range', box), 'input', e => {
      cs.ratio = extent() > 0 ? clamp(Number(e.target.value) / extent(), 0, 1) : 0;
      update(true);
    });
    on(q('#sl-cut-h', box), 'input', e => {
      const v = Number(e.target.value);
      if (Number.isFinite(v)) {
        cs.ratio = extent() > 0 ? clamp(v / extent(), 0, 1) : 0;
        update(true);
      }
    });

    const tilt = (id, key) =>
      on(q(id, box), 'input', e => {
        const v = Number(e.target.value);
        if (Number.isFinite(v)) {
          cs[key] = clamp(v, -89, 89);
          reach();
          update(true);
        }
      });

    tilt('#sl-cut-a', 'a');
    tilt('#sl-cut-b', 'b');
    on(q('#sl-cut-t0', box), 'click', () => {
      cs.a = cs.b = 0;
      reach();
      update();
    });
    for (const b of qa('[data-keep]', box))
      on(b, 'click', () => {
        const [side, keep] = b.dataset.keep.split(':'),
          key = side === 'upper' ? 'keepUpper' : 'keepLower',
          other = side === 'upper' ? 'keepLower' : 'keepUpper';
        prefs[key] = keep === '1';
        if (!prefs.keepUpper && !prefs.keepLower) prefs[other] = true; // at least one part stays
        update();
      });

    for (const c of qa('[data-place]', box))
      on(c, 'change', () => {
        prefs[c.dataset.place === 'upper' ? 'placeUpper' : 'placeLower'] = c.checked;
        update();
      });

    on(q('#sl-cut-pins', box), 'change', e => {
      prefs.pins = e.target.checked;
      q('#sl-cut-pinsize', box).hidden = !prefs.pins;
      update();
    });

    const size = (id, key) => {
      on(q(id, box), 'input', e => {
        const v = Number(e.target.value),
          [lo, hi] = PIN_LIMITS[key];
        if (e.target.value !== '' && Number.isFinite(v)) {
          prefs[key] = clamp(v, lo, hi);
          update(true);
        }
      });

      on(q(id, box), 'change', e => {
        e.target.value = String(prefs[key]);
      }); // a number past the limits shows the one used
    };

    size('#sl-cut-pd', 'pinD');
    size('#sl-cut-ph', 'pinH');
    size('#sl-cut-pg', 'pinGap');
    on(q('#sl-cut-go', box), 'click', apply);
    on(q('#sl-cut-no', box), 'click', cancel);
    on(q('#sl-cut-x', box), 'click', cancel);
    if (box.dataset.cutKeys) return; // the panel is rebuilt in the same box: its key handler is added once
    box.dataset.cutKeys = '1';
    on(box, 'keydown', e => {
      if (!cs || state.tool !== 'cut') return;
      if (e.key === 'Enter' && e.target.matches('input[type="number"]')) {
        e.preventDefault();
        apply();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        cancel();
      }
    });
  }

  /* numbers, words and the plane in the view, from the cut being set up (`moving`: a field or the slider is being used, so leave it alone) */
  function update(moving) {
    if (!cs) return;
    const box = q('#sl-insp');

    cs.stamp++;
    const e = extent(),
      h = heightNow();

    makeQuad();
    if (box) {
      const range = q('#sl-cut-range', box),
        num = q('#sl-cut-h', box),
        a = q('#sl-cut-a', box),
        b = q('#sl-cut-b', box);
      if (range) {
        range.max = String(Math.max(0, +e.toFixed(2)));
        if (moving !== true || document.activeElement !== range)
          range.value = String(+h.toFixed(2));
      }

      if (num && document.activeElement !== num) num.value = String(+h.toFixed(2));
      if (a && document.activeElement !== a) a.value = String(cs.a);
      if (b && document.activeElement !== b) b.value = String(cs.b);
      for (const el of qa('[data-keep]', box)) {
        const [side, keep] = el.dataset.keep.split(':');
        el.setAttribute(
          'aria-pressed',
          String((side === 'upper' ? prefs.keepUpper : prefs.keepLower) === (keep === '1'))
        );
        el.classList.toggle('is-on', el.getAttribute('aria-pressed') === 'true');
      }

      for (const el of qa('[data-kind]', box))
        el.classList.toggle('is-on', el.dataset.kind === cs.kind);
    }

    info();
    schedule();
    if (S()) S().draw();
  }

  function info() {
    const out = q('#sl-cut-info'),
      go = q('#sl-cut-go');
    if (!out || !cs) return;
    const k = KINDS[cs.kind],
      e = extent(),
      h = heightNow(),
      edge = h < 0.05 || h > e - 0.05;
    const settled = cs.preview && cs.preview.stamp === cs.stamp ? cs.preview : null;
    const missed = edge || (settled && !settled.through);

    out.className = 'sl-hint' + (missed ? ' sl-warn' : '');
    if (missed) out.innerHTML = '<span>The plane does not go through the model.</span>';
    else {
      // one text per piece, so each is a whole sentence of its own
      const face = settled ? ` <span>Cut face ${esc(fmt(settled.area, 0))} mm².</span>` : '';
      const bad =
        settled && (settled.issues.openLoops || settled.issues.earFallbacks)
          ? ' <span>The model has gaps here, so the cut face may not close everywhere.</span>'
          : '';
      out.innerHTML = `<span>${esc(k.sizes(fmt(e - h, 1), fmt(h, 1)))}</span>${face}${bad}${pinWords(k, settled)}`;
    }

    if (go) go.disabled = !!missed;
  }

  /* what the pins will be, each case a whole sentence */
  function pinWords(k, settled) {
    if (!prefs.pins) return '';
    if (!prefs.keepUpper || !prefs.keepLower)
      return ' <span>Pins need both parts, so none are made while one part is removed.</span>';
    const j = settled && settled.joints;
    if (!j) return '';
    if (!j.count)
      return ' <span class="sl-warn">There is no room on the cut face for a pin with a 1.2 mm wall around its socket. A smaller diameter may fit.</span>';
    const d = fmt(prefs.pinD, 1),
      hh = fmt(prefs.pinH, 1),
      g = fmt(prefs.pinGap, 2);
    const many =
      j.count === 1
        ? `One pin ${d} mm wide and ${hh} mm tall, in a socket ${g} mm wider and deeper.`
        : `${j.count} pins ${d} mm wide and ${hh} mm tall, each in a socket ${g} mm wider and deeper.`;
    const down = pinsDown()
      ? ' <span class="sl-warn">Both parts lie cut face down, so the pins would point at the plate. Turn Cut face down off for one part.</span>'
      : '';

    return ` <span>${esc(many)}</span> <span>${esc(k.pins[j.on])}</span>${down}`;
  }

  function apply() {
    if (!cs) return;
    const m = P(),
      id = cs.id;
    const r = (() => {
      const j = joints(),
        at = j ? { ...plane(), joints: j } : plane();
      try {
        return m.cutObject(id, {
          plane: at,
          keep: { upper: prefs.keepUpper, lower: prefs.keepLower },
          place: { upper: prefs.placeUpper, lower: prefs.placeLower }
        });
      } catch (e) {
        say(e.message, 'warn');
        return undefined;
      }
    })();
    if (r === undefined) return;
    if (!r) {
      say('The plane does not go through the model, so there is nothing to cut.', 'warn');
      return;
    }
    if (state.tool === 'cut') SL.prepare.setTool('cut'); // pressing the tool again leaves it
    const k = KINDS[prefs.kind];

    say(r.made.length > 1 ? k.both : prefs.keepUpper ? k.gone.lower : k.gone.upper, 'ok');
    if (r.issues.openLoops || r.issues.earFallbacks)
      say(
        'The model has gaps at the cut, so its flat face may not be closed everywhere. Look at the parts before printing.',
        'warn'
      );

    if (r.joints && r.joints.count === 1)
      say(
        'The parts are joined by one pin and its socket. One pin lets them turn, so line them up as you glue.',
        'info'
      );
    else if (r.joints && r.joints.count > 1)
      say(`The parts are joined by ${r.joints.count} pins and their sockets.`, 'info');
    else if (r.joints)
      say('No pin fitted on the cut face, so the parts were cut without pins.', 'warn');

    if (r.lostColours)
      say(
        'The colours painted in the file are not kept in the parts. Each part prints with one head.',
        'info'
      );
  }

  function cancel() {
    if (state.tool === 'cut') SL.prepare.setTool('cut');
  }

  SL.cut = {
    panel,
    leave,
    active: () => !!cs,
    handle: () => (cs && cs.quad && S() ? cs.quad.handle.map(w => S().toScreen(w)) : null)
  };
})();

/* The Slicer, painting: colours (key N) and supports (key L) painted onto a model, as in Snapmaker Orca.
 *
 * Colours: a brush or a fill puts one of the four heads on part of a model; the rest prints with the object's own head. Supports: the same
 * tools mark where supports must go (green) and where they must not (red). The panel takes the place of the object's numbers while a painting
 * tool is on. Each stroke is one Ctrl Z. Shift and a drag erase; Alt and the wheel change the brush size.
 *
 * What is painted is kept per triangle (slicer-paintcore.js holds the maths) and saved with the shape as a 3MF whose triangles carry Orca's own
 * paint codes (slicer-cutui.js saves it), so the engine prints it painted. */
'use strict';
(() => {
  const { state, q, qa, on, esc, say, ic, headColour } = SL;
  const PC = window.SlicerPaint;
  const P = () => state.model,
    S = () => state.view;
  const PAINT_TOOLS = ['paint', 'supports'];
  const prefs = { head: 1, mode: 'brush', radius: 3, angle: 30, support: 1 }; // remembered from one object to the next, for this visit
  const cache = new WeakMap(); // object -> { key, colours }: the view's colours are made again only when something they show changed
  const adjacencies = new WeakMap(); // mesh -> triangles across each edge, for the fill
  let stroke = null,
    ring = null,
    hoverQueued = 0,
    lastHover = null;

  const painting = () => PAINT_TOOLS.includes(state.tool) && state.page !== 'preview';

  const target = () => {
    const m = P(),
      ids = [...m.selected].filter(id => m.get(id) && m.get(id).plate === m.current);
    return ids.length === 1 ? m.get(ids[0]) : null;
  };

  const triangles = o => o.mesh.positions.length / 9;

  /* ---- what the view shows ------------------------------------------------------------------------------------------------------- */
  function coloursFor(o) {
    const n = triangles(o);
    if (state.tool === 'supports' && painting() && target() === o) {
      const key = 's|' + (o.supportsRev || 0) + '|' + n;
      const c = cache.get(o);
      if (c && c.key === key && c.supports === o.supports) return c.colours;
      const colours = PC.supportColours(n, o.supports);
      cache.set(o, { key, colours, supports: o.supports });
      return colours;
    }

    if (!PC.has(o.paint)) return null;
    const heads = [0, 1, 2, 3].map(headColour),
      key =
        'p|' +
        (o.paintRev || 0) +
        '|' +
        o.tool +
        '|' +
        heads
          .flat()
          .map(v => v.toFixed(3))
          .join(',') +
        '|' +
        n;
    const c = cache.get(o);
    if (c && c.key === key && c.paint === o.paint) return c.colours;
    const colours = PC.colours(n, o.paint, o.tool, heads, null);

    cache.set(o, { key, colours, paint: o.paint });

    return colours;
  }

  function redraw(o) {
    const v = S();
    if (v && v.items.has(o.id)) {
      const c = coloursFor(o);
      v.setItemColours(o.id, c);
    }
  }

  /* ---- where the pointer is on the model ------------------------------------------------------------------------------------------ */
  function hitOn(o, x, y, world) {
    const v = S();
    return PC.raycast(world || PC.placed(o.mesh.positions, o.transform), v.rayAt(x, y));
  }

  /* how many screen pixels `mm` millimetres are at a point, for the brush ring */
  function pixelsAt(point, mm) {
    const v = S(),
      m = v.matrix(),
      r = v.canvas.getBoundingClientRect();

    const proj = p => {
      const w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
      return [
        (((m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w + 1) / 2) * r.width + r.left,
        ((1 - (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w) / 2) * r.height + r.top
      ];
    };

    const a = proj(point),
      right = v.planeAxes().right,
      b = proj([point[0] + right[0] * mm, point[1] + right[1] * mm, point[2]]);

    return { at: a, px: Math.max(3, Math.hypot(b[0] - a[0], b[1] - a[1])) };
  }

  function showRing(point, erase) {
    if (!ring) {
      ring = document.createElement('div');
      ring.className = 'sl-brush';
      ring.setAttribute('aria-hidden', 'true');
      SL.root().append(ring);
    }

    if (!point || prefs.mode !== 'brush') {
      ring.hidden = true;
      return;
    }
    const { at, px } = pixelsAt(point, prefs.radius),
      root = SL.root().getBoundingClientRect();

    ring.hidden = false;
    ring.style.width = ring.style.height = px * 2 + 'px';
    ring.style.transform = `translate(${at[0] - root.left - px}px, ${at[1] - root.top - px}px)`;
    ring.classList.toggle('is-erase', !!erase);
    ring.style.setProperty(
      '--brush',
      state.tool === 'supports'
        ? prefs.support === 1
          ? '#33bf6b'
          : '#dc4d4d'
        : `rgb(${headColour(prefs.head - 1)
            .map(c => Math.round(c * 255))
            .join(',')})`
    );
  }

  function hideRing() {
    if (ring) ring.hidden = true;
  }

  /* ---- a stroke ------------------------------------------------------------------------------------------------------------------- */
  const layer = () => (state.tool === 'supports' ? 'supports' : 'paint');

  function begin(o, e) {
    const m = P(),
      key = layer();
    m.checkpoint(); // the stroke is one undo step; the arrays are copied, so the step before keeps its own
    o[key] = o[key] ? o[key].slice() : new Uint8Array(triangles(o));
    stroke = {
      o,
      key,
      world: PC.placed(o.mesh.positions, o.transform),
      last: null,
      changed: 0,
      erase: e.shiftKey,
      pointer: e.pointerId
    };
    apply(e.clientX, e.clientY);
  }

  function value() {
    if (stroke.erase) return 0;
    return stroke.key === 'supports' ? prefs.support : prefs.head;
  }

  function setTris(list) {
    const arr = stroke.o[stroke.key],
      v = value();
    let n = 0;

    for (const t of list)
      if (arr[t] !== v) {
        arr[t] = v;
        n++;
      }

    if (n) {
      stroke.changed += n;
      stroke.o[stroke.key + 'Rev'] = (stroke.o[stroke.key + 'Rev'] || 0) + 1;
    }
  }

  function apply(x, y) {
    const hit = hitOn(stroke.o, x, y, stroke.world);
    showRing(hit && hit.point, stroke.erase);
    if (!hit) {
      stroke.last = null;
      return;
    }
    if (prefs.mode === 'fill') {
      let adj = adjacencies.get(stroke.o.mesh);
      if (!adj) {
        adj = PC.adjacency(stroke.o.mesh.positions);
        adjacencies.set(stroke.o.mesh, adj);
      }
      setTris(PC.fill(stroke.world, adj, hit.tri, prefs.angle));
    } else {
      // a quick drag leaves gaps between pointer events: brush along the line between them too
      const r = prefs.radius,
        from = stroke.last || hit.point,
        d = Math.hypot(...hit.point.map((c, i) => c - from[i])),
        steps = Math.min(40, Math.ceil(d / (r * 0.6)));
      for (let s = 1; s <= Math.max(1, steps); s++) {
        const f = steps ? s / steps : 1;
        setTris(
          PC.brush(
            stroke.world,
            from.map((c, i) => c + (hit.point[i] - c) * f),
            r
          )
        );
      }

      setTris([hit.tri]); // a brush smaller than a triangle still paints the triangle under it
    }

    stroke.last = hit.point;
    redraw(stroke.o);
  }

  function end() {
    if (!stroke) return;
    const { o, key, changed } = stroke,
      m = P();
    stroke = null;
    if (!changed) {
      m.undoStack.pop();
      return;
    } // nothing painted: no empty undo step
    if (!PC.has(o[key])) o[key] = null;
    markEdited(o);
    m.changed('paint', [o.id]);
  }

  /* A painted object is no longer only its file: the shape is saved with its paint before it is sliced (slicer-cutui.js). */
  function markEdited(o) {
    o.edited = true;
    o.srcKey = null;
    o.item = null;
  }

  /* ---- pointer handling: in front of the scene's own, only over the model being painted ---------------------------------------------- */
  function bind() {
    const v = S();
    if (!v || bind.done) return;
    bind.done = true;
    const host = v.canvas.parentElement || v.canvas;

    // in front of the scene's own listeners on the canvas: SL.on has no options, so these are added here with capture
    const grab = (ev, fn, opts) => host.addEventListener(ev, fn, opts || true);

    grab('pointerdown', e => {
      if (
        !painting() ||
        e.button !== 0 ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        e.target !== v.canvas
      )
        return;

      const hit = v.pickAt(e.clientX, e.clientY);
      if (hit.kind !== 'item') return; // the empty plate still turns the view
      const m = P(),
        o = m.get(hit.id);
      if (!o) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (target() !== o) {
        // another model: paint that one next
        m.selected = new Set([o.id]);
        v.select([o.id]);
        SL.prepare.renderObjects();
        SL.prepare.renderInspector();
        SL.prepare.refreshTools();
        SL.prepare.syncScene();
        return;
      }

      try {
        v.canvas.setPointerCapture(e.pointerId);
      } catch (_) {
        /* not capturable */
      }

      begin(o, e);
    });

    grab('pointermove', e => {
      if (!painting()) return;
      if (stroke && e.pointerId === stroke.pointer) {
        e.stopImmediatePropagation();
        if (!hoverQueued)
          hoverQueued = requestAnimationFrame(() => {
            hoverQueued = 0;
            if (stroke) apply(lastHover.x, lastHover.y);
          });

        lastHover = { x: e.clientX, y: e.clientY };
        return;
      }

      lastHover = { x: e.clientX, y: e.clientY, shift: e.shiftKey };
      if (hoverQueued || e.buttons) return;
      hoverQueued = requestAnimationFrame(() => {
        hoverQueued = 0;
        const o = target();
        if (!o || !painting()) return hideRing();
        const hit = hitOn(o, lastHover.x, lastHover.y);
        showRing(hit && hit.point, lastHover.shift);
      });
    });

    const stop = e => {
      if (stroke && e.pointerId === stroke.pointer) {
        e.stopImmediatePropagation();
        end();
      }
    };

    grab('pointerup', stop);
    grab('pointercancel', stop);
    on(host, 'pointerleave', () => {
      if (!stroke) hideRing();
    });

    // Alt and the wheel: the brush size (the wheel alone still zooms)
    grab(
      'wheel',
      e => {
        if (!painting() || !e.altKey) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        prefs.radius = Math.max(0.5, Math.min(30, prefs.radius * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
        const field = q('#sl-p-size');

        if (field) {
          field.value = String(prefs.radius);
          const out = q('#sl-p-size-o');
          if (out) out.textContent = prefs.radius.toFixed(1) + ' mm';
        }

        if (lastHover && target()) {
          const hit = hitOn(target(), lastHover.x, lastHover.y);
          showRing(hit && hit.point, e.shiftKey);
        }
      },
      { capture: true, passive: false }
    );
  }

  /* ---- the panel ---------------------------------------------------------------------------------------------------------------------- */
  function usedHeads(o) {
    const out = new Map();
    if (!o.paint) return out;
    for (let t = 0; t < o.paint.length; t++)
      if (o.paint[t]) out.set(o.paint[t] - 1, (out.get(o.paint[t] - 1) || 0) + 1);
    return out;
  }

  function share(arr, wanted) {
    if (!arr) return 0;
    let n = 0;
    for (let t = 0; t < arr.length; t++) if (arr[t] === wanted) n++;
    return n / arr.length;
  }

  const pct = x => (x > 0 && x < 0.01 ? '<1' : String(Math.round(x * 100)));

  function summary(o) {
    if (state.tool === 'supports') {
      const want = share(o.supports, 1),
        never = share(o.supports, 2);
      if (!want && !never)
        return 'Nothing is painted yet. Paint where supports must go, or where they must not.';
      return I18n.t('Supports here on {a}% of the surface, never on {b}%.', {
        a: pct(want),
        b: pct(never)
      });
    }

    const used = usedHeads(o);

    if (!used.size)
      return I18n.t('Nothing is painted yet: all of it prints with T{head}, its own head.', {
        head: o.tool
      });
    const parts = [...used.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([h, n]) => I18n.t('T{head} on {p}%', { head: h, p: pct(n / o.paint.length) }));

    return I18n.t('Painted: {parts}. The rest prints with T{head}, its own head.', {
      parts: parts.join(', '),
      head: o.tool
    });
  }

  /* Supports painted on an object whose supports are off print nothing (Snapmaker Orca warns the same): a sentence and a button. */
  function supportsNote(o) {
    if (state.tool !== 'supports' || !o.supports || !o.supports.includes(1)) return '';
    const own = o.settings.enable_support,
      overall = state.overrides ? state.overrides.enable_support : undefined;
    const on_ =
      own === true ||
      own === '1' ||
      own === 1 ||
      ((own === undefined || own === '') && (overall === true || overall === '1' || overall === 1));
    if (on_) return '';
    const off = own === false || own === '0' || own === 0;

    return `<p class="sl-p-warn" role="status">${off ? 'Supports are off for this object, so the green spots print no supports.' : 'Unless the print settings turn supports on, the green spots print no supports.'}</p>
      <div class="sl-ia"><button type="button" class="sl-btn" id="sl-p-supon">Turn supports on for this object</button></div>`;
  }

  function panel(box, o, kind) {
    bind();
    if (kind === 'transform' && box.dataset.paint === String(o.id) + state.tool) {
      refreshSummary(o);
      return;
    }
    box.dataset.paint = String(o.id) + state.tool;
    const colours = state.tool === 'paint',
      n = triangles(o);
    const heads = [0, 1, 2, 3]
      .map(h => {
        const rgb = headColour(h)
          .map(c => Math.round(c * 255))
          .join(',');
        return `<button type="button" class="sl-hc${prefs.head === h + 1 ? ' is-on' : ''}" data-phead="${h + 1}" aria-pressed="${prefs.head === h + 1}" aria-label="${esc(I18n.t('Paint with head T{head}', { head: h }))}" style="--c: rgb(${rgb})"><i></i><span>T${h}</span></button>`;
      })
      .join('');
    const manual = /manual/.test(String(o.settings.support_type || ''));

    box.innerHTML = `
      <div class="sl-ih"><b>${colours ? 'Paint colours' : 'Paint supports'}</b><span class="sl-cut-name">${esc(o.name)}</span><button type="button" class="sl-ix" id="sl-p-done" aria-label="Stop painting">${ic('check')}</button></div>
      ${
        colours
          ? `<div class="sl-heads" role="group" aria-label="Head to paint with">${heads}</div>`
          : `<div class="sl-seg" role="group" aria-label="What to paint"><button type="button" class="sl-segb" data-psup="1" aria-pressed="${prefs.support === 1}"><i class="sl-dot sl-p-on"></i>Supports here</button><button type="button" class="sl-segb" data-psup="2" aria-pressed="${prefs.support === 2}"><i class="sl-dot sl-p-off"></i>No supports here</button></div>`
      }
      <div class="sl-seg" role="group" aria-label="Tool"><button type="button" class="sl-segb" data-pmode="brush" aria-pressed="${prefs.mode === 'brush'}">Brush</button><button type="button" class="sl-segb" data-pmode="fill" aria-pressed="${prefs.mode === 'fill'}">Fill</button></div>
      ${
        prefs.mode === 'brush'
          ? `<label class="sl-p-range"><span>Brush size</span><input type="range" id="sl-p-size" min="0.5" max="30" step="0.5" value="${prefs.radius}" aria-label="Brush size in millimetres"><output id="sl-p-size-o">${prefs.radius.toFixed(1)} mm</output></label>`
          : `<label class="sl-p-range"><span>Stops at edges sharper than</span><input type="range" id="sl-p-angle" min="5" max="180" step="5" value="${prefs.angle}" aria-label="Fill angle in degrees"><output id="sl-p-angle-o">${prefs.angle === 180 ? 'never' : prefs.angle + '°'}</output></label>`
      }
      <p class="sl-p-say" id="sl-p-say" role="status">${esc(summary(o))}</p>
      ${o.mesh.finePaint ? '<p class="sl-p-hint">The file paints some triangles in parts. The view and new painting use the colour that covers most of each triangle.</p>' : ''}
      <div id="sl-p-note">${supportsNote(o)}</div>
      ${colours ? '' : `<label class="sl-p-check"><input type="checkbox" id="sl-p-manual"${manual ? ' checked' : ''}> Only where painted (no supports chosen by the engine)</label>`}
      <p class="sl-p-hint">${prefs.mode === 'brush' ? 'Drag on the model to paint. Shift and a drag erases. Alt and the wheel change the size.' : 'Click the model: the paint spreads over the surface until an edge sharper than the angle. Shift and a click erases.'}</p>
      <div class="sl-ia">
        <button type="button" class="sl-btn" id="sl-p-clear"${(colours ? PC.has(o.paint) : PC.has(o.supports)) ? '' : ' disabled'}>${colours ? 'Clear the colours' : 'Clear the supports'}</button>
        <button type="button" class="sl-btn" id="sl-p-finer" data-tip="Every triangle into four: the shape stays the same and the brush paints smaller patches"${n * 4 > PC.MAX_TRIANGLES ? ' disabled' : ''}>Finer triangles</button>
      </div>
      <p class="sl-p-hint" id="sl-p-count">${esc(I18n.t('{n} triangles.', { n: n.toLocaleString() }))}</p>`;
    bindPanel(o);
  }

  function refreshSummary(o) {
    const s = q('#sl-p-say');
    if (s) s.textContent = summary(o);
    const n = q('#sl-p-note');
    if (n) n.innerHTML = supportsNote(o);
    bindNote(o);
  }

  function bindNote(o) {
    on(q('#sl-p-supon'), 'click', () => {
      P().setSetting(o.id, 'enable_support', true);
      say('Supports are on for this object.', 'ok');
    });
  }

  function bindPanel(o) {
    const m = P(),
      again = () => SL.prepare.renderInspector();
    on(q('#sl-p-done'), 'click', () => SL.prepare.setTool('move'));
    for (const b of qa('[data-phead]'))
      on(b, 'click', () => {
        prefs.head = Number(b.dataset.phead);
        again();
      });

    for (const b of qa('[data-psup]'))
      on(b, 'click', () => {
        prefs.support = Number(b.dataset.psup);
        again();
      });

    for (const b of qa('[data-pmode]'))
      on(b, 'click', () => {
        prefs.mode = b.dataset.pmode;
        hideRing();
        again();
      });

    const size = q('#sl-p-size');

    if (size)
      on(size, 'input', () => {
        prefs.radius = Number(size.value);
        q('#sl-p-size-o').textContent = prefs.radius.toFixed(1) + ' mm';
      });

    const angle = q('#sl-p-angle');

    if (angle)
      on(angle, 'input', () => {
        prefs.angle = Number(angle.value);
        q('#sl-p-angle-o').textContent = prefs.angle === 180 ? 'never' : prefs.angle + '°';
      });

    const manual = q('#sl-p-manual');

    if (manual)
      on(manual, 'change', () => {
        const tree = /tree/.test(
          String((state.overrides && state.overrides.support_type) || o.settings.support_type || '')
        );
        m.setSetting(
          o.id,
          'support_type',
          manual.checked ? (tree ? 'tree(manual)' : 'normal(manual)') : ''
        );
        if (manual.checked && !(o.settings.enable_support === true))
          m.setSetting(o.id, 'enable_support', true);
      });

    on(q('#sl-p-clear'), 'click', () => {
      const key = layer();
      if (!o[key]) return;
      m.checkpoint();
      o[key] = null;
      o[key + 'Rev'] = (o[key + 'Rev'] || 0) + 1;
      markEdited(o);
      m.changed('paint', [o.id]);
    });

    on(q('#sl-p-finer'), 'click', () => {
      const made = PC.subdivide(o.mesh, [o.paint, o.supports]);
      if (!made)
        return say(
          I18n.t('This model has too many triangles to make finer (at most {max}).', {
            max: PC.MAX_TRIANGLES.toLocaleString()
          }),
          'warn'
        );

      m.checkpoint();
      made.mesh.finePaint = o.mesh.finePaint;
      o.mesh = made.mesh;
      o.paint = made.layers[0];
      o.supports = made.layers[1];
      o._b = null;
      o._o = null;
      o.paintRev = (o.paintRev || 0) + 1;
      o.supportsRev = (o.supportsRev || 0) + 1;
      markEdited(o);
      m.changed('paint', [o.id]);
      say(
        I18n.t('Finer: {n} triangles now. Ctrl Z takes it back.', {
          n: triangles(o).toLocaleString()
        }),
        'ok'
      );
    });

    bindNote(o);
  }

  function leave() {
    const box = q('#sl-insp');
    if (box) delete box.dataset.paint;
    hideRing();
    if (stroke) end();
  }

  /* The tool changed: the support marks show only while that tool is on, so every object's colours are worked out again. */
  function toolChanged() {
    if (!painting()) hideRing();
    if (SL.prepare && SL.prepare.syncScene) SL.prepare.syncScene();
    if (painting()) bind();
  }

  SL.paint = { panel, leave, coloursFor, toolChanged, markEdited, prefs };
})();

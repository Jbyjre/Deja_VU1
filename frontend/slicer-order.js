/* The Slicer, part 3f: print order. A card from the toolbar for printing one object at a time (the engine's "by object" print sequence): a switch, the
 * objects of the plate in the order they will print with a button to move each earlier or later, the three clearance numbers, and a check of both
 * rules the engine applies when it slices (objects far enough apart; every object but the last low enough), run on the plate so the person sees
 * which object is the trouble before a slice fails. The geometry is slicer-sequence.js (pure). The order is written into the plate's 3MF in that
 * sequence when the plate is saved for a slice (`arrange`, called by savePlate in slicer-preview.js); that is the order the engine prints in.
 * The clearance numbers come from the engine's printer preset (served in the working profile) or from what the person typed; a typed number goes to
 * the engine as a printer setting for the working profile only (slicer_profiles.machine_options) and never into the person's saved presets. */
'use strict';
(() => {
  const { state, ic, q, qa, on, esc, say, fmt } = SL;
  const Seq = window.SlicerSequence;
  const KEY = 'dejavu1.slicer.clearance';

  /* [field, words, the engine's key] */
  const FIELDS = [
    ['radius', 'Space between objects', 'extruder_clearance_radius'],
    ['lid', 'Height limit, to the lid', 'extruder_clearance_height_to_lid'],
    ['rod', 'Height limit, to the rod', 'extruder_clearance_height_to_rod']
  ];
  const MAX = 400;

  state.order = []; // every object's id in the order the person set; each plate reads its own objects out of it
  const typed = {}; // { radius, lid, rod }: numbers the person typed, in millimetres

  try {
    const saved = JSON.parse(store.get(KEY) || '{}');
    for (const [k] of FIELDS)
      if (Number.isFinite(saved[k]) && saved[k] >= 0 && saved[k] <= MAX) typed[k] = saved[k];
  } catch (_) {
    /* nothing kept */
  }

  const P = () => state.model;
  const W = () => SL.settings && SL.settings.w;
  const cache = new Map(); // id -> { mesh, lin, t, fp }: an outline stays valid while the object is only moved

  /* ---- the switch ---------------------------------------------------------------------------------------------------------------------- */
  function presetSequence() {
    const p = SL.settings && SL.settings.baseProcess ? SL.settings.baseProcess() : null;
    let v = p && p.options ? p.options.print_sequence : undefined;
    if (Array.isArray(v)) v = v[0];
    return v;
  }

  const sequenceOn = () =>
    (state.overrides.print_sequence !== undefined
      ? state.overrides.print_sequence
      : presetSequence()) === 'by object';

  function setSequence(onNow) {
    if (onNow) state.overrides.print_sequence = 'by object';
    else if (presetSequence() === 'by object') state.overrides.print_sequence = 'by layer';
    else delete state.overrides.print_sequence;
    SL.settings.save();
    SL.settings.render();
    SL.settings.scheduleProfile();
    if (SL.prepare) SL.prepare.afterChange('settings', []);
  }

  /* ---- the numbers --------------------------------------------------------------------------------------------------------------------- */
  function fromEngine() {
    const w = W(),
      c = w && w.data && w.data.machine ? w.data.machine.clearance || {} : {};
    const out = {};
    for (const [k, , key] of FIELDS) if (Number.isFinite(c[key]) && c[key] >= 0) out[k] = c[key];
    return out;
  }

  function values() {
    const e = fromEngine(),
      out = {};
    for (const [k] of FIELDS)
      out[k] = typed[k] !== undefined ? typed[k] : e[k] !== undefined ? e[k] : null;
    return out;
  }

  /* What a slice sends the engine in place of the printer preset's own numbers: only the ones typed, and only while printing one at a time. */
  function machine() {
    const out = {};
    if (!sequenceOn()) return out;
    for (const [k, , key] of FIELDS) if (typed[k] !== undefined) out[key] = typed[k];
    return out;
  }

  /* ---- the order ----------------------------------------------------------------------------------------------------------------------- */
  const visible = () =>
    P()
      .onPlate()
      .filter(o => !o.hidden);

  function syncOrder() {
    const all = P().objects.map(o => o.id);
    state.order = Seq.reconcile(state.order, all);
    for (const id of [...cache.keys()]) if (!all.includes(id)) cache.delete(id);
  }

  function ordered() {
    syncOrder();
    const objs = visible(),
      pos = id => state.order.indexOf(id);
    return objs.slice().sort((a, b) => pos(a.id) - pos(b.id));
  }

  function moveWithin(id, by) {
    const ids = new Set(visible().map(o => o.id)),
      mine = ordered().map(o => o.id),
      next = Seq.move(mine, id, by);
    const slots = [];
    state.order.forEach((x, i) => {
      if (ids.has(x)) slots.push(i);
    });
    next.forEach((x, k) => {
      state.order[slots[k]] = x;
    });
  }

  function tallestLast() {
    const mine = ordered(),
      heights = new Map(mine.map(o => [o.id, footprintOf(o).height]));
    const sorted = mine
      .slice()
      .sort((a, b) => heights.get(a.id) - heights.get(b.id))
      .map(o => o.id);
    const ids = new Set(sorted),
      slots = [];

    state.order.forEach((x, i) => {
      if (ids.has(x)) slots.push(i);
    });
    sorted.forEach((x, k) => {
      state.order[slots[k]] = x;
    });
  }

  /* The plate's rows in print order, for the file the engine reads. `objs` are the shown objects of the plate in the same order as `rows`. */
  function arrange(objs, rows) {
    if (!sequenceOn() || objs.length !== rows.length) return rows;
    syncOrder();
    return objs
      .map((o, i) => [state.order.indexOf(o.id), rows[i]])
      .sort((a, b) => a[0] - b[0])
      .map(x => x[1]);
  }

  function footprintOf(o) {
    const m = o.transform,
      lin = m.slice(0, 9).join(','),
      hit = cache.get(o.id);
    if (hit && hit.mesh === o.mesh && hit.lin === lin) {
      if (hit.t[0] === m[9] && hit.t[1] === m[10] && hit.t[2] === m[11]) return hit.fp;
      return Seq.shift(hit.fp, m[9] - hit.t[0], m[10] - hit.t[1], m[11] - hit.t[2]); // only moved: no need to read the mesh again
    }
    const fp = Seq.footprint(o.mesh.positions, m);
    cache.set(o.id, { mesh: o.mesh, lin, t: [m[9], m[10], m[11]], fp });
    return fp;
  }

  /* The two checks on the plate in print order, or null when there is nothing to compare. */
  function analyse() {
    const objs = ordered().filter(o => o.mesh && o.mesh.positions);
    if (objs.length < 2) return null;
    const items = objs.map(o => ({ id: o.id, name: o.name, ...footprintOf(o) }));
    return { objs, items, result: Seq.check(items, values()) };
  }

  function sequenceProblems() {
    if (!sequenceOn()) return [];
    const a = analyse();
    if (!a) return [];
    return a.result.problems.map(p => ({
      kind: 'seq-' + p.kind,
      level: 'warn',
      ids: p.ids,
      text: p.text,
      fix: { label: 'Open print order', action: 'order' }
    }));
  }

  /* ---- the card ------------------------------------------------------------------------------------------------------------------------ */
  function open() {
    close();
    if (SL.calibrate) SL.calibrate.close();
    const card = document.createElement('section');

    card.className = 'sl-card sl-cal sl-ord';
    card.id = 'sl-ord';
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-label', 'Print order');
    SL.root().append(card);

    SL.ordEsc = e => {
      if (e.key === 'Escape' && !e.defaultPrevented) {
        e.preventDefault();
        close();
      }
    };

    document.addEventListener('keydown', SL.ordEsc);
    paint();
  }

  function close() {
    if (SL.ordEsc) document.removeEventListener('keydown', SL.ordEsc);
    const c = q('#sl-ord');
    if (c) c.remove();
  }

  function sourceOf(k) {
    const e = fromEngine();
    return typed[k] !== undefined
      ? `typed by you${e[k] !== undefined ? ` (the engine’s printer settings say ${fmt(e[k], 1)})` : ''}`
      : e[k] !== undefined
        ? 'from the engine’s printer settings'
        : 'not known: type your own to turn this check on';
  }

  function fieldHtml([k, label, key]) {
    const v = values()[k],
      source = sourceOf(k);
    return `<label class="sl-cal-f"><span>${esc(label)} <i>mm</i></span><input type="number" min="0" max="${MAX}" step="1" inputmode="decimal" data-ord-f="${k}" data-key="${esc(key)}" value="${v === null ? '' : esc(fmt(v, 2))}" aria-describedby="sl-ord-src-${k}"><small class="sl-ord-src" id="sl-ord-src-${k}">${esc(source)}</small></label>`;
  }

  function paint() {
    const card = q('#sl-ord');
    if (!card) return;
    const onNow = sequenceOn();

    card.innerHTML = `
      <div class="sl-ch"><b>Print order</b><button type="button" class="sl-ix" id="sl-ord-x" aria-label="Close">${ic('x')}</button></div>
      <label class="sl-switch"><input type="checkbox" id="sl-ord-on"${onNow ? ' checked' : ''}><span class="sl-sw" aria-hidden="true"></span>Print one object at a time</label>
      <p class="sl-hint">${
        onNow
          ? 'Each object is finished before the next one starts, in the order below. Snapmaker Orca then needs them far enough apart, and every object except the last low enough for the print head to pass over.'
          : 'Normally every object is printed together, layer by layer. Turn this on to finish one object before starting the next. The order and the clearances are set here.'
      }</p>
      <div id="sl-ord-body"${onNow ? '' : ' hidden'}>
        <ol class="sl-ord-list" id="sl-ord-list" aria-label="Print order, first to last"></ol>
        <div class="sl-ea"><button type="button" class="sl-btn" id="sl-ord-tall" data-tip="Sort the objects from the lowest to the tallest, so the tallest prints last">Tallest last</button></div>
        <div id="sl-ord-check" aria-live="polite"></div>
        <h3>Clearance</h3>
        <div class="sl-cal-grid" id="sl-ord-fields">${FIELDS.map(fieldHtml).join('')}</div>
        <div class="sl-ea" id="sl-ord-reset-row"></div>
        <p class="sl-hint">These numbers are Snapmaker’s U1 profile in the engine, or what you typed. Deja Vu1 has not measured your printer. The engine checks again when you slice and says if it refuses.</p>
      </div>`;
    on(q('#sl-ord-x'), 'click', close);
    on(q('#sl-ord-on'), 'change', e => {
      setSequence(e.target.checked);
      paint();
    });
    on(q('#sl-ord-tall'), 'click', () => {
      tallestLast();
      changed();
    });
    on(q('#sl-ord-list'), 'click', e => {
      const b = e.target.closest('[data-act]'),
        li = e.target.closest('.sl-ord-row');
      if (!b || !li || b.disabled) return;
      const id = Number(li.dataset.id);

      if (b.dataset.act === 'select') {
        P().selected = new Set([id]);
        SL.prepare.syncScene([]);
        SL.prepare.renderObjects();
        SL.prepare.renderInspector();
        SL.prepare.refreshTools();
      } else {
        moveWithin(id, b.dataset.act === 'up' ? -1 : 1);
        changed();
      }
    });

    for (const input of qa('[data-ord-f]', card)) {
      on(input, 'input', () => {
        read(input);
        paintCheck();
        paintResetRow();
      });
      on(input, 'change', () => {
        read(input);
        SL.settings.scheduleProfile();
        if (SL.prepare) SL.prepare.afterChange('settings', []);
        paintResetRow();
      });
    }

    paintList();
    paintCheck();
    paintResetRow();
  }

  /* A typed number replaces the engine's; empty, or the engine's own number, puts the engine's back. */
  function read(input) {
    const k = input.dataset.ordF,
      n = input.value === '' ? NaN : Number(input.value),
      e = fromEngine()[k];
    if (Number.isFinite(n) && n >= 0 && n <= MAX && n !== e) typed[k] = n;
    else delete typed[k];
    try {
      store.set(KEY, JSON.stringify(typed));
    } catch (_) {
      /* not kept */
    }

    const note = q('#sl-ord-src-' + k);
    if (note) note.textContent = sourceOf(k);
  }

  function paintResetRow() {
    const row = q('#sl-ord-reset-row');
    if (!row) return;
    row.innerHTML = Object.keys(typed).length
      ? '<button type="button" class="sl-btn" id="sl-ord-reset">Use the engine’s numbers</button>'
      : '';
    on(q('#sl-ord-reset'), 'click', () => {
      for (const k of Object.keys(typed)) delete typed[k];
      try {
        store.set(KEY, JSON.stringify(typed));
      } catch (_) {
        /* not kept */
      }

      SL.settings.scheduleProfile();
      if (SL.prepare) SL.prepare.afterChange('settings', []);
      paint();
    });
  }

  function paintList() {
    const list = q('#sl-ord-list');
    if (!list) return;
    const objs = ordered(),
      a = sequenceOn() ? analyse() : null;
    const bad = new Set(a ? a.result.problems.flatMap(p => p.ids) : []);

    if (!objs.length) {
      list.innerHTML = '<li class="sl-hint">Nothing on this plate yet.</li>';
      return;
    }
    list.innerHTML = objs
      .map((o, i) => {
        const b = SlicerModel.boundsOf(o),
          c = state.heads[o.tool] ? state.heads[o.tool].hex : '#888888';
        return `<li class="sl-ord-row${bad.has(o.id) ? ' is-bad' : ''}" data-id="${o.id}">
        <span class="sl-ord-n" aria-hidden="true">${i + 1}</span>
        <button type="button" class="sl-ord-name" data-act="select" aria-label="Select ${esc(o.name)}, number ${i + 1} to print"><span class="sl-name">${esc(o.name)}</span><span class="sl-dim">${b.size.map(v => fmt(v, 0)).join(' × ')} mm${bad.has(o.id) ? ' · see below' : ''}</span></button>
        <span class="sl-head" style="--c:${esc(c)}" title="Printed by head T${o.tool}">T${o.tool}</span>
        <button type="button" class="sl-ox sl-ord-up" data-act="up" aria-label="Print ${esc(o.name)} earlier"${i === 0 ? ' disabled' : ''}>${ic('up')}</button>
        <button type="button" class="sl-ox sl-ord-down" data-act="down" aria-label="Print ${esc(o.name)} later"${i === objs.length - 1 ? ' disabled' : ''}>${ic('down')}</button></li>`;
      })
      .join('');
  }

  function paintCheck() {
    const box = q('#sl-ord-check');
    if (!box) return;
    if (!sequenceOn()) {
      box.innerHTML = '';
      return;
    }
    const a = analyse();

    if (!a) {
      box.innerHTML = '<p class="sl-hint">Put a second object on the plate to check the order.</p>';
      return;
    }
    const r = a.result,
      lines = [];

    if (!r.checked.gap)
      lines.push('The space between objects is not checked: no number for it yet.');
    if (!r.checked.height) lines.push('The height limits are not checked: no number for them yet.');
    box.innerHTML =
      (r.problems.length
        ? r.problems
            .map(p => `<p class="sl-hint sl-warn" role="status">${ic('warn')} ${esc(p.text)}</p>`)
            .join('')
        : r.checked.gap || r.checked.height
          ? `<p class="sl-hint sl-ok" role="status">${ic('check')} With these numbers the objects clear each other in this order.</p>`
          : '') + lines.map(t => `<p class="sl-hint">${esc(t)}</p>`).join('');
  }

  /* The order or the plate changed: the engine reads the order from the file, so the Preview's slice is out of date. */
  function changed() {
    paintList();
    paintCheck();
    if (SL.prepare) SL.prepare.afterChange('order', []);
  }

  /* ---- joining the rest of the Slicer -------------------------------------------------------------------------------------------------- */
  const baseProblems = SL.towerProblems;

  SL.towerProblems = () => (baseProblems ? baseProblems() : []).concat(sequenceProblems());
  const baseFix = SL.fixAction;

  SL.fixAction = action => {
    if (action === 'order') {
      open();
      return true;
    }
    return baseFix ? baseFix(action) : false;
  };

  const basePlate = SL.onPlateChanged;

  SL.onPlateChanged = (...a) => {
    if (basePlate) basePlate(...a);
    if (q('#sl-ord')) {
      paintList();
      paintCheck();
    }
  };

  SL.order = { open, close, sequenceOn, arrange, machine, values, check: analyse };
})();

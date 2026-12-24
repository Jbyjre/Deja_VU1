/* The Slicer, part 3g: colours by height, blends and the prime tower. A card from the toolbar's Tune group with three parts:
 *   By height: at a height (typed in millimetres or as a layer), every object switches to another head, or the print pauses so a spool can be swapped by
 *     hand. The engine switches heads by height only while every object prints with one head; pauses work with any plate.
 *   Blends: two heads taking turns layer by layer in a pattern (A B, A A B, ...), offered like a fifth head for the selected objects, with the colour it
 *     should read as (a prediction: the two colours mixed in proportion to their layers, in linear light). Snapmaker advises blending the same kind of filament.
 *   Prime tower: where it stands (the engine's wipe_tower_x and wipe_tower_y), which head prints its walls (wipe_tower_filament), with the head Snapmaker's
 *     bonding table suggests when the plate mixes materials, and Beam interlocking where two materials bond weakly.
 * The plan is kept per plate on the plate model (`colourPlans`), sent with the plate when it is saved for a slice (`forSave`, slicer-preview.js), written into
 * the 3MF by plate_project.py and handed to the engine by slicer_bridge.py, which reads the G-code back; `afterSlice` says what the engine did with each. */
'use strict';
(() => {
  const { state, ic, q, qa, on, esc, say, fmt } = SL;
  const P = () => state.model;
  const PATTERNS = {
    '1:1': 'A B',
    '2:1': 'A A B',
    '1:2': 'A B B',
    '3:1': 'A A A B',
    '1:3': 'A B B B'
  };
  const SHARE_B = { '1:1': 1 / 2, '2:1': 1 / 3, '1:2': 2 / 3, '3:1': 1 / 4, '1:3': 3 / 4 };
  const MAX_CHANGES = 32,
    MAX_BLENDS = 6,
    MAX_Z = 270;
  const warnOnly = '\u200b'; // marks a problem that warns without blocking (a change above the plate's objects)
  let unit = 'mm'; // how heights are typed: 'mm' or 'layer'

  /* ---- the plan of a plate ------------------------------------------------------------------------------------------------------------- */
  function plan(plate) {
    const m = P(),
      n = Number.isInteger(plate) ? plate : m.current;
    if (!m.colourPlans) m.colourPlans = [];
    if (!m.colourPlans[n]) m.colourPlans[n] = { changes: [], blends: [] };
    return m.colourPlans[n];
  }

  const isEmpty = p => !p.changes.length && !p.blends.length;

  function forSave(plate) {
    const p = plan(plate);
    if (isEmpty(p)) return null;
    return {
      changes: p.changes.map(c =>
        c.kind === 'head'
          ? { z: c.z, kind: 'head', head: c.head }
          : { z: c.z, kind: 'pause', note: c.note || '' }
      ),
      blends: p.blends.map(b => ({ a: b.a, b: b.b, ratio: b.ratio }))
    };
  }

  /* a project opened again brings its plan back (viewer3d.js reads DejaVu/colours.json) */
  function restore(plate, raw) {
    if (!raw || typeof raw !== 'object') return;
    const p = plan(plate),
      head = h => Number.isInteger(h) && h >= 1 && h <= 4;

    p.changes = (Array.isArray(raw.changes) ? raw.changes : [])
      .filter(
        c =>
          c && Number.isFinite(c.z) && (c.kind === 'pause' || (c.kind === 'head' && head(c.head)))
      )
      .slice(0, MAX_CHANGES)
      .map(c =>
        c.kind === 'head'
          ? { z: c.z, kind: 'head', head: c.head }
          : { z: c.z, kind: 'pause', note: String(c.note || '').slice(0, 60) }
      );
    p.blends = (Array.isArray(raw.blends) ? raw.blends : [])
      .filter(b => b && head(b.a) && head(b.b) && b.a !== b.b && PATTERNS[b.ratio])
      .slice(0, MAX_BLENDS)
      .map(b => ({ a: b.a, b: b.b, ratio: b.ratio }));
  }

  function changed() {
    if (SL.prepare) {
      SL.prepare.afterChange('tool', []);
      SL.prepare.renderObjects();
      SL.prepare.renderInspector();
    }

    if (SL.syncTower) SL.syncTower();
    if (SL.preview) SL.preview.renderGo();
    paint();
  }

  /* ---- heights: millimetres and layers ------------------------------------------------------------------------------------------------- */
  const opt = key => {
    const v = state.overrides[key] ?? (SL.baseOpt ? SL.baseOpt(key) : undefined);
    const n = parseFloat(v);
    return Number.isFinite(n) && n > 0 ? n : null;
  };

  const layerHeight = () => opt('layer_height') || 0.2;
  const firstLayer = () => opt('initial_layer_print_height') || layerHeight();
  const toLayer = z => Math.max(1, Math.round((z - firstLayer()) / layerHeight()) + 1);
  const toZ = n => Math.round((firstLayer() + (Math.max(1, n) - 1) * layerHeight()) * 1000) / 1000;

  const plateTop = () =>
    P()
      .onPlate()
      .filter(o => !o.hidden)
      .reduce((h, o) => Math.max(h, SlicerModel.boundsOf(o).max[2]), 0);

  /* ---- the rules, the same words the server uses ----------------------------------------------------------------------------------------- */
  function ownHeads() {
    return [
      ...new Set(
        P()
          .onPlate()
          .filter(o => !o.hidden && !Number.isInteger(o.blend))
          .map(o => o.tool)
      )
    ].sort();
  }

  function problems() {
    const p = plan(),
      out = [],
      heads = ownHeads();
    const switches = p.changes.filter(c => c.kind === 'head');

    if (switches.length && p.blends.length)
      out.push(
        'Switching heads by height and blends cannot share a plate: the engine switches heads by height only while every object prints with one head'
      );
    else if (switches.length && heads.length > 1)
      out.push(
        'Switching heads by height works only while every object on the plate prints with one head (the engine’s rule). Put every object on one head, or use pauses for a hand swap'
      );
    else if (switches.length && heads.length === 1) {
      let now = heads[0] + 1;
      for (const c of [...p.changes].sort((x, y) => x.z - y.z)) {
        if (c.kind !== 'head') continue;
        if (c.head === now)
          out.push(
            I18n.t('At {z} mm the plate already prints with T{h}. Choose another head', {
              z: fmt(c.z, 2),
              h: now - 1
            })
          );

        now = c.head;
      }
    }

    const zs = p.changes.map(c => c.z).sort((x, y) => x - y);

    for (let i = 1; i < zs.length; i++)
      if (Math.abs(zs[i] - zs[i - 1]) < 0.001)
        out.push(
          I18n.t('Two colour changes are set at {z} mm. Keep one change per height', {
            z: fmt(zs[i], 2)
          })
        );

    const top = plateTop();

    for (const c of p.changes)
      if (top > 0 && c.z >= top)
        out.push(
          warnOnly +
            I18n.t(
              'The change at {z} mm is above the plate’s tallest object ({top} mm), so it will not print.',
              { z: fmt(c.z, 2), top: fmt(top, 1) }
            )
        );

    for (const b of p.blends) {
      const why = blendProblem(b);
      if (why) out.push(why);
    }

    return out;
  }

  function blendProblem(b) {
    const ma = String((state.heads[b.a - 1] || {}).material || '').toUpperCase(),
      mb = String((state.heads[b.b - 1] || {}).material || '').toUpperCase();
    if (!ma || !mb || ma === mb) return '';
    return I18n.t(
      '{a} and {b} are different materials. Snapmaker advises blending filaments of the same kind (PLA with PLA), because layers of two kinds bond and shrink differently',
      { a: ma, b: mb }
    );
  }

  /* ---- colours: a blend's predicted look --------------------------------------------------------------------------------------------- */
  const lin = c => {
    c /= 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };

  const gam = c => {
    c = c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055;
    return Math.max(0, Math.min(255, Math.round(c * 255)));
  };

  function predict(ha, hb, ratio) {
    if (!/^#[0-9a-f]{6}$/i.test(ha || '') || !/^#[0-9a-f]{6}$/i.test(hb || '')) return null;
    const t = SHARE_B[ratio] ?? 0.5,
      a = [1, 3, 5].map(i => lin(parseInt(ha.slice(i, i + 2), 16))),
      b = [1, 3, 5].map(i => lin(parseInt(hb.slice(i, i + 2), 16)));

    return (
      '#' +
      a
        .map((x, i) =>
          gam(x * (1 - t) + b[i] * t)
            .toString(16)
            .padStart(2, '0')
        )
        .join('')
    );
  }

  const hexOf = h => (state.heads[h - 1] || {}).hex || '#9aa3ae';

  const headLabel = h => {
    const x = state.heads[h - 1] || {};
    return `T${h - 1}${x.material ? ' · ' + x.material : ''}`;
  };

  /* ---- the prime tower's filament: Snapmaker's bonding table, served with the working profile -------------------------------------------- */
  function bond(a, b) {
    const t =
      SL.settings && SL.settings.w && SL.settings.w.data ? SL.settings.w.data.bonding : null;

    const fam = m => {
      const n = String(m || '')
        .trim()
        .toUpperCase();
      if (t && t.order.includes(n)) return n;
      return /^PA[ -]?(CF|GF)$/.test(n) ? 'PA' : null;
    };

    const x = fam(a),
      y = fam(b);
    if (!t || !x || !y) return null;
    if (x === y) return 'same';

    return { '+': 'strong', '-': 'bondable' }[t.matrix[x][t.order.indexOf(y)]] || null;
  }

  function towerAdvice() {
    const used = P()
        .heads()
        .map(h => h + 1),
      mats = Object.fromEntries(
        used.map(h => [h, String((state.heads[h - 1] || {}).material || '').toUpperCase()])
      );
    const kinds = new Set(Object.values(mats).filter(Boolean));
    if (kinds.size < 2) return null;
    const weak = [];

    for (let i = 0; i < used.length; i++)
      for (let j = i + 1; j < used.length; j++) {
        const l = bond(mats[used[i]], mats[used[j]]);
        if (l === 'bondable') weak.push([mats[used[i]], mats[used[j]]]);
      }

    const head = used.find(h =>
      used.every(o => o === h || ['strong', 'same'].includes(bond(mats[h], mats[o])))
    );

    return { head, material: head ? mats[head] : '', weak };
  }

  /* ---- the card ------------------------------------------------------------------------------------------------------------------------ */
  function open() {
    close();
    if (SL.calibrate) SL.calibrate.close();
    if (SL.order) SL.order.close();
    const card = document.createElement('section');

    card.className = 'sl-card sl-cal sl-mix';
    card.id = 'sl-mix';
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-label', 'Colours by height and blends');
    SL.root().append(card);

    SL.mixEsc = e => {
      if (e.key === 'Escape' && !e.defaultPrevented) {
        e.preventDefault();
        close();
      }
    };

    document.addEventListener('keydown', SL.mixEsc);
    paint();
  }

  function close() {
    if (SL.mixEsc) document.removeEventListener('keydown', SL.mixEsc);
    const c = q('#sl-mix');
    if (c) c.remove();
  }

  function heightCell(c, i) {
    const value = unit === 'layer' ? toLayer(c.z) : fmt(c.z, 2);
    const other =
      unit === 'layer'
        ? I18n.t('{z} mm', { z: fmt(c.z, 2) })
        : I18n.t('Layer {n}', { n: toLayer(c.z) });
    return `<label class="sl-mix-z"><span class="sr-only">${unit === 'layer' ? 'Layer' : 'Height in millimetres'}</span><input type="number" min="${unit === 'layer' ? 1 : 0.05}" max="${unit === 'layer' ? 9999 : MAX_Z}" step="${unit === 'layer' ? 1 : 0.1}" inputmode="decimal" data-mix-z="${i}" value="${esc(value)}"></label><small class="sl-mix-other">${esc(other)}</small>`;
  }

  function changeRow(c, i) {
    const opts = [1, 2, 3, 4]
      .map(
        h =>
          `<option value="h${h}"${c.kind === 'head' && c.head === h ? ' selected' : ''}>${esc(I18n.t('Switch to {head}', { head: headLabel(h) }))}</option>`
      )
      .join('');
    return `<li class="sl-mix-row" data-i="${i}">${heightCell(c, i)}
      <select data-mix-kind="${i}" aria-label="What happens at this height"><option value="pause"${c.kind === 'pause' ? ' selected' : ''}>Pause to swap a spool</option>${opts}</select>
      ${c.kind === 'pause' ? `<input type="text" maxlength="60" data-mix-note="${i}" value="${esc(c.note || '')}" placeholder="Note for the swap, such as Load red" aria-label="Note for the swap">` : `<span class="sl-mix-sw" style="background:${esc(hexOf(c.head))}" aria-hidden="true"></span>`}
      <button type="button" class="sl-ix" data-mix-del="${i}" aria-label="Remove this change">${ic('x')}</button></li>`;
  }

  function blendRow(b, i) {
    const look = predict(hexOf(b.a), hexOf(b.b), b.ratio),
      users = P()
        .onPlate()
        .filter(o => o.blend === i).length;
    const sel = (key, v) =>
      `<select data-mix-${key}="${i}" aria-label="${key === 'a' ? 'First head' : 'Second head'}">${[1, 2, 3, 4].map(h => `<option value="${h}"${v === h ? ' selected' : ''}>${esc(headLabel(h))}</option>`).join('')}</select>`;

    return `<li class="sl-mix-row sl-mix-blend" data-i="${i}">
      <b class="sl-mix-n">${esc(I18n.t('Blend {n}', { n: i + 1 }))}</b>${sel('a', b.a)}${sel('b', b.b)}
      <select data-mix-ratio="${i}" aria-label="Pattern">${Object.entries(PATTERNS)
        .map(
          ([k, w]) =>
            `<option value="${k}"${b.ratio === k ? ' selected' : ''}>${esc(k)} (${esc(w)})</option>`
        )
        .join('')}</select>
      <span class="sl-mix-look" title="${esc(look ? I18n.t('Predicted colour {hex}', { hex: look }) : 'No colour known for these heads')}"><i style="background:${esc(hexOf(b.a))}"></i><i style="background:${esc(look || '#9aa3ae')}"></i><i style="background:${esc(hexOf(b.b))}"></i><code>${esc(look || '')}</code></span>
      <button type="button" class="sl-btn" data-mix-use="${i}"${P().selected.size ? '' : ' disabled'}>Use for the selected</button>
      <small class="sl-mix-users">${esc(users === 0 ? 'No object uses it yet.' : users === 1 ? 'One object prints with it.' : I18n.t('{n} objects print with it.', { n: users }))}</small>
      <button type="button" class="sl-ix" data-mix-bdel="${i}" aria-label="Remove this blend">${ic('x')}</button></li>`;
  }

  function towerHtml() {
    const o = state.overrides,
      adv = towerAdvice(),
      cur =
        parseInt(
          o.wipe_tower_filament ?? (SL.baseOpt ? SL.baseOpt('wipe_tower_filament') : 0),
          10
        ) || 0;

    const num = (key, d) => {
      const v = parseFloat(o[key] ?? (SL.baseOpt ? SL.baseOpt(key) : undefined));
      return Number.isFinite(v) ? v : d;
    };

    const inter =
      String(o.interlocking_beam ?? (SL.baseOpt ? SL.baseOpt('interlocking_beam') : '0')) === '1' ||
      o.interlocking_beam === true;
    let advice = '';

    if (adv && adv.head)
      advice = `<p class="sl-hint keep">${esc(I18n.t('{m} bonds strongly with every other material on this plate (Snapmaker’s U1 bonding table), so a tower printed with T{h} holds together.', { m: adv.material, h: adv.head - 1 }))}${cur === adv.head ? '' : ` <button type="button" class="sl-btn" data-mix-tower="${adv.head}">${esc(I18n.t('Print the tower with T{h}', { h: adv.head - 1 }))}</button>`}</p>`;
    else if (adv)
      advice =
        '<p class="sl-hint keep">No head on this plate bonds strongly with every other one, so the engine’s choice stands.</p>';

    const weak =
      adv && adv.weak.length
        ? `<p class="sl-hint keep">${esc(I18n.t('{a} and {b} bond weakly (Snapmaker rates the pair Bondable). Beam interlocking strengthens the joint.', { a: adv.weak[0][0], b: adv.weak[0][1] }))}</p>`
        : '';

    return `<h3>Prime tower</h3>
      <div class="sl-cal-grid">
        <label class="sl-cal-f"><span>Tower X <i>mm</i></span><input type="number" min="0" max="270" step="1" data-mix-pos="wipe_tower_x" value="${esc(fmt(num('wipe_tower_x', 15), 1))}"></label>
        <label class="sl-cal-f"><span>Tower Y <i>mm</i></span><input type="number" min="0" max="270" step="1" data-mix-pos="wipe_tower_y" value="${esc(fmt(num('wipe_tower_y', 220), 1))}"></label>
        <label class="sl-cal-f"><span>Tower walls</span><select id="sl-mix-tf"><option value="0"${cur === 0 ? ' selected' : ''}>The engine chooses</option>${[1, 2, 3, 4].map(h => `<option value="${h}"${cur === h ? ' selected' : ''}>${esc(headLabel(h))}</option>`).join('')}</select></label>
      </div>${advice}
      <label class="sl-switch"><input type="checkbox" id="sl-mix-il"${inter ? ' checked' : ''}><span class="sl-sw" aria-hidden="true"></span>Beam interlocking where materials meet</label>${weak}`;
  }

  function paint() {
    const card = q('#sl-mix');
    if (!card) return;
    const p = plan(),
      list = problems(),
      sorted = p.changes.map((c, i) => [c, i]).sort((x, y) => x[0].z - y[0].z);

    card.innerHTML = `
      <div class="sl-ch"><b>Colours by height and blends</b><button type="button" class="sl-ix" id="sl-mix-x" aria-label="Close">${ic('x')}</button></div>
      <h3>By height</h3>
      <div class="sl-mix-unit" role="group" aria-label="Type heights as"><button type="button" class="sl-btn${unit === 'mm' ? ' on' : ''}" data-mix-unit="mm" aria-pressed="${unit === 'mm'}">Millimetres</button><button type="button" class="sl-btn${unit === 'layer' ? ' on' : ''}" data-mix-unit="layer" aria-pressed="${unit === 'layer'}">Layers</button></div>
      <ol class="sl-mix-list" id="sl-mix-changes" aria-label="Colour changes, lowest first">${sorted.map(([c, i]) => changeRow(c, i)).join('')}</ol>
      <div class="sl-ea"><button type="button" class="sl-btn" id="sl-mix-add"${p.changes.length >= MAX_CHANGES ? ' disabled' : ''}>${ic('plus')}Add a change</button></div>
      <h3>Blends</h3>
      <ol class="sl-mix-list" id="sl-mix-blends" aria-label="Blends">${p.blends.map(blendRow).join('')}</ol>
      <div class="sl-ea"><button type="button" class="sl-btn" id="sl-mix-badd"${p.blends.length >= MAX_BLENDS ? ' disabled' : ''}>${ic('plus')}Add a blend</button></div>
      <p class="sl-hint">A blend’s colour is a prediction from the two spools. Snapmaker’s Color Mixing preset prints at 0.10 mm, which makes the layers finer.</p>
      ${towerHtml()}
      <div id="sl-mix-check" aria-live="polite">${list.map(t => `<p class="sl-hint sl-bad keep">${esc(t.replace(warnOnly, ''))}</p>`).join('')}</div>`;
    on(q('#sl-mix-x'), 'click', close);
    for (const b of qa('[data-mix-unit]', card))
      on(b, 'click', () => {
        unit = b.dataset.mixUnit;
        paint();
      });

    on(q('#sl-mix-add'), 'click', () => {
      const top = plateTop(),
        last = p.changes.reduce((z, c) => Math.max(z, c.z), 0);
      const z = toZ(
        toLayer(top > 0 ? Math.min(top - layerHeight(), Math.max(last + 2, top / 2)) : 5)
      );
      p.changes.push({ z, kind: 'pause', note: '' });
      changed();
    });

    on(q('#sl-mix-badd'), 'click', () => {
      const used = P().heads(),
        a = (used[0] ?? 0) + 1,
        b = a === 1 ? 2 : 1;
      p.blends.push({ a, b, ratio: '1:1' });
      changed();
    });

    for (const el of qa('[data-mix-z]', card))
      on(el, 'change', () => {
        const c = p.changes[Number(el.dataset.mixZ)],
          n = Number(el.value);
        if (!c || !Number.isFinite(n)) return paint();
        c.z =
          unit === 'layer'
            ? toZ(Math.round(n))
            : Math.round(Math.min(MAX_Z, Math.max(0.05, n)) * 1000) / 1000;
        changed();
      });

    for (const el of qa('[data-mix-kind]', card))
      on(el, 'change', () => {
        const c = p.changes[Number(el.dataset.mixKind)];
        if (!c) return;
        if (el.value === 'pause') {
          c.kind = 'pause';
          delete c.head;
          c.note = c.note || '';
        } else {
          c.kind = 'head';
          c.head = Number(el.value.slice(1));
          delete c.note;
        }

        changed();
      });

    for (const el of qa('[data-mix-note]', card))
      on(el, 'input', () => {
        const c = p.changes[Number(el.dataset.mixNote)];
        if (c) {
          c.note = el.value.replace(/[\x00-\x1f;\\"<>&]/g, ' ').slice(0, 60);
          if (SL.prepare) SL.prepare.afterChange('tool', []);
        }
      });

    for (const el of qa('[data-mix-del]', card))
      on(el, 'click', () => {
        p.changes.splice(Number(el.dataset.mixDel), 1);
        changed();
      });

    for (const key of ['a', 'b'])
      for (const el of qa(`[data-mix-${key}]`, card))
        on(el, 'change', () => {
          const b = p.blends[Number(el.dataset['mix' + key.toUpperCase()])];
          if (!b) return;
          b[key] = Number(el.value);
          if (b.a === b.b) b[key === 'a' ? 'b' : 'a'] = b.a === 1 ? 2 : 1;
          changed();
        });

    for (const el of qa('[data-mix-ratio]', card))
      on(el, 'change', () => {
        const b = p.blends[Number(el.dataset.mixRatio)];
        if (b) {
          b.ratio = el.value;
          changed();
        }
      });

    for (const el of qa('[data-mix-use]', card))
      on(el, 'click', () => {
        const i = Number(el.dataset.mixUse),
          b = p.blends[i],
          ids = [...P().selected];
        if (!b || !ids.length) return;
        P().checkpoint();
        for (const id of ids) {
          const o = P().get(id);
          if (o) {
            o.tool = b.a - 1;
            o.blend = i;
          }
        }

        P().changed('tool', ids);
        say(
          ids.length === 1
            ? I18n.t('The selected object prints with blend {n}.', { n: i + 1 })
            : I18n.t('{k} objects print with blend {n}.', { k: ids.length, n: i + 1 }),
          'ok'
        );
        changed();
      });

    for (const el of qa('[data-mix-bdel]', card))
      on(el, 'click', () => {
        const i = Number(el.dataset.mixBdel);
        p.blends.splice(i, 1);
        for (const o of P().objects)
          if (Number.isInteger(o.blend)) {
            if (o.blend === i) o.blend = null;
            else if (o.blend > i) o.blend -= 1;
          }

        changed();
      });

    const setOpt = (key, value) => {
      if (value === undefined) delete state.overrides[key];
      else state.overrides[key] = value;
      SL.settings.save();
      SL.settings.render();
      SL.settings.scheduleProfile();
      if (SL.prepare) SL.prepare.afterChange('settings', []);
      if (SL.syncTower) SL.syncTower();
    };

    for (const el of qa('[data-mix-pos]', card))
      on(el, 'change', () => {
        const n = Number(el.value);
        setOpt(el.dataset.mixPos, Number.isFinite(n) ? Math.min(270, Math.max(0, n)) : undefined);
        paint();
      });

    on(q('#sl-mix-tf'), 'change', e => {
      const n = Number(e.target.value);
      setOpt('wipe_tower_filament', n > 0 ? n : undefined);
      paint();
    });
    for (const el of qa('[data-mix-tower]', card))
      on(el, 'click', () => {
        setOpt('wipe_tower_filament', Number(el.dataset.mixTower));
        paint();
      });

    on(q('#sl-mix-il'), 'change', e => {
      setOpt('interlocking_beam', e.target.checked ? true : undefined);
    });
  }

  /* what blocks a slice: the same rules the server applies, shown with the plate's other problems */
  function plateProblems() {
    const p = plan();
    if (isEmpty(p)) return [];
    return problems().map(text => ({
      kind: 'mix',
      level: text.startsWith(warnOnly) ? 'warn' : 'error',
      ids: [],
      text: text.replace(warnOnly, ''),
      fix: { label: 'Open colours', action: 'mix' }
    }));
  }

  /* the first problem that stops a slice, or '' (the Slice bar shows it and Slice plate waits) */
  const blocking = () => (plateProblems().find(p => p.level === 'error') || {}).text || '';
  const earlierProblems = SL.towerProblems;

  SL.towerProblems = () => (earlierProblems ? earlierProblems() : []).concat(plateProblems());

  /* after a slice: what the engine did with each change and blend, read back from the G-code by the server */
  function afterSlice(report) {
    const rows = report && Array.isArray(report.colours) ? report.colours : [];
    if (!rows.length) return;
    const bad = rows.filter(r => !r.ok);
    if (bad.length) for (const r of bad) say(r.words, 'warn');
    else
      say(
        rows.length === 1
          ? rows[0].words
          : I18n.t('All {n} colour changes and blends are in the sliced file.', { n: rows.length }),
        'ok'
      );
  }

  const baseFix = SL.fixAction;

  SL.fixAction = action => {
    if (action === 'mix') {
      open();
      return true;
    }
    return baseFix ? baseFix(action) : false;
  };

  SL.mix = {
    open,
    close,
    plan,
    forSave,
    restore,
    problems: plateProblems,
    blocking,
    afterSlice,
    predict,
    toLayer,
    toZ
  };
})();

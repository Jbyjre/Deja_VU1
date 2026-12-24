/* The Slicer, part 3c: choosing the filament for a head. Press a head's dot and name in the Heads block and this opens beside it:
 * what the printer reports for that head (one press uses it), the spools you own (one press uses one), the material, the engine's own
 * filament presets for that material, and the colour. Every change is the head's saved record (the same one Tools & filaments keeps) and goes
 * into the next slice's profile. Set on the printer sends the head's material and colour to the printer (the Printer screen's own route,
 * read back before it says so); nothing else here writes to the printer. A head holds one of the twenty material types in
 * tool_setup.MATERIALS (the U1 firmware's table and the engine's U1 profiles). */
'use strict';
(() => {
  const { state, ic, q, qa, on, esc, fmt, say } = SL;
  const MATERIALS = [
    'PLA',
    'PETG',
    'ABS',
    'ASA',
    'TPU',
    'PVA',
    'PA',
    'PC',
    'PLA-CF',
    'PETG-CF',
    'PETG-GF',
    'PCTG',
    'PA-CF',
    'PA-GF',
    'PA6-CF',
    'PA6-GF',
    'PAHT-CF',
    'PC-ABS',
    'PEBA',
    'BVOH'
  ];
  const COLOURS = [
    ['White', '#f2f2f2'],
    ['Black', '#1a1a1a'],
    ['Grey', '#8a8f98'],
    ['Red', '#d7263d'],
    ['Orange', '#f2711c'],
    ['Yellow', '#f7c92b'],
    ['Green', '#2fa84f'],
    ['Teal', '#14a3a3'],
    ['Blue', '#2f6fe4'],
    ['Purple', '#7b4bd8'],
    ['Pink', '#e86aa8'],
    ['Brown', '#7a4a2a'],
    ['Natural', '#e9e1cf']
  ];
  const HEX = /^#[0-9a-f]{6}$/i;

  /* [the engine's name, the words, the unit]: what Snapmaker Orca's Filament tab sets, for the plate the U1 comes with (the textured one) */
  const TUNE = [
    ['nozzle_temperature', 'Nozzle', '°C'],
    ['nozzle_temperature_initial_layer', 'First layer nozzle', '°C'],
    ['textured_plate_temp', 'Bed', '°C'],
    ['textured_plate_temp_initial_layer', 'First layer bed', '°C'],
    ['filament_flow_ratio', 'Flow ratio', ''],
    ['filament_max_volumetric_speed', 'Most flow', 'mm³/s'],
    ['fan_min_speed', 'Fan, least', '%'],
    ['fan_max_speed', 'Fan, most', '%'],
    ['overhang_fan_speed', 'Fan on overhangs', '%'],
    ['close_fan_the_first_x_layers', 'Fan off for the first', 'layers'],
    ['slow_down_layer_time', 'Slow down under', 's a layer'],
    ['pressure_advance', 'Pressure advance', ''],
    ['filament_retraction_length', 'Retraction', 'mm']
  ];
  let tuneOpen = false;
  let shown = -1,
    spools = null,
    spoolsAt = 0;

  // the head's button is drawn again whenever the Heads block is, so it is looked up each time rather than kept
  const anchorOf = () => q(`.sl-hpick[data-pick="${shown}"]`);
  const W = () => SL.settings.w;

  function close() {
    const c = q('#sl-fil');
    if (c) c.remove();
    shown = -1;
    document.removeEventListener('pointerdown', away, true);
    document.removeEventListener('keydown', onEscape, true);
    qa('.sl-hpick').forEach(b => b.setAttribute('aria-expanded', 'false'));
  }

  function away(e) {
    if (!e.target.closest('#sl-fil, .sl-hpick')) close();
  }

  function onEscape(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      const n = shown;
      close();
      const a = q(`.sl-hpick[data-pick="${n}"]`);
      if (a) a.focus();
    }
  }

  async function loadSpools() {
    if (spools && Date.now() - spoolsAt < 15000) return spools;
    try {
      spools = ((await getJSON('/api/filament')) || {}).spools || [];
    } catch (_) {
      spools = [];
    }

    spoolsAt = Date.now();
    return spools;
  }

  /* what the engine offers for this head's material, by maker */
  const offered = h =>
    ((W().data && W().data.filaments) || []).filter(
      r => r.material === String(h.material || '').toUpperCase()
    );

  function apply(i, change) {
    const h = state.heads[i];
    if (!h) return;
    Object.assign(h, change);
    if (change.material !== undefined || change.hex !== undefined) {
      const chosen = state.preset.filaments[i],
        row =
          chosen &&
          ((W().data && W().data.filaments) || []).find(
            r => r.name === chosen || r.label === chosen
          );
      if (!row || row.material !== String(h.material || '').toUpperCase())
        state.preset.filaments[i] = '';
      if (change.material !== undefined) state.preset.tune[i] = {}; // another material starts from its own numbers
    }

    SL.settings.headsChanged();
    paint();
  }

  function paint() {
    const i = shown,
      h = state.heads[i],
      box = q('#sl-fil');
    if (!h || !box) return;
    const live =
      (state.printer && state.printer.toolheads && state.printer.toolheads['T' + i]) || null;
    const liveHex =
      live && HEX.test(live.filament_color_hex || '') ? live.filament_color_hex.toLowerCase() : '';
    const liveMat = live ? String(live.filament_material || '').toUpperCase() : '';
    const mat = String(h.material || '').toUpperCase(),
      chosen = state.preset.filaments[i],
      rows = offered(h);
    const groups = {};

    for (const r of rows) (groups[r.brand] = groups[r.brand] || []).push(r);
    const auto = rows.find(r => r.stock),
      stock = auto ? auto.label : '';
    const known = COLOURS.find(([, hex]) => hex === String(h.hex || '').toLowerCase());
    const limits = (W().data && W().data.filament_limits) || {},
      typed = state.preset.tune[i] || {};
    const using =
        (chosen && rows.find(r => r.name === chosen || r.label === chosen)) ||
        rows.find(r => r.stock),
      own = (using && using.own) || {};
    const changed = Object.keys(typed).length;
    const mine = (spools || []).filter(s => s && s.color_hex);

    box.innerHTML = `
      <div class="sl-ch"><b>T${i} filament</b><button type="button" class="sl-ix" id="sl-fil-x" aria-label="Close">${ic('x')}</button></div>
      <section class="sl-fil-s"><h3>On the printer</h3>${
        live && (liveHex || liveMat)
          ? `<button type="button" class="sl-fil-row" id="sl-fil-live"><span class="sl-hdot" style="--c:${esc(liveHex || '#9aa3ae')}" aria-hidden="true"></span>
            <span class="sl-fil-t"><b>${esc(live.filament_color_name || liveHex || 'Unnamed colour')}</b><span>${esc(liveMat || 'material not reported')}${live.filament_loaded === false ? ' · not loaded' : ''}</span></span><span class="sl-fil-go">Use</span></button>`
          : '<p class="sl-hint">The printer is not connected, or it reports nothing for this head.</p>'
      }${live ? sendRow(i, h, mat, liveHex, liveMat, live) : ''}</section>
      ${
        mine.length
          ? `<section class="sl-fil-s"><h3>Your spools</h3><div class="sl-fil-list">${mine
              .map(s => {
                const m = String(s.material || '').toUpperCase(),
                  ok = MATERIALS.includes(m) && HEX.test(s.color_hex),
                  taken = state.heads.some(x => x.i !== i && x.spool === s.id);
                return `<button type="button" class="sl-fil-row${h.spool === s.id ? ' is-on' : ''}" data-spool="${esc(s.id)}"${ok && !taken ? '' : ' disabled'} title="${ok ? (taken ? 'Another head uses this spool' : '') : 'A head holds one of the material types the U1 knows, listed under Material'}">
          <span class="sl-hdot" style="--c:${esc(HEX.test(s.color_hex) ? s.color_hex : '#9aa3ae')}" aria-hidden="true"></span>
          <span class="sl-fil-t"><b>${esc(s.color_name || 'Unnamed')}</b><span>${esc(m)}${Number.isFinite(s.grams_remaining) ? ' · ' + fmt(s.grams_remaining, 0) + ' g left' : ''}</span></span></button>`;
              })
              .join('')}</div></section>`
          : ''
      }
      <section class="sl-fil-s"><h3>Material</h3><div class="sl-fil-chips" role="group" aria-label="Material">${MATERIALS.map(m => `<button type="button" class="sl-chip" data-mat="${m}" aria-pressed="${m === mat}">${m}</button>`).join('')}</div></section>
      <section class="sl-fil-s"><h3>Engine filament</h3>
        ${
          rows.length
            ? `<select id="sl-fil-preset" aria-label="Filament preset for T${i}"><option value="">${stock ? 'Automatic: ' + esc(stock) : 'Automatic'}</option>${Object.entries(
                groups
              )
                .map(
                  ([brand, list]) =>
                    `<optgroup label="${esc(brand)}">${list.map(r => `<option value="${esc(r.name)}"${chosen && (chosen === r.name || chosen === r.label) ? ' selected' : ''}>${esc(r.label)}</option>`).join('')}</optgroup>`
                )
                .join('')}</select>
          <p class="sl-hint">Its temperatures, flow and cooling go into the slice for this head.</p>`
            : `<p class="sl-hint">${W().data && W().data.ready ? 'The engine lists no ' + esc(mat) + ' filament for this printer.' : 'Install the slicing engine to choose from its filaments.'}</p>`
        }</section>
      <section class="sl-fil-s"><h3>Colour${known ? ' · ' + esc(known[0]) : ''}</h3>
        <div class="sl-fil-sw" role="group" aria-label="Colour">${COLOURS.map(([name, hex]) => `<button type="button" class="sl-sw-c" data-hex="${hex}" style="--c:${hex}" aria-label="${esc(name)}" aria-pressed="${hex === String(h.hex || '').toLowerCase()}" title="${esc(name)}"></button>`).join('')}</div>
        <div class="sl-fil-hex"><input type="color" id="sl-fil-pick" value="${HEX.test(h.hex || '') ? h.hex : '#9aa3ae'}" aria-label="Pick a colour"><input type="text" id="sl-fil-hex" value="${esc(h.hex || '')}" maxlength="7" spellcheck="false" aria-label="Colour as #rrggbb"></div></section>
      ${
        Object.keys(limits).length && W().data && W().data.ready
          ? `<details class="sl-fil-tune" id="sl-fil-tune"${tuneOpen || changed ? ' open' : ''}><summary>Temperatures, flow and cooling${changed ? ` · ${changed} changed` : ''}</summary>
        <div class="sl-fil-grid">${TUNE.filter(([k]) => limits[k])
          .map(
            ([k, label, unit]) =>
              `<label class="sl-fn${typed[k] !== undefined ? ' is-changed' : ''}"><span>${esc(label)}</span><span class="sl-s-num"><input type="number" inputmode="decimal" step="any" data-fk="${k}" min="${limits[k][0]}" max="${limits[k][1]}" placeholder="${esc(own[k] !== undefined ? own[k] : '')}" value="${typed[k] !== undefined ? typed[k] : ''}" aria-label="${esc(label)}"><i>${esc(unit)}</i></span></label>`
          )
          .join('')}</div>
        <p class="sl-hint">A blank box uses the filament's own value, shown faintly. A change goes into the slice for T${i} only.</p>
        ${changed ? '<div class="sl-ea"><button type="button" class="sl-btn" id="sl-fil-tune-reset">Back to the filament\'s own</button></div>' : ''}</details>`
          : ''
      }`;
    on(q('#sl-fil-x'), 'click', () => {
      const n = shown;
      close();
      const a = q(`.sl-hpick[data-pick="${n}"]`);
      if (a) a.focus();
    });

    on(q('#sl-fil-send'), 'click', e => sendToPrinter(e.currentTarget, i, h, mat));
    on(q('#sl-fil-live'), 'click', () =>
      apply(i, {
        hex: liveHex || h.hex,
        material: MATERIALS.includes(liveMat) ? liveMat : h.material,
        name: (live && live.filament_color_name) || '',
        spool: ''
      })
    );
    for (const b of qa('[data-spool]', box))
      on(b, 'click', () => {
        const s = (spools || []).find(x => x.id === b.dataset.spool);
        if (s)
          apply(i, {
            hex: s.color_hex.toLowerCase(),
            material: String(s.material).toUpperCase(),
            name: s.color_name || '',
            spool: s.id
          });
      });

    for (const b of qa('[data-mat]', box))
      on(b, 'click', () => {
        if (b.dataset.mat !== mat) apply(i, { material: b.dataset.mat, spool: '' });
      });
    on(q('#sl-fil-preset'), 'change', e => {
      state.preset.filaments[i] = e.target.value;
      state.preset.tune[i] = {};
      SL.settings.headsChanged();
      paint();
    });

    on(q('#sl-fil-tune'), 'toggle', e => {
      tuneOpen = e.target.open;
    });
    for (const input of qa('[data-fk]', box))
      on(input, 'change', () => {
        const k = input.dataset.fk,
          row = TUNE.find(t => t[0] === k),
          raw = input.value.trim(),
          v = Number(raw);
        if (!raw) delete state.preset.tune[i][k];
        else if (!Number.isFinite(v) || v < limits[k][0] || v > limits[k][1]) {
          say(`${row[1]} must be between ${limits[k][0]} and ${limits[k][1]}.`, 'warn');
          input.value = typed[k] !== undefined ? typed[k] : '';
          return;
        } else state.preset.tune[i][k] = v;

        SL.settings.headsChanged();
        paint();
      });

    on(q('#sl-fil-tune-reset'), 'click', () => {
      state.preset.tune[i] = {};
      SL.settings.headsChanged();
      paint();
    });
    for (const b of qa('[data-hex]', box))
      on(b, 'click', () => {
        const c = COLOURS.find(x => x[1] === b.dataset.hex);
        apply(i, { hex: b.dataset.hex, name: c ? c[0] : '', spool: '' });
      });

    on(q('#sl-fil-pick'), 'change', e =>
      apply(i, { hex: e.target.value.toLowerCase(), name: '', spool: '' })
    );
    on(q('#sl-fil-hex'), 'change', e => {
      const v = e.target.value.trim().replace(/^([0-9a-f]{6})$/i, '#$1');
      if (HEX.test(v)) apply(i, { hex: v.toLowerCase(), name: '', spool: '' });
      else {
        say('A colour is written like #ff7a2f.', 'warn');
        e.target.value = h.hex || '';
      }
    });

    place();
  }

  /* Set on the printer: the head's material and colour, sent the way the Printer screen sends them. Only when they differ from what the
   * printer reports, the filament is loaded and both are known; the printer refuses while it prints and for a tagged Snapmaker spool. */
  function sendRow(i, h, mat, liveHex, liveMat, live) {
    const hex = String(h.hex || '').toLowerCase();
    if (!HEX.test(hex) || hex === '#9aa3ae' || !MATERIALS.includes(mat)) return '';
    if (hex === liveHex && mat === liveMat)
      return '<p class="sl-hint">The printer already has this material and colour for this head.</p>';
    const busy = String((state.printer && state.printer.state) || '');
    if (/^(printing|paused|error)$/.test(busy))
      return '<p class="sl-hint">The printer takes a new material and colour only while it is idle. Set it here once the print has ended.</p>';
    if (live.filament_loaded === false)
      return `<p class="sl-hint">${esc(I18n.t('Load filament into T{i} on the printer before setting its material and colour.', { i }))}</p>`;
    return `<div class="sl-ea"><button type="button" class="sl-btn" id="sl-fil-send">${esc(I18n.t('Set {material} on the printer', { material: mat }))}</button></div>
      <p class="sl-hint">${esc(I18n.t('Tells the printer T{i} holds {material} in this colour. Its own screen shows it, and the printer reads it back.', { i, material: mat }))}</p>`;
  }

  async function sendToPrinter(button, i, h, mat) {
    if (typeof runCommand !== 'function') return;
    const r = await runCommand(
      button,
      '/api/printer/control/filament',
      { toolhead: 'T' + i, color_hex: String(h.hex || '').toLowerCase(), material: mat },
      {
        sending: 'Sending…',
        done: I18n.t('T{i} set on the printer', { i }),
        failed: I18n.t('T{i} was not changed on the printer', { i })
      }
    );
    if (r && r.ok && window.Workshop && Workshop.refreshPrinter) Workshop.refreshPrinter();
  }

  /* beside the dock, level with the head that was pressed, and always inside the screen */
  function place() {
    const box = q('#sl-fil'),
      root = SL.root().getBoundingClientRect(),
      button = anchorOf();
    if (button) button.setAttribute('aria-expanded', 'true');
    if (!box || !button || matchMedia('(max-width: 720px)').matches) return;
    const a = button.getBoundingClientRect(),
      h = box.getBoundingClientRect().height;
    box.style.top = Math.max(12, Math.min(a.top - root.top - 12, root.height - h - 12)) + 'px';
  }

  async function open(i) {
    if (shown === i) return close();
    close();
    shown = i;
    const box = document.createElement('section');

    box.className = 'sl-card sl-fil';
    box.id = 'sl-fil';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', `Filament for T${i}`);
    SL.root().append(box);
    paint();
    document.addEventListener('pointerdown', away, true);
    document.addEventListener('keydown', onEscape, true);
    await loadSpools();
    if (shown === i) paint();
    const first = q('#sl-fil-x');
    if (first) first.focus();
  }

  /* what a head's slice will use: the filament's own numbers with the typed ones over them (the Calibration card reads its starting points from here) */
  function current(i) {
    const h = state.heads[i];
    if (!h) return {};
    const chosen = state.preset.filaments[i],
      rows = offered(h);
    const using =
      (chosen && rows.find(r => r.name === chosen || r.label === chosen)) ||
      rows.find(r => r.stock);
    return { ...((using && using.own) || {}), ...(state.preset.tune[i] || {}) };
  }

  const repaint = () => {
    if (shown >= 0) paint();
  };

  SL.filament = { open, close, COLOURS, MATERIALS, current, repaint };

  /* ---- a head per object, by colour ------------------------------------------------------------------------------------
   * An object can carry the colour it should be: set in its panel, or read from the model's own painted colours (the colour covering the most
   * of it). Each head's colour comes from the best source there is: the colour checker's fresh reading, then what the printer reports is
   * loaded, then the filament set for that head here. The closest head wins by OKLab distance, the same measure and the same bands the
   * server's colour plan uses (0.08 and under looks the same, over 0.18 clearly different). Nothing is sent to the printer. */
  const CLOSE = 0.08,
    FAR = 0.18;
  const measured = { at: 0, heads: {}, asking: null };

  function oklab(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ''));
    if (!m) return null;
    const lin = c => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    const [r, g, b] = [0, 2, 4].map(i => lin(parseInt(m[1].slice(i, i + 2), 16) / 255));
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const mm = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const ss = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);

    return [
      0.2104542553 * l + 0.793617785 * mm - 0.0040720468 * ss,
      1.9779984951 * l - 2.428592205 * mm + 0.4505937099 * ss,
      0.0259040371 * l + 0.7827717662 * mm - 0.808675766 * ss
    ];
  }

  function distance(a, b) {
    const x = oklab(a),
      y = oklab(b);
    return x && y ? Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) : Infinity;
  }

  /* the colour covering the most of a model with painted colours (per-corner colours from a 3MF), or null */
  function paintedColour(mesh) {
    if (!mesh || !mesh.colours) return null;
    if (mesh._dominant !== undefined) return mesh._dominant;
    const col = mesh.colours,
      bins = new Map();

    for (let t = 0; t + 8 < col.length; t += 9) {
      const r = (col[t] + col[t + 3] + col[t + 6]) / 3,
        g = (col[t + 1] + col[t + 4] + col[t + 7]) / 3,
        b = (col[t + 2] + col[t + 5] + col[t + 8]) / 3;
      const key = (Math.round(r * 15) << 8) | (Math.round(g * 15) << 4) | Math.round(b * 15);
      const bin = bins.get(key) || bins.set(key, [0, 0, 0, 0]).get(key);
      bin[0] += r;
      bin[1] += g;
      bin[2] += b;
      bin[3]++;
    }

    let best = null;

    for (const bin of bins.values()) if (!best || bin[3] > best[3]) best = bin;
    const hex = best
      ? '#' +
        [0, 1, 2]
          .map(k =>
            Math.round(Math.min(1, Math.max(0, best[k] / best[3])) * 255)
              .toString(16)
              .padStart(2, '0')
          )
          .join('')
      : null;

    Object.defineProperty(mesh, '_dominant', { value: hex, enumerable: false, configurable: true });

    return hex;
  }

  /* the colour an object should be, and where that came from: 'set' (its panel) or 'painted' (the model's own colours) */
  function wantedColour(o) {
    if (o && HEX.test(o.colour || '')) return { hex: o.colour.toLowerCase(), from: 'set' };
    const painted = o && o.keepColour !== false ? paintedColour(o.mesh) : null;
    return painted ? { hex: painted, from: 'painted' } : null;
  }

  /* The colour checker's fresh readings, asked for at most every 20 seconds (a module that is off answers 403 and is simply not used). */
  function askMeasured(then) {
    if (demoOn || Date.now() - measured.at < 20000) return;
    if (measured.asking) return;
    measured.asking = getJSON(api('/api/colorcheck'))
      .then(data => {
        const heads = {};
        for (const s of (data && data.sensors) || []) {
          if (
            s &&
            s.status === 'reading' &&
            HEX.test(s.detected_hex || '') &&
            /^T[0-3]$/.test(s.toolhead || '')
          )
            heads[s.toolhead] = s.detected_hex.toLowerCase();
        }

        measured.heads = heads;
      })
      .catch(() => {
        measured.heads = {};
      })
      .finally(() => {
        measured.at = Date.now();
        measured.asking = null;
        if (then) then();
      });
  }

  /* what each head holds, from the best source there is */
  function headColours() {
    const live = (state.printer && state.printer.toolheads) || {};

    return [0, 1, 2, 3].map(i => {
      const t = 'T' + i,
        head = live[t] || {},
        set = state.heads[i] || {};
      if (measured.heads[t])
        return { head: i, hex: measured.heads[t], source: 'sensor', material: set.material || '' };
      if (head.filament_loaded !== false && HEX.test(head.filament_color_hex || '')) {
        return {
          head: i,
          hex: head.filament_color_hex.toLowerCase(),
          source: 'printer',
          material: head.filament_material || set.material || ''
        };
      }

      // '#9aa3ae' is the Heads block's grey for "no colour known" (slicer-settings.js), never a spool's colour
      const known = HEX.test(set.hex || '') && (set.saved || set.hex.toLowerCase() !== '#9aa3ae');

      return known
        ? { head: i, hex: set.hex.toLowerCase(), source: 'slicer', material: set.material || '' }
        : { head: i, hex: null, source: null, material: '' };
    });
  }

  /* the closest head for a colour: { head, hex, source, distance, level } or null when no head has a known colour */
  function bestHead(hex, heads = headColours()) {
    let best = null;
    for (const h of heads) {
      if (!h.hex) continue;
      const d = distance(hex, h.hex);
      if (!best || d < best.distance) best = { ...h, distance: d };
    }

    if (!best || !Number.isFinite(best.distance)) return null;
    best.level = best.distance <= CLOSE ? 'close' : best.distance <= FAR ? 'near' : 'far';
    return best;
  }

  const SOURCE_WORDS = {
    sensor: () => I18n.t('measured by the colour checker'),
    printer: () => I18n.t('as the printer reports it'),
    slicer: () => I18n.t('the filament set for this head here')
  };
  const nameOf = hex => (typeof colourWords === 'function' ? colourWords(hex) : hex);

  /* one whole sentence for a match */
  function matchWords(match) {
    if (!match)
      return I18n.t(
        "No head has a known colour yet. Load spools on the printer, or choose each head's filament in the Heads block."
      );
    const v = { head: match.head, colour: nameOf(match.hex), source: SOURCE_WORDS[match.source]() };

    if (match.level === 'close')
      return I18n.t('T{head} is the closest match ({colour}, {source}). It will look the same.', v);
    if (match.level === 'near')
      return I18n.t(
        'T{head} is the closest match ({colour}, {source}). It is a different shade of the same colour.',
        v
      );

    return I18n.t(
      'No loaded spool is near this colour. The closest is T{head} ({colour}, {source}), and it will look clearly different.',
      v
    );
  }

  /* The head for each of several colours, chosen for all of them together, the way the server's colour plan does (colour_map.match_heads):
   * a combination costs how far each colour is from its head's spool, plus how different two colours that share a head should look. Every
   * combination is scored for up to six colours; with more, the closest heads are the start and single moves are made while they help. */
  function matchSet(hexes, heads = headColours()) {
    const known = heads.filter(h => h.hex);
    if (!known.length) return hexes.map(() => null);
    const cost = hexes.map(c => known.map(h => distance(c, h.hex))),
      apart = hexes.map(a => hexes.map(b => distance(a, b)));

    const added = (n, k, plan) =>
      plan.reduce(
        (sum, other, m) => (m !== n && other === k ? sum + apart[n][m] : sum),
        cost[n][k]
      );

    const cheapest = value => known.reduce((best, h, k) => (value(k) < value(best) ? k : best), 0);
    let plan = hexes.map((c, n) => cheapest(k => cost[n][k]));

    if (hexes.length > 6) {
      for (let moved = true; moved;) {
        moved = false;
        plan.forEach((k, n) => {
          const best = cheapest(j => added(n, j, plan));
          if (added(n, best, plan) < added(n, k, plan) - 1e-9) {
            plan[n] = best;
            moved = true;
          }
        });
      }
    } else {
      let lowest = Infinity;

      const search = (some, total) => {
        if (total >= lowest - 1e-9) return;
        if (some.length === hexes.length) {
          lowest = total;
          plan = some;
          return;
        }

        known.forEach((h, k) => search([...some, k], total + added(some.length, k, some)));
      };

      search([], 0);
    }

    return plan.map((k, n) => ({
      ...known[k],
      distance: cost[n][k],
      level: cost[n][k] <= CLOSE ? 'close' : cost[n][k] <= FAR ? 'near' : 'far'
    }));
  }

  /* Gives every object on the plate that has a colour the head that fits it, in one step that Undo takes back. Returns what it did. */
  function matchAll(model) {
    const heads = headColours(),
      rows = model.onPlate(),
      moves = [],
      far = [];
    const wants = rows.map(wantedColour),
      colours = [...new Set(wants.filter(Boolean).map(w => w.hex))],
      fits = matchSet(colours, heads);
    let withColour = 0;

    for (const [n, o] of rows.entries()) {
      const want = wants[n];
      if (!want) continue;
      withColour++;
      const best = fits[colours.indexOf(want.hex)];
      if (!best) continue;
      if (best.level === 'far') far.push(o.name);
      if (best.head !== o.tool) moves.push([o.id, best.head]);
    }

    if (moves.length) model.setTools(moves);

    return {
      objects: rows.length,
      withColour,
      moved: moves.length,
      far,
      known: heads.some(h => h.hex)
    };
  }

  SL.colours = {
    CLOSE,
    FAR,
    distance,
    paintedColour,
    wantedColour,
    headColours,
    bestHead,
    matchSet,
    matchWords,
    matchAll,
    askMeasured
  };
})();

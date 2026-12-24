/* The Slicer, part 3e: calibration prints. A card from the toolbar: pick a test (temperature, flow, pressure advance, retraction, ringing), see the
 * numbers it will use and the one printer command it adds, put its tower on the plate, slice and print as usual, then enter what the printed tower
 * shows and keep the result in the head's filament numbers. The tuning command is added to the sliced file by the slice job itself (calibration.py),
 * and the settings the test wants (a speed, no infill, the top temperature) apply to this slice only: they are never saved into the person's own
 * settings. A slice made while a test is active must contain only its tower, so a plate that holds anything else is refused with the reason. */
'use strict';
(() => {
  const { state, ic, q, qa, on, esc, say, fmt } = SL;
  const KEY = 'dejavu1.slicer.calibration';
  const LABELS = {
    outer_wall_speed: ['Outer wall speed', 'mm/s'],
    inner_wall_speed: ['Inner wall speed', 'mm/s'],
    sparse_infill_density: ['Infill', '%'],
    layer_height: ['Layer height', 'mm'],
    top_shell_layers: ['Top layers', ''],
    wall_loops: ['Walls', ''],
    nozzle_temperature: ['Nozzle', '°C'],
    nozzle_temperature_initial_layer: ['First layer nozzle', '°C'],
    pressure_advance: ['Pressure advance', ''],
    slow_down_layer_time: ['Minimum layer time', 's'],
    use_firmware_retraction: ['Firmware retraction', '']
  };

  // prettier-ignore
  const READINGS = {
    temperature: [['band', 'Best band, counted from the bottom', '']],
    flow: [['band', 'Best band, counted from the bottom', '']],
    pressure_advance: [['height', 'Height of the best corners', 'mm']],
    retraction: [['height', 'Height where the strings stop', 'mm']],
    ringing: [['speed', 'Outer wall speed', 'mm/s'], ['waves', 'Ripples counted', ''], ['distance', 'Distance they cover', 'mm']]
  };
  const cal = {
    tests: null,
    test: 'temperature',
    head: 0,
    values: {},
    plan: null,
    error: null,
    known: undefined,
    reading: {},
    result: null,
    busy: false,
    token: 0
  };

  state.calibration = null; // set while a test's tower is on the plate: { test, params, head, plan, file, known }

  const W = () => SL.settings && SL.settings.w;
  const P = () => state.model;
  const spec = () => (cal.tests || []).find(t => t.id === cal.test);
  const head = () => state.heads[cal.head] || state.heads[0] || { i: 0, nozzle: 0.4 };

  /* ---- what the active test asks of the slice (read by slicer-settings.js and slicer-preview.js) ------------------------------------------ */
  const process = () => (state.calibration ? state.calibration.plan.slice.process : {});
  const filament = i =>
    state.calibration && state.calibration.head === i ? state.calibration.plan.slice.filament : {};
  const machine = () => (state.calibration ? state.calibration.plan.slice.machine : {});

  /* A plate that holds the tower and nothing else, the tower on the head the test was made for. Throws in words. */
  function forSlice() {
    const c = state.calibration;
    if (!c) return null;
    const objs = P()
      .onPlate()
      .filter(o => !o.hidden);

    if (objs.length !== 1 || objs[0].sourceName !== c.file)
      throw new Error(
        `A calibration test is on: the plate must hold only its tower. Remove the other models, or stop the test (${c.plan.title}).`
      );
    if (objs[0].tool !== c.head)
      throw new Error(
        `The ${c.plan.title} tower must print on T${c.head}, where its settings were made. Give it T${c.head} again, or stop the test.`
      );

    return { test: c.test, params: c.params, known: c.known };
  }

  function stop(quiet) {
    if (!state.calibration) return;
    state.calibration = null;
    SL.settings && SL.settings.scheduleProfile && SL.settings.scheduleProfile();
    if (SL.preview && SL.preview.renderGo) SL.preview.renderGo();
    paint();
    if (!quiet) say('The calibration test is off. Slices use your own settings again.', 'ok');
  }

  /* The chip beside Slice plate that says a test is on, and stops it. */
  function decorate(box) {
    if (!box || !state.calibration) return;
    const c = state.calibration;
    box.insertAdjacentHTML(
      'afterbegin',
      `<button type="button" class="sl-btn sl-chip sl-cal-chip" id="sl-cal-chip" data-tip="A calibration test is on. Press to stop it.">${ic('tower')}${esc(c.plan.title)} · T${c.head}${ic('x')}</button>`
    );
    on(q('#sl-cal-chip', box), 'click', () => stop());
  }

  /* ---- values ----------------------------------------------------------------------------------------------------------------------------- */
  function ownNumber(key) {
    const f = SL.filament && SL.filament.current ? SL.filament.current(cal.head) : {};
    const n = parseFloat(f[key]);
    return Number.isFinite(n) ? n : null;
  }

  function defaultsFor(t) {
    const out = {};
    for (const p of t.params) out[p.key] = p.default;
    if (t.id === 'temperature') {
      const own = ownNumber('nozzle_temperature');
      out.start = own ? Math.round((own + 15) / 5) * 5 : null;
    }
    return out;
  }

  function valuesFor(id) {
    const t = (cal.tests || []).find(x => x.id === id);
    if (!t) return {};
    const key = id + ':' + cal.head;
    if (!cal.values[key]) cal.values[key] = defaultsFor(t);
    return cal.values[key];
  }

  async function printerCommands() {
    try {
      const r = await getJSON(api('/api/printer/gcode-help'));
      cal.known = r && Array.isArray(r.names) ? r.names : null;
    } catch (_) {
      cal.known = null;
    }
  }

  async function load() {
    if (!cal.tests) {
      try {
        cal.tests = (await getJSON('/api/slicer/calibration')).tests;
      } catch (e) {
        cal.error = 'Could not read the tests: ' + e.message;
      }
    }

    if (cal.known === undefined && !SL.demo()) await printerCommands();
  }

  let timer = 0;

  function planSoon() {
    clearTimeout(timer);
    timer = setTimeout(refreshPlan, 250);
  }

  async function refreshPlan() {
    const t = spec();
    if (!t) return;
    const mine = ++cal.token;
    const r = await postJSON('/api/slicer/calibration/plan', {
      test: cal.test,
      params: valuesFor(cal.test),
      nozzle: head().nozzle || 0.4,
      known: cal.known
    });
    if (mine !== cal.token) return;
    cal.plan = r.ok ? r.body : null;
    cal.error = r.ok ? null : r.body.error || 'The test could not be planned';
    paintPlan();
  }

  /* ---- the card --------------------------------------------------------------------------------------------------------------------------- */
  function open() {
    close();
    if (SL.order) SL.order.close();
    const card = document.createElement('section');

    card.className = 'sl-card sl-cal';
    card.id = 'sl-cal';
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-label', 'Calibration prints');
    SL.root().append(card);

    SL.calEsc = e => {
      if (e.key === 'Escape' && !e.defaultPrevented) {
        e.preventDefault();
        close();
      }
    };

    document.addEventListener('keydown', SL.calEsc);
    try {
      const last = JSON.parse(store.get(KEY) || 'null');
      if (last && last.test && !state.calibration) {
        cal.test = last.test;
        cal.head = Number(last.head) || 0;
        if (last.params) cal.values[last.test + ':' + cal.head] = last.params;
      }
    } catch (_) {
      /* nothing kept */
    }

    if (state.calibration) {
      cal.test = state.calibration.test;
      cal.head = state.calibration.head;
    }
    card.innerHTML = '<p class="sl-hint">Reading the tests…</p>';
    load().then(() => {
      paint();
      if (!SL.demo()) refreshPlan();
    });
  }

  function close() {
    if (SL.calEsc) document.removeEventListener('keydown', SL.calEsc);
    const c = q('#sl-cal');
    if (c) c.remove();
  }

  function paramInput(p, v) {
    const step = p.kind === 'int' ? 1 : p.max <= 1 ? 0.0005 : 0.1;
    return `<label class="sl-cal-f"><span>${esc(p.label)}${p.unit ? ` <i>${esc(p.unit)}</i>` : ''}</span><input type="number" data-cal-p="${esc(p.key)}" value="${v === null || v === undefined ? '' : esc(v)}" min="${p.min}" max="${p.max}" step="${step}" inputmode="decimal"${p.help ? ` title="${esc(p.help)}"` : ''}></label>`;
  }

  function paint() {
    const card = q('#sl-cal'),
      t = spec();
    if (!card) return;
    if (!t) {
      card.innerHTML = `<div class="sl-ch"><b>Calibration prints</b><button type="button" class="sl-ix" id="sl-cal-x" aria-label="Close">${ic('x')}</button></div><p class="sl-hint sl-bad">${esc(cal.error || 'No tests to show.')}</p>`;
      on(q('#sl-cal-x'), 'click', close);
      return;
    }

    if (SL.demo()) return paintDemo(card, t);
    const v = valuesFor(cal.test),
      active = state.calibration;
    const heads = state.heads
      .map(
        h =>
          `<option value="${h.i}"${h.i === cal.head ? ' selected' : ''}>T${h.i} · ${esc(String(h.material || 'PLA').toUpperCase())} · ${esc(h.nozzle)} mm</option>`
      )
      .join('');

    card.innerHTML = `
      <div class="sl-ch"><b>Calibration prints</b><button type="button" class="sl-ix" id="sl-cal-x" aria-label="Close">${ic('x')}</button></div>
      <div class="sl-fil-chips" role="group" aria-label="Test">${cal.tests.map(x => `<button type="button" class="sl-chip" data-cal-test="${x.id}" aria-pressed="${x.id === cal.test}">${esc(x.title)}</button>`).join('')}</div>
      <p class="sl-hint">${esc(t.what)}</p>
      <label class="sl-cal-f sl-cal-head"><span>Print on</span><select id="sl-cal-head" aria-label="Head to calibrate">${heads}</select></label>
      <div class="sl-cal-grid" id="sl-cal-form">${t.params.map(p => paramInput(p, v[p.key])).join('')}</div>
      <div id="sl-cal-plan" aria-live="polite"></div>
      <div class="sl-ea" id="sl-cal-go"></div>
      <div class="sl-cal-res" id="sl-cal-res"></div>`;
    on(q('#sl-cal-x'), 'click', close);
    for (const b of qa('[data-cal-test]', card))
      on(b, 'click', () => {
        cal.test = b.dataset.calTest;
        cal.reading = {};
        cal.result = null;
        paint();
        refreshPlan();
      });

    on(q('#sl-cal-head'), 'change', e => {
      cal.head = Number(e.target.value) || 0;
      cal.reading = {};
      cal.result = null;
      paint();
      refreshPlan();
    });

    for (const input of qa('[data-cal-p]', card))
      on(input, 'input', () => {
        v[input.dataset.calP] = input.value === '' ? null : Number(input.value);
        cal.result = null;
        planSoon();
      });

    paintPlan();
  }

  /* The public demo is a recording with no engine and no printer: the tests are described from the recorded list, and nothing is planned or sliced. */
  function paintDemo(card, t) {
    card.innerHTML = `
      <div class="sl-ch"><b>Calibration prints</b><button type="button" class="sl-ix" id="sl-cal-x" aria-label="Close">${ic('x')}</button></div>
      <div class="sl-fil-chips" role="group" aria-label="Test">${cal.tests.map(x => `<button type="button" class="sl-chip" data-cal-test="${x.id}" aria-pressed="${x.id === cal.test}">${esc(x.title)}</button>`).join('')}</div>
      <p class="sl-hint">${esc(t.what)}</p>
      <p class="sl-hint">${esc(t.look_for)}</p>
      <p class="sl-hint">It uses the printer commands ${esc(t.needs.join(', '))}.</p>
      <p class="sl-hint sl-warn">${ic('warn')} Not in the online demo. The app makes the tower, slices it and works out the result from your print.</p>`;
    on(q('#sl-cal-x'), 'click', close);
    for (const b of qa('[data-cal-test]', card))
      on(b, 'click', () => {
        cal.test = b.dataset.calTest;
        paint();
      });
  }

  function settingLines(s) {
    const out = [];

    const put = (key, value) => {
      const [label, unit] = LABELS[key] || [key, ''];
      out.push(
        `<li><span>${esc(label)}</span><b>${typeof value === 'boolean' ? (value ? 'on' : 'off') : esc(fmt(Number(value), 4)) + (unit ? ' ' + esc(unit) : '')}</b></li>`
      );
    };

    for (const [k, val] of Object.entries(s.process || {})) put(k, val);
    for (const [k, val] of Object.entries(s.filament || {})) put(k, val);
    for (const [k, val] of Object.entries(s.machine || {})) put(k, val);
    return out;
  }

  function paintPlan() {
    const box = q('#sl-cal-plan'),
      go = q('#sl-cal-go'),
      res = q('#sl-cal-res'),
      t = spec();
    if (!box || !t) return;
    const p = cal.plan,
      active = state.calibration;

    if (!p) {
      box.innerHTML = `<p class="sl-hint${cal.error ? ' sl-bad' : ''}"${cal.error ? ' role="alert"' : ''}>${esc(cal.error || 'Working it out…')}</p>`;
      if (go) go.innerHTML = '';
      return;
    }

    const pr = p.printer;
    const printer =
      pr.state === 'ok'
        ? `<p class="sl-hint sl-ok">${ic('check')} The printer lists ${esc(pr.needs.join(', '))}.</p>`
        : pr.state === 'missing'
          ? `<p class="sl-hint sl-warn">${ic('warn')} The printer does not list ${esc(pr.missing.join(', '))}. A file that calls a command the printer lacks stops there.</p>`
          : '<p class="sl-hint">Not checked: no printer answered with its command list.</p>';
    const rows = p.bands
      ? `<ol class="sl-cal-bands" aria-label="Bands from the bottom">${p.bands.map(b => `<li><span>${b.band}</span><span>${fmt(b.from, 1)}–${fmt(b.to, 1)} mm</span><b>${esc(b.value)}${cal.test === 'flow' ? ' %' : ' °C'}</b></li>`).join('')}</ol>`
      : `<p class="sl-cal-top">${fmt(p.height, 0)} mm tall${p.top !== null && p.top !== undefined ? ` · reaches ${esc(fmt(p.top, 4))}${cal.test === 'ringing' ? ' mm/s²' : cal.test === 'retraction' ? ' mm' : ''}` : ''}</p>`;
    const lines = settingLines(p.slice);

    box.innerHTML = `${rows}${printer}<code class="sl-cal-cmd">${esc(p.command)}</code>
      ${lines.length ? `<details class="sl-cal-set"><summary>Settings for this slice only · ${lines.length}</summary><ul class="sl-cal-list">${lines.join('')}</ul></details>` : ''}
      ${p.slice.advice.map(a => `<p class="sl-hint">${esc(a)}</p>`).join('')}`;
    const objects = P()
      .onPlate()
      .filter(o => !o.hidden).length;

    go.innerHTML = active
      ? `<button type="button" class="sl-btn" id="sl-cal-stop">Stop the test</button>`
      : `<button type="button" class="sl-btn sl-primary" id="sl-cal-put">${ic('tower')}${objects ? `Replace the plate with the tower` : 'Put the tower on the plate'}</button>${objects ? `<span class="sl-hint">${objects} model${objects > 1 ? 's' : ''} come off the plate. Ctrl Z brings them back.</span>` : ''}`;
    on(q('#sl-cal-put'), 'click', e => SL.busy(e.currentTarget, 'Making the tower…', put));
    on(q('#sl-cal-stop'), 'click', () => stop());
    paintResult(res);
  }

  function paintResult(res) {
    if (!res) return;
    const t = spec(),
      fields = READINGS[cal.test] || [];
    const done = cal.result;

    res.innerHTML = `<h3>After the print</h3>
      <div class="sl-cal-grid">${fields.map(([k, label, unit]) => `<label class="sl-cal-f"><span>${esc(label)}${unit ? ` <i>${esc(unit)}</i>` : ''}</span><input type="number" data-cal-r="${k}" value="${cal.reading[k] ?? ''}" step="any" inputmode="decimal"></label>`).join('')}</div>
      <div class="sl-ea"><button type="button" class="sl-btn" id="sl-cal-work">Work it out</button></div>
      ${done ? `<p class="sl-cal-answer" role="status">${esc(done.text)}</p>${done.save ? `<div class="sl-ea"><button type="button" class="sl-btn sl-primary" id="sl-cal-keep">Keep it for T${cal.head}'s filament</button></div>` : '<p class="sl-hint">Nothing is saved: the printer’s own settings are not written by Deja Vu1.</p>'}` : ''}
      ${cal.test === 'pressure_advance' || cal.test === 'ringing' ? '<p class="sl-hint">Klipper keeps this test’s speed limits until the printer’s firmware restarts. Restart it before the next print.</p>' : ''}`;
    for (const input of qa('[data-cal-r]', res))
      on(input, 'input', () => {
        cal.reading[input.dataset.calR] = input.value === '' ? undefined : Number(input.value);
      });
    on(q('#sl-cal-work'), 'click', work);
    on(q('#sl-cal-keep'), 'click', keep);
    void t;
  }

  /* ---- doing it --------------------------------------------------------------------------------------------------------------------------- */
  async function put() {
    const p = cal.plan;
    if (!p) return;
    const made = await postJSON('/api/slicer/calibration/model', {
      test: cal.test,
      params: valuesFor(cal.test),
      nozzle: head().nozzle || 0.4,
      known: cal.known
    });
    if (!made.ok) return say(made.body.error || 'The tower could not be made.', 'warn');
    try {
      const res = await fetch(`/api/files/raw?name=${encodeURIComponent(made.body.file)}`);
      if (!res.ok) throw new Error(`The server said ${res.status}`);
      const mesh = await DV3D.parseModel(await res.arrayBuffer(), made.body.file);
      P().clear();
      P().add(
        { name: made.body.file, mesh, sourceName: made.body.file, tool: cal.head },
        { checkpoint: false }
      ); // clear and add are one undo step
    } catch (e) {
      return say(`The tower could not be put on the plate: ${e.message}`, 'warn');
    }

    state.calibration = {
      test: cal.test,
      params: made.body.plan.params,
      head: cal.head,
      plan: made.body.plan,
      file: made.body.file,
      known: cal.known === undefined ? null : cal.known
    };
    try {
      store.set(
        KEY,
        JSON.stringify({ test: cal.test, head: cal.head, params: made.body.plan.params })
      );
    } catch (_) {
      /* not kept */
    }

    SL.settings && SL.settings.scheduleProfile && SL.settings.scheduleProfile();
    if (SL.preview && SL.preview.renderGo) SL.preview.renderGo();
    say(
      `The ${made.body.plan.title} tower is on the plate for T${cal.head}. Slice it and print as usual.`,
      'ok'
    );
    paint();
  }

  async function work() {
    const cur = SL.filament && SL.filament.current ? SL.filament.current(cal.head) : {};
    const r = await postJSON('/api/slicer/calibration/result', {
      test: cal.test,
      params:
        state.calibration && state.calibration.test === cal.test
          ? state.calibration.params
          : valuesFor(cal.test),
      reading: cal.reading,
      current: cur.filament_flow_ratio === undefined ? null : Number(cur.filament_flow_ratio)
    });

    cal.result = r.ok
      ? r.body
      : { text: r.body.error || 'That could not be worked out.', save: null };
    paintResult(q('#sl-cal-res'));
  }

  function keep() {
    const r = cal.result;
    if (!r || !r.save) return;
    state.preset.tune[cal.head] = { ...(state.preset.tune[cal.head] || {}), ...r.save };
    SL.settings.save();
    SL.settings.headsChanged();
    if (SL.filament && SL.filament.repaint) SL.filament.repaint();
    say(
      `Kept for T${cal.head}: ${Object.entries(r.save)
        .map(([k, val]) => `${(LABELS[k] || [k])[0]} ${val}`)
        .join(', ')}. The next slice uses it.`,
      'ok'
    );
  }

  SL.calibrate = { open, close, stop, forSlice, decorate, process, filament, machine };
})();

/* mesh-care.js: the bed mesh kept, read in words and measured on request.
 *
 * Sits under the map in the Bed mesh card on the Printer screen. Every figure and sentence comes from
 * /api/printer/mesh/history (backend/mesh_history.py: the shape in words, the change from the mesh before it, the one thing to do and where
 * that comes from). The guided measure runs on the server (backend/mesh_measure.py), so closing this page or a phone going to sleep does not
 * stop it; this card only starts it, shows its steps and asks it to stop. Stop works until the probe begins: once the printer is probing it
 * runs that to the end, and the card says so before it starts.
 */
'use strict';
window.MeshCare = (() => {
  const LAYERS = [0.08, 0.12, 0.16, 0.2, 0.24, 0.28];
  const SETTLE = [0, 5, 10, 15, 20];
  const KEY = { layer: 'dejavu1.meshLayer', twin: 'dejavu1.meshOnTwin' };
  const STATE_WORDS = {
    done: 'done',
    doing: 'now',
    waiting: 'waiting',
    skipped: 'skipped',
    failed: 'failed'
  };
  let state = null,
    printerId = null,
    hist = null,
    current = null,
    job = null,
    poll = null,
    wasRunning = false;
  let twinModel = null;
  let layer = Number(store.get(KEY.layer)) || 0.2;
  let onTwin = store.get(KEY.twin) === '1';
  let viewId = null,
    askForget = null;
  const form = { clear: false, heat: false, bed: '', settle: 5, off: true };

  const read = path => getJSON(api(path)).catch(() => null);
  const live = body =>
    body && !body.error && !body.module_disabled && (body.connected !== false || body.demo);
  const busy = s => s && (s.state === 'printing' || s.state === 'paused');
  const canDrive = s => s && s.state && !s.link_lost;
  const mm = v => `${Math.abs(v).toFixed(3)} mm`;

  const when = at =>
    at
      ? new Date(at * 1000).toLocaleString([], {
          day: 'numeric',
          month: 'short',
          hour: 'numeric',
          minute: '2-digit'
        })
      : '—';

  const toC = v => (tempUnit === 'F' ? ((v - 32) * 5) / 9 : v);
  const running = () => Boolean(job && job.state === 'running');
  const colour = (v, lo, hi) =>
    window.PrinterExtras ? PrinterExtras.meshColour(v, lo, hi) : '#ccc';
  const safeUrl = u => (typeof u === 'string' && /^https:\/\//.test(u) ? u : '');

  /* One scale for every picture in the card, so the same colour means the same height in each. */
  function scale() {
    const heights = [];
    ((hist && hist.entries) || []).forEach(e => {
      if (e.analysis) heights.push(e.analysis.lowest, e.analysis.highest);
    });
    if (hist && hist.current && hist.current.analysis)
      heights.push(hist.current.analysis.lowest, hist.current.analysis.highest);
    return heights.length ? [Math.min(...heights), Math.max(...heights)] : [0, 0];
  }

  function picture(probed, cls, label, titles) {
    const rows = probed.length,
      cols = probed[0].length,
      [lo, hi] = scale();
    const cells = probed
      .map((row, r) =>
        row
          .map(
            (v, c) =>
              `<rect x="${c}" y="${rows - 1 - r}" width="1" height="1" fill="${colour(v, lo, hi)}">${titles ? `<title>${v.toFixed(3)} mm</title>` : ''}</rect>`
          )
          .join('')
      )
      .join('');

    return `<svg class="${cls}" viewBox="0 0 ${cols} ${rows}" preserveAspectRatio="none" role="img" aria-label="${esc(label)}">${cells}</svg>`;
  }

  const wordsList = a =>
    `<ul class="mcare-words">${((a && a.words) || []).map(w => `<li>${esc(w)}</li>`).join('')}</ul>`;

  function figures(c) {
    if (!c || !c.comparable) return '';
    const row = (k, v) => `<div><dt>${k}</dt><dd>${v}</dd></div>`;
    const sign = v => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(3)} mm`;
    return `<dl class="mcare-figures">${row('Smallest change', sign(c.smallest))}${row('Largest change', sign(c.largest))}${row('Mean change', sign(c.mean))}
      ${row('Standard deviation', mm(c.std))}${row('Largest, ignoring sign', mm(c.abs_max))}${row('Mean, ignoring sign', mm(c.abs_mean))}</dl>`;
  }

  function changeBlock(c) {
    if (!c) return '';
    return `<details class="mcare-change"><summary>Compared with the mesh before it</summary>
      <ul class="mcare-words">${(c.words || []).map(w => `<li>${esc(w)}</li>`).join('')}</ul>${figures(c)}</details>`;
  }

  /* ---------- what the mesh says ---------- */
  function drawSay() {
    const host = $('mcare-say');
    if (!host) return;
    if (!hist) {
      host.innerHTML = '';
      return;
    }
    const cur = hist.current;
    const adv = hist.advice || {};
    const src =
      adv.source && safeUrl(adv.source.url)
        ? ` <a href="${esc(adv.source.url)}" target="_blank" rel="noopener noreferrer">${esc(adv.source.label)}</a>`
        : '';
    const keptNote = !cur
      ? ''
      : cur.kept_id
        ? `<p class="mcare-keep">Kept, so the next mesh can be compared with it.</p>`
        : `<p class="mcare-keep">This mesh is not kept yet. <button type="button" class="btn small" data-mcare="keep">Keep it</button></p>`;

    host.innerHTML = `<h3 class="mcare-h" id="mcare-say-h">What the mesh says</h3>
      ${
        cur
          ? wordsList(cur.analysis) + changeBlock(cur.change) + keptNote
          : `<p class="field-hint">${hist.entries.length ? 'The printer holds no mesh right now. The notes below are about the newest one kept.' : esc(hist.problem || 'The printer holds no mesh right now.')}</p>`
      }
      <div class="mcare-advice" data-kind="${esc(adv.kind || '')}"><p><b>One thing to do:</b> ${esc(adv.do || '')}</p>
        <p class="field-hint">${esc(adv.why || '')}${src}</p>
        <label class="mcare-layer">Layer height for this advice <select id="mcare-layer" aria-describedby="mcare-layer-note">${LAYERS.map(l => `<option value="${l}" ${l === hist.layer ? 'selected' : ''}>${l} mm</option>`).join('')}</select></label>
        <span class="field-hint" id="mcare-layer-note">Used for the advice only. The mesh itself is never changed.</span></div>
      ${hist.demo ? '<p class="demo-note">Demo meshes, made up</p>' : ''}`;
  }

  /* ---------- the measure ---------- */
  function stepsList(j) {
    return `<ol class="mcare-steps">${j.steps
      .map(
        s => `<li class="mcare-step" data-state="${esc(s.state)}"><span class="mcare-state">${esc(STATE_WORDS[s.state] || s.state)}</span>
      <span class="mcare-label">${esc(s.label)}</span>${s.detail ? `<span class="mcare-detail-text">${esc(s.detail)}</span>` : ''}</li>`
      )
      .join('')}</ol>`;
  }

  function whyNot() {
    if (!state || !canDrive(state))
      return 'The printer is not answering, so it cannot be measured now.';
    if (busy(state))
      return 'The printer is printing or paused. A measure moves the head across the whole plate, so it waits until the print ends.';
    return '';
  }

  function drawMeasure() {
    const host = $('mcare-measure');
    if (!host) return;
    const block = why => `<h3 class="mcare-h" id="mcare-measure-h">Measure the bed</h3>${why}`;

    if (running()) {
      const probing = !job.can_stop;
      host.innerHTML = block(`<div role="status" aria-live="polite">${stepsList(job)}</div>
        <p class="field-hint">${
          probing
            ? 'The printer is probing. It runs that to the end: Halt on this screen stops it at once, and the printer then needs a firmware restart.'
            : 'Stop works until the probe begins.'
        }</p>
        <div class="mcare-buttons"><button type="button" class="btn small" data-mcare="stop" ${job.can_stop && !job.stopping ? '' : 'disabled'}>${job.stopping ? 'Stopping…' : 'Stop'}</button></div>`);
      return;
    }

    const blocked = whyNot();
    const target = state && state.bed_target > 0 ? state.bed_target : 60;

    if (form.bed === '')
      form.bed = String(Math.round(tempUnit === 'F' ? (target * 9) / 5 + 32 : target));
    const last =
      job && job.finished_at
        ? `<div role="status" aria-live="polite" class="mcare-last" data-state="${esc(job.state)}"><p><b>${job.state === 'done' ? 'Last measure: done' : job.state === 'stopped' ? 'Last measure: stopped' : 'Last measure: failed'}</b>
          at ${esc(when(job.finished_at))}.${job.message ? ' ' + esc(job.message) : ''}</p>${stepsList(job)}</div>`
        : '';

    host.innerHTML = block(`${last}
      <p class="field-hint">Deja Vu1 homes the printer if it needs to, heats the bed if you ask, lets it settle, probes it with the printer's own command, and keeps the result with today's date.</p>
      <div class="mcare-form">
        <label class="mcare-check"><input type="checkbox" id="mcare-clear" ${form.clear ? 'checked' : ''}> The bed is clear</label>
        <label class="mcare-check"><input type="checkbox" id="mcare-heat" ${form.heat ? 'checked' : ''}> Heat the bed first</label>
        <div class="mcare-heat-fields" ${form.heat ? '' : 'hidden'}>
          <label>Bed temperature <input type="number" inputmode="decimal" id="mcare-bed" value="${esc(form.bed)}" style="width:5.5em"> °${tempUnit}</label>
          <label>Then wait <select id="mcare-settle">${SETTLE.map(m => `<option value="${m}" ${m === form.settle ? 'selected' : ''}>${m ? m + ' minutes' : 'no time'}</option>`).join('')}</select></label>
          <label class="mcare-check"><input type="checkbox" id="mcare-off" ${form.off ? 'checked' : ''}> Turn the heater off afterwards</label>
        </div>
        <div class="mcare-buttons"><button type="button" class="btn" data-mcare="start" ${form.clear && !blocked ? '' : 'disabled'}>Start the measure</button></div>
        ${blocked ? `<p class="field-hint">${esc(blocked)}</p>` : ''}
        <p class="field-hint">Stop works until the probe begins. Once the printer is probing it runs that to the end.</p>
      </div>`);
    const $c = id => host.querySelector(id);

    $c('#mcare-clear').addEventListener('change', e => {
      form.clear = e.target.checked;
      drawMeasure();
      $('mcare-clear').focus();
    });
    $c('#mcare-heat').addEventListener('change', e => {
      form.heat = e.target.checked;
      drawMeasure();
      $('mcare-heat').focus();
    });
    $c('#mcare-bed').addEventListener('input', e => {
      form.bed = e.target.value;
    });
    $c('#mcare-settle').addEventListener('change', e => {
      form.settle = Number(e.target.value);
    });
    const off = $c('#mcare-off');

    if (off)
      off.addEventListener('change', e => {
        form.off = e.target.checked;
      });
  }

  /* ---------- the kept meshes ---------- */
  function rowHtml(e) {
    const a = e.analysis,
      open = viewId === e.id;
    const details = [
      e.source_words,
      e.bed_c != null ? `bed ${formatTemp(e.bed_c)}` : '',
      e.settle_min ? `settled ${e.settle_min} min` : ''
    ]
      .filter(Boolean)
      .join(' · ');
    const same =
      hist.current_kept === e.id
        ? ' <span class="mcare-tag">same as the printer\'s mesh now</span>'
        : '';
    const confirm =
      askForget === e.id
        ? `<span class="mcare-ask">Forget this record? <button type="button" class="btn small" data-mcare="forget-yes" data-id="${esc(e.id)}">Yes, forget it</button> <button type="button" class="btn small" data-mcare="forget-no">No</button></span>`
        : `<button type="button" class="btn small" data-mcare="forget" data-id="${esc(e.id)}">Forget</button>`;

    return `<li class="mcare-row" data-id="${esc(e.id)}">
      ${picture(e.probed, 'mcare-thumb', `Mesh kept ${when(e.at)}, spread ${a.range.toFixed(3)} mm`, false)}
      <div class="mcare-row-main"><b>${esc(when(e.at))}</b>${same}<span class="mcare-meta">${esc(details)}</span>
        <span class="mcare-meta">Spread <b>${a.range.toFixed(3)} mm</b> · ${a.rows} × ${a.cols} points</span></div>
      <div class="mcare-row-actions"><button type="button" class="btn small" data-mcare="view" data-id="${esc(e.id)}" aria-expanded="${open}">${open ? 'Hide' : 'View'}</button> ${confirm}</div>
      ${open ? `<div class="mcare-open">${picture(e.probed, 'mcare-big', `Mesh kept ${when(e.at)}`, true)}${wordsList(a)}${changeBlock(e.change)}</div>` : ''}</li>`;
  }

  function drawKept() {
    const host = $('mcare-kept');
    if (!host) return;
    if (!hist) {
      host.innerHTML = '';
      return;
    }
    const [lo, hi] = scale();

    host.innerHTML = `<h3 class="mcare-h" id="mcare-kept-h">Kept meshes <span class="mcare-count">${esc(I18n.t('{kept} of {max} kept', { kept: hist.kept, max: hist.max }))}</span></h3>
      ${
        hist.entries.length
          ? `<ul class="mcare-list">${hist.entries.map(rowHtml).join('')}</ul>
        <p class="field-hint">Every picture uses one colour scale, ${lo.toFixed(3)} to ${hi.toFixed(3)} mm, so the same colour is the same height. Front of the bed at the bottom. The oldest are dropped past ${hist.max}.</p>`
          : '<p class="field-hint">Nothing kept yet. A measure keeps its result by itself; a mesh the printer made on its own is kept when you press Keep it.</p>'
      }`;
  }

  /* ---------- the twin ---------- */
  function drawTwin() {
    const host = $('mcare-twin');
    if (!host) return;
    host.innerHTML = `<label class="mcare-check"><input type="checkbox" id="mcare-twin-on" ${onTwin ? 'checked' : ''}> Show the printer's mesh on the twin's bed</label>
      <span class="field-hint">Painted in the map's hues, paler because of the twin's light. The dashed line is the area the printer probed, back of the bed at the top. The bed shows when the twin's case is see-through or off.</span>
      ${onTwin ? '<div class="mcare-buttons"><button type="button" class="btn small" data-mcare="look">Make the case see-through and look from above</button></div>' : ''}`;
  }

  /* The Workshop script owns the twin and hands its model over (as it does for the layer slider), so this card never reaches for it. */
  function paintTwin() {
    if (!twinModel || typeof twinModel.setBedMesh !== 'function') return false;
    return twinModel.setBedMesh(onTwin ? current : null, colour);
  }

  function twin(model) {
    if (model === twinModel) return;
    twinModel = model || null;
    if (twinModel && onTwin) paintTwin();
  }

  function draw() {
    const t = (state && state.tuning) || {};
    const host = $('pp-mesh-care');
    if (host) host.hidden = t.bed_mesh === false;
    drawSay();
    drawMeasure();
    drawKept();
    drawTwin();
  }

  /* ---------- loading ---------- */
  async function load() {
    const [h, m] = await Promise.all([
      read(`/api/printer/mesh/history?layer=${layer}`),
      read('/api/printer/mesh')
    ]);
    hist = live(h) ? h : null;
    current = live(m) && m.probed ? m : null;
    draw();
    paintTwin();
  }

  async function loadJob() {
    const body = await read('/api/printer/mesh/measure');
    job = live(body) ? body.job : null;
    const now = running();
    if (wasRunning && !now && job) finished();
    wasRunning = now;
    drawMeasure();
    clearTimeout(poll);
    if (now) poll = setTimeout(loadJob, 2000);
  }

  function finished() {
    if (job.state === 'done') toast('Bed measured and kept', 'ok');
    else if (job.state === 'stopped') toast(job.message || 'The measure was stopped', 'warn', 6000);
    else toast(`The measure failed: ${job.message || 'no reason given'}`, 'bad', 9000);
    if (window.PrinterExtras) PrinterExtras.loadMesh();
    load();
  }

  /* ---------- actions ---------- */
  async function act(button) {
    const what = button.dataset.mcare,
      id = button.dataset.id;
    if (what === 'view') {
      viewId = viewId === id ? null : id;
      drawKept();
      return;
    }

    if (what === 'forget') {
      askForget = id;
      drawKept();
      return;
    }

    if (what === 'forget-no') {
      askForget = null;
      drawKept();
      return;
    }

    if (what === 'forget-yes') {
      askForget = null;
      const r = await runCommand(
        button,
        '/api/printer/mesh/forget',
        { id },
        { sending: 'Forgetting…', done: 'Record forgotten', failed: 'Could not forget it' }
      );

      if (r.ok) {
        if (viewId === id) viewId = null;
        load();
      }
      return;
    }

    if (what === 'look') {
      const press = sel => {
        const b = document.querySelector(sel);
        if (b) b.click();
        return Boolean(b);
      };

      const seeThrough = press('#twin-case [data-case="glass"]'),
        above = press('#wf-views [data-view="top"]'),
        done = seeThrough && above;

      toast(
        done
          ? 'The twin now has a see-through case and looks from above. Press the printer on the Printer screen to change that with its own buttons.'
          : 'The twin is not ready yet. Try again in a moment.',
        done ? 'ok' : 'warn',
        7000
      );

      return;
    }

    if (what === 'keep') {
      const r = await runCommand(
        button,
        '/api/printer/mesh/keep',
        {},
        { sending: 'Keeping…', done: 'Mesh kept', failed: 'Could not keep it' }
      );
      if (r.ok) load();
      return;
    }

    if (what === 'stop') {
      const r = await runCommand(
        button,
        '/api/printer/control/mesh-measure-stop',
        {},
        { sending: 'Stopping…', done: 'Stop sent', failed: 'Could not stop' }
      );
      if (r.ok) {
        job = r.result.body.job || job;
        drawMeasure();
        loadJob();
      }

      return;
    }

    if (what === 'start') {
      const celsius = form.heat ? toC(parseFloat(form.bed)) : null;
      if (form.heat && !Number.isFinite(celsius)) {
        toast('Type the bed temperature first', 'warn');
        return;
      }
      const body = {
        clear: form.clear,
        bed_c: celsius == null ? null : Math.round(celsius * 10) / 10,
        settle_min: form.heat ? form.settle : 0,
        heat_off_after: form.off
      };
      const r = await runCommand(button, '/api/printer/control/mesh-measure', body, {
        sending: 'Starting…',
        done: 'Measure started',
        failed: 'Could not start the measure'
      });

      if (r.ok) {
        job = r.result.body.job;
        wasRunning = true;
        form.clear = false;
        drawMeasure();
        clearTimeout(poll);
        poll = setTimeout(loadJob, 1500);
      }
    }
  }

  function onState(s) {
    const prev = state;
    state = s;
    if (!s) return;
    if (!prev || prev.printer_id !== s.printer_id) {
      printerId = s.printer_id;
      hist = null;
      current = null;
      job = null;
      wasRunning = false;
      viewId = null;
      askForget = null;
      paintTwin();
      form.bed = '';
      form.clear = false;
      if (canDrive(s)) {
        load();
        loadJob();
      } else draw();

      return;
    }

    const t = s.tuning || {},
      pt = prev.tuning || {};
    if (t.mesh_profile !== pt.mesh_profile) load();
    if (busy(s) !== busy(prev) || canDrive(s) !== canDrive(prev)) drawMeasure();
  }

  function init() {
    const host = $('pp-mesh-care');
    if (!host) return;
    host.innerHTML =
      '<section class="mcare-block" id="mcare-say" aria-labelledby="mcare-say-h"></section><section class="mcare-block" id="mcare-measure" aria-labelledby="mcare-measure-h"></section>' +
      '<section class="mcare-block" id="mcare-kept" aria-labelledby="mcare-kept-h"></section><section class="mcare-block" id="mcare-twin"></section>';
    host.addEventListener('click', e => {
      const b = e.target.closest('[data-mcare]');
      if (b && !b.disabled) act(b);
    });
    host.addEventListener('change', e => {
      if (e.target.id === 'mcare-layer') {
        layer = Number(e.target.value);
        store.set(KEY.layer, String(layer));
        load();
      }

      if (e.target.id === 'mcare-twin-on') {
        onTwin = e.target.checked;
        store.set(KEY.twin, onTwin ? '1' : '0');
        drawTwin();
        $('mcare-twin-on').focus();
        if (!paintTwin() && onTwin)
          toast(
            'The twin is not showing yet. Open the Printer screen with the twin visible, then try again.',
            'warn',
            6000
          );
      }
    });

    window.addEventListener('dv-state', e =>
      drawSafely('The bed mesh notes', () => onState(e.detail))
    );
    window.addEventListener('dv-section', () => setTimeout(paintTwin, 0));
    draw();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return {
    load,
    paintTwin,
    twin,
    get job() {
      return job;
    },
    get history() {
      return hist;
    }
  };
})();

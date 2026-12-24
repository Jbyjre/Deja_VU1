/* calibrate-care.js: the Calibrate sheet on the Printer screen.
 *
 * Four blocks, each drawn alone: heater tuning, vibration compensation, head offsets, flow and pressure advance. Every figure and sentence comes
 * from /api/printer/calibrate (backend/calibrate_view.py: what the printer reports, the records kept here, the run in progress, Snapmaker's own
 * guidance with its source). A run happens on the server (backend/calibrate_jobs.py), so closing this page or a phone going to sleep does not
 * stop it; this card starts it, shows its steps and polls only while one runs. Once a run has started nothing here can stop it: the printer
 * runs it to the end and only Halt stops it, which the card says before a run starts.
 */
'use strict';
window.CalibrateCare = (() => {
  // Each step's word, through I18n.t so a translated page shows it in its language (a bare lowercase word is not catalogued by itself).
  const STATE_WORDS = {
    done: () => I18n.t('done'),
    doing: () => I18n.t('now'),
    waiting: () => I18n.t('waiting'),
    skipped: () => I18n.t('skipped'),
    failed: () => I18n.t('failed')
  };
  const EXAMPLE = { head: 170, bed: 60 };
  let state = null,
    printerId = null,
    data = null,
    job = null,
    poll = null,
    wasRunning = false,
    timer = null;
  let askForget = null;
  const form = { heater: '', target: '', clear: false };

  const read = path => getJSON(api(path)).catch(() => null);
  const live = body =>
    body && !body.error && !body.module_disabled && (body.connected !== false || body.demo);
  const busy = s => s && (s.state === 'printing' || s.state === 'paused');
  const canDrive = s => s && s.state && !s.link_lost;
  const running = () => Boolean(job && job.state === 'running');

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
  const fromC = v => (tempUnit === 'F' ? (v * 9) / 5 + 32 : v);
  const num = (v, p) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(p) : '—');
  const sign = (v, p) =>
    typeof v === 'number' ? `${v < 0 ? '−' : '+'}${Math.abs(v).toFixed(p)}` : '—';
  const safeUrl = u => (typeof u === 'string' && /^https:\/\//.test(u) ? u : '');
  const reading = () => (data && data.reading) || null;

  const heaters = () => {
    const r = reading();
    return r ? (r.heads || []).concat(r.bed ? [r.bed] : []) : [];
  };

  const labelOf = h =>
    h.heater === 'heater_bed' ? 'Bed' : `Head ${String(h.head).replace(/^T/, '')}`;
  const records = kind => (data && data.records && data.records[kind]) || [];

  /* ---------- the run in progress, or the last one ---------- */
  function stepsList(j) {
    return `<ol class="ccal-steps">${j.steps
      .map(
        s => `<li class="ccal-step" data-state="${esc(s.state)}"><span class="ccal-state">${esc(STATE_WORDS[s.state] ? STATE_WORDS[s.state]() : s.state)}</span>
      <span class="ccal-label">${esc(s.label)}</span>${s.detail ? `<span class="ccal-detail">${esc(s.detail)}</span>` : ''}</li>`
      )
      .join('')}</ol>`;
  }

  const jobName = j =>
    j.kind === 'pid' ? `Tuning ${j.label} at ${formatTemp(j.target_c)}` : 'Vibration compensation';

  function drawRun() {
    const host = $('ccal-run');
    if (!host) return;
    if (!job) {
      host.innerHTML = '';
      host.hidden = true;
      return;
    }

    host.hidden = false;
    if (running()) {
      host.innerHTML = `<h3 class="ccal-h" id="ccal-run-h">${esc(jobName(job))}</h3><div role="status" aria-live="polite">${stepsList(job)}</div>
        <p class="field-hint keep">The printer runs this to the end. Halt on this screen is the only thing that stops it, and the printer then needs a firmware restart. Other controls wait.</p>`;
      return;
    }

    const words = job.state === 'done' ? 'done' : 'failed';

    host.innerHTML = `<h3 class="ccal-h" id="ccal-run-h">Last run</h3><div role="status" aria-live="polite" class="ccal-last" data-state="${esc(job.state)}">
      <p><b>${esc(jobName(job))}: ${words}</b> at ${esc(when(job.finished_at))}.${job.message ? ' ' + esc(job.message) : ''}</p>${stepsList(job)}</div>`;
  }

  /* ---------- why a run cannot start now ---------- */
  function whyNot(kind) {
    const r = reading();
    if (!state || !canDrive(state))
      return 'The printer is not answering, so nothing can be started now.';
    if (busy(state))
      return 'The printer is printing or paused. A calibration moves the head and heaters, so it waits until the print ends.';
    if (running()) return 'A calibration is running.';
    if (!r) return 'The printer has not said what it can do yet.';
    if (!r.u1) return 'These runs are written for the Snapmaker U1. This printer is not a U1.';
    if (r.busy)
      return `The printer is ${r.main_state_words || 'calibrating'} (started on its own screen). Wait for it to finish.`;
    const command = { pid: 'PID_CALIBRATE', shaper: 'SHAPER_CALIBRATE', read: 'SET_INPUT_SHAPER' }[
      kind
    ];
    if (r.commands && !r.commands[command]) return `The printer does not list ${command}.`;
    if (kind === 'shaper' && r.shaper && r.shaper.has_tester === false)
      return "The printer's configuration has no vibration tester (an accelerometer), so it cannot calibrate this.";

    return '';
  }

  /* ---------- heater tuning ---------- */
  function keptWords(h) {
    if (h.pid_kept === true) return 'The printer keeps the result itself.';
    if (h.pid_kept === false)
      return "This heater's own saved file is switched off: the result waits for a save that Deja Vu1 never sends.";
    return 'The printer does not say whether it keeps the result.';
  }

  function heaterRow(h) {
    const last = records('pid').find(e => e.heater === h.heater);
    const v = last && last.values;
    const lastText = last
      ? `Last tuned ${esc(when(last.at))} at ${esc(formatTemp(last.target_c))}${v ? `: Kp ${num(v.kp, 3)}, Ki ${num(v.ki, 3)}, Kd ${num(v.kd, 3)}` : ', numbers not heard'}`
      : 'Not tuned from here yet';
    const allowed =
      h.pid_allowed === false
        ? ' <span class="ccal-tag">not allowed by its configuration</span>'
        : '';

    return `<li class="ccal-row"><div class="ccal-row-main"><b>${esc(labelOf(h))}</b>${allowed}
      <span class="ccal-meta">${esc(formatTemp(h.temperature))} now${h.target > 0 ? `, heating to ${esc(formatTemp(h.target))}` : ''}${h.max_temp != null ? `, limit ${esc(formatTemp(h.max_temp))}` : ''}</span>
      <span class="ccal-meta">${lastText}</span>
      <span class="ccal-meta">${esc(keptWords(h))}</span></div></li>`;
  }

  function defaultTarget(h) {
    const c =
      h && h.target > 0 ? h.target : h && h.heater === 'heater_bed' ? EXAMPLE.bed : EXAMPLE.head;
    return String(Math.round(fromC(c)));
  }

  function drawHeat() {
    const host = $('ccal-heat');
    if (!host) return;
    const rows = heaters();
    const head = '<h3 class="ccal-h" id="ccal-heat-h">Heater tuning</h3>';

    if (!rows.length) {
      host.innerHTML = `${head}<p class="field-hint">${esc((data && data.problem) || 'The printer has not reported its heaters.')}</p>`;
      return;
    }
    const choices = rows.filter(h => h.pid_allowed !== false);

    if (!choices.some(h => h.heater === form.heater)) {
      form.heater = choices[0] ? choices[0].heater : '';
      form.target = '';
    }
    const chosen = rows.find(h => h.heater === form.heater);
    if (form.target === '') form.target = defaultTarget(chosen);
    const blocked = whyNot('pid');

    host.innerHTML = `${head}<ul class="ccal-list">${rows.map(heaterRow).join('')}</ul>
      <div class="ccal-form">
        <label>Heater <select id="ccal-heater">${choices.map(h => `<option value="${esc(h.heater)}" ${h.heater === form.heater ? 'selected' : ''}>${esc(labelOf(h))}</option>`).join('')}</select></label>
        <label>Target <input type="number" inputmode="decimal" id="ccal-target" value="${esc(form.target)}" style="width:5.5em"> °${tempUnit}</label>
        <div class="ccal-buttons"><button type="button" class="btn" data-ccal="pid-start" ${choices.length && !blocked ? '' : 'disabled'}>Tune this heater</button></div>
        ${blocked ? `<p class="field-hint">${esc(blocked)}</p>` : ''}
        <p class="field-hint">The printer heats the heater to the target and cycles it for several minutes, then prints the numbers it works with. It runs to the end: only Halt stops it. The target starts at the heater's current target, or at the example Klipper's guide gives.</p>
      </div>`;
  }

  /* ---------- vibration compensation ---------- */
  function axisWords(letter, a) {
    const pick = a.now || a.selected;
    if (!pick) return '';
    const head = `<span class="ccal-axis-head"><b>${letter.toUpperCase()}</b> ${esc(pick.type)} at ${num(pick.freq, 1)} Hz</span>`;
    const parts = [];

    if (
      a.recommended &&
      (!a.selected ||
        a.recommended.type !== a.selected.type ||
        a.recommended.freq !== a.selected.freq)
    ) {
      parts.push(
        `The printer's fit recommended ${esc(a.recommended.type)} at ${num(a.recommended.freq, 1)} Hz.`
      );
    }

    if (a.default_used)
      parts.push('The fitted frequency was out of range, so the printer used its default.');
    if (a.vibrations != null && !a.default_used)
      parts.push(
        `${num(a.vibrations, 1)} % of the vibration is left at this frequency, smoothing about ${num(a.smoothing, 3)}.`
      );

    return `<li class="ccal-axis">${head}${parts.length ? `<span class="ccal-meta">${parts.join(' ')}</span>` : ''}</li>`;
  }

  function drawShaper() {
    const host = $('ccal-shaper');
    if (!host) return;
    const rows = records('shaper');
    const last = rows[0];
    const guide = data && data.guide && data.guide.text && data.guide.text.shaper;
    const blocked = whyNot('shaper'),
      cannotRead = whyNot('read');
    const lastBlock = last
      ? `<p class="ccal-meta">${last.source === 'calibrated' ? 'Calibrated' : 'Read from the printer'} ${esc(when(last.seen_at || last.at))}.</p>
         <ul class="ccal-axes">${['x', 'y']
           .filter(l => last.axes && last.axes[l])
           .map(l => axisWords(l, last.axes[l]))
           .join('')}</ul>`
      : '<p class="field-hint">Nothing kept yet. Press Read what it uses now, or run the calibration.</p>';

    host.innerHTML = `<h3 class="ccal-h" id="ccal-shaper-h">Vibration compensation</h3>${lastBlock}
      <div class="ccal-form">
        <label class="ccal-check"><input type="checkbox" id="ccal-clear" ${form.clear ? 'checked' : ''}> The plate is clear</label>
        <div class="ccal-buttons">
          <button type="button" class="btn" data-ccal="shaper-start" ${form.clear && !blocked ? '' : 'disabled'}>Calibrate it</button>
          <button type="button" class="btn small" data-ccal="shaper-read" ${cannotRead ? 'disabled' : ''}>Read what it uses now</button>
        </div>
        ${blocked ? `<p class="field-hint">${esc(blocked)}</p>` : ''}
        <p class="field-hint">The printer homes, picks up its first head (T0) and shakes it hard along X, then Y, listening with its accelerometer. It applies and keeps the result itself. It runs to the end: only Halt stops it.</p>
        ${guide ? `<p class="field-hint">${esc(guide.how_long)} ${esc(guide.where)}</p>` : ''}
      </div>`;
  }

  /* ---------- head offsets ---------- */
  function offsetsTable() {
    const r = reading();
    const since = data && data.offsets_since_kept;
    const delta = new Map(((since && since.heads) || []).map(h => [h.head, h]));
    const rows = ((r && r.heads) || []).filter(h => h.offset);
    if (!rows.length) return '<p class="field-hint">The printer reports no head offsets.</p>';

    return `<table class="ccal-table"><thead><tr><th scope="col">Head</th><th scope="col">X (mm)</th><th scope="col">Y (mm)</th><th scope="col">Z (mm)</th><th scope="col">Since the kept copy</th></tr></thead><tbody>
      ${rows
        .map(h => {
          const d = delta.get(h.head);
          const change = !since
            ? '—'
            : d
              ? d.moved
                ? d.delta.map((x, i) => `${'XYZ'[i]} ${sign(x, 3)}`).join(', ') + ' mm'
                : 'no change'
              : '—';
          return `<tr><th scope="row">${esc(labelOf(h))}</th>${h.offset.map(x => `<td class="ccal-num">${num(x, 3)}</td>`).join('')}<td>${esc(change)}</td></tr>`;
        })
        .join('')}</tbody></table>`;
  }

  function changeWords(e) {
    const c = e.change;
    if (!c) return 'The first copy.';
    if (!c.changed) return 'The same figures as the copy before it.';
    return `Largest move since the copy before: ${esc(c.largest.head)} ${esc(c.largest.axis)} ${sign(c.largest.mm, 3)} mm.`;
  }

  function offsetCopy(e) {
    const ask = askForget === `offsets:${e.id}`;
    const confirm = ask
      ? `<span class="ccal-ask">Forget this copy? <button type="button" class="btn small" data-ccal="forget-yes" data-kind="offsets" data-id="${esc(e.id)}">Yes, forget it</button> <button type="button" class="btn small" data-ccal="forget-no">No</button></span>`
      : `<button type="button" class="btn small" data-ccal="forget" data-kind="offsets" data-id="${esc(e.id)}">Forget</button>`;
    return `<li class="ccal-row"><div class="ccal-row-main"><b>${esc(when(e.at))}</b><span class="ccal-meta">${Object.keys(e.heads).length} heads. ${changeWords(e)}</span></div><div class="ccal-row-actions">${confirm}</div></li>`;
  }

  function drawOffsets() {
    const host = $('ccal-offsets');
    if (!host) return;
    const r = reading();
    const guide = data && data.guide && data.guide.text && data.guide.text.offsets;
    const copies = records('offsets');
    const step =
      r && r.offset_step && r.offset_step !== 'idle'
        ? `<p class="field-hint keep" role="status">The printer's own offset calibration is at: ${esc(r.offset_step)}.</p>`
        : '';
    const can = Boolean(r && r.u1 && (r.heads || []).some(h => h.offset));

    host.innerHTML = `<h3 class="ccal-h" id="ccal-offsets-h">Head offsets <span class="ccal-count">${copies.length} kept</span></h3>${step}${offsetsTable()}
      <div class="ccal-buttons"><button type="button" class="btn small" data-ccal="keep-offsets" ${can ? '' : 'disabled'}>Keep a copy of these</button></div>
      ${copies.length ? `<ul class="ccal-list">${copies.map(offsetCopy).join('')}</ul>` : ''}
      ${
        guide
          ? `<details class="ccal-guide"><summary>When Snapmaker says to run it</summary><ul class="ccal-words">${guide.when.map(w => `<li>${esc(w)}</li>`).join('')}</ul>
        <p>${esc(guide.how_long)} ${esc(guide.where)}</p></details>`
          : ''
      }
      <p class="field-hint">These are the printer's own figures, read back, never changed here. A copy lets you see what moved after a hot end change, a crash or a move.</p>`;
  }

  /* ---------- flow and pressure advance ---------- */
  function drawFlow() {
    const host = $('ccal-flow');
    if (!host) return;
    const r = reading();
    const guide = data && data.guide && data.guide.text && data.guide.text.flow;
    const rows = ((r && r.heads) || [])
      .map(
        h =>
          `<tr><th scope="row">${esc(labelOf(h))}</th><td class="ccal-num">${num(h.pressure_advance, 3)}</td><td class="ccal-num">${num(h.smooth_time, 3)}</td></tr>`
      )
      .join('');

    host.innerHTML = `<h3 class="ccal-h" id="ccal-flow-h">Flow and pressure advance</h3>
      ${
        rows
          ? `<table class="ccal-table"><thead><tr><th scope="col">Head</th><th scope="col">Pressure advance</th><th scope="col">Smooth time (s)</th></tr></thead><tbody>${rows}</tbody></table>`
          : '<p class="field-hint">The printer reports no pressure advance.</p>'
      }
      ${guide ? `<p class="field-hint">${esc(guide.what)} ${esc(guide.how_long)} ${esc(guide.where)}</p>` : ''}
      <div class="ccal-buttons"><button type="button" class="btn small" data-ccal="slicer">Open the Slicer's calibration prints</button></div>
      <p class="field-hint">The Slicer prints a temperature, flow or pressure advance tower and keeps the result in the head's filament numbers.</p>`;
  }

  function drawSource() {
    const host = $('ccal-source');
    if (!host) return;
    const g = data && data.guide;
    const url = g && safeUrl(g.url);
    host.innerHTML =
      (url
        ? `<p class="field-hint">When to run each one: <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(g.name)}</a>.</p>`
        : '') + (data && data.demo ? '<p class="demo-note">Demo values, made up</p>' : '');
  }

  function draw() {
    drawRun();
    drawHeat();
    drawShaper();
    drawOffsets();
    drawFlow();
    drawSource();
    const host = $('ccal-empty');
    if (host) host.hidden = Boolean(data);
  }

  function drawForms() {
    drawHeat();
    drawShaper();
    drawOffsets();
  }

  /* ---------- loading ---------- */
  async function load() {
    const body = await read('/api/printer/calibrate');
    data = live(body) ? body : null;
    if (data && data.job) job = data.job;
    draw();
    keepPolling();
  }

  async function loadJob() {
    const body = await read('/api/printer/calibrate/job');
    job = live(body) ? body.job : null;
    const now = running();
    if (wasRunning && !now && job) finished();
    wasRunning = now;
    drawRun();
    drawForms();
    clearTimeout(poll);
    if (now) poll = setTimeout(loadJob, 2000);
  }

  function finished() {
    if (job.state === 'done') toast(`${jobName(job)}: done and kept`, 'ok');
    else toast(`${jobName(job)} failed: ${job.message || 'no reason given'}`, 'bad', 9000);
    load();
  }

  function keepPolling() {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (visible() && !running()) load();
      else keepPolling();
    }, 20000);
  }

  function visible() {
    const host = $('pp-calibrate');
    return Boolean(host && host.offsetParent !== null && document.visibilityState === 'visible');
  }

  /* ---------- actions ---------- */
  async function started(r) {
    if (!r.ok) return;
    job = r.result.body.job;
    wasRunning = true;
    form.clear = false;
    draw();
    clearTimeout(poll);
    poll = setTimeout(loadJob, 1500);
  }

  async function act(button) {
    const what = button.dataset.ccal,
      id = button.dataset.id,
      kind = button.dataset.kind;
    if (what === 'forget') {
      askForget = `${kind}:${id}`;
      drawForms();
      return;
    }

    if (what === 'forget-no') {
      askForget = null;
      drawForms();
      return;
    }

    if (what === 'forget-yes') {
      askForget = null;
      const r = await runCommand(
        button,
        '/api/printer/calibrate/forget',
        { kind, id },
        { sending: 'Forgetting…', done: 'Record forgotten', failed: 'Could not forget it' }
      );
      if (r.ok) load();
      return;
    }

    if (what === 'slicer') {
      location.hash = '#/slice';
      return;
    }
    if (what === 'keep-offsets') {
      const r = await runCommand(
        button,
        '/api/printer/calibrate/keep-offsets',
        {},
        { sending: 'Keeping…', done: 'Copy kept', failed: 'Could not keep a copy' }
      );
      if (r.ok) load();
      return;
    }

    if (what === 'shaper-read') {
      const r = await runCommand(
        button,
        '/api/printer/control/shaper-read',
        {},
        {
          sending: 'Asking the printer…',
          done: 'Read from the printer',
          failed: 'Could not read it'
        }
      );
      if (r.ok) load();
      return;
    }

    if (what === 'shaper-start') {
      const r = await runCommand(
        button,
        '/api/printer/control/shaper-tune',
        { clear: form.clear },
        {
          sending: 'Starting…',
          done: 'Calibration started',
          failed: 'Could not start the calibration'
        }
      );
      started(r);
      return;
    }

    if (what === 'pid-start') {
      const celsius = toC(parseFloat(form.target));
      if (!Number.isFinite(celsius)) {
        toast('Type the target temperature first', 'warn');
        return;
      }
      const body = { heater: form.heater, target: Math.round(celsius * 10) / 10 };
      const r = await runCommand(button, '/api/printer/control/pid-tune', body, {
        sending: 'Starting…',
        done: 'Tuning started',
        failed: 'Could not start the tuning'
      });

      started(r);
    }
  }

  function onState(s) {
    const prev = state;
    state = s;
    if (!s) return;
    if (!prev || prev.printer_id !== s.printer_id) {
      printerId = s.printer_id;
      data = null;
      job = null;
      wasRunning = false;
      askForget = null;
      form.heater = '';
      form.target = '';
      form.clear = false;
      if (canDrive(s)) {
        load();
        loadJob();
      } else draw();
      return;
    }

    if (busy(s) !== busy(prev) || canDrive(s) !== canDrive(prev)) drawForms();
  }

  function init() {
    const host = $('pp-calibrate-body');
    if (!host) return;
    host.innerHTML =
      '<p class="field-hint" id="ccal-empty" hidden>Nothing to show: the printer has not answered.</p>' +
      '<section class="ccal-block" id="ccal-run" aria-labelledby="ccal-run-h" hidden></section>' +
      '<section class="ccal-block" id="ccal-heat" aria-labelledby="ccal-heat-h"></section>' +
      '<section class="ccal-block" id="ccal-shaper" aria-labelledby="ccal-shaper-h"></section>' +
      '<section class="ccal-block" id="ccal-offsets" aria-labelledby="ccal-offsets-h"></section>' +
      '<section class="ccal-block" id="ccal-flow" aria-labelledby="ccal-flow-h"></section>' +
      '<section class="ccal-block" id="ccal-source"></section>';
    host.addEventListener('click', e => {
      const b = e.target.closest('[data-ccal]');
      if (b && !b.disabled) act(b);
    });
    host.addEventListener('change', e => {
      if (e.target.id === 'ccal-heater') {
        form.heater = e.target.value;
        form.target = '';
        drawHeat();
        $('ccal-heater').focus();
      }

      if (e.target.id === 'ccal-clear') {
        form.clear = e.target.checked;
        drawShaper();
        $('ccal-clear').focus();
      }
    });

    host.addEventListener('input', e => {
      if (e.target.id === 'ccal-target') form.target = e.target.value;
    });
    window.addEventListener('dv-state', e =>
      drawSafely('The calibration notes', () => onState(e.detail))
    );
    window.addEventListener('dv-section', () => {
      if (visible() && !running()) load();
    });
    draw();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return {
    load,
    get job() {
      return job;
    },
    get data() {
      return data;
    },
    get printer() {
      return printerId;
    }
  };
})();

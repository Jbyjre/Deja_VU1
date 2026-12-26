// Printer › Readings: every head's temperature against its target with a
// short trace, filament, nozzle and dock counters; bed, chamber, position,
// layer and timing. From the live state (dv-state). When the printer reports
// no remaining time it is worked out from progress, and says so. Traces are
// kept in memory.

// A head's state as the printer sends it ("docked", "active"), as a word that
// can be translated. Anything else is shown as it came.
'use strict';

function headStatusWord(status) {
  const words = {
    docked: () => I18n.t('docked'),
    active: () => I18n.t('active'),
    parked: () => I18n.t('parked'),
    empty: () => I18n.t('empty')
  };
  return status ? (words[status] ? words[status]() : status) : '—';
}

window.Telemetry = (() => {
  const slot = document.getElementById('telemetry-slot');
  if (!slot) return null;
  const card = document.createElement('section');

  card.className = 'card liquid-glass telemetry';
  card.id = 'telemetry';
  card.setAttribute('aria-labelledby', 'tm-title');
  card.hidden = true;
  card.innerHTML = `<div class="card-head"><div><h2 id="tm-title">Telemetry</h2><p class="card-sub" id="tm-sub">Live readings from the selected printer</p></div>
    <span class="tm-rate" id="tm-rate" aria-hidden="true"></span></div><div id="tm-body"></div>`;
  slot.replaceWith(card);
  const HISTORY = 90;
  const traces = {};
  let last = 0,
    silent = false,
    printer = null,
    samples = 0,
    firstAt = 0;

  const num = (v, d = 1) => (v == null || !isFinite(v) ? '—' : Number(v).toFixed(d));

  // How long the readout has been running: 45 s, 12 min 5 s, 3 h 04 min, 2
  // days 3 h.
  const since = secs => {
    const s = Math.max(0, Math.floor(secs));
    if (s < 60) return `${s} s`;
    if (s < 3600) return `${Math.floor(s / 60)} min ${s % 60} s`;
    if (s < 86400)
      return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, '0')} min`;
    const d = Math.floor(s / 86400);
    return `${d} day${d === 1 ? '' : 's'} ${Math.floor((s % 86400) / 3600)} h`;
  };

  const dur = h => {
    if (h == null || !isFinite(h)) return '—';
    const m = Math.round(h * 60);
    return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`;
  };

  function trace(key, value) {
    const t = traces[key] || (traces[key] = []);
    if (value != null && isFinite(value)) t.push(value);
    if (t.length > HISTORY) t.shift();
    return t;
  }

  function spark(values, target) {
    if (values.length < 2)
      return '<svg class="tm-spark" viewBox="0 0 90 22" aria-hidden="true"></svg>';
    const lo = Math.min(...values, target || Infinity) - 2,
      hi = Math.max(...values, target || 0) + 2,
      span = hi - lo || 1;
    const x = i => (i / (HISTORY - 1)) * 90,
      y = v => 21 - ((v - lo) / span) * 20;
    const off = HISTORY - values.length;
    const d = values
      .map((v, i) => `${i ? 'L' : 'M'}${x(i + off).toFixed(1)} ${y(v).toFixed(1)}`)
      .join('');
    const t = target ? `<path class="tm-target" d="M0 ${y(target).toFixed(1)}H90"/>` : '';

    return `<svg class="tm-spark" viewBox="0 0 90 22" aria-hidden="true">${t}<path class="tm-line" d="${d}"/></svg>`;
  }

  function bar(actual, target, max) {
    const a = Math.max(0, Math.min(1, (actual || 0) / max)),
      t = target ? Math.max(0, Math.min(1, target / max)) : null;
    return `<span class="tm-bar" aria-hidden="true"><i style="width:${(a * 100).toFixed(1)}%"></i>${t != null ? `<b style="left:${(t * 100).toFixed(1)}%"></b>` : ''}</span>`;
  }

  function render(st) {
    if (st.printer_id !== printer) {
      printer = st.printer_id;
      Object.keys(traces).forEach(k => delete traces[k]);
      samples = 0;
      firstAt = Date.now();
    }

    const heads = st.toolheads || {};

    // while the printer is silent its last figures repeat: no new readings
    if (!st.link_lost) {
      samples++;
      Object.entries(heads).forEach(([th, h]) => trace(th, h.temperature));
      trace('bed', st.bed_temperature);
      trace('chamber', st.chamber_temperature);
    }
    const now = Date.now();
    // the panel redraws once a second; traces keep every reading
    if (now - last < 1000 && silent === !!st.link_lost) return;
    last = now;
    silent = !!st.link_lost;
    card.hidden = false;
    const p = st.progress || 0,
      printing = st.state === 'printing' || st.state === 'paused';
    const reported = st.remaining_hours ?? (st.eta && st.eta.remaining_hours) ?? null;
    const est =
      reported ??
      (printing && p > 0.02 && st.print_duration_hours
        ? (st.print_duration_hours * (1 - p)) / p
        : null);
    const eta = est != null ? new Date(now + est * 3600000) : null;
    const pos = st.toolhead_position || [];
    const layer = st.layer || {};

    const name = st.printer_name || 'Printer';
    $('tm-sub').textContent = st.link_lost
      ? I18n.t('{name} isn’t answering. These are its last readings.', { name })
      : `${name} · ${st.state_message || st.state}`;
    $('tm-rate').textContent =
      `${samples.toLocaleString()} readings · ${since((now - firstAt) / 1000)}`;
    const kv = [
      ['State', st.link_lost ? 'No answer' : esc(st.state || '—')],
      ['File', esc(st.current_file || '—')],
      ['Layer', layer.total ? `${layer.current} / ${layer.total}` : '—'],
      ['Z', pos[2] != null ? `${num(pos[2], 2)} mm` : '—'],
      ['Progress', printing ? `${num(p * 100, 1)} %` : '—'],
      ['Elapsed', printing ? dur(st.print_duration_hours) : '—'],
      [
        reported == null && est != null ? 'Remaining (est.)' : 'Remaining',
        printing ? dur(est) : '—'
      ],
      ['Done at', eta ? eta.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'],
      ['Active head', esc(st.active_toolhead || '—')],
      ['Position X / Y', pos.length ? `${num(pos[0], 1)} / ${num(pos[1], 1)}` : '—']
    ];

    // Overrides, fan, limits, homing, the bed mesh and the idle timer. A
    // figure the printer doesn't report is left out.
    const t = st.tuning || {},
      pct = v => (v == null ? null : `${Math.round(v * 100)} %`);
    const activePA =
      st.active_toolhead && heads[st.active_toolhead]
        ? heads[st.active_toolhead].pressure_advance
        : null;

    [
      ['Speed', pct(t.speed_factor)],
      ['Flow', pct(t.extrude_factor)],
      [
        'Part fan',
        t.part_fan == null
          ? null
          : `${Math.round(t.part_fan * 100)} %${t.part_fan_rpm ? ` · ${Math.round(t.part_fan_rpm)} rpm` : ''}`
      ],
      [
        'Pressure advance',
        activePA == null ? null : `${num(activePA, 3)} (${esc(st.active_toolhead)})`
      ],
      [
        'Max speed / accel',
        t.max_velocity == null
          ? null
          : `${num(t.max_velocity, 0)} mm/s · ${num(t.max_accel, 0)} mm/s²`
      ],
      [
        'Homed',
        st.homed_axes == null ? null : st.homed_axes ? st.homed_axes.toUpperCase() : 'not homed'
      ],
      ['Bed mesh', t.bed_mesh ? esc(t.mesh_profile || 'none loaded') : null],
      ['Printer says', t.idle_state ? esc(t.idle_state) : null],
      ...(t.sensors || []).map(x => [
        esc(x.name),
        x.temperature == null ? null : `${num(x.temperature)} °C`
      ]),
      ...(t.fans || []).map(f => [
        esc(f.name),
        f.speed == null ? null : `${Math.round(f.speed * 100)} %`
      ])
    ].forEach(([k, v]) => {
      if (v != null) kv.push([k, v]);
    });

    const rows = Object.entries(heads)
      .map(
        ([th, h]) => `<tr class="${th === st.active_toolhead ? 'is-active' : ''}">
        <th scope="row"><span class="tm-th">${esc(th)}</span></th>
        <td><span class="tm-status is-${esc(h.status || 'unknown')}">${esc(headStatusWord(h.status))}</span></td>
        <td class="tm-temp"><b>${num(h.temperature)}</b><small>/ ${h.target_temperature ? num(h.target_temperature, 0) : 'off'} °C</small>${bar(h.temperature, h.target_temperature, 320)}</td>
        <td>${spark(traces[th] || [], h.target_temperature)}</td>
        <td><span class="tm-fil"><i style="background:${esc(h.filament_color_hex || 'transparent')}"></i>${esc(h.filament_loaded === false ? 'empty' : spoolWords(h.filament_color_name, h.filament_material))}</span></td>
        <td class="tm-num">${h.nozzle_diameter != null ? num(h.nozzle_diameter, 1) + ' mm' : '—'}</td>
        <td class="tm-num">${h.swaps ?? '—'}<small> · ${h.swap_retries ?? 0} retry · ${h.swap_errors ?? 0} err</small></td></tr>`
      )
      .join('');
    const env = [
      ['Bed', st.bed_temperature, st.bed_target, 'bed', 120],
      ['Chamber', st.chamber_temperature, null, 'chamber', 70]
    ]
      .map(
        ([label, a, t, key, max]) => `
      <div class="tm-env"><span>${label}</span><b>${num(a)}</b><small>${t ? `/ ${num(t, 0)} °C` : '°C'}</small>${bar(a, t, max)}${spark(traces[key] || [], t)}</div>`
      )
      .join('');

    paint(
      $('tm-body'),
      `<dl class="tm-kv">${kv.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
      <div class="tm-envs">${env}</div>
      <div class="tm-scroll" tabindex="0" role="region" aria-label="Readings by head"><table class="tm-table"><thead><tr><th scope="col">Head</th><th scope="col">Dock</th><th scope="col">Nozzle °C</th><th scope="col">Last ${HISTORY} readings</th><th scope="col">Filament</th><th scope="col">Nozzle</th><th scope="col">Swaps</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${reported == null && est != null ? '<p class="tm-note">Remaining time is estimated from progress and time spent so far; the printer did not report one.</p>' : ''}`
    );
  }

  window.addEventListener('dv-state', e => {
    if (e.detail) render(e.detail);
  });
  window.addEventListener('dv-refresh', () => {
    if (!demoOn && !lastPrinterState) card.hidden = true;
  });

  return { render };
})();

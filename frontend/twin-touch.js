/* twin-touch.js: touch a part of the twin and a small glass card opens beside it with the part's live readings and the one to four actions that make sense.
 *
 * Two halves. The first is pure and runs in Node (tests/test_twin_touch.py): view() says what a card shows and which controls it holds, and
 * plan() says what a control sends. Every control is judged from the printer's own state: a dropped link, an error, or a print in progress
 * switches the controls that cannot work off and says why in words. The server checks every command again and its refusal is shown as refused
 * (runCommand does that); this file never tries to be the check.
 * The second half draws the card, keeps its readings live and keeps it beside the part as the picture turns.
 *
 * Parts: head:T0..T3, spool:T0..T3, bed, chamber (the chamber light and the fans) and obj:NAME (an object on the plate).
 */
const TwinTouch = (() => {
  const NB = ' ';
  const num = v => (typeof v === 'number' && isFinite(v) ? v : null);
  const unitOf = ctx => (ctx && ctx.unit === 'F' ? 'F' : 'C');
  const toUnit = (c, u) => (u === 'F' ? (c * 9) / 5 + 32 : c);
  const toCelsius = (v, u) => (u === 'F' ? ((v - 32) * 5) / 9 : v);
  const deg = (v, u) => (num(v) === null ? '—' : `${Math.round(toUnit(v, u))}°${u}`);
  const pct = v => (num(v) === null ? '—' : `${Math.round(v * 100)}%`);
  const headNames = st => Object.keys((st && st.toolheads) || {});
  const running = st => !!st && (st.state === 'printing' || st.state === 'paused');
  const tune = st => (st && st.tuning) || {};

  const ledOf = st => {
    const l = tune(st).leds || [];
    return l.find(x => /cavity|chamber/i.test(x.id || '')) || l[0] || null;
  };

  const cavityFanOf = st =>
    (tune(st).fans || []).find(f => /cavity|chamber/i.test(f.id || '')) || null;
  const lightLevel = led =>
    led && Array.isArray(led.color) ? Math.max(0, ...led.color.map(v => +v || 0)) : null;

  /* Why nothing can be sent at all, or ''. */
  function blocked(st) {
    if (!st) return 'No printer is connected';
    if (st.link_lost) return 'The printer is not answering';
    if (st.state === 'error')
      return 'The printer reports an error: restart it before sending commands';
    return '';
  }

  const waitsForPrint = what => `${what} waits until the print ends`;

  // An object's name as a person would write it (Klipper upper-cases names and adds _ID_n_COPY_n).
  function objectName(name) {
    const plain = String(name || '')
      .replace(/_ID_(\d+)_COPY_(\d+)$/i, '')
      .replace(/\.(STL|3MF|STEP|OBJ)$/i, '')
      .replace(/_/g, ' ')
      .toLowerCase()
      .trim();
    const copy = String(name || '').match(/_ID_(\d+)_COPY_\d+$/i);
    return `${plain ? plain[0].toUpperCase() + plain.slice(1) : name}${copy ? ` #${+copy[1] + 1}` : ''}`;
  }

  const btn = (id, label, extra = {}) => ({
    kind: 'button',
    id,
    label,
    disabled: false,
    why: '',
    ...extra
  });

  const heatControl = (id, label, target, max, u, hold, off) => ({
    kind: 'number',
    id,
    label,
    unit: `°${u}`,
    value: target > 0 ? Math.round(toUnit(target, u)) : null,
    min: Math.round(toUnit(0, u)),
    max: Math.round(toUnit(max, u)),
    step: 5,
    button: 'Set',
    off: { id: id + '-off', label: 'Off', disabled: !!hold || !(target > 0) },
    disabled: !!hold,
    why: hold || '',
    celsiusMax: max,
    off_unused: !!off
  });

  const partFanControl = (st, hold) => {
    const v = num(tune(st).part_fan);
    return {
      kind: 'range',
      id: 'partfan',
      label: 'Part fan',
      value: v === null ? null : Math.round(v * 100),
      disabled: !!hold || v === null,
      why: hold || (v === null ? 'This printer does not report a part fan' : '')
    };
  };

  /* The printer's own unload button, found by its name in the list the printer gives (GET /api/printer/macros). No U1 unload macro name
     could be confirmed, so none is assumed: a macro whose name says UNLOAD (not a hidden `_` one) is used, UNLOAD_FILAMENT first, and a
     setting that names the head (EXTRUDER, TOOL, T, HEAD, INDEX) gets the head's number. None listed: the card points at the printer's buttons. */
  const HEAD_PARAM = /^(EXTRUDER|TOOL|TOOLHEAD|T|HEAD|INDEX)$/;

  function unloadMacro(macros) {
    const rows = (Array.isArray(macros) ? macros : []).filter(
      m => m && typeof m.name === 'string' && !m.name.startsWith('_') && /UNLOAD/i.test(m.name)
    );
    const rank = n =>
      /^UNLOAD_FILAMENT$/i.test(n) ? 0 : /FILAMENT/i.test(n) ? 1 : /^UNLOAD$/i.test(n) ? 2 : 3;

    rows.sort(
      (a, b) => rank(a.name) - rank(b.name) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0)
    );
    const m = rows[0];
    if (!m) return null;
    const params = (Array.isArray(m.params) ? m.params : []).map(x =>
      String(x && typeof x === 'object' ? x.name : x).toUpperCase()
    );

    return { name: m.name, headParam: params.find(x => HEAD_PARAM.test(x)) || null };
  }

  function headView(name, st, ctx) {
    const d = (st.toolheads || {})[name];
    if (!d) return null;
    const u = unitOf(ctx),
      hold = blocked(st),
      run = running(st);
    const on = name === st.active_toolhead,
      fault = d.status === 'error';
    const target = num(d.target_temperature) || 0;
    const filament =
      d.filament_loaded === false
        ? 'None loaded'
        : [d.filament_color_name || 'Unknown', d.filament_material].filter(Boolean).join(' ');
    const swaps =
      d.swaps == null
        ? null
        : `${d.swaps.toLocaleString ? d.swaps.toLocaleString() : d.swaps}${d.swap_retries != null ? ` · ${d.swap_retries} retried` : ''}${d.swap_errors != null ? ` · ${d.swap_errors} failed` : ''}`;
    const needs = ((ctx && ctx.job && ctx.job.required_filament) || []).filter(
      r => r.toolhead === name
    );
    const job = !st.current_file
      ? null
      : needs.length
        ? needs
            .map(r => `${r.expected_color_name || 'a colour'} ${r.expected_material || ''}`.trim())
            .join(', ')
        : ctx && ctx.job
          ? 'Not used by this print'
          : null;
    const facts = [
      ['Temperature', `${deg(d.temperature, u)}${target ? ` → ${deg(target, u)}` : ''}`],
      ['Filament', filament],
      ['Nozzle', d.nozzle_diameter ? `${d.nozzle_diameter} mm` : 'not reported']
    ];
    if (swaps) facts.push(['Swaps', swaps]);
    if (job) facts.push(['This print', job]);
    const controls = [heatControl('heat', 'Heat to', target, 300, u, hold)];

    controls.push(
      btn('load', 'Load filament', {
        disabled: !!hold || run,
        why: hold || (run ? waitsForPrint('Loading filament') : ''),
        ask: `Feed filament into ${name}? The printer heats that head and pulls filament from its feeder.`
      })
    );
    const unload = unloadMacro(ctx && ctx.macros);

    if (unload)
      controls.push(
        btn('unload', 'Unload filament', {
          disabled: !!hold || run || d.filament_loaded === false,
          why:
            hold ||
            (run
              ? waitsForPrint('Unloading filament')
              : d.filament_loaded === false
                ? `${name} reports no filament loaded`
                : ''),
          note: `Runs ${unload.name}, the printer's own button`,
          ask: `Unload ${name}? This runs ${unload.name}, the printer's own button.`
        })
      );

    if (on) {
      // Push or pull filament through the head on the carriage, from the stage itself (the Extrude sheet's own route and limits).
      const hot =
        d.can_extrude === true || (d.can_extrude == null && (num(d.temperature) || 0) >= 170);
      const why =
        hold ||
        (st.state === 'printing'
          ? 'Pause the print to extrude'
          : !hot
            ? `Heat ${name} first: Klipper will not extrude below its minimum temperature`
            : '');

      controls.push({
        kind: 'number',
        id: 'extrude',
        label: 'Filament',
        unit: 'mm',
        value: 10,
        min: 1,
        max: 100,
        step: 1,
        button: 'Push',
        off: { id: 'extrude-off', label: 'Pull back', disabled: !!why },
        disabled: !!why,
        why
      });

      controls.push(partFanControl(st, hold));
    } else
      controls.push(
        btn('pickup', `Pick up ${name}`, {
          disabled: !!hold || run || fault,
          why:
            hold ||
            (run ? waitsForPrint('Changing heads') : fault ? `${name} reports a fault` : ''),
          ask: `Change to ${name}? The printer parks the current head and picks up ${name}.`
        })
      );

    return {
      id: `head:${name}`,
      kind: 'head',
      title: name,
      sub: fault ? 'Fault at its dock' : on ? 'On the carriage' : 'Parked in its dock',
      swatch: d.filament_color_hex || '',
      facts,
      controls,
      links: [
        { label: 'Its spool', go: `spool:${name}` },
        { label: 'All temperatures', go: 'temps' },
        unload
          ? { label: "The printer's own buttons", go: 'macros' }
          : { label: "Unload: the printer's own buttons", go: 'macros' }
      ]
    };
  }

  /* What the colour checker sees on a head, in one line, beside what the printer reports. Advice: neither side is known to be right. */
  function checkerWords(s) {
    const looks =
        (typeof ColourLook !== 'undefined'
          ? ColourLook.name(s.detected_hex, s.detected_name)
          : '') || s.detected_hex,
      hex = s.detected_hex;

    // One whole sentence for each answer, so a language can order the words its own way.
    return (
      {
        match: `Looks ${looks} (${hex}), the same colour as the printer reports`,
        close: `Looks ${looks} (${hex}), close to what the printer reports, but not the same`,
        mismatch: `Looks ${looks} (${hex}), not what the printer reports: look at the spool`
      }[s.versus_printer] || `Looks ${looks} (${hex})`
    );
  }

  function spoolView(name, st, ctx) {
    const d = (st.toolheads || {})[name];
    if (!d) return null;
    const hold = blocked(st),
      run = running(st),
      i = headNames(st).indexOf(name);
    const sensor = (tune(st).runout || []).find(r => r.id === `e${i}_filament`) || null;
    const detected =
      sensor && typeof sensor.detected === 'boolean'
        ? sensor.detected
        : typeof d.filament_loaded === 'boolean'
          ? d.filament_loaded
          : null;
    const needs = ((ctx && ctx.job && ctx.job.required_filament) || []).filter(
      r => r.toolhead === name
    );
    const facts = [
      ['Colour', d.filament_loaded === false ? 'None loaded' : d.filament_color_name || 'Unknown'],
      ['Material', d.filament_material || 'not reported'],
      ['In the feeder', detected === null ? 'not reported' : detected ? 'Yes' : 'No'],
      [
        'Runout check',
        sensor && typeof sensor.enabled === 'boolean'
          ? sensor.enabled
            ? 'On'
            : 'Off'
          : 'not reported'
      ]
    ];

    if (st.current_file && ctx && ctx.job)
      facts.push([
        'This print',
        needs.length
          ? needs
              .map(r =>
                `${r.expected_color_name || 'a colour'} ${r.expected_material || ''}`.trim()
              )
              .join(', ')
          : 'Not used by this print'
      ]);

    const seen =
      ctx &&
      ctx.colour &&
      (ctx.colour.sensors || []).find(
        s => s.toolhead === name && s.status === 'reading' && s.detected_hex
      );

    if (seen) facts.push(['Colour checker', checkerWords(seen)]);
    else {
      // A checker on this head with no colour now still says what is going on, in words, never a blank.
      const quiet = ctx && ctx.colour && (ctx.colour.sensors || []).find(s => s.toolhead === name);
      if (quiet && typeof ColourLook !== 'undefined')
        facts.push(['Colour checker', ColourLook.state(quiet).title]);
    }

    const controls = [
      btn('load', 'Load filament', {
        disabled: !!hold || run,
        why: hold || (run ? waitsForPrint('Loading filament') : ''),
        ask: `Feed filament into ${name}? The printer heats that head and pulls filament from its feeder.`
      })
    ];

    controls.push({
      kind: 'switch',
      id: 'runout',
      label: 'Stop when it runs out',
      on: !!(sensor && sensor.enabled),
      disabled: !!hold || !sensor,
      why: hold || (!sensor ? 'This printer does not list a runout sensor for it' : '')
    });

    return {
      id: `spool:${name}`,
      kind: 'spool',
      title: `Spool ${name}`,
      sub: i >= 0 ? `Spool ${i + 1} of ${headNames(st).length}` : '',
      swatch: d.filament_color_hex || '',
      facts,
      controls,
      links: [{ label: 'Its head', go: `head:${name}` }]
    };
  }

  function bedView(st, ctx) {
    if (num(st.bed_temperature) === null && num(st.bed_target) === null) return null;
    const u = unitOf(ctx),
      hold = blocked(st),
      target = num(st.bed_target) || 0;
    const facts = [
      ['Temperature', `${deg(st.bed_temperature, u)}${target ? ` → ${deg(target, u)}` : ''}`]
    ];

    if (num(st.chamber_temperature) !== null)
      facts.push(['Chamber', deg(st.chamber_temperature, u)]);
    const p = st.toolhead_position;

    if (
      Array.isArray(p) &&
      num(p[2]) !== null &&
      typeof st.homed_axes === 'string' &&
      st.homed_axes.includes('z')
    )
      facts.push(['Below the nozzle', `${p[2].toFixed(2)}${NB}mm`]);

    return {
      id: 'bed',
      kind: 'bed',
      title: 'Bed',
      sub: 'Build plate',
      swatch: '',
      facts,
      controls: [heatControl('bedheat', 'Heat to', target, 120, u, hold)],
      links: [{ label: 'All temperatures', go: 'temps' }]
    };
  }

  function chamberView(st, ctx) {
    const u = unitOf(ctx),
      hold = blocked(st),
      led = ledOf(st),
      fan = cavityFanOf(st),
      level = lightLevel(led);
    const facts = [];

    if (num(st.chamber_temperature) !== null)
      facts.push(['Chamber', deg(st.chamber_temperature, u)]);
    if (level !== null) facts.push(['Light', level > 0.02 ? pct(level) : 'Off']);
    if (fan && num(fan.speed) !== null) facts.push(['Chamber fan', pct(fan.speed)]);
    if (num(tune(st).part_fan) !== null) facts.push(['Part fan', pct(tune(st).part_fan)]);
    if (!facts.length) return null;
    const controls = [];

    if (led)
      controls.push({
        kind: 'switch',
        id: 'light',
        label: 'Chamber light',
        on: level > 0.02,
        disabled: !!hold,
        why: hold || ''
      });

    if (fan)
      controls.push({
        kind: 'range',
        id: 'chamberfan',
        label: 'Chamber fan',
        value: num(fan.speed) === null ? null : Math.round(fan.speed * 100),
        disabled: !!hold || num(fan.speed) === null,
        why: hold || ''
      });

    if (num(tune(st).part_fan) !== null) controls.push(partFanControl(st, hold));

    return {
      id: 'chamber',
      kind: 'chamber',
      title: 'Chamber',
      sub: 'Light and fans',
      swatch: '',
      facts,
      controls,
      links: [{ label: 'All fans and lights', go: 'outputs' }]
    };
  }

  function objectView(name, st) {
    const plate = st.objects && Array.isArray(st.objects.list) ? st.objects : null;
    const o = plate && plate.list.find(v => v.name === name);
    if (!o) return null;
    const skipped = (plate.excluded || []).includes(name);
    const xs = (o.polygon || []).map(p => p[0]),
      ys = (o.polygon || []).map(p => p[1]);
    const size = xs.length
      ? `${(Math.max(...xs) - Math.min(...xs)).toFixed(1)} × ${(Math.max(...ys) - Math.min(...ys)).toFixed(1)}${NB}mm`
      : '—';
    const hold = blocked(st),
      run = running(st);

    return {
      id: `obj:${name}`,
      kind: 'object',
      title: objectName(name),
      sub: skipped ? 'Skipped' : name === plate.current ? 'Printing now' : 'Waiting',
      swatch: '',
      facts: [['Footprint', size]],
      controls: skipped
        ? []
        : [
            btn('skip', 'Skip it', {
              disabled: !!hold || !run,
              why: hold || (!run ? 'Skipping works while the print runs' : ''),
              ask: `Skip ${objectName(name)} for the rest of this print? The other objects carry on.`
            })
          ],
      links: []
    };
  }

  /* What the card for one part shows. null when the printer does not have that part. */
  function view(id, st, ctx) {
    if (!st || typeof id !== 'string') return null;
    if (id.startsWith('head:')) return headView(id.slice(5), st, ctx);
    if (id.startsWith('spool:')) return spoolView(id.slice(6), st, ctx);
    if (id.startsWith('obj:')) return objectView(id.slice(4), st);
    if (id === 'bed') return bedView(st, ctx);
    if (id === 'chamber' || id === 'light') return chamberView(st, ctx);
    return null;
  }

  /* What a control sends: { path, body, labels } for runCommand, { error } for a value that cannot be sent, or null for an unknown control. */
  function plan(id, cid, value, st, ctx) {
    const u = unitOf(ctx),
      P = '/api/printer/control/';

    const heat = (toolhead, raw, max, label, bed) => {
      const c = raw === 'off' ? 0 : toCelsius(parseFloat(raw), u);
      if (!isFinite(c)) return { error: 'Type a target temperature first' };
      if (c < 0 || c > max)
        return { error: `${label} can be set from ${deg(0, u)} to ${deg(max, u)}` };
      const target = Math.round(c * 10) / 10;
      const read = s =>
        bed ? num(s.bed_target) : num(((s.toolheads || {})[toolhead] || {}).target_temperature);

      return {
        path: bed ? `${P}bed-temperature` : `${P}temperature`,
        body: bed ? { target } : { toolhead, target },
        labels: {
          sending: 'Setting…',
          done: target === 0 ? `${label} heater off` : `${label} target set to ${deg(target, u)}`,
          failed: `Setting ${label} failed`,
          expect: s => {
            const v = read(s);
            return v !== null && Math.abs(v - target) < 0.051;
          }
        }
      };
    };

    if (id.startsWith('head:')) {
      const name = id.slice(5);
      if (cid === 'heat') return heat(name, value, 300, name, false);
      if (cid === 'heat-off') return heat(name, 'off', 300, name, false);
      if (cid === 'load')
        return {
          path: `${P}feed`,
          body: { toolhead: name },
          labels: { sending: 'Feeding…', done: `${name} fed`, failed: 'Feeding refused' }
        };

      if (cid === 'extrude' || cid === 'extrude-off') {
        const mm = parseFloat(value);
        if (!isFinite(mm) || mm < 1 || mm > 100)
          return { error: 'Type a length from 1 to 100 mm first' };
        const length = (Math.round(mm * 10) / 10) * (cid === 'extrude' ? 1 : -1);

        return {
          path: `${P}extrude`,
          body: { length, speed: 5 },
          labels: {
            sending: length > 0 ? 'Pushing…' : 'Pulling back…',
            done:
              length > 0 ? `${name}: ${length} mm pushed` : `${name}: ${-length} mm pulled back`,
            failed: 'Refused'
          }
        };
      }

      if (cid === 'unload') {
        const m = unloadMacro(ctx && ctx.macros),
          i = headNames(st).indexOf(name);
        if (!m) return { error: 'This printer lists no unload button' };
        const params = m.headParam && i >= 0 ? { [m.headParam]: String(i) } : {};

        return {
          path: `${P}macro`,
          body: { name: m.name, params },
          labels: {
            sending: 'Unloading…',
            done: `${m.name} sent for ${name}`,
            failed: 'Unloading refused'
          }
        };
      }

      if (cid === 'pickup')
        return {
          path: `${P}tool`,
          body: { toolhead: name },
          labels: {
            sending: 'Changing…',
            done: `${name} picked up`,
            failed: 'Head change refused',
            expect: s => s.active_toolhead === name
          }
        };

      if (cid === 'partfan') return fan(value);
    }

    if (id.startsWith('spool:')) {
      const name = id.slice(6),
        i = headNames(st).indexOf(name),
        sensor = (tune(st).runout || []).find(r => r.id === `e${i}_filament`);
      if (cid === 'load')
        return {
          path: `${P}feed`,
          body: { toolhead: name },
          labels: { sending: 'Feeding…', done: `${name} fed`, failed: 'Feeding refused' }
        };

      if (cid === 'runout' && sensor)
        return {
          path: `${P}runout`,
          body: { name: sensor.id, enabled: !!value },
          labels: {
            sending: '',
            done: `${name} runout check ${value ? 'on' : 'off'}`,
            failed: 'Refused'
          }
        };
    }

    if (id === 'bed') {
      if (cid === 'bedheat') return heat('', value, 120, 'Bed', true);
      if (cid === 'bedheat-off') return heat('', 'off', 120, 'Bed', true);
    }
    if (id === 'chamber' || id === 'light') {
      const led = ledOf(st),
        cf = cavityFanOf(st);
      if (cid === 'light' && led) {
        const v = value ? 1 : 0;
        return {
          path: `${P}led`,
          body: { name: led.id, red: v, green: v, blue: v, white: v },
          labels: { sending: '', done: `Chamber light ${v ? 'on' : 'off'}`, failed: 'Refused' }
        };
      }

      if (cid === 'chamberfan' && cf)
        return {
          path: `${P}fan-generic`,
          body: { name: cf.id, percent: clampPct(value) },
          labels: { sending: '', done: `Chamber fan set to ${clampPct(value)}%`, failed: 'Refused' }
        };

      if (cid === 'partfan') return fan(value);
    }

    if (id.startsWith('obj:') && cid === 'skip')
      return {
        path: `${P}exclude`,
        body: { name: id.slice(4) },
        labels: {
          sending: 'Skipping…',
          done: `${objectName(id.slice(4))} skipped`,
          failed: 'Skip refused'
        }
      };

    return null;

    function fan(v) {
      const p = clampPct(v);
      return {
        path: `${P}fan`,
        body: { percent: p },
        labels: { sending: '', done: `Part fan set to ${p}%`, failed: 'Refused' }
      };
    }
  }

  const clampPct = v => Math.max(0, Math.min(100, Math.round(+v || 0)));

  /* ---- the card ---- */
  let card = null,
    pin = null,
    shownId = '',
    shownCtx = null,
    opener = null,
    shownAt = 0,
    sigFacts = '',
    sigControls = '',
    size = [268, 220],
    put = [NaN, NaN],
    placedKey = '',
    lookedAt = 0;
  const busy = new Set();

  const esc2 = s =>
    typeof esc === 'function'
      ? esc(String(s))
      : String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

  const announce = open => {
    try {
      document.dispatchEvent(new CustomEvent('dv-twin-touch', { detail: { open } }));
    } catch (e) {
      /* no events here */
    }
  };

  function factsHTML(v) {
    return v.facts
      .map(([k, val]) => `<div><dt>${esc2(k)}</dt><dd>${esc2(val)}</dd></div>`)
      .join('');
  }

  function controlsHTML(v) {
    return v.controls
      .map(c => {
        const dis = c.disabled ? ' disabled' : '',
          tip =
            c.disabled && c.why
              ? ` title="${esc2(c.why)}"`
              : c.note
                ? ` title="${esc2(c.note)}"`
                : '';
        if (c.kind === 'number') {
          return (
            `<div class="tt-row tt-heat"><label for="tt-${c.id}">${esc2(c.label)}</label><span class="tt-field"><input type="number" inputmode="decimal" id="tt-${c.id}" data-c="${c.id}" min="${c.min}" max="${c.max}" step="${c.step}"${c.value !== null ? ` value="${c.value}"` : ''} placeholder="${esc2(c.unit)}"${dis}${tip}><b class="tt-unit" aria-hidden="true">${esc2(c.unit)}</b></span>` +
            `<button type="button" class="btn small" data-set="${c.id}"${dis}${tip}>${esc2(c.button)}</button><button type="button" class="btn small" data-act="${esc2(c.off.id)}"${c.off.disabled ? ' disabled' : ''}>${esc2(c.off.label)}</button></div>`
          );
        }

        if (c.kind === 'range') {
          return `<div class="tt-row tt-range"><label for="tt-${c.id}">${esc2(c.label)}</label><input type="range" id="tt-${c.id}" data-c="${c.id}" min="0" max="100" step="5" value="${c.value === null ? 0 : c.value}"${dis}${tip}><output for="tt-${c.id}">${c.value === null ? '—' : `${c.value}%`}</output></div>`;
        }
        if (c.kind === 'switch') {
          return `<div class="tt-row tt-switch"><span id="tt-l-${c.id}">${esc2(c.label)}</span><button type="button" role="switch" class="tt-sw" aria-checked="${c.on}" aria-labelledby="tt-l-${c.id}" data-c="${c.id}"${dis}${tip}><i></i></button></div>`;
        }

        return `<div class="tt-row"><button type="button" class="btn small" data-act="${esc2(c.id)}"${dis}${tip}>${esc2(c.label)}</button></div>`;
      })
      .join('');
  }

  const whyOf = v => {
    const c = v.controls.find(x => x.disabled && x.why);
    return c ? c.why : '';
  };

  function build() {
    card = document.createElement('div');
    card.className = 'tt-card';
    card.setAttribute('role', 'group');
    card.hidden = true;
    card.innerHTML =
      '<header class="tt-head"><i class="tt-swatch" hidden></i><b class="tt-title"></b><span class="tt-sub"></span><button type="button" class="tt-x" data-close aria-label="Close">×</button></header>' +
      '<dl class="tt-facts"></dl><div class="tt-controls"></div><p class="tt-why" role="status"></p><div class="tt-links"></div>';
    pin = document.createElement('i');
    pin.className = 'tt-pin';
    pin.hidden = true;
    card.addEventListener('click', onClick);
    card.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        dismiss();
      }
    });

    card.addEventListener('change', onChange);
    card.addEventListener('input', e => {
      const o = e.target.closest('input[type=range]');
      if (o && o.nextElementSibling) o.nextElementSibling.textContent = `${o.value}%`;
    });

    // A press on the card is for the card: it never turns the picture, and the Printer screen does not take it for a press on the twin.
    card.addEventListener('pointerdown', e => e.stopPropagation());
    card.addEventListener('wheel', e => e.stopPropagation(), { passive: true });
  }

  async function send(button, p, key) {
    if (!p) return;
    if (p.error) {
      if (typeof toast === 'function') toast(p.error, 'warn');
      return;
    }
    if (typeof runCommand !== 'function' || busy.has(key)) return;
    busy.add(key);
    try {
      await runCommand(button, p.path, p.body, p.labels);
    } finally {
      busy.delete(key);
    }

    update();
  }

  const ask = text => (typeof confirm === 'function' ? confirm(text) : true);

  function onClick(e) {
    const t = e.target;
    if (t.closest('[data-close]')) {
      dismiss();
      return;
    }
    const go = t.closest('[data-go]');

    if (go) {
      const to = go.dataset.go;
      if (to === 'temps' || to === 'outputs' || to === 'macros') {
        if (shownCtx && shownCtx.open) shownCtx.open(to, go);
        return;
      }
      if (shownCtx && shownCtx.pick) shownCtx.pick(to, { keyboard: e.detail === 0 });
      return;
    }

    const st = shownCtx && shownCtx.state(),
      v = st && view(shownId, st, shownCtx);
    if (!v) return;
    const set = t.closest('[data-set]');

    if (set) {
      const input = card.querySelector(`input[data-c="${set.dataset.set}"]`);
      send(
        set,
        plan(shownId, set.dataset.set, input ? input.value : '', st, shownCtx),
        set.dataset.set
      );
      return;
    }

    const act = t.closest('[data-act]');

    if (act && !act.disabled) {
      const c = v.controls.find(x => x.id === act.dataset.act);
      if (c && c.ask && !ask(c.ask)) return;
      // A second button beside a number field (Off, Pull back) reads the same field; a plain button reads nothing.
      const field = card.querySelector(`input[data-c="${act.dataset.act.replace(/-off$/, '')}"]`);

      send(
        act,
        plan(
          shownId,
          act.dataset.act,
          field && /-off$/.test(act.dataset.act) ? field.value : '',
          st,
          shownCtx
        ),
        act.dataset.act
      );

      return;
    }

    const sw = t.closest('button[role=switch]');

    if (sw && !sw.disabled)
      send(
        null,
        plan(shownId, sw.dataset.c, sw.getAttribute('aria-checked') !== 'true', st, shownCtx),
        sw.dataset.c
      );
  }

  function onChange(e) {
    const r = e.target.closest('input[type=range]');
    if (r && shownCtx)
      send(null, plan(shownId, r.dataset.c, r.value, shownCtx.state(), shownCtx), r.dataset.c);
    const n = e.target.closest('input[type=number]');
    if (n) n.dataset.touched = '1';
  }

  /* Draws what is live. Facts and states are rewritten only when their words change, and the controls only when their kind or state changes,
     so typing a target or dragging a slider is never wiped by the next reading. */
  function paint(v, fresh) {
    card.setAttribute('aria-label', `${v.title}${v.sub ? `: ${v.sub}` : ''}`);
    card.dataset.kind = v.kind;
    card.querySelector('.tt-title').textContent = v.title;
    card.querySelector('.tt-sub').textContent = v.sub || '';
    const sw = card.querySelector('.tt-swatch');

    if (v.swatch) {
      sw.hidden = false;
      sw.style.background = v.swatch;
    } else sw.hidden = true;
    let changed = fresh;
    const facts = factsHTML(v);

    if (facts !== sigFacts) {
      sigFacts = facts;
      card.querySelector('.tt-facts').innerHTML = facts;
      changed = true;
    }

    // The shape of the controls: what is there and whether it works. Values travel separately (below).
    const shape = JSON.stringify(
      v.controls.map(c => [
        c.kind,
        c.id,
        c.label,
        c.disabled,
        c.why,
        c.on === undefined ? null : c.on,
        c.off ? c.off.disabled : null
      ])
    );
    const box = card.querySelector('.tt-controls');

    if (shape !== sigControls || fresh) {
      // A control that starts or stops working redraws them all: what is being typed goes back in, with the keyboard where it was.
      const inUse = fresh
        ? []
        : [...box.querySelectorAll('input[data-c]')]
            .filter(i => i.dataset.touched || i === document.activeElement)
            .map(i => [i.dataset.c, i.value, i.dataset.touched, i === document.activeElement]);
      sigControls = shape;
      box.innerHTML = controlsHTML(v);
      changed = true;
      inUse.forEach(([id, value, touched, focused]) => {
        const el = box.querySelector(`input[data-c="${id}"]`);
        if (!el || el.disabled) return;
        el.value = value;
        if (touched) el.dataset.touched = touched;
        if (focused) el.focus({ preventScroll: true });
      });
    } else {
      // The same controls with newer readings: set a value only where the person is not using that control.
      v.controls.forEach(c => {
        const el = box.querySelector(`[data-c="${c.id}"]`);
        if (!el || document.activeElement === el) return;
        if (c.kind === 'range' && c.value !== null) {
          el.value = c.value;
          if (el.nextElementSibling) el.nextElementSibling.textContent = `${c.value}%`;
        }
        if (c.kind === 'number' && !el.dataset.touched) el.value = c.value === null ? '' : c.value;
      });
    }

    const why = whyOf(v),
      w = card.querySelector('.tt-why');

    if (w.textContent !== why) {
      w.textContent = why;
      changed = true;
    }
    const links = v.links
      .map(
        l =>
          `<button type="button" class="tt-link" data-go="${esc2(l.go)}">${esc2(l.label)}</button>`
      )
      .join('');
    const L = card.querySelector('.tt-links');

    if (L.dataset.sig !== links) {
      L.dataset.sig = links;
      L.innerHTML = links;
      changed = true;
    }

    if (changed && !card.hidden) size = [card.offsetWidth || size[0], card.offsetHeight || size[1]];
  }

  /* Beside the part, where nothing else floats over it: to its right, then its left, then higher or lower, then above or below (the Printer screen lays
     tiles, the camera and the toolbar over the picture, and a card half under one could not be pressed). A spot is free when the points across it hit the
     picture itself and, if it can be had, no other reading's tag lies under it. Narrow pictures (a phone) get the card as a sheet along the foot. */
  /* A spot is free when the points across it land on the picture itself (a message toast comes and goes by itself, so it never decides
     where the card sits). With `tags` (the rectangles of the other readings) it must also lie clear of every one of them: something
     the person may want to press next. */
  function free(host, x, y, w, h, tags) {
    const r = host.getBoundingClientRect();
    const L = r.left + x,
      T = r.top + y;

    if (tags && tags.some(q => q.right > L && q.left < L + w && q.bottom > T && q.top < T + h))
      return false;

    return [
      [0.06, 0.06],
      [0.5, 0.06],
      [0.94, 0.06],
      [0.06, 0.5],
      [0.5, 0.5],
      [0.94, 0.5],
      [0.06, 0.94],
      [0.5, 0.94],
      [0.94, 0.94]
    ].every(([fx, fy]) => {
      const el = document.elementFromPoint(L + w * fx, T + h * fy);
      return !el || host.contains(el) || !!el.closest('.orb-bubble-wrap');
    });
  }

  function place() {
    if (!card || card.hidden || !shownCtx || !shownCtx.model) return;
    const host = shownCtx.model.el,
      W = host.clientWidth,
      H = host.clientHeight;
    if (!W || !H) return;
    const narrow = W < 560;
    if (card.classList.contains('tt-sheet') !== narrow) card.classList.toggle('tt-sheet', narrow);
    const a = shownCtx.model.anchorOf ? shownCtx.model.anchorOf(shownId) : null;

    if (pin) {
      if (a) {
        pin.hidden = false;
        pin.style.left = `${a[0].toFixed(0)}px`;
        pin.style.top = `${a[1].toFixed(0)}px`;
      } else pin.hidden = true;
    }

    if (narrow) {
      if (!isNaN(put[0])) {
        card.style.left = card.style.top = '';
        put = [NaN, NaN];
      }
      return;
    }

    const [cw, ch] = size,
      gap = 22;

    const keep = (x, y) => [
      Math.round(Math.max(8, Math.min(W - cw - 8, x))),
      Math.round(Math.max(8, Math.min(H - ch - 8, y)))
    ];

    const key = `${a ? a.map(Math.round) : ''}|${cw}|${ch}|${W}|${H}`;

    const tagsNow = () =>
      [...host.querySelectorAll('.t3-tag')]
        .filter(t => t.dataset.id !== shownId)
        .map(t => t.getBoundingClientRect());

    let settled = false;

    if (key === placedKey) {
      // The part has not moved, but the other heads do: when one's tag slides under the card and nobody is using the card, look for a clear
      // place again (now and then, not on every frame). With none to be had the card stays where it is.
      const now = performance.now();
      if (
        now - lookedAt < 600 ||
        card.matches(':hover') ||
        (card.contains(document.activeElement) && document.activeElement.matches('input'))
      )
        return;

      lookedAt = now;
      if (free(host, put[0], put[1], cw, ch, tagsNow())) return;
      settled = true;
    }

    placedKey = key;
    const spots = a
      ? [
          [a[0] + gap, a[1] - ch / 3],
          [a[0] - gap - cw, a[1] - ch / 3],
          [a[0] + gap, a[1] - ch * 0.85],
          [a[0] - gap - cw, a[1] - ch * 0.85],
          [a[0] + gap, a[1] - 24],
          [a[0] - gap - cw, a[1] - 24],
          [a[0] - cw / 2, a[1] - gap - ch],
          [a[0] - cw / 2, a[1] + gap]
        ]
      : [[(W - cw) / 2, (H - ch) / 2]];
    const fit = spots.map(p => keep(p[0], p[1]));
    const tags = tagsNow();
    let at = fit.find(p => free(host, p[0], p[1], cw, ch, tags));

    if (!at && a) {
      // None of the usual places is clear: look over the whole picture, nearest the part first.
      const scan = [];
      for (let yy = 8; yy <= H - ch - 8; yy += 40)
        for (let xx = 8; xx <= W - cw - 8; xx += 40)
          scan.push([xx, yy, Math.hypot(xx + cw / 2 - a[0], yy + ch / 2 - a[1])]);
      scan.sort((m, n) => m[2] - n[2]);
      at = scan.find(p => free(host, p[0], p[1], cw, ch, tags));
      if (!at && !settled) {
        // No place is clear of every tag: take the one that hides the fewest.
        const r = host.getBoundingClientRect();

        const hides = p =>
          tags.filter(
            q =>
              q.right > r.left + p[0] &&
              q.left < r.left + p[0] + cw &&
              q.bottom > r.top + p[1] &&
              q.top < r.top + p[1] + ch
          ).length;

        at = [...fit, ...scan]
          .map((p, i) => [hides(p), i, p])
          .sort((m, n) => m[0] - n[0] || m[1] - n[1])
          .map(m => m[2])
          .find(p => free(host, p[0], p[1], cw, ch));
      }
    }

    if (!at && settled) return;
    const [x, y] = at || fit.find(p => free(host, p[0], p[1], cw, ch)) || fit[0];

    if (x !== put[0] || y !== put[1]) {
      put = [x, y];
      card.style.left = `${x}px`;
      card.style.top = `${y}px`;
    }
  }

  /* Opens the card for a part. ctx: { model (the Twin3D), state() (the printer's state), job (what the print needs), unit, open(sheet, from), pick(id, how) }. */
  function show(id, ctx, how = {}) {
    if (!id || !ctx || !ctx.model || !ctx.model.el) {
      hide();
      return false;
    }
    const v = view(id, ctx.state(), ctx);

    if (!v) {
      hide();
      return false;
    }
    if (!card) build();
    const host = ctx.model.el;

    if (card.parentNode !== host) {
      host.appendChild(card);
      host.appendChild(pin);
    }
    const wasOpen = !card.hidden,
      same = wasOpen && id === shownId;

    shownId = id;
    shownCtx = ctx;
    shownAt = performance.now();
    if (!same) {
      sigFacts = sigControls = '';
      put = [NaN, NaN];
      placedKey = '';
      opener = how.keyboard ? document.activeElement : null;
    }

    card.hidden = false;
    paint(v, !same);
    if (typeof ctx.model.onDraw === 'function') ctx.model.onDraw(place);
    place();
    if (!wasOpen) announce(true);
    if (how.keyboard) {
      const first = card.querySelector('button:not([disabled]), input:not([disabled])');
      if (first) first.focus({ preventScroll: true });
    }

    return true;
  }

  /* Away without touching the selection (the Printer screen already cleared it, or the part has gone). */
  function hide() {
    if (!card || card.hidden) {
      shownId = '';
      return;
    }
    card.hidden = true;
    if (pin) pin.hidden = true;
    shownId = '';
    if (shownCtx && shownCtx.model && typeof shownCtx.model.onDraw === 'function')
      shownCtx.model.onDraw(null);
    announce(false);
  }

  /* The person closes it (the cross, Escape): focus goes back to what opened it, and the part stops being picked. */
  function dismiss() {
    const ctx = shownCtx,
      op = opener,
      id = shownId;
    hide();
    opener = null;
    if (op && document.contains(op)) {
      try {
        op.focus({ preventScroll: true });
      } catch (e) {
        /* gone */
      }
    } else if (ctx && ctx.model && ctx.model.el) {
      const tag = ctx.model.el.querySelector(`.t3-tag[data-id="${String(id).replace(/"/g, '')}"]`);
      if (tag) tag.focus({ preventScroll: true });
    }

    if (ctx && ctx.pick) ctx.pick(null, {});
  }

  /* A new reading from the printer: the card's facts follow it, and a part that has gone (a head, an object) takes the card with it. */
  function update() {
    if (!card || card.hidden || !shownCtx) return;
    const v = view(shownId, shownCtx.state(), shownCtx);
    if (!v) {
      const ctx = shownCtx;
      hide();
      if (ctx.pick) ctx.pick(null, {});
      return;
    }

    paint(v, false);
    place();
  }

  const isOpen = () => !!card && !card.hidden;

  /* True for a moment after a card opened: the Printer screen uses it so the same press does not also open a sheet. */
  const justShown = () => isOpen() && performance.now() - shownAt < 450;

  return {
    view,
    plan,
    objectName,
    show,
    hide,
    dismiss,
    update,
    place,
    isOpen,
    justShown,
    current: () => (isOpen() ? shownId : '')
  };
})();
if (typeof window !== 'undefined') window.TwinTouch = TwinTouch;

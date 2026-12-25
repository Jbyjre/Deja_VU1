// The online demo's simulation. Loaded after app.js and shares its global
// names.
// A layer of changes over the recorded state, one per printer: a print started
// here, a pause, a cancel, a skipped object, new heater targets. Nothing
// leaves the browser.
function tourAnswer(key) {
  const hit = tour.rec.get[key];
  return hit === undefined ? null : tour.rec.bodies[hit];
}

function tourLog(pid, text) {
  const list = tour.sim.console[pid] || (tour.sim.console[pid] = []);
  const t = new Date();
  list.push({ time: t.toTimeString().slice(0, 8), detail: text, kind: 'online demo' });
  if (list.length > 60) list.shift();
}

function tourConsole(pid) {
  const rec = tourAnswer(
    tourKey('/api/printer/control/console', new URLSearchParams({ printer: pid }))
  );
  const base = rec && Array.isArray(rec.body.log) ? rec.body.log : [];
  return base.concat(tour.sim.console[pid] || []);
}

function tourState(pid) {
  const st = tourPlain(pid);

  // The practice printers hold plain PLA, as a U1 shows it before anyone names
  // the material.
  Object.values((st && st.toolheads) || {}).forEach(h => {
    if (h.filament_loaded !== false && !h.filament_material) h.filament_material = 'PLA';
  });
  // what the visitor set on the "You run it" bar (demo-controls.js)
  return window.DemoDeck && st ? DemoDeck.state(pid, st) : st;
}

function tourPlain(pid) {
  const base = tourFrame().frame.state[pid];
  const sim = tour.sim.printers[pid];
  if (!base) return base;
  if (!sim) return tourSteady(base);
  const now = Date.now();
  const st = JSON.parse(JSON.stringify(sim.frozen || base));

  if (sim.targets) {
    Object.entries(sim.targets).forEach(([th, target]) => {
      const head = st.toolheads && st.toolheads[th];
      if (!head) return;
      const from = sim.tempFrom[th] ?? head.temperature,
        secs = (now - sim.tempAt) / 1000;
      head.target_temperature = target;
      head.temperature = Math.round((target + (from - target) * Math.exp(-secs / 9)) * 10) / 10;
    });
  }

  if (sim.mode === 'printing' && sim.file) {
    const elapsedH =
      ((now - sim.startedAt) / 3600000) * (sim.speed || TOUR_SPEED) + (sim.doneBefore || 0);
    const progress = Math.min(1, elapsedH / sim.totalHours);

    Object.assign(st, {
      state: progress >= 1 ? 'complete' : 'printing',
      current_file: sim.file,
      progress,
      print_duration_hours: Math.round(elapsedH * 1000) / 1000,
      state_message:
        progress >= 1
          ? `Finished ${sim.file}`
          : `Printing layer ${Math.max(1, Math.ceil(progress * sim.layers))} of ${sim.layers}`,
      layer: { current: Math.max(1, Math.ceil(progress * sim.layers)), total: sim.layers },
      active_toolhead: sim.tool || 'T0'
    });

    st.objects = {
      list: sim.objects || [],
      excluded: sim.excluded || [],
      current: (sim.objects || []).find(o => !(sim.excluded || []).includes(o.name))?.name || null
    };
    steadyHeads(st, sim.targets);
    st.bed_target = 60;
    st.bed_temperature =
      Math.round(
        Math.min(60, 24 + ((now - sim.startedAt) / 6000) * 36 + (sim.doneBefore ? 36 : 0)) * 10
      ) / 10;
    if (sim.bedTarget != null) st.bed_target = sim.bedTarget;
    if (progress >= 1 && !sim.finishedLogged) {
      sim.finishedLogged = true;
      tourLog(pid, `// Print finished: ${sim.file} (online demo)`);
    }
  } else if (sim.mode === 'paused') {
    Object.assign(st, { state: 'paused', state_message: 'Paused from the online demo' });
    if (sim.excluded && st.objects) st.objects.excluded = sim.excluded.slice();
  } else if (sim.mode === 'ready') {
    Object.assign(st, {
      state: 'ready',
      state_message: sim.message || 'Ready',
      current_file: null,
      progress: 0,
      active_toolhead: null,
      layer: { current: 0, total: 0 },
      print_duration_hours: 0
    });

    delete st.objects;
    if (sim.parked) st.toolhead_position = sim.parked.slice();
    Object.entries(st.toolheads || {}).forEach(([name, h]) => {
      if (h.status === 'active') h.status = 'docked';
      if (!sim.targets || !(name in sim.targets)) h.target_temperature = 0;
    });
  } else if (sim.mode === 'error') {
    // Halt: like the real server's M112, the printer is shut down with its
    // heaters off until its firmware restarts.
    Object.assign(st, {
      state: 'error',
      state_message:
        sim.message || 'Emergency stop: Klipper is shut down. Restart the firmware to go on',
      current_file: null,
      progress: 0,
      active_toolhead: null,
      layer: { current: 0, total: 0 },
      print_duration_hours: 0,
      bed_target: 0
    });

    delete st.objects;
    Object.values(st.toolheads || {}).forEach(h => {
      h.target_temperature = 0;
      if (h.status === 'active') h.status = 'docked';
    });
  } else if (sim.excluded && st.objects) {
    st.objects.excluded = [...new Set([...(st.objects.excluded || []), ...sim.excluded])];
  }

  if (sim.mode === 'printing' || sim.mode === 'ready' || sim.mode === 'error') {
    delete st.problem;
    delete st.problems;
  }
  tourTuning(st, sim.tuning);

  return st;
}

// A recorded frame can catch a head still warming after a tool change. In the
// demo the printing head is at its temperature and the others wait at standby,
// unless the visitor set one.
function steadyHeads(st, chosen) {
  Object.entries(st.toolheads || {}).forEach(([name, h]) => {
    const theirs = Boolean(chosen && name in chosen);
    if (name === st.active_toolhead) {
      h.status = 'active';
      if (theirs) return;
      h.target_temperature = h.target_temperature > 200 ? h.target_temperature : 220;
      if (h.target_temperature - h.temperature > 8) h.temperature = h.target_temperature - 1.6;
    } else {
      if (h.status === 'active') h.status = 'docked';
      if (!theirs && h.target_temperature > 200) h.target_temperature = 150;
    }
  });
}

// one copy for each recorded frame, so a screen that compares objects sees no
// change
const steadied = new WeakMap();

function tourSteady(base) {
  if (base.state !== 'printing') return base;
  if (!steadied.has(base)) {
    const st = JSON.parse(JSON.stringify(base));
    steadyHeads(st, null);
    steadied.set(base, st);
  }

  return steadied.get(base);
}

function tourTuning(st, tune) {
  if (!tune || !st.tuning) return;
  (st.tuning.leds || []).forEach(l => {
    if (l.id in tune.led && Array.isArray(l.color))
      l.color = [l.color[0], l.color[1], l.color[2], tune.led[l.id]];
  });
  (st.tuning.fans || []).forEach(f => {
    if (f.id in tune.fan) f.speed = tune.fan[f.id];
  });
  if (typeof tune.part === 'number') st.tuning.part_fan = tune.part;
  (st.tuning.runout || []).forEach(r => {
    if (r.id in tune.runout) r.enabled = tune.runout[r.id];
  });
}

function tourFleetCard(card) {
  if (!tour.sim.printers[card.id]) return card;
  const st = tourState(card.id),
    out = window.DemoDeck ? DemoDeck.card(card) : { ...card };

  Object.assign(out, {
    state: st.state,
    state_message: st.state_message,
    current_file: st.current_file,
    progress: st.progress,
    active_toolhead: st.active_toolhead
  });

  if (st.state === 'printing' && tour.sim.printers[card.id].totalHours) {
    out.remaining_hours = Math.max(0, tour.sim.printers[card.id].totalHours * (1 - st.progress));
  } else if (st.state !== 'printing') out.remaining_hours = null;

  return out;
}

// What a practice printer's camera shows in the demo: the layers of the file
// on its plate, drawn as a camera would see them (demo-camera.js). Every place
// that shows it says "Demo picture, not a photo".
async function tourCameraFrame(pid) {
  if (!window.DemoCamera) return tourCameraSketch(pid);
  const st = tourState(pid) || {},
    key =
      st.current_file &&
      tour.rec.get[
        tourKey('/api/print/preview', new URLSearchParams({ printer: pid, file: st.current_file }))
      ];
  const preview = key === undefined || !st.current_file ? null : (await tourBody(key)).body;
  return DemoCamera.frame(pid, st, preview);
}

/* The plainer drawing shown until demo-camera.js has loaded. */
function tourCameraSketch(pid) {
  const st = tourState(pid) || {},
    layer = st.layer || {};
  const now = +layer.current || 0,
    total = Math.max(1, +layer.total || 1),
    frac = Math.min(1, now / total);
  const partW = 100,
    partH = 8 + 150 * frac,
    x0 = 200 - partW / 2;
  const head = (st.toolheads || {})[st.active_toolhead] || {};
  const colour = /^#[0-9a-f]{6}$/i.test(head.filament_color_hex || '')
    ? head.filament_color_hex
    : '#f26a1b';
  const headX = 200 + (((st.toolhead_position || [135])[0] || 135) - 135) * 2.2,
    headY = 262 - partH - 34;

  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">' +
    '<stop offset="0" stop-color="#1b2230"/><stop offset="1" stop-color="#0c1018"/></linearGradient></defs>' +
    '<rect width="400" height="300" fill="url(#bg)"/><rect x="40" y="262" width="320" height="10" rx="2" fill="#3a4454"/>' +
    `<rect x="${x0}" y="${(262 - partH).toFixed(1)}" width="${partW}" height="${partH.toFixed(1)}" rx="3" fill="${colour}" stroke="#aab4c8" stroke-width="1.5"/>` +
    `<rect x="20" y="${(headY - 18).toFixed(1)}" width="360" height="6" rx="3" fill="#56627a"/>` +
    `<rect x="${(headX - 16).toFixed(1)}" y="${(headY - 26).toFixed(1)}" width="32" height="30" rx="5" fill="#d9dee8"/>` +
    // A line down from the top edge, as the server draws it: the page's own
    // labels sit along the top corners.
    '<text x="14" y="46" font-family="monospace" font-size="13" fill="#ffb37a">SIMULATED FRAME</text>' +
    `<text x="386" y="46" font-family="monospace" font-size="13" fill="#9aa6bb" text-anchor="end">layer ${now}/${total}</text></svg>`
  );
}

function tourSimFor(pid) {
  return tour.sim.printers[pid] || (tour.sim.printers[pid] = { tempFrom: {}, tempAt: Date.now() });
}

function tourDone(pid, extra = {}) {
  return tourReply({
    ok: true,
    online_demo: true,
    ...extra,
    confirmed_state: tourState(pid),
    server_ms: 0,
    connected: true,
    demo: true
  });
}

async function tourControl(action, pid, body) {
  const live = tourState(pid),
    sim = tourSimFor(pid);
  if (action === 'pause') {
    if (live.state !== 'printing')
      return tourReply({ error: `Nothing to pause: the printer is ${live.state}` }, 409);
    sim.frozen = JSON.parse(JSON.stringify(live));
    if (sim.mode === 'printing') sim.doneBefore = live.print_duration_hours;
    sim.mode = 'paused';
    tourLog(pid, 'PAUSE');
    tourLog(pid, '// Print paused (online demo)');
    return tourDone(pid);
  }

  if (action === 'resume') {
    if (live.state !== 'paused')
      return tourReply({ error: `Nothing to resume: the printer is ${live.state}` }, 409);
    sim.frozen = null;
    if (sim.file) {
      sim.mode = 'printing';
      sim.startedAt = Date.now();
    } else sim.mode = 'recorded';
    if (!sim.file && tourFrame().frame.state[pid].state === 'paused') {
      // A print that was paused in the recording: carry on from where it stopped.
      sim.file = live.current_file;
      sim.totalHours = Math.max(
        0.2,
        (live.print_duration_hours || 1) / Math.max(0.05, live.progress || 0.5)
      );
      sim.doneBefore = live.print_duration_hours || 0;
      sim.layers = (live.layer && live.layer.total) || 100;
      sim.startedAt = Date.now();
      sim.objects = live.objects ? live.objects.list : [];
      sim.mode = 'printing';
    }

    tourLog(pid, 'RESUME');
    tourLog(pid, '// Print resumed (online demo)');

    return tourDone(pid);
  }

  if (action === 'cancel') {
    if (!['printing', 'paused'].includes(live.state))
      return tourReply({ error: `Nothing to cancel: the printer is ${live.state}` }, 409);

    // Cancel parks the head just above where it was, as the printer does, so
    // it doesn't carry on along the recorded print.
    const at = live.toolhead_position || [135, 135, 0];

    Object.assign(sim, {
      mode: 'ready',
      frozen: null,
      file: null,
      message: 'Print cancelled from the online demo',
      parked: [at[0], at[1], Math.min(270, (at[2] || 0) + 10)]
    });

    tourLog(pid, 'CANCEL_PRINT');
    tourLog(pid, '// Print cancelled (online demo)');

    return tourDone(pid);
  }

  if (action === 'restart') {
    if (live.state !== 'error')
      return tourReply(
        { error: "The printer isn't reporting an error, so there is nothing to restart for" },
        400
      );

    Object.assign(sim, {
      mode: 'ready',
      frozen: null,
      file: null,
      message: 'Firmware restarted (online demo)'
    });

    tourLog(pid, 'FIRMWARE_RESTART');
    tourLog(pid, '// Firmware restarted (online demo)');

    return tourDone(pid);
  }

  if (action === 'estop') {
    Object.assign(sim, {
      mode: 'error',
      frozen: null,
      file: null,
      targets: {},
      bedTarget: 0,
      message: 'Emergency stop: Klipper is shut down. Restart the firmware to go on (online demo)'
    });

    tourLog(pid, 'M112');
    tourLog(
      pid,
      '// Halt (online demo): the simulated printer is shut down until its firmware restarts'
    );

    return tourDone(pid);
  }

  if (action === 'exclude') {
    const name = String(body.name || '');
    const objs = (live.objects && live.objects.list) || [];
    if (!objs.some(o => o.name === name))
      return tourReply({ error: `No object called ${name} on this plate` }, 400);
    sim.excluded = [...new Set([...(sim.excluded || []), name])];
    if (sim.frozen && sim.frozen.objects) sim.frozen.objects.excluded = sim.excluded.slice();
    tourLog(pid, `EXCLUDE_OBJECT NAME=${name}`);
    return tourDone(pid);
  }

  if (action === 'temperature') {
    const th = String(body.toolhead || ''),
      target = Number(body.target);
    if (!(target >= 0 && target <= (th === 'bed' ? 110 : 300)))
      return tourReply({ error: 'Target must be between 0 and 300 °C (bed 110 °C)' }, 400);
    if (th === 'bed') {
      sim.bedTarget = target;
      tourLog(pid, `M140 S${target}`);
      return tourDone(pid);
    }

    if (!live.toolheads || !live.toolheads[th])
      return tourReply({ error: `No toolhead ${th}` }, 400);
    sim.targets = { ...(sim.targets || {}) };
    Object.keys(sim.targets).forEach(k => {
      sim.tempFrom[k] = live.toolheads[k].temperature;
    });
    sim.tempFrom[th] = live.toolheads[th].temperature;
    sim.tempAt = Date.now();
    sim.targets[th] = target;
    tourLog(pid, `SET_HEATER_TEMPERATURE HEATER=${th} TARGET=${target}`);

    return tourDone(pid);
  }

  const HANDS_ON = {
    jog: b => `G91 · G1 ${b.axis}${b.distance} · G90`,
    move: b =>
      `G90 · G1 ${['x', 'y', 'z']
        .filter(k => b[k] != null)
        .map(k => k.toUpperCase() + b[k])
        .join(' ')}`,
    'z-nudge': b => `SET_GCODE_OFFSET Z_ADJUST=${b.delta} MOVE=1`,
    extrude: b => `M83 · G1 E${b.length}`,
    speed: b => `M220 S${b.percent}`,
    flow: b => `M221 S${b.percent}`,
    fan: b => `M106 S${Math.round((b.percent || 0) * 2.55)}`,
    'pressure-advance': b => `SET_PRESSURE_ADVANCE ADVANCE=${b.value}`,
    limits: b => `SET_VELOCITY_LIMIT VELOCITY=${b.velocity} ACCEL=${b.accel}`,
    'motors-off': () => 'M84',
    'bed-mesh': () => 'BED_MESH_CALIBRATE',
    tool: b => String(b.toolhead || ''),
    macro: b =>
      [String(b.name || ''), ...Object.entries(b.params || {}).map(([k, v]) => `${k}=${v}`)].join(
        ' '
      ),
    'fan-generic': b => `SET_FAN_SPEED FAN=${b.name} SPEED=${((b.percent || 0) / 100).toFixed(2)}`,
    led: b => `SET_LED LED=${b.name} WHITE=${Number(b.white || 0).toFixed(2)}`,
    runout: b => `SET_FILAMENT_SENSOR SENSOR=${b.name} ENABLE=${b.enabled ? 1 : 0}`,
    'mesh-profile': b =>
      b.action === 'load' ? `BED_MESH_PROFILE LOAD=${b.profile}` : 'BED_MESH_CLEAR',
    feed: b => `AUTO_FEEDING EXTRUDER=${String(b.toolhead || 'T0').slice(1)}`,
    'bed-temperature': b => `SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=${b.target}`
  };

  if (HANDS_ON[action]) {
    // Lights, fans and sensors a visitor sets show in the state, and so in the
    // 3D twin.
    const tune = sim.tuning || (sim.tuning = { led: {}, fan: {}, runout: {} });
    const name = String((body || {}).name || '');
    if (action === 'led') tune.led[name] = Math.max(0, Math.min(1, Number(body.white) || 0));
    if (action === 'fan-generic')
      tune.fan[name] = Math.max(0, Math.min(1, (Number(body.percent) || 0) / 100));
    if (action === 'fan') tune.part = Math.max(0, Math.min(1, (Number(body.percent) || 0) / 100));
    if (action === 'runout') tune.runout[name] = !!body.enabled;
    const moves = [
      'jog',
      'move',
      'motors-off',
      'bed-mesh',
      'tool',
      'mesh-profile',
      'feed',
      'macro'
    ];

    if (moves.includes(action) && ['printing', 'paused'].includes(live.state))
      return tourReply(
        {
          error: 'Not while a print is running or paused: it would move the head through the print'
        },
        400
      );

    tourLog(pid, HANDS_ON[action](body || {}));
    tourLog(pid, 'ok (online demo: nothing was sent to a printer)');

    return tourDone(pid);
  }

  if (action === 'home') {
    if (['printing', 'paused'].includes(live.state))
      return tourReply(
        {
          error: 'Not while a print is running or paused: it would drive the head through the print'
        },
        400
      );

    tourLog(pid, `G28 ${(body.axes || ['X', 'Y', 'Z']).join(' ')}`);
    tourLog(pid, '// Homed (online demo)');
    return tourDone(pid);
  }

  if (action === 'gcode') {
    const cmd = String(body.command || '')
      .trim()
      .slice(0, 200);
    if (!cmd) return tourReply({ error: 'Type a command first' }, 400);
    tourLog(pid, cmd);
    tourLog(pid, 'ok (online demo: nothing was sent to a printer)');
    return tourDone(pid);
  }

  if (action === 'start') {
    const name = String(body.filename || '');
    if (!['ready', 'complete', 'cancelled', 'standby'].includes(live.state))
      return tourReply(
        {
          error: `The printer is busy (${live.state}${live.current_file ? ` ${live.current_file}` : ''})`
        },
        409
      );

    const now = window.DemoSlicer && DemoSlicer.confirm(pid, name);
    const gate = now
      ? { body: now }
      : tourAnswer(
          tourKey('/api/print/confirm', new URLSearchParams({ file: name, printer: pid }))
        );
    const anyway = gate && gate.body && gate.body.can_override !== false && body.override === true;

    if (gate && gate.body && gate.body.verdict === 'blocked' && !anyway)
      return tourReply(
        { error: 'Confirm Print blocked this file: ' + (gate.body.blocking || []).join('; ') },
        409
      );

    if (!body.confirmed) return tourReply({ error: 'Review Confirm Print first' }, 409);
    const an = await tourAnswerFull(
      tourKey('/api/files/analysis', new URLSearchParams({ name, printer: pid }))
    );
    const a = (an && an.body) || {};

    Object.assign(sim, {
      mode: 'printing',
      frozen: null,
      file: name,
      startedAt: Date.now(),
      doneBefore: 0,
      finishedLogged: false,
      totalHours: Math.max(0.05, a.estimated_hours || 0.5),
      layers: a.layers || 100,
      excluded: [],
      tool: (a.tools_used && a.tools_used[0]) || 'T0',
      objects: (a.objects || []).map(o => ({ name: o.name, center: o.center, polygon: o.polygon }))
    });

    tourLog(pid, `SDCARD_PRINT_FILE FILENAME="${name}"`);
    tourLog(pid, `// Print started (online demo, ${TOUR_SPEED}× speed)`);

    return tourDone(pid);
  }

  if (action === 'filament') {
    // A head's material and colour (the Printer screen's filament editor and
    // the Slicer's Set on the printer), as the server checks them.
    const th = String((body || {}).toolhead || ''),
      head = live.toolheads && live.toolheads[th];
    const hex = String((body || {}).color_hex || '').toLowerCase(),
      material = String((body || {}).material || '').toUpperCase();

    if (!head)
      return tourReply(
        { error: 'Choose a physical toolhead, T0 to T3. Feeder slots are not extra toolheads' },
        400
      );

    if (!/^#[0-9a-f]{6}$/.test(hex))
      return tourReply({ error: 'Choose a colour in #RRGGBB format' }, 400);
    if (['printing', 'paused', 'error'].includes(live.state))
      return tourReply(
        { error: 'Filament settings can only change while the printer is idle' },
        400
      );

    if (head.filament_loaded === false)
      return tourReply({ error: `Load filament into ${th} before changing its identity` }, 400);
    Object.assign(head, {
      filament_color_hex: hex,
      filament_color_name: hex,
      filament_material: material
    });
    tourLog(
      pid,
      `SET_PRINT_FILAMENT_CONFIG CONFIG_EXTRUDER=${th.slice(1)} FILAMENT_COLOR_RGBA=${hex.slice(1).toUpperCase()}FF VENDOR=Snapmaker FILAMENT_TYPE=${material} FILAMENT_SUBTYPE=Basic`
    );
    tourLog(pid, 'ok (online demo: nothing was sent to a printer)');

    return tourReply({ toolhead: th, color_hex: hex, material, verified: true });
  }

  return null;
}

// The fleet bar (Printers): Pause, Resume, Home, Preheat and Cancel on every
// ticked printer, with the same simulated commands and answers as on its
// Printer page.
async function tourBroadcast(body) {
  const action = String(body.action || ''),
    ids = Array.isArray(body.printers) ? body.printers.map(String) : [];
  const params = body.params || {};

  if (!['preheat', 'pause', 'resume', 'cancel', 'home'].includes(action))
    return tourReply({ error: `Unknown action: ${action}` }, 400);
  if (!ids.length) return tourReply({ error: 'No printers to send it to' }, 400);
  const started = performance.now(),
    results = [];

  for (const pid of ids) {
    const name = (tourState(pid) || {}).printer_name || pid;
    let calls = [[action, action === 'home' ? { axes: ['X', 'Y', 'Z'] } : {}]];

    if (action === 'preheat') {
      const heads = Object.keys((tourState(pid) || {}).toolheads || {});
      const want =
        params.toolheads === 'all'
          ? heads
          : Array.isArray(params.toolheads)
            ? params.toolheads
            : ['T0'];
      calls = want
        .map(th => ['temperature', { toolhead: th, target: Number(params.nozzle) }])
        .concat([['temperature', { toolhead: 'bed', target: Number(params.bed) }]]);
    }

    const row = { id: pid, name, ok: true, kind: 'done' };

    for (const [a, b] of calls) {
      const res = await tourControl(a, pid, b);
      const out = res
        ? await res
            .clone()
            .json()
            .catch(() => ({}))
        : {};
      if (!res || res.status >= 400) {
        Object.assign(row, { ok: false, kind: 'refused', error: out.error || TOUR_REFUSED });
        break;
      }
    }

    if (row.ok) {
      row.confirmed_state = tourState(pid);
      if (action === 'preheat') {
        const st = row.confirmed_state,
          shown = calls
            .filter(c => c[1].toolhead !== 'bed')
            .map(c => `${c[1].toolhead} ${Number(c[1].target).toFixed(0)}°C`);
        row.detail =
          'Targets now ' +
          shown.concat([`bed ${Number(st.bed_target || params.bed || 0).toFixed(0)}°C`]).join(', ');
      }
    }

    results.push(row);
  }

  const ok = results.filter(r => r.ok),
    failed = results.filter(r => !r.ok),
    word = action[0].toUpperCase() + action.slice(1);
  const headline = !failed.length
    ? `${word}: all ${ok.length} printer(s) confirmed`
    : !ok.length
      ? `${word}: none of the ${failed.length} printer(s) did it`
      : `${word}: ${ok.length} of ${results.length} confirmed; failed on ${failed.map(r => r.name).join(', ')}`;

  return tourReply({
    action,
    results,
    ok_count: ok.length,
    failed_count: failed.length,
    all_ok: !failed.length,
    headline,
    ms: Math.round((performance.now() - started) * 10) / 10,
    online_demo: true
  });
}

function tourConvert(body) {
  const name = String(body.name || '');
  const rec = (tour.rec.posts || {})['/api/convert?name=' + name];

  if (!rec)
    return tourReply(
      {
        error:
          'In the online demo the converter runs on the sample MakerWorld, Bambu Studio and Elegoo projects. ' +
          'Run Deja Vu1 at home to convert your own files.',
        code: 'ONLINE_DEMO',
        stage: 'Online demo'
      },
      409
    );

  if (rec.status === 200 && rec.body.file) {
    const entry = (tour.rec.converted || {})[rec.body.file.name];
    if (entry && !tour.sim.added.some(f => f.name === entry.name)) tour.sim.added.push(entry);
    tour.sim.deleted.delete(rec.body.file.name);
  }

  return tourReply(rec.body, rec.status);
}

async function tourPost(url, body) {
  if (url.pathname === '/api/tools/layer-plan' && typeof planLayers === 'function') {
    try {
      return tourReply(planLayers(JSON.parse(body || '{}')));
    } catch (err) {
      return tourReply({ error: err.message }, 400);
    }
  }

  let parsed = {};

  try {
    parsed = JSON.parse(body || '{}');
  } catch (_) {
    parsed = {};
  }

  const pid =
    url.searchParams.get('printer') ||
    (typeof currentPrinter !== 'undefined' && currentPrinter) ||
    tour.rec.default_printer;
  const control = url.pathname.match(
    /^\/api\/printer\/control\/(pause|resume|cancel|exclude|temperature|home|gcode|start|restart|jog|move|z-nudge|extrude|speed|flow|fan|pressure-advance|limits|motors-off|bed-mesh|macro|tool|estop|bed-temperature|fan-generic|led|runout|mesh-profile|feed|filament)$/
  );

  if (control) {
    const answer = await tourControl(control[1], pid, parsed);
    if (answer) {
      if (window.Workshop && Workshop.refreshPrinter)
        setTimeout(() => Workshop.refreshPrinter(), 50);
      return answer;
    }
  }

  // "open on your other device": a web page has only this one
  if (url.pathname === '/api/handoff') return tourReply({ ok: true });
  if (url.pathname.startsWith('/api/automations')) return tourRules(url.pathname, pid, parsed);
  if (url.pathname === '/api/convert') return tourConvert(parsed);
  if (url.pathname === '/api/fleet/broadcast') {
    const answer = await tourBroadcast(parsed);
    if (window.Workshop && Workshop.refreshPrinter) setTimeout(() => Workshop.refreshPrinter(), 50);
    return answer;
  }

  if (url.pathname === '/api/queue/bed-clear') {
    tour.sim.bedClear[pid] = parsed.job_key;
    return tourReply({
      bed: { state: 'clear' },
      printer: pid,
      items: [],
      auto_advance: false,
      connected: true,
      demo: true
    });
  }

  if (url.pathname === '/api/files/finish')
    return tourReply(
      { error: 'Not in the online demo. The app puts the new file in Files, ready to print.' },
      400
    );

  if (url.pathname.startsWith('/api/layercheck/'))
    return tourLayerCheck(url.pathname.slice('/api/layercheck/'.length), pid, parsed);
  if (url.pathname === '/api/app/watch-only')
    return tourReply(
      {
        error:
          'Not in the online demo. In the app, watch-only mode keeps Deja Vu1 from sending your printer anything.'
      },
      400
    );

  if (url.pathname === '/api/maintenance/done') {
    const rec = tour.rec.get[tourKey('/api/maintenance', new URLSearchParams({ printer: pid }))];
    const task =
      rec !== undefined &&
      (tour.rec.bodies[rec].body.tasks || []).find(t => t.id === parsed.task_id);
    if (!task) return tourReply({ error: 'That task is not on this printer' }, 400);
    const list = (tour.sim.maint[pid] || (tour.sim.maint[pid] = [])).filter(
      x => x.task_id !== task.id
    );

    list.push({
      task_id: task.id,
      task_name: `${task.name} (online demo)`,
      printer_hours_at_completion: null,
      completed_at: new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 19)
    });

    tour.sim.maint[pid] = list;

    return tourReply({ ok: true, online_demo: true });
  }

  if (url.pathname.startsWith('/api/logbook')) {
    const list = tour.sim.logbook[pid] || (tour.sim.logbook[pid] = []);
    if (url.pathname === '/api/logbook/add') {
      const problem = String(parsed.problem || '')
        .trim()
        .slice(0, 600);
      if (!problem) return tourReply({ error: 'Say what happened' }, 400);
      const e = {
        id: 'demo' + Date.now(),
        at: new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
          .toISOString()
          .slice(0, 19),
        print_hours: null,
        problem,
        fix: String(parsed.fix || '')
          .trim()
          .slice(0, 600),
        tags: [],
        auto: false,
        demo: true
      };

      list.push(e);

      return tourReply(e);
    }

    const m = url.pathname.match(/^\/api\/logbook\/([^/]+)\/(fix|delete)$/),
      at = m ? list.findIndex(e => e.id === decodeURIComponent(m[1])) : -1;
    if (at < 0) return tourReply({ error: 'That logbook entry no longer exists' }, 404);
    if (m[2] === 'fix') {
      list[at].fix = String(parsed.fix || '')
        .trim()
        .slice(0, 600);
      return tourReply(list[at]);
    }

    list.splice(at, 1);

    return tourReply({ deleted: m[1] });
  }

  if (url.pathname === '/api/fleet/route') {
    const to = String(parsed.to || ''),
      name = String(parsed.filename || '');
    const target = tour.rec.printers.includes(to) ? to : null;
    if (!target) return tourReply({ error: 'Choose one of the demo printers' }, 400);
    if (!(tour.rec.files || []).includes(name) && !tour.sim.added.some(f => f.name === name))
      return tourReply({ error: `${name} isn't in the demo library` }, 400);
    const list = tour.sim.queued[target] || (tour.sim.queued[target] = []);

    list.push({
      id: 'demo-' + Date.now(),
      filename: name,
      status: 'queued',
      note: 'online demo',
      added_at: new Date().toISOString().slice(0, 19),
      online_demo: true
    });

    return tourReply({ routed: name, to: target, online_demo: true });
  }

  if (/^\/api\/printer\/(mesh\/(keep|forget)|control\/mesh-measure(-stop)?)$/.test(url.pathname)) {
    return tourReply(
      {
        error:
          'Not in the online demo. The app probes your bed with the printer’s own command and keeps the mesh, so you can compare it later.',
        online_demo: true
      },
      400
    );
  }

  if (
    /^\/api\/printer\/(calibrate\/(keep-offsets|forget)|control\/(pid-tune|shaper-tune|shaper-read))$/.test(
      url.pathname
    )
  ) {
    return tourReply(
      {
        error:
          'Not in the online demo. The app runs the printer’s own calibration and keeps the result with its date.',
        online_demo: true
      },
      400
    );
  }

  if (url.pathname === '/api/printer/control/head-map') {
    return tourReply(
      {
        error:
          'Not in the online demo. The app changes which head prints which colour while your printer is idle.'
      },
      400
    );
  }

  if (url.pathname === '/api/printer/safety/plate') {
    return tourReply(
      {
        error: 'Not in the online demo. The app remembers which plate you use.',
        online_demo: true
      },
      400
    );
  }

  if (url.pathname === '/api/filament/low' || url.pathname === '/api/filament/spools') {
    return tourReply(
      {
        error:
          'Not in the online demo. The app keeps your spools and tells you when a roll runs low.',
        online_demo: true
      },
      400
    );
  }

  if (/^\/api\/printer\/heads\/(done|limit)$/.test(url.pathname)) {
    return tourReply(
      {
        error:
          'Not in the online demo. The app keeps the day and the head’s count when you press Done.',
        online_demo: true
      },
      400
    );
  }

  const sliced =
    url.pathname.startsWith('/api/slicer/') &&
    window.DemoSlicer &&
    DemoSlicer.post(url.pathname, parsed);
  if (sliced) return sliced;
  if (url.pathname === '/api/slicer/find')
    return tourReply(
      {
        error: 'Not in the online demo. The app looks for Snapmaker Orca on your computer.',
        online_demo: true
      },
      409
    );

  if (url.pathname === '/api/slicer/report')
    return tourReply(
      {
        error: 'Not in the online demo. The app’s report says what ran, where it stopped and why.',
        online_demo: true
      },
      409
    );

  if (/^\/api\/slicer\/(engine\/|working)/.test(url.pathname))
    return tourReply(
      {
        error:
          'Not in the online demo. The app installs Snapmaker Orca for you and slices on your own computer.',
        online_demo: true
      },
      400
    );

  if (url.pathname === '/api/files/opened') return tourReply({ ok: true, online_demo: true });
  if (url.pathname === '/api/projects/open') {
    const key = String(parsed.key || ''),
      name = key.startsWith('file:') ? key.slice(5) : '';
    if (!name)
      return tourReply(
        { error: 'Not in the online demo. The app lists the projects in your slicers here.' },
        400
      );

    return tourReply({
      name,
      file: { name },
      original: null,
      converted: false,
      source: null,
      source_label: '',
      report: null,
      earlier: [],
      unchanged: true,
      problem: null,
      heads: 0,
      over_heads: false,
      online_demo: true,
      words: [
        'In the online demo a project opens as it is. On your computer, one made for another printer is set up for the U1 as it opens.'
      ]
    });
  }

  if (url.pathname === '/api/projects/reveal')
    return tourReply(
      { error: 'Not in the online demo. The app opens the project in your slicer.' },
      400
    );

  if (/^\/api\/files\/folder\/(create|rename|delete|move)$/.test(url.pathname))
    return tourFolders(url.pathname.split('/').pop(), parsed);
  if (url.pathname === '/api/files/delete') {
    const name = String(parsed.name || '');
    tour.sim.deleted.add(name);
    tour.sim.added = tour.sim.added.filter(f => f.name !== name);
    return tourReply({ ok: true, online_demo: true, deleted: name });
  }

  return tourReply({ error: TOUR_REFUSED, online_demo: true }, 409);
}

// Library folders in the demo: kept in memory like the other simulated
// changes, with the same refusals the server gives.
function tourFolders(verb, parsed) {
  const sim = tour.sim,
    names = () => [...new Set([...sim.folders, ...Object.values(sim.folderOf)])];
  const same = (a, b) => a.toLowerCase() === b.toLowerCase();
  const find = n => names().find(x => same(x, n));

  const clean = n =>
    String(n == null ? '' : n)
      .replace(/\s+/g, ' ')
      .trim();

  const bad = text => tourReply({ error: text, online_demo: true }, 400);

  const answer = () =>
    tourReply({
      ok: true,
      online_demo: true,
      folders: names().sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }))
    });

  const name = clean(parsed.name);

  if (verb === 'move') {
    const list = Array.isArray(parsed.names) ? parsed.names : [];
    if (!list.length) return bad('Choose the files to move');
    const target = clean(parsed.folder);
    if (target.length > 40) return bad('A folder name can be at most 40 characters');
    const known = target ? find(target) || target : '';
    list.forEach(n => {
      if (known) sim.folderOf[n] = known;
      else delete sim.folderOf[n];
    });
    if (known && !find(known)) sim.folders.push(known);
    return answer();
  }

  if (!name) return bad('Give the folder a name');
  if (name.length > 40) return bad('A folder name can be at most 40 characters');
  if (verb === 'create') {
    if (!find(name)) sim.folders.push(name);
    return answer();
  }
  const current = find(name);
  if (!current) return bad(`There is no folder called ${name}`);
  if (verb === 'delete') {
    sim.folders = sim.folders.filter(x => !same(x, current));
    Object.keys(sim.folderOf).forEach(n => {
      if (same(sim.folderOf[n], current)) delete sim.folderOf[n];
    });
    return answer();
  }

  const to = clean(parsed.to);
  if (!to) return bad('Give the folder a name');
  if (to.length > 40) return bad('A folder name can be at most 40 characters');
  const clash = find(to);
  if (clash && !same(clash, current)) return bad(`There is already a folder called ${clash}`);
  sim.folders = sim.folders.filter(x => !same(x, current)).concat(to);
  Object.keys(sim.folderOf).forEach(n => {
    if (same(sim.folderOf[n], current)) sim.folderOf[n] = to;
  });

  return answer();
}

// Rules in the demo last until the page is reloaded and run here, so a rule
// about progress, a layer, a temperature or a pause fires while the visitor
// watches.
function tourRuleDoes(rule, pid) {
  const a = rule.action,
    name = (tourState(pid) || {}).printer_name || pid;
  if (a.type === 'notify') {
    toast(`${name}: ${a.message || rule.name}`, a.priority === 'high' ? 'warn' : 'info', 7000);
    return `Showed the notification “${a.message || rule.name}”`;
  }
  if (a.type === 'pause') {
    tourControl('pause', pid, {});
    return `Paused ${name}`;
  }
  if (a.type === 'cool_down') {
    for (const toolhead of ['T0', 'T1', 'T2', 'T3', 'bed'])
      tourControl('temperature', pid, { toolhead, target: 0 });
    return `Turned ${name}’s heaters off`;
  }

  if (a.type === 'light') return `${name}’s light would turn ${a.color || 'white'}`;

  return 'This action needs the app. Here it is only written down';
}

function tourRuleLog(rule, pid, trigger, manual) {
  const detail = tourRuleDoes(rule, pid),
    at = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19);
  Object.assign(rule, { fire_count: rule.fire_count + 1, last_fired_at: at });
  tour.sim.ruleLog.unshift({
    ok: true,
    rule_name: rule.name,
    manual,
    printer: pid,
    time: at,
    trigger,
    detail
  });

  tour.sim.ruleLog.length = Math.min(tour.sim.ruleLog.length, 40);

  return detail;
}

/* Whether a rule's trigger holds on a printer now, and the words for it. */
function tourRuleHolds(t, st, pid) {
  const layer = (st.layer || {}).current || 0,
    left = st.eta && st.eta.remaining_hours * 60,
    printing = st.state === 'printing';
  const state = {
    started: 'printing',
    resumed: 'printing',
    finished: 'complete',
    failed: 'error',
    paused: 'paused',
    cancelled: 'ready'
  };

  if (t.type === 'progress')
    return [printing && st.progress * 100 >= t.value, `${t.value} % reached`];
  if (t.type === 'layer') return [printing && layer >= t.value, `Layer ${t.value} reached`];
  if (t.type === 'time_left')
    return [printing && left != null && left <= t.value, `${t.value} minutes left`];
  if (t.type === 'state') return [st.state === state[t.event], `Print ${t.event}`];
  if (t.type === 'error')
    return [
      st.state === 'error' || (st.problems || []).length > 0,
      'The printer reported an error'
    ];

  if (t.type === 'link_lost') return [!!st.link_lost, 'The printer stopped answering'];
  if (t.type === 'filament_mismatch')
    return [!!window.DemoDeck && DemoDeck.wrong(pid), 'The loaded filament does not match'];
  if (t.type === 'temperature') {
    const heat =
      t.sensor === 'bed'
        ? st.bed_temperature
        : t.sensor === 'chamber'
          ? st.chamber_temperature
          : (
              (st.toolheads || {})[t.sensor === 'active_nozzle' ? st.active_toolhead : t.sensor] ||
              {}
            ).temperature;
    return [
      heat != null && (t.op === 'below' ? heat < t.value : heat > t.value),
      `${Math.round(heat)} °C`
    ];
  }

  return [false, ''];
}

function tourWatchRules() {
  for (const rule of tour.sim.rules.filter(r => r.enabled)) {
    for (const pid of tour.rec.printers.filter(p => rule.printer === 'any' || rule.printer === p)) {
      const st = tourState(pid) || {},
        key = `${rule.id}/${pid}`,
        was = tour.sim.ruleWas[key],
        [now, words] = tourRuleHolds(rule.trigger, st, pid);
      tour.sim.ruleWas[key] = now;
      if (!now || was !== false || (rule.condition === 'while_printing' && st.state !== 'printing'))
        continue;
      tourRuleLog(rule, pid, words, false);
      // the Automations place reads its lists again (workshop-live.js)
      window.dispatchEvent(new Event('dv-rules'));
    }
  }
}

function tourRules(path, pid, parsed) {
  const sim = tour.sim,
    parts = path.split('/');
  if (path === '/api/automations') {
    const r = parsed.rule || {};
    if (!r.trigger || !r.action)
      return tourReply({ error: 'Choose when it fires and what it does' }, 400);
    const rule = {
      ...r,
      name:
        String(r.name || '')
          .trim()
          .slice(0, 80) || 'My rule',
      enabled: true,
      id: 'demo-rule-' + Date.now(),
      demo: true,
      created_at: new Date().toISOString().slice(0, 19),
      fire_count: 0,
      last_fired_at: null
    };

    sim.rules.push(rule);
    if (!sim.ruleTimer) sim.ruleTimer = setInterval(tourWatchRules, 1000);

    return tourReply(rule);
  }

  const rule = sim.rules.find(r => r.id === decodeURIComponent(parts[3] || ''));
  if (!rule) return tourReply({ error: 'That rule is gone' }, 404);
  if (parts[4] === 'update') {
    rule.enabled = !!(parsed.changes || {}).enabled;
    return tourReply(rule);
  }
  if (parts[4] === 'delete') {
    sim.rules = sim.rules.filter(r => r !== rule);
    return tourReply({ rules: sim.rules });
  }
  if (parts[4] === 'test')
    return tourReply({
      ok: true,
      detail: tourRuleLog(rule, rule.printer === 'any' ? pid : rule.printer, '', true)
    });

  return tourReply({ error: TOUR_REFUSED, online_demo: true }, 409);
}

// The first layer check: two recorded answers, one good and one with two
// spools swapped (tools/online-demo/record.py ran the real check on drawn
// pictures). The choice lasts until the page is reloaded.
function tourLayerCheck(verb, pid, body) {
  if (verb !== 'run') {
    return tourReply(
      { error: 'Not in the online demo. The app does this with your printer’s own camera.' },
      400
    );
  }

  const hit = (tour.rec.posts || {})[
    `/api/layercheck/run?${body.fault === 'swap' ? 'fault=swap&' : ''}printer=${pid}`
  ];

  if (!hit)
    return tourReply(
      { error: 'This practice printer is not printing. Choose Lenny, which is.' },
      400
    );

  tour.sim.layer[pid] = hit;

  return tourReply(hit.body, hit.status);
}

function tourFetch(input, init) {
  const url = new URL(typeof input === 'string' ? input : input.url, location.href);
  if (url.origin !== location.origin || !url.pathname.startsWith('/api/'))
    return realFetch(input, init);
  const method = ((init && init.method) || 'GET').toUpperCase();
  if (method === 'GET') return Promise.resolve(tourGet(url));

  return Promise.resolve(tourPost(url, init && init.body)).then(async r => {
    if (
      r.status >= 400 &&
      window.DemoGuide &&
      /^Not in the online demo/.test(
        (
          await r
            .clone()
            .json()
            .catch(() => ({}))
        ).error || ''
      )
    )
      DemoGuide.refused();

    return r;
  });
}

// An "Online demo" button in the toolbar on every screen (the full-window
// printer covered the old banner), and a welcome card with the film, whose
// printers these are, and a button that hands over the controls. The card
// opens once after the opening scene, and again from the button.
const DEMO_WELCOMED = 'dejavu1.demo.welcomed';
const DEMO_TRIES = [
  ['screen', 'Press the custom UI'],
  ['spool', 'Load the wrong spool'],
  ['ai', 'See a part the AI designed'],
  ['slice', 'Slice something and print it']
];

// only the public demo loads these: the drawn camera, a slicer and a printer's
// screen that run in the page, the "You run it" bar, and what to try
function loadDemoParts() {
  ['demo-controls.css', 'demo-guide.css', 'demo-screen.css'].forEach(href =>
    document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href }))
  );
  [
    'demo-camera.js',
    'demo-slicer.js',
    'demo-screen.js',
    'demo-controls.js',
    'demo-guide.js'
  ].forEach(src =>
    document.body.append(Object.assign(document.createElement('script'), { src, async: false }))
  );
}

function showTourBar() {
  if ($('tour-bar')) return;
  if (window.DVDemoOnly) {
    // the Slicer alone on the product page, without the button and the welcome
    // card
    ['demo-slicer.js', 'demo-only.js'].forEach(src =>
      document.body.append(Object.assign(document.createElement('script'), { src, async: false }))
    );
    return;
  }

  loadDemoParts();
  const pill = document.createElement('button');

  pill.id = 'tour-bar';
  pill.type = 'button';
  pill.className = 'demo-pill';
  pill.setAttribute('aria-haspopup', 'dialog');
  pill.innerHTML =
    '<span class="demo-pill-dot" aria-hidden="true"></span><span class="demo-pill-long">Online demo</span><span class="demo-pill-short">Demo</span>';
  pill.addEventListener('click', () => (window.DemoGuide ? DemoGuide.open() : openDemoWelcome()));

  const place = () => {
    const right = document.querySelector('#topbar .topbar-right');
    if (!right) return false;
    right.insertBefore(pill, right.querySelector('.feature-finder'));
    return true;
  };

  if (!place()) document.addEventListener('DOMContentLoaded', place, { once: true });
  welcomeWhenReady();
}

// After the loading screen and the opening scene, once per browser.
function welcomeWhenReady() {
  let seen = false;
  try {
    seen = localStorage.getItem(DEMO_WELCOMED) === '1';
  } catch (_) {
    /* private window: show it this visit */
  }

  if (seen || /[?&]nowelcome\b/.test(location.search)) return;

  // An automated browser (the checks in tools/) gets no welcome unless it asks
  // with ?welcome, as the opening scene does.
  if (navigator.webdriver && !/[?&]welcome\b/.test(location.search)) return;
  const root = document.documentElement,
    t0 = Date.now();
  const timer = setInterval(() => {
    const busy =
      root.classList.contains('intro-pending') ||
      root.classList.contains('demo-boot') ||
      $('intro') ||
      (window.Guide && Guide.active());
    if (!busy || Date.now() - t0 > 20000) {
      clearInterval(timer);
      setTimeout(() => openDemoWelcome(), 450);
    }
  }, 150);
}

function openDemoWelcome() {
  if ($('demo-welcome')) return;
  try {
    localStorage.setItem(DEMO_WELCOMED, '1');
  } catch (_) {
    /* private window */
  }

  const back = document.activeElement;
  const wrap = document.createElement('div');

  wrap.id = 'demo-welcome';
  wrap.className = 'dw-wrap';
  const tries = DEMO_TRIES.map(
    ([id, title]) => `<button type="button" data-dw-try="${id}">${esc(title)}</button>`
  ).join('');

  wrap.innerHTML = `<div class="dw-scrim" data-dw-close></div>
    <section class="dw" role="dialog" aria-modal="true" aria-labelledby="dw-title">
      <button class="dw-x" type="button" data-dw-close aria-label="Close">&times;</button>
      <div class="dw-film" data-film></div>
      <div class="dw-body">
        <h2 class="dw-title" id="dw-title">This is the app, and you can press anything.</h2>
        <p class="dw-lead">Lenny, Big Bertha and Walter are made-up printers, so you can’t break anything. A few things only work in the app on your own computer, and they’ll tell you when you press them.</p>
        <div class="dw-tries">${tries}</div>
        <div class="dw-actions">
          <button class="btn primary" type="button" data-dw-run>Take the controls</button>
          <button class="btn" type="button" data-dw-tour>Show me around</button>
          <a class="dw-get" href="welcome.html#install">Get it for your U1</a>
        </div>
      </div>
    </section>`;
  document.body.append(wrap);
  if (window.Film)
    Film.fill(wrap); // the film's player, only where the demo's card is shown
  else document.body.append(Object.assign(document.createElement('script'), { src: 'film.js' }));
  requestAnimationFrame(() => wrap.classList.add('is-in'));

  const close = then => {
    document.removeEventListener('keydown', onKey, true);
    wrap.classList.remove('is-in');
    setTimeout(() => wrap.remove(), 220);
    if (typeof then === 'function') then();
    else if (back && back.focus && document.contains(back)) back.focus();
  };

  const onKey = e => {
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
    }
    if (e.key === 'Tab') {
      // keep the keyboard inside the panel while it is open
      const items = [...wrap.querySelectorAll('a[href], button, iframe')];
      const first = items[0],
        last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };

  document.addEventListener('keydown', onKey, true);
  wrap.addEventListener('click', e => {
    if (e.target.closest('[data-dw-close]')) close();
    else if (e.target.closest('[data-dw-try]')) {
      const id = e.target.closest('[data-dw-try]').dataset.dwTry;
      close(() => {
        if (window.DemoGuide) DemoGuide.go(id);
      });
    } else if (e.target.closest('[data-dw-run]'))
      close(() => {
        location.hash = '#/printer';
      });
    else if (e.target.closest('[data-dw-tour]'))
      close(() => {
        if (window.Guide && Guide.everything) Guide.everything();
      });
  });

  // a phone shows the top of the card, with the film
  wrap.querySelector('[data-dw-run]').focus({ preventScroll: true });
}

function serverReady() {
  if (!server.checked) server.checked = checkServer();
  return server.checked;
}

// A moment without the server (an update restarting it, the computer waking
// up, Wi-Fi) isn't an error to show. A read is asked once more after a short
// wait. If that fails too it throws ServerLost, which callers treat like any
// failed read. watchServer (app-start.js) hears of it at once and speaks up
// only if the outage lasts.
class ServerLost extends Error {
  constructor(url) {
    super('Deja Vu1 didn\u2019t answer. It may be restarting; try again in a moment');
    this.name = 'ServerLost';
    this.quiet = true;
    this.url = url;
  }
}

const NETWORK_LOSS =
  /failed to fetch|networkerror|network error|load failed|network connection was lost|err_connection|err_network|err_internet/i;
const isNetworkLoss = e =>
  !!e && (e.quiet === true || (e instanceof TypeError && NETWORK_LOSS.test(e.message || '')));
let lostCheckAt = 0;

function checkServerSoon() {
  if (Date.now() - lostCheckAt < 2000 || typeof watchServer !== 'function') return;
  lostCheckAt = Date.now();
  setTimeout(watchServer, 300);
}

async function fetchRead(url) {
  try {
    return await fetch(url);
  } catch (err) {
    if (err && err.name === 'AbortError') throw err;
    await new Promise(r => setTimeout(r, 700));
    try {
      return await fetch(url);
    } catch (again) {
      if (again && again.name === 'AbortError') throw again;
      checkServerSoon();
      throw new ServerLost(url);
    }
  }
}

// An upload isn't sent twice, so it fails at once. Browsers have their own words
// for a lost connection (Safari's are "Load failed"), and ServerLost has ours.
async function fetchSend(url, body) {
  try {
    return await fetch(url, { method: 'POST', body });
  } catch (err) {
    checkServerSoon();
    throw new ServerLost(url);
  }
}

window.addEventListener('unhandledrejection', e => {
  if (isNetworkLoss(e.reason)) {
    e.preventDefault();
    checkServerSoon();
  }
});

// An error without a reason in it still needs one on the screen.
const noWords = response =>
  response.ok ? {} : { error: `Deja Vu1 answered with an error (${response.status})` };

async function getJSON(url) {
  if (!(await serverReady())) return serverMissingBody();
  const path = url.split('?')[0];

  if (path !== '/api/modules') {
    await freshModules();
    const owner = modGate.routes[path];
    if (owner && modGate.off.has(owner))
      return { error: `${modGate.nameOf[owner]} is switched off.`, module_disabled: true };
  }

  const response = await fetchRead(url);
  const body = await response.json().catch(() => noWords(response));
  if (response.status === 404 && forgetGonePrinter(body, url)) return getJSON(withoutPrinter(url));
  if (response.status === 401 && body.pairing_required) showPairGate();
  if (response.status === 403 && body.this_computer_only) showOnlyHere();
  if (path === '/api/modules') noteModules(body);

  return body;
}

// A printer that was removed, or added again under a new id, can stay
// remembered in this browser. Every read then answers "Unknown printer" and
// every screen stays empty, with no way to correct it. So the first such
// answer forgets the choice, asks again for the default printer and reloads
// the screens once. Reads that name another printer (the farm desk asks each
// one) are left alone.
let goneReload = 0;

function forgetGonePrinter(body, url) {
  if (!currentPrinter || !body || body.error !== `Unknown printer: ${currentPrinter}`) return false;
  if (!url.includes(`printer=${encodeURIComponent(currentPrinter)}`)) return false;
  currentPrinter = '';
  store.set(PRINTER_KEY, '');
  window.dispatchEvent(new CustomEvent('dv-printer', { detail: { printer: '' } }));
  clearTimeout(goneReload);
  goneReload = setTimeout(() => {
    if (typeof reconnect === 'function') reconnect();
    if (typeof refreshAll === 'function') refreshAll();
  }, 300);
  return true;
}

function withoutPrinter(url) {
  return url
    .replace(/([?&])printer=[^&]*(&|$)/, (m, lead, tail) => (tail ? lead : ''))
    .replace(/[?&]$/, '');
}

// The device lock (backend/pairing.py): an unpaired device is asked for a
// code. Pairing sets the device's key as a cookie, and the page reloads with
// access.
let pairGateShown = false;

function showPairGate() {
  const dlg = $('pair-gate');
  if (!dlg || pairGateShown) return;
  pairGateShown = true;
  if (!dlg.open) {
    try {
      dlg.showModal();
    } catch (_) {
      dlg.setAttribute('open', '');
    }
  }

  dlg.addEventListener('cancel', e => e.preventDefault());

  $('pair-gate-form').onsubmit = async e => {
    e.preventDefault();
    const code = $('pair-gate-code').value.replace(/\s/g, '');

    $('pair-gate-go').disabled = true;
    const r = await fetch('/api/pairing/redeem', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code,
        device_name:
          $('pair-gate-name').value.trim() ||
          (navigator.userAgent.includes('Mobile') ? 'Phone' : 'Browser')
      })
    })
      .then(async res => ({ ok: res.ok, body: await res.json().catch(() => ({})) }))
      .catch(() => ({ ok: false, body: {} }));

    $('pair-gate-go').disabled = false;
    if (r.ok) {
      $('pair-gate-error').textContent = 'Paired. Opening the dashboard…';
      location.reload();
      return;
    }

    $('pair-gate-error').textContent =
      r.body.error || 'That code did not work. Check it and try again.';
  };
}

// "Only this computer" (backend/pairing.py), chosen while this page was open
// on another device
let onlyHereShown = false;

function showOnlyHere() {
  const dlg = $('only-here');
  if (!dlg || onlyHereShown) return;
  onlyHereShown = true;
  if (!dlg.open) {
    try {
      dlg.showModal();
    } catch (_) {
      dlg.setAttribute('open', '');
    }
  }

  dlg.addEventListener('cancel', e => e.preventDefault());
}

async function postJSON(url, payload) {
  if (!(await serverReady())) return { ok: false, status: 0, body: serverMissingBody() };
  let response;

  try {
    response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {})
    });
  } catch (_) {
    // The server stopped or Wi-Fi dropped. Report it like a refusal, or the
    // button keeps saying "Sending…". The command may have reached the printer
    // before the reply was lost, so say that isn't known.
    const control = /\/api\/printer\/(control|command|pause|resume|cancel|home)/.test(String(url));
    return {
      ok: false,
      status: 0,
      lost: true,
      body: {
        error: control
          ? 'Deja Vu1 didn\u2019t answer, so it isn\u2019t known whether the printer got this. Check the printer before sending it again'
          : 'Deja Vu1 didn\u2019t answer. It may be restarting; try again in a moment'
      }
    };
  }

  const body = await response.json().catch(() => noWords(response));
  if (!response.ok && !body.error)
    body.error =
      body.connected === false
        ? noPrinterWords('No printer is connected')
        : noWords(response).error;
  if (response.status === 401 && body.pairing_required) showPairGate();
  if (response.status === 403 && body.this_computer_only) showOnlyHere();
  const toggled = url.split('?')[0].match(/^\/api\/modules\/([\w-]+)\/toggle$/);

  if (toggled && response.ok) {
    if (payload && payload.enabled) modGate.off.delete(toggled[1]);
    else modGate.off.add(toggled[1]);
    syncModuleBodies();
  }

  return { ok: response.ok, status: response.status, body };
}

// For a button that has no line of its own for bad news: a message says what
// went wrong. Answers with the server's reply, or null.
async function postOrSay(url, payload, sentence) {
  const r = await postJSON(url, payload);
  if (r.ok) return r.body;
  toast(sentence(r.body.error || `HTTP ${r.status}`), 'bad', 7000);
  return null;
}

// Puts one of the sample files in the library, or throws the reason.
async function addSample(name) {
  const r = await postJSON('/api/files/samples', { name });
  if (!r.ok) throw new Error(r.body.error || `HTTP ${r.status}`);
}

/* The online demo's Slicer. The installed app slices with Snapmaker Orca on the computer; a web page cannot start a program, so here a small slicer
 * (demo-slicer-worker.js) cuts whatever is on the plate, in the visitor's browser. Nothing is sent anywhere. The result goes into the demo's Files,
 * the Preview, Confirm Print and the practice printers like any sliced plate. Only the public demo loads this (app-demo.js loadDemoParts). */
window.DemoSlicer = (() => {
  'use strict';
  const VERSION = 'demo',
    PROFILE = 'online-demo';

  const quality = (id, name, height, outer, inner, sparse) => ({
    id,
    name: `${name} @Snapmaker U1 (0.4 nozzle)`,
    layer_height: String(height),
    options: {
      layer_height: String(height),
      initial_layer_print_height: '0.2',
      wall_loops: '2',
      sparse_infill_density: '15%',
      top_shell_layers: '4',
      bottom_shell_layers: '3',
      outer_wall_speed: String(outer),
      inner_wall_speed: String(inner),
      sparse_infill_speed: String(sparse),
      internal_solid_infill_speed: '200',
      top_surface_speed: '150',
      initial_layer_speed: '50',
      travel_speed: '400',
      enable_prime_tower: '1',
      prime_tower_width: '30',
      wipe_tower_wall_type: 'rib'
    }
  });

  const PROCESSES = [
    quality('demo-012', '0.12mm Fine', 0.12, 150, 200, 230),
    quality('demo-020', '0.20mm Standard', 0.2, 200, 250, 280),
    quality('demo-028', '0.28mm Draft', 0.28, 200, 250, 250)
  ];
  const MATERIALS = [
    ['PLA', 'PLA'],
    ['PETG', 'PETG'],
    ['TPU', 'TPU'],
    ['ABS', 'ABS']
  ];
  const WHY =
    'A web page can’t run Snapmaker Orca, so the online demo slices with a small slicer of its own, right here in your browser. The installed app downloads Snapmaker Orca, checks it and uses it for real prints.';
  const made = new Map(); // name -> { blob, grams, ... } of every plate sliced here
  let setup = {},
    plate = null,
    job = null,
    worker = null,
    count = 0;

  const isOn = v => v === true || v === 1 || v === '1' || v === 'true';
  const clone = o => JSON.parse(JSON.stringify(o));
  const recorded = (path, params) => tourAnswer(tourKey(path, new URLSearchParams(params)));

  /* ---- what the Slicer reads ------------------------------------------------------------------------- */
  function working(pid) {
    const rec = recorded('/api/slicer/working', { printer: pid }),
      base = rec ? clone(rec.body) : {};

    return {
      ...base,
      ready: true,
      problem: null,
      per_tool_heights: false,
      thick_layer_modes: false,
      engine: { path: true, source: 'settings', checked: true, version: VERSION },
      heads: [],
      heads_saved: false,
      profile: null,
      machine: {
        id: 'demo-u1',
        name: 'Snapmaker U1 (0.4 nozzle)',
        nozzles: ['0.4', '0.4', '0.4', '0.4'],
        clearance: {}
      },
      stock: {
        process: 'demo-020',
        filaments: MATERIALS.slice(0, 1).flatMap(() => [
          'demo-pla',
          'demo-pla',
          'demo-pla',
          'demo-pla'
        ]),
        names: {
          machine: 'Snapmaker U1 (0.4 nozzle)',
          process: PROCESSES[1].name,
          filaments: ['Generic PLA', 'Generic PLA', 'Generic PLA', 'Generic PLA']
        },
        notes: []
      },
      processes: PROCESSES,
      filaments: MATERIALS.map(([m, label]) => ({
        id: 'demo-' + m.toLowerCase(),
        name: `Generic ${label} @U1`,
        label: `Generic ${label}`,
        material: m,
        brand: 'Generic',
        own: {},
        stock: true
      })),
      filament_limits: base.filament_limits || {}
    };
  }

  function get(url, pid) {
    const path = url.pathname,
      name = url.searchParams.get('name') || url.searchParams.get('file') || '';
    if (path === '/api/slicer/working') return tourReply(working(pid));
    if (path === '/api/slicer/jobs') return tourReply({ jobs: job ? [job] : [] });
    if (path === '/api/print/confirm') {
      const body = confirm(pid, name);
      return body ? tourReply(body) : null;
    }
    const mine = made.get(name);
    if (!mine) return null;
    if (path === '/api/files/raw') {
      return new Response(mine.blob, { status: 200, headers: { 'Content-Type': 'text/plain' } });
    }
    if (path === '/api/files/thumb')
      return new Response(mine.thumb, { status: 200, headers: { 'Content-Type': 'image/png' } });
    if (path === '/api/print/colours')
      return tourReply({
        colour: mine.preview.colour,
        connected: false,
        demo: true,
        file: name,
        words: []
      });

    if (path === '/api/files/plates') return tourReply({ count: 0, plates: [] });
    if (path === '/api/colours/split')
      return tourReply({ jobs: null, over: null, reason: 'This is a sliced file.', swaps: null });
    if (path === '/api/prints/recall')
      return tourReply({
        count: 0,
        counts: {},
        file: name,
        last: null,
        last_bad: null,
        prints: [],
        worked: null
      });

    if (path === '/api/files/analysis') return tourReply(analysis(mine));

    return null;
  }

  /* ---- slicing --------------------------------------------------------------------------------------- */
  /* The plate as it stands (slicer-preview.js savePlate asks for this instead of saving a project on a server). */
  function take(rows, options) {
    plate = {
      objects: rows.map(o => ({
        name: o.label || o.name,
        tool: Math.max(0, (o.tool || 1) - 1),
        positions: SlicerModel.worldShape(o).positions
      })),
      painted: rows.some(o => o.paint && o.paint.count !== 0),
      ...options
    };
    return 'plate.3mf';
  }

  function options() {
    const base = (PROCESSES.find(p => p.id === setup.process) || PROCESSES[1]).options,
      o = { ...base, ...(setup.options || {}) };

    const n = (key, d, lo, hi) => {
      const v = parseFloat(Array.isArray(o[key]) ? o[key][0] : o[key]);
      return Math.min(hi, Math.max(lo, Number.isFinite(v) ? v : d));
    };

    const v = (key, d) => n(key, d, 5, 1000);

    return {
      all: o,
      opts: {
        layer: n('layer_height', 0.2, 0.08, 0.4),
        first: n('initial_layer_print_height', 0.2, 0.1, 0.4),
        walls: Math.round(n('wall_loops', 2, 1, 8)),
        density: n('sparse_infill_density', 15, 0, 100) / 100,
        top: Math.round(n('top_shell_layers', 4, 0, 12)),
        bottom: Math.round(n('bottom_shell_layers', 3, 0, 12)),
        width: n('line_width', 0.42, 0.3, 0.8),
        speed: {
          first: v('initial_layer_speed', 50),
          outer: v('outer_wall_speed', 200),
          inner: v('inner_wall_speed', 250),
          sparse: v('sparse_infill_speed', 280),
          solid: v('internal_solid_infill_speed', 200),
          top: v('top_surface_speed', 150)
        }
      }
    };
  }

  function start() {
    if (!plate) return tourReply({ error: 'Put a model on the plate first.' }, 400);
    const { all, opts } = options(),
      live = setup.heads || [];
    const heads = [0, 1, 2, 3].map(i => ({
      hex: (live[i] || {}).color_hex || '#9aa3ae',
      material: (live[i] || {}).material || 'PLA'
    }));
    const left = [];
    if (isOn(all.enable_support)) left.push('supports');
    if (plate.painted) left.push('painted colours');
    const colours = plate.colours || { changes: [], blends: [] };
    if (colours.blends && colours.blends.length) left.push('blends');
    const w = plate.tower;

    count++;
    const stem =
      String(plate.objects[0].name)
        .replace(/\.(stl|3mf|obj|step|stp)$/i, '')
        .replace(/[^\w .-]+/g, ' ')
        .trim()
        .slice(0, 40) || 'plate';
    const name = `${stem}${plate.objects.length > 1 ? `-and-${plate.objects.length - 1}-more` : ''}-demo${count > 1 ? '-' + count : ''}.gcode`;

    job = {
      id: 'demo-slice-' + count,
      status: 'running',
      step: 'Slicing with the demo’s own slicer',
      name
    };
    const mine = job,
      from = Date.now(),
      material = heads;

    worker = new Worker('demo-slicer-worker.js');

    const end = more => {
      worker.terminate();
      worker = null;
      Object.assign(mine, more);
    };

    worker.onerror = e => end({ status: 'failed', error: e.message || 'The demo slicer stopped' });

    worker.onmessage = ({ data }) => {
      if (data.step) {
        mine.step = data.step;
        return;
      }
      if (data.error) {
        end({
          status: 'failed',
          error: data.error,
          cause: {
            title: 'The demo slicer stopped',
            explanation: data.error,
            fixes: [
              'Use a smaller or simpler model here.',
              'The installed app slices with Snapmaker Orca, which takes any model.'
            ]
          }
        });

        return;
      }

      // Quick slices still show their steps, so the stage words can be read.
      finish(name, data.done, material, opts, left).then(report =>
        setTimeout(
          () => end({ status: 'done', step: 'Sliced', report }),
          Math.max(0, 1100 - (Date.now() - from))
        )
      );
    };

    worker.postMessage(
      {
        objects: plate.objects,
        opts,
        heads,
        changes: colours.changes || [],
        tower: { on: w.on, x: w.x, y: w.y, w: w.w }
      },
      plate.objects.map(o => o.positions.buffer)
    );
    plate = null;

    return tourReply(clone(mine));
  }

  async function finish(name, done, heads, opts, left) {
    const s = done.stats,
      tools = s.used.map(t => 'T' + t),
      flat = [
        [s.lo[0], s.lo[1]],
        [s.hi[0], s.hi[1]]
      ];
    const out = s.lo[0] < 0 || s.lo[1] < 0 || s.hi[0] > 270 || s.hi[1] > 270 || s.height > 270;
    const preflight = {
      checked_against: 'Snapmaker U1',
      errors: out ? [{ message: 'The print goes outside the U1’s plate.' }] : [],
      verdict: out ? 'blocked' : 'clear',
      warnings: []
    };
    const objects = s.objects.map(o => ({
      name: o.name,
      center: [(o.box[0] + o.box[2]) / 2, (o.box[1] + o.box[3]) / 2],
      polygon: [
        [o.box[0], o.box[1]],
        [o.box[2], o.box[1]],
        [o.box[2], o.box[3]],
        [o.box[0], o.box[3]]
      ]
    }));
    const mine = {
      name,
      blob: new Blob([done.gcode], { type: 'text/plain' }),
      preview: { ...done.preview, file: name },
      segments: done.segments,
      stats: s,
      heads: clone(heads),
      opts,
      tools,
      objects,
      preflight,
      flat
    };

    mine.thumb = await picture(done.preview, heads);
    made.set(name, mine);
    const at = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 19),
      grams = Math.round(s.total * 100) / 100;

    tour.sim.added.push({
      name,
      kind: 'gcode',
      has_original: false,
      added_at: at,
      modified_at: at,
      origin: 'sliced',
      size: done.gcode.length,
      summary: {
        kind: 'gcode',
        colours: s.used.map(t => heads[t].hex),
        estimated_hours: s.hours,
        filament_grams: grams,
        footprint_mm: [
          Math.round((s.hi[0] - s.lo[0]) * 10) / 10,
          Math.round((s.hi[1] - s.lo[1]) * 10) / 10
        ],
        has_thumbnail: true,
        layers: s.layers,
        materials: s.used.map(t => heads[t].material),
        preflight: preflight.verdict,
        tools_used: tools
      }
    });

    // The recording's index learns the file, so the twin, the camera and a started print find it like any recorded one.
    const add = (path, key, body) => {
      const n = tour.rec.bodies.push({ status: 200, body }) - 1;
      for (const printer of tour.rec.printers)
        tour.rec.get[tourKey(path, new URLSearchParams({ [key]: name, printer }))] = n;
    };

    add('/api/print/preview', 'file', mine.preview);
    add('/api/files/analysis', 'name', {
      estimated_hours: s.hours,
      layers: s.layers,
      tools_used: tools,
      objects
    });

    const words = left.length
      ? [`The demo slicer leaves out ${left.join(' and ')}. The installed app does them.`]
      : [];
    if (words.length) setTimeout(() => toast(words[0], 'info', 9000), 1400);

    return {
      files: [
        { name, layers: s.layers, estimated_hours: s.hours, filament_grams: grams, preflight }
      ],
      notes: words,
      warnings: []
    };
  }

  /* The little picture a sliced file gets: its walls seen from above and to the side, in the colours of the heads that print them. */
  function picture(p, heads) {
    const box = document.createElement('canvas'),
      size = 192,
      g = box.getContext('2d');
    box.width = box.height = size;

    const paths = [],
      ext = [Infinity, Infinity, -Infinity, -Infinity],
      at = (x, y, z) => [(x - y) * 0.866, (x + y) * -0.42 - z * 0.82];

    for (const [t, set] of Object.entries(p.tools)) {
      for (const w of set.walls) {
        const z = p.layers[w[0]].z,
          pts = [];
        let x = w[2] / 100,
          y = w[3] / 100;

        pts.push(at(x, y, z));
        for (let i = 4; i < w.length; i += 2) {
          x += w[i] / 100;
          y += w[i + 1] / 100;
          pts.push(at(x, y, z));
        }

        for (const q of pts) {
          ext[0] = Math.min(ext[0], q[0]);
          ext[1] = Math.min(ext[1], q[1]);
          ext[2] = Math.max(ext[2], q[0]);
          ext[3] = Math.max(ext[3], q[1]);
        }

        paths.push([w[0], t, pts]);
      }
    }

    paths.sort((a, b) => a[0] - b[0]);
    const k = Math.min((size - 16) / (ext[2] - ext[0] || 1), (size - 16) / (ext[3] - ext[1] || 1)),
      dx = size / 2 - ((ext[0] + ext[2]) / 2) * k,
      dy = size / 2 - ((ext[1] + ext[3]) / 2) * k;
    const top = p.layers.length || 1;

    g.lineWidth = Math.max(1, 0.5 * k);
    for (const [l, t, pts] of paths) {
      const hex = heads[+t.slice(1)].hex,
        c = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)),
        f = 0.62 + (0.38 * l) / top;
      g.strokeStyle = `rgb(${c.map(v => Math.round((v + 14) * f)).join(',')})`;
      g.beginPath();
      pts.forEach((q, i) =>
        i ? g.lineTo(q[0] * k + dx, q[1] * k + dy) : g.moveTo(q[0] * k + dx, q[1] * k + dy)
      );
      g.stroke();
    }

    return new Promise(done => box.toBlob(done, 'image/png'));
  }

  function analysis(m) {
    const s = m.stats,
      by = arr => Object.fromEntries(s.used.map(t => ['T' + t, Math.round(arr[t] * 100) / 100])),
      grams = Math.round(s.total * 100) / 100,
      hex = s.used.map(t => m.heads[t].hex);

    return {
      bounds: { min: [...m.flat[0], 0], max: [...m.flat[1], s.height] },
      colour_changes: s.swaps
        ? { head_changes: s.swaps, tower_cost: null, tower_grams: null, tower_share: null }
        : null,
      commands: {},
      commands_capped: false,
      estimated_hours: s.hours,
      estimated_hours_source: 'slicer',
      filament_grams: grams,
      filament_grams_by_tool: by(s.grams),
      filament_grams_source: 'slicer',
      filament_mm: by(s.mm),
      footprint_mm: [
        Math.round((s.hi[0] - s.lo[0]) * 10) / 10,
        Math.round((s.hi[1] - s.lo[1]) * 10) / 10
      ],
      layer_heights: m.preview.layers.map(l => l.z),
      layer_table: m.segments.layer_table,
      layers: s.layers,
      lines: 0,
      meta: {
        estimated_hours: s.hours,
        filament_colours: hex,
        filament_grams: grams,
        filament_types: s.used.map(t => m.heads[t].material),
        layer_height: String(m.opts.layer),
        layers: s.layers,
        nozzle_diameter: '0.4,0.4,0.4,0.4',
        printer_model: 'Snapmaker U1',
        settings: {
          layer_height: String(m.opts.layer),
          wall_loops: String(m.opts.walls),
          sparse_infill_density: Math.round(m.opts.density * 100) + '%',
          top_shell_layers: String(m.opts.top),
          bottom_shell_layers: String(m.opts.bottom),
          printer_model: 'Snapmaker U1'
        }
      },
      nominal_motion_seconds: m.preview.timeline.seconds,
      nominal_motion_note:
        'Move lengths divided by requested speeds; excludes acceleration, heating, macros',
      objects: m.objects,
      preflight: m.preflight,
      toolpath: m.segments,
      tools_used: m.tools,
      travel_mm: 0
    };
  }

  /* ---- Confirm Print --------------------------------------------------------------------------------- */
  /* The recorded answer, made to agree with what the visitor has done since: a printer they stopped is free, one they started is busy, and a plate they
   * sliced is checked against the spools that printer has now. Null when the demo knows nothing about the file. */
  function confirm(pid, file) {
    const mine = made.get(file),
      rec = recorded('/api/print/confirm', {
        file: mine ? '3dbenchy_pla.gcode' : file,
        printer: pid
      });
    if (!rec || rec.status !== 200) return null;

    const b = clone(rec.body),
      st = tourState(pid) || {},
      busyNow = ['printing', 'paused', 'error'].includes(st.state),
      wasBusy = t => /^The printer is busy/.test(t);

    const busy = busyNow
      ? [
          st.state === 'error'
            ? 'The printer has stopped with an error. Clear it first'
            : `The printer is busy (${st.state} ${st.current_file || ''})`
        ]
      : [];
    let rest = b.blocking.filter(t => !wasBusy(t));

    if (mine) {
      const s = mine.stats,
        near = (a, c) =>
          [1, 3, 5].reduce(
            (d, i) =>
              d + Math.abs(parseInt(a.slice(i, i + 2), 16) - parseInt(c.slice(i, i + 2), 16)),
            0
          ) < 60;

      rest = mine.preflight.errors.map(e => e.message);
      b.filament = s.used.map(t => {
        const want = mine.heads[t],
          head = (st.toolheads || {})['T' + t] || {},
          hex = head.filament_color_hex || '#888888',
          material = head.filament_material || null,
          name = head.filament_color_name || hex,
          same = near(want.hex, hex);
        const wrong = Boolean(
          material && want.material && material.toUpperCase() !== want.material.toUpperCase()
        );

        if (!same)
          rest.push(
            `T${t} has ${name} loaded, but the file was sliced for ${want.hex.toUpperCase()}`
          );
        if (wrong) rest.push(`T${t} has ${material} loaded, but the file needs ${want.material}`);

        return {
          expected_hex: want.hex.toUpperCase(),
          expected_material: want.material,
          expected_name: null,
          grams: Math.round(s.grams[t] * 100) / 100,
          loaded_hex: hex,
          loaded_name: name,
          ...(wrong ? { loaded_material: material, material_mismatch: true } : {}),
          status: same ? 'match' : 'mismatch',
          toolhead: 'T' + t
        };
      });

      const grams = Math.round(s.total * 100) / 100,
        hours = Math.round(s.hours * 1000) / 1000,
        was = b.cost || {},
        per = was.filament_grams ? was.material_cost / was.filament_grams : 0,
        power = was.duration_hours ? was.energy_cost / was.duration_hours : 0;

      b.cost = {
        ...was,
        duration_hours: hours,
        filament_grams: grams,
        material_cost: Math.round(per * grams * 100) / 100,
        energy_cost: Math.round(power * hours * 100) / 100,
        total_cost: Math.round((per * grams + power * hours) * 100) / 100
      };
      Object.assign(b, {
        filename: file,
        estimated_hours: hours,
        filament_grams: grams,
        layers: s.layers,
        preflight: mine.preflight,
        colour_changes: s.swaps
          ? { head_changes: s.swaps, tower_cost: null, tower_grams: null, tower_share: null }
          : null,
        nozzles: s.used.map(t => ({
          fitted: 0.4,
          layer_height: null,
          sliced_for: 0.4,
          toolhead: 'T' + t
        })),
        spools: s.used.map(t => ({
          grams_needed: Math.round(s.grams[t] * 100) / 100,
          status: 'no_spool',
          toolhead: 'T' + t
        })),
        info: b.info.filter(t => !/^T\d:/.test(t)),
        bed_check: null,
        job: {
          estimated_hours: hours,
          filament_grams: grams,
          footprint_mm: [Math.round(s.hi[0] - s.lo[0]), Math.round(s.hi[1] - s.lo[1])],
          layers: s.layers,
          material: mine.heads[s.used[0]].material,
          objects: mine.objects,
          required_filament: s.used.map(t => ({
            expected_color_hex: mine.heads[t].hex.toUpperCase(),
            expected_color_name: mine.heads[t].hex,
            expected_material: mine.heads[t].material,
            toolhead: 'T' + t
          }))
        }
      });

      b.commands = { ...b.commands, used: 5 };
    }

    const all = busy.concat(rest),
      soft = (b.health.deductions || []).filter(
        d => !/^Held below|^Wrong (material|colou?r)/.test(d.reason)
      ),
      lost = soft.reduce((n, d) => n - d.points, 0);
    const score = all.length ? Math.min(54, 100 - lost) : 100 - lost;

    if (all.length && 100 - lost > 54)
      soft.push({
        points: score - (100 - lost),
        reason: `Held below fair while Confirm Print would refuse: ${all[0]}`
      });

    const over = !busy.length && rest.length > 0 && !(mine && mine.preflight.errors.length);

    return {
      ...b,
      blocking: all,
      hard: busy,
      can_override: over,
      verdict: all.length
        ? 'blocked'
        : (b.warnings || []).length
          ? b.verdict === 'blocked'
            ? 'warning'
            : b.verdict
          : 'clear',
      printer_state: st.state,
      head_map: {
        ...b.head_map,
        can_change: !busyNow,
        why: busyNow ? b.head_map.why || 'The printer is busy with a print.' : null
      },
      fixes: (busyNow ? [{ kind: 'queue', label: 'Add it to the queue' }] : []).concat(
        b.fixes.filter(x => x.kind !== 'queue' && (x.kind !== 'loaded' || rest.length)),
        mine && rest.length && !b.fixes.some(x => x.kind === 'loaded')
          ? [{ kind: 'loaded', label: 'See what is loaded' }]
          : []
      ),
      health: {
        ...b.health,
        band: all.length ? 'blocked' : 'good',
        blocked: all.length > 0,
        blocking: all,
        deductions: soft,
        score
      }
    };
  }

  /* A practice printer that can take a print now: the one on screen when it is idle, else another, and the visitor is told which. */
  function freePrinter() {
    const free = pid =>
        ['ready', 'standby', 'complete', 'cancelled'].includes((tourState(pid) || {}).state) &&
        !(tourState(pid) || {}).link_lost,
      now = currentPrinter || tour.rec.default_printer,
      name = pid => (tourState(pid) || {}).printer_name || pid;

    if (free(now)) return;
    const other = tour.rec.printers.find(free);
    if (!other || !window.Workshop || !Workshop.selectPrinter) return;
    Workshop.selectPrinter(other, null, true);
    toast(
      I18n.t('{busy} is printing, so this goes to {free}.', { busy: name(now), free: name(other) }),
      'info',
      6000
    );
  }

  /* The first visit to the Slicer starts with a boat on the plate, so there is something to turn, scale and slice. */
  let started = false;

  function firstModel(tab) {
    if (started || tab !== 'slicer') return;
    started = true;
    let tries = 0;
    const wait = setInterval(() => {
      if (!window.SL || !SL.state || !SL.state.model || !SL.openFromLibrary || !SL.state.view) {
        if (++tries > 60) clearInterval(wait);
        return;
      }
      clearInterval(wait);
      if (SL.settings && SL.settings.refresh) SL.settings.refresh(); // a link straight to the Slicer asked for its engine before this file was here
      if (!SL.state.model.objects.length) SL.openFromLibrary('3dbenchy.stl');
    }, 200);
  }

  window.addEventListener('dv-tab', e => firstModel(e.detail.tab));
  const showing = document.querySelector('.tab-panel:not([hidden])');
  if (showing) firstModel(showing.id.replace('tab-', ''));

  /* ---- what the Slicer sends ------------------------------------------------------------------------- */
  function post(path, body) {
    if (path === '/api/slicer/working') {
      setup = body || {};
      return tourReply({ profile_id: PROFILE, warnings: [] });
    }
    if (path === '/api/slicer/working/sync-heads')
      return tourReply({ ok: true, words: 'The heads show what the practice printer has loaded.' });
    if (path === '/api/slicer/check') return tourReply({ ok: true });
    if (path === '/api/slicer/slice') return start();
    if (/^\/api\/slicer\/jobs\/[^/]+\/cancel$/.test(path)) {
      if (worker) {
        worker.terminate();
        worker = null;
      }
      if (job && job.status === 'running')
        Object.assign(job, { status: 'cancelled', step: 'Cancelled' });
      return tourReply(job || {});
    }

    return null;
  }

  return {
    get,
    post,
    take,
    freePrinter,
    confirm,
    made,
    why: WHY,
    text: async name => (made.has(name) ? made.get(name).blob.text() : null)
  };
})();

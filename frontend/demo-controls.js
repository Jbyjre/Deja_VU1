/* The online demo's "You run it" bar: a print as something you play, drag and speed up, spools you can swap, and trouble you can cause.
 * Only the public demo loads it (app-demo.js loadDemoParts). It changes what the recording says about a practice printer and nothing else;
 * the words the app shows for each trouble are the real server's, recorded by tools/online-demo/record.py. */
window.DemoDeck = (() => {
  'use strict';
  const SPEEDS = [
    [1, '1×'],
    [12, '12×'],
    [120, '120×']
  ];
  const PRINTS = [
    ['hex_coaster_three_colour.gcode', 'Three-colour coaster'],
    ['3dbenchy_pla.gcode', 'A Benchy'],
    ['benchy_gear_vase_skip_one.gcode', 'Benchy, gear and vase']
  ];

  /* Which head prints each boat: one colour up to the deck (layer 75), the other above it. */
  const PLANS = {
    'two_benchies_two_colours.gcode': [
      ['T0', 'T1', 75],
      ['T1', 'T0', 75]
    ]
  };
  const TROUBLE = {
    runout: {
      ask: 'Run out of filament',
      undo: 'Load a new spool',
      say: n => `${n} paused by itself. Press “What does this mean?” for Snapmaker’s own guide.`
    },
    jam: {
      ask: 'Jam the nozzle',
      undo: 'Clear it, start again',
      say: n => `${n}’s extruder stopped, so the print failed.`
    },
    network_drop: {
      ask: 'Unplug the Wi-Fi',
      undo: 'Plug it back in',
      say: n => `No answer from ${n}. What you see is the last reading, and it says how old it is.`
    }
  };
  const NAMES_KEY = 'dejavu1.demo.names',
    EVENTS_FROM = 9000000;
  const events = [],
    previews = new Map();
  let names = {},
    bar = null,
    pop = null,
    dragging = false,
    told = '';
  let chosen = false; // the visitor folded or opened the bar by hand

  try {
    names = JSON.parse(sessionStorage.getItem(NAMES_KEY) || '{}');
  } catch (_) {
    /* private window: names last until the page closes */
  }

  const now = () => Date.now();

  const pidNow = () =>
    typeof currentPrinter !== 'undefined' &&
    currentPrinter &&
    tour.rec.printers.includes(currentPrinter)
      ? currentPrinter
      : tour.rec.default_printer;

  const simOf = pid => tour.sim.printers[pid];
  const nameOf = pid => names[pid] || (tour.rec.frames[0].state[pid] || {}).printer_name || pid;
  const spools = () => tour.rec.spools || [];

  const refresh = () => {
    if (window.Workshop && Workshop.refreshPrinter) Workshop.refreshPrinter();
    draw();
  };

  /* ---- what the visitor set, laid over the recording ------------------------------------------------ */
  function previewOf(file) {
    if (!file) return null;
    if (!previews.has(file)) {
      previews.set(file, null);
      const key =
        tour.rec.get[
          tourKey(
            '/api/print/preview',
            new URLSearchParams({ printer: tour.rec.default_printer, file })
          )
        ];

      if (key !== undefined)
        tourBody(key).then(({ body }) => {
          if (body && body.layers) previews.set(file, body);
          draw();
        });
    }

    return previews.get(file);
  }

  const wants = file =>
    ((previewOf(file) || {}).file_colours || []).map(h => String(h).toLowerCase());

  /* Where the head is: round the outline of the part it is on, and on to the next part every few seconds. */
  function move(st, sim) {
    const layer = st.layer.current,
      left = (sim.objects || []).filter(o => !(sim.excluded || []).includes(o.name));
    const turn = Math.floor(now() / 4000),
      part = left.length ? left[turn % left.length] : null,
      plan = PLANS[sim.file];
    const box =
      part && part.polygon && part.polygon.length > 2
        ? part.polygon
        : [
            [100, 100],
            [170, 100],
            [170, 170],
            [100, 170]
          ];
    const sides = box.map((p, i) => {
      const q = box[(i + 1) % box.length];
      return [p, q, Math.hypot(q[0] - p[0], q[1] - p[1])];
    });
    let way = ((now() / 1000) * 55) % sides.reduce((t, s) => t + s[2], 0);
    const on =
        sides.find(s => {
          if (way <= s[2]) return true;
          way -= s[2];
          return false;
        }) || sides[0],
      f = on[2] ? Math.min(1, way / on[2]) : 0;

    st.toolhead_position = [
      on[0][0] + (on[1][0] - on[0][0]) * f,
      on[0][1] + (on[1][1] - on[0][1]) * f,
      Math.round(layer * 20) / 100
    ];
    if (st.objects) st.objects.current = part ? part.name : null;
    const which = part ? (sim.objects || []).indexOf(part) : 0;

    if (plan && plan[which])
      st.active_toolhead = layer <= plan[which][2] ? plan[which][0] : plan[which][1];
    else {
      const colour = (previewOf(sim.file) || {}).colour,
        band = colour && (colour.bands || []).find(b => layer >= b.from && layer <= b.to);
      if (band && band.tools.length) st.active_toolhead = band.tools[turn % band.tools.length];
    }

    Object.entries(st.toolheads || {}).forEach(([t, h]) => {
      if (t === st.active_toolhead) {
        h.status = 'active';
        h.target_temperature = 220;
        h.temperature = 219.4 + Math.sin(now() / 900) * 0.5;
      } else if (h.status === 'active') {
        h.status = 'docked';
        h.target_temperature = 150;
        h.temperature = 171;
      }
    });
  }

  function state(pid, plain) {
    const sim = simOf(pid),
      name = names[pid];
    if (!sim && !name) return plain;
    const st = JSON.parse(JSON.stringify(plain));
    if (name) st.printer_name = name;
    if (!sim) return st;
    if (st.state === 'printing' && sim.mode === 'printing' && sim.file) {
      move(st, sim);
      if (sim.began)
        st.bed_temperature =
          Math.round(Math.min(60, 24 + ((now() - sim.began) / 7000) * 36) * 10) / 10; // the plate warms up while you watch
      const left = Math.max(0, sim.totalHours * (1 - st.progress));
      st.eta = {
        ...(st.eta || {}),
        remaining_hours: left / (sim.speed > 1 ? sim.speed : 1),
        total_hours: sim.totalHours
      };
    }

    Object.entries(sim.spools || {}).forEach(([t, s]) => {
      const head = (st.toolheads || {})[t];
      if (head)
        Object.assign(head, {
          filament_color_hex: s.hex,
          filament_color_name: s.name,
          filament_material: s.material,
          tag: null,
          filament_loaded: true
        });
    });

    const bad = sim.trouble && (tour.rec.trouble[sim.trouble] || {})[pid];

    if (bad) {
      ['state', 'state_message', 'problem', 'problems', 'link_lost', 'link_lost_at'].forEach(k => {
        if (k in bad.state) st[k] = bad.state[k];
      });
      Object.entries(bad.state.toolheads || {}).forEach(([t, h]) => {
        if (h.status === 'error' && st.toolheads[t])
          Object.assign(st.toolheads[t], { status: 'error', filament_loaded: h.filament_loaded });
      });
      if (bad.state.link_lost) st.link_lost_at = sim.troubleAt;
    }

    return st;
  }

  function card(plain) {
    const sim = simOf(plain.id),
      out = { ...plain },
      name = nameOf(plain.id);
    if (sim && sim.trouble && (tour.rec.trouble[sim.trouble] || {})[plain.id]) {
      Object.assign(out, tour.rec.trouble[sim.trouble][plain.id].card);
      if (sim.troubleAt)
        out.alerts = (out.alerts || []).map(a => ({
          ...a,
          text: String(a.text).replace(
            /since \d\d:\d\d:\d\d/,
            `since ${sim.troubleAt.slice(11, 19)}`
          )
        }));
    }

    out.name = name;
    if (sim && sim.spools && out.docks) {
      out.docks = JSON.parse(JSON.stringify(out.docks));
      Object.entries(sim.spools).forEach(([t, s]) => {
        if (out.docks[t]) Object.assign(out.docks[t], { color: s.hex, name: s.name });
      });
    }

    return out;
  }

  /* What the colour checker says about each head of the file on the plate: the spool the visitor loaded, as the real sensor read it. */
  function checks(pid) {
    const st = tourState(pid),
      sim = simOf(pid) || {};

    return wants(st.current_file).map((hex, i) => {
      const t = `T${i}`,
        own = (sim.spools || {})[t],
        head = (st.toolheads || {})[t] || {};
      if (!own)
        return {
          toolhead: t,
          expected: hex,
          read: head.filament_color_hex,
          verdict: head.filament_color_hex === hex ? 'match' : 'mismatch',
          d: 0
        };

      const [d, verdict] = own.against[hex] || [99, 'mismatch'];

      return { toolhead: t, expected: hex, read: own.read, verdict, d, spool: own };
    });
  }

  const SAYS = {
    match: 'Loaded filament matches the print file.',
    close: 'Close to the file’s colour. Worth a second look.',
    mismatch: 'Wrong color loaded. This will not look right.'
  };

  async function answer(path, pid) {
    const sim = simOf(pid);
    if (sim && sim.trouble && ['/api/printer/problems', '/api/health'].includes(path)) {
      const hit =
        tour.rec.get[
          `trouble/${sim.trouble}/${tourKey(path, new URLSearchParams({ printer: pid }))}`
        ];
      return hit === undefined ? null : (await tourBody(hit)).body;
    }

    if (path !== '/api/colorcheck' || !tourState(pid).current_file) return null;
    const rec = tourAnswer(tourKey(path, new URLSearchParams({ printer: pid }))),
      rows = checks(pid);
    if (!rec || !rows.length) return null;
    const word = v => (rows.some(r => r.verdict === v) ? v : null);

    return {
      ...rec.body,
      filename: tourState(pid).current_file,
      overall: word('mismatch') || word('close') || 'match',
      checks: rows.map(r => ({
        toolhead: r.toolhead,
        verdict: r.verdict,
        distance: r.d,
        message: SAYS[r.verdict],
        expected_hex: r.expected,
        detected_hex: r.read,
        expected_name: '',
        detected_name: r.spool ? r.spool.name : '',
        expected_color_name: '',
        expected_material: 'PLA',
        confidence: 0.95
      }))
    };
  }

  function push(event) {
    events.push({
      ...event,
      id: EVENTS_FROM + events.length,
      time: new Date(now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19)
    });
  }

  /* ---- what the bar does --------------------------------------------------------------------------- */
  /* Take over a print the recording is showing, from exactly where it is. */
  function adopt(pid) {
    const live = tourState(pid),
      sim = tourSimFor(pid);
    if (sim.file && ['printing', 'paused'].includes(sim.mode)) return sim;
    if (!live.current_file) return null;
    const total =
      (live.eta && live.eta.total_hours) ||
      (live.print_duration_hours || 1) / Math.max(0.05, live.progress || 0.5);

    Object.assign(sim, {
      mode: 'printing',
      frozen: null,
      file: live.current_file,
      totalHours: total,
      doneBefore: live.progress * total,
      startedAt: now(),
      speed: 1,
      layers: live.layer.total,
      objects: live.objects ? live.objects.list : [],
      excluded: live.objects ? (live.objects.excluded || []).slice() : [],
      tool: live.active_toolhead
    });

    return sim;
  }

  const rebase = (sim, progress) => {
    sim.doneBefore = progress * sim.totalHours;
    sim.startedAt = now();
    sim.finishedLogged = false;
  };

  function scrub(pid, progress) {
    const sim = adopt(pid);
    if (!sim) return;
    rebase(sim, Math.min(0.999, Math.max(0, progress)));
    if (sim.mode === 'paused' && sim.frozen) {
      const layer = Math.max(1, Math.ceil(progress * sim.layers));
      Object.assign(sim.frozen, {
        progress,
        print_duration_hours: sim.doneBefore,
        layer: { current: layer, total: sim.layers }
      });
      sim.frozen.toolhead_position = [
        sim.frozen.toolhead_position[0],
        sim.frozen.toolhead_position[1],
        layer * 0.2
      ];
    }
  }

  function speed(pid, times) {
    const at = tourState(pid).progress,
      sim = adopt(pid);
    if (!sim) return;
    if (sim.mode === 'printing') rebase(sim, at);
    sim.speed = times;
  }

  async function start(pid, file) {
    const sim = tourSimFor(pid);
    const r = await tourControl('start', pid, { filename: file, confirmed: true, override: true });

    if (r && r.status >= 400) {
      toast((await r.json()).error || 'That did not start', 'warn');
      return;
    }
    sim.speed = 12;
    sim.began = now();
    push({
      type: 'print_event',
      event: 'started',
      printer: pid,
      printer_name: nameOf(pid),
      file,
      demo: true
    });
  }

  function trouble(pid, kind) {
    const rec = (tour.rec.trouble[kind] || {})[pid],
      before = JSON.parse(JSON.stringify(tourPlain(pid)));
    if (!rec) return;
    const sim = before.current_file ? adopt(pid) : tourSimFor(pid);

    if (before.current_file) {
      rebase(sim, before.progress);
      sim.frozen = before;
      sim.mode = 'paused';
    } else sim.frozen = before;

    sim.trouble = kind;
    sim.troubleAt = new Date(now() - new Date().getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 19);
    rec.events
      .filter(e => e.type !== 'queue')
      .forEach(e => push({ ...e, printer_name: nameOf(pid) }));
  }

  function fix(pid) {
    const sim = simOf(pid),
      kind = sim && sim.trouble;
    if (!kind) return;
    sim.trouble = null;
    sim.frozen = null;
    if (!sim.file) {
      delete tour.sim.printers[pid];
      return;
    }
    sim.mode = 'printing';
    rebase(sim, kind === 'jam' ? 0 : sim.doneBefore / sim.totalHours);
    if (kind === 'runout')
      push({
        type: 'print_event',
        event: 'resumed',
        printer: pid,
        printer_name: nameOf(pid),
        file: sim.file,
        demo: true
      });
  }

  function load(pid, head, spool) {
    const sim = adopt(pid) || tourSimFor(pid);
    sim.spools = { ...(sim.spools || {}) };
    if (spool) sim.spools[head] = spool;
    else delete sim.spools[head];
  }

  function reset() {
    tour.sim.printers = {};
    events.length = 0;
    told = '';
  }

  /* ---- drawing it ----------------------------------------------------------------------------------- */
  const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.2v13.6L19 12z"/></svg>';
  const PAUSE =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.6v14H7zM13.4 5H17v14h-3.6z"/></svg>';
  const reel = hex =>
    `<svg class="dk-reel" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="15" fill="#d9b98c"/><circle cx="16" cy="16" r="12.6" fill="${esc(hex)}"/><circle cx="16" cy="16" r="12.6" fill="none" stroke="rgba(0,0,0,.28)"/><circle cx="16" cy="16" r="9" fill="none" stroke="rgba(255,255,255,.28)"/><circle cx="16" cy="16" r="5.4" fill="#d9b98c"/><circle cx="16" cy="16" r="2.4" fill="#2a2f37"/></svg>`;

  function build() {
    if (bar) return;
    bar = document.createElement('section');
    bar.id = 'demo-deck';
    bar.className = 'dk';
    bar.setAttribute('aria-label', 'You run the practice printers');
    bar.innerHTML = `<p class="dk-say" role="status"></p>
      <div class="dk-row">
        <button type="button" class="dk-who" data-dk="who" aria-haspopup="true" aria-expanded="false"><b></b><span></span></button>
        <button type="button" class="dk-play" data-dk="play"></button>
        <label class="dk-track"><span class="dk-at"></span><input type="range" min="0" max="1000" step="1" aria-label="How far the print is. Drag it."></label>
        <div class="dk-speed" role="group" aria-label="Speed">${SPEEDS.map(([n, w]) => `<button type="button" data-dk-speed="${n}">${w}</button>`).join('')}</div>
        <div class="dk-heads" role="group" aria-label="Spools"></div>
        <button type="button" class="dk-break" data-dk="break" aria-haspopup="true" aria-expanded="false">Break something</button>
        <button type="button" class="dk-min" data-dk="min" aria-label="Hide the controls" title="Hide the controls"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9.5l6 6 6-6"/></svg></button>
      </div>`;
    document.body.append(bar);
    const range = bar.querySelector('input');
    let queued = false;

    range.addEventListener('pointerdown', () => {
      dragging = true;
    });
    addEventListener('pointerup', () => {
      dragging = false;
    });
    range.addEventListener('input', () => {
      scrub(pidNow(), range.value / 1000);
      paint(tourState(pidNow()));
      if (queued) return;
      queued = true;
      setTimeout(() => {
        queued = false;
        if (window.Workshop && Workshop.refreshPrinter) Workshop.refreshPrinter();
      }, 90);
    });

    bar.addEventListener('click', onClick);
    document.addEventListener('click', e => {
      if (pop && !e.target.closest('#demo-deck')) shut();
    });
    bar.addEventListener('keydown', e => {
      if (e.key === 'Escape' && pop) {
        const by = pop.by;
        shut();
        if (by) by.focus();
      }
    });

    document.documentElement.classList.add('has-deck');
    setInterval(() => {
      if (!document.hidden && !dragging) draw();
    }, 500);

    // Open on the Printer screen, where the print is; a small pill on every other screen and on a phone, until the visitor folds it either way.
    const small = matchMedia('(max-width: 980px)').matches;

    const tidy = tab => {
      bar.hidden = tab === 'slicer';
      if (!chosen) fold(small || tab !== 'control');
    }; // the Slicer has a bar of its own there

    window.addEventListener('dv-tab', e => tidy(e.detail.tab));
    const showing = document.querySelector('.tab-panel:not([hidden])');

    tidy(showing ? showing.id.replace('tab-', '') : 'control');
    setTimeout(() => {
      bar.dataset.used = '1';
      draw();
    }, 20000);
    draw();
  }

  function fold(min) {
    const b = bar.querySelector('[data-dk=min]');
    bar.classList.toggle('is-min', min);
    shut();
    b.title = min ? 'Show the controls' : 'Hide the controls';
    b.setAttribute('aria-label', b.title);
    document.documentElement.classList.toggle('has-deck', !min);
  }

  function shut() {
    if (!pop) return;
    if (pop.by && document.contains(pop.by)) pop.by.setAttribute('aria-expanded', 'false');
    pop.el.remove();
    pop = null;
  }

  function open(by, html, kind) {
    const same = pop && pop.kind === kind;
    shut();
    if (same) return;
    const el = document.createElement('div');

    el.className = `dk-pop dk-pop-${kind.split(':')[0]}`;
    el.innerHTML = html;
    bar.append(el);
    const b = by.getBoundingClientRect(),
      r = bar.getBoundingClientRect(),
      w = el.offsetWidth;

    el.style.left = `${Math.max(0, Math.min(r.width - w, b.left - r.left + b.width / 2 - w / 2))}px`;
    by.setAttribute('aria-expanded', 'true');
    pop = { el, by, kind };
    const first = el.querySelector('button, input');
    if (first) first.focus({ preventScroll: true });
  }

  function onClick(e) {
    const pid = pidNow(),
      b = e.target.closest('button');
    if (!b) return;
    const d = b.dataset;

    if (d.dkSpeed) {
      speed(pid, +d.dkSpeed);
      refresh();
      return;
    }

    if (d.dkHead) {
      openSpools(b, pid, d.dkHead);
      return;
    }
    if (d.dkSpool) {
      load(pid, d.dkOn, spools().find(s => s.id === d.dkSpool) || null);
      shut();
      told = d.dkOn;
      refresh();
      again();
      return;
    }

    if (d.dkPrint) {
      shut();
      start(pid, d.dkPrint).then(refresh);
      return;
    }

    if (d.dkTrouble) {
      shut();
      trouble(pid, d.dkTrouble);
      refresh();
      return;
    }

    if (d.dkFix) {
      fix(pid);
      refresh();
      return;
    }

    if (d.dkPrinter) {
      shut();
      pick(d.dkPrinter);
      return;
    }

    if (d.dk === 'who' && bar.classList.contains('is-min')) {
      bar.querySelector('[data-dk=min]').click();
      return;
    }
    if (d.dk === 'who') openWho(b);
    if (d.dk === 'break')
      open(
        b,
        `<p>Go on, it’s a practice printer.</p>${Object.entries(TROUBLE)
          .filter(
            ([k]) =>
              (tour.rec.trouble[k] || {})[pid] &&
              (k === 'network_drop' || tourState(pid).state === 'printing')
          )
          .map(([k, t]) => `<button type="button" data-dk-trouble="${k}">${t.ask}</button>`)
          .join('')}`,
        'break'
      );

    if (d.dk === 'reset') {
      shut();
      reset();
      refresh();
      again();
    }

    if (d.dk === 'min') {
      chosen = true;
      fold(!bar.classList.contains('is-min'));
      return;
    }

    if (d.dk === 'play') {
      const st = tourState(pid);
      if (st.state === 'printing') tourControl('pause', pid, {}).then(refresh);
      else if (st.state === 'paused') tourControl('resume', pid, {}).then(refresh);
      else
        open(
          b,
          `<p>Print something</p>${PRINTS.map(([f, w]) => `<button type="button" data-dk-print="${esc(f)}"><img src="demo/thumbs/${encodeURIComponent(f)}.png" alt="" width="44" height="44">${esc(w)}</button>`).join('')}`,
          'print'
        );
    }
  }

  const again = () => {
    if (typeof loadColorCheck === 'function') loadColorCheck();
  };

  function pick(pid) {
    if (window.Workshop && Workshop.selectPrinter) Workshop.selectPrinter(pid, null, true); // stay on the screen the visitor is on
    setTimeout(refresh, 60);
  }

  function openWho(b) {
    const pid = pidNow();
    open(
      b,
      `<p>Your printers</p>${tour.rec.printers.map(p => `<button type="button" data-dk-printer="${esc(p)}"${p === pid ? ' aria-current="true"' : ''}><b>${esc(nameOf(p))}</b><span>${esc(doing(tourState(p)))}</span></button>`).join('')}
      <label>Call this one <input type="text" maxlength="24" value="${esc(nameOf(pid))}" autocomplete="off"></label><button type="button" class="dk-quiet" data-dk="reset">Put everything back</button>`,
      'who'
    );
    const field = pop && pop.el.querySelector('input');

    if (field)
      field.addEventListener('input', () => {
        names[pid] = field.value.trim().slice(0, 24);
        if (!names[pid]) delete names[pid];
        try {
          sessionStorage.setItem(NAMES_KEY, JSON.stringify(names));
        } catch (_) {
          /* private window */
        }

        refresh();
      });
  }

  function openSpools(b, pid, head) {
    const want = wants(tourState(pid).current_file)[+head.slice(1)],
      own = ((simOf(pid) || {}).spools || {})[head];
    open(
      b,
      `<p>${want ? `The file wants <i style="background:${esc(want)}"></i> here. Load what you like.` : `Load a spool on ${head}`}</p><div class="dk-shelf">
      <button type="button" data-dk-spool="none" data-dk-on="${head}"${own ? '' : ' aria-current="true"'}>${reel(plainHead(pid, head))}<span>As it was</span></button>
      ${spools()
        .map(
          s =>
            `<button type="button" data-dk-spool="${esc(s.id)}" data-dk-on="${head}"${own && own.id === s.id ? ' aria-current="true"' : ''}>${reel(s.hex)}<span>${esc(s.name)}</span></button>`
        )
        .join('')}</div>
      <p class="dk-note">These are real spools. The reading is what the real sensor saw. <a href="benchmark.html">How it did</a></p>`,
      `spool:${head}`
    );
  }

  const plainHead = (pid, head) =>
    ((tourPlain(pid).toolheads || {})[head] || {}).filament_color_hex || '#888888';

  const doing = st =>
    st.link_lost
      ? 'Not answering'
      : {
          printing: `Printing, ${Math.round(st.progress * 100)} %`,
          paused: 'Paused',
          ready: 'Ready',
          complete: 'Finished',
          error: 'Stopped'
        }[st.state] || st.state;

  function sentence(pid, st) {
    const sim = simOf(pid) || {},
      name = nameOf(pid);
    if (sim.trouble)
      return [
        TROUBLE[sim.trouble].say(name),
        `<button type="button" data-dk-fix="1">${TROUBLE[sim.trouble].undo}</button>`,
        'bad'
      ];

    const rows = checks(pid),
      look =
        rows.find(r => r.toolhead === told && r.spool) ||
        rows.find(r => r.verdict === 'mismatch' && r.spool);

    if (look && st.current_file) {
      const sw = h => `<i style="background:${esc(h)}"></i>`,
        core = `The file wants ${sw(look.expected)} on ${look.toolhead}, the checker sees ${sw(look.read)}.`;
      if (look.verdict === 'mismatch')
        return [
          `${core} <b>Wrong spool.</b> Before a start, Confirm Print would tell you.`,
          '',
          'bad'
        ];

      if (look.verdict === 'close')
        return [`${core} <b>Close.</b> It would ask you to look again.`, '', ''];
      return [`${core} <b>That’s a match.</b>`, '', ''];
    }

    if (st.state === 'complete') return [`${name} is done. Press play for the next one.`, '', ''];
    if (!bar.dataset.used)
      return ['You run this. Drag the print, swap a spool, break something.', '', ''];

    return ['', '', ''];
  }

  function paint(st) {
    const at = Math.round((st.progress || 0) * 1000),
      range = bar.querySelector('input[type=range]'),
      busy = ['printing', 'paused'].includes(st.state) || !!st.current_file;
    if (!dragging) range.value = at;
    range.disabled = !busy;
    range.style.setProperty('--at', `${at / 10}%`);
    bar.querySelector('.dk-at').textContent = busy
      ? `${Math.floor(at / 10)} %, layer ${st.layer.current} of ${st.layer.total}`
      : 'Nothing on the plate';
  }

  function draw() {
    if (!bar || !tour.on) return;
    const pid = pidNow(),
      st = tourState(pid),
      sim = simOf(pid) || {};
    if (Object.keys(tour.sim.printers).length) bar.dataset.used = '1';

    const put = (el, html) => {
      if (el.dataset.was !== html) {
        el.dataset.was = html;
        el.innerHTML = html;
      }
    };

    put(bar.querySelector('.dk-who b'), esc(nameOf(pid)));
    put(bar.querySelector('.dk-who span'), esc(doing(st)));
    const play = bar.querySelector('.dk-play'),
      running = st.state === 'printing' && !st.link_lost;

    put(play, running ? PAUSE : PLAY);
    play.disabled = !!sim.trouble;
    play.setAttribute(
      'aria-label',
      running ? 'Pause the print' : st.state === 'paused' ? 'Carry on' : 'Print something'
    );
    play.title = play.getAttribute('aria-label');
    const times = sim.file && sim.mode === 'printing' ? sim.speed || 12 : 1;

    bar.querySelectorAll('[data-dk-speed]').forEach(b => {
      b.setAttribute('aria-pressed', String(+b.dataset.dkSpeed === times));
      b.disabled = !st.current_file || !!sim.trouble;
    });
    const rows = checks(pid);

    put(
      bar.querySelector('.dk-heads'),
      Object.entries(st.toolheads || {})
        .slice(0, 4)
        .map(([t, h]) => {
          const row = rows.find(r => r.toolhead === t && r.spool),
            bad = row && row.verdict !== 'match';
          return `<button type="button" data-dk-head="${esc(t)}" class="${bad ? `is-${row.verdict}` : ''}" aria-haspopup="true" aria-label="${esc(t)}: ${esc(h.filament_color_name || 'empty')}. Change the spool." title="Change the spool on ${esc(t)}">${reel(h.filament_color_hex || '#888888')}<span>${esc(t)}</span></button>`;
        })
        .join('')
    );
    bar.querySelector('[data-dk=break]').disabled = !!sim.trouble;
    const [text, button, tone] = sentence(pid, st),
      say = bar.querySelector('.dk-say');

    put(say, text ? `<span>${text}</span>${button}` : '');
    say.className = `dk-say${tone ? ` is-${tone}` : ''}`;
    paint(st);
  }

  const ready = () => {
    // After the opening scene, so nothing competes with it.
    const root = document.documentElement,
      timer = setInterval(() => {
        if (
          root.classList.contains('intro-pending') ||
          root.classList.contains('demo-boot') ||
          $('intro')
        )
          return;

        clearInterval(timer);
        build();
      }, 200);
  };

  ready();

  return {
    state,
    card,
    answer,
    events: since => events.filter(e => e.id > since),
    start,
    trouble,
    fix,
    scrub,
    speed,
    load,
    reset,
    wrong: pid => checks(pid).some(r => r.verdict === 'mismatch'),
    shown: () => !!bar
  };
})();

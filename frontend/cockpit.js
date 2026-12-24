/* cockpit.js: the Printer screen as a stage with glance tiles around it and sheets that open from them.
 *
 * The printer in 3D is the room: it fills the window behind the sidebar and the toolbar, and everything else floats in it as glass. The heads, the
 * bed and the chamber carry their own temperatures (tags drawn on the machine by twin3d.js); a card top left says how the print stands, the camera
 * is a window top right, and a dock of buttons along the bottom opens the rest. Nothing scrolls: a press opens a sheet (deck.js) with the deep
 * controls. A sheet is made smart by what it brings along: Move, Extrude, Tune and the printer's buttons dock the 3D
 * printer and the camera beside the controls, so the effect of every press is in view.
 *
 * The cards that already exist (#pp-move, #pp-heaters, #pp-extrude and the rest) are moved, not rebuilt. The twin and the camera are one
 * shared instance each: a sheet that wants them takes them from the stage and the camera tile and hands them back when it closes.
 *
 * Halt (strip.js owns what it does) sits on the stage, and only here: it is on screen while you are looking at the printer, and not on
 * Overview, in the Slicer or anywhere else. The twin turns by itself while the Printer screen is open and stops under the pointer.
 */
(() => {
  const $ = id => document.getElementById(id);
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const SAFE_HEX = /^#[0-9a-f]{6}$/i;
  const ICON = {
    move: 'M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3',
    extrude: 'M12 3v9M8 8l4 4 4-4M7 15h10M9 18h6M10.5 21h3',
    temps: 'M10 14.5V5a2 2 0 1 1 4 0v9.5a4 4 0 1 1-4 0zM12 9v7',
    fans: 'M12 12m-1.5 0a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M12 10.5C12 6 14 4 16.5 5c2 .9 1 4.5-4.5 5.5M13.5 12c4.5 0 6.5 2 5.5 4.5-.9 2-4.5 1-5.5-4.5M12 13.5c0 4.5-2 6.5-4.5 5.5-2-.9-1-4.5 4.5-5.5M10.5 12c-4.5 0-6.5-2-5.5-4.5.9-2 4.5-1 5.5 4.5',
    mesh: 'M4 8l8-4 8 4-8 4zM4 12l8 4 8-4M4 16l8 4 8-4',
    heads: 'M8 4h8v5l-2.5 3h-3L8 9zM12 12v5M10.5 20l1.5-3 1.5 3',
    calibrate: 'M12 3v3M12 18v3M3 12h3M18 12h3M12 9a3 3 0 100 6 3 3 0 000-6z',
    layer: 'M4 7h16M4 7l2-3h12l2 3M4 7v10h16V7M8 13l3 3 5-6',
    box: 'M4 12a8 8 0 1 0 2.6-5.9M4 4v4.5h4.5M12 8v4.5l3 2',
    macros: 'M5 5h6v6H5zM13 5h6v6h-6zM5 13h6v6H5zM16 13v6M13 16h6',
    console: 'M4 5h16v14H4zM7.5 10l3 2.5-3 2.5M12.5 15h4',
    print: 'M7 4h10v5H7zM5 9h14v8h-3v3H8v-3H5zM8 14h8',
    tune: 'M5 6h14M5 12h14M5 18h14M9 4v4M15 10v4M8 16v4',
    camera: 'M4 8h3l1.5-2h7L17 8h3v11H4zM12 17a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z',
    twin: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5'
  };

  /* What each sheet holds (main) and what it brings in beside it (side), by card id. */
  // prettier-ignore
  const SHEETS = {
    twin: { title: 'Digital twin', main: ['twin-card'], side: [], icon: ICON.twin },
    job: { title: 'This print', main: ['cp-job', 'ctrl-plate'], side: ['twin-card', 'pp-camera-card'], icon: ICON.print },
    temps: { title: 'Temperatures', main: ['pp-heaters'], side: ['pp-camera-card'], icon: ICON.temps },
    move: { title: 'Move', main: ['pp-move'], side: ['twin-card', 'pp-camera-card'], icon: ICON.move },
    extrude: { title: 'Extrude and load', main: ['pp-extrude'], side: ['twin-card', 'pp-camera-card'], icon: ICON.extrude },
    tune: { title: 'Tune', main: ['pp-tune'], side: ['twin-card', 'pp-camera-card'], icon: ICON.tune },
    outputs: { title: 'Fans, lights and sensors', main: ['pp-outputs'], side: ['pp-camera-card'], icon: ICON.fans },
    mesh: { title: 'Bed mesh', main: ['pp-mesh'], side: ['twin-card'], icon: ICON.mesh },
    heads: { title: 'Head care', main: ['pp-heads'], side: ['twin-card'], icon: ICON.heads },
    calibrate: { title: 'Calibrate', main: ['pp-calibrate'], side: ['twin-card'], icon: ICON.calibrate },
    layer: { title: 'First layer check', main: ['pp-layer'], side: ['pp-camera-card', 'twin-card'], icon: ICON.layer },
    box: { title: 'Black box', main: ['pp-box'], side: [], icon: ICON.box },
    macros: { title: "Printer's own buttons", main: ['pp-macros'], side: ['twin-card', 'pp-camera-card'], icon: ICON.macros },
    console: { title: 'G-code console', main: ['pp-console'], side: ['pp-camera-card'], icon: ICON.console },
    print: { title: 'Print a file', main: ['pp-print'], side: [], icon: ICON.print },
    camera: { title: 'Camera', main: ['pp-camera-card'], side: [], icon: ICON.camera },
  };
  const DOCK = [
    ['temps', 'Temperatures'],
    ['move', 'Move'],
    ['extrude', 'Extrude'],
    ['outputs', 'Fans & lights'],
    ['mesh', 'Bed mesh'],
    ['layer', 'First layer', 'layer_check'],
    ['box', 'Black box', 'black_box'],
    ['heads', 'Head care', 'maintenance'],
    ['calibrate', 'Calibrate'],
    ['macros', 'Buttons'],
    ['console', 'Console'],
    ['print', 'Print']
  ];
  const svg = d =>
    `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;

  let grid = null,
    deck = null,
    state = null;

  const setText = (el, text) => {
    if (el && el.textContent !== text) el.textContent = text;
  };

  const temp = v =>
    v == null || !isFinite(v)
      ? '—'
      : typeof formatTemp === 'function'
        ? formatTemp(v)
        : `${Math.round(v)}°`;

  const hex = v => (typeof v === 'string' && SAFE_HEX.test(v) ? v : '');

  const words = h => {
    const m = Math.max(0, Math.round(h * 60));
    return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
  };

  /* ---- building the screen ---- */
  function build() {
    const panel = $('tab-control');
    if (!panel || panel.dataset.cockpit) return;
    panel.dataset.cockpit = '1';
    const put =
      window.Panes && Panes.put
        ? Panes.put
        : (id, into) => {
            const el = $(id);
            if (el && into) into.append(el);
          };

    grid = document.createElement('div');
    grid.className = 'cockpit cp';
    grid.id = 'cockpit';
    grid.innerHTML = `
      <div class="cp-hold" id="cp-hold" aria-hidden="true"></div>
      <section class="stage cp-stage" id="p-stage" aria-label="The printer in 3D"></section>
      <div class="cp-top" id="cp-top">
        <div class="cp-who" id="cp-who"></div>
        <div class="cp-halt" id="cp-halt"><p class="cp-halted" id="strip-halted" role="status" hidden></p>
          <button class="halt" id="strip-halt" type="button" disabled aria-label="Halt the selected printer: stops every motor and heater at once"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 3h8l5 5v8l-5 5H8l-5-5V8z"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7"/></svg><span class="halt-word">Halt</span><kbd class="halt-key" aria-hidden="true"></kbd></button></div>
      </div>
      <aside class="cp-left" id="cp-left" aria-label="The print">
        <div class="tile tile-job" id="tile-job">
          <button type="button" class="tile-main" id="tile-job-open" data-open="job" aria-haspopup="dialog"><span class="tile-h">This print</span><span class="tile-body" id="tile-job-body"></span></button>
          <button type="button" class="tile-tune" id="tile-tune" data-open="tune" aria-haspopup="dialog"><span class="sr-only">Tune </span><span class="tile-body" id="tile-tune-body"></span></button>
        </div>
        <div class="cp-saved" id="cp-saved" hidden></div>
      </aside>
      <aside class="cp-right" id="cp-right" aria-label="The camera">
        <div class="tile tile-cam" id="tile-cam"><button type="button" class="tile-cam-grip" id="cp-cam-grip" aria-label="Move the camera window: drag it, or use the arrow keys. Home puts it back." title="Move the camera window (double-click puts it back)"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path d="M9 5h.01M15 5h.01M9 12h.01M15 12h.01M9 19h.01M15 19h.01"/></svg></button><button type="button" class="tile-cam-open" data-open="camera" aria-haspopup="dialog"><span class="tile-h">Camera</span><span class="tile-more">Open large</span></button><div class="tile-cam-slot" id="cp-cam-slot" data-open="camera" data-open-only="plain"></div></div>
      </aside>
      <button type="button" class="cp-twin-open" id="twin-open" data-open="twin">Press the printer to open it</button>
      <nav class="cp-dock" id="cp-dock" aria-label="Printer controls">${DOCK.map(
        ([n, label, module]) =>
          `<button type="button" class="dk-btn" data-open="${n}" data-module-body="${module || 'printer_control'}" aria-haspopup="dialog" aria-label="${label}" title="${label}">${svg(SHEETS[n].icon)}<span>${label}</span></button>`
      ).join('')}</nav>`;
    const head = $('pp-head');

    if (head) head.after(grid);
    else panel.prepend(grid);

    // The tool palette keeps below the cards above it: say where they end (the palette's height is capped by it, cockpit.css).
    const left = $('cp-left');

    const clearBelowCards = () => {
      const top = grid.getBoundingClientRect().top;
      let end = 0;
      [...left.children].forEach(c => {
        if (!c.hidden) end = Math.max(end, c.getBoundingClientRect().bottom - top);
      });
      grid.style.setProperty('--cp-left-bottom', Math.ceil(end) + 'px');
    };

    if (window.ResizeObserver) new ResizeObserver(clearBelowCards).observe(left);
    window.addEventListener('resize', clearBelowCards);
    const hold = $('cp-hold'),
      stage = $('p-stage');

    // The state line (dot, name, state) moves out of the old head card; its buttons move into the "This print" sheet.
    const who = head && head.querySelector('.pp-who');
    if (who) $('cp-who').append(who);
    if (head) head.classList.add('cp-head-spent');

    // The panel the "This print" sheet shows; the old head's Pause, Cancel and Print buttons live in it.
    const job = document.createElement('section');

    job.className = 'card cp-job';
    job.id = 'cp-job';
    job.innerHTML =
      '<div class="cp-job-body" id="cp-job-body"></div><div class="cp-job-actions" id="cp-job-actions"></div>';
    hold.append(job);
    const actions = head && head.querySelector('.pp-actions');
    if (actions) $('cp-job-actions').append(actions);

    [
      'pp-heaters',
      'pp-move',
      'pp-extrude',
      'pp-tune',
      'pp-outputs',
      'pp-mesh',
      'pp-heads',
      'pp-layer',
      'pp-box',
      'pp-calibrate',
      'pp-macros',
      'pp-console',
      'pp-print',
      'ctrl-plate'
    ].forEach(id => put(id, hold));

    put('pp-camera-card', $('cp-cam-slot'));
    panel.querySelectorAll('.pp-stage, .pp-side, .grid-2').forEach(el => {
      if (!el.querySelector('.card')) el.remove();
    });
    panel.querySelectorAll(':scope > div[data-module-body]').forEach(el => {
      if (!el.children.length) el.remove();
    });

    deck = Deck.create({
      id: 'cp',
      root: grid,
      sheets: SHEETS,
      hold,
      always: ['pp-camera-card', 'twin-card'],
      skip: (o, e) => o.id === 'cp-cam-slot' && e.target.closest('button, a, input, select'),
      onOpen: name => {
        if (name === 'twin') spin(false);
        store.set('dejavu1.cockpit.hinted', '1');
        grid.classList.add('twin-hinted');
        paint(state);
      },
      onClose: () => autoSpin()
    });

    [...hold.children].forEach(c => c.id && deck.remember(c.id));
    deck.remember('pp-camera-card', $('cp-cam-slot'));
    deck.remember('twin-card', stage);
    if (window.Panes && Panes.dock) Panes.dock();
    stageGestures(stage);
    camMover();
    floatConsoleWiring();
  }

  /* The G-code console floats as a small window (float-pane.js) that can be pinned over every screen. Unpinned it shows on the
   * Printer screen only; Put back returns it to the holder its sheet takes it from. Floating is remembered, so a reload floats it again. */
  function floatConsole(focus) {
    const card = $('pp-console');
    if (!window.FloatPane || !card) return;
    if (deck && deck.isOpen()) deck.close();
    FloatPane.float('console', card, {
      title: 'G-code console',
      pin: true,
      screen: 'control',
      home: () => $('cp-hold'),
      width: 560,
      height: 440,
      minW: 340,
      minH: 240,
      at: clearOfHalt,
      focus
    });
  }

  /* A first float opens in the free space between the left cards and Halt with the camera, never over them (Halt is the emergency stop). */
  function clearOfHalt(area, width) {
    const edge = (id, side) => {
      const e = $(id);
      const r = e && e.getBoundingClientRect();
      return r && r.width ? r[side] : null;
    };

    const left = Math.max(edge('cp-left', 'right') || 0, 0) + 16;
    const right =
      Math.min(edge('strip-halt', 'left') || area.width, edge('tile-cam', 'left') || area.width) -
      16;
    const w = Math.max(340, Math.min(width, right - left));

    return { x: Math.round(left + Math.max(0, (right - left - w) / 2)), y: 84, w };
  }

  function floatConsoleWiring() {
    const b = $('gcode-float');
    if (b) b.addEventListener('click', () => floatConsole(true));
    if (window.FloatPane && FloatPane.wasOpen('console')) floatConsole(false);
  }

  /* The camera window can be dragged anywhere over the room by its grip (computer widths only; on a phone it is a card in the page).
   * Kept as fractions of the free room in this browser under the layout keys, so Settings › Reset layout puts it back too. */
  const CAM_KEY = 'dejavu1.layout.cockpit-cam';

  function camMover() {
    const box = $('cp-right'),
      grip = $('cp-cam-grip');
    if (!box || !grip) return;
    let pos = null,
      drag = null;

    try {
      pos = JSON.parse(localStorage.getItem(CAM_KEY) || 'null');
    } catch (e) {
      pos = null;
    }

    if (!pos || !isFinite(pos.x) || !isFinite(pos.y)) pos = null;
    const phone = () => matchMedia('(max-width: 720px)').matches;

    const room = () => {
      const g = grid.getBoundingClientRect();
      return { W: g.width, H: Math.min(g.height, innerHeight - g.top), left: g.left, top: g.top };
    };

    const place = () => {
      const moved = !!pos && !phone();
      grid.classList.toggle('cam-moved', moved);
      if (!moved) {
        box.style.left = box.style.top = box.style.right = '';
        return;
      }
      const r = room(),
        w = box.offsetWidth,
        h = box.offsetHeight;

      box.style.left = `${Math.round(8 + pos.x * Math.max(0, r.W - w - 16))}px`;
      box.style.top = `${Math.round(8 + pos.y * Math.max(0, r.H - h - 16))}px`;
      box.style.right = 'auto';
    };

    const moveTo = (left, top) => {
      const r = room(),
        w = box.offsetWidth,
        h = box.offsetHeight;
      pos = {
        x: Math.min(1, Math.max(0, (left - 8) / Math.max(1, r.W - w - 16))),
        y: Math.min(1, Math.max(0, (top - 8) / Math.max(1, r.H - h - 16)))
      };
      place();
    };

    const save = () => {
      try {
        if (pos) localStorage.setItem(CAM_KEY, JSON.stringify(pos));
        else localStorage.removeItem(CAM_KEY);
      } catch (e) {
        /* private window */
      }
    };

    const putBack = () => {
      pos = null;
      save();
      place();
    };

    grip.addEventListener('pointerdown', e => {
      if (e.button || phone()) return;
      const b = box.getBoundingClientRect(),
        r = room();

      drag = {
        dx: e.clientX - (b.left - r.left),
        dy: e.clientY - (b.top - r.top),
        id: e.pointerId
      };
      grid.classList.add('cam-dragging');
      try {
        grip.setPointerCapture(e.pointerId);
      } catch (_) {
        /* a synthetic pointer */
      }

      e.preventDefault();
    });

    grip.addEventListener('pointermove', e => {
      if (drag && e.pointerId === drag.id) moveTo(e.clientX - drag.dx, e.clientY - drag.dy);
    });

    const end = e => {
      if (!drag || e.pointerId !== drag.id) return;
      drag = null;
      grid.classList.remove('cam-dragging');
      save();
    };

    grip.addEventListener('pointerup', end);
    grip.addEventListener('pointercancel', end);
    grip.addEventListener('dblclick', putBack);
    grip.addEventListener('keydown', e => {
      if (phone()) return;
      if (e.key === 'Home') {
        e.preventDefault();
        putBack();
        return;
      }

      const step = e.shiftKey ? 48 : 12;
      const d = {
        ArrowLeft: [-step, 0],
        ArrowRight: [step, 0],
        ArrowUp: [0, -step],
        ArrowDown: [0, step]
      }[e.key];
      if (!d) return;
      e.preventDefault();
      e.stopPropagation();
      const b = box.getBoundingClientRect(),
        r = room();

      moveTo(b.left - r.left + d[0], b.top - r.top + d[1]);
      save();
    });

    window.addEventListener('resize', place);
    document.addEventListener('dv-layout-reset', () => {
      pos = null;
      place();
    });
    if (window.ResizeObserver) new ResizeObserver(place).observe(box);
    place();
  }

  /* A computer that draws 3D in software (no graphics acceleration): the twin turning by itself would keep the page busy all the time, so there
   * it stays still until it is moved. Read from the twin's own drawing context; decided once there is a canvas to ask. */
  let soft = null;

  function software() {
    if (soft !== null) return soft;
    const c = document.querySelector('#twin-model canvas');
    if (!c) return false;
    try {
      const gl = c.getContext('webgl2') || c.getContext('webgl');
      const info = gl && gl.getExtension('WEBGL_debug_renderer_info');
      soft = /swiftshader|llvmpipe|softpipe|software|basic render|microsoft basic/i.test(
        info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL) || '') : ''
      );
    } catch (e) {
      soft = false;
    }

    return soft;
  }

  /* ---- the stage: the twin turns by itself, stops under the pointer, and a press opens it ---- */
  let spunByUs = false,
    autoOn = false;

  const spinning = () => {
    const b = $('twin-spin');
    return !!b && b.getAttribute('aria-pressed') === 'true';
  };

  function spin(on) {
    const b = $('twin-spin');
    if (!b || reduced.matches || spinning() === on || (on && software())) return;
    b.click();
  }

  const open = (name, from) => {
    if (deck) deck.open(name, from);
  };

  const close = () => {
    if (deck) deck.close();
  };

  const isOpen = () => !!deck && deck.isOpen();
  const cardOpen = () => !!window.TwinTouch && TwinTouch.isOpen();

  function stageGestures(stage) {
    if (store.get('dejavu1.cockpit.hinted')) grid.classList.add('twin-hinted');
    let down = null;

    // Touching a part of the printer (a head, a spool, the bed, the chamber light, an object, or its tag) opens that part's card (twin-touch.js);
    // that card's "All temperatures" opens the sheet. A press on bare picture opens the twin's sheet, and a press that only closes a card does nothing more.
    stage.addEventListener('pointerdown', e => {
      down = { x: e.clientX, y: e.clientY, t: Date.now(), card: cardOpen() };
    });
    stage.addEventListener('pointerup', e => {
      if (
        !down ||
        isOpen() ||
        e.target.closest('button, a, input, select, summary, label, .tt-card')
      ) {
        down = null;
        return;
      }

      const still =
          Math.abs(e.clientX - down.x) < 5 &&
          Math.abs(e.clientY - down.y) < 5 &&
          Date.now() - down.t < 400,
        hadCard = down.card;

      down = null;
      if (!still) return;
      const tag = e.target.closest('.t3-tag');

      if (tag) {
        if (!window.TwinTouch) open('temps', tag);
        return;
      } // the tag's own click shows its card
      if (hadCard || (window.TwinTouch && TwinTouch.justShown())) return;
      if (e.target.closest('#twin-card')) open('twin', stage);
    });

    // The picture holds still while a hand is on it or a card is beside a part: a part that moves away from the pointer cannot be pressed.
    const hold = () => {
      if (!isOpen() && spinning()) {
        spunByUs = true;
        spin(false);
      }
    };

    const letGo = () => {
      if (
        spunByUs &&
        !isOpen() &&
        !cardOpen() &&
        !stage.matches(':hover') &&
        !stage.contains(document.activeElement)
      ) {
        spunByUs = false;
        spin(true);
      }
    };

    stage.addEventListener('pointerenter', hold);
    stage.addEventListener('pointerleave', letGo);
    stage.addEventListener('focusin', hold);
    stage.addEventListener('focusout', () => setTimeout(letGo, 0));
    document.addEventListener('dv-twin-touch', e => {
      if (e.detail && e.detail.open) hold();
      else letGo();
    });
    window.addEventListener('dv-tab', autoSpin);
    autoSpin();
  }

  // It turns only on the Printer screen: leaving it stops the turning this file started, so every other place stays still and cheap.
  function autoSpin() {
    if (document.body.dataset.tab !== 'control') {
      if (isOpen()) close();
      if (autoOn) {
        autoOn = false;
        spunByUs = false;
        spin(false);
      }

      return;
    }

    setTimeout(() => {
      const stage = $('p-stage');
      if (
        document.body.dataset.tab !== 'control' ||
        isOpen() ||
        cardOpen() ||
        (stage && (stage.matches(':hover') || stage.contains(document.activeElement))) ||
        spinning()
      )
        return;

      spin(true);
      autoOn = spinning();
    }, 900);
  }

  /* ---- the tiles ---- */
  const fill = (body, html) => {
    if (body && body.dataset.sig !== html) {
      body.dataset.sig = html;
      body.innerHTML = html;
    }
  };

  function paintTune(s) {
    const t = (s && s.tuning) || {};
    const pct = v => (v == null || !isFinite(v) ? '—' : `${Math.round(v * 100)}%`);
    fill(
      $('tile-tune-body'),
      s
        ? `<span class="tn"><i>Speed</i><b>${pct(t.speed_factor)}</b></span><span class="tn"><i>Flow</i><b>${pct(t.extrude_factor)}</b></span><span class="tn"><i>Part fan</i><b>${pct(t.part_fan)}</b></span>`
        : '<span class="tile-empty">Speed, flow and fan</span>'
    );
  }

  // The printer's own code for what is wrong (backend/printer_problems.py): one line and a button that opens its explanation (errorhelp.js).
  function problemStrip(s) {
    return s && s.problem && window.ErrorHelp ? ErrorHelp.strip(s.problem, s.printer_id) : '';
  }

  /* Resume took 13 to 26 s on a real U1 with nothing on screen (22 November 2026): the printer heats back up and cleans the nozzle first. The tile says what the
     printer reports while that happens, in its own figures: a head or the bed more than 8 degrees under its target. */
  function heatingParts(s) {
    const parts = [];
    Object.entries(s.toolheads || {}).forEach(([name, h]) => {
      if (
        h &&
        h.target_temperature > 0 &&
        h.temperature != null &&
        h.target_temperature - h.temperature > 8
      )
        parts.push(
          `head ${name} ${Math.round(h.temperature)} of ${Math.round(h.target_temperature)}°`
        );
    });

    if (s.bed_target > 0 && s.bed_temperature != null && s.bed_target - s.bed_temperature > 8)
      parts.push(`bed ${Math.round(s.bed_temperature)} of ${Math.round(s.bed_target)}°`);

    return parts;
  }

  // Each figure sits in its own element so the page can put it in the reader's language as a text of its own.
  function heatingHtml(s) {
    const parts = heatingParts(s);
    return parts.length
      ? `<span class="jb-line jb-heat">Heating: ${parts.map(p => `<span>${esc(p)}</span>`).join(', ')}</span>`
      : '';
  }

  function jobHtml(s, full) {
    if (!s || !s.state) return '<span class="tile-empty">No printer connected</span>';
    const pct = Math.round((s.progress || 0) * 100);

    if (s.link_lost)
      return '<span class="jb-state is-bad">Not answering</span><span class="jb-line">Showing its last report</span>';
    if (s.state === 'printing' || s.state === 'paused') {
      const left = typeof hoursLeft === 'function' ? hoursLeft(s) : null;
      const done = left != null && typeof doneAt === 'function' ? doneAt(left) : '';
      const layer =
        s.layer && s.layer.total ? `Layer ${s.layer.current || '—'} of ${s.layer.total}` : '';
      const why = full && typeof etaWords === 'function' ? etaWords(s) : '';
      const file = s.current_file ? esc(s.current_file) : 'Current print';
      return `<span class="jb-file" title="${file}">${file}</span>
        <span class="jb-pct"><b>${pct}</b><small>%</small><em>${s.state === 'paused' ? 'Paused' : 'Printing'}</em></span>
        <span class="jb-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="Print progress"><i style="width:${pct}%"></i></span>
        <span class="jb-line">${left != null ? `${esc(I18n.t(`${words(left)} left`))}${done ? ` · ${esc(I18n.t(`done ${done}`))}` : ''}` : 'Time left: not known yet'}</span>
        ${layer ? `<span class="jb-line jb-dim">${esc(layer)}</span>` : ''}${heatingHtml(s)}${why ? `<span class="jb-why">${esc(why)}</span>` : ''}${problemStrip(s)}`;
    }

    if (s.state === 'complete')
      return `<span class="jb-state is-ok">Finished</span><span class="jb-line jb-file">${esc(s.current_file || '')}</span>`;
    if (s.state === 'error')
      return `<span class="jb-state is-bad">Needs attention</span><span class="jb-line">${esc(s.state_message || '')}</span>${problemStrip(s)}`;

    return '<span class="jb-state">Ready</span><span class="jb-line jb-dim">Nothing is printing</span>';
  }

  function paintJob(s) {
    fill($('tile-job-body'), jobHtml(s, false));
    if (deck && deck.current() === 'job') fill($('cp-job-body'), jobHtml(s, true));
  }

  // A halted print the printer still holds, or a pause for a dirty bed (printer-page.js builds the cards).
  function paintSaved(s) {
    const host = $('cp-saved');
    if (!host) return;
    const html = window.PrinterPage && PrinterPage.notes ? PrinterPage.notes(s) : '';
    if (host.dataset.sig !== html) {
      host.dataset.sig = html;
      host.innerHTML = html;
    }
    host.hidden = !html;
  }

  function paint(s) {
    state = s;
    paintTune(s);
    paintJob(s);
    paintSaved(s);
    if (grid) grid.dataset.state = (s && s.state) || '';
  }

  function init() {
    build();
    if (!grid) return;
    window.addEventListener('dv-state', e => {
      if (e.detail) paint(e.detail);
    });
    window.addEventListener('dv-printer', () => paint(state));
    window.addEventListener('dv-section', () => {
      if (isOpen()) close();
    });
    paint(null);
  }

  window.Cockpit = { open, close, isOpen, spin, software, sheets: () => Object.keys(SHEETS) };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();

/* twin3d-motion.js: the print on the plate and everything that moves in the 3D twin.
 *
 * create() in twin3d.js calls Twin3DMotion.install(shared) once per twin. `shared` hands over what create() set up, with the
 * values that change (state, print, labels) as accessors, so both files read and write the same variable.
 * setPrint builds the print's layers, follow keeps the G-code playhead, liveScene draws each frame, and screenUpdate paints the
 * touchscreen. Loads after twin3d-shapes.js and before twin3d.js. */
'use strict';

const Twin3DMotion = (() => {
  const {
    activeSpeed,
    BED,
    beltRun,
    BODY,
    box,
    buildTrack,
    DOCK,
    extrudingAt,
    feedEvent,
    feedLength,
    feedSpeed,
    flowAlpha,
    GANTRY_DY,
    geo,
    HEAD,
    HUB,
    lampOf,
    lin,
    MAT,
    newFollow,
    norm,
    prism,
    quadV,
    RAIL_Z,
    screenArt,
    spoolTurn,
    srgb,
    TIP,
    tri,
    tube
  } = Twin3DShapes;

  function install(shared) {
    const { dyn, free, fx, queue, reducedMotion, screenCanvas, tex, texture, upload } = shared;

    /* ---- the print: its own G-code's outside walls, supports and prime tower, per toolhead ----
     * From /api/print/preview (backend/print_preview.py): each path is
     * [layer, object, x0, y0, then steps] in hundredths of a millimetre.
     * Walls become upright ribbons one layer tall; top surfaces lie flat.
     * One mesh per toolhead and object, so each takes its head's colour
     * and a skipped object can be greyed out. */
    /* The Slicer's plate before it is sliced ("Show on the printer"): each object's triangles where it stands, in printer millimetres,
     * the same frame as the G-code, so it lands on the bed where the print will. list: [{ name, positions, colour }] or nothing to take it off.
     * At most MAX_PLATE_TRIANGLES in all, every nth triangle dropped past that (a picture only). Returns how many objects are shown. */
    const MAX_PLATE_TRIANGLES = 400000;

    function setSlicerPlate(list) {
      shared.slicerMeshes.forEach(m => free(m.mesh));
      shared.slicerMeshes = [];
      const objs = (Array.isArray(list) ? list : []).filter(
        o => o && o.positions && o.positions.length >= 9
      );
      const total = objs.reduce((n, o) => n + Math.floor(o.positions.length / 9), 0),
        step = Math.max(1, Math.ceil(total / MAX_PLATE_TRIANGLES));

      objs.forEach(o => {
        const p = o.positions,
          g = geo();
        for (let t = 0, i = 0; i + 8 < p.length; t++, i += 9) {
          if (t % step) continue;
          const a = [p[i], p[i + 1], p[i + 2]],
            b = [p[i + 3], p[i + 4], p[i + 5]],
            c = [p[i + 6], p[i + 7], p[i + 8]];
          if (![...a, ...b, ...c].every(Number.isFinite)) continue;
          const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]],
            v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
          const n = norm([
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0]
          ]);

          tri(g, [a, n], [b, n], [c, n]);
        }

        if (g.v.length)
          shared.slicerMeshes.push({
            name: String(o.name || ''),
            colour: srgb(o.colour) || lin(0.6, 0.6, 0.62),
            mesh: upload(g)
          });
      });

      queue();

      return shared.slicerMeshes.length;
    }

    function setPrint(data) {
      shared.printMeshes.forEach(m => free(m.mesh));
      shared.printMeshes = [];
      shared.print = null;
      follow.track = null;
      follow.on = false;
      shared.layerView = null;
      shared.layerLive = 0;
      if (!data || !data.tools || !Array.isArray(data.layers) || !data.layers.length) {
        queue();
        return;
      }
      const L = data.layers,
        k = data.unit_mm || 0.01,
        groups = new Map();

      const group = (tool, obj) => {
        const key = `${tool}|${obj}`;
        if (!groups.has(key)) groups.set(key, { tool, obj, g: geo() });
        return groups.get(key).g;
      };

      let hMin = Infinity,
        x0 = Infinity,
        x1 = -Infinity,
        y0 = Infinity,
        y1 = -Infinity;

      const grow = (x, y) => {
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      };

      // The nozzle's way along the drawn paths, finer than the timeline's keyframes:
      // [seconds, x, y, z] per point, merged with the track below.
      const along = [];
      const timesOf = (list, i) => (Array.isArray(list) && Array.isArray(list[i]) ? list[i] : null);

      for (const [tool, sets] of Object.entries(data.tools)) {
        // Walls, supports and the prime tower all stand up from the plate as ribbons one layer tall.
        const ribbons = key =>
          (sets[key] || []).forEach((path, pi) => {
            const layer = L[path[0]];
            if (!layer) return;
            const z1 = layer.z,
              z0 = z1 - (layer.h || 0.2),
              g = group(tool, path[1]),
              tt = timesOf(sets[`${key}_t`], pi);

            hMin = Math.min(hMin, layer.h || 0.2);
            let x = path[2] * k,
              y = path[3] * k,
              t = tt ? tt[0] / 1000 : 0,
              on = tt ? 1 : 0;

            grow(x, y);
            if (tt) along.push(t, x, y, z1);
            for (let i = 4, j = 1; i + 1 < path.length; i += 2, j++) {
              const nx = x + path[i] * k,
                ny = y + path[i + 1] * k,
                dx = nx - x,
                dy = ny - y,
                l = Math.hypot(dx, dy);
              const nt = tt ? t + (tt[j] || 0) / 1000 : 0;

              grow(nx, ny);
              if (l > 1e-4) {
                const n = [dy / l, -dx / l, 0],
                  a = [t, on],
                  b = [nt, on];
                quadV(
                  g,
                  [[x, y, z0], n, a],
                  [[nx, ny, z0], n, b],
                  [[nx, ny, z1], n, b],
                  [[x, y, z1], n, a]
                );
              }

              if (tt) along.push(nt, nx, ny, z1);
              x = nx;
              y = ny;
              t = nt;
            }
          });

        ribbons('walls');
        ribbons('support');
        ribbons('tower');
        (sets.fill || []).forEach((path, pi) => {
          const layer = L[path[0]];
          if (!layer) return;
          const z = layer.z,
            g = group(tool, path[1]),
            up = [0, 0, 1],
            w = 0.24,
            tt = timesOf(sets.fill_t, pi);
          let x = path[2] * k,
            y = path[3] * k,
            t = tt ? tt[0] / 1000 : 0,
            on = tt ? 1 : 0;
          if (tt) along.push(t, x, y, z);
          for (let i = 4, j = 1; i + 1 < path.length; i += 2, j++) {
            const nx = x + path[i] * k,
              ny = y + path[i + 1] * k,
              dx = nx - x,
              dy = ny - y,
              l = Math.hypot(dx, dy);
            const nt = tt ? t + (tt[j] || 0) / 1000 : 0;

            if (l > 1e-4) {
              const ox = (-dy / l) * w,
                oy = (dx / l) * w,
                a = [t, on],
                b = [nt, on];
              quadV(
                g,
                [[x - ox, y - oy, z], up, a],
                [[nx - ox, ny - oy, z], up, b],
                [[nx + ox, ny + oy, z], up, b],
                [[x + ox, y + oy, z], up, a]
              );
            }

            if (tt) along.push(nt, nx, ny, z);
            x = nx;
            y = ny;
            t = nt;
          }
        });
      }

      groups.forEach(({ tool, obj, g }) => {
        if (g.v.length) shared.printMeshes.push({ tool, obj, mesh: upload(g) });
      });
      shared.print = {
        file: data.file,
        layers: L,
        objects: data.objects || [],
        colours: data.file_colours || [],
        bands: data.colour || null,
        layerH: isFinite(hMin) ? hMin : 0.2,
        top: L[L.length - 1].z,
        centre: isFinite(x0) ? [(x0 + x1) / 2, (y0 + y1) / 2] : [135, 135],
        size: isFinite(x0) ? Math.max(x1 - x0, y1 - y0, L[L.length - 1].z) : 60
      };
      follow.layers = L;
      follow.track = buildTrack(data.timeline, along, k);
      follow.started = false;
      queue();
    }

    const follow = newFollow();
    const following = () => follow.on && !!follow.track && !!shared.print;

    /* ---- what moves: everything that depends on the printer's state ---- */
    // A short click for a head docking or leaving its dock (synthesised; off until switched on in Show).
    function click(kind) {
      if (!shared.soundOn) return;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        shared.audio = shared.audio || new AC();
        if (shared.audio.state === 'suspended') shared.audio.resume();
        const t0 = shared.audio.currentTime,
          attach = kind === 'attach',
          len = Math.floor(shared.audio.sampleRate * 0.012);
        const tick = shared.audio.createBufferSource(),
          buf = shared.audio.createBuffer(1, len, shared.audio.sampleRate),
          data = buf.getChannelData(0);

        for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
        tick.buffer = buf;
        const hp = shared.audio.createBiquadFilter(),
          gain = shared.audio.createGain();

        hp.type = 'highpass';
        hp.frequency.value = attach ? 2200 : 1500;
        gain.gain.value = attach ? 0.5 : 0.3;
        tick.connect(hp);
        hp.connect(gain);
        gain.connect(shared.audio.destination);
        tick.start(t0);
        const osc = shared.audio.createOscillator(),
          og = shared.audio.createGain();

        osc.type = 'sine';
        osc.frequency.setValueAtTime(attach ? 170 : 130, t0);
        osc.frequency.exponentialRampToValueAtTime(60, t0 + 0.09);
        og.gain.setValueAtTime(attach ? 0.45 : 0.25, t0);
        og.gain.exponentialRampToValueAtTime(0.001, t0 + 0.11);
        osc.connect(og);
        og.connect(shared.audio.destination);
        osc.start(t0);
        osc.stop(t0 + 0.12);
        if (attach) {
          // the gate closing on the coupling: a second, lighter tick
          const t2 = shared.audio.createBufferSource();
          t2.buffer = buf;
          const g2 = shared.audio.createGain();
          g2.gain.value = 0.25;
          t2.connect(hp);
          hp.connect(g2);
          g2.connect(shared.audio.destination);
          t2.start(t0 + 0.07);
        }
      } catch (e) {
        shared.soundOn = false;
      }
    }

    /* Moves the filament, the spools and the docking heads on by the time since the last frame. */
    function stepFx(st, active, extruding, now) {
      const dt = fx.t ? Math.min(0.1, Math.max(0, (now - fx.t) / 1000)) : 0;
      fx.t = now;
      fx.dt = dt;
      const still = reducedMotion();
      const names = Object.keys(st.toolheads || {});
      let busy = false;

      names.forEach((name, i) => {
        const head = st.toolheads[name];
        const sensor = ((st.tuning && st.tuning.runout) || []).find(r => r.id === `e${i}_filament`);
        const det =
          sensor && typeof sensor.detected === 'boolean'
            ? sensor.detected
            : typeof head.filament_loaded === 'boolean'
              ? head.filament_loaded
              : null;
        const event = feedEvent(fx.det[name], det);
        if (det !== null) fx.det[name] = det;
        if (event) fx.feed[name] = { mode: event, t0: now };
        let v = 0;
        const feed = fx.feed[name];

        if (feed) {
          const age = (now - feed.t0) / 1000;
          if (age > feedLength(feed.mode)) delete fx.feed[name];
          else v = feedSpeed(feed.mode, age);
        }

        if (!v && name === active) v = activeSpeed(st, extruding);
        fx.v[name] = v;
        if (!still) {
          fx.phase[name] = (fx.phase[name] || 0) + v * dt;
          fx.spin[name] = (fx.spin[name] || 0) + spoolTurn(v, dt);
        }
        if (Math.abs(v) > 0.01 && !still) busy = true;
      });

      // A feed starts at speed zero and builds up, so it keeps the picture moving from its first moment.
      // A head that reports a fault pulses its LED, so the picture keeps moving while one does.
      fx.pulse =
        !still && names.some(n => st.toolheads[n].status === 'error')
          ? 0.5 + 0.5 * Math.sin(now / 230)
          : 1;
      fx.busy = busy || (!still && (Object.keys(fx.feed).length > 0 || fx.pulse !== 1));
    }

    // Where a head is drawn: in its dock, on the carriage, or sliding between them while the carriage is at the dock.
    function placeOf(name, i, on, x, y) {
      const dock = [DOCK.xs[i % 4], DOCK.y];
      let p = fx.place[name];
      if (!p) p = fx.place[name] = { t: on ? 1 : 0, moving: false };
      const target = on ? 1 : 0;

      if (p.t !== target) {
        // The carriage is at the dock when a head is picked up or put down: only then does it slide. Anywhere else
        // (the reading came late, a page just opened) it changes place at once rather than fly across the bed.
        const near = Math.hypot(x - dock[0], y - dock[1]) < 70;
        if (!near || !fx.dt || reducedMotion()) {
          p.t = target;
          p.moving = false;
        } else {
          p.t += Math.sign(target - p.t) * Math.min(Math.abs(target - p.t), fx.dt / 0.35);
          p.moving = true;
          fx.busy = true;
        }

        if (p.t === target && p.moving) {
          p.moving = false;
          click(on ? 'attach' : 'detach');
        }
      }

      const e = p.t * p.t * (3 - 2 * p.t);

      return {
        x: dock[0] + (x - dock[0]) * e,
        y: dock[1] + (y - dock[1]) * e,
        z: DOCK.tip + (TIP - DOCK.tip) * e + Math.sin(Math.PI * p.t) * 10
      };
    }

    function liveScene() {
      const st = shared.state || {},
        synced = following(),
        [x, y, z] = synced ? follow.pos : shared.pos,
        bedTop = TIP - Math.max(0, Math.min(BED, z));
      const heads = Object.entries(st.toolheads || {});
      const active = st.toolheads && st.toolheads[st.active_toolhead] ? st.active_toolhead : null;
      const printing = ['printing', 'paused'].includes(st.state);
      const items = [];

      const add = (mesh, mat, o = {}) =>
        items.push({
          mesh,
          mat,
          t: o.t || [0, 0, 0],
          s: o.s || [1, 1, 1],
          id: o.id || 0,
          tex: o.tex,
          sel: o.sel || 0,
          glow: o.glow,
          colour: o.colour,
          kind: o.kind,
          shell: o.shell,
          lining: o.lining,
          loop: o.loop,
          alpha: o.alpha,
          clip: o.clip,
          play: o.play,
          layerH: o.layerH,
          printed: o.printed,
          rest: o.rest,
          body: o.body,
          tool: o.tool,
          rot: o.rot,
          flow: o.flow,
          lamp: o.lamp,
          axisY: o.axisY
        });

      // Bed: plate, its label strip, heater, carrier.
      const bedId = 2,
        bedSel = shared.selected === 'bed' ? 1 : 0,
        heat = st.bed && st.bed.target > 0 ? Math.min(1, (st.bed.temp || 0) / 110) : 0;

      add(dyn.carrier.mesh, MAT.rail, { t: [0, 0, bedTop], id: bedId, sel: bedSel });
      add(dyn.heater.mesh, MAT.alu, {
        t: [0, 0, bedTop],
        id: bedId,
        sel: bedSel,
        colour: heat > 0.3 ? lin(0.85, 0.6, 0.45) : null
      });

      add(dyn.plate.mesh, MAT.pei, { t: [0, 0, bedTop], id: bedId, sel: bedSel });
      add(dyn.label.mesh, MAT.decal, { t: [0, 0, bedTop], id: bedId, tex: tex.label, sel: bedSel });
      add(dyn.plateArt.mesh, MAT.decal, {
        t: [0, 0, bedTop],
        id: bedId,
        tex: tex.plate,
        sel: bedSel
      });

      // Gantry: the X rods, its two Y carriages, the carriage, all just in
      // front of the head they carry (the nozzle itself is at x, y). In the
      // Print view the rods and carriage turn to glass, like the head's body.
      const gy = y + GANTRY_DY;

      add(dyn.xbeam.mesh, MAT.carbon, { t: [0, gy, 0], body: true });
      add(dyn.ycar.mesh, MAT.rail, { t: [0, gy, 0] });

      // The belts run as the head moves: A is x + y and B is x - y (CoreXY). Stylised teeth, exact displacement.
      const run = beltRun(x, y);

      add(dyn.xbeltLo.mesh, MAT.belt, { t: [0, gy, 0], body: true, kind: 'belt', flow: run.a });
      add(dyn.xbeltHi.mesh, MAT.belt, { t: [0, gy, 0], body: true, kind: 'belt', flow: run.b });
      [
        [-56, run.a],
        [326, run.b]
      ].forEach(([bx, r]) =>
        [
          [-8.6, RAIL_Z + 3, r],
          [8.6, RAIL_Z + 9, -r]
        ].forEach(([dx, bz, phase]) =>
          add(dyn.sbelt.mesh, MAT.belt, {
            t: [bx + dx, 0, bz],
            kind: 'belt',
            flow: phase,
            axisY: true
          })
        )
      );
      add(dyn.carriage.mesh, MAT.body, { t: [x, gy, 0], body: true });
      add(dyn.carriageFace.mesh, MAT.decal, { t: [x, gy, 0], tex: tex.carriage, body: true });

      // The parts, grown to the current height.
      const plate = st.objects && Array.isArray(st.objects.list) ? st.objects : null;
      const finished = st.state === 'complete';

      // The Slicer's plate shows only while nothing prints; a running or paused print always wins.
      const planned = !printing && shared.slicerMeshes.length > 0;
      const real =
        !planned && shared.print && shared.print.file === st.current_file && (printing || finished);
      const key = plate && printing && !real ? JSON.stringify(plate.list.map(o => o.polygon)) : '';

      if (key !== shared.partsKey) {
        shared.partsMeshes.forEach(p => free(p.mesh));
        shared.partsMeshes = [];
        shared.partsKey = key;
        if (key)
          plate.list.forEach(o => {
            if (Array.isArray(o.polygon) && o.polygon.length >= 3)
              shared.partsMeshes.push({ name: o.name, mesh: upload(prism(geo(), o.polygon)) });
          });
      }

      const activeColour = active
        ? srgb(st.toolheads[active].filament_color_hex) || lin(0.6, 0.6, 0.62)
        : lin(0.6, 0.6, 0.62);

      shared.pickNames = [];
      shared.anchors = {};
      if (plate)
        plate.list.forEach(o => {
          if (!Array.isArray(o.polygon) || o.polygon.length < 3) return;
          const cx = o.polygon.reduce((s, p) => s + p[0], 0) / o.polygon.length,
            cy = o.polygon.reduce((s, p) => s + p[1], 0) / o.polygon.length;
          shared.anchors[`obj:${o.name}`] = [cx, cy, bedTop + Math.max(2, Math.min(z, 40))];
        });

      if (real) {
        // The real print: each head's walls in the colour loaded in it (the
        // file's own colour if the head reports none), up to the layer being
        // printed; the rest of the print faintly above, if asked for.
        const L = shared.print.layers,
          cur = st.layer && st.layer.current ? Math.min(L.length, st.layer.current) : 0;
        const liveClip = finished
          ? shared.print.top + 1
          : synced
            ? Math.max(0.2, z) + 0.001
            : cur
              ? L[cur - 1].z + 0.001
              : Math.max(0.2, z) + 0.001;

        // Layers laid so far, for the layer slider; and a layer the person chose to look at instead of following the printer.
        shared.layerLive = 0;
        while (shared.layerLive < L.length && L[shared.layerLive].z <= liveClip) shared.layerLive++;
        const viewing = shared.layerView !== null && L.length > 0;
        const clipZ = viewing ? L[Math.min(L.length, shared.layerView) - 1].z + 0.001 : liveClip;
        const play = !viewing && synced && !finished ? follow.play : null;

        // A U1 can print a file's T1 on another head (extruder_map); colour by the head that prints it.
        const physical = tool => (st.extruder_map && st.extruder_map[tool]) || tool;
        const excluded = new Set((plate && plate.excluded) || []);

        shared.pickNames = shared.print.objects.slice();
        if (shared.showPrint)
          shared.printMeshes.forEach(m => {
            const head = st.toolheads && st.toolheads[physical(m.tool)],
              name = shared.print.objects[m.obj];
            const colour =
              (head && srgb(head.filament_color_hex)) ||
              srgb(shared.print.colours[+String(m.tool).slice(1)]) ||
              lin(0.6, 0.6, 0.62);
            const skip = name && excluded.has(name);
            const id = m.obj >= 0 ? 40 + m.obj : 0,
              sel = name && shared.selected === `obj:${name}` ? 1 : 0;

            add(
              m.mesh,
              { c: skip ? lin(0.55, 0.55, 0.57) : colour, r: 0.5, m: 0, kind: 'print' },
              {
                t: [0, 0, bedTop],
                id,
                sel,
                clip: [1, bedTop + clipZ],
                play,
                layerH: shared.print.layerH,
                printed: true,
                tool: +String(physical(m.tool)).slice(1) || 0
              }
            );
            if (shared.showRest && !finished && !skip)
              add(
                m.mesh,
                { ...MAT.ghost, c: colour, a: 0.1 },
                { t: [0, 0, bedTop], clip: [2, bedTop + clipZ], play, rest: true }
              );
          });
      } else if (shared.partsMeshes.length) {
        // The file's layers aren't known (yet): the objects' outlines stand in, see-through so nobody mistakes
        // them for the print itself.
        shared.pickNames = shared.partsMeshes.map(p => p.name);
        const excluded = new Set((plate && plate.excluded) || []),
          h = Math.max(0.6, Math.min(BED, z));

        shared.partsMeshes.forEach((p, i) => {
          const skip = excluded.has(p.name);
          if (shared.showPrint)
            add(
              p.mesh,
              {
                c: skip ? lin(0.6, 0.6, 0.62) : activeColour,
                r: 0.55,
                m: 0,
                a: 0.42,
                kind: 'layers'
              },
              {
                t: [0, 0, bedTop],
                s: [1, 1, skip ? Math.min(h, 2) : h],
                id: 40 + i,
                sel: shared.selected === `obj:${p.name}` ? 1 : 0
              }
            );
        });
      } else if (planned) {
        shared.pickNames = [];
        shared.slicerMeshes.forEach(m =>
          add(m.mesh, { c: m.colour, r: 0.5, m: 0 }, { t: [0, 0, bedTop] })
        );
      } else if (printing && shared.showPrint) {
        add(
          dyn.blob.mesh,
          { c: activeColour, r: 0.55, m: 0, a: 0.42, kind: 'layers' },
          { t: [0, 0, bedTop], s: [1, 1, Math.max(0.6, Math.min(BED, z))] }
        );
      }

      // Is plastic coming out? The printer's own word when the file isn't being followed (or has left its path),
      // otherwise the file's: that is the path being drawn. A running print with no word either way counts as laying.
      let extruding = false;

      if (st.state === 'printing' && active) {
        const fileSays = synced && !follow.off ? extrudingAt(follow.track, follow.play) : null;
        const printerSays =
          st.sync && typeof st.sync.extruding === 'boolean' ? st.sync.extruding : null;
        extruding = fileSays !== null ? fileSays : printerSays !== null ? printerSays : true;
      }

      const note =
        st.state === 'printing' ? 'printing' : st.state === 'paused' ? 'paused' : 'on carriage';

      // Filament, spools and docking heads move on; the chamber light is the printer's own LED.
      stepFx(st, active, extruding, performance.now());
      const lamp = lampOf(st);
      const printerSpeed = typeof st.extruder_velocity === 'number' ? st.extruder_velocity : 0;

      // Heads: parked in their docks, the active one on the carriage.
      shared.labels = [];
      heads.forEach(([name, d], i) => {
        const on = name === active,
          id = 10 + i,
          sel = shared.selected === `head:${name}` ? 1 : 0;
        const pl = placeOf(name, i, on, x, y),
          hx = pl.x,
          hy = pl.y,
          tipZ = pl.z;
        const fault = d.status === 'error',
          colour = srgb(d.filament_color_hex) || lin(0.6, 0.6, 0.62);
        const hot = (d.temperature || 0) > 60;
        const t = [hx, hy, tipZ],
          body = on; // the working head's body turns to glass in the Print view

        add(dyn.head.mesh, fault ? { ...MAT.head, c: lin(0.42, 0.06, 0.05) } : MAT.head, {
          t,
          id,
          sel,
          body
        });

        add(dyn.headFace.mesh, MAT.decal, { t, id, sel, tex: tex.head, body });
        add(dyn.headYellow.mesh, MAT.yellow, { t, id, sel, body });
        add(
          dyn.headLed.mesh,
          {
            c: fault ? lin(1, 0.2, 0.15) : on ? lin(0.35, 0.7, 1) : lin(0.4, 0.95, 0.5),
            r: 0.3,
            m: 0
          },
          { t, id, glow: fault ? 0.3 + 0.7 * fx.pulse : 0.9, body }
        );
        add(dyn.nozzle.mesh, MAT.steel, { t, id });
        add(
          dyn.block.mesh,
          { c: hot ? lin(0.95, 0.45, 0.18) : lin(0.16, 0.16, 0.17), r: 0.5, m: 0 },
          { t, id, glow: hot ? Math.min(0.55, ((d.temperature || 0) - 60) / 300) : 0 }
        );
        if (on && extruding && !fault) {
          // Plastic coming out of the nozzle: a bright bead at the tip, warmed from the filament's own colour.
          const warm = colour.map((v, k) => Math.min(1, v * 0.85 + [0.25, 0.12, 0.03][k]));
          add(dyn.bead.mesh, { c: warm, r: 0.3, m: 0 }, { t, glow: 1, rest: true }); // rest: left out of the engineering drawing
          add(dyn.halo.mesh, { c: warm, r: 0.5, m: 0, a: 0.26 }, { t, glow: 0.9, rest: true });
        }

        // Tube loop: from the top of the head up and back down into the shelf at the back.
        const lk = `${name}|${Math.round(hx)}|${Math.round(hy)}|${tipZ}|${d.filament_color_hex}`;

        if (!shared.loopMeshes[name] || shared.loopMeshes[name].key !== lk) {
          if (shared.loopMeshes[name])
            ['ptfe', 'cable', 'fil', 'flow', 'clips', 'stems'].forEach(k =>
              free(shared.loopMeshes[name][k])
            );

          // As in Snapmaker's photos: a black sleeve straight up from the head,
          // then a beige filament tube and a black cable side by side, held by
          // clips, in a tall loop (wider at the top) that turns back over the
          // body and drops through a sleeve into the shelf above its dock.
          const z0 = tipZ + HEAD.h + 2,
            top = 724,
            ex = DOCK.xs[i % 4],
            ey = (BODY.y1 + BODY.yb) / 2 + 4,
            ez = BODY.z1,
            h = top - z0;
          const path = [
            [hx, hy, z0],
            [hx, hy, z0 + 72],
            [hx * 0.85 + ex * 0.15, hy - 24, z0 + h * 0.7],
            [(hx + ex) / 2, (hy + ey) / 2 - 8, top],
            [hx * 0.15 + ex * 0.85, ey + 34, ez + (top - ez) * 0.62],
            [ex, ey, ez + 86],
            [ex, ey, ez - 6]
          ];
          const route = dx => path.map(p => [p[0] + dx, p[1], p[2]]);
          const clips = geo();

          for (const p of [path[1], path[2], path[4], path[5]])
            box(clips, p[0] - 7.5, p[1] - 4.5, p[2] - 4, p[0] + 7.5, p[1] + 4.5, p[2] + 4, 1.5);
          const stems = geo();

          tube(stems, [path[0], [hx, hy, z0 + 36], path[1]], 4.8, 12, 4);
          tube(
            stems,
            [
              [ex, ey, ez + 86],
              [ex, ey, ez + 40],
              [ex, ey, ez - 6]
            ],
            4.8,
            12,
            4
          );
          shared.loopMeshes[name] = {
            key: lk,
            ptfe: upload(tube(geo(), route(-3.6), 3.1, 12, 8)),
            fil: upload(tube(geo(), route(-3.6), 0.9, 6, 8)),
            flow: upload(tube(geo(), route(-3.6), 2.3, 8, 6, true)),
            cable: upload(tube(geo(), route(3.6), 2.7, 10, 8)),
            clips: upload(clips),
            stems: upload(stems)
          };
        }

        const lm = shared.loopMeshes[name];

        // The loops count as part of the case in the drawing: they would
        // otherwise run off the top of a sheet sized for the mechanism.
        add(lm.cable, MAT.cable, { id, lining: true, loop: true });
        add(lm.fil, { c: colour, r: 0.4, m: 0 }, { id, lining: true, loop: true });

        // Filament on the move: bright dashes in this head's colour that run toward the nozzle while it feeds or
        // prints, and back while it retracts or unloads, at the speed the printer reports.
        const fk = flowAlpha(fx.v[name] || 0);

        if (fk > 0) {
          const run = -(fx.phase[name] || 0),
            flowMat = { c: colour, r: 0.3, m: 0, a: 0.96, kind: 'flow' };
          add(lm.flow, flowMat, {
            id,
            lining: true,
            loop: true,
            rest: true,
            flow: run,
            alpha: fk,
            glow: 0.7
          });

          if (dyn[`sflow${i}`])
            add(dyn[`sflow${i}`].mesh, flowMat, {
              id: 20 + i,
              shell: true,
              rest: true,
              flow: run,
              alpha: fk,
              glow: 0.7
            });
        }

        // Plastic coming out of a nozzle that isn't printing is a purge: the printer's own extruder speed says so.
        if (
          on &&
          !fault &&
          printerSpeed > 0.3 &&
          st.state !== 'printing' &&
          st.state !== 'paused'
        ) {
          add(dyn.purge.mesh, { c: colour, r: 0.35, m: 0 }, { t, glow: 0.25, rest: true });
        }

        add(lm.ptfe, MAT.tube, { id, lining: true, loop: true });
        add(lm.clips, MAT.cable, { id, lining: true, loop: true });
        add(lm.stems, MAT.cable, { id, lining: true, loop: true });
        const at =
          shared.style === 'drawing' ? [hx, hy, tipZ + HEAD.h + 14] : [hx, hy, tipZ + HEAD.h + 24];

        // The working head's tag says what it is doing, or how sure the dashboard is of where it is.
        const say = !on
          ? ''
          : shared.posKind === 'unknown'
            ? 'position unknown'
            : shared.posKind === 'last'
              ? 'last known position'
              : shared.posKind === 'homing'
                ? 'homing'
                : note;
        const care =
          shared.headCare[name] === 'overdue'
            ? 'care overdue'
            : shared.headCare[name] === 'due_soon'
              ? 'care due soon'
              : '';

        shared.labels.push({
          id: `head:${name}`,
          text: name,
          colour: d.filament_color_hex || '#999999',
          at,
          centre: [hx, hy, tipZ + HEAD.h / 2],
          on,
          fault,
          hot,
          temp: d.temperature,
          say,
          care
        });
      });

      // The bed and the chamber read on the machine itself, like the heads (the Printer screen is one room: its readings sit in it).
      if (typeof st.bed_temperature === 'number')
        shared.labels.push({
          id: 'bed',
          text: 'Bed',
          colour: '',
          at: [BED / 2, 14, bedTop + 8],
          on: st.bed_target > 0,
          fault: false,
          hot: st.bed_temperature > 60,
          temp: st.bed_temperature,
          say: '',
          env: true
        });

      if (typeof st.chamber_temperature === 'number')
        shared.labels.push({
          id: 'chamber',
          text: 'Chamber',
          colour: '',
          at: [BED + 26, BED * 0.5, bedTop + 110],
          on: false,
          fault: false,
          hot: false,
          temp: st.chamber_temperature,
          say: '',
          env: true
        });

      shared.labels.forEach(l => {
        shared.anchors[l.id] = l.centre || l.at;
      });
      if (lamp)
        items.forEach(it => {
          if (!it.lining && !it.shell && !it.rest) it.lamp = lamp.rgb;
        });

      // Spools on the side hubs, in the loaded colours: T0, T1 left (spools 1 and 2), T2, T3 right (3 and 4),
      // the first of each pair on the upper hub, as Snapmaker numbers them. The filament runs to the feeder.
      heads.slice(0, 4).forEach(([name, d], i) => {
        const left = i < 2,
          hub = i % 2 ? HUB.lower : HUB.upper,
          sx = left ? BODY.x0 - HUB.out : BODY.x1 + HUB.out;
        const colour = srgb(d.filament_color_hex) || lin(0.6, 0.6, 0.62),
          sel = shared.selected === `spool:${name}` ? 1 : 0;

        shared.anchors[`spool:${name}`] = [sx, hub[0], hub[1]];
        const turn = fx.spin[name] || 0; // the spool turns as filament leaves it (or goes back on)

        add(
          dyn.spoolCore.mesh,
          { c: colour, r: 0.5, m: 0, kind: 'spool' },
          {
            t: [sx, hub[0], hub[1]],
            id: 20 + i,
            sel,
            colour: null,
            footOverride: [hub[0], hub[1]],
            rot: turn
          }
        );
        add(dyn.spoolFlange.mesh, MAT.kraft, {
          t: [sx, hub[0], hub[1]],
          id: 20 + i,
          sel,
          rot: turn
        });

        add(dyn.spoolMarks.mesh, MAT.rim, { t: [sx, hub[0], hub[1]], id: 20 + i, sel, rot: turn });
        add(dyn[`strand${i}`].mesh, { c: colour, r: 0.4, m: 0 }, { id: 20 + i, shell: true });
      });

      return { items, bedTop, active };
    }

    function screenUpdate() {
      const st = shared.state || {};
      const key = JSON.stringify([
        st.state,
        st.progress,
        st.active_toolhead,
        st.printer_name,
        st.current_file,
        Object.values(st.toolheads || {}).map(d => [
          d.filament_color_hex,
          Math.round(d.temperature || 0)
        ]),
        new Date().getMinutes()
      ]);
      if (key === shared.screenKey) return;
      shared.screenKey = key;
      screenArt(screenCanvas, st);
      texture(screenCanvas, tex.screen);
    }

    return { click, follow, following, liveScene, screenUpdate, setPrint, setSlicerPlate };
  }

  return { install };
})();

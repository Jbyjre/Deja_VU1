/* Deja Vu1 - the digital twin: a detailed 3D model of the Snapmaker U1.
 *
 * Plain JavaScript and WebGL 2, no library. One scene, drawn two ways:
 *   - Model: shaded like a product photo. Studio lighting with reflections,
 *     soft shadows, glossy white plastic, smoked glass, metal, carbon fibre
 *     and a textured PEI plate.
 *   - Drawing: an engineering drawing made from the same geometry: ink edges
 *     found from depth and surface direction, an orthographic view, the build
 *     volume as a phantom line, live dimensions, balloons and a title block.
 * Both follow the live printer: the head on the gantry, the bed dropping as
 * Z rises, idle heads in the rear docks, the spools in the loaded colours,
 * the parts growing on the plate, the touchscreen showing the printer's state.
 *
 * Where the shapes come from:
 * - Snapmaker's product photos of the production U1 (front, both sides, back
 *   and three-quarter views on Snapmaker's own shop and product pages,
 *   October 2026) and the picture shipped with Snapmaker's Orca slicer
 *   profile: the white body with rounded corners and a grey top frame held
 *   by four screws; the black-framed glass door with its handle; the
 *   touchscreen above the door, its right edge in line with the door's; the
 *   wordmark above the door's left edge; on each side a tilted, recessed oval
 *   with two spools on white hubs (upper spool towards the back, lower towards
 *   the front) and perforated vents between them; a feeder on each side near
 *   the back (white front, black back, marked 1 and 2); a shelf across the top
 *   of the back with a curved underside, where the filament tubes come out and
 *   hang down to the feeders; a large see-through opening low in the back
 *   (whether it is glazed could not be confirmed) and the power socket, switch,
 *   USB and network ports beside it; four black toolheads with yellow edges and
 *   a hazard label, docked at the back with their tops level with the frame;
 *   from each a tall loop of tube that leaves the head, rises and drops back
 *   into the shelf; the white carriage with an orange fan, in front of the head
 *   it carries; the textured plate's "BUILD VOLUME" strip.
 * - Snapmaker's slicer profile: a 276 x 293 mm textured PEI plate and a
 *   270 mm print height. Snapmaker's shop photo of that plate (checked
 *   2 November 2026): bronze-brown fine grain, a white line on each of the four
 *   tabs at the back, the wordmark faintly in the middle and "PEI Coated PLATE"
 *   with its materials at the front. Snapmaker's spec: 584 x 499 x 730 mm overall.
 * - Reviews: CoreXY, carbon-fibre rods on the X axis, docks at the rear,
 *   two spools a side.
 * - Measured from the photos, scaled by the published 499 mm depth (so
 *   estimates, labelled so in the card): a body about 456 mm wide and 458 mm
 *   tall (the front is square), 450 mm deep plus a 49 mm shelf; the spool
 *   pockets 24 mm deep, which is how two 1 kg spools a side fit in the 584 mm
 *   width; spool, feeder, screen, wordmark and door positions. Dock spacing,
 *   the gantry heights and the inside layout are drawn by eye.
 *
 * Coordinates are the printer's own millimetres (X right, Y back, Z up); the
 * bed's printable corner is 0, 0. WebGL's axes are used only in the shaders.
 */
'use strict';

const Twin3D = (() => {
  /* The rest of this closure lives in twin3d-shapes.js (shapes, materials, maths). create() builds each twin; two of its
   * areas live in twin3d-motion.js (the print on the plate and the live scene) and twin3d-labels.js (the readings on
   * the machine, the engineering drawing and picking), all three loaded before this file. */
  const {
    BED,
    BG_FS,
    BODY,
    DOCK,
    ENVELOPE,
    FS,
    GB_FS,
    HEAD,
    HUB,
    ID_FS,
    INK_FS,
    MAT,
    NO_LAMP,
    PLATE,
    POST_VS,
    RAIL_Z,
    SHADOW_FS,
    SHADOW_VS,
    TIP,
    VIEWS,
    VS,
    activeSpeed,
    advance,
    annulus,
    beltRun,
    box,
    buildTrack,
    canvasOf,
    carriageArt,
    circle,
    extrudingAt,
    feedEvent,
    feedLength,
    feedSpeed,
    feederArt,
    flowAlpha,
    geo,
    headArt,
    labelArt,
    lampOf,
    lathe,
    lin,
    logoArt,
    lookAt,
    mul,
    nearest,
    newFollow,
    norm,
    ortho,
    panel,
    perspective,
    plateArt,
    portsArt,
    posAt,
    quadV,
    rrect,
    sideArt,
    slab,
    spoolTurn,
    syncFrom,
    timeAtByte,
    tri,
    tube
  } = Twin3DShapes;

  function create(host, { onPick } = {}) {
    const wrap = document.createElement('div');
    wrap.className = 'twin3d';
    wrap.innerHTML = `<canvas class="twin3d-canvas" tabindex="0" role="img" aria-label="3D model of the printer. Drag to turn, scroll or pinch to zoom."></canvas>
      <svg class="twin3d-ink" aria-hidden="true"></svg><div class="twin3d-tags" role="group" aria-label="Readings on the printer"></div>`;
    host.appendChild(wrap);
    const canvas = wrap.querySelector('canvas'),
      tags = wrap.querySelector('.twin3d-tags'),
      inkSvg = wrap.querySelector('.twin3d-ink');
    const gl = canvas.getContext('webgl2', {
      antialias: true,
      alpha: false,
      preserveDrawingBuffer: true
    });

    if (!gl) {
      wrap.remove();
      return null;
    }
    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');

    const compile = (vs, fs) => {
      const p = gl.createProgram();
      for (const [type, src] of [
        [gl.VERTEX_SHADER, vs],
        [gl.FRAGMENT_SHADER, fs]
      ]) {
        const s = gl.createShader(type);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      }

      gl.bindAttribLocation(p, 0, 'aPos');
      gl.bindAttribLocation(p, 1, 'aNor');
      gl.bindAttribLocation(p, 2, 'aUV');
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      const u = {},
        n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);

      for (let i = 0; i < n; i++) {
        const info = gl.getActiveUniform(p, i),
          name = info.name.replace(/\[0\]$/, '');
        u[name] = gl.getUniformLocation(p, info.name);
      }

      return { p, u };
    };

    let P;

    try {
      P = {
        main: compile(VS, FS),
        shadow: compile(SHADOW_VS, SHADOW_FS),
        gbuf: compile(VS, GB_FS),
        id: compile(VS, ID_FS),
        ink: compile(POST_VS, INK_FS),
        bg: compile(POST_VS, BG_FS)
      };
    } catch (err) {
      console.warn('Twin3D:', err.message);
      wrap.remove();
      return null;
    }

    const upload = g => {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const buf = gl.createBuffer();

      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(g.v), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 32, 0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 32, 12);
      gl.enableVertexAttribArray(2);
      gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 32, 24);
      gl.bindVertexArray(null);

      // Its middle, for drawing see-through parts back to front.
      let sx = 0,
        sy = 0,
        sz = 0;
      const n = g.v.length / 8;

      for (let i = 0; i < g.v.length; i += 8) {
        sx += g.v[i];
        sy += g.v[i + 1];
        sz += g.v[i + 2];
      }

      return { vao, buf, count: n, centre: n ? [sx / n, sy / n, sz / n] : [0, 0, 0] };
    };

    const free = m => {
      if (m) {
        gl.deleteBuffer(m.buf);
        gl.deleteVertexArray(m.vao);
      }
    };

    const texture = (cv, old) => {
      const t = old || gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      if (aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      return t;
    };

    /* ---- build the machine once ---- */
    if (typeof Twin3DScene === 'undefined') {
      wrap.remove();
      return null;
    }
    const S = Twin3DScene.build({
      geo,
      slab,
      annulus,
      lathe,
      tube,
      panel,
      box,
      rrect,
      circle,
      quadV,
      tri,
      norm,
      BODY,
      BED,
      PLATE,
      TIP,
      RAIL_Z,
      DOCK,
      HEAD,
      HUB
    });
    const parts = S.statics.map(p => ({ ...p, mesh: upload(p.g) }));
    const dyn = Object.fromEntries(
      Object.entries(S.dynamic).map(([k, p]) => [k, { ...p, mesh: upload(p.g) }])
    );
    const tex = {
      logo: texture(logoArt()),
      label: texture(labelArt()),
      plate: texture(plateArt()),
      side: texture(sideArt()),
      feeder: texture(feederArt()),
      head: texture(headArt()),
      carriage: texture(carriageArt()),
      ports: texture(portsArt())
    };
    const screenCanvas = canvasOf(512, 320, () => {});

    tex.screen = texture(screenCanvas);
    const floor = upload(panel(geo(), [135, 135, -0.5], [4000, 0, 0], [0, 4000, 0], [0, 0, 1]));

    /* Shadow map: one key light from front-left, above. */
    const SH = 2048;
    const shadowTex = gl.createTexture();

    gl.bindTexture(gl.TEXTURE_2D, shadowTex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SH, SH);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const shadowFb = gl.createFramebuffer();

    gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadowTex, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    const KEY = norm([-0.38, 1.0, 0.42]),
      FILL = norm([0.8, 0.35, 0.5]); // GL axes: x, y up, z towards the front
    const lightVP = (() => {
      const c = [135, 330, -150],
        e = [c[0] + KEY[0] * 1500, c[1] + KEY[1] * 1500, c[2] + KEY[2] * 1500];
      return mul(ortho(-1000, 1000, -1000, 1000, 200, 3200), lookAt(e, c, [0, 1, 0]));
    })();

    /* Offscreen targets for picking and the drawing (resized with the canvas). */
    const target = { w: 0, h: 0 };
    const gbTex = gl.createTexture(),
      gbDepth = gl.createTexture(),
      gbFb = gl.createFramebuffer();

    function sizeTargets(w, h) {
      if (target.w === w && target.h === h) return;
      target.w = w;
      target.h = h;
      gl.bindTexture(gl.TEXTURE_2D, gbTex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.bindTexture(gl.TEXTURE_2D, gbDepth);
      gl.texImage2D(
        gl.TEXTURE_2D,
        0,
        gl.DEPTH_COMPONENT24,
        w,
        h,
        0,
        gl.DEPTH_COMPONENT,
        gl.UNSIGNED_INT,
        null
      );
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, gbFb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, gbTex, 0);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, gbDepth, 0);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }

    // focus: 0 frames the whole machine, 1 the print on the plate (the Print view).
    const cam = {
      yaw: VIEWS.iso[0],
      pitch: VIEWS.iso[1],
      zoom: 1,
      tx: 0,
      ty: 0,
      vyaw: 0,
      vpitch: 0,
      focus: 0
    };
    let state = null,
      pos = [135, 135, 0],
      selected = '',
      W = 0,
      H = 0,
      queued = false,
      style = 'model',
      showCase = false;
    let headCare = {}; // heads whose care is due, from the Head care card (setHeadCare)

    // Where each touchable part sits in the machine's own space (head, spool, bed, chamber, object), and who wants to know when a frame was drawn.
    let anchors = {},
      drawHook = null,
      layerView = null,
      layerLive = 0;

    // How well the dashboard knows where the head is: "exact" (homed), "homing" (an axis is homing and is drawn
    // from its reported motion), "last" (not homed, drawn where it was last seen) or "unknown" (not homed and
    // never seen). The head's tag says so.
    let posKind = 'exact';

    // Filament, spools and heads in motion, per head name: how far the filament has run (mm), the spool's turn
    // (radians), its speed now, a feed in progress, the last filament-sensor reading, and how far a head is
    // from its dock (0) to the carriage (1).
    const fx = {
      t: 0,
      dt: 0,
      phase: {},
      spin: {},
      v: {},
      feed: {},
      det: {},
      place: {},
      busy: false,
      pulse: 1
    };
    let soundOn = false,
      audio = null;
    const reducedMotion = () =>
      !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);

    // The model's own options: the case closed, see-through or off; the
    // print on the plate (and, faintly, what is still to come); name tags.
    let caseMode = 'closed',
      showPrint = true,
      showRest = true,
      showTags = true;
    let print = null,
      printMeshes = [],
      pickNames = [];
    let slicerMeshes = [],
      partsMeshes = [],
      partsKey = '',
      loopMeshes = {},
      screenKey = '',
      shadowKey = '',
      labels = [],
      viewName = 'iso';
    let viewChanged = () => {};

    // How many of the canvas's pixels are drawn, 1 at full size. A run of frames (the head moving, a drag, a turn) steps down only
    // while drawing is measurably slow, never below half, and climbs back as soon as it is cheap again; one still frame, and the frame
    // drawn when a run of them ends, is always at full size (see render and adaptQuality). Where drawing is slow (software graphics, a
    // weak driver) each draw ended in a main-thread stall of up to a second that froze the whole page: drawing fewer pixels costs about
    // that much less, and the browser stretches the picture to the same size.
    const QUALITY_MIN = 0.5;
    let quality = 1,
      qualityAt = 0,
      drawCount = 0,
      burstNow = false,
      crispFrame = false,
      frameStill = false,
      lastDrawAt = 0,
      settleTimer = 0;
    let crispBlockedUntil = 0,
      stillBlockedUntil = 0; // a full-size frame that cost too much is not tried again for a minute
    let nothingMoves = () => true; // replaced once the drag and glide state exists (below)
    const costs = []; // the last few measured costs of frames that were part of a run (ms)
    const fit = { k: 1, dx: 0, dy: 0 }; // --twin-fit scales the view, --twin-dx and --twin-dy move it (px), all read in resize()

    function resize() {
      const r = canvas.getBoundingClientRect();
      if (!r.width || !r.height) return false;

      // The drawing renders at twice the pixels, so its ink lines come out smooth.
      const dpr =
        style === 'drawing'
          ? Math.max(2, Math.min(3, devicePixelRatio || 1))
          : Math.min(2, devicePixelRatio || 1);

      W = r.width;
      H = r.height;

      // Where the twin sits can frame it: the Printer screen draws it across the whole window and asks for the printer to sit inside the free area.
      const cs = getComputedStyle(host),
        num = n => {
          const v = parseFloat(cs.getPropertyValue(n));
          return isFinite(v) ? v : 0;
        };

      fit.k = num('--twin-fit') || 1;
      fit.dx = num('--twin-dx');
      fit.dy = num('--twin-dy');

      // A picture that is still may cost a second once (nothing else is being drawn); a frame among moving ones must be cheap.
      frameStill = nothingMoves();
      crispFrame =
        style !== 'drawing' &&
        !burstNow &&
        performance.now() >= (frameStill ? stillBlockedUntil : crispBlockedUntil);
      const k = style === 'drawing' || crispFrame ? 1 : quality;
      const w = Math.max(2, Math.round(W * dpr * k)),
        h = Math.max(2, Math.round(H * dpr * k));

      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }

      return true;
    }

    /* The box the view has to show. */
    function bounds() {
      if (style === 'drawing' && !showCase)
        return { x0: -70, x1: 340, y0: -40, y1: 370, z0: 60, z1: 540 };
      return ENVELOPE;
    }

    /* Where the Print view looks: the middle of what's printed so far, on
     * the bed wherever the bed has dropped to. */
    function printFocus() {
      const z = Math.max(0, Math.min(BED, pos[2])),
        bedTop = TIP - z;
      const h = print ? Math.min(print.top, Math.max(z, 8)) : Math.max(z, 20);
      const c = print ? print.centre : [135, 135];
      return [c[0], bedTop + h * 0.5, -c[1]];
    }

    function matrices() {
      const b = bounds(),
        box = [(b.x0 + b.x1) / 2, (b.z0 + b.z1) / 2, -(b.y0 + b.y1) / 2];
      const fp = printFocus(),
        centre = box.map((c, i) => c + (fp[i] - c) * cam.focus);
      const yaw = (cam.yaw * Math.PI) / 180,
        pitch = (cam.pitch * Math.PI) / 180;
      const dir = [
        Math.sin(yaw) * Math.cos(pitch),
        Math.sin(pitch),
        Math.cos(yaw) * Math.cos(pitch)
      ];
      const right = [Math.cos(yaw), 0, -Math.sin(yaw)],
        up = [-Math.sin(yaw) * Math.sin(pitch), Math.cos(pitch), -Math.cos(yaw) * Math.sin(pitch)];
      const target = centre.map((c, i) => c + right[i] * cam.tx + up[i] * cam.ty);
      const radius = Math.hypot(b.x1 - b.x0, b.y1 - b.y0, b.z1 - b.z0) / 2;
      const aspect = W / H;

      if (style === 'drawing') {
        // Orthographic: fit the projected box, leaving room for the title block.
        const view = lookAt(
          target.map((c, i) => c + dir[i] * 2000),
          target,
          Math.abs(pitch) > 1.5 ? [-Math.sin(yaw), 0, -Math.cos(yaw)] : [0, 1, 0]
        );
        let mx = 0,
          my = 0;

        for (const x of [b.x0, b.x1])
          for (const y of [b.y0, b.y1])
            for (const z of [b.z0, b.z1]) {
              const p = [x, z, -y, 1],
                v = [0, 1, 2].map(
                  j => view[j] * p[0] + view[4 + j] * p[1] + view[8 + j] * p[2] + view[12 + j]
                );
              mx = Math.max(mx, Math.abs(v[0]));
              my = Math.max(my, Math.abs(v[1]));
            }

        const room = showCase ? 86 : 56;

        // Wide sheets keep a column on the left for the parts list.
        const reserve = W >= 1000 ? 404 : W >= 640 ? 196 : 0,
          wd = Math.max(1, W - reserve),
          aspectEff = wd / H;
        const half = Math.max((mx * 1.1) / aspectEff, my * 1.1 + room) / cam.zoom,
          k = (2 * half) / H;
        const VP = mul(
          ortho(
            -(reserve + wd / 2) * k,
            (wd / 2) * k,
            -half - room / cam.zoom,
            half - room / cam.zoom,
            1,
            4000
          ),
          view
        );

        return { VP, eye: target.map((c, i) => c + dir[i] * 2000), pxPerMm: H / (2 * half), dir };
      }

      const fov = (26 * Math.PI) / 180;
      const dist =
        (Math.max(
          radius / Math.sin(fov / 2),
          radius / Math.sin(Math.atan(Math.tan(fov / 2) * aspect))
        ) *
          0.8) /
        (cam.zoom * fit.k);
      const eye = target.map((c, i) => c + dir[i] * dist);
      let VP = mul(perspective(fov, aspect, 40, 8000), lookAt(eye, target, [0, 1, 0]));

      if ((fit.dx || fit.dy) && W && H)
        VP = mul(
          [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, fit.dx / (W / 2), -fit.dy / (H / 2), 0, 1],
          VP
        ); // a shift in clip space moves the picture, nothing else

      return { VP, eye, dir };
    }

    const project = (VP, x, y, z) => {
      const p = [x, z, -y, 1],
        o = [0, 0, 0, 0];
      for (let j = 0; j < 4; j++)
        o[j] = VP[j] * p[0] + VP[4 + j] * p[1] + VP[8 + j] * p[2] + VP[12 + j] * p[3];
      return [((o[0] / o[3]) * 0.5 + 0.5) * W, (1 - ((o[1] / o[3]) * 0.5 + 0.5)) * H, o[3]];
    };

    const queue = () => {
      if (!queued) {
        queued = true;
        requestAnimationFrame(render);
      }
    };

    // What the parts in twin3d-motion.js and twin3d-labels.js use of this function: what was set up above, handed over once,
    // and this function's own changing values as accessors, so a part reads and writes the very same variable.
    const shared = {
      allItems,
      canvas,
      drawItem,
      dyn,
      free,
      fx,
      gbDepth,
      gbFb,
      gbTex,
      gl,
      inkSvg,
      matrices,
      P,
      project,
      queue,
      reducedMotion,
      resize,
      screenCanvas,
      sizeTargets,
      tags,
      tex,
      texture,
      upload,
      withCase,
      get anchors() {
        return anchors;
      },
      set anchors(v) {
        anchors = v;
      },
      get audio() {
        return audio;
      },
      set audio(v) {
        audio = v;
      },
      get H() {
        return H;
      },
      get headCare() {
        return headCare;
      },
      get labels() {
        return labels;
      },
      set labels(v) {
        labels = v;
      },
      get layerLive() {
        return layerLive;
      },
      set layerLive(v) {
        layerLive = v;
      },
      get layerView() {
        return layerView;
      },
      set layerView(v) {
        layerView = v;
      },
      get loopMeshes() {
        return loopMeshes;
      },
      get partsKey() {
        return partsKey;
      },
      set partsKey(v) {
        partsKey = v;
      },
      get partsMeshes() {
        return partsMeshes;
      },
      set partsMeshes(v) {
        partsMeshes = v;
      },
      get slicerMeshes() {
        return slicerMeshes;
      },
      set slicerMeshes(v) {
        slicerMeshes = v;
      },
      get pickNames() {
        return pickNames;
      },
      set pickNames(v) {
        pickNames = v;
      },
      get pos() {
        return pos;
      },
      get posKind() {
        return posKind;
      },
      get print() {
        return print;
      },
      set print(v) {
        print = v;
      },
      get printMeshes() {
        return printMeshes;
      },
      set printMeshes(v) {
        printMeshes = v;
      },
      get screenKey() {
        return screenKey;
      },
      set screenKey(v) {
        screenKey = v;
      },
      get selected() {
        return selected;
      },
      get showCase() {
        return showCase;
      },
      get showPrint() {
        return showPrint;
      },
      get showRest() {
        return showRest;
      },
      get showTags() {
        return showTags;
      },
      get soundOn() {
        return soundOn;
      },
      set soundOn(v) {
        soundOn = v;
      },
      get state() {
        return state;
      },
      get style() {
        return style;
      },
      get viewName() {
        return viewName;
      },
      get W() {
        return W;
      }
    };

    /* ---- the print on the plate, the live scene and the touchscreen: twin3d-motion.js ---- */
    const { click, follow, following, liveScene, screenUpdate, setPrint, setSlicerPlate } =
      Twin3DMotion.install(shared);

    shared.liveScene = liveScene; // part 3 draws the live scene into the ids and the drawing

    /* ---- drawing it ---- */
    function setMat(u, mat, it) {
      const c = it.colour || mat.c;
      gl.uniform3fv(u.uBase, c);
      gl.uniform1f(u.uRough, mat.r);
      gl.uniform1f(u.uMetal, mat.m);
      gl.uniform1f(u.uAlpha, it.alpha != null ? it.alpha : mat.a != null ? mat.a : 1);
      gl.uniform1f(u.uGlow, it.glow != null ? it.glow : mat.glow || 0);
      const kind =
        {
          tex: 1,
          pei: 2,
          spool: 7,
          layers: 4,
          carbon: 5,
          glass: 8,
          clear: 0,
          print: 9,
          ghost: 10,
          brushed: 11,
          thread: 12,
          flow: 13,
          belt: 14
        }[it.kind || mat.kind] || 0;

      gl.uniform1i(u.uKind, it.tex ? 1 : kind);
      if (it.tex) {
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, it.tex);
        gl.uniform1i(u.uTex, 0);
      }

      gl.uniform1f(u.uSel, it.sel || 0);
      if (kind === 7) gl.uniform4f(u.uFoot, it.t[1], it.t[2], 0, 0);
      gl.uniform1f(u.uLayerH, it.layerH || 0.2);
      gl.uniform1f(u.uFlow, it.flow || 0);
      gl.uniform3fv(u.uLamp, it.lamp || NO_LAMP);
      if (kind === 14) gl.uniform4f(u.uFoot, it.axisY ? 1 : 0, 0, 0, 0);
    }

    function drawItem(prog, it) {
      gl.uniform3fv(prog.u.uT, it.t);
      gl.uniform3fv(prog.u.uS, it.s);
      if (prog.u.uRot) gl.uniform1f(prog.u.uRot, it.rot || 0);
      if (prog.u.uClip)
        gl.uniform2f(prog.u.uClip, it.clip ? it.clip[0] : 0, it.clip ? it.clip[1] : 0);
      if (prog.u.uPlay) gl.uniform1f(prog.u.uPlay, it.play != null ? it.play : -1);
      gl.bindVertexArray(it.mesh.vao);
      gl.drawArrays(gl.TRIANGLES, 0, it.mesh.count);
    }

    function allItems(live) {
      const st = parts.map(p => ({
        mesh: p.mesh,
        mat: MAT[p.mat],
        t: [0, 0, 0],
        s: [1, 1, 1],
        id: p.id || 0,
        tex: p.tex ? tex[p.tex] : null,
        shell: p.shell,
        lining: p.lining,
        frame: p.frame,
        kind: p.kind,
        glow: p.glow,
        sel: p.pick && selected === p.pick ? 1 : 0
      }));

      return st.concat(live.items);
    }

    /* The model's case: closed as on the desk, see-through (an outline of
     * light), or off (the frame, drive and print in the open). */
    function withCase(items) {
      // Close up on the print, a closed case would only show its own wall:
      // it turns to glass for as long as the Print view is on.
      const close = cam.focus > 0.5,
        mode = caseMode === 'closed' && close ? 'glass' : caseMode;
      if (mode === 'closed' && !close) return items;
      const out = [];

      for (const it of items) {
        if (close && it.body) {
          if (!it.tex)
            out.push({
              ...it,
              mat: { ...MAT.ghost, c: lin(0.2, 0.2, 0.22), a: 0.2 },
              kind: 'ghost',
              glow: 0
            });

          continue;
        }

        const chamber = it.lining && !it.loop;
        if (mode === 'open' && (it.shell || chamber)) continue;
        if (mode === 'glass') {
          if (chamber) continue;
          if (it.shell) {
            if (it.tex && it.tex !== tex.screen) continue;
            if (!it.tex) {
              out.push({ ...it, mat: MAT.ghost, kind: 'ghost', colour: null });
              continue;
            }
          }
        }

        out.push(it);
      }

      return out;
    }

    // What a drawing really costs: until the next frame can start, less one frame's time. Software
    // graphics does its work in the browser's GPU process, which the script's own clock never sees.
    let drawMs = 0;

    const median = a => {
      const b = a.slice().sort((x, y) => x - y);
      return b.length ? b[b.length >> 1] : 0;
    };

    function render() {
      const began = performance.now();
      burstNow = began - lastDrawAt < 400; // a frame that follows another closely is part of a run; a lone one is a still picture
      lastDrawAt = began;
      clearTimeout(settleTimer);
      draw();
      const wasCrisp = crispFrame,
        wasStill = frameStill;

      requestAnimationFrame(() => {
        const ms = Math.max(0, performance.now() - began - 17);
        drawCount++;
        // The first frames build shaders and upload the model: that is start-up, not what a drawing costs.
        if (drawCount > 3) drawMs = drawCount === 4 ? ms : drawMs * 0.7 + ms * 0.3;
        if (drawCount > 3 && !document.hidden) {
          if (wasCrisp) {
            if (wasStill) stillBlockedUntil = ms > 1000 ? performance.now() + 60000 : 0;
            else crispBlockedUntil = ms > 350 ? performance.now() + 60000 : 0;
          } else {
            costs.push(Math.min(ms, 400));
            if (costs.length > 5) costs.shift();
            adaptQuality();
          }
        }

        // A run of frames at reduced size ends in one frame at full size, once nothing has drawn for a moment.
        if (style !== 'drawing' && quality < 1 && !wasCrisp) settleTimer = setTimeout(queue, 450);
      });
    }

    // Aim for draws of about 60 ms or less. A slow median (over 100 ms across five frames, so one stall does not count) draws fewer
    // pixels from the next frame on, at most down to half; when the next step up would still cost little it climbs back after 1.5 s.
    function adaptQuality() {
      if (style === 'drawing' || costs.length < 3) return;
      const now = performance.now(),
        m = median(costs);

      if (m > 100 && quality > QUALITY_MIN) {
        quality = Math.max(QUALITY_MIN, quality * 0.8);
        qualityAt = now;
        costs.length = 0;
      } else if (quality < 1 && now - qualityAt > 1500) {
        const next = Math.min(1, quality / 0.85);
        if (m * (next / quality) * (next / quality) < 45) {
          quality = next;
          qualityAt = now;
          costs.length = 0;
        }
      }
    }

    function draw() {
      queued = false;
      if (!state || !resize()) return;
      if (following()) advance(follow, performance.now());
      screenUpdate();
      const live = liveScene(),
        all = allItems(live);
      const M = matrices();

      if (style === 'drawing') {
        renderDrawing(M, all, live);
        if (drawHook) drawHook();
        return;
      }

      const items = withCase(all);
      const opaque = items.filter(it => !(it.mat.a != null && it.mat.a < 1));
      const clear = items.filter(it => it.mat.a != null && it.mat.a < 1);

      inkSvg.innerHTML = '';

      // Shadows: only when something that casts one has moved.
      // Following the G-code the head moves every frame; the shadow only needs redoing as it moves on.
      const shadowPos = following()
        ? follow.pos.map(v => Math.round(v / 4)).concat(Math.round(follow.play / 2))
        : pos.map(v => Math.round(v));
      const sk = JSON.stringify([
        shadowPos,
        state.state,
        partsKey.length,
        Object.keys(loopMeshes).map(k => loopMeshes[k].key),
        caseMode,
        cam.focus > 0.5,
        showPrint,
        print && print.file,
        state.layer && state.layer.current
      ]);

      if (sk !== shadowKey) {
        shadowKey = sk;
        gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFb);
        gl.viewport(0, 0, SH, SH);
        gl.clear(gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.DEPTH_TEST);
        gl.disable(gl.BLEND);
        gl.useProgram(P.shadow.p);
        gl.uniformMatrix4fv(P.shadow.u.uLVP, false, lightVP);
        gl.enable(gl.POLYGON_OFFSET_FILL);
        gl.polygonOffset(2, 4);
        opaque.forEach(it => drawItem(P.shadow, it));
        gl.disable(gl.POLYGON_OFFSET_FILL);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      }

      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      // The studio backdrop, then the scene over it.
      // The dark theme gets a dark studio; the printer and the print keep their own colours.
      const night = document.documentElement.getAttribute('data-theme') === 'dark';
      const bgTop = night ? lin(0.17, 0.2, 0.27) : lin(0.925, 0.945, 0.965),
        bgBot = night ? lin(0.07, 0.09, 0.13) : lin(0.8, 0.84, 0.885); // the room's sky, so the glass over it has colour to bend

      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.useProgram(P.bg.p);
      gl.uniform3fv(P.bg.u.uBgTop, bgTop);
      gl.uniform3fv(P.bg.u.uBgBot, bgBot);
      gl.uniform2f(P.bg.u.uRes, canvas.width, canvas.height);
      gl.bindVertexArray(null);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      const u = P.main.u;

      gl.useProgram(P.main.p);
      gl.uniformMatrix4fv(u.uVP, false, M.VP);
      gl.uniformMatrix4fv(u.uLVP, false, lightVP);
      gl.uniform3fv(u.uEye, M.eye);
      gl.uniform3fv(u.uKey, KEY);
      gl.uniform3fv(u.uFill, FILL);
      gl.uniform3fv(u.uBgTop, bgTop);
      gl.uniform3fv(u.uBgBot, bgBot);
      gl.uniform2f(u.uRes, canvas.width, canvas.height);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, shadowTex);
      gl.uniform1i(u.uShadow, 1);

      // The floor first, then everything solid.
      gl.uniform1i(u.uKind, 6);
      gl.uniform4f(u.uFoot, 135, 135, 330, 300);
      gl.uniform3fv(u.uT, [0, 0, 0]);
      gl.uniform3fv(u.uS, [1, 1, 1]);
      gl.uniform2f(u.uClip, 0, 0);
      gl.uniform1f(u.uPlay, -1);
      gl.uniform1f(u.uRot, 0);
      gl.uniform1f(u.uFlow, 0);
      gl.uniform3fv(u.uLamp, NO_LAMP);
      gl.bindVertexArray(floor.vao);
      gl.drawArrays(gl.TRIANGLES, 0, floor.count);
      opaque.forEach(it => {
        setMat(u, it.mat, it);
        drawItem(P.main, it);
      });

      // See-through things last, farthest first, without hiding what's behind.
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);

      const eye = M.eye,
        dist = it => {
          const c = it.mesh.centre || [0, 0, 0];
          return (
            Math.hypot(
              c[0] + it.t[0] - eye[0],
              c[2] + it.t[2] - eye[1],
              -(c[1] + it.t[1]) - eye[2]
            ) - (it.kind === 'flow' ? 8 : 0)
          );
        }; // filament dashes draw after the tube round them

      clear
        .sort((a, b) => dist(b) - dist(a))
        .forEach(it => {
          setMat(u, it.mat, it);
          drawItem(P.main, it);
        });

      gl.depthMask(true);
      gl.disable(gl.BLEND);
      gl.bindVertexArray(null);
      renderTags(M);
      if (drawHook) drawHook();
    }

    /* ---- the readings on the machine, the engineering drawing and picking: twin3d-labels.js ---- */
    const { pickAt, renderDrawing, renderTags } = Twin3DLabels.install(shared);

    window.addEventListener('dv-theme', () => queue());

    /* ---- interaction: drag to turn (with a little glide after), right-drag
     *      or Shift-drag to move, wheel or pinch to zoom, double-click to
     *      reset, click to pick ---- */
    const touches = new Map();
    let drag = null,
      spin = 0;
    let gliding = false,
      viewMoving = false; // a turn gliding to a stop; a change of view in progress

    nothingMoves = () =>
      !following() && !fx.busy && !drag && !moveDrag && !gliding && !viewMoving && !spinOn;

    /* Moving the real head from the twin. With move mode on, a drag across the
     * model carries a target over the nozzle's plane (the head moves in X and Y
     * at the nozzle tip's height; the bed moves in Z), labelled with its X and Y
     * and kept inside the printer. Letting go hands the point to the page, which
     * sends it through the same checked move command as the Move card. */
    let moveFn = null,
      moveDrag = null;
    const marker = document.createElement('div');

    marker.className = 'twin-move-marker';
    marker.hidden = true;
    marker.setAttribute('aria-hidden', 'true');
    wrap.appendChild(marker);

    function invert(m) {
      const o = new Array(16);
      o[0] =
        m[5] * m[10] * m[15] -
        m[5] * m[11] * m[14] -
        m[9] * m[6] * m[15] +
        m[9] * m[7] * m[14] +
        m[13] * m[6] * m[11] -
        m[13] * m[7] * m[10];
      o[4] =
        -m[4] * m[10] * m[15] +
        m[4] * m[11] * m[14] +
        m[8] * m[6] * m[15] -
        m[8] * m[7] * m[14] -
        m[12] * m[6] * m[11] +
        m[12] * m[7] * m[10];
      o[8] =
        m[4] * m[9] * m[15] -
        m[4] * m[11] * m[13] -
        m[8] * m[5] * m[15] +
        m[8] * m[7] * m[13] +
        m[12] * m[5] * m[11] -
        m[12] * m[7] * m[9];
      o[12] =
        -m[4] * m[9] * m[14] +
        m[4] * m[10] * m[13] +
        m[8] * m[5] * m[14] -
        m[8] * m[6] * m[13] -
        m[12] * m[5] * m[10] +
        m[12] * m[6] * m[9];
      o[1] =
        -m[1] * m[10] * m[15] +
        m[1] * m[11] * m[14] +
        m[9] * m[2] * m[15] -
        m[9] * m[3] * m[14] -
        m[13] * m[2] * m[11] +
        m[13] * m[3] * m[10];
      o[5] =
        m[0] * m[10] * m[15] -
        m[0] * m[11] * m[14] -
        m[8] * m[2] * m[15] +
        m[8] * m[3] * m[14] +
        m[12] * m[2] * m[11] -
        m[12] * m[3] * m[10];
      o[9] =
        -m[0] * m[9] * m[15] +
        m[0] * m[11] * m[13] +
        m[8] * m[1] * m[15] -
        m[8] * m[3] * m[13] -
        m[12] * m[1] * m[11] +
        m[12] * m[3] * m[9];
      o[13] =
        m[0] * m[9] * m[14] -
        m[0] * m[10] * m[13] -
        m[8] * m[1] * m[14] +
        m[8] * m[2] * m[13] +
        m[12] * m[1] * m[10] -
        m[12] * m[2] * m[9];
      o[2] =
        m[1] * m[6] * m[15] -
        m[1] * m[7] * m[14] -
        m[5] * m[2] * m[15] +
        m[5] * m[3] * m[14] +
        m[13] * m[2] * m[7] -
        m[13] * m[3] * m[6];
      o[6] =
        -m[0] * m[6] * m[15] +
        m[0] * m[7] * m[14] +
        m[4] * m[2] * m[15] -
        m[4] * m[3] * m[14] -
        m[12] * m[2] * m[7] +
        m[12] * m[3] * m[6];
      o[10] =
        m[0] * m[5] * m[15] -
        m[0] * m[7] * m[13] -
        m[4] * m[1] * m[15] +
        m[4] * m[3] * m[13] +
        m[12] * m[1] * m[7] -
        m[12] * m[3] * m[5];
      o[14] =
        -m[0] * m[5] * m[14] +
        m[0] * m[6] * m[13] +
        m[4] * m[1] * m[14] -
        m[4] * m[2] * m[13] -
        m[12] * m[1] * m[6] +
        m[12] * m[2] * m[5];
      o[3] =
        -m[1] * m[6] * m[11] +
        m[1] * m[7] * m[10] +
        m[5] * m[2] * m[11] -
        m[5] * m[3] * m[10] -
        m[9] * m[2] * m[7] +
        m[9] * m[3] * m[6];
      o[7] =
        m[0] * m[6] * m[11] -
        m[0] * m[7] * m[10] -
        m[4] * m[2] * m[11] +
        m[4] * m[3] * m[10] +
        m[8] * m[2] * m[7] -
        m[8] * m[3] * m[6];
      o[11] =
        -m[0] * m[5] * m[11] +
        m[0] * m[7] * m[9] +
        m[4] * m[1] * m[11] -
        m[4] * m[3] * m[9] -
        m[8] * m[1] * m[7] +
        m[8] * m[3] * m[5];
      o[15] =
        m[0] * m[5] * m[10] -
        m[0] * m[6] * m[9] -
        m[4] * m[1] * m[10] +
        m[4] * m[2] * m[9] +
        m[8] * m[1] * m[6] -
        m[8] * m[2] * m[5];
      const det = m[0] * o[0] + m[1] * o[4] + m[2] * o[8] + m[3] * o[12];

      return Math.abs(det) < 1e-12 ? null : o.map(v => v / det);
    }

    const apply4 = (m, v) =>
      [0, 1, 2, 3].map(i => m[i] * v[0] + m[4 + i] * v[1] + m[8 + i] * v[2] + m[12 + i] * v[3]);

    // Model millimetres (x, y, z up) are drawn as GL (x, z, -y).
    function nozzlePlanePoint(clientX, clientY) {
      const r = canvas.getBoundingClientRect(),
        inv = invert(matrices().VP);
      if (!inv || !r.width) return null;
      const nx = ((clientX - r.left) / r.width) * 2 - 1,
        ny = 1 - ((clientY - r.top) / r.height) * 2;

      const at = z => {
        const o = apply4(inv, [nx, ny, z, 1]);
        return o.map(c => c / o[3]);
      };

      const a = at(-1),
        b = at(1),
        t = (TIP - a[1]) / (b[1] - a[1]);
      if (!Number.isFinite(t) || t < 0) return null;
      const m = (state && state.machine) || {},
        lo = m.min_mm || [0, 0, 0],
        hi = m.max_mm || [270, 270, 270];
      const x = Math.min(hi[0], Math.max(lo[0], a[0] + t * (b[0] - a[0])));
      const y = Math.min(hi[1], Math.max(lo[1], -(a[2] + t * (b[2] - a[2]))));

      return [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
    }

    function showMarker(pt) {
      const c = apply4(matrices().VP, [pt[0], TIP, -pt[1], 1]);
      marker.style.left = `${((c[0] / c[3]) * 0.5 + 0.5) * W}px`;
      marker.style.top = `${(1 - ((c[1] / c[3]) * 0.5 + 0.5)) * H}px`;
      marker.dataset.label = `X ${pt[0].toFixed(1)} · Y ${pt[1].toFixed(1)}`;
      marker.hidden = false;
    }

    canvas.addEventListener('pointerdown', e => {
      canvas.setPointerCapture?.(e.pointerId);
      if (moveFn && e.button === 0 && !e.shiftKey && !touches.size && style === 'model') {
        const pt = nozzlePlanePoint(e.clientX, e.clientY);
        if (pt) {
          moveDrag = { id: e.pointerId, pt };
          cancelAnimationFrame(spin);
          gliding = false;
          showMarker(pt);
          return;
        }
      }

      cancelAnimationFrame(spin);
      gliding = false;
      cam.vyaw = cam.vpitch = 0;
      touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      drag = {
        x: e.clientX,
        y: e.clientY,
        lx: e.clientX,
        ly: e.clientY,
        lt: performance.now(),
        yaw: cam.yaw,
        pitch: cam.pitch,
        tx: cam.tx,
        ty: cam.ty,
        pan: e.button === 2 || e.shiftKey,
        moved: false,
        zoom: cam.zoom,
        spread: 0
      };
      if (touches.size === 2) {
        const [a, b] = [...touches.values()];
        drag.spread = Math.hypot(a.x - b.x, a.y - b.y);
      }
    });

    canvas.addEventListener('pointermove', e => {
      if (moveDrag && e.pointerId === moveDrag.id) {
        const pt = nozzlePlanePoint(e.clientX, e.clientY);
        if (pt) {
          moveDrag.pt = pt;
          showMarker(pt);
        }
        return;
      }

      if (!drag || !touches.has(e.pointerId)) return;
      touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (touches.size === 2 && drag.spread) {
        const [a, b] = [...touches.values()];
        cam.zoom = Math.max(
          0.6,
          Math.min(8, (drag.zoom * Math.hypot(a.x - b.x, a.y - b.y)) / drag.spread)
        );
        drag.moved = true;
        queue();
        return;
      }

      const dx = e.clientX - drag.x,
        dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 5) return;
      drag.moved = true;
      const now = performance.now(),
        dt = Math.max(8, now - drag.lt);

      if (drag.pan) {
        const k = 1.4 / cam.zoom;
        cam.tx = drag.tx - dx * k;
        cam.ty = drag.ty + dy * k;
      } else {
        cam.vyaw = ((-(e.clientX - drag.lx) * 0.4) / dt) * 16;
        cam.vpitch = (((e.clientY - drag.ly) * 0.3) / dt) * 16;
        cam.yaw = drag.yaw - dx * 0.4;
        cam.pitch = Math.max(-8, Math.min(89, drag.pitch + dy * 0.3));
        viewName = null;
        viewChanged(null);
      }

      drag.lx = e.clientX;
      drag.ly = e.clientY;
      drag.lt = now;
      queue();
    });

    const end = e => {
      if (moveDrag && e.pointerId === moveDrag.id) {
        const pt = moveDrag.pt;
        moveDrag = null;
        setTimeout(() => {
          marker.hidden = true;
        }, 900);
        if (e.type === 'pointerup' && moveFn) moveFn({ x: pt[0], y: pt[1] });
        return;
      }

      touches.delete(e.pointerId);
      if (drag && !drag.moved && e.type === 'pointerup' && onPick) {
        const t = e.target.closest && e.target.closest('[data-id]');
        if (!t) {
          const r = canvas.getBoundingClientRect();
          onPick(pickAt(e.clientX - r.left, e.clientY - r.top));
        }
      } else if (
        drag &&
        drag.moved &&
        !drag.pan &&
        !matchMedia('(prefers-reduced-motion: reduce)').matches &&
        (Math.abs(cam.vyaw) > 0.2 || Math.abs(cam.vpitch) > 0.2)
      ) {
        // Let it glide to a stop, like turning a real object.
        const glide = () => {
          cam.vyaw *= 0.92;
          cam.vpitch *= 0.88;
          cam.yaw += cam.vyaw;
          cam.pitch = Math.max(-8, Math.min(89, cam.pitch + cam.vpitch));
          render();
          if (Math.abs(cam.vyaw) > 0.03 || Math.abs(cam.vpitch) > 0.03)
            spin = requestAnimationFrame(glide);
          else gliding = false;
        };

        gliding = true;
        spin = requestAnimationFrame(glide);
      }

      if (!touches.size) drag = null;
    };

    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('contextmenu', e => e.preventDefault());
    canvas.addEventListener(
      'wheel',
      e => {
        e.preventDefault();
        cam.zoom = Math.max(0.6, Math.min(8, cam.zoom * Math.exp(-e.deltaY * 0.0012)));
        queue();
      },
      { passive: false }
    );
    canvas.addEventListener('dblclick', () => setView('iso'));
    canvas.addEventListener('keydown', e => {
      const k = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[
        e.key
      ];
      if (k) {
        e.preventDefault();
        cam.yaw += k[0];
        cam.pitch = Math.max(-8, Math.min(89, cam.pitch + k[1]));
        viewName = null;
        viewChanged(null);
        queue();
      }

      if (e.key === '+' || e.key === '=') {
        cam.zoom = Math.min(8, cam.zoom * 1.2);
        queue();
      }
      if (e.key === '-') {
        cam.zoom = Math.max(0.6, cam.zoom / 1.2);
        queue();
      }
      if (e.key === 'Escape' && onPick) onPick(null);
    });

    const tagClick = e => {
      const t = e.target.closest('[data-id]');
      if (t && onPick) onPick(t.dataset.id || null, { keyboard: e.detail === 0 });
    };

    tags.addEventListener('click', tagClick);
    inkSvg.addEventListener('click', tagClick);
    tags.addEventListener('keydown', e => {
      const t = e.target.closest && e.target.closest('[data-id]');
      if (!t || !onPick || (e.key !== 'Enter' && e.key !== ' ')) return;
      e.preventDefault();
      onPick(t.dataset.id || null, { keyboard: true });
    });

    const glideTo = { raf: 0 };

    function setView(name) {
      const [ty, tp] = VIEWS[name] || VIEWS.iso;
      const from = {
        yaw: cam.yaw,
        pitch: cam.pitch,
        zoom: cam.zoom,
        tx: cam.tx,
        ty: cam.ty,
        focus: cam.focus
      };

      // Close enough that the print fills about half the view.
      const close = name === 'print',
        fit = close ? Math.max(3, Math.min(7.5, 300 / ((print && print.size) || 60))) : 1;
      const to = {
        yaw: from.yaw + (((((ty - from.yaw) % 360) + 540) % 360) - 180),
        pitch: tp,
        zoom: fit,
        tx: 0,
        ty: 0,
        focus: close ? 1 : 0
      };

      cancelAnimationFrame(glideTo.raf);
      cancelAnimationFrame(spin);
      gliding = false;
      viewMoving = false;
      viewName = name;
      viewChanged(name);
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
        Object.assign(cam, to);
        queue();
        return;
      }

      const t0 = performance.now();

      const step = now => {
        const k = Math.min(1, (now - t0) / 500),
          e = 1 - Math.pow(1 - k, 3);
        for (const key of Object.keys(to)) cam[key] = from[key] + (to[key] - from[key]) * e;
        render();
        if (k < 1) glideTo.raf = requestAnimationFrame(step);
        else viewMoving = false;
      };

      viewMoving = true;
      glideTo.raf = requestAnimationFrame(step);
    }

    /* A slow turntable, when asked for: stops while you drag, never runs
     * with reduced motion, and draws at most 30 times a second. */
    let spinOn = false,
      spinRaf = 0,
      spinLast = 0,
      spinDrawn = 0;

    function setSpin(on) {
      spinOn = !!on && !matchMedia('(prefers-reduced-motion: reduce)').matches;
      cancelAnimationFrame(spinRaf);
      if (spinOn) {
        spinLast = performance.now();
        spinRaf = requestAnimationFrame(turn);
      }
    }

    function turn(now) {
      if (!spinOn || !wrap.isConnected) return;
      if (!drag && document.visibilityState === 'visible') {
        cam.yaw -= (now - spinLast) * 0.005;
        if (viewName) {
          viewName = null;
          viewChanged(null);
        }

        // At most about 30 a second, and no faster than the page can afford: a drawing that costs a lot waits two and a half times its cost, so
        // the turntable leaves the page most of the time however slow drawing is (the same rule as every other redraw: queueTwin).
        if (now - spinDrawn > Math.max(32, Math.min(drawMs * 2.5, 3000))) {
          spinDrawn = now;
          render();
        }
      }

      spinLast = now;
      spinRaf = requestAnimationFrame(turn);
    }

    // A change of size draws again, except while a divider is being dragged (html.is-resizing, panes.js): the picture then keeps its shape and the
    // pane moves around it, and one drawing follows when the divider is let go (the page's resize notice).
    let resizeHeld = false;
    const dragging = () => document.documentElement.classList.contains('is-resizing');
    const ro = window.ResizeObserver
      ? new ResizeObserver(() => {
          if (dragging()) resizeHeld = true;
          else queue();
        })
      : null;

    ro && ro.observe(canvas);
    window.addEventListener('resize', () => {
      if (resizeHeld && !dragging()) {
        resizeHeld = false;
        queue();
      }
    });

    const minute = setInterval(() => {
      if (state) queue();
    }, 30000);

    return {
      el: wrap,
      update(s, p, how) {
        if (state && s && s.printer_id !== state.printer_id) {
          fx.phase = {};
          fx.spin = {};
          fx.v = {};
          fx.feed = {};
          fx.det = {};
          fx.place = {};
        }

        if (s !== state) syncFrom(follow, s, print && print.file, performance.now());
        state = s;
        if (p) pos = p;
        if (how && how.pos) posKind = how.pos;
        queue();
      },
      /* The bed's measured heights as colour on the plate: a mesh from /api/printer/mesh and the card's colour ramp, or nothing to take it off. */
      setBedMesh(m, colour) {
        const on = Boolean(m && m.probed && colour);
        texture(plateArt(on ? m : null, on ? colour : null), tex.plate);
        queue();
        return on;
      },
      /* The Slicer's plate on the bed before slicing: [{ name, positions, colour }] in printer millimetres, or nothing to take it off.
       * Drawn only while nothing prints. Returns how many objects are shown. */
      setSlicerPlate(list) {
        return setSlicerPlate(list);
      },
      slicerPlateShown() {
        return slicerMeshes.length;
      },
      /* Heads whose care is due: { T0: 'overdue', T2: 'due_soon' } from the Head care card, or nothing to take the notes off. */
      setHeadCare(m) {
        headCare = m && typeof m === 'object' ? m : {};
        queue();
        return Object.keys(headCare).length;
      },
      /* Following the G-code: whether it is, and how well (for the card's
       * sync note). drift: seconds between the playhead and the last reading. */
      drawCost() {
        return drawMs;
      },
      drawQuality() {
        return quality;
      },
      /* True while filament, a spool or a head is moving: the card keeps redrawing (at the pace it can afford). */
      moving() {
        return fx.busy;
      },
      syncInfo() {
        if (!following()) return null;
        return {
          play: follow.play,
          total: follow.track.seconds,
          rate: follow.rate,
          offPath: follow.off,
          paused: follow.paused,
          live: !!follow.hasLive,
          error_mm: follow.err,
          drift: follow.pending,
          matched: follow.matched,
          readings: follow.readings
        };
      },
      select(id) {
        selected = id || '';
        queue();
      },
      /* Where a touchable part is on the picture right now, in pixels from the picture's top left corner (null when it is not in view):
       * the touch card sits beside it. fn is called after every drawing so the card follows the picture as it turns. */
      anchorOf(id) {
        const a = anchors[id];
        if (!a || !W || !H) return null;
        const p = project(matrices().VP, a[0], a[1], a[2]);
        return p[2] > 0 && isFinite(p[0]) && isFinite(p[1]) ? [p[0], p[1]] : null;
      },
      onDraw(fn) {
        drawHook = typeof fn === 'function' ? fn : null;
      },
      /* Which part is under a point of the picture (pixels from its top left corner), or null: what a press there would pick. */
      pickAt,
      /* What is moving now, for the card's note and for tests. */
      fxInfo() {
        return {
          speeds: { ...fx.v },
          feeding: Object.keys(fx.feed),
          busy: fx.busy,
          sound: soundOn,
          places: Object.fromEntries(Object.entries(fx.place).map(([k, p]) => [k, +p.t.toFixed(2)]))
        };
      },
      setView,
      setStyle(s) {
        style = s === 'drawing' ? 'drawing' : 'model';
        wrap.dataset.style = style;
        canvas.setAttribute(
          'aria-label',
          style === 'drawing'
            ? 'Engineering drawing of the printer. Drag to turn, scroll to zoom.'
            : '3D model of the printer. Drag to turn, scroll or pinch to zoom.'
        );
        queue();
      },
      setCase(on) {
        showCase = !!on;
        queue();
      },
      setCaseMode(m) {
        caseMode = ['closed', 'glass', 'open'].includes(m) ? m : 'closed';
        shadowKey = '';
        queue();
      },
      setPrint,
      /* The layer slider: look at the print as it stood after layer n (1 to the last), or null to follow the printer again. */
      setLayerView(n) {
        const m = Number.isFinite(+n) && +n >= 1 ? Math.floor(+n) : null;
        layerView = m === null || !print ? null : Math.min(m, print.layers.length);
        queue();
      },
      layerInfo() {
        return print ? { count: print.layers.length, live: layerLive, view: layerView } : null;
      },
      layerHeight(n) {
        const l = print && print.layers[n - 1];
        return l ? l.z : null;
      },
      layerColours() {
        return print ? print.bands : null;
      },
      /* print: the part on the plate; rest: what's still to print, faintly;
       * tags: the heads' name tags; spin: the turntable. */
      setOptions(o = {}) {
        if ('print' in o) showPrint = !!o.print;
        if ('rest' in o) showRest = !!o.rest;
        if ('tags' in o) showTags = !!o.tags;
        if ('sound' in o) {
          soundOn = !!o.sound;
          if (soundOn) click('detach');
        }
        if ('spin' in o) setSpin(o.spin);
        shadowKey = '';
        queue();
      },
      printInfo() {
        return print
          ? {
              file: print.file,
              layers: print.layers.length,
              top: print.top,
              objects: print.objects.slice()
            }
          : null;
      },
      onViewChange(fn) {
        viewChanged = fn;
      },
      /* fn({x, y}) is called when a drag in move mode is let go; null turns move mode off. */
      setMoveMode(fn) {
        moveFn = typeof fn === 'function' ? fn : null;
        wrap.classList.toggle('is-moving-head', !!moveFn);
        if (!moveFn) marker.hidden = true;
      },
      zoomBy(f) {
        cam.zoom = Math.max(0.6, Math.min(8, cam.zoom * f));
        queue();
      },
      /* A picture of what's on screen, with the drawing's labels baked in. */
      async download(filename) {
        render();
        const out = document.createElement('canvas');

        out.width = canvas.width;
        out.height = canvas.height;
        const x = out.getContext('2d');

        x.drawImage(canvas, 0, 0);
        const overlay = style === 'drawing' ? inkSvg : null;

        if (overlay) {
          const copy = overlay.cloneNode(true);
          copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
          copy.setAttribute('width', W);
          copy.setAttribute('height', H);
          const css = getComputedStyle(overlay);
          const s = document.createElementNS('http://www.w3.org/2000/svg', 'style');

          s.textContent = `line,rect{fill:none;stroke:#23262c;stroke-width:1}.ph{stroke:#8b9099;stroke-dasharray:14 3 2 3}.cl{stroke:#8b9099;stroke-dasharray:18 3 3 3}.ext,.dl,.tl,.zt{stroke:#6b7079}.frame{stroke-width:1.4}marker path{fill:#6b7079}text{font:600 11px ${css.fontFamily};fill:#23262c}.tk{font-size:8px;fill:#6b7079;text-transform:uppercase;letter-spacing:.06em}.zn{font-size:8.5px;fill:#6b7079}.tv{font-size:10.5px}.bv,.nv{font-size:9px;font-weight:500}.bal circle,.item circle{fill:#fff;stroke:#23262c}.item .dot{fill:#23262c;stroke:none}.item .ld{stroke:#4a4f58;stroke-width:.8}.item text{font-size:10px}.mk{stroke:#2f6fe0;fill:none;stroke-width:1.2}.proj path,.proj circle{fill:none;stroke:#23262c}.proj line{stroke:#6b7079;stroke-dasharray:8 2 2 2}.fault text,.note.fault{fill:#b3261e}`;
          copy.insertBefore(s, copy.firstChild);
          const img = new Image();

          img.src =
            'data:image/svg+xml;charset=utf-8,' +
            encodeURIComponent(new XMLSerializer().serializeToString(copy));
          await img.decode().catch(() => {});
          x.drawImage(img, 0, 0, out.width, out.height);
        }

        out.toBlob(blob => {
          if (!blob) return;
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = filename || 'printer.png';
          document.body.appendChild(a);
          a.click();
          a.remove();
          setTimeout(() => URL.revokeObjectURL(a.href), 2000);
        }, 'image/png');
      },
      destroy() {
        ro && ro.disconnect();
        clearInterval(minute);
        spinOn = false;
        cancelAnimationFrame(spinRaf);
        printMeshes.forEach(m => free(m.mesh));
        slicerMeshes.forEach(m => free(m.mesh));
        wrap.remove();
      }
    };
  }

  /* Homing, followed as it really moves. At the start of a homing move Klipper declares the axis homed at a
   * position it makes up, past the far end of the axis (the endstop plus or minus 1.5 times the travel,
   * kinematics home() in Klipper), then counts the real motion from there. Drawn as read, the bed dropped to the
   * bottom the moment Home was pressed while the real one had not moved. Those made-up numbers are a constant
   * offset from the real place, so the twin keeps drawing the axis where it was and moves it by what the printer
   * reports it moved. The offset ends when Klipper sets a real position again (a sudden jump back inside the
   * axis), when the reading inside the axis stays still for 2 s, or after 3 minutes. */
  const HOMING_STILL_MS = 2000,
    HOMING_MAX_MS = 180000,
    HOMING_JUMP_MM_S = 250;

  function newHoming() {
    return {
      last: [null, null, null],
      at: 0,
      off: [null, null, null],
      since: [0, 0, 0],
      still: [0, 0, 0]
    };
  }

  function followHoming(h, raw, lo, hi, drawn, now) {
    const pos = [],
      homing = [],
      dt = Math.max(0.05, (now - h.at) / 1000);
    for (let i = 0; i < 3; i++) {
      const v = raw[i];
      if (!Number.isFinite(v)) {
        pos.push(null);
        homing.push(false);
        continue;
      }

      const span = Math.max(1, hi[i] - lo[i]),
        slack = Math.max(5, span * 0.05);
      const outside = v < lo[i] - slack || v > hi[i] + slack;
      const last = h.last[i],
        step = last == null ? 0 : Math.abs(v - last);

      if (h.off[i] == null && outside) {
        const was =
          drawn && Number.isFinite(drawn[i])
            ? drawn[i]
            : last != null && !(last < lo[i] - slack || last > hi[i] + slack)
              ? last
              : (lo[i] + hi[i]) / 2;
        h.off[i] = Math.min(hi[i], Math.max(lo[i], was)) - v;
        h.since[i] = now;
        h.still[i] = now;
      } else if (h.off[i] != null) {
        if (step > 0.05) h.still[i] = now;
        const jumped = step > span * 0.3 && step / dt > HOMING_JUMP_MM_S;
        if (!outside && (jumped || now - h.still[i] >= HOMING_STILL_MS)) h.off[i] = null;
        else if (now - h.since[i] >= HOMING_MAX_MS) h.off[i] = null;
      }

      h.last[i] = v;
      if (h.off[i] == null) {
        pos.push(v);
        homing.push(false);
      } else {
        pos.push(Math.min(hi[i], Math.max(lo[i], v + h.off[i])));
        homing.push(true);
      }
    }

    h.at = now;

    return { pos, homing };
  }

  return {
    create,
    ENVELOPE,
    BODY,
    sync: { newFollow, buildTrack, timeAtByte, posAt, nearest, syncFrom, advance, extrudingAt },
    fx: { feedEvent, feedSpeed, feedLength, activeSpeed, flowAlpha, spoolTurn, beltRun, lampOf },
    homing: { newHoming, followHoming, HOMING_STILL_MS }
  };
})();

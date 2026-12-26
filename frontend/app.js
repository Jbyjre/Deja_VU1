// Small helpers, the server check and the online demo's routing. The
// dashboard's main scripts are app.js, app-demo.js, app-shell.js,
// app-modules.js, app-print.js, app-extras.js and app-start.js. They are
// classic scripts that share one global scope, so index.html has to keep that
// order.
// Without a connected printer the backend returns no figures, and the
// dashboard shows empty states until demo data is switched on, which adds
// ?demo=1 to every request. Practice figures always carry a badge.

// small helpers

const $ = id => document.getElementById(id);

// The page's security policy (backend/security_headers.py) refuses inline
// onerror and onload, so markup that a script builds uses data attributes and
// these two listeners act on them. The events don't bubble, so they are caught
// on the way down. data-hide-on-error removes a picture that can't be loaded,
// and data-tiny-check marks one of 64 pixels or less with is-tiny.
document.addEventListener(
  'error',
  e => {
    const el = e.target;
    if (el && el.tagName === 'IMG' && el.hasAttribute('data-hide-on-error')) el.remove();
  },
  true
);
document.addEventListener(
  'load',
  e => {
    const el = e.target;
    if (el && el.tagName === 'IMG' && el.hasAttribute('data-tiny-check'))
      el.classList.toggle('is-tiny', el.naturalWidth <= 64);
  },
  true
);

// Live readings arrive four times a second. Writing the same text or markup
// back still makes the browser measure that part of the page again, and
// restarts animations inside it, so these write only when the value has
// changed.
function setText(el, text) {
  if (!el) return;
  text = String(text);
  if (el.textContent !== text) el.textContent = text;
}

function setHTML(el, html) {
  if (!el) return;
  if (el._html !== html) {
    el.innerHTML = html;
    el._html = html;
  }
}

// A press counts only if its button is still there when the finger lifts. What
// redraws a button every second waits that long: afterPress(el, draw).
const press = { on: null, end: 0, waiting: new Map() };

document.addEventListener(
  'pointerdown',
  e => {
    clearTimeout(press.end); // of a press just before this one
    press.on = e.target;
  },
  true
);

function pressEnds() {
  press.on = null;
  const draws = [...press.waiting.values()];
  press.waiting.clear();
  draws.forEach(draw => draw());
}

for (const type of ['pointerup', 'pointercancel'])
  document.addEventListener(
    type,
    () => (press.end = setTimeout(pressEnds, 60)), // the click comes first
    true
  );
window.addEventListener('blur', pressEnds);

const pressedIn = el => !!(el && press.on && el.contains(press.on));

function afterPress(el, draw) {
  if (pressedIn(el)) press.waiting.set(el, draw);
  else draw();
}

function setVar(el, name, value) {
  if (el && el.style.getPropertyValue(name) !== value) el.style.setProperty(name, value);
}

function esc(text) {
  return String(text).replace(
    /[&<>"']/g,
    c =>
      ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
      })[c]
  );
}

// A file name, escaped, that may wrap only after "_", "-", "." or a space:
// "benchy_gear_vase.gcode" breaks before "gcode".
function escName(text) {
  return esc(text).replace(/([_.\-])(?=[^_.\-])/g, '$1<wbr>');
}

// Which module has each data route (the server lists them with the modules),
// and which modules are off. A route of a switched-off module would answer
// 403, which browsers log as an error, so it isn't asked and the caller gets
// {module_disabled: true} at once. Refreshed when the module list is read,
// when a module is toggled here, and at least every 20 s for a switch on
// another device.
const modGate = {
  routes: {},
  off: new Set(),
  locked: new Set(),
  at: 0,
  pending: null,
  idOf: {},
  nameOf: {},
  kindOf: {}
};

function noteModules(body) {
  if (!body || !Array.isArray(body.modules)) return;
  modGate.off = new Set(body.modules.filter(m => !m.enabled).map(m => m.id));
  // off for this run by the server
  modGate.locked = new Set(body.modules.filter(m => m.locked_off).map(m => m.id));
  body.modules.forEach(m => {
    modGate.idOf[m.name] = m.id;
    modGate.nameOf[m.id] = m.name;
    modGate.kindOf[m.id] = m.kind;
  });
  if (body.routes) modGate.routes = body.routes;
  modGate.at = Date.now();
  syncModuleBodies();
  syncSettingSwitches();
  document.dispatchEvent(new Event('dv-modules'));
}

// The camera, time-lapses and continue on another device have their switch in
// their own card: <input data-setting-module="camera">.
function syncSettingSwitches() {
  document.querySelectorAll('[data-setting-module]').forEach(input => {
    if (!input.disabled) input.checked = !modGate.off.has(input.dataset.settingModule);
  });
}

document.addEventListener('change', async e => {
  const input = e.target.closest && e.target.closest('[data-setting-module]');
  if (!input) return;
  const id = input.dataset.settingModule,
    want = input.checked,
    name = input.dataset.settingName || 'This setting';

  input.disabled = true;
  const { ok, body } = await postJSON(api(`/api/modules/${id}/toggle`), { enabled: want });

  input.disabled = false;
  if (!ok) {
    input.checked = !want;
    toast(
      `Couldn't change ${name.toLowerCase()}: ${body.error || 'the server refused'}`,
      'bad',
      6000
    );
    return;
  }

  if (want) modGate.off.delete(id);
  else modGate.off.add(id);
  syncModuleBodies();
  toast(want ? `${name} is on` : `${name} is off`, 'ok', 2200);
  refreshAll();
});

// Controls that belong to a module ([data-module-body]) hide while it is off,
// and its [data-module-off] slot says so with the switch.
function syncModuleBodies() {
  document.querySelectorAll('[data-module-body]').forEach(el => {
    el.hidden = modGate.off.has(el.dataset.moduleBody);
  });
  document.querySelectorAll('[data-module-off]').forEach(el => {
    const off = modGate.off.has(el.dataset.moduleOff);
    el.hidden = !off;
    if (off && !el.firstElementChild)
      el.innerHTML = moduleDisabledEmpty(modGate.nameOf[el.dataset.moduleOff] || 'This module');
    if (!off) el.innerHTML = '';
  });
}

function freshModules() {
  if (Date.now() - modGate.at < 20000) return null;
  if (!modGate.pending) {
    modGate.pending = fetch('/api/modules')
      .then(r => r.json())
      .then(noteModules)
      .catch(() => {})
      .finally(() => {
        modGate.pending = null;
      });
  }

  return modGate.pending;
}

// Is there a dashboard server here? On a static host every /api request fails,
// and each card would show "No printer connected" and offer demo data that
// can't run. So one request asks first: JSON from /api/health means yes; a
// network error, a 404 or a web page means no. After a no, requests aren't
// sent and each caller gets the same answer at once.
const server = { missing: false, checked: null };
const SERVER_MISSING =
  "The Deja Vu1 server isn't running at this address, so this part can't work here.";

function serverMissing() {
  return server.missing;
}

function serverMissingBody() {
  return { error: SERVER_MISSING, server_missing: true, connected: false, demo: false };
}

async function checkServer() {
  let here = false;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 8000);

  try {
    // The public copy (theme-boot.js sets DVStaticHost) has no server, so skip
    // the wait for the host's 404.
    if (!window.DVStaticHost) {
      const response = await fetch('/api/health', { cache: 'no-store', signal: stop.signal });
      here =
        response.status !== 404 &&
        (response.headers.get('content-type') || '').includes('application/json');
    }
  } catch (_) {
    here = false;
  } finally {
    clearTimeout(timer);
  }

  if (!here) here = await startTour();
  server.missing = !here;
  if (server.missing) showServerMissing();

  return here;
}

// The online demo. Without a server the page answers its own /api requests
// from a recording of the practice printers (frontend/demo/, made by
// tools/online-demo/record.py): every answer the dashboard asks for, for each
// of the three, and 150 seconds of the live feed on a loop. The main printer
// actions and the Bambu/MakerWorld converter run in a small simulation over it
// (tourSim, app-demo.js), labelled as the demo; other changes say it's a
// recording. A real install answers /api/health and so can't end up here.
const realFetch = window.fetch.bind(window);
const tour = {
  on: false,
  rec: null,
  started: 0,
  misses: new Set(),
  sim: {
    printers: {},
    added: [],
    deleted: new Set(),
    folders: [],
    folderOf: {},
    console: {},
    queued: {},
    logbook: {},
    maint: {},
    bedClear: {},
    layer: {},
    rules: [],
    ruleLog: [],
    ruleWas: {},
    ruleTimer: 0
  }
};
const TOUR_SPEED = 12; // simulated prints run at 12x so a demo visitor sees them move
const TOUR_REFUSED = 'Not in the online demo: it needs the app on your computer.';
const TOUR_IGNORED = new Set(['demo', 'since', 'v', 't', '_', 'device']);

function tourOn() {
  return tour.on;
}

async function startTour() {
  try {
    // theme-boot.js starts this download on the public copy, before the
    // scripts load; a body can be read once.
    const early = window.DVDemoRecording;
    window.DVDemoRecording = null;
    const r = await (early || realFetch('demo/recording.json', { cache: 'no-cache' }));
    if (!r.ok || !(r.headers.get('content-type') || '').includes('json')) return false;
    tour.rec = await r.json();
  } catch (_) {
    return false;
  }

  tour.on = true;
  tour.started = Date.now();
  demoOn = true;
  window.fetch = tourFetch;
  document.documentElement.classList.add('is-tour');
  showTourBar();
  setTimeout(() => {
    const toggle = $('demo-toggle');
    if (toggle) {
      toggle.checked = true;
      toggle.disabled = true;
      toggle.title = 'The online demo always shows the demo printers';
    }

    if (window.Workshop) Workshop.reconnect();
  }, 0);

  return true;
}

/* The same key as tools/online-demo/record.py key_for(). */
function tourKey(path, params) {
  const kept = [...params.entries()]
    .filter(([k]) => !TOUR_IGNORED.has(k))
    .sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  return path + (kept.length ? '?' + kept.map(([k, v]) => `${k}=${v}`).join('&') : '');
}

function tourReply(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' }
  });
}

function tourFrame() {
  const frames = tour.rec.frames,
    step = (tour.rec.step || 1) * 1000;
  const n = Math.floor((Date.now() - tour.started) / step);
  return {
    at: n,
    i: n % frames.length,
    loop: Math.floor(n / frames.length),
    frame: frames[n % frames.length]
  };
}

// Events replay each time round, with new ids so the dashboard takes them as
// new.
function tourEvents(since) {
  const { at, loop } = tourFrame(),
    len = tour.rec.frames.length,
    out = [];
  [loop - 1, loop].forEach(l => {
    if (l < 0) return;
    tour.rec.events.forEach(({ frame, event }) => {
      const id = l * 100000 + event.id;
      // the time it happens in this playback
      const when = new Date(tour.started + (l * len + frame) * (tour.rec.step || 1) * 1000);
      const local = new Date(when.getTime() - when.getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 19);
      if (l * len + frame <= at && id > since) out.push({ ...event, id, time: local });
    });
  });

  if (window.DemoDeck) out.push(...DemoDeck.events(since));

  return out;
}

async function tourText(name) {
  const own = window.DemoSlicer && (await DemoSlicer.text(name)); // a plate the visitor sliced
  if (own) return own;
  const r = await realFetch(`demo/files/${encodeURIComponent(name)}`);
  return r.ok ? r.text() : null;
}

async function tourGet(url) {
  const path = url.pathname,
    q = url.searchParams;
  const printer = q.get('printer') || tour.rec.default_printer;
  // answers that follow what the visitor did (demo-controls.js)
  const set = window.DemoDeck && (await DemoDeck.answer(path, printer));
  if (set) return tourReply(set);
  const sliced = window.DemoSlicer && DemoSlicer.get(url, printer);
  if (sliced) return sliced;
  if (path === '/api/live/snapshot')
    return tourReply({
      seq: tourFrame().at,
      t: Date.now() / 1000,
      state: tourState(printer),
      event_id: 0,
      time_scale: 1
    });

  if (path === '/api/printer')
    return tourReply({ ...tourState(printer), connected: true, demo: true });
  if (path === '/api/fleet')
    return tourReply({ printers: tourFrame().frame.fleet.map(tourFleetCard) });
  if (path === '/api/camera/snapshot')
    return new Response(await tourCameraFrame(printer), {
      status: 200,
      headers: { 'Content-Type': 'image/svg+xml' }
    });

  if (path === '/api/printer/control/console')
    return tourReply({ log: tourConsole(printer), connected: true, demo: true });
  if (path === '/api/fleet/queues' || path === '/api/queue') {
    const rec = tour.rec.get[tourKey(path, new URLSearchParams({ printer }))];
    if (rec !== undefined) {
      const body = JSON.parse(JSON.stringify(tour.rec.bodies[rec].body));
      const extra = pid => tour.sim.queued[pid] || [];

      // "Part removed, bed clear" in the online demo: the recorded hold clears here.
      const cleared = (q, pid) => {
        if (q.bed && q.bed.state === 'awaiting_clear' && tour.sim.bedClear[pid] === q.bed.job_key)
          q.bed = { state: 'clear', file: q.bed.file };
      };

      if (path === '/api/queue' && Array.isArray(body.items)) {
        body.items = body.items.concat(extra(printer));
        cleared(body, printer);
      }
      if (path === '/api/fleet/queues' && body.queues)
        Object.entries(body.queues).forEach(([pid, q]) => {
          q.items = (q.items || []).concat(extra(pid));
          cleared(q, pid);
        });

      return tourReply(body, tour.rec.bodies[rec].status);
    }
  }

  if (path === '/api/layercheck' && tour.sim.layer[printer])
    return tourReply(tour.sim.layer[printer].body, tour.sim.layer[printer].status);
  if (path === '/api/maintenance' || path === '/api/maintenance/history') {
    // "Mark done" in the online demo: the recorded task starts its count again here.
    const rec = tour.rec.get[tourKey(path, new URLSearchParams({ printer }))];
    const done = tour.sim.maint[printer] || [];

    if (rec !== undefined && done.length) {
      const body = JSON.parse(JSON.stringify(tour.rec.bodies[rec].body));
      if (path === '/api/maintenance/history') {
        body.history = done
          .slice()
          .reverse()
          .concat(body.history || []);
      } else if (Array.isArray(body.tasks)) {
        body.tasks.forEach(t => {
          const d = done.find(x => x.task_id === t.id);
          if (!d) return;
          const reset = r => r.replace(/^[\d.]+ of/, '0 of');
          Object.assign(t, {
            status: 'ok',
            percent: 0,
            last_done_at: d.completed_at,
            reason: reset(t.reason || ''),
            all_reasons: (t.all_reasons || []).map(reset),
            usage_since: { days_since: 0, hours_since: 0, prints_since: 0 }
          });
        });

        body.summary = { overdue: 0, due_soon: 0, ok: 0 };
        body.tasks.forEach(t => {
          body.summary[t.status] = (body.summary[t.status] || 0) + 1;
        });
      }

      return tourReply(body, tour.rec.bodies[rec].status);
    }
  }

  if (path === '/api/automations') return tourReply({ rules: tour.sim.rules });
  if (path === '/api/automations/log') return tourReply({ log: tour.sim.ruleLog });
  if (path === '/api/logbook') {
    const mine = (tour.sim.logbook[printer] || []).slice().reverse(),
      q = (url.searchParams.get('q') || '').toLowerCase().split(/\s+/).filter(Boolean);
    const rows = mine.filter(e =>
      q.every(w => (e.problem + ' ' + e.fix).toLowerCase().includes(w))
    );

    return tourReply({
      printer,
      entries: rows,
      open: rows.filter(e => !e.fix).length,
      connected: true,
      demo: true
    });
  }

  if (path === '/api/files') {
    const base = tour.rec.get[tourKey(path, new URLSearchParams({ printer }))];
    if (base !== undefined) {
      const body = JSON.parse(JSON.stringify(tour.rec.bodies[base].body));
      if (Array.isArray(body.files)) {
        body.files = body.files
          .filter(f => !tour.sim.deleted.has(f.name))
          .concat(tour.sim.added.filter(f => !body.files.some(b => b.name === f.name)));
        body.files.forEach(f => {
          if (tour.sim.folderOf[f.name]) f.folder = tour.sim.folderOf[f.name];
          else delete f.folder;
        });
        body.folders = [
          ...new Set([...tour.sim.folders, ...Object.values(tour.sim.folderOf)])
        ].sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }));
      }

      return tourReply(body, tour.rec.bodies[base].status);
    }
  }

  if (path === '/api/print/preview') {
    // The layers of the file on the plate here: a print started in the demo is
    // drawn from its own G-code.
    const file = tourState(printer).current_file;
    if (!file) return tourReply({ file: null, reason: 'Nothing is printing' });
    const hit = tour.rec.get[tourKey(path, new URLSearchParams({ printer, file }))];
    if (hit === undefined)
      return tourReply({ file, reason: `the online demo holds no copy of ${file}` });
    const { status, body } = await tourBody(hit);
    return tourReply(body, status);
  }

  if (path === '/api/live/events') return tourReply({ events: tourEvents(+(q.get('since') || 0)) });
  if (path === '/api/errors/guide') {
    // The app reads Snapmaker's guides from their wiki. The demo has no server
    // for that, so it links to the page.
    const slug = q.get('slug') || '';
    return tourReply({
      ok: false,
      status: 503,
      error:
        "The online demo doesn't read Snapmaker's wiki. The app opens the guide here, with its pictures and videos.",
      url:
        /^[A-Za-z0-9_./&-]+$/.test(slug) && !slug.includes('..')
          ? `https://wiki.snapmaker.com/en/snapmaker_u1/${slug}`
          : null
    });
  }

  if (path === '/api/files/raw')
    return realFetch(`demo/files/${encodeURIComponent(q.get('name') || '')}`);
  if (path === '/api/files/thumb')
    return realFetch(`demo/thumbs/${encodeURIComponent(q.get('name') || '')}.png`);
  if (path === '/api/files/lines') {
    // The same answer as gcode_tools.view_lines on the server.
    const text = await tourText(q.get('name') || '');
    if (text === null) return tourReply({ error: 'File not found' }, 404);
    const lines = text.split(/\r\n|\r|\n/);
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    const offset = Math.max(0, +(q.get('offset') || 0)),
      limit = Math.max(1, Math.min(1000, +(q.get('limit') || 200)));
    const find = (q.get('q') || '').toLowerCase();

    if (find) {
      const hits = [];
      lines.forEach((l, i) => {
        if (l.toLowerCase().includes(find)) hits.push(i);
      });
      return tourReply({
        total: lines.length,
        matches: hits.length,
        lines: hits.slice(0, limit).map(i => ({ n: i + 1, text: lines[i] }))
      });
    }

    return tourReply({
      total: lines.length,
      offset,
      lines: lines.slice(offset, offset + limit).map((text, i) => ({ n: offset + i + 1, text }))
    });
  }

  const params = new URLSearchParams(q);

  params.set('printer', printer);
  const hit = tour.rec.get[tourKey(path, params)];
  if (hit === undefined) tour.misses.add(tourKey(path, params));
  if (hit === undefined)
    return tourReply(
      { error: "This part isn't in the online demo's recording", connected: false, demo: false },
      404
    );

  const { status, body } = await tourBody(hit);

  return tourReply(body, status);
}

/* Large recorded answers live in their own files (record.py, LARGE). */
const tourLarge = new Map();

async function tourBody(hit) {
  const { status, body } = tour.rec.bodies[hit];
  if (!body || !body.__file__) return { status, body };
  if (!tourLarge.has(hit))
    tourLarge.set(
      hit,
      realFetch('demo/' + body.__file__).then(r => r.json())
    );

  return { status, body: await tourLarge.get(hit) };
}

async function tourAnswerFull(key) {
  const hit = tour.rec.get[key];
  return hit === undefined ? null : tourBody(hit);
}

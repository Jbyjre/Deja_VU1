/* wall.js: the Printers screen with each printer's camera picture, and a wall of cameras (COCKPIT.2).
 *
 * Every printer card on Printer › All printers gets its latest camera picture at the top (`.fc-cam`, a button: one press opens that
 * printer's own screen). A switch above the list lays the printers out as Cards (the picture, the ring and the readings) or as a Wall
 * (the pictures large, each with its state, progress and heads under it). Both are remembered. A second switch turns the pictures off.
 *
 * The pictures are stills (`/api/camera/snapshot?printer=<id>`), fetched a few at a time and only for a tile that is on screen
 * (wall-logic.js decides when). A printer that is not answering keeps its last picture, labelled with its age; no picture is ever
 * drawn from guesses. The card itself is drawn by workshop-part5.js `renderFleet`, which announces the printers with `dv-fleet`. */
const Wall = (() => {
  const VIEW_KEY = 'dejavu1.fleet.view';
  const PICS_KEY = 'dejavu1.fleet.pictures';
  const L = WallLogic;
  const slots = new Map(); // printer id -> one picture area's state
  let view = store.get(VIEW_KEY) === 'wall' ? 'wall' : 'cards';
  let pictures = store.get(PICS_KEY) !== '0';
  let printers = [];
  let inFlight = 0;
  let timer = null;
  let seenObserver = null;

  const $ = id => document.getElementById(id);
  const grid = () => $('fleet-grid');
  const same = (el, text) => { if (el && el.textContent !== text) el.textContent = text; };

  /* -- the switches above the list ------------------------------------------------------------------------------------- */

  function controls() {
    if ($('fw-controls')) return;
    const head = document.querySelector('#tab-fleet .card-head');
    if (!head) return;
    const box = document.createElement('div');
    box.className = 'fw-controls';
    box.id = 'fw-controls';
    box.innerHTML = `
      <div class="pill-toggle" id="fw-view" role="group" aria-label="How the printers are laid out">
        <button type="button" data-fw-view="cards" aria-pressed="${view === 'cards'}" class="${view === 'cards' ? 'active' : ''}">Cards</button>
        <button type="button" data-fw-view="wall" aria-pressed="${view === 'wall'}" class="${view === 'wall' ? 'active' : ''}">Wall of cameras</button>
      </div>
      <label class="fw-pics"><input type="checkbox" id="fw-pictures"${pictures ? ' checked' : ''}> <span>Camera pictures</span></label>`;
    head.insertBefore(box, $('fleet-live-badge'));
    box.addEventListener('click', e => {
      const b = e.target.closest('[data-fw-view]');
      if (b) setView(b.dataset.fwView);
    });
    $('fw-pictures').addEventListener('change', e => setPictures(e.target.checked));
  }

  function setView(next) {
    view = next === 'wall' ? 'wall' : 'cards';
    store.set(VIEW_KEY, view);
    document.querySelectorAll('#fw-view [data-fw-view]').forEach(b => {
      const on = b.dataset.fwView === view;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', String(on));
    });
    applyView();
  }

  function setPictures(on) {
    pictures = !!on;
    store.set(PICS_KEY, pictures ? '1' : '0');
    if (!pictures) slots.forEach(clearPicture);
    slots.forEach(paint);
    tick();
  }

  function applyView() {
    const g = grid();
    if (!g) return;
    g.dataset.view = view;
    g.classList.toggle('is-wall', view === 'wall');
  }

  /* -- one printer's picture area ---------------------------------------------------------------------------------------- */

  function slotFor(card) {
    const id = card.dataset.printer;
    let slot = slots.get(id);
    if (slot && slot.el.isConnected && card.contains(slot.el)) return slot;
    if (slot) release(slot);
    const name = (card.querySelector('.fc-name') || {}).textContent || id;
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'fc-cam';
    el.dataset.cam = id;
    el.dataset.camState = 'waiting';
    el.setAttribute('aria-label', `Open printer ${name.trim()}`);
    el.innerHTML = '<img class="fc-cam-img" alt="" hidden><span class="fc-cam-note"></span><span class="fc-cam-tag" hidden></span>';
    const after = card.querySelector('.fc-head');
    card.insertBefore(el, after ? after.nextSibling : card.firstChild);
    slot = { id, el, card, img: el.querySelector('img'), note: el.querySelector('.fc-cam-note'), tag: el.querySelector('.fc-cam-tag'),
      url: null, at: 0, has: false, demo: false, error: '', moduleOff: false, failures: 0, last: 0, busy: false, visible: false };
    el.addEventListener('click', () => Workshop.selectPrinter(id, card));
    slots.set(id, slot);
    observe(slot);
    return slot;
  }

  function release(slot) {
    if (seenObserver) seenObserver.unobserve(slot.el);
    clearPicture(slot);
    slots.delete(slot.id);
  }

  function clearPicture(slot) {
    if (slot.url) URL.revokeObjectURL(slot.url);
    slot.url = null;
    slot.has = false;
    slot.demo = false;
    slot.img.removeAttribute('src');
    slot.img.hidden = true;
  }

  function observe(slot) {
    if (!('IntersectionObserver' in window)) { slot.visible = true; return; }
    if (!seenObserver) {
      seenObserver = new IntersectionObserver(entries => {
        for (const entry of entries) {
          const found = [...slots.values()].find(s => s.el === entry.target);
          if (found) found.visible = entry.isIntersecting;
        }
        tick();
      }, { rootMargin: '120px' });
    }
    seenObserver.observe(slot.el);
  }

  function row(id) { return printers.find(p => p.id === id) || {}; }
  const recording = () => typeof tour !== 'undefined' && tour.on;

  function paint(slot) {
    const p = row(slot.id);
    const age = slot.at ? (Date.now() - slot.at) / 1000 : 0;
    const cap = L.caption({ pictures, recording: recording(), moduleOff: slot.moduleOff, lost: !!p.link_lost, error: slot.error, has: slot.has, ageS: age, demo: slot.demo });
    slot.el.dataset.camState = cap.key;
    slot.el.dataset.tone = cap.tone;
    slot.el.classList.toggle('has-picture', slot.has);
    slot.note.hidden = !cap.note;
    same(slot.note, cap.note ? cap.text : '');
    slot.tag.hidden = cap.note;
    same(slot.tag, cap.note ? '' : cap.text);
  }

  function url(id) {
    const demo = typeof demoOn !== 'undefined' && demoOn ? '&demo=1' : '';
    return `/api/camera/snapshot?printer=${encodeURIComponent(id)}${demo}&t=${Date.now()}`;
  }

  async function load(slot) {
    slot.busy = true;
    inFlight++;
    slot.last = Date.now();
    try {
      const r = await fetch(url(slot.id), { cache: 'no-store' });
      if (!r.ok || (r.headers.get('Content-Type') || '').includes('json')) {
        const body = await r.json().catch(() => ({}));
        const why = L.failureWords(r.status, body);
        slot.moduleOff = why.moduleOff;
        throw new Error(why.text);
      }
      slot.moduleOff = false;
      const blob = await r.blob();
      const picture = URL.createObjectURL(blob);
      const probe = new Image();
      probe.src = picture;
      let readable = true;
      await probe.decode().catch(() => { readable = false; });
      if (!slots.has(slot.id) || slots.get(slot.id) !== slot) { URL.revokeObjectURL(picture); return; }
      if (!readable || !probe.naturalWidth || !probe.naturalHeight) {
        URL.revokeObjectURL(picture); // half a frame or something that is not a picture: keep the last good one, say so
        throw new Error('The camera sent something that is not a picture.');
      }
      slot.img.src = picture;
      slot.img.hidden = false;
      if (slot.url) URL.revokeObjectURL(slot.url);
      slot.url = picture;
      slot.el.style.setProperty('--cam-ar', `${probe.naturalWidth} / ${probe.naturalHeight}`);
      slot.at = Date.now();
      slot.has = true;
      slot.demo = blob.type.includes('svg');
      slot.error = '';
      slot.failures = 0;
    } catch (e) {
      slot.failures++;
      slot.error = (e && e.message) || 'The camera did not answer.';
      if (slot.moduleOff) clearPicture(slot); // a switched-off camera shows no old picture
    } finally {
      slot.busy = false;
      inFlight--;
      paint(slot);
    }
  }

  /* -- the rhythm ------------------------------------------------------------------------------------------------------- */

  function tick() {
    if (!slots.size) return;
    slots.forEach(paint);
    if (!pictures || recording() || document.hidden) return;
    const entries = [...slots.values()].map(s => ({ id: s.id, visible: s.visible, busy: s.busy, skip: !!row(s.id).link_lost,
      last: s.last, failures: s.failures }));
    for (const id of L.due(entries, Date.now(), inFlight)) {
      const slot = slots.get(id);
      if (slot) load(slot);
    }
  }

  function sync(list) {
    printers = list || [];
    controls();
    applyView();
    const g = grid();
    if (!g) return;
    const cards = [...g.querySelectorAll('.fleet-card')];
    const ids = new Set(cards.map(c => c.dataset.printer));
    [...slots.values()].filter(s => !ids.has(s.id)).forEach(release);
    for (const card of cards) {
      const slot = slotFor(card);
      bar(card, row(card.dataset.printer));
      paint(slot);
    }
    if (!timer) timer = setInterval(tick, 1000);
    tick();
  }

  /* The thin progress bar that stands in for the ring in the wall. */
  function bar(card, p) {
    const info = card.querySelector('.fc-info');
    if (!info) return;
    let b = card.querySelector('.fw-bar');
    if (!b) {
      b = document.createElement('div');
      b.className = 'fw-bar';
      b.setAttribute('role', 'progressbar');
      b.setAttribute('aria-label', 'Progress');
      b.setAttribute('aria-valuemin', '0');
      b.setAttribute('aria-valuemax', '100');
      b.innerHTML = '<i></i>';
      info.insertBefore(b, info.firstChild);
    }
    const pc = L.percent(p);
    const idle = pc === null || p.state === 'ready';
    b.hidden = idle;
    if (!idle) {
      b.setAttribute('aria-valuenow', String(pc));
      b.firstElementChild.style.width = `${pc}%`;
    }
  }

  window.addEventListener('dv-fleet', e => sync(e.detail));
  document.addEventListener('visibilitychange', tick);

  return { sync, setView, setPictures, state: () => ({ view, pictures, slots: slots.size, inFlight }) };
})();
window.Wall = Wall;

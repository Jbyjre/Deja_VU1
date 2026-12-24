/* farm-cams.js: the printers' own pictures on Printer > All printers. Each printer card carries one picture
 * (`.fc-cam`, drawn by workshop-part5.js `renderFleet`); this file asks for them, one printer at a time, and lays the
 * printers out as cards or as a wall. The first half is pure (when to ask whom, and the words under a picture) and runs
 * in Node in tests/test_farm_cams.py; the second half is the page.
 *
 * Why one at a time and slowly: a browser keeps six connections to one address, a printer's camera is a small computer
 * on Wi-Fi, and a wall of eight live streams would starve everything else. So a picture is a single still, asked for when
 * it is due: every 3 s while a printer prints, every 8 s while it waits, every 20 s when it is not answering, and only
 * for a card that is on screen, on a page that is shown. A picture is never invented: no answer means the last picture
 * dimmed, with the printer's own words, or the words alone.
 */
'use strict';
const FarmCams = (() => {
  const LAYOUT_KEY = 'dejavu1.fleet.layout';
  const PICTURES_KEY = 'dejavu1.fleet.pictures';
  const ASK_TIMEOUT_MS = 8000;

  /* ---- pure ---- */

  /* Seconds between pictures of one printer. */
  function every(row) {
    if (!row) return 8;
    if (row.link_lost) return 20;
    return row.state === 'printing' ? 3 : 8;
  }

  /* The printer to ask next, or null. `cams` are { id, visible, busy, at (when it was last asked, 0 for never), every }.
   * Only a card on screen is asked, never one that is waiting for an answer, and the one most overdue goes first. */
  function pick(cams, now) {
    let best = null;
    let most = -Infinity;
    cams.forEach(c => {
      if (!c.visible || c.busy) return;
      const late = c.at ? now - c.at - (c.every || 8) * 1000 : Infinity;
      if (late >= 0 && late > most) {
        best = c.id;
        most = late;
      }
    });

    return best;
  }

  /* Cards or wall. A choice the person made stays; without one, four printers or more start as a wall. */
  function layoutFor(choice, count) {
    if (choice === 'wall' || choice === 'cards') return choice;
    return count >= 4 ? 'wall' : 'cards';
  }

  /* What the picture box says. `cam`: { url (a picture is on show), kind ('photo', 'demo'), okAt, error, asked }. */
  function say(cam, now) {
    if (!cam) return { text: '', note: '', stale: false };
    const age = cam.okAt ? Math.max(0, (now - cam.okAt) / 1000) : null;
    const ago =
      age === null
        ? ''
        : typeof TwinSure !== 'undefined'
          ? TwinSure.ago(age)
          : `${Math.round(age)} s ago`;

    if (cam.url) {
      if (cam.error) return { text: '', note: `${cam.error} Last picture ${ago}.`, stale: true };
      return {
        text: '',
        note: cam.kind === 'demo' ? 'Demo picture, not a photo' : ago ? `Picture ${ago}` : '',
        stale: false
      };
    }

    if (cam.error) return { text: cam.error, note: '', stale: false };

    return {
      text: cam.asked ? 'Waiting for the camera' : 'No picture yet',
      note: '',
      stale: false
    };
  }

  /* The words for a refused or failed picture, from what the server answered. */
  function failure(status, body) {
    const said = body && typeof body.error === 'string' ? body.error.trim() : '';
    if (said) return said;
    if (body && body.connected === false) return 'This printer is not connected.';
    return status === 403
      ? 'The camera is switched off in Settings.'
      : 'The camera did not answer.';
  }

  /* ---- the page ---- */
  const cams = new Map();
  let choice = null;
  let count = 0;
  let pictures = true;
  let watcher = null;
  let asked = 0;

  const grid = () => document.getElementById('fleet-grid');

  const gridShown = () => {
    const g = grid();
    return !!g && g.offsetParent !== null && g.querySelector('.fc-cam') !== null;
  };

  const keep = (k, v) => {
    try {
      if (typeof store !== 'undefined') store.set(k, v);
    } catch (e) {
      /* the page keeps working without a saved choice */
    }
  };

  const recall = k => {
    try {
      return typeof store !== 'undefined' ? store.get(k) : null;
    } catch (e) {
      return null;
    }
  };

  function paint(c, now = Date.now()) {
    const words = say(c, now);
    if (c.img) c.img.hidden = !c.url;
    if (c.say) {
      c.say.textContent = words.text;
      c.say.hidden = !words.text;
    }
    if (c.note) {
      c.note.textContent = words.note;
      c.note.hidden = !words.note;
    }
    if (c.el) c.el.classList.toggle('is-stale', words.stale);
  }

  function forget(c) {
    if (c.url) URL.revokeObjectURL(c.url);
    if (watcher) watcher.unobserve(c.el);
  }

  /* Bind each card the fleet drew (the page redraws a card only when the list of printers changes). */
  function bind(rows) {
    const list = Array.isArray(rows) ? rows : [];
    count = list.length;
    const g = grid();
    const here = new Set();

    list.forEach(row => {
      const card = g && g.querySelector(`.fleet-card[data-printer="${CSS.escape(row.id)}"]`);
      const el = card && card.querySelector('.fc-cam');
      if (!el) return;
      here.add(row.id);
      let c = cams.get(row.id);

      if (c && c.el !== el) {
        forget(c);
        c = null;
      }
      if (!c) {
        c = {
          id: row.id,
          el,
          img: el.querySelector('.fc-cam-img'),
          say: el.querySelector('.fc-cam-say'),
          note: el.querySelector('.fc-cam-note'),
          at: 0,
          okAt: 0,
          kind: '',
          error: '',
          asked: false,
          url: '',
          visible: !watcher,
          busy: false,
          every: 8
        };
        cams.set(row.id, c);
        if (watcher) watcher.observe(el);
      }

      c.every = every(row);
      paint(c);
    });

    [...cams.keys()]
      .filter(id => !here.has(id))
      .forEach(id => {
        forget(cams.get(id));
        cams.delete(id);
      });
  }

  async function ask(c) {
    c.busy = true;
    c.at = Date.now();
    c.asked = true;
    asked += 1;
    const stop = new AbortController();
    const timer = setTimeout(() => stop.abort(), ASK_TIMEOUT_MS);

    try {
      const url = `/api/camera/snapshot?printer=${encodeURIComponent(c.id)}${typeof demoOn !== 'undefined' && demoOn ? '&demo=1' : ''}&t=${Date.now()}`;
      const r = await fetch(url, { signal: stop.signal });
      const type = r.headers.get('Content-Type') || '';

      if (!r.ok || type.includes('json')) {
        const body = await r.json().catch(() => ({}));
        throw new Error(failure(r.status, body));
      }
      const blob = await r.blob();
      const next = URL.createObjectURL(blob);
      const old = c.url;

      c.url = next;
      c.kind = blob.type.includes('svg') ? 'demo' : 'photo';
      c.okAt = Date.now();
      c.error = '';
      if (c.img) c.img.src = next;
      if (old) URL.revokeObjectURL(old);
    } catch (e) {
      c.error =
        e && e.name === 'AbortError'
          ? 'The camera did not answer in time.'
          : (e && e.message) || 'The camera did not answer.';
    } finally {
      clearTimeout(timer);
      c.busy = false;
      if (cams.get(c.id) === c) paint(c);
    }
  }

  function tick() {
    if (!pictures || document.hidden || !gridShown()) return;
    if ([...cams.values()].some(c => c.busy)) return;
    const id = pick([...cams.values()], Date.now());
    if (id !== null) ask(cams.get(id));
    else cams.forEach(c => paint(c));
  }

  function apply() {
    const g = grid();
    if (!g) return;
    const wall = layoutFor(choice, count) === 'wall';

    g.classList.toggle('is-wall', wall);
    g.classList.toggle('no-pictures', !pictures);
    document.querySelectorAll('#fc-layout button').forEach(b => {
      const on = b.dataset.layout === (wall ? 'wall' : 'cards');
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', String(on));
    });
    const box = document.getElementById('fc-pictures');
    if (box) box.checked = pictures;
    if (!pictures) {
      cams.forEach(c => {
        if (c.url) URL.revokeObjectURL(c.url);
        c.url = '';
        c.okAt = 0;
        c.error = '';
        c.at = 0;
        c.asked = false;
        if (c.img) c.img.removeAttribute('src');
        paint(c);
      });
    }
  }

  function init() {
    choice = recall(LAYOUT_KEY);
    pictures = recall(PICTURES_KEY) !== 'off';
    if ('IntersectionObserver' in window) {
      watcher = new IntersectionObserver(entries => {
        entries.forEach(entry => {
          const c = [...cams.values()].find(x => x.el === entry.target);
          if (c) c.visible = entry.isIntersecting;
        });
      });
    }

    document.querySelectorAll('#fc-layout button').forEach(b =>
      b.addEventListener('click', () => {
        choice = b.dataset.layout === 'wall' ? 'wall' : 'cards';
        keep(LAYOUT_KEY, choice);
        apply();
      })
    );
    const box = document.getElementById('fc-pictures');

    if (box) {
      box.addEventListener('change', () => {
        pictures = box.checked;
        keep(PICTURES_KEY, pictures ? 'on' : 'off');
        apply();
        tick();
      });
    }

    window.addEventListener('dv-fleet', e => {
      bind(e.detail);
      apply();
    });
    setInterval(tick, 400);
    apply();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return { every, pick, say, failure, layoutFor, bind, apply, asked: () => asked };
})();

window.FarmCams = FarmCams;

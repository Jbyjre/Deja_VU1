/* linkorb.js: the connection orb.
 *
 * A small floating pill that says how the link to the selected printer is doing, from every screen: a dot (green connected, amber slow, quiet or
 * reconnecting, red offline, grey for a practice printer or demo data) and the delay in milliseconds. The delay is measured by the server
 * (a ping and quick questions to the printer, backend/moonraker_client.py `latency`); a simulated printer has no network link, so it shows no
 * delay, and a real one that has not been timed yet shows "Connected" with no number. It replaces the "Connected" banner: a healthy link says
 * its delay and nothing else.
 *
 * Press it (or Enter) for the details: the delay (middle, best and worst of the last minute and a half), how old the last reading is, since when
 * it has been connected, the address it reached, the reason in words when it cannot connect, Try again now, Halt, and the Connection settings.
 * Drag it anywhere; it stays there (remembered, kept inside the window). With the keyboard, the arrow keys move it (Shift for bigger steps).
 * "Put it back" returns it to its corner.
 *
 * read() is pure so the browser check can ask it questions: LinkOrb.read(state, { now, demo, name }).
 */
(() => {
  const $ = id => document.getElementById(id);
  const KEY = 'dejavu1.linkorb.pos';
  const SLOW_MS = 250; // the middle of the last minute and a half at or past this is "slow"
  const QUIET_S = 10; // no reading from a printer that is printing for this long is "quiet"
  const OFFLINE_S = 120; // reconnecting for this long reads "offline" (it keeps trying)
  const WORDS = {
    live: 'Connected',
    slow: 'Slow',
    quiet: 'Quiet',
    lost: 'Reconnecting',
    off: 'Offline',
    wait: 'Connecting',
    sim: 'Practice printer'
  };
  let root,
    pill,
    card,
    state = null,
    seenAt = 0,
    open = false,
    diag = null,
    diagFor = '',
    diagTimer = null,
    pos = null,
    drag = null,
    noClick = false;

  /* What the link is, from the selected printer's state. */
  function read(s, o = {}) {
    if (!s) return null;
    const now = o.now == null ? Date.now() : o.now;
    const name = s.printer_name || o.name || 'Printer';
    const base = { name, id: s.printer_id || o.id || '', ms: null, secs: 0 };
    if (o.demo) return { ...base, kind: 'sim', word: 'Demo data', real: false };
    if (!s.real) return { ...base, kind: 'sim', word: WORDS.sim, real: false };
    if (s.link_lost) {
      if (s.never_connected) return { ...base, kind: 'wait', word: WORDS.wait, real: true };
      const at = Date.parse(s.link_lost_at || '');
      const secs = Number.isFinite(at) ? Math.max(0, (now - at) / 1000) : 0;
      return {
        ...base,
        kind: secs >= OFFLINE_S ? 'off' : 'lost',
        word: secs >= OFFLINE_S ? WORDS.off : WORDS.lost,
        secs,
        real: true
      };
    }

    const lat = s.latency && Number.isFinite(s.latency.ms) ? s.latency.ms : null;
    const age = Number.isFinite(s.reading_age_s) ? s.reading_age_s : 0;
    const out = {
      ...base,
      ms: lat,
      age,
      real: true,
      latency: s.latency || null,
      since: s.connected_at || null
    };
    if (lat != null && lat >= SLOW_MS) return { ...out, kind: 'slow', word: WORDS.slow };

    // A printer that is idle can be silent for minutes and perfectly well (nothing changed to report), and its pings still answer. Only a
    // printer mid-print is expected to report all the time, so only then is a long silence worth an amber dot.
    if (s.state === 'printing' && age >= QUIET_S)
      return { ...out, kind: 'quiet', word: WORDS.quiet };

    return { ...out, kind: 'live', word: WORDS.live };
  }

  const current = () => {
    const demo = typeof demoOn !== 'undefined' && demoOn && !(state && state.real);
    if (state && Date.now() - seenAt < 9000) return read(state, { demo });
    // The page is not getting a printer state: a printer that was added but is not answering still gets an orb.
    const away = typeof unreachablePrinter === 'function' ? unreachablePrinter() : null;

    if (away) {
      const trying = !away.link || /^(not connected:\s*)?connecting/i.test(String(away.link));
      return read({
        real: true,
        link_lost: true,
        never_connected: trying,
        printer_name: away.name,
        printer_id: away.id,
        link_lost_at: null
      });
    }

    return state ? read(state, { demo }) : null;
  };

  const showName = () => matchMedia('(min-width: 721px)').matches;

  function paint() {
    if (!root) return;
    const r = current();

    root.hidden = !r;
    if (!r) {
      closeCard();
      return;
    }
    root.dataset.link = r.kind;
    const text =
      r.ms != null && (r.kind === 'live' || r.kind === 'slow' || r.kind === 'quiet')
        ? `${r.ms} ms`
        : r.word;

    pill.querySelector('.lo-name').textContent = showName() ? r.name : '';
    pill.querySelector('.lo-ms').textContent = text;
    const says = r.ms != null && r.real ? `${r.word}, ${r.ms} milliseconds` : r.word;

    pill.setAttribute(
      'aria-label',
      `Connection to ${r.name}: ${says}. Press for details. The arrow keys move it.`
    );
    pill.title = `${r.name}: ${says}`;
    if (open) drawCard(r);
    place();
  }

  /* ---- position ---- */
  function load() {
    try {
      const p = JSON.parse((typeof store !== 'undefined' && store.get(KEY)) || 'null');
      if (p && Number.isFinite(p.x) && Number.isFinite(p.y))
        pos = { x: Math.min(1, Math.max(0, p.x)), y: Math.min(1, Math.max(0, p.y)) };
    } catch (_) {
      pos = null;
    }
  }

  const save = () => {
    try {
      if (typeof store !== 'undefined') store.set(KEY, pos ? JSON.stringify(pos) : '');
    } catch (_) {
      /* no storage: it still moves */
    }
  };

  function place() {
    if (!pos) {
      root.style.left = root.style.top = root.style.right = root.style.bottom = '';
      return;
    }
    const w = root.offsetWidth,
      h = root.offsetHeight,
      W = innerWidth,
      H = innerHeight;

    root.style.left = `${Math.round(8 + pos.x * Math.max(0, W - w - 16))}px`;
    root.style.top = `${Math.round(8 + pos.y * Math.max(0, H - h - 16))}px`;
    root.style.right = root.style.bottom = 'auto';
    if (open) placeCard();
  }

  function moveTo(left, top) {
    const w = root.offsetWidth,
      h = root.offsetHeight,
      W = innerWidth,
      H = innerHeight;
    pos = {
      x: Math.min(1, Math.max(0, (left - 8) / Math.max(1, W - w - 16))),
      y: Math.min(1, Math.max(0, (top - 8) / Math.max(1, H - h - 16)))
    };
    place();
  }

  /* ---- the details ---- */
  const seconds = s =>
    s == null ? '' : s < 90 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`;

  const clock = iso => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime())
      ? ''
      : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  function reasonText(r) {
    if (r.kind === 'live') return '';
    if (r.kind === 'sim')
      return r.word === 'Demo data'
        ? 'Demo data: nothing is contacted, so there is no link to measure.'
        : 'A practice printer lives inside Deja Vu1. It has no network link, so no delay is measured.';
    if (r.kind === 'quiet')
      return 'The link is open but the printer has sent nothing for a while. Deja Vu1 asks it directly meanwhile.';
    const reg = typeof addedPrinters !== 'undefined' && addedPrinters.find(p => p.id === r.id);
    const hint = reg && reg.network_hint && (reg.network_hint.short || reg.network_hint.words);

    // The printer's own report is fresher than the list the page loaded earlier, which can still say "Connected".
    const why = diag && diag.last_error ? String(diag.last_error).replace(/[.\s]+$/, '') : '';

    if (why)
      return `${why}. ${hint || 'Check it is switched on and that this computer can reach its network.'} Deja Vu1 keeps trying by itself.`;
    if (
      reg &&
      !/^connected/i.test(String(reg.link || '')) &&
      typeof unreachableWords === 'function'
    )
      return unreachableWords(reg)[1];

    return 'Deja Vu1 keeps trying by itself.';
  }

  function drawCard(r) {
    const l = r.latency,
      d = diag || {};
    const delay = !r.real
      ? 'No network link'
      : l
        ? `${l.ms} ms (best ${l.best_ms}, worst ${l.worst_ms}, ${l.samples} timed)`
        : r.kind === 'live' || r.kind === 'slow' || r.kind === 'quiet'
          ? 'Not timed yet'
          : '';
    const rows = [
      ['Delay', delay],
      [
        'Last reading',
        r.real && r.age != null && r.kind !== 'lost' && r.kind !== 'off' && r.kind !== 'wait'
          ? `${seconds(r.age)} ago`
          : ''
      ],
      ['Connected since', r.since ? clock(r.since) : ''],
      [
        'Lost at',
        (r.kind === 'lost' || r.kind === 'off') && d.link_lost_at
          ? `${clock(d.link_lost_at)} (${seconds(r.secs)} ago)`
          : ''
      ],
      ['Reached at', r.real ? d.door || '' : '']
    ].filter(([, v]) => v);
    const why = reasonText(r);
    const up = r.real && (r.kind === 'live' || r.kind === 'slow' || r.kind === 'quiet');

    card.innerHTML = `<div class="lo-head"><b class="lo-title">${esc(r.name)}</b><span class="lo-word">${esc(r.word)}</span></div>
      <dl class="lo-rows">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
      ${why ? `<p class="lo-why" role="status">${esc(why)}</p>` : ''}
      <div class="lo-actions">
        ${r.real && !up ? '<button type="button" class="btn small" data-lo="retry">Try again now</button>' : ''}
        ${up ? '<button type="button" class="btn small lo-halt" data-lo="halt">Halt</button>' : ''}
        <a class="btn small" href="#/settings" data-sec-open="connection" data-lo="settings">Connection settings</a>
        ${pos ? '<button type="button" class="btn small quiet" data-lo="reset">Put it back</button>' : ''}
      </div>`;
    placeCard();
  }

  function placeCard() {
    const b = root.getBoundingClientRect(),
      W = innerWidth,
      H = innerHeight;
    const w = Math.min(300, W - 16);
    card.style.width = `${w}px`;
    const left = Math.min(Math.max(8, b.left), W - w - 8);
    const h = card.offsetHeight || 180;
    const below = b.top < H / 2;
    card.style.left = `${Math.round(left)}px`;
    card.style.top = `${Math.round(below ? Math.min(b.bottom + 8, H - h - 8) : Math.max(8, b.top - h - 8))}px`;
  }

  async function fetchDiag(r) {
    if (!open || !r || !r.real || !r.id || (typeof demoOn !== 'undefined' && demoOn)) return;
    diagFor = r.id;
    const d = await getJSON(`/api/printers/diagnostics?printer=${encodeURIComponent(r.id)}`).catch(
      () => null
    );

    if (d && !d.error && diagFor === r.id) {
      diag = d;
      if (open) {
        const now = current();
        if (now) drawCard(now);
      }
    }
  }

  function openCard() {
    const r = current();
    if (!r) return;
    open = true;
    diag = null;
    card.hidden = false;
    pill.setAttribute('aria-expanded', 'true');
    drawCard(r);
    fetchDiag(r);
    clearInterval(diagTimer);
    diagTimer = setInterval(() => fetchDiag(current()), 2500);
  }

  function closeCard(refocus) {
    if (!open) return;
    open = false;
    card.hidden = true;
    pill.setAttribute('aria-expanded', 'false');
    clearInterval(diagTimer);
    if (refocus) pill.focus();
  }

  async function retry() {
    const r = current();
    if (!r) return;
    const res = await postJSON('/api/printers/retry', { printer: r.id });

    toast(
      res.ok
        ? res.body.connected
          ? 'The printer is connected'
          : 'Trying to reach the printer now'
        : res.body.error || 'Could not try again',
      res.ok ? 'ok' : 'bad',
      4000
    );
    setTimeout(() => fetchDiag(current()), 1500);
  }

  /* ---- build and wire ---- */
  function build() {
    root = document.createElement('div');
    root.id = 'link-orb';
    root.className = 'link-orb';
    root.hidden = true;
    root.dataset.link = 'sim';
    root.innerHTML = `<button type="button" class="lo-pill" aria-haspopup="dialog" aria-expanded="false" aria-controls="lo-card">
        <span class="lo-dot" aria-hidden="true"></span><span class="lo-name"></span><span class="lo-ms"></span></button>
      <div class="lo-card" id="lo-card" role="dialog" aria-label="Connection details" hidden></div>`;
    document.body.appendChild(root);
    pill = root.querySelector('.lo-pill');
    card = root.querySelector('.lo-card');

    // The card is placed against the window, not the orb, so it can flip above or below it.
    card.style.position = 'fixed';

    pill.addEventListener('click', () => {
      if (noClick) {
        noClick = false;
        return;
      }
      open ? closeCard() : openCard();
    });

    pill.addEventListener('pointerdown', e => {
      if (e.button) return;
      const b = root.getBoundingClientRect();

      drag = {
        dx: e.clientX - b.left,
        dy: e.clientY - b.top,
        x: e.clientX,
        y: e.clientY,
        moved: false,
        id: e.pointerId
      };
      try {
        pill.setPointerCapture(e.pointerId);
      } catch (_) {
        /* a synthetic pointer */
      }
    });

    pill.addEventListener('pointermove', e => {
      if (!drag || e.pointerId !== drag.id) return;
      if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 5) return;
      drag.moved = true;
      root.classList.add('is-dragging');
      moveTo(e.clientX - drag.dx, e.clientY - drag.dy);
    });

    const end = e => {
      if (!drag || e.pointerId !== drag.id) return;
      if (drag.moved) {
        noClick = true;
        save();
        setTimeout(() => {
          noClick = false;
        }, 0);
      }

      root.classList.remove('is-dragging');
      drag = null;
    };

    pill.addEventListener('pointerup', end);
    pill.addEventListener('pointercancel', end);
    pill.addEventListener('keydown', e => {
      const step = e.shiftKey ? 48 : 12;
      const d = {
        ArrowLeft: [-step, 0],
        ArrowRight: [step, 0],
        ArrowUp: [0, -step],
        ArrowDown: [0, step]
      }[e.key];

      if (d) {
        e.preventDefault();
        e.stopPropagation();
        const b = root.getBoundingClientRect();
        moveTo(b.left + d[0], b.top + d[1]);
        save();
        return;
      }

      if (e.key === 'Escape' && open) {
        e.stopPropagation();
        closeCard(true);
      }
    });

    card.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        closeCard(true);
      }
    });

    card.addEventListener('click', e => {
      const b = e.target.closest('[data-lo]');
      if (!b) return;
      const what = b.dataset.lo;

      if (what === 'retry') retry();
      else if (what === 'halt') {
        closeCard();
        if (window.Halt) window.Halt.run();
      } else if (what === 'reset') {
        pos = null;
        save();
        place();
        const r = current();
        if (r) drawCard(r);
      } else if (what === 'settings') closeCard();
    });

    document.addEventListener(
      'pointerdown',
      e => {
        if (open && !root.contains(e.target)) closeCard();
      },
      true
    );
    window.addEventListener('resize', () => {
      place();
    });
  }

  function start() {
    load();
    build();
    window.addEventListener('dv-state', e => {
      if (e.detail) {
        state = e.detail;
        seenAt = Date.now();
        paint();
      }
    });

    window.addEventListener('dv-fleet', paint);
    window.addEventListener('dv-printer', paint);
    setInterval(paint, 2000);
    paint();
  }

  window.LinkOrb = {
    read,
    current,
    open: openCard,
    close: closeCard,
    constants: { SLOW_MS, QUIET_S, OFFLINE_S }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();

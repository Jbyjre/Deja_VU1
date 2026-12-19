/* screen-remote.js: "Your printer's screen, from here" in the Printer screen place. It shows what Deja Vu1's screen on
 * the U1 shows right now and lets the person pick that screen's look from the computer.
 *
 * The server side is backend/screen_remote.py: GET /api/screen-remote (what the screen said in its last note),
 * GET /api/screen-remote/picture (the PNG it copied) and POST /api/screen-remote/ask ({look?, seconds}). Watching asks
 * the screen to copy its picture for three minutes, and the ask is repeated while this place stays open and visible. The
 * picture is only called live while the screen's note keeps moving; when it stops, the page says so and keeps the last
 * picture marked as old. Nothing is asked until the person presses Watch or picks a look.
 *
 * In the online demo and with demo data on, the picture is the screen's own drawing of a demo printer, labelled demo,
 * and nothing is sent anywhere.
 *
 * The Connection log card reads GET /api/screen-remote/network-log (the lines the printer's network helper wrote in
 * Moonraker's logs folder, newest first) when this place opens and when Read again is pressed. It never polls.
 */
window.ScreenRemote = (() => {
  const WATCH_S = 180;
  const ASK_AGAIN_MS = 150000;
  const READ_MS = 2000;
  const DEMO_PICTURE = 'demo/screen-now.png';
  let watching = false;
  let wired = false;
  let readTimer = 0;
  let askTimer = 0;
  let lastFrames = null;
  let lastState = null;
  let picking = '';
  let shownSince = 0;
  const el = id => document.getElementById(id);
  const t = (s, v) => (window.I18n ? I18n.t(s, v) : s.replace(/\{(\w+)\}/g, (m, k) => (v && k in v ? v[k] : m)));
  const tour = () => document.documentElement.classList.contains('is-tour');
  const demo = () => tour() || (typeof demoOn !== 'undefined' && demoOn);
  const visible = () => !el('tab-screen')?.hidden && document.visibilityState === 'visible';

  function say(state, words) {
    const bezel = el('ps-bezel');
    if (bezel) bezel.dataset.state = state;
    const line = el('ps-live-say');
    if (line) line.textContent = words;
  }

  function setWatching(on) {
    watching = on;
    const b = el('ps-live-watch');
    if (b) {
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? t('Stop watching') : t('Watch the screen');
    }
  }

  function showPicture(src) {
    const img = el('ps-live-img');
    if (!img) return;
    img.src = src;
    img.hidden = false;
    el('ps-live-empty').hidden = true;
    shownSince = Date.now();
  }

  function paintLooks(state) {
    const host = el('ps-look-list');
    if (!host) return;
    const looks = (state && state.looks) || [];
    if (!looks.length) {
      host.innerHTML = `<p class="ps-hint">${esc(t('The printer\u2019s screen lists its looks here once you watch it.'))}</p>`;
      return;
    }
    const current = state.look;
    host.innerHTML = looks.map(l => `<button class="ps-look" type="button" data-ps-look="${esc(l.key)}"
      aria-pressed="${l.key === current}"${picking && picking === l.key ? ' data-busy="yes"' : ''}>
      <span class="ps-look-name">${esc(l.label)}</span><span class="ps-look-tag">${esc(l.key === current
        ? t('In use') : l.key.startsWith('custom-') ? t('Yours') : t('Built in'))}</span></button>`).join('');
    const note = el('ps-look-note');
    if (note) {
      note.textContent = state.showing && state.look && state.showing !== state.look
        ? t('The screen is showing its night look right now; your pick takes over when the night hours end.')
        : '';
    }
  }

  function liveWords(s) {
    if (s.asleep) return t('Live. The printer\u2019s screen is asleep, so this is what it showed last.');
    const n = s.picture_age_s == null ? null : Math.max(0, Math.round(s.picture_age_s));
    if (n == null || n < 2) return t('Live from the printer. The picture is from just now.');
    return t('Live from the printer. The picture is from {seconds} seconds ago; the screen copies it again when it changes.', { seconds: n });
  }

  /* What one note says, in words, with the picture's age where the screen gave it. */
  function paintState(s) {
    lastState = s;
    paintLooks(s);
    if (s.error) {
      say('off', s.error);
      return;
    }
    if (s.connected === false && !s.demo) {
      say('off', t('Connect your printer first. Its screen answers through Moonraker, the same way the rest of Deja Vu1 does.'));
      return;
    }
    if (s.demo) {
      say(watching ? 'live' : 'idle', watching ? t('Demo printer: the screen\u2019s own drawing, not a real U1') : t('Not watching'));
      return;
    }
    if (!s.seen) {
      say(watching ? 'wait' : 'idle', watching
        ? t('Asking the printer\u2019s screen\u2026 If nothing comes in about ten seconds, the screen on the printer may be Snapmaker\u2019s, or a Deja Vu1 screen older than this version. Put it on my printer above brings it up to date.')
        : t('Not watching'));
      return;
    }
    if (s.live) {
      say('live', liveWords(s));
      return;
    }
    if (s.checking) {
      say('wait', t('Asking the printer\u2019s screen\u2026'));
      return;
    }
    say(watching ? 'stale' : 'idle', watching
      ? t('The printer\u2019s screen stopped answering, so this picture is old. Check the printer is on and showing Deja Vu1\u2019s screen.')
      : t('Not watching. The last picture stays here until you watch again.'));
  }

  async function read() {
    clearTimeout(readTimer);
    if (!watching || !visible()) return;
    if (tour()) {
      paintState({ demo: true, seen: true, live: true, look: lastState?.look || 'enhanced', showing: lastState?.look || 'enhanced',
        looks: lastState?.looks || [{ key: 'enhanced', label: 'Enhanced' }, { key: 'dots', label: 'Dots' }, { key: 'timer', label: 'Timer' },
          { key: 'dashboard', label: 'Dashboard' }, { key: 'big', label: 'Big buttons' }, { key: 'daylight', label: 'Daylight' }] });
      if (!shownSince) showPicture(DEMO_PICTURE);
      return;
    }
    const s = await getJSON(api('/api/screen-remote'));
    if (!watching) return;
    paintState(s || {});
    const frames = s && (s.demo ? `demo-${s.look}` : s.frames);
    if (s && s.seen && frames != null && frames !== lastFrames) {
      lastFrames = frames;
      const url = api('/api/screen-remote/picture');
      showPicture(`${url}${url.includes('?') ? '&' : '?'}n=${encodeURIComponent(frames)}`);
    }
    readTimer = setTimeout(read, READ_MS);
  }

  async function ask(look) {
    if (tour()) return { ok: true, body: { asked: true, look, demo: true } };
    return postJSON(api('/api/screen-remote/ask'), look ? { look, seconds: WATCH_S } : { seconds: watching ? WATCH_S : 0 });
  }

  async function startWatching() {
    setWatching(true);
    say('wait', t('Asking the printer\u2019s screen\u2026'));
    const r = await ask();
    if (!r.ok || (r.body && r.body.connected === false)) {
      setWatching(false);
      say('off', (r.body && r.body.error) || t('Connect your printer first. Its screen answers through Moonraker, the same way the rest of Deja Vu1 does.'));
      return;
    }
    clearTimeout(askTimer);
    askTimer = setTimeout(function again() {
      if (!watching) return;
      if (visible()) ask();
      askTimer = setTimeout(again, ASK_AGAIN_MS);
    }, ASK_AGAIN_MS);
    read();
  }

  async function stopWatching(tellPrinter) {
    setWatching(false);
    clearTimeout(readTimer);
    clearTimeout(askTimer);
    if (tellPrinter && !tour()) await postJSON(api('/api/screen-remote/ask'), { seconds: 0 });
    if (lastState) paintState(Object.assign({}, lastState, { live: false, checking: false }));
    else say('idle', t('Not watching'));
  }

  async function pick(key) {
    if (picking) return;
    picking = key;
    if (lastState) paintLooks(lastState);
    const r = await ask(key);
    picking = '';
    if (!r.ok || (r.body && r.body.connected === false)) {
      toast((r.body && r.body.error) || t('Connect your printer first'), 'bad');
      if (lastState) paintLooks(lastState);
      return;
    }
    const label = ((lastState && lastState.looks) || []).find(l => l.key === key)?.label || key;
    toast(r.body && r.body.demo ? t('Demo printer: now showing {look}.', { look: label })
      : t('Asked the printer to use {look}. Its screen switches within a few seconds.', { look: label }));
    if (lastState) lastState = Object.assign({}, lastState, { look: key });
    if (tour()) { paintLooks(lastState); return; }
    lastFrames = null;
    if (!watching) startWatching();
    else read();
  }

  async function readLog() {
    const say = el('ps-netlog-say');
    const list = el('ps-netlog-list');
    if (!say || !list) return;
    say.textContent = t('Reading the printer\u2019s log\u2026');
    let d = null;
    try {
      d = await getJSON(api('/api/screen-remote/network-log'));
    } catch (e) {
      d = { error: e && e.message };
    }
    if (!d || d.error) {
      say.textContent = t('The printer didn\u2019t send its log. Check that it is on and connected, then press Read again.');
      return;
    }
    if (d.connected === false && !d.demo && !Array.isArray(d.lines)) {
      say.textContent = t('Connect a printer to read its connection log.');
      list.hidden = true;
      return;
    }
    const lines = Array.isArray(d.lines) ? d.lines : [];
    if (!d.found || !lines.length) {
      say.textContent = t('No log on this printer yet. Deja Vu1\u2019s screen starts one when it is put on the printer.');
      list.hidden = true;
      return;
    }
    say.textContent = d.demo ? t('A practice printer\u2019s log (demo), newest first.') : t('Newest first, in the printer\u2019s own clock.');
    list.innerHTML = lines.map(l => `<li><time>${esc(l.at || '')}</time><span>${esc(l.words || '')}</span></li>`).join('');
    list.hidden = false;
  }

  function wire() {
    if (wired || !el('ps-live')) return;
    wired = true;
    el('ps-netlog-read')?.addEventListener('click', readLog);
    el('ps-live-watch').addEventListener('click', () => (watching ? stopWatching(true) : startWatching()));
    el('ps-look-list').addEventListener('click', e => {
      const b = e.target.closest('[data-ps-look]');
      if (b) pick(b.dataset.psLook);
    });
    el('ps-live-edit').addEventListener('click', () => {
      setTimeout(() => el('screen-look-card')?.scrollIntoView({ block: 'start' }), 400);
    });
    el('ps-live-img').addEventListener('error', () => {
      el('ps-live-img').hidden = true;
      el('ps-live-empty').hidden = false;
      el('ps-live-empty').textContent = t('The printer\u2019s screen hasn\u2019t sent a picture yet.');
    });
    document.addEventListener('visibilitychange', () => { if (watching && visible()) read(); });
  }

  window.addEventListener('dv-printer', () => { if (el('tab-screen') && !el('tab-screen').hidden) readLog(); });
  window.addEventListener('dv-tab', e => {
    if (e.detail && e.detail.tab === 'screen') { wire(); readLog(); if (watching) read(); }
    else if (watching) stopWatching(true);
  });
  if (document.body && document.body.dataset.tab === 'screen') { wire(); readLog(); }
  return { pick, start: startWatching, stop: stopWatching, wire, readLog };
})();

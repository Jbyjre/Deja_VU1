/* bench.js: the colour checker's bench test page (bench.html). Pick the spool in your hand, press Measure, write what you
 * noticed. The server keeps every raw reading (backend/bench_test.py); this page draws what it says and passes on what the
 * sensor sends down the cable. Nothing here waits on the light being right: the sensor's flags are shown, never enforced.
 *
 * Buttons and text boxes stay in place and only their words change, so a press is never lost to a redraw and typing is
 * never interrupted. English only on purpose: it is a testing tool. */
var currentPrinter = ''; // colour-bridge.js reads these two; with no printer chosen it never posts a reading itself
var demoOn = false;

(() => {
  'use strict';
  const $ = id => document.getElementById(id);

  const esc = value =>
    String(value === null || value === undefined ? '' : value).replace(
      /[&<>"']/g,
      c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]
    );

  const HEX = /^#[0-9a-f]{6}$/i;
  const colour = value => (HEX.test(value || '') ? value : '#7f7f7f');
  const STACKS = { left: 'Left stack', middle: 'Middle stack', right: 'Right stack' };
  const BANDS = [
    ['f1', 415, '#7a35c9'],
    ['f2', 445, '#3446d8'],
    ['f3', 480, '#1e86e0'],
    ['f4', 515, '#13a89c'],
    ['f5', 555, '#3fa845'],
    ['f6', 590, '#e3bd13'],
    ['f7', 630, '#ee7410'],
    ['f8', 680, '#d23a2e']
  ];
  const SOURCE = {
    maker: "Maker's colour",
    measured: 'Published, measured',
    estimate: 'My estimate (none published)',
    yours: 'Your colour'
  };
  const FLAGS = { saturated: 'too bright', low_light: 'very dim', unstable: 'moving' };
  const store = {
    get(key, fallback) {
      try {
        const value = localStorage.getItem(`dejavu1.bench.${key}`);
        return value === null ? fallback : value;
      } catch (_) {
        return fallback;
      }
    },
    set(key, value) {
      try {
        localStorage.setItem(`dejavu1.bench.${key}`, value);
      } catch (_) {
        /* private window */
      }
    }
  };

  let S = null; // what the server says
  let selected = store.get('spool', '');
  let tab = 'test';
  let lastSeq = null;
  let doneSpool = ''; // the spool just measured: offer the next one
  let pollTimer = 0;
  let asking = false;
  let askAgain = false;

  // Words typed and not yet saved are kept in the browser too, so a closed page or a stopped server loses none of them.
  const kept = key => {
    try {
      return JSON.parse(store.get(key, ''));
    } catch (_) {
      return null;
    }
  };

  const unsaved = new Map(
    Object.entries(kept('unsaved') || {}) // spool id -> {note, tags}
      .filter(([, n]) => n && typeof n.note === 'string' && Array.isArray(n.tags))
  );
  const justSaved = new Map(); // spool id -> {note, tags, at}: an answer asked for before the save still has the old words
  const warned = new Set();
  let noteSending = Promise.resolve();
  let noteFor = ''; // whose note is in the box
  let noteTimer = 0;
  let generalDraft = typeof kept('general') === 'string' ? kept('general') : null; // the session note, until it is saved
  let generalTimer = 0;
  let resultsFor = null;
  let setupOpen = null; // null: open until there is a white reference
  let wifiWait = null; // a brightness command on its way over Wi-Fi: {id, led, tries}
  let brightSaid = '';
  let brightBusy = false;
  let usbRefused = '';
  let moduleOff = false;
  let offline = '';
  let editing = null; // the dialog: {spool} or {add: true}

  /* -- asking the server ------------------------------------------------------------------------------------------- */
  async function request(url, body, keepalive) {
    try {
      const response = await fetch(
        url,
        body === undefined
          ? { cache: 'no-store' }
          : {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(body),
              keepalive: !!keepalive
            }
      );
      const data = await response.json().catch(() => ({}));

      return { ok: response.ok, status: response.status, body: data };
    } catch (_) {
      return {
        ok: false,
        status: 0,
        body: { error: 'Deja Vu1 is not answering. Is it still running?' }
      };
    }
  }

  async function refresh() {
    clearTimeout(pollTimer);
    if (asking) {
      askAgain = true;
      return;
    }
    asking = true;
    const started = Date.now();
    const reply = window.DVStaticHost
      ? { ok: false, status: 404, body: {} }
      : await request('api/benchtest');

    asking = false;
    moduleOff = reply.status === 403 && reply.body.module_disabled === true;
    offline = '';
    if (reply.ok) {
      S = reply.body;
      for (const [id, saved] of justSaved) {
        const row = byId(id);
        if (saved.at < started) justSaved.delete(id);
        else if (row) {
          row.my_note = saved.note;
          row.tags = saved.tags;
        }
      }
    } else if (!moduleOff) {
      offline =
        reply.status === 404
          ? 'The bench test needs Deja Vu1 running on your own computer, with the sensor connected.'
          : reply.body.error || 'Deja Vu1 is not answering.';
    }

    render();
    if (askAgain) {
      askAgain = false;
      refresh();
      return;
    }

    const wait = document.hidden ? 6000 : S && S.session ? 600 : 1800;
    if (!window.DVStaticHost) pollTimer = setTimeout(refresh, offline ? 4000 : wait);
  }

  /* -- small helpers ------------------------------------------------------------------------------------------------ */
  function paint(node, html) {
    if (node._html !== html) {
      node.innerHTML = html;
      node._html = html;
    }
  }

  function say(node, value) {
    if (node.textContent !== value) node.textContent = value;
  }

  const clock = at =>
    new Date(at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const ordinal = n =>
    `${n}${n % 10 === 1 && n !== 11 ? 'st' : n % 10 === 2 && n !== 12 ? 'nd' : n % 10 === 3 && n !== 13 ? 'rd' : 'th'}`;

  function toast(message, options = {}) {
    const box = document.createElement('div');
    box.className = `bt-toast${options.bad ? ' bad' : ''}`;
    const words = document.createElement('span');

    words.textContent = message;
    box.append(words);
    if (options.action) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = options.action.label;
      button.addEventListener('click', () => {
        box.remove();
        options.action.run();
      });
      box.append(button);
    }

    $('toasts').append(box);
    while ($('toasts').children.length > 3) $('toasts').firstChild.remove();
    setTimeout(() => box.remove(), options.ms || (options.bad || options.action ? 9000 : 4500));
  }

  let audio = null;

  function unlockAudio() {
    try {
      const Context = window.AudioContext || window.webkitAudioContext;
      if (!audio && Context) audio = new Context();
      if (audio && audio.state === 'suspended') audio.resume();
    } catch (_) {
      audio = null;
    }
  }

  function beep() {
    if (!audio || !$('beep').checked) return;
    try {
      const osc = audio.createOscillator();
      const gain = audio.createGain();
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, audio.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.12, audio.currentTime + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + 0.22);
      osc.connect(gain).connect(audio.destination);
      osc.start();
      osc.stop(audio.currentTime + 0.25);
    } catch (_) {
      /* no sound is fine */
    }
  }

  /* -- spools and their order ----------------------------------------------------------------------------------------- */
  function ordered() {
    const list = S ? S.spools.slice() : [];
    const mode = $('order').value;
    const ranks = {
      right: { right: 0, middle: 1, left: 2 },
      left: { left: 0, middle: 1, right: 2 }
    }[mode];
    const rank = stack => (ranks && stack in ranks ? ranks[stack] : 3);
    return list.sort((a, b) =>
      ranks ? rank(a.stack) - rank(b.stack) || a.level - b.level : a.shot - b.shot
    );
  }

  const byId = id => (S ? S.spools.find(s => s.id === id) : null) || null;
  const current = () => byId(selected) || ordered()[0] || null;
  const latest = spool => spool.measurements[spool.measurements.length - 1] || null;
  const named = spool => `${spool.brand} ${spool.name}`;

  const where = spool =>
    spool.stack in STACKS
      ? `${STACKS[spool.stack]}, ${ordinal(spool.level)} from the top`
      : 'Added by you';

  function nextTodo(from) {
    const list = ordered();
    const start = list.findIndex(s => s.id === from);
    for (let k = 1; k <= list.length; k += 1) {
      const spool = list[(start + k + list.length) % list.length];
      if (spool.id !== from && !spool.measurements.length) return spool;
    }
    return null;
  }

  function choose(id, how) {
    if (!byId(id)) return;
    flushNotes();
    if (id !== selected && doneSpool !== id) doneSpool = '';
    selected = id;
    store.set('spool', id);
    render();
    if (how === 'show' && window.matchMedia('(max-width: 820px)').matches)
      $('spool-name').scrollIntoView({ block: 'center' });
  }

  function step(delta) {
    const list = ordered();
    if (!list.length) return;
    const spool = current();
    const at = list.findIndex(s => s.id === (spool && spool.id));
    choose(list[(at + delta + list.length) % list.length].id);
  }

  /* -- the top bar and the setup ----------------------------------------------------------------------------------- */
  const usbState = () => (window.ColourBridge ? ColourBridge.state : { status: 'off' });
  const usbOn = () => ['connected', 'reading', 'trouble', 'opening'].includes(usbState().status);

  function sensor() {
    const live = S && S.live;
    const usb = usbState();
    if (live && live.age_s <= S.quiet_s)
      return { state: 'ok', words: live.source === 'usb' ? 'USB' : 'Wi-Fi', fresh: true };
    if (usb.status === 'trouble') return { state: 'bad', words: 'problem', fresh: false };
    if (usbOn()) return { state: 'wait', words: 'USB connected, waiting', fresh: false };
    if (live) return { state: 'bad', words: `quiet for ${Math.round(live.age_s)} s`, fresh: false };
    return { state: 'wait', words: 'not connected', fresh: false };
  }

  function renderTop() {
    const now = sensor();
    const chip = $('chip-sensor');

    chip.dataset.state = now.state;
    say(chip, `Sensor: ${now.words}`);
    const refs = (S && S.references) || {};

    for (const [kind, label, id] of [
      ['white', 'White', 'chip-white'],
      ['dark', 'Black', 'chip-black']
    ]) {
      const ref = refs[kind];
      $(id).dataset.state = ref
        ? ref.warnings.length
          ? 'wait'
          : 'ok'
        : kind === 'white'
          ? 'wait'
          : 'off';
      say($(id), ref ? `${label}: recorded` : `${label}: not yet`);
    }

    const counts = (S && S.counts) || { measured: 0, spools: 22 };

    say($('progress-n'), String(counts.measured));
    say($('progress-of'), String(counts.spools));
    $('progress-bar').style.width =
      `${counts.spools ? Math.round((counts.measured / counts.spools) * 100) : 0}%`;
  }

  function renderBanner() {
    const banner = $('banner');
    const button = $('banner-button');
    banner.hidden = !moduleOff && !offline;
    button.hidden = !moduleOff;
    if (moduleOff) {
      say($('banner-text'), 'The colour checker is switched off.');
      say(button, 'Switch it on');
    } else if (offline) say($('banner-text'), offline);
  }

  function referenceWords(kind, ref) {
    const warnings = ref.warnings.length ? ` ${ref.warnings.join(' ')}` : '';
    const peak = ref.peak_percent === null ? '' : `, brightest colour at ${ref.peak_percent}%`;
    return `Recorded at ${clock(ref.at)} from ${ref.n} readings${peak}. It counts for every spool.${warnings}`;
  }

  function renderSetup() {
    const refs = (S && S.references) || {};

    // Open by itself until both cards are recorded or the first spool is measured, so black never vanishes after white.
    const open =
      setupOpen === null ? !(refs.white && refs.dark) && !(S && S.counts.measurements) : setupOpen;

    $('steps').hidden = !open;
    const toggle = $('setup-toggle');

    say(toggle, open ? 'Hide' : 'Show');
    toggle.setAttribute('aria-expanded', String(open));
    say(
      $('setup-line'),
      !refs.white
        ? 'Once, before the first spool. The white and black readings then count for every spool.'
        : refs.dark
          ? 'White and black are recorded and count for every spool.'
          : 'White is recorded and counts for every spool. Black is worth recording too.'
    );

    const now = sensor();
    const usb = usbState();
    const supported = !!(window.ColourBridge && ColourBridge.supported());

    $('usb-connect').hidden = !supported || usbOn();
    $('usb-disconnect').hidden = !usbOn();
    $('step-sensor').dataset.state = now.fresh ? 'ok' : now.state;
    let words;

    if (now.fresh)
      words = `Readings are arriving by ${now.words}${S.live.info && S.live.info.firmware ? `, sensor program ${S.live.info.firmware}` : ''}.`;
    else if (usb.message && usb.status !== 'off') words = usb.message;
    else if (usb.message && usb.message !== 'Disconnected.') words = usb.message;
    else if (!supported)
      words = `${window.ColourBridge ? ColourBridge.why() : ''} Or power the sensor on Wi-Fi.`;
    else
      words =
        'Plug the sensor into this computer with its USB cable, then press Connect. If it is set up for Wi-Fi, just power it.';

    if (usbRefused) words = usbRefused;
    say($('sensor-text'), words);

    const session = S && S.session;
    const settings = S && S.live && S.live.settings;
    const brightNow = settings
      ? ` Now: gain ${settings.gain}, light ${settings.led === false ? 'off' : `${settings.led_ma} mA`}.`
      : '';

    say(
      $('bright-text'),
      brightSaid ||
        `Put the white card where the filament goes. This sets the sensor's light.${brightNow}`
    );
    $('step-bright').dataset.state = brightBusy || wifiWait ? 'wait' : 'off';
    $('bright-button').disabled = brightBusy || !!wifiWait || !!session || !now.fresh;

    const white = refs.white;

    $('step-white').dataset.state = white ? (white.warnings.length ? 'bad' : 'ok') : 'wait';
    say(
      $('white-text'),
      white
        ? referenceWords('white', white)
        : 'White card in front of the sensor, then press the button.'
    );
    say($('white-button'), white ? 'Record white again' : 'Record white');
    const black = refs.dark;

    $('step-black').dataset.state = black ? (black.warnings.length ? 'bad' : 'ok') : 'off';
    say(
      $('black-text'),
      black
        ? referenceWords('dark', black)
        : 'Put your blackest filament in the holder, then press the button.'
    );
    say($('black-button'), black ? 'Record black again' : 'Record black');
    $('white-button').disabled = $('black-button').disabled = !!session || brightBusy;

    const referring = session && session.kind !== 'spool';

    $('ref-running').hidden = !referring;
    if (referring) {
      $('ref-bar').style.width = `${Math.round((session.got / session.want) * 100)}%`;
      say($('ref-text'), runWords(session, session.kind === 'white' ? 'white card' : 'black'));
    }
  }

  function runWords(session, what) {
    if (session.quiet)
      return `Nothing from the sensor for ${Math.round(session.quiet_s)} s. Check the cable or Wi-Fi.`;
    if (session.settling) return `Getting a fresh reading of the ${what}…`;
    return `Reading ${session.got} of ${session.want} (${what})`;
  }

  /* -- the spool in hand ------------------------------------------------------------------------------------------ */
  function direction(compare) {
    if (compare.de <= 3) return 'Looks the same.';
    const parts = [];
    if (compare.d_lightness >= 4) parts.push('lighter');
    else if (compare.d_lightness <= -4) parts.push('darker');
    if (compare.d_chroma >= 5) parts.push('stronger in colour');
    else if (compare.d_chroma <= -5) parts.push('greyer');
    if (compare.d_hue !== null && Math.abs(compare.d_hue) >= 8) parts.push('a different shade');
    return parts.length ? `Reads ${parts.join(' and ')} than published.` : '';
  }

  function patch(node, hex, kind) {
    node.classList.toggle('empty', kind === 'empty');
    node.classList.toggle('live', kind === 'live');
    node.style.background = kind === 'empty' ? '' : colour(hex);
  }

  function renderSpool() {
    const spool = current();
    if (!spool) return;
    if (selected !== spool.id) selected = spool.id;
    const list = ordered();

    say(
      $('spool-where'),
      `${list.findIndex(s => s.id === spool.id) + 1} of ${list.length} · ${where(spool)}`
    );
    say($('spool-name'), spool.name);
    say(
      $('spool-sub'),
      [
        spool.brand,
        spool.material,
        spool.finish && spool.finish !== 'standard' ? spool.finish : '',
        spool.id
      ]
        .filter(Boolean)
        .join(' · ')
    );
    const strip = $('spool-strip');
    const src = /^[LMR]\d+$/.test(spool.id) ? `bench/spools/${spool.id}.jpg` : '';

    if (strip.getAttribute('src') !== src) {
      strip.hidden = !src;
      if (src) {
        strip.setAttribute('src', src);
        strip.alt = `${named(spool)}: the spool and its filament`;
      }
    }

    patch($('ref-patch'), spool.hex, 'solid');
    say(
      $('ref-label'),
      `${SOURCE[spool.source] || 'Colour'}${spool.name_from === 'match' ? ', name is a best match' : ''}`
    );
    say($('ref-hex'), spool.hex);

    const m = latest(spool);
    const session = S.session;
    const live = S.live;
    const fresh = live && live.age_s <= S.quiet_s;

    if (m && m.hex) {
      patch($('seen-patch'), m.hex, 'solid');
      say($('seen-label'), `Sensor read it (${m.n} readings)`);
      say($('seen-hex'), m.hex);
    } else if (fresh && live.hex && !m) {
      patch($('seen-patch'), live.hex, 'live');
      say($('seen-label'), 'Live view, not saved yet');
      say($('seen-hex'), live.hex);
    } else {
      patch($('seen-patch'), null, 'empty');
      say($('seen-label'), m ? 'Saved, no colour yet' : 'Not measured yet');
      say($('seen-hex'), '');
    }

    let verdict = '';

    if (m && m.compare) {
      verdict = `<b class="${esc(m.compare.key)}">${esc(m.compare.words)}</b> <span title="Colour difference (CIEDE2000): 0 is identical, under 3 is hard to see, over 12 is clearly different">ΔE ${esc(m.compare.de)}</span>. ${esc(direction(m.compare))}${m.approx ? ' <span class="bt-small">(adjusted for a different light setting)</span>' : ''}`;
    } else if (m && m.error) verdict = esc(m.error);
    else if (m) verdict = 'Saved. Record the white card and every reading gets its colour.';
    else if (spool.see_through)
      verdict =
        '<span class="bt-small">See-through filament: what is behind it changes the colour.</span>';

    paint($('verdict'), verdict);

    const measuringThis = !!session && session.kind === 'spool';

    $('measure').hidden = measuringThis;
    $('measure').disabled = !!session && session.kind !== 'spool';
    $('count').parentElement.hidden = measuringThis;
    const button = $('measure');

    if (button.firstChild.textContent !== (m ? 'Measure again ' : 'Measure this spool ')) {
      button.firstChild.textContent = m ? 'Measure again ' : 'Measure this spool ';
    }
    $('running').hidden = !measuringThis;
    if (measuringThis) {
      $('run-bar').style.width = `${Math.round((session.got / session.want) * 100)}%`;
      const other = session.spool === spool.id ? null : byId(session.spool);
      say($('run-text'), runWords(session, other ? named(other) : 'this spool'));
    }

    const done = $('next-todo');

    done.hidden = !(doneSpool === spool.id && !session);
    if (!done.hidden) {
      const target = nextTodo(spool.id);
      done.dataset.target = target ? target.id : '';
      say(
        done,
        target
          ? `Next: ${target.name} (${target.id}), press Enter`
          : 'Every spool is measured. See the results'
      );
    }

    say($('spool-note'), `${spool.edited ? 'Corrected by you. ' : ''}${spool.note || ''}`);
  }

  /* -- what the sensor sees right now ------------------------------------------------------------------------------ */
  function buildSpectrum() {
    $('spectrum').innerHTML = BANDS.map(
      ([key, nm, paintColour]) =>
        `<div class="bt-band" title="${nm} nm"><i data-band="${key}" style="background:${paintColour};height:2px"></i><span data-value="${key}">-</span><span>${nm}</span></div>`
    ).join('');
  }

  function renderLive() {
    const live = S && S.live;
    say(
      $('live-age'),
      live ? `${Math.round(live.age_s)} s ago, ${live.source === 'usb' ? 'USB' : 'Wi-Fi'}` : ''
    );
    $('live-patch').style.background = live && live.hex ? colour(live.hex) : '';
    say($('live-hex'), live ? live.hex || 'needs the white card' : 'no reading yet');
    const flags = (live && live.flags) || [];

    paint(
      $('live-words'),
      flags.length
        ? `${flags.map(f => `<span class="bt-flag">${esc(FLAGS[f] || f)}</span>`).join('')} just so you know: it still counts.`
        : ''
    );
    const raw = (live && live.raw) || {};
    const full = (live && live.settings && live.settings.full_scale) || 65535;
    const top = Math.max(full * 0.1, ...BANDS.map(([key]) => Number(raw[key]) || 0));

    for (const [key] of BANDS) {
      const value = Number(raw[key]) || 0;
      $('spectrum').querySelector(`[data-band="${key}"]`).style.height =
        `${Math.max(2, Math.round((value / top) * 90))}px`;
      say(
        $('spectrum').querySelector(`[data-value="${key}"]`),
        live ? String(Math.round(value)) : '-'
      );
    }

    const set = (live && live.settings) || {};

    say(
      $('live-extra'),
      live
        ? `Clear ${raw.clear ?? '-'} · near infrared ${raw.nir ?? '-'} · gain ${set.gain} · light ${set.led === false ? 'off' : `${set.led_ma} mA`}`
        : 'Connect the sensor to see its eight colour readings.'
    );
    $('bright-note').hidden = !(live && live.brightness_matches === false && S.references.white);
  }

  /* -- this spool's readings --------------------------------------------------------------------------------------- */
  function renderHistory() {
    const spool = current();
    if (!spool) return;
    const rows = spool.measurements
      .slice()
      .reverse()
      .map(m => {
        const flags = Object.keys(m.flags)
          .map(f => `${FLAGS[f] || f} ${m.flags[f]}×`)
          .join(', ');
        return `<div class="bt-reading">
        <i style="background:${m.hex ? colour(m.hex) : '#7f7f7f'}"></i>
        <p><code>${esc(m.hex || 'no colour yet')}</code>${m.compare ? ` · <b class="${esc(m.compare.key)}">ΔE ${esc(m.compare.de)}</b>` : ''}<br>
          <span class="bt-small">${esc(m.n)} readings${m.done ? '' : ' (stopped early)'} · steadiness ${m.noise === null ? '-' : esc(m.noise)} · ${esc(clock(m.at))}${flags ? ` · ${esc(flags)}` : ''}</span></p>
        <button type="button" class="bt-btn quiet" data-remove="${esc(m.id)}">Remove</button>
      </div>`;
      });
    const hidden = spool.hidden
      ? '<button type="button" class="bt-btn quiet" data-restore="1">Bring back the last removed</button>'
      : '';

    paint($('history'), (rows.join('') || '<p class="bt-small">None yet.</p>') + hidden);
    const found = spool.measurements.filter(m => m.compare).map(m => m.compare.de);

    say(
      $('history-summary'),
      found.length > 1
        ? `average ΔE ${(found.reduce((a, b) => a + b, 0) / found.length).toFixed(1)} over ${found.length}`
        : ''
    );
  }

  /* -- notes ---------------------------------------------------------------------------------------------------------- */
  const noteNow = spool => unsaved.get(spool.id) || { note: spool.my_note, tags: spool.tags };
  const keepUnsaved = () => store.set('unsaved', JSON.stringify(Object.fromEntries(unsaved)));

  function renderNotes() {
    const spool = current();
    if (!spool) return;
    const holder = $('tags');
    const all = S.tags.join('|');

    if (holder.dataset.built !== all) {
      holder.innerHTML = S.tags
        .map(
          tag =>
            `<button type="button" data-tag="${esc(tag)}" aria-pressed="false">${esc(tag)}</button>`
        )
        .join('');
      holder.dataset.built = all;
    }

    const now = noteNow(spool);

    for (const button of holder.children)
      button.setAttribute('aria-pressed', String(now.tags.includes(button.dataset.tag)));
    const box = $('note');

    if (noteFor !== spool.id || (document.activeElement !== box && !unsaved.has(spool.id))) {
      if (noteFor !== spool.id)
        say($('note-state'), unsaved.has(spool.id) ? 'Not saved yet, trying again' : '');
      if (box.value !== now.note) box.value = now.note;
      noteFor = spool.id;
    }
  }

  function edit(change) {
    const spool = current();
    if (!spool) return;
    const now = noteNow(spool);
    const next = { note: now.note, tags: now.tags.slice() };

    change(next);
    unsaved.set(spool.id, next);
    keepUnsaved();
    say($('note-state'), 'Saving…');
    clearTimeout(noteTimer);
    noteTimer = setTimeout(flushNotes, 700);
    renderNotes();
    renderSide();
  }

  // One save after another, so an older one never lands after a newer one. A page that is closing sends at once.
  function flushNotes(closing) {
    if (closing === true) return sendNotes(true);
    noteSending = noteSending.then(() => sendNotes(false)).catch(err => console.error(err));
    return noteSending;
  }

  async function sendNotes(closing) {
    clearTimeout(noteTimer);
    const waiting = [...unsaved];
    const replies = await Promise.all(
      waiting.map(([spool, sent]) =>
        request('api/benchtest/note', { spool, note: sent.note, tags: sent.tags }, closing)
      )
    );
    let again = false;

    waiting.forEach(([spool, sent], i) => {
      const reply = replies[i];
      if (reply.ok) {
        justSaved.set(spool, { note: sent.note.trim(), tags: sent.tags, at: Date.now() });
        const row = byId(spool);
        if (row) {
          row.my_note = sent.note.trim();
          row.tags = sent.tags;
        }
        if (unsaved.get(spool) === sent) unsaved.delete(spool);
        warned.delete(spool);
        if (selected === spool && !unsaved.has(spool)) say($('note-state'), 'Saved');
        return;
      }

      const why = reply.body.error || 'trying again';

      if (selected === spool) say($('note-state'), `Not saved yet: ${why}`);
      else if (!warned.has(spool))
        toast(`A note for ${spool} is not saved yet: ${why}`, { bad: true });
      warned.add(spool);
      if (reply.status !== 400) again = true; // refused words stay here to be changed; anything else is tried again
    });

    keepUnsaved();
    if (again) noteTimer = setTimeout(flushNotes, 3000);
  }

  /* -- every number ------------------------------------------------------------------------------------------------ */
  function renderNumbers() {
    if (!$('numbers').open) return;
    const spool = current();
    const live = S && S.live;
    const m = spool && latest(spool);
    const white = S.references.white;
    const names = [...BANDS.map(b => b[0]), 'clear', 'nir'];
    const full = (live && live.settings && live.settings.full_scale) || 65535;
    const value = (set, key) => (set && set[key] !== undefined ? set[key] : '-');
    const rows = names
      .map(key => {
        const now = live ? Number(live.raw[key]) : NaN;
        return `<tr><td>${key === 'clear' ? 'clear (all colours)' : key === 'nir' ? 'near infrared' : `${BANDS.find(b => b[0] === key)[1]} nm`}</td>
        <td class="num">${live ? esc(value(live.raw, key)) : '-'}</td>
        <td class="num">${Number.isFinite(now) ? `${((now / full) * 100).toFixed(1)}%` : '-'}</td>
        <td class="num">${esc(value(live && live.ratio, key))}</td>
        <td class="num">${esc(value(white && white.raw, key))}</td>
        <td class="num">${esc(value(m && m.raw, key))}</td>
        <td class="num">${esc(value(m && m.ratio, key))}</td></tr>`;
      })
      .join('');
    const set = (live && live.settings) || {};
    const info = (live && live.info) || {};

    paint(
      $('numbers-body'),
      `<div class="bt-scroll"><table><thead><tr><th>Band</th><th class="num">Now</th><th class="num">of range</th><th class="num">vs white</th><th class="num">White</th><th class="num">This spool</th><th class="num">vs white</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="bt-small">Gain ${esc(value(set, 'gain'))} · light ${esc(value(set, 'led_ma'))} mA · integration ${esc(value(set, 'atime'))}/${esc(value(set, 'astep'))} · full scale ${esc(value(set, 'full_scale'))} · averages ${esc(value(set, 'average'))} · sensor ${esc(live ? live.identity.sensor_model : '-')} · program ${esc(info.firmware || '-')} · ${esc(info.transport || (live && live.source) || '-')}${info.rssi !== undefined ? ` · Wi-Fi ${esc(info.rssi)} dBm` : ''}</p>`
    );
  }

  /* -- the stacks and the list --------------------------------------------------------------------------------------- */
  function renderSide() {
    if (!S) return;
    const photo = $('photo');
    const placed = S.spools.filter(s => Array.isArray(s.at));
    const key = placed.map(s => `${s.id}:${s.at.join(',')}`).join(' ');

    if (photo.dataset.built !== key) {
      photo.querySelectorAll('button').forEach(b => b.remove());
      for (const s of placed) {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.spool = s.id;
        button.setAttribute('aria-label', `${s.id}: ${named(s)}`);
        button.title = named(s);
        const [x, y, w, h] = s.at;

        Object.assign(button.style, {
          left: `${x}%`,
          top: `${y}%`,
          width: `${w}%`,
          height: `${h}%`
        });

        photo.append(button);
      }

      photo.dataset.built = key;
    }

    const spool = current();

    for (const button of photo.querySelectorAll('button')) {
      const s = byId(button.dataset.spool);
      button.dataset.done = s && s.measurements.length ? '1' : '0';
      button.setAttribute('aria-current', String(!!spool && button.dataset.spool === spool.id));
    }

    const items = ordered().map(s => {
      const m = latest(s);
      const value =
        m && m.compare
          ? `<span class="v ${esc(m.compare.key)}">ΔE ${esc(m.compare.de)}</span>`
          : `<span class="v">${m ? '✓' : ''}</span>`;
      const hasNote = s.my_note || s.tags.length ? ' ✎' : '';
      return `<li><button type="button" data-spool="${esc(s.id)}"><i style="background:${colour(s.hex)}"></i><code>${esc(s.id)}</code><span class="n">${esc(s.name)} <span class="bt-small">${esc(s.brand)}${hasNote}</span></span>${value}</button></li>`;
    });
    const list = $('list');

    paint(list, items.join(''));
    let chosen = null;

    for (const button of list.querySelectorAll('button')) {
      const on = !!spool && button.dataset.spool === spool.id;
      button.setAttribute('aria-current', String(on));
      if (on) chosen = button;
    }

    if (chosen && list.dataset.at !== `${spool.id}:${$('order').value}`) {
      // Keeps the list's own scroll on the spool in hand without moving the page.
      list.scrollTop = Math.max(
        0,
        chosen.offsetTop - list.offsetTop - list.clientHeight / 2 + chosen.offsetHeight / 2
      );
      list.dataset.at = `${spool.id}:${$('order').value}`;
    }
  }

  /* -- results ------------------------------------------------------------------------------------------------------- */
  const share = (part, whole) => (whole ? `${Math.round((100 * part) / whole)}%` : 'n/a');
  const number = value => (value === null || value === undefined ? 'n/a' : String(value));
  const spoolsWord = n => (n === 1 ? '1 spool' : `${n} spools`);

  function score(value, title, about) {
    return `<div class="bt-score"><b>${esc(value)}</b><h3>${esc(title)}</h3><p>${esc(about)}</p></div>`;
  }

  async function loadResults() {
    const reply = await request('api/benchtest/results');
    if (!reply.ok) {
      paint(
        $('results-body'),
        `<p class="bt-panel">${esc(reply.body.error || 'The results could not be read.')}</p>`
      );
      return;
    }

    const r = reply.body;
    const a = r.accuracy;

    say(
      $('results-when'),
      `${r.counts.measured} spools, ${r.counts.measurements} measurements, ${r.counts.readings} readings`
    );
    if (!r.counts.measurements) {
      paint(
        $('results-body'),
        `<div class="bt-panel"><p>Nothing to score yet. ${r.has_white ? 'Measure a spool on the Test screen.' : 'Record the white card and measure a spool on the Test screen.'}</p></div>`
      );
      return;
    }

    const cards = [
      score(
        number(a.median_de),
        'Typical colour difference',
        `ΔE, lower is better, over ${spoolsWord(a.spools)} whose label names a published colour. Under 3 is hard to see.${r.all_published.spools > a.spools ? ` With best-match names too (${spoolsWord(r.all_published.spools)}): ${number(r.all_published.median_de)}.` : ''}`
      ),
      score(
        share(a.within6, a.spools),
        'Close or better',
        `${a.within6} of ${a.spools} within ΔE 6 of the published colour.`
      ),
      score(
        share(r.identification.top1, r.identification.tried),
        'Right spool, first guess',
        `${r.identification.top1} of ${r.identification.tried}: the reading's colour is nearest this spool's published colour.`
      ),
      score(
        share(r.identification.top3, r.identification.tried),
        'Right spool in the top three',
        `${r.identification.top3} of ${r.identification.tried}.`
      ),
      score(
        share(r.recognition.right, r.recognition.tried),
        'Recognised again',
        r.recognition.tried
          ? `${r.recognition.right} of ${r.recognition.tried}: taken out and put back, its eight bands matched the same spool.`
          : 'Measure a spool twice to test this.'
      ),
      score(
        number(r.steadiness),
        'Steadiness',
        'ΔE between one reading and the next. Lower is steadier.'
      )
    ].join('');
    const parts = [`<div class="bt-scores">${cards}</div>`];

    if (r.methods.length) {
      const best = (key, low) =>
        (low ? Math.min : Math.max)(
          ...r.methods.map(m => (m[key] === null ? (low ? Infinity : -Infinity) : m[key]))
        );

      const bestDe = best('median_de', true);
      const bestTop = best('top1', false);
      parts.push(
        `<div class="bt-panel"><div class="bt-head"><h2>Ways of reading, compared</h2><span class="bt-small">like a model benchmark table</span></div><p class="bt-small">The two ΔE columns score spools whose label names a published colour; the two guess columns use every reading of a spool with a published colour.</p><div class="bt-scroll"><table><thead><tr><th>Method</th><th class="num">Typical ΔE</th><th class="num">Close or better</th><th class="num">First guess</th><th class="num">Top three</th></tr></thead><tbody>${r.methods.map(m => `<tr><td><b>${esc(m.name)}</b><br><span class="bt-small">${esc(m.about)}</span></td><td class="num${m.median_de === bestDe ? ' best' : ''}">${esc(number(m.median_de))}</td><td class="num">${esc(share(m.within6, m.spools))}</td><td class="num${m.top1 === bestTop ? ' best' : ''}">${esc(share(m.top1, m.tried))}</td><td class="num">${esc(share(m.top3, m.tried))}</td></tr>`).join('')}</tbody></table></div></div>`
      );
    }

    if (r.patterns.length)
      parts.push(
        `<div class="bt-panel"><div class="bt-head"><h2>What it showed</h2></div><ul>${r.patterns.map(p => `<li>${esc(p)}</li>`).join('')}</ul></div>`
      );
    const measured = r.spools.filter(s => s.compare).sort((x, y) => y.compare.de - x.compare.de);

    if (measured.length) {
      parts.push(
        `<div class="bt-panel"><div class="bt-head"><h2>Every spool, furthest off first</h2><span class="bt-small">Tap a name to open it</span></div><div class="bt-scroll"><table><thead><tr><th>Spool</th><th>Published / read</th><th class="num">ΔE</th><th class="num">Steadiness</th><th class="num">Put back</th><th>Your notes</th></tr></thead><tbody>${measured.map(s => `<tr><td><button type="button" class="bt-link" data-open="${esc(s.id)}">${esc(s.id)} ${esc(s.brand)} ${esc(s.name)}</button></td><td><span class="pair"><span class="sw" style="background:${colour(s.hex)}"></span><span class="sw" style="background:${colour(s.measured_hex)}"></span></span></td><td class="num ${esc(s.compare.key)}">${esc(s.compare.de)}</td><td class="num">${esc(number(s.noise))}</td><td class="num">${esc(number(s.repeat))}</td><td>${esc([s.tags.join(', '), s.my_note].filter(Boolean).join(': '))}</td></tr>`).join('')}</tbody></table></div></div>`
      );
    }

    if (r.confusions.length)
      parts.push(
        `<div class="bt-panel"><div class="bt-head"><h2>Mix-ups</h2></div><ul>${r.confusions
          .slice(0, 12)
          .map(c => `<li>${esc(c.was_name)} read as ${esc(c.read_name)} (${esc(c.times)}×)</li>`)
          .join('')}</ul></div>`
      );

    const groups = r.groups.filter(g => g.rows.length);

    if (groups.length) {
      parts.push(
        `<div class="bt-panel"><div class="bt-head"><h2>By kind of filament</h2></div><div class="bt-scroll"><table><thead><tr><th>Group</th><th class="num">Spools</th><th class="num">Typical ΔE</th><th class="num">Steadiness</th></tr></thead><tbody>${groups.map(g => `<tr><th colspan="4">${esc(g.title)}</th></tr>${g.rows.map(row => `<tr><td>${esc(row.group)}</td><td class="num">${esc(row.spools)}</td><td class="num">${esc(number(row.median_de))}</td><td class="num">${esc(number(row.median_noise))}</td></tr>`).join('')}`).join('')}</tbody></table></div></div>`
      );
    }

    paint($('results-body'), parts.join(''));
  }

  function renderResults() {
    if (tab !== 'results' || !S) return;
    const general = $('general-note');
    const words = generalDraft === null ? S.general_note : generalDraft;
    if (document.activeElement !== general && general.value !== words) general.value = words;
    const stamp = `${S.saved_at}`;
    if (resultsFor !== stamp) {
      resultsFor = stamp;
      loadResults();
    }
  }

  async function saveGeneral(closing) {
    clearTimeout(generalTimer);
    if (generalDraft === null) return;
    const value = generalDraft;
    const reply = await request('api/benchtest/note', { note: value }, closing === true);

    if (reply.ok) {
      if (S) S.general_note = value.trim();
      if (generalDraft === value) {
        generalDraft = null;
        store.set('general', '');
      }
      say($('general-state'), 'Saved');
    } else {
      say($('general-state'), `Not saved yet: ${reply.body.error || 'trying again'}`);
      generalTimer = setTimeout(saveGeneral, 3000);
    }
  }

  function showTab(name) {
    tab = name;
    for (const key of ['test', 'results']) {
      $(`tab-${key}`).setAttribute('aria-selected', String(key === name));
      $(`view-${key}`).hidden = key !== name;
    }
    if (name === 'results') resultsFor = null;
    flushNotes();
    render();
  }

  /* -- what finished -------------------------------------------------------------------------------------------------- */
  function announce() {
    const last = S.last;
    const key = last ? `${last.seq}:${last.id}` : ''; // the count starts again when the server does; the id does not

    if (lastSeq === null) {
      lastSeq = key;
      return;
    }
    if (!last || key === lastSeq) return;
    lastSeq = key;
    if (last.discarded) {
      toast(last.n ? 'Thrown away, nothing kept.' : 'No readings arrived, so nothing was kept.', {
        bad: !last.n
      });
      return;
    }

    beep();
    if (last.kind === 'spool') {
      const spool = byId(last.spool);
      doneSpool = last.spool;
      toast(`Saved ${last.n} readings of ${spool ? named(spool) : last.spool}.`);
    } else {
      toast(`${last.kind === 'white' ? 'White card' : 'Black'} saved. It counts for every spool.`);
      for (const warning of last.warnings || []) toast(warning, { bad: true });
    }
  }

  function render() {
    renderBanner();
    if (!S) {
      $('measure').disabled = true;
      return;
    }
    announce();
    checkWifiCommand();
    renderTop();
    if (tab === 'test') {
      renderSetup();
      renderSpool();
      renderLive();
      renderHistory();
      renderNotes();
      renderNumbers();
      renderSide();
    }

    renderResults();
  }

  /* -- measuring ------------------------------------------------------------------------------------------------------ */
  async function measure(kind) {
    unlockAudio();
    if (S && S.session && kind === 'spool' && S.session.kind !== 'spool') return;
    const spool = current();
    if (kind === 'spool' && !spool) return;
    doneSpool = '';
    await flushNotes();
    const body =
      kind === 'spool' ? { kind, spool: spool.id, count: Number($('count').value) } : { kind };
    const reply = await request('api/benchtest/measure', body);
    if (!reply.ok) toast(reply.body.error || 'That did not start.', { bad: true });
    await refresh();
  }

  async function stop(discard) {
    const reply = await request('api/benchtest/stop', { discard });
    if (!reply.ok) toast(reply.body.error || 'That did not stop.', { bad: true });
    await refresh();
  }

  /* -- brightness --------------------------------------------------------------------------------------------------- */
  function ledNow() {
    const set = (S && S.live && S.live.settings) || (usbState().lastReading || {}).settings || {};
    return set.led_ma || 10;
  }

  async function usbBrightness() {
    let led = ledNow();
    for (let tries = 0; tries < 6; tries += 1) {
      const result = await ColourBridge.request({ cmd: 'autogain' }, 45000);
      if (!result) return 'The sensor did not answer. Check the cable and try again.';
      if (result.ok)
        return `Set: ${result.message || 'the brightness is right.'} Now record the white card.`;
      if (result.code === 'led_off') {
        await ColourBridge.request({ cmd: 'set', led: true });
        continue;
      }
      const dimmer = result.code === 'too_bright' ? ColourGuide.dimmer(led) : null;
      if (dimmer === null) return result.message || 'The brightness could not be set.';
      led = dimmer;
      await ColourBridge.request({ cmd: 'set', led_ma: led });
    }

    return 'The brightness could not be set. Check that the white card is in front of the sensor.';
  }

  async function sendWifi(body) {
    const reply = await request('api/benchtest/command', body);
    if (!reply.ok) {
      brightSaid = reply.body.error || 'The command could not be sent.';
      return null;
    }
    return reply.body;
  }

  async function setBrightness() {
    if (brightBusy || wifiWait) return;
    brightBusy = true;
    brightSaid = 'Finding the best brightness. Keep the white card in place…';
    render();
    if (usbOn()) {
      brightSaid = await usbBrightness();
    } else {
      const queued = await sendWifi({ cmd: 'autogain' });
      if (queued) {
        wifiWait = { id: queued.id, led: ledNow(), since: Date.now() };
        brightSaid = "Sent over Wi-Fi. It runs with the sensor's next reading, about 10 seconds…";
      }
    }

    brightBusy = false;
    refresh();
  }

  async function checkWifiCommand() {
    if (!wifiWait) return;
    const result = S.live && S.live.command_result;

    if (!result || result.id !== wifiWait.id) {
      if (Date.now() - wifiWait.since > 60000) {
        wifiWait = null;
        brightSaid = 'The sensor did not answer. Check that it is powered and on Wi-Fi.';
      }
      return;
    }

    const waited = wifiWait;

    wifiWait = null;
    const dimmer =
      !result.ok && result.code === 'too_bright' ? ColourGuide.dimmer(waited.led) : null;

    if (result.ok)
      brightSaid = `Set: ${result.message || 'the brightness is right.'} Now record the white card.`;
    else if (dimmer !== null) {
      brightBusy = true;
      await sendWifi({ cmd: 'set', led_ma: dimmer });
      await new Promise(resolve => setTimeout(resolve, 3000)); // one reading carries the change before the next command
      const queued = await sendWifi({ cmd: 'autogain' });
      if (queued) wifiWait = { id: queued.id, led: dimmer, since: Date.now() };
      brightBusy = false;
    } else brightSaid = result.message || 'The brightness could not be set.';
  }

  async function restoreBrightness() {
    const set = S && S.references.white && S.references.white.settings;
    if (!set) return;
    const body = { cmd: 'set', gain: set.gain, led_ma: set.led_ma, led: true };

    if (usbOn()) {
      const reply = await ColourBridge.request(body);
      toast(
        reply && reply.ok
          ? 'The light is set like the white card again.'
          : 'The sensor did not take the setting.',
        { bad: !(reply && reply.ok) }
      );
    } else if (await sendWifi(body))
      toast("Sent over Wi-Fi. It applies with the sensor's next reading.");

    refresh();
  }

  /* -- the cable ------------------------------------------------------------------------------------------------------- */
  // One at a time and in order, so a slow moment never loses a reading or sends two out of turn.
  let sending = Promise.resolve();

  function fromCable(reading) {
    sending = sending.then(() => passOn(reading)).catch(err => console.error(err));
  }

  async function passOn(r) {
    const live = S && S.live;
    if (ColourBridge.viaWifi() && live && live.source === 'wifi' && live.age_s < 6) return; // it is already arriving
    const reply = await request('api/benchtest/reading', {
      version: 1,
      simulated: false,
      captured_at: ColourBridge.stamp(),
      calibrated: null,
      device_id: r.device_id,
      channel_id: r.channel_id,
      sensor_id: r.sensor_id,
      sensor_model: r.sensor_model,
      raw: r.raw,
      quality_flags: r.quality_flags || [],
      settings: r.settings,
      info: { firmware: String((usbState().hello || {}).firmware || ''), transport: 'usb' }
    });

    usbRefused = reply.ok || reply.status === 403 ? '' : reply.body.error || '';
    refresh();
  }

  /* -- correcting and adding spools -------------------------------------------------------------------------------- */
  function openEditor(adding) {
    const spool = adding ? null : current();
    editing = adding ? { add: true } : { spool: spool.id };
    say($('dialog-head'), adding ? 'Add a spool' : 'Correct this spool');
    $('f-brand').value = spool ? spool.brand : '';
    $('f-material').value = spool ? spool.material : 'PLA';
    $('f-name').value = spool ? spool.name : '';
    $('f-hex').value = spool ? spool.hex.toLowerCase() : '#808080';
    say($('f-error'), '');
    $('f-reset').hidden = !(spool && spool.edited);
    $('f-remove').hidden = !(spool && /^C\d+$/.test(spool.id));
    $('spool-dialog').showModal();
    $('f-brand').focus();
  }

  async function saveSpool(extra) {
    const fields = {
      brand: $('f-brand').value,
      material: $('f-material').value,
      name: $('f-name').value,
      hex: $('f-hex').value
    };
    const body =
      extra || (editing.add ? { add: true, ...fields } : { spool: editing.spool, ...fields });
    const reply = await request('api/benchtest/spool', body);

    if (!reply.ok) {
      say($('f-error'), reply.body.error || 'Not saved.');
      return;
    }
    $('spool-dialog').close();
    if (editing.add) {
      selected = reply.body.spool;
      store.set('spool', selected);
    }
    toast(extra && extra.remove ? 'Removed.' : 'Saved.');
    await refresh();
  }

  async function removeMeasurement(id) {
    const reply = await request('api/benchtest/delete', { measurement: id });
    if (!reply.ok) {
      toast(reply.body.error || 'Not removed.', { bad: true });
      return;
    }
    toast('Reading removed.', {
      action: {
        label: 'Undo',
        run: async () => {
          await request('api/benchtest/delete', { measurement: id, restore: true });
          refresh();
        }
      }
    });

    refresh();
  }

  /* -- the page's own listeners ------------------------------------------------------------------------------------- */
  function wire() {
    $('tab-test').addEventListener('click', () => showTab('test'));
    $('tab-results').addEventListener('click', () => showTab('results'));
    $('chip-sensor').addEventListener('click', () => {
      showTab('test');
      setupOpen = true;
      render();
      $('setup').scrollIntoView({ block: 'start' });
    });

    for (const id of ['chip-white', 'chip-black']) {
      $(id).addEventListener('click', () => {
        showTab('test');
        setupOpen = true;
        render();
        $(id === 'chip-white' ? 'white-button' : 'black-button').focus();
      });
    }

    $('banner-button').addEventListener('click', async () => {
      const reply = await request('api/modules/color_check/toggle', { enabled: true });
      if (!reply.ok) toast(reply.body.error || 'It could not be switched on.', { bad: true });
      refresh();
    });
    $('setup-toggle').addEventListener('click', () => {
      setupOpen = $('steps').hidden;
      render();
    });
    $('usb-connect').addEventListener('click', async () => {
      if (window.ColourBridge) await ColourBridge.connect();
      render();
    });
    $('usb-disconnect').addEventListener('click', async () => {
      await ColourBridge.disconnect();
      render();
    });
    $('bright-button').addEventListener('click', setBrightness);
    $('white-button').addEventListener('click', () => {
      brightSaid = '';
      measure('white');
    });
    $('black-button').addEventListener('click', () => measure('dark'));
    $('ref-cancel').addEventListener('click', () => stop(true));
    $('measure').addEventListener('click', () => measure('spool'));
    $('stop').addEventListener('click', () => stop(false));
    $('cancel').addEventListener('click', () => stop(true));
    $('next-todo').addEventListener('click', () => goNext());
    $('prev').addEventListener('click', () => step(-1));
    $('next').addEventListener('click', () => step(1));
    $('count').value = store.get('count', '10');
    $('count').addEventListener('change', () => store.set('count', $('count').value));
    $('order').value = store.get('order', 'right');
    if (!$('order').value) $('order').value = 'right';
    $('order').addEventListener('change', () => {
      store.set('order', $('order').value);
      render();
    });
    $('beep').checked = store.get('beep', '1') === '1';
    $('beep').addEventListener('change', () => {
      store.set('beep', $('beep').checked ? '1' : '0');
      unlockAudio();
    });
    for (const id of ['photo', 'list', 'results-body']) {
      $(id).addEventListener('click', e => {
        const button = e.target.closest('[data-spool],[data-open]');
        if (!button) return;
        if (button.dataset.open) {
          showTab('test');
          choose(button.dataset.open);
          window.scrollTo(0, 0);
          return;
        }

        choose(button.dataset.spool, 'show');
      });
    }

    $('history').addEventListener('click', async e => {
      const remove = e.target.closest('[data-remove]');
      if (remove) {
        removeMeasurement(remove.dataset.remove);
        return;
      }
      if (e.target.closest('[data-restore]')) {
        const reply = await request('api/benchtest/restore', { spool: selected });
        if (!reply.ok) toast(reply.body.error || 'Not brought back.', { bad: true });
        refresh();
      }
    });

    $('tags').addEventListener('click', e => {
      const button = e.target.closest('[data-tag]');
      if (!button) return;
      edit(d => {
        d.tags = d.tags.includes(button.dataset.tag)
          ? d.tags.filter(t => t !== button.dataset.tag)
          : d.tags.concat(button.dataset.tag);
      });
    });

    $('note').addEventListener('input', () =>
      edit(d => {
        d.note = $('note').value;
      })
    );
    $('note').addEventListener('blur', () => {
      if (unsaved.size) flushNotes();
    });
    $('general-note').addEventListener('input', () => {
      generalDraft = $('general-note').value;
      store.set('general', JSON.stringify(generalDraft));
      say($('general-state'), 'Saving…');
      clearTimeout(generalTimer);
      generalTimer = setTimeout(saveGeneral, 700);
    });

    $('numbers').addEventListener('toggle', () => {
      if (S) renderNumbers();
    });
    $('bright-restore').addEventListener('click', restoreBrightness);
    $('edit-spool').addEventListener('click', () => {
      if (current()) openEditor(false);
    });
    $('add-spool').addEventListener('click', () => openEditor(true));
    $('spool-form').addEventListener('submit', e => {
      e.preventDefault();
      saveSpool();
    });
    $('f-close').addEventListener('click', () => $('spool-dialog').close());
    $('f-reset').addEventListener('click', () => saveSpool({ spool: editing.spool, reset: true }));
    $('f-remove').addEventListener('click', () => saveSpool({ remove: editing.spool }));
    document.addEventListener('keydown', onKey);
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) refresh();
      else flushNotes(true);
    });
    window.addEventListener('pagehide', () => {
      flushNotes(true);
      saveGeneral(true);
    });
  }

  function goNext() {
    const target = $('next-todo').dataset.target;
    doneSpool = '';
    if (target) choose(target, 'show');
    else showTab('results');
  }

  function onKey(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || tab !== 'test' || $('spool-dialog').open) return;
    if (e.key === 'Escape' && S && S.session) {
      e.preventDefault();
      stop(false);
      return;
    }

    if (e.target.closest && e.target.closest('input,textarea,select')) return;
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      step(-1);
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      step(1);
    } else if (e.key === ' ' || e.key === 'Enter') {
      // Someone tabbing through the page presses what they focused; after a mouse click, Space still measures.
      const on = e.target.closest && e.target.closest('button,a,summary');
      if (on && (e.key === 'Enter' || on.matches(':focus-visible'))) return;
      e.preventDefault();
      if (e.repeat) return;
      if (e.key === 'Enter' && !$('next-todo').hidden) {
        goNext();
        return;
      }
      if (e.key === ' ' && (!S || !S.session) && !moduleOff && !offline) measure('spool');
    }
  }

  /* A clicked button still has the focus and would answer Space itself: without this, Space after "Next" would press it again. */
  document.addEventListener(
    'keyup',
    e => {
      const on = e.key === ' ' && tab === 'test' && e.target.closest && e.target.closest('button');
      if (on && !on.matches(':focus-visible') && !e.target.closest('dialog')) e.preventDefault();
    },
    true
  );

  buildSpectrum();
  wire();
  if (window.ColourBridge) {
    ColourBridge.on(() => render()); // the link changing (connected, unplugged, another page taking the cable)
    ColourBridge.onReading(fromCable);
    if (ColourBridge.take) ColourBridge.take(); // another Deja Vu1 page may be holding the cable
  }

  window.addEventListener('pagehide', () => {
    if (window.ColourBridge && ColourBridge.give) ColourBridge.give();
  });
  refresh().then(() => {
    // words that did not get through last time
    if (unsaved.size) flushNotes();
    saveGeneral();
  });
})();

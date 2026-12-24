/* sounds.js: this device tells you out loud, and plays the radio while you work.
 *
 * Two cards in Settings, Alerts. Sounds: a tune or a spoken sentence for each thing a printer can report, made here in
 * the browser (no sound files), with a volume, quiet hours and a repeat until someone looks. Radio: any station's
 * address, or a search of a public directory (backend/radio.py); it turns itself down while a printer speaks. The
 * settings belong to this device, so the workshop's tablet can ring while your phone stays silent.
 */
'use strict';
window.Sounds = (() => {
  const KEY = 'dejavu1.sounds',
    RADIO = 'dejavu1.radio',
    LAST = 'dejavu1.sounds.last';

  /* A note: [semitones from A4, start in seconds, length in seconds]. */
  // prettier-ignore
  const TUNES = {
    rise: ['Rising', [[3, 0, .16], [7, .13, .16], [10, .26, .16], [15, .39, .5]]],
    fanfare: ['Fanfare', [[-5, 0, .14], [0, .14, .14], [4, .28, .14], [7, .42, .3], [4, .72, .12], [7, .86, .6]]],
    bells: ['Bells', [[15, 0, .9], [12, .28, .9], [7, .56, 1.2]]],
    knock: ['Two knocks', [[0, 0, .1], [0, .2, .18]]],
    fall: ['Falling', [[3, 0, .22], [-2, .2, .22], [-7, .4, .55]]],
    alarm: ['Alarm', [[10, 0, .14], [4, .16, .14], [10, .4, .14], [4, .56, .14], [10, .8, .14], [4, .96, .2]]],
    drop: ['Water drop', [[22, 0, .08], [27, .07, .3]]],
    low: ['Low hum', [[-17, 0, .5], [-14, .35, .7]]]
  };
  const WOOD = ['knock', 'drop'];

  /* What a printer can report: [words, default tune, urgent]. */
  const EVENTS = {
    started: ['A print starts', 'drop', false],
    finished: ['A print finishes', 'fanfare', false],
    paused: ['A print pauses', 'knock', true],
    failed: ['A print fails', 'alarm', true],
    problem: ['The printer reports a problem', 'fall', true],
    layer: ['The first layer looks wrong', 'bells', true],
    cancelled: ['A print is cancelled', 'none', false]
  };
  const ORDER = ['failed', 'problem', 'layer', 'paused', 'finished', 'cancelled', 'started'];

  const fresh = () => ({
    on: false,
    volume: 70,
    from: '',
    to: '',
    urgent: true,
    repeat: false,
    voice: '',
    tunes: Object.fromEntries(Object.entries(EVENTS).map(([k, v]) => [k, v[1]])),
    say: { failed: true, problem: true }
  });

  const read = (key, base) => {
    try {
      return { ...base, ...JSON.parse(localStorage.getItem(key) || '{}') };
    } catch (_) {
      return base;
    }
  };

  let set = read(KEY, fresh()),
    audio = null,
    waiting = null,
    repeating = null,
    held = [];
  let stations = [],
    found = null,
    searching = false,
    playing = null,
    player = null,
    radioWords = '',
    radioVolume = read(RADIO, { volume: 50 }).volume;

  const save = () => {
    try {
      localStorage.setItem(KEY, JSON.stringify(set));
    } catch (_) {
      /* private window */
    }
  };

  const demoSite = () => typeof tour !== 'undefined' && tour.on;

  /* ---------- making a sound ---------- */
  function context() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!audio && AC) audio = new AC();
    if (audio && audio.state === 'suspended') audio.resume().catch(() => {});
    return audio;
  }

  function tune(name) {
    const chosen = TUNES[name],
      ac = chosen && context();
    if (!ac) return 0;
    const out = ac.createGain(),
      t0 = ac.currentTime + 0.03,
      partials = WOOD.includes(name)
        ? [
            [1, 1],
            [2.76, 0.25]
          ]
        : [
            [1, 1],
            [2, 0.32],
            [3, 0.12],
            [4.2, 0.05]
          ];

    out.gain.value = 0.42 * (set.volume / 100) ** 1.6;
    out.connect(ac.destination);
    let end = 0;

    chosen[1].forEach(([semi, start, len]) => {
      partials.forEach(([times, loud]) => {
        const osc = ac.createOscillator(),
          env = ac.createGain(),
          a = t0 + start,
          tail = len + 0.35 / times;
        osc.frequency.value = 440 * 2 ** (semi / 12) * times;
        env.gain.setValueAtTime(0.0001, a);
        env.gain.exponentialRampToValueAtTime(loud, a + 0.012);
        env.gain.exponentialRampToValueAtTime(0.0001, a + tail);
        osc.connect(env);
        env.connect(out);
        osc.start(a);
        osc.stop(a + tail + 0.02);
      });

      end = Math.max(end, start + len + 0.35);
    });

    return end;
  }

  function speak(words) {
    if (!window.speechSynthesis || !words) return 0;
    const u = new SpeechSynthesisUtterance(words),
      voice = speechSynthesis.getVoices().find(v => v.voiceURI === set.voice);
    if (voice) {
      u.voice = voice;
      u.lang = voice.lang;
    }
    u.volume = set.volume / 100;
    speechSynthesis.speak(u);
    return 1 + words.length / 13;
  }

  /* The radio steps back while a printer has something to say. */
  let duckTimer = null;

  function duck(seconds) {
    if (!player || !playing) return;
    player.volume = radioVolume / 500;
    clearTimeout(duckTimer);
    duckTimer = setTimeout(() => {
      if (player) player.volume = radioVolume / 100;
    }, seconds * 1000);
  }

  function ring(kind, words) {
    const sound = set.tunes[kind] || 'none',
      length = sound === 'none' ? 0 : tune(sound);
    const talk = set.say[kind] ? words : '';
    if (talk) setTimeout(() => speak(talk), length * 1000);
    if (length || talk) duck(length + (talk ? 2 + talk.length / 13 : 0.4));
  }

  function quietNow(now = new Date()) {
    if (!set.from || !set.to || set.from === set.to) return false;
    const at = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    return set.from < set.to ? at >= set.from && at < set.to : at >= set.from || at < set.to;
  }

  /* ---------- what to say ---------- */
  function sentence(kind, event) {
    const who = event.printer_name || 'The printer',
      file = String(event.file || '')
        .replace(/\.(gcode|gco|g|3mf)$/i, '')
        .replace(/[_]+/g, ' ');
    const what = file ? `: ${file}` : '';
    if (kind === 'finished') return `${who} is finished${what}.`;
    if (kind === 'started') return `${who} started${what}.`;
    if (kind === 'paused') return `${who} paused${what}.`;
    if (kind === 'failed') return `${who} failed${what}. It needs you.`;
    if (kind === 'cancelled') return `${who}: print cancelled.`;
    if (kind === 'layer') return `${who}. ${event.headline || 'The first layer needs a look'}.`;
    return `${who} needs you. ${(event.problem && event.problem.title) || 'It reports a problem'}.`;
  }

  function kindOf(event) {
    if (event.type === 'print_event') return EVENTS[event.event] ? event.event : null;
    if (event.type === 'printer_problem') return 'problem';
    if (event.type === 'layer_check') return 'layer';
    return null;
  }

  /* One stop can arrive as three events (paused, a code, the black box). They are gathered for a moment and the most urgent one speaks. */
  function onEvent(event) {
    const kind = kindOf(event);
    if (!set.on || !kind) return;
    held.push([kind, event]);
    clearTimeout(waiting);
    waiting = setTimeout(() => {
      const [k, ev] = held.sort((a, b) => ORDER.indexOf(a[0]) - ORDER.indexOf(b[0]))[0];
      held = [];
      if (!firstTab(`${ev.id}|${ev.time}`)) return;
      const urgent = EVENTS[k][2];
      if (quietNow() && !(urgent && set.urgent)) return;
      const words = sentence(k, ev);
      ring(k, words);
      if (urgent && set.repeat) again(k, words);
    }, 900);
  }

  /* Two open tabs would ring twice: the first to write the event's number rings. */
  function firstTab(id) {
    try {
      if (localStorage.getItem(LAST) === id) return false;
      localStorage.setItem(LAST, id);
    } catch (_) {
      /* private window: ring */
    }

    return true;
  }

  function again(kind, words) {
    hush();
    let left = 10;
    repeating = setInterval(() => {
      ring(kind, words);
      if (--left < 1) hush();
    }, 60000);
    ['pointerdown', 'keydown'].forEach(n => document.addEventListener(n, hush, { once: true }));
  }

  function hush() {
    clearInterval(repeating);
    repeating = null;
  }

  /* ---------- the Sounds card ---------- */
  function soundsHtml() {
    const rows = Object.entries(EVENTS)
      .map(
        ([k, [words]]) => `<li><span class="snd-what">${words}</span>
      <select data-snd-tune="${k}" aria-label="Sound: ${words}"><option value="none">No sound</option>${Object.entries(
        TUNES
      )
        .map(
          ([n, [label]]) =>
            `<option value="${n}"${set.tunes[k] === n ? ' selected' : ''}>${label}</option>`
        )
        .join('')}</select>
      <label class="snd-say"><input type="checkbox" data-snd-say="${k}"${set.say[k] ? ' checked' : ''}> <span>Say it</span></label>
      <button type="button" class="btn small" data-snd="try" data-kind="${k}" aria-label="Try: ${words}">Try</button></li>`
      )
      .join('');
    const voices = window.speechSynthesis ? speechSynthesis.getVoices() : [];

    return `<ul class="snd-rows">${rows}</ul>
      <div class="field-row field-row-end">
        <label class="field snd-vol">Volume<input type="range" data-snd-set="volume" min="0" max="100" value="${set.volume}"></label>
        <label class="field field-hour">Quiet from<input type="time" data-snd-set="from" value="${esc(set.from)}"></label>
        <label class="field field-hour">until<input type="time" data-snd-set="to" value="${esc(set.to)}"></label>
        ${
          voices.length
            ? `<label class="field">Voice<select data-snd-set="voice"><option value="">This device's own</option>${voices
                .map(
                  v =>
                    `<option value="${esc(v.voiceURI)}"${set.voice === v.voiceURI ? ' selected' : ''}>${esc(v.name)} (${esc(v.lang)})</option>`
                )
                .join('')}</select></label>`
            : ''
        }
      </div>
      <div class="lck-options">
        <label class="lck-opt"><input type="checkbox" data-snd-set="urgent"${set.urgent ? ' checked' : ''}> <span>Pauses, failures and problems also sound in quiet hours</span></label>
        <label class="lck-opt"><input type="checkbox" data-snd-set="repeat"${set.repeat ? ' checked' : ''}> <span>Repeat those every minute until someone touches this page (10 times at most)</span></label>
      </div>
      <p class="field-hint keep">Keep Deja Vu1 open on this device to hear it. For a phone in your pocket, use Notifications above.</p>`;
  }

  function drawSounds() {
    const host = $('sounds-body'),
      box = $('sounds-on');
    if (!host || !box) return;
    box.checked = set.on;
    host.hidden = !set.on;
    if (set.on && !host.contains(document.activeElement)) paint(host, soundsHtml());
  }

  /* ---------- the radio ---------- */
  function stationRow(s, kept) {
    const on = playing && playing.url === s.url;
    const about = [s.country, (s.tags || []).join(', '), s.kbps ? `${s.kbps} kbps` : '']
      .filter(Boolean)
      .join(' · ');
    return `<li${on ? ' class="is-on"' : ''}><button type="button" class="btn small" data-radio="${on ? 'stop' : 'play'}" data-url="${esc(s.url)}" data-name="${esc(s.name)}">${on ? 'Stop' : 'Play'}</button>
      <span class="rad-name"><b>${esc(s.name)}</b>${about ? `<span>${esc(about)}</span>` : ''}</span>
      <button type="button" class="btn small" data-radio="${kept ? 'remove' : 'keep'}" data-url="${esc(s.url)}" data-name="${esc(s.name)}">${kept ? 'Remove' : 'Keep'}</button></li>`;
  }

  function drawRadio() {
    const host = $('radio-lists');
    if (host) {
      const mine = new Set(stations.map(s => s.url));
      paint(
        host,
        `${radioWords ? `<p class="lck-why" role="status">${esc(radioWords)}</p>` : ''}
        ${stations.length ? `<h3 class="lck-h">Your stations</h3><ul class="rad-list">${stations.map(s => stationRow(s, true)).join('')}</ul>` : ''}
        ${searching ? '<p class="lck-why" role="status">Searching…</p>' : ''}
        ${
          found && !searching
            ? `<h3 class="lck-h">Found</h3>${
                found.length
                  ? `<ul class="rad-list">${found
                      .filter(s => !mine.has(s.url))
                      .map(s => stationRow(s, false))
                      .join('')}</ul>`
                  : '<p class="lck-why">No station by that name. Try a kind of music, such as jazz.</p>'
              }`
            : ''
        }`
      );
    }

    let chip = $('radio-chip');

    if (!playing) {
      if (chip) chip.remove();
      return;
    }
    if (!chip) {
      chip = document.createElement('button');
      chip.type = 'button';
      chip.id = 'radio-chip';
      chip.className = 'wo-pill rad-chip';
      chip.dataset.radio = 'stop';
      const dock = document.querySelector('#strip .strip-end');
      if (dock) dock.prepend(chip);
    }

    chip.textContent = playing.name;
    chip.title = `Stop the radio: ${playing.name}`;
    chip.setAttribute('aria-label', chip.title);
  }

  function stopRadio() {
    playing = null;
    if (player) {
      player.pause();
      player.removeAttribute('src');
      player.load();
    }

    drawRadio();
  }

  function playRadio(name, url) {
    if (!player) {
      player = new Audio();
      player.preload = 'none';
      player.addEventListener('playing', () => {
        radioWords = '';
        drawRadio();
      });
      player.addEventListener('error', () => {
        if (!playing) return;
        radioWords = `${playing.name} does not answer, or sends a kind of sound this browser can't play. Try another station.`;
        stopRadio();
      });
    }

    playing = { name, url };
    radioWords = `Connecting to ${name}…`;
    player.src = url;
    player.volume = radioVolume / 100;
    const started = player.play();

    if (started)
      started.catch(() => {
        /* the error event says why */
      });
    drawRadio();
  }

  async function radioPost(verb, body) {
    const r = await postJSON(`/api/radio/${verb}`, body);
    if (!r.ok) {
      toast(r.body.error || `HTTP ${r.status}`, 'warn', 8000);
      return;
    }
    stations = r.body.stations || [];
    drawRadio();
  }

  async function onRadio(e) {
    const b = e.target.closest && e.target.closest('[data-radio]');
    if (!b) return;
    const what = b.dataset.radio,
      url = b.dataset.url,
      name = b.dataset.name;
    if (what === 'play') playRadio(name, url);
    else if (what === 'stop') {
      radioWords = '';
      stopRadio();
    } else if (what === 'keep') radioPost('keep', { name, url });
    else if (what === 'remove') radioPost('remove', { url });
  }

  async function onSearch(e) {
    e.preventDefault();
    const words = $('radio-q').value.trim(),
      country = $('radio-country').value.trim();

    if (/^https?:\/\//i.test(words)) {
      let name = words;
      try {
        name = new URL(words).hostname;
      } catch (_) {
        /* the server says what is wrong with it */
      }

      await radioPost('keep', { name, url: words });
      return;
    }

    if (demoSite()) {
      radioWords = 'The online demo has no radio search. The installed app does.';
      drawRadio();
      return;
    }

    searching = true;
    radioWords = '';
    drawRadio();
    const body = await getJSON(
      `/api/radio/search?q=${encodeURIComponent(words)}&country=${encodeURIComponent(country)}`
    ).catch(err => ({ error: err.message }));

    searching = false;
    found = body.stations || null;
    radioWords = body.error || '';
    drawRadio();
  }

  async function loadStations() {
    if (!$('radio-lists')) return;
    const body = await getJSON('/api/radio').catch(() => null);
    if (body && body.stations) {
      stations = body.stations;
      drawRadio();
    }
  }

  /* ---------- wiring ---------- */
  function init() {
    window.addEventListener('dv-live-event', e => {
      if (e.detail) onEvent(e.detail);
    });
    document.addEventListener('click', onRadio);

    // A browser keeps a page silent until someone has pressed something on it.
    document.addEventListener(
      'pointerdown',
      () => {
        if (set.on) context();
      },
      { once: true }
    );
    const box = $('sounds-on'),
      host = $('sounds-body');

    if (box)
      box.addEventListener('change', () => {
        set.on = box.checked;
        save();
        drawSounds();
        if (set.on) tune('drop');
        else hush();
      });

    if (host) {
      host.addEventListener('change', e => {
        const d = e.target.dataset;
        if (d.sndTune) {
          set.tunes[d.sndTune] = e.target.value;
          tune(e.target.value);
        } else if (d.sndSay) set.say[d.sndSay] = e.target.checked;
        else if (d.sndSet)
          set[d.sndSet] =
            e.target.type === 'checkbox'
              ? e.target.checked
              : e.target.type === 'range'
                ? +e.target.value
                : e.target.value;
        else return;

        save();
      });

      host.addEventListener('click', e => {
        const b = e.target.closest('[data-snd="try"]');
        if (b)
          ring(
            b.dataset.kind,
            sentence(b.dataset.kind, {
              printer_name: 'Your printer',
              file: 'phone stand.gcode',
              headline: 'T0 and T1 look swapped',
              problem: { title: 'Filament ran out on T2' }
            })
          );
      });
    }

    const form = $('radio-form');
    if (form) form.addEventListener('submit', onSearch);
    const volume = $('radio-volume');

    if (volume) {
      volume.value = radioVolume;
      volume.addEventListener('input', () => {
        radioVolume = +volume.value;
        if (player) player.volume = radioVolume / 100;
        try {
          localStorage.setItem(RADIO, JSON.stringify({ volume: radioVolume }));
        } catch (_) {
          /* private window */
        }
      });
    }

    if (window.speechSynthesis && speechSynthesis.addEventListener)
      speechSynthesis.addEventListener('voiceschanged', drawSounds);
    window.addEventListener('dv-section', e => {
      if (e.detail && e.detail.tab === 'modules') {
        drawSounds();
        if (!stations.length) loadStations();
      }
    });

    drawSounds();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return {
    ring,
    quietNow,
    sentence,
    onEvent,
    get settings() {
      return set;
    },
    get playing() {
      return playing;
    }
  };
})();

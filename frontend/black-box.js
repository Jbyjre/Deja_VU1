/* black-box.js: what a print looked like just before it stopped.
 *
 * The Black box sheet on the Printer screen. While a real printer prints, Deja Vu1 keeps the last 45 seconds of camera
 * pictures and readings; when the print stops they are saved (backend/black_box.py). This plays one back: the picture,
 * which head was in use, its temperature, and a strip you drag through time. Everything stays on the computer.
 */
'use strict';
window.BlackBox = (() => {
  const POLL_MS = 5000,
    SPEED = 4;
  let data = null,
    open = null,
    at = 0,
    timer = null,
    printer = null;

  const demoSite = () => typeof tour !== 'undefined' && tour.on;
  const live = d => d && !d.error && !d.module_disabled && (d.connected !== false || d.demo);
  const degrees = v =>
    v == null ? '—' : typeof formatTemp === 'function' ? formatTemp(v) : `${Math.round(v)} °C`;

  const when = s =>
    new Date(s * 1000).toLocaleString([], {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });

  const span = () => [
    Math.min(-1, open.readings.length ? open.readings[0].t : -45),
    Math.max(1, open.readings.length ? open.readings[open.readings.length - 1].t : 20)
  ];

  const place = t => {
    const [a, b] = span();
    return ((100 * (t - a)) / (b - a)).toFixed(2);
  };

  const upTo = (list, t) => {
    let found = 0;
    list.forEach((x, n) => {
      if (x.t <= t + 0.01) found = n;
    });
    return list.length ? found : -1;
  };

  function picture(n) {
    if (open.drawn) return `data:image/svg+xml;utf8,${encodeURIComponent(open.drawn[n] || '')}`;
    return api(`/api/blackbox/frame?id=${encodeURIComponent(open.id)}&n=${n}`);
  }

  /* ---------- the strip: which head, how hot, when it stopped ---------- */
  function strip() {
    const [a, b] = span(),
      rows = open.readings,
      runs = [];
    rows.forEach((r, n) => {
      const end = n + 1 < rows.length ? rows[n + 1].t : b,
        last = runs[runs.length - 1];
      if (last && last.head === r.head) last.end = end;
      else runs.push({ head: r.head, start: r.t, end });
    });

    const lane = runs
      .map(
        r => `<span class="bbx-head${r.head ? '' : ' is-none'}" data-head="${esc(r.head || '')}"
      style="left:${place(r.start)}%;width:${(place(r.end) - place(r.start)).toFixed(2)}%">${esc(r.head || '')}</span>`
      )
      .join('');
    const temps = rows.map(r => [r.t, (r.heads || {})[r.head] || []]);
    const top = Math.max(100, ...temps.map(([, h]) => Math.max(h[0] || 0, h[1] || 0))) * 1.08;
    const low = Math.min(...temps.map(([, h]) => (h[0] == null ? top : h[0])), top * 0.7) * 0.94;

    const line = i => {
      let pen = 'M';
      return temps
        .map(([t, h]) => {
          if (h[i] == null) {
            pen = 'M';
            return '';
          }
          const point = `${pen}${((1000 * (t - a)) / (b - a)).toFixed(1)} ${(100 - (100 * (h[i] - low)) / (top - low)).toFixed(1)}`;
          pen = 'L';
          return point;
        })
        .join('');
    };

    return `<div class="bbx-strip"><div class="bbx-lane" aria-hidden="true">${lane}</div>
      <svg class="bbx-temps" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true"><path class="is-target" d="${line(1)}"/><path class="is-real" d="${line(0)}"/></svg>
      <i class="bbx-stop" style="left:${place(0)}%"></i><i class="bbx-now" id="bbx-now"></i>
      <input type="range" id="bbx-time" min="${a}" max="${b}" step="0.5" value="${at}" aria-label="Moment of the recording"></div>
      <div class="bbx-scale" aria-hidden="true"><span>${Math.round(a)} s</span><span style="left:${place(0)}%">stopped</span><span>+${Math.round(b)} s</span></div>`;
  }

  function show() {
    if (!open || !$('bbx-time')) return;
    const f = upTo(open.frames, at),
      r = open.readings[upTo(open.readings, at)] || {},
      head = (r.heads || {})[r.head] || [];
    const img = $('bbx-img');

    if (img && f >= 0) {
      const src = picture(f);
      if (img.getAttribute('src') !== src) img.src = src;
    }
    $('bbx-now').style.left = `${place(at)}%`;
    if (+$('bbx-time').value !== at) $('bbx-time').value = at;
    const words = [
      `${at > 0 ? '+' : ''}${at.toFixed(1)} s`,
      r.head ? `${r.head} at ${degrees(head[0])} of ${degrees(head[1])}` : 'No head picked up',
      r.layer != null ? `Layer ${r.layer}${r.layers ? ` of ${r.layers}` : ''}` : '',
      r.bed && r.bed[0] != null ? `Bed ${degrees(r.bed[0])}` : ''
    ].filter(Boolean);

    $('bbx-read').textContent = words.join(' · ');
    $('bbx-time').setAttribute('aria-valuetext', words.join(', '));
  }

  function player() {
    const file = open.file || '',
      cut = /\.(gcode|gco|g)$/i.test(file) && open.layer > 1;

    return `<div class="bbx-play">
      <button type="button" class="lck-link" data-bbx="back">All recordings</button>
      <h3 class="bbx-title">${esc(open.words)}</h3>
      <p class="lck-why">${esc([when(open.at), file, open.code].filter(Boolean).join(' · '))}</p>
      <div class="bbx-cols"><div class="bbx-watch"><figure class="lck-pic">${open.frames.length ? '<img id="bbx-img" alt="The camera picture at this moment">' : '<p class="bbx-none">The camera gave no picture for this one. The readings below are complete.</p>'}</figure>
      ${strip()}
      <div class="bbx-bar"><button type="button" class="btn small" data-bbx="play" aria-pressed="${!!timer}">${timer ? 'Pause' : 'Play'}</button><output id="bbx-read"></output></div></div>
      <div class="bbx-say">      ${open.signs.length ? `<h3 class="lck-h">What the readings show</h3><ul class="bbx-signs">${open.signs.map(s => `<li>${esc(s)}</li>`).join('')}</ul>` : '<p class="lck-why">The readings were steady right up to the stop.</p>'}
      ${open.practice ? '<p class="lck-why">A drawn example. On your printer these are pictures from its own camera.</p>' : ''}
      <div class="lck-row">
        ${cut ? `<button type="button" class="btn primary" data-finish-file="${esc(file)}" data-finish-layer="${open.layer}"${open.practice ? '' : ' data-finish-from="printer"'}>Print only the rest…</button>` : ''}
        ${
          demoSite()
            ? ''
            : `<a class="btn" href="${esc(api(`/api/blackbox/share?id=${encodeURIComponent(open.id)}`))}" download>Save as one file</a>
        <button type="button" class="btn" data-bbx="keep">${open.kept ? 'Kept' : 'Keep'}</button>
        <button type="button" class="btn danger" data-bbx="delete">Delete</button>`
        }
      </div></div></div></div>`;
  }

  /* ---------- the list ---------- */
  function tally() {
    const rows = Object.entries(data.by_head || {});
    if (!rows.length) return '';
    const most = Math.max(...rows.map(r => r[1]));

    return `<h3 class="lck-h">The head in use when a print failed</h3><ul class="bbx-tally">${[
      'T0',
      'T1',
      'T2',
      'T3'
    ]
      .map(h => {
        const n = (data.by_head || {})[h] || 0;
        return `<li><span>${h}</span><i style="--n:${n / most}"></i><b>${n}</b></li>`;
      })
      .join(
        ''
      )}</ul>${data.pattern ? `<p class="bbx-pattern">${data.pattern.count} of the last ${data.pattern.of} failed on ${esc(data.pattern.head)}. Look at that head first.</p>` : ''}`;
  }

  function list() {
    const rec = data.recording;
    const now = !data.on
      ? 'Off. Nothing is being kept.'
      : rec
        ? rec.stopping
          ? 'The print stopped. Recording the next seconds…'
          : `Recording. The last ${data.seconds[0]} seconds are kept and written over.`
        : data.practice
          ? 'On a real printer this records by itself.'
          : 'Waits for a print. It records by itself.';
    const rows = data.records
      .map(
        r => `<li><button type="button" class="bbx-row" data-bbx="open" data-id="${esc(r.id)}" data-kind="${esc(r.kind)}">
      <span class="bbx-what">${esc(r.words)}</span><span class="lck-file">${esc([when(r.at), r.file].filter(Boolean).join(' · '))}</span>
      <span class="bbx-tags">${esc([r.head, r.layer != null ? `layer ${r.layer}` : '', r.kept ? 'kept' : ''].filter(Boolean).join(' · '))}</span></button></li>`
      )
      .join('');

    return `<p class="lck-verdict" role="status">${esc(now)}</p>
      ${rows ? `<ul class="bbx-list">${rows}</ul>` : `<p class="lck-why">When a print fails, pauses or reports a problem, the ${data.seconds[0]} seconds before it and the ${data.seconds[1]} after are saved here.</p>`}
      ${
        data.practice
          ? demoSite()
            ? ''
            : '<div class="lck-row"><button type="button" class="btn" data-bbx="example">Show an example</button></div>'
          : `<div class="lck-options"><label class="lck-opt"><input type="checkbox" data-bbx-on${data.on ? ' checked' : ''}> <span>Record while printing</span></label></div>
        ${rec && !rec.stopping ? '<div class="lck-row"><button type="button" class="btn" data-bbx="save">Keep the last 45 seconds</button></div>' : ''}
        ${rec && rec.no_picture ? `<p class="lck-why">No camera picture right now: ${esc(rec.no_picture)}</p>` : ''}
        ${data.camera ? '' : '<p class="lck-why">The Camera bridge is off in Settings, so only the readings are kept.</p>'}`
      }
      ${tally()}
      <p class="lck-why">Kept on this computer only. The newest 12 stay, plus the ones you keep.</p>`;
  }

  function draw() {
    const host = $('pp-box-body');
    if (!host) return;
    if (!data) {
      paint(host, '<p class="lck-why">Reading the recordings…</p>');
      return;
    }
    if (!live(data)) {
      paint(
        host,
        data.module_disabled
          ? ''
          : '<p class="lck-why">Add a printer, or turn on demo data, to see the black box.</p>'
      );
      return;
    }

    paint(host, open ? player() : list());
    if (open) show();
  }

  // Questions are numbered: an answer older than what is on the screen (a slow computer, or a change made meanwhile) is dropped.
  let asked = 0,
    shown = 0;

  async function load() {
    if (!$('pp-box-body')) return;
    const mine = currentPrinter;

    if (mine !== printer) {
      printer = mine;
      data = null;
      stop();
      open = null;
    }

    const turn = ++asked;

    try {
      const body = await getJSON(api('/api/blackbox'));
      if (mine !== currentPrinter || turn < shown) return;
      shown = turn;
      data = body;
    } catch (_) {
      return;
    }

    if (!open) draw();
  }

  function stop() {
    clearInterval(timer);
    timer = null;
  }

  function play() {
    if (timer) {
      stop();
      draw();
      return;
    }

    const [a, b] = span();
    if (at >= b) at = a;
    timer = setInterval(() => {
      at = Math.min(b, +(at + SPEED / 10).toFixed(1));
      if (at >= b || !$('bbx-time') || !$('bbx-time').offsetParent) {
        stop();
        draw();
        return;
      }

      show();
    }, 100);
    draw();
  }

  async function pick(id) {
    stop();
    const body = await getJSON(api(`/api/blackbox/record?id=${encodeURIComponent(id)}`)).catch(
      () => null
    );

    if (!body || body.error || !body.readings) {
      toast((body && body.error) || 'That recording could not be opened', 'warn');
      return;
    }
    open = body;
    at = 0;
    if (!open.drawn)
      open.frames.forEach((_, n) => {
        new Image().src = picture(n);
      }); // so dragging never waits for a picture
    draw();
    const sheet = $('pp-box');
    if (sheet) sheet.scrollIntoView({ block: 'nearest' });
  }

  async function post(verb, body) {
    const r = await postJSON(api(`/api/blackbox/${verb}`), body || {});
    if (!r.ok) {
      toast(r.body.error || `HTTP ${r.status}`, 'warn', 8000);
      return null;
    }
    shown = ++asked;
    data = r.body;
    return r.body;
  }

  async function onClick(e) {
    const b = e.target.closest('[data-bbx]');
    if (!b) return;
    const what = b.dataset.bbx;

    if (what === 'open') pick(b.dataset.id);
    else if (what === 'back') {
      stop();
      open = null;
      draw();
      load();
    } else if (what === 'play') play();
    else if (what === 'example' || what === 'save') {
      const r = await post(what);
      if (r && r.made) pick(r.made);
    } else if (what === 'keep') {
      if (await post('keep', { id: open.id, on: !open.kept })) {
        open.kept = !open.kept;
        draw();
      }
    } else if (
      what === 'delete' &&
      window.confirm('Delete this recording?') &&
      (await post('delete', { id: open.id }))
    ) {
      stop();
      open = null;
      draw();
    }
  }

  function init() {
    const host = $('pp-box-body');
    if (!host) return;
    host.addEventListener('click', onClick);
    host.addEventListener('input', e => {
      if (e.target.id === 'bbx-time') {
        if (timer) {
          stop();
          draw();
        }
        at = +e.target.value;
        show();
      }
    });

    host.addEventListener('change', async e => {
      if ('bbxOn' in e.target.dataset) {
        await post('settings', { on: e.target.checked });
        draw();
      }
    });

    document.addEventListener('click', e => {
      if (e.target.closest && e.target.closest('[data-open="box"]')) load();
    });
    window.addEventListener('dv-live-event', e => {
      if (e.detail && e.detail.type === 'black_box') load();
    });
    setInterval(() => {
      if (
        !document.hidden &&
        !open &&
        $('pp-box') &&
        $('pp-box').offsetParent &&
        !$('pp-box').closest('#cp-hold')
      )
        load();
    }, POLL_MS);
    draw();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return { load, pick };
})();

/* layer-check.js: does each colour of the first layer show where the file puts it?
 *
 * The First layer sheet on the Printer screen, and a line on the "This print" card. Everything it says comes from
 * /api/layercheck (backend/layer_watch.py): the check runs on the computer, on the printer's own camera picture and
 * the print's own file, with no AI service. A real printer is set up once by printing four shapes and pressing them
 * in the picture; a practice printer gets a drawn picture, labelled as one.
 */
'use strict';
window.LayerCheck = (() => {
  const POLL_MS = 5000,
    CHIP_MS = 30000;
  const CHIPS = {
    ok: 'First layer: looks right',
    look: 'First layer: needs a look',
    cannot_tell: 'First layer: could not judge'
  };
  const PRESS = [
    'Now press the square.',
    'Now press the circle.',
    'Now press the triangle.',
    'Now press the ring.'
  ];
  let data = null,
    seen = null,
    picking = [],
    cursor = [0.5, 0.5],
    showSetup = false,
    busy = '',
    readAt = 0,
    wide = false;

  const demoSite = () => typeof tour !== 'undefined' && tour.on;
  const live = d => d && !d.error && !d.module_disabled && (d.connected !== false || d.demo);
  const printing = s => !!s && (s.state === 'printing' || s.state === 'paused');
  const colour = c => (/^#[0-9a-f]{6}$/i.test(c || '') ? c : 'transparent');

  function pictureUrl(kind) {
    if (demoSite()) {
      const pid =
        currentPrinter && currentPrinter !== tour.rec.default_printer ? `-${currentPrinter}` : '';
      return `demo/layer-check-${data.last && data.last.verdict === 'look' ? 'swap' : 'ok'}${pid}.png`;
    }

    const at = kind === 'setup' ? data.setup_at : data.last && data.last.at;
    return `${api(`/api/layercheck/picture?kind=${kind}`)}&v=${Math.round(at || 0)}`;
  }

  /* ---------- the picture ---------- */
  /* The part of the picture around the places that were looked at, in the same shape for every print, so a small part is not a speck. */
  function crop(w, h) {
    const dots = data.dots || [];
    if (wide || !dots.length) return [0, 0, w, h];
    const xs = dots.map(d => d[0] * w),
      ys = dots.map(d => d[1] * h);
    const pad = Math.max(w * 0.03, (Math.max(...xs) - Math.min(...xs)) * 0.12);
    let cw = Math.max(...xs) - Math.min(...xs) + 2 * pad,
      ch = Math.max(...ys) - Math.min(...ys) + 2 * pad;

    if (cw / ch < 1.6) cw = ch * 1.6;
    else ch = cw / 1.6;
    cw = Math.min(cw, w);
    ch = Math.min(ch, h);
    const cx = (Math.max(...xs) + Math.min(...xs)) / 2,
      cy = (Math.max(...ys) + Math.min(...ys)) / 2;

    return [
      Math.max(0, Math.min(w - cw, cx - cw / 2)),
      Math.max(0, Math.min(h - ch, cy - ch / 2)),
      cw,
      ch
    ].map(n => +n.toFixed(1));
  }

  function judged() {
    const last = data.last;
    if (!last || !data.picture || !last.size) return '';
    const [w, h] = last.size,
      box = crop(w, h),
      r = +Math.max(1, box[2] / 230).toFixed(2);
    const colours = {};

    last.heads.forEach(row => {
      colours[row.tool] = colour(row.expected);
    });
    const dots = (data.dots || [])
      .map(
        ([u, v, on, tool]) =>
          `<circle cx="${(u * w).toFixed(1)}" cy="${(v * h).toFixed(1)}" r="${on ? r : r * 1.3}"${on ? ` class="on" fill="${colours[tool] || '#fff'}"` : ' class="off"'}/>`
      )
      .join('');

    return `<figure class="lck-pic"><svg viewBox="${box.join(' ')}" role="img" aria-label="The camera picture that was checked, with the places it looked">
        <image href="${esc(pictureUrl('last'))}" width="${w}" height="${h}" preserveAspectRatio="none"/>${dots}</svg>
      <figcaption><span>Dots: where the camera looked, in the file's colour. Red rings: bare plate.</span>
        <button type="button" class="lck-link" data-lck="wide">${wide ? 'Close up' : 'Whole picture'}</button></figcaption></figure>`;
  }

  function setupPicture() {
    if (!data.setup_picture || !data.setup_size)
      return '<p class="lck-why">No setup picture yet.</p>';
    const [w, h] = data.setup_size;
    const marks = (picking.length ? picking : data.points || [])
      .map(
        ([u, v], n) =>
          `<g transform="translate(${(u * w).toFixed(1)} ${(v * h).toFixed(1)})"><circle r="${w / 60}"/><text y="${w / 150}">${n + 1}</text></g>`
      )
      .join('');
    const aim =
      picking.length < 4
        ? `<circle class="lck-cursor" cx="${cursor[0] * w}" cy="${cursor[1] * h}" r="${w / 90}"/>`
        : '';

    return `<p class="lck-why" role="status">${picking.length < 4 ? PRESS[picking.length] : 'All four are marked. Save them.'}</p>
      <div class="lck-pic lck-aim" tabindex="0" role="button" aria-label="The setup picture: press each shape, or move the marker with the arrow keys and press Enter">
        <img src="${esc(pictureUrl('setup'))}" alt="" width="${w}" height="${h}">
        <svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${marks}${aim}</svg></div>
      <div class="lck-row">
        <button type="button" class="btn small" data-lck="undo"${picking.length ? '' : ' disabled'}>Undo</button>
        <button type="button" class="btn small primary" data-lck="save"${picking.length === 4 && !busy ? '' : ' disabled'}>Save the four shapes</button>
      </div>`;
  }

  /* ---------- the card ---------- */
  function verdictLine() {
    const last = data.last;
    if (busy === 'run' || data.checking)
      return '<p class="lck-verdict" role="status">Looking at the first layer…</p>';
    if (!data.calibrated)
      return '<p class="lck-verdict" role="status">Set up the camera once, and every print is checked after its first layer.</p>';
    if (!last) return '<p class="lck-verdict" role="status">No first layer checked yet.</p>';
    const when =
      last.file === data.file && data.printing
        ? ''
        : `<span class="lck-file">${esc(last.file)}</span>`;
    return `<p class="lck-verdict" role="status" data-verdict="${esc(last.verdict)}"><span>${esc(last.headline)}</span>${when}</p>`;
  }

  const swatch = (c, title) =>
    `<span class="lck-sw${colour(c) === 'transparent' ? ' is-none' : ''}" style="--c:${colour(c)}" title="${title}"></span>`;

  function headRows() {
    if (!data.last) return '';
    return `<ul class="lck-heads">${data.last.heads
      .map(
        row => `<li data-verdict="${esc(row.verdict)}">
      ${swatch(row.expected, "The file's colour")}${swatch(row.seen, 'What the camera sees')}
      <span class="lck-words">${esc(row.words)}</span></li>`
      )
      .join('')}</ul>
      <p class="lck-why">Each row shows the file's colour, then what the camera sees.</p>`;
  }

  function actions() {
    const run = `<button type="button" class="btn primary" data-lck="run"${data.can_check && !busy ? '' : ' disabled'}>Check now</button>`;
    const swap =
      data.practice && data.can_check
        ? `<button type="button" class="btn" data-lck="swap"${busy ? ' disabled' : ''}>Try a swapped spool</button>`
        : '';
    const why = data.reason ? `<p class="lck-why">${esc(data.reason)}</p>` : '';
    const paused =
      data.last && data.last.paused && data.printing
        ? '<p class="lck-why">The print was paused. Look at the bed, then resume or cancel it.</p>'
        : '';
    const refused =
      data.last && data.last.pause_problem
        ? `<p class="lck-why">${esc(data.last.pause_problem)}</p>`
        : '';

    return `<div class="lck-row">${run}${swap}</div>${why}${paused}${refused}`;
  }

  function options() {
    if (data.practice) {
      return '<p class="lck-why">Practice printer: the picture is drawn by Deja Vu1, not taken by a camera. On your printer the check runs by itself after the first layer.</p>';
    }
    const box = (key, words) =>
      `<label class="lck-opt"><input type="checkbox" data-lck="${key}"${data[key] ? ' checked' : ''}> <span>${words}</span></label>`;
    return `<div class="lck-options">${box('auto', 'Check by itself after the first layer')}${box('pause', 'Pause the print if it looks wrong')}</div>`;
  }

  function setup() {
    if (data.practice) return '';
    const head = `<button type="button" class="btn small" data-lck="setup" aria-expanded="${showSetup}">${data.calibrated ? 'Camera setup' : 'Set up the camera'}</button>`;
    if (!showSetup) return `<div class="lck-setup">${head}</div>`;
    return `<div class="lck-setup">${head}<ol>
        <li>Add the four setup shapes to Files, then slice and print them with any one head.
          <button type="button" class="btn small" data-lck="model">Add the setup shapes</button></li>
        <li>Deja Vu1 keeps a picture by itself once their first layer is down. If it missed it:
          <button type="button" class="btn small" data-lck="shot">Take the picture now</button></li>
        <li>Press the square, the circle, the triangle and the ring in the picture, in that order.</li>
      </ol>${setupPicture()}
      ${data.calibrated ? '<p class="lck-why">The camera is set up. If it was moved or replaced, set it up again.</p><button type="button" class="btn small" data-lck="forget">Forget this setup</button>' : ''}</div>`;
  }

  function history() {
    if (!data.history || !data.history.length) return '';
    const time = at =>
      new Date(at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    return `<h3 class="lck-h">Earlier checks</h3><ul class="lck-history">${data.history
      .map(
        r => `<li data-verdict="${esc(r.verdict)}">
      <span class="lck-file">${esc(time(r.at))} ${esc(r.file)}</span><span>${esc(r.headline)}</span></li>`
      )
      .join('')}</ul>`;
  }

  function html() {
    if (!data) return '<p class="lck-why">Reading the printer…</p>';
    if (!live(data))
      return data.module_disabled
        ? ''
        : '<p class="lck-why">Add a printer, or turn on demo data, to check a first layer.</p>';
    return verdictLine() + judged() + headRows() + actions() + options() + setup() + history();
  }

  function chip() {
    const tile = $('tile-job');
    if (!tile) return;
    let el = $('lck-chip');
    const mine = live(data) && data.printing && data.last && data.last.file === data.file;

    if (!mine) {
      if (el) el.remove();
      return;
    }
    if (!el) {
      el = document.createElement('button');
      el.type = 'button';
      el.id = 'lck-chip';
      el.className = 'lck-chip';
      el.dataset.open = 'layer';
      el.setAttribute('aria-haspopup', 'dialog');
      tile.append(el);
    }

    const verdict = data.last.verdict;

    if (el.dataset.verdict !== verdict) {
      el.dataset.verdict = verdict;
      el.textContent = CHIPS[verdict] || CHIPS.cannot_tell;
    }
  }

  function draw() {
    const host = $('pp-layer-body');
    if (host) paint(host, html());
    chip();
  }

  // Questions are numbered: an answer older than what is on the screen (a slow computer, or a change made meanwhile) is dropped.
  let asked = 0,
    shown = 0;

  async function load() {
    if (!$('pp-layer-body')) return;
    const mine = currentPrinter,
      turn = ++asked;
    let body = null;

    try {
      body = await getJSON(api('/api/layercheck'));
    } catch (_) {
      return;
    }

    if (mine !== currentPrinter || turn < shown) return;
    shown = turn;
    data = body;
    readAt = Date.now();
    draw();
  }

  /* ---------- doing ---------- */
  async function post(verb, body) {
    busy = verb;
    draw();
    const result = await postJSON(api(`/api/layercheck/${verb}`), body || {});

    busy = '';
    if (!result.ok) toast(result.body.error || `HTTP ${result.status}`, 'warn', 8000);
    else if (verb === 'setup-model')
      toast(`Added ${result.body.name} to Files. Slice it and print it.`, 'ok', 8000);
    else {
      shown = ++asked;
      data = result.body;
      if (verb === 'corners') {
        picking = [];
        showSetup = false;
        toast('The camera is set up.', 'ok');
      }
    }

    draw();
  }

  function mark(u, v) {
    if (picking.length >= 4) return;
    picking.push([Math.min(1, Math.max(0, u)), Math.min(1, Math.max(0, v))]);
    draw();
  }

  function onClick(e) {
    const aim = e.target.closest('.lck-aim');
    if (aim && e.detail > 0) {
      // a real press; Enter and Space go to onKey
      const box = aim.getBoundingClientRect();
      mark((e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height);
      return;
    }

    const button = e.target.closest('[data-lck]');
    if (!button || button.disabled || button.type === 'checkbox') return;
    const what = button.dataset.lck;

    if (what === 'run' || what === 'swap') post('run', what === 'swap' ? { fault: 'swap' } : {});
    else if (what === 'model') post('setup-model');
    else if (what === 'shot') post('setup-picture');
    else if (what === 'save') post('corners', { points: picking });
    else if (what === 'forget') post('forget');
    else if (what === 'undo') {
      picking.pop();
      draw();
    } else if (what === 'setup') {
      showSetup = !showSetup;
      picking = [];
      draw();
    } else if (what === 'wide') {
      wide = !wide;
      draw();
    }
  }

  function onKey(e) {
    if (!e.target.closest('.lck-aim')) return;
    const step = e.shiftKey ? 0.05 : 0.005;
    const moves = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step]
    };

    if (moves[e.key])
      cursor = [
        Math.min(1, Math.max(0, cursor[0] + moves[e.key][0])),
        Math.min(1, Math.max(0, cursor[1] + moves[e.key][1]))
      ];
    else if (e.key === 'Enter' || e.key === ' ') mark(cursor[0], cursor[1]);
    else return;

    e.preventDefault();
    draw();
    const again = document.querySelector('#pp-layer-body .lck-aim');
    if (again) again.focus();
  }

  function onState(s) {
    const prev = seen;
    seen = s;
    if (!s) return;
    if (!prev || prev.printer_id !== s.printer_id) {
      data = null;
      picking = [];
      showSetup = false;
      draw();
      load();
      return;
    }

    const layer = x => (x.layer && x.layer.current) || 0;

    if (printing(prev) !== printing(s) || prev.current_file !== s.current_file) load();
    else if (printing(s) && layer(s) !== layer(prev) && layer(s) >= 2 && layer(s) <= 6) load();
  }

  const showing = () => {
    const card = $('pp-layer');
    return !!card && !card.closest('#cp-hold') && card.offsetParent !== null;
  };

  function init() {
    const host = $('pp-layer-body');
    if (!host) return;
    host.addEventListener('click', onClick);
    host.addEventListener('keydown', onKey);

    // Opening the card reads at once rather than at the next poll, so it never sits on "Reading the printer…".
    document.addEventListener('click', e => {
      if (e.target.closest && e.target.closest('[data-open="layer"]')) load();
    });
    host.addEventListener('change', e => {
      const key = e.target.dataset && e.target.dataset.lck;
      if (key === 'auto' || key === 'pause') post('settings', { [key]: e.target.checked });
    });
    window.addEventListener('dv-state', e =>
      drawSafely('The first layer check', () => onState(e.detail))
    );
    window.addEventListener('dv-live-event', e => {
      if (e.detail && e.detail.type === 'layer_check') load();
    });
    setInterval(() => {
      if (document.hidden || busy) return;
      if (showing() || (printing(seen) && Date.now() - readAt > CHIP_MS)) load();
    }, POLL_MS);
    draw();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return {
    load,
    get data() {
      return data;
    }
  };
})();

/* finish-print.js: print only what is missing from a stopped print.
 *
 * One dialog, opened from a sliced file in Files and from a black box recording. It asks how much of the part is good,
 * draws which layers are kept and which are printed again, says what that saves, and saves the rest as a new file
 * (backend/finish_job.py). Nothing is started here: the new file goes through Confirm Print like any other.
 */
'use strict';
window.FinishPrint = (() => {
  let offer = null,
    layer = 2,
    source = '',
    busy = false,
    made = null,
    problem = '';

  const minutes = m =>
    m == null
      ? null
      : m < 60
        ? `${Math.round(m)} min`
        : `${Math.floor(m / 60)} h ${Math.round(m % 60)} min`;

  const metres = m => (m < 10 ? m.toFixed(1) : String(Math.round(m)));
  const mm = v => String(+v.toFixed(2));
  const sum = list => list.reduce((a, b) => a + b, 0);

  function figures() {
    const row = offer.layers[layer - 1],
      all = sum(offer.metres);
    return {
      good: row[0] - row[1],
      top: offer.layers[offer.layers.length - 1][0],
      left: row[2],
      whole: offer.layers[0][2],
      use: Math.max(0, all - sum(row[3])),
      all,
      small: row[4] < offer.small_cm2
    };
  }

  /* The print from the side: each strip is as wide as the plastic of those layers reaches. */
  function shape(f) {
    const rows = offer.layers,
      widest = Math.max(...rows.map(r => Math.sqrt(r[4] || 0))) || 1,
      strips = Math.min(90, rows.length);
    let kept = '',
      fresh = '';

    for (let i = 0; i < strips; i += 1) {
      const from = Math.floor((i * rows.length) / strips),
        to = Math.max(from + 1, Math.floor(((i + 1) * rows.length) / strips));
      const part = rows.slice(from, to),
        w = Math.max(3, (96 * Math.max(...part.map(r => Math.sqrt(r[4] || 0)))) / widest);
      const y0 = 200 - (200 * (rows[from][0] - rows[from][1])) / f.top,
        y1 = 200 - (200 * rows[to - 1][0]) / f.top;
      const box = `<rect x="${(60 - w / 2).toFixed(1)}" y="${y1.toFixed(1)}" width="${w.toFixed(1)}" height="${Math.max(0.6, y0 - y1 + 0.25).toFixed(2)}"/>`;
      if (from + 1 < layer) kept += box;
      else fresh += box;
    }

    const cut = (200 - (200 * f.good) / f.top).toFixed(1);

    return `<svg class="fin-shape" viewBox="0 -6 120 212" role="img" aria-label="The print from the side: the good part below the line, the rest above it">
      <g class="fin-kept">${kept}</g><g class="fin-new">${fresh}</g><path class="fin-cut" d="M2 ${cut}H118"/></svg>`;
  }

  function saves(f) {
    const rows = [];
    if (f.left != null && f.whole) rows.push(['Time', minutes(f.whole), minutes(f.left)]);
    rows.push(
      ['Filament', `${metres(f.all)} m`, `${metres(f.use)} m`],
      ['Layers', offer.layers.length, offer.layers.length - layer + 1]
    );
    return `<table class="fin-table"><thead><tr><td></td><th scope="col">Start again</th><th scope="col">Print the rest</th></tr></thead>
      <tbody>${rows.map(r => `<tr><th scope="row">${r[0]}</th><td>${r[1]}</td><td><b>${r[2]}</b></td></tr>`).join('')}</tbody></table>`;
  }

  function live() {
    const f = figures(),
      low = layer < offer.from;
    paint($('fin-shape'), shape(f));
    paint(
      $('fin-out'),
      `${saves(f)}
      ${low ? `<p class="fin-warn" role="status">This file can be cut from layer ${offer.from} on. Lower than that, its prime tower would end up inside the bed.</p>` : ''}
      ${f.small && !low ? '<p class="fin-warn" role="status">Little plastic touches the bed on this layer. Add a brim by hand or use glue on the plate, and watch the start.</p>' : ''}`
    );
    $('fin-layer-words').textContent = `Layer ${layer} of ${offer.layers.length}`;
    $('fin-make').disabled = busy || low;
    if (document.activeElement !== $('fin-mm')) $('fin-mm').value = mm(f.good);
    if (document.activeElement !== $('fin-range')) $('fin-range').value = layer;
    $('fin-range').setAttribute(
      'aria-valuetext',
      `Good up to ${mm(f.good)} mm. Printing starts at layer ${layer}`
    );
  }

  function draw() {
    const host = $('finish-body');
    if (!host) return;
    if (problem || (offer && offer.reason)) {
      paint(host, `<p class="fin-warn" role="status">${esc(problem || offer.reason)}</p>`);
      return;
    }
    if (!offer) {
      paint(host, '<p class="lck-why" role="status">Reading every layer of the file…</p>');
      return;
    }
    if (made) {
      paint(
        host,
        `<p class="fin-done" role="status">Saved in Files as <b>${esc(made.name)}</b></p>
        <ol class="fin-steps"><li>Print it. It starts flat on the bed and is ${mm(made.height)} mm tall.</li>
          <li>Sand both faces lightly.</li><li>Glue it to the part you kept. Super glue holds PLA. For another plastic, look up which glue it takes.</li></ol>
        <div class="dialog-actions"><button class="btn" type="button" data-fin="close">Later</button>
          <button class="btn primary" type="button" data-fin="print">Print it…</button></div>`
      );
      return;
    }

    const n = offer.layers.length;

    if (!$('fin-range')) {
      paint(
        host,
        `<div class="fin-grid"><div id="fin-shape"></div><div class="fin-side">
        <label class="fin-mm" for="fin-mm"><span>How tall is the good part?</span>
          <span class="fin-field"><input id="fin-mm" type="number" inputmode="decimal" min="0" step="0.1"> mm</span></label>
        <input id="fin-range" class="fin-range" type="range" min="2" max="${n}" step="1" aria-label="The layer to start again from">
        <p class="lck-why">Take the part off the plate and measure from its bottom to the last clean layer. <span id="fin-layer-words"></span> is the first one printed again.</p>
        <div id="fin-out"></div></div></div>
        <div class="dialog-actions"><button class="btn" type="button" data-fin="close">Not now</button>
          <button class="btn primary" type="button" id="fin-make" data-fin="make">Make the file</button></div>`
      );
    }

    live();
  }

  async function open(name, fromEl, options = {}) {
    offer = null;
    made = null;
    problem = '';
    busy = false;
    source = options.printer ? 'printer' : '';
    $('finish-sub').textContent = name;
    painted.delete($('finish-body'));
    draw();
    if (window.Workshop && Workshop.openDialog) Workshop.openDialog($('finish-dialog'), fromEl);
    try {
      const body = await getJSON(
        api(`/api/files/finish?name=${encodeURIComponent(name)}${source ? '&from=printer' : ''}`)
      );
      if (body.error) throw new Error(body.error);
      offer = body;
      layer = Math.min(
        offer.layers.length,
        Math.max(offer.from || 2, options.layer || Math.round(offer.layers.length / 2))
      );
    } catch (err) {
      problem = err.message || 'The file could not be read';
    }

    draw();
  }

  async function make() {
    busy = true;
    live();
    $('fin-make').textContent = 'Writing the file…';
    const r = await postJSON(api('/api/files/finish'), { name: offer.name, layer, from: source });

    busy = false;
    if (!r.ok) {
      $('fin-make').textContent = 'Make the file';
      live();
      toast(r.body.error || `HTTP ${r.status}`, 'warn', 9000);
      return;
    }

    made = r.body;
    draw();
    if (window.Workshop && Workshop.loadFiles) Workshop.loadFiles();
  }

  function init() {
    const dialog = $('finish-dialog');
    if (!dialog) return;
    dialog.addEventListener('input', e => {
      if (!offer || !offer.layers) return;
      const n = offer.layers.length;

      if (e.target.id === 'fin-range') {
        layer = +e.target.value;
        live();
      }
      if (e.target.id === 'fin-mm') {
        const good = parseFloat(e.target.value);
        if (!isFinite(good)) return;
        const at = offer.layers.findIndex(r => r[0] > good + 0.02);
        layer = Math.max(2, at < 0 ? n : at + 1);
        live();
      }
    });

    dialog.addEventListener('click', e => {
      const b = e.target.closest('[data-fin]');
      if (!b) return;
      if (b.dataset.fin === 'make') make();
      else if (b.dataset.fin === 'close') dialog.close();
      else if (b.dataset.fin === 'print') {
        dialog.close();
        Workshop.openConfirm(made.name, b);
      }
    });

    document.addEventListener('click', e => {
      const b = e.target.closest && e.target.closest('[data-finish-file]');
      if (b)
        open(b.dataset.finishFile, b, {
          layer: +b.dataset.finishLayer || 0,
          printer: b.dataset.finishFrom === 'printer'
        });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return { open };
})();

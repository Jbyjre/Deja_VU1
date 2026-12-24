/* safe-controls.js: why a control is locked, and a bed temperature to start from.
 *
 * Two small parts of the Printer screen, both drawn from /api/printer/safety (backend/control_view.py, backend/control_safety.py):
 *   - a line in the Move card that says which controls are locked now and why (a running print, a lost link, a calibration, a printer that has
 *     not said it is homed), and which still work;
 *   - under the bed temperature, a suggestion for the plate and the materials in the heads, taken only from Snapmaker's published table, with a
 *     button that sets the bed when it is pressed. Nothing is sent to the printer until then.
 * The server refuses the same things whatever this page shows: this page only says it first, in words, so nobody has to press to find out.
 */
'use strict';
window.SafeControls = (() => {
  const NAMES = {
    home: 'homing',
    jog: 'moving the head',
    move: 'moving the head',
    extrude: 'extruding',
    tool: 'changing the head',
    feed: 'feeding',
    motors_off: 'turning the motors off',
    bed_mesh: 'probing the bed',
    macro: "the printer's own buttons"
  };
  const MOVES = ['home', 'jog', 'move', 'tool', 'motors_off', 'bed_mesh'];
  const STILL_WORK =
    'Heating, fans, speed, flow, pressure advance and the nozzle height nudge still work.';
  let state = null,
    printerId = null,
    data = null,
    last = '',
    wait = null,
    running = null,
    again = false;

  const live = body =>
    body && !body.error && !body.module_disabled && (body.connected !== false || body.demo);
  const busy = s => s && (s.state === 'printing' || s.state === 'paused');
  const safeUrl = u => (typeof u === 'string' && /^https:\/\//.test(u) ? u : '');
  const range = r => `${formatTemp(r[0])} to ${formatTemp(r[1])}`;
  const unique = list => list.filter((x, i) => list.indexOf(x) === i);

  /* What the page sees of the printer that decides the answer: when it changes the answer is asked for again. */
  function signature(s) {
    if (!s) return '';
    const heads = Object.keys(s.toolheads || {})
      .sort()
      .map(t => {
        const h = s.toolheads[t] || {};
        return `${t}:${h.filament_material || ''}:${h.filament_loaded}`;
      });

    return [
      s.printer_id,
      s.state,
      s.link_lost ? 1 : 0,
      s.homed_axes,
      s.active_toolhead,
      heads.join(',')
    ].join('|');
  }

  /* ---------- the line in the Move card ---------- */
  function lockSentence() {
    const locks = data && data.locks;
    if (!locks) return '';
    const printing = state && busy(state) && !state.link_lost;

    // Away from a print this line sits in the Move card, so it speaks only of what moves the head; extruding says its own reason on its own card.
    const shut = Object.keys(NAMES).filter(
      k => (printing || MOVES.includes(k)) && locks[k] && !locks[k].ok
    );

    if (data.motion)
      return `${data.motion} is still running on this printer. The next move, home, extrusion or head change waits for it.`;
    if (!shut.length) return '';
    const reasons = unique(shut.map(k => locks[k].why));

    if (printing) {
      const names = unique(shut.map(k => NAMES[k]));
      return `Locked while the print runs or is paused: ${names.join(', ')}. They would drive the head through the print or change what it uses. ${STILL_WORK}`;
    }
    if (reasons.length === 1) return reasons[0];

    return shut.map(k => `${NAMES[k]}: ${locks[k].why}`).join('. ');
  }

  function drawLock() {
    const host = $('pp-safe-lock');
    if (!host) return;
    const text = live(data) ? lockSentence() : '';
    if (host.hidden !== !text) host.hidden = !text;
    setText(host, text);
  }

  /* ---------- the bed suggestion ---------- */
  function adviceTitle(a) {
    if (a.state === 'ok') return `Suggested bed: ${formatTemp(a.suggested_c)}`;
    if (a.state === 'conflict') return 'These materials want different beds';
    if (a.state === 'other_plate') return 'No bed suggestion for this plate';
    return 'No bed suggestion';
  }

  function adviceText(a) {
    if (a.state === 'ok') {
      const names = unique(a.heads.filter(h => h.row).map(h => h.row)).join(', ');
      const text = `Snapmaker's range for ${names} on the textured PEI plate is ${range(a.range)}. ${formatTemp(a.suggested_c)} is the middle of it.`;
      const left = a.heads.filter(h => !h.row);
      return left.length
        ? `${text} Snapmaker's table has no row for ${unique(left.map(h => h.material)).join(', ')}, so it is left out.`
        : text;
    }

    if (a.state === 'conflict') {
      return `${a.heads
        .filter(h => h.row)
        .map(h => `${h.head} ${h.row} ${range(h.range)}`)
        .join(', ')}. Pick the one the first layer needs and set it yourself.`;
    }

    return a.why;
  }

  function drawBed() {
    const host = $('pp-safe-bed');
    if (!host) return;
    const a = live(data) && data.bed_advice;
    const show =
      a &&
      !['printing'].includes(a.state) &&
      state &&
      !state.link_lost &&
      !(a.state === 'none' && /Waiting/.test(a.why || ''));
    if (host.hidden !== !show) host.hidden = !show;
    if (!show) {
      paint(host, '');
      return;
    }
    const plates = Object.keys(a.plates || {});
    const source = safeUrl(a.source && a.source.url);
    const limits = data.limits || {};
    const heads = Object.keys(limits.heads || {}).length
      ? Math.max(...Object.values(limits.heads))
      : null;
    const limitWords = limits.from_printer
      ? `This printer's own settings stop the heads at ${formatTemp(heads)} and the bed at ${formatTemp(limits.bed)}.`
      : `Deja Vu1 stops the heads at ${formatTemp(heads)} and the bed at ${formatTemp(limits.bed)}. This printer did not give its own limits.`;
    const glue = (a.glue || [])
      .map(g => {
        const link = safeUrl(g.source && g.source.url);
        return `<li class="psb-glue-item${g.level === 'warn' ? ' is-warn' : ''}">${esc(g.say)}${link ? ` <a href="${esc(link)}" target="_blank" rel="noopener noreferrer">${esc(I18n.t('Source'))}</a>` : ''}</li>`;
      })
      .join('');

    paint(
      host,
      `<div class="psb-text"><p class="psb-title"><b>${esc(adviceTitle(a))}</b></p><p class="psb-why">${esc(adviceText(a))}</p>
      ${glue ? `<ul class="psb-glue" aria-label="${esc(I18n.t('Glue and plate notes'))}">${glue}</ul>` : ''}
      <p class="field-hint keep psb-source">${source ? `Source: <a href="${esc(source)}" target="_blank" rel="noopener noreferrer">${esc(a.source.title)}</a>, read ${esc(a.source.read)}. ` : ''}${esc(limitWords)}</p></div>
      <div class="psb-actions">${a.state === 'ok' ? `<button type="button" class="btn small primary" data-safe-bed="${esc(String(a.suggested_c))}">Set bed to ${esc(formatTemp(a.suggested_c))}</button>` : ''}
        <label class="psb-plate"><span>Plate</span> <select id="pp-safe-plate" aria-label="Build plate">${plates.map(p => `<option value="${esc(p)}"${p === a.plate ? ' selected' : ''}>${esc(a.plates[p])}</option>`).join('')}</select></label></div>`
    );
  }

  /* ---------- reading ---------- */
  async function load() {
    if (running) {
      again = true;
      return running;
    }
    running = (async () => {
      do {
        again = false;
        try {
          const body = await getJSON(api('/api/printer/safety')).catch(() => null);
          data = live(body) ? body : null;
        } finally {
          draw();
        }
      } while (again);
    })();
    try {
      await running;
    } finally {
      running = null;
    }
  }

  function draw() {
    drawSafely('The safe controls notes', () => {
      drawLock();
      drawBed();
    });
  }

  function soon() {
    clearTimeout(wait);
    wait = setTimeout(load, 250);
  }

  function onState(s) {
    state = s;
    if (!s) {
      data = null;
      draw();
      return;
    }

    if (s.printer_id !== printerId) {
      printerId = s.printer_id;
      data = null;
    }
    const now = signature(s);

    if (now !== last) {
      last = now;
      soon();
    } else draw();
  }

  function visible() {
    const host = $('pp-safe-lock');
    return !document.hidden && host && host.offsetParent !== null;
  }

  function init() {
    const bed = $('pp-safe-bed');
    if (!bed) return;
    bed.addEventListener('click', e => {
      const b = e.target.closest('[data-safe-bed]');
      if (!b || b.disabled) return;
      const target = parseFloat(b.dataset.safeBed);

      runCommand(
        b,
        '/api/printer/control/bed-temperature',
        { target },
        {
          sending: 'Setting…',
          done: `Bed target set to ${formatTemp(target)}`,
          failed: 'Bed refused'
        }
      );
    });

    bed.addEventListener('change', async e => {
      if (e.target.id !== 'pp-safe-plate') return;
      const r = await postJSON(api('/api/printer/safety/plate'), { plate: e.target.value });
      if (!r.ok) toast(`The plate was not saved: ${r.body.error || 'refused'}`, 'bad', 6000);
      await load();
      const again = $('pp-safe-plate');
      if (again) again.focus();
    });

    window.addEventListener('dv-state', e =>
      drawSafely('The safe controls notes', () => onState(e.detail))
    );
    window.addEventListener('dv-section', () => {
      if (visible()) load();
    });
    setInterval(() => {
      if (visible()) load();
    }, 15000);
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

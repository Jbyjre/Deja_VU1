/* head-care.js: what each head has done, and when it was last cleaned.
 *
 * The Head care sheet on the Printer screen. Every figure and sentence comes from /api/printer/heads (backend/head_wear.py): the printer's own
 * count of tool changes, retries and errors per head, print hours only from prints whose file names its heads, the two care jobs Snapmaker's
 * maintenance guide describes, and what was recorded and when. Deja Vu1 cannot see a pogo pin, so nothing here is measured wear: a job is
 * "due" by the calendar interval Snapmaker publishes, or by a tool change limit the owner types, and Done is pressed by a person.
 * The twin is handed a list of heads whose care is due (HeadCare.twin) and marks them.
 */
'use strict';
window.HeadCare = (() => {
  const WORDS = {
    ok: 'Up to date',
    due_soon: 'Due soon',
    overdue: 'Overdue',
    unrecorded: 'Not recorded'
  };
  const REFRESH_MS = 5 * 60 * 1000;
  let state = null,
    printerId = null,
    data = null,
    twinModel = null,
    askDay = null,
    timer = null;

  const read = path => getJSON(api(path)).catch(() => null);
  const live = body =>
    body && !body.error && !body.module_disabled && (body.connected !== false || body.demo);
  const safeUrl = u => (typeof u === 'string' && /^https:\/\//.test(u) ? u : '');
  const figure = v => (typeof v === 'number' && isFinite(v) ? v.toLocaleString() : '—');
  const pad = n => String(n).padStart(2, '0');

  const today = () => {
    const d = new Date();
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  };

  const day = iso => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '');
    return m
      ? new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString([], {
          day: 'numeric',
          month: 'short',
          year: 'numeric'
        })
      : '—';
  };

  const stamp = at => {
    const d = new Date(at);
    return isNaN(d)
      ? '—'
      : d.toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' });
  };

  /* ---------- what to say ---------- */
  function counts() {
    const c = { overdue: 0, due_soon: 0, unrecorded: 0, ok: 0 };
    ((data && data.heads) || []).forEach(h =>
      h.tasks.forEach(t => {
        c[t.status] = (c[t.status] || 0) + 1;
      })
    );
    return c;
  }

  function summaryLines() {
    const c = counts(),
      lines = [];
    if (c.overdue)
      lines.push([
        'overdue',
        c.overdue === 1 ? '1 care job is overdue.' : `${c.overdue} care jobs are overdue.`
      ]);

    if (c.due_soon)
      lines.push([
        'due_soon',
        c.due_soon === 1 ? '1 care job is due soon.' : `${c.due_soon} care jobs are due soon.`
      ]);

    if (c.unrecorded)
      lines.push([
        'unrecorded',
        c.unrecorded === 1
          ? '1 care job has no record yet.'
          : `${c.unrecorded} care jobs have no record yet.`
      ]);

    if (!lines.length) lines.push(['ok', 'Every care job is up to date.']);

    return lines;
  }

  const apartLine = d => {
    if (d.other_prints === 1)
      return `1 print (${figure(d.other_hours)} h) is not counted for any head: its file does not say which heads it used.`;
    return `${d.other_prints} prints (${figure(d.other_hours)} h) are not counted for any head: their files do not say which heads they used.`;
  };

  const limitLine = n =>
    n == null
      ? 'No limit is set. Snapmaker publishes no number of tool changes between care jobs, so none is built in.'
      : `Your limit is ${figure(n)} tool changes since a job was recorded. A job shows as due soon at 80 percent of it and overdue at the limit.`;

  /* ---------- drawing ---------- */
  function taskHtml(head, t) {
    const open = askDay && askDay.head === head.head && askDay.task === t.id;
    const who = `${t.name}, ${head.head}`;
    const pct =
      typeof t.percent === 'number' && isFinite(t.percent)
        ? Math.max(0, Math.min(100, t.percent))
        : null;
    const bar =
      pct == null
        ? ''
        : `<div class="hcare-bar" role="img" aria-label="${esc(`${Math.round(t.percent)} percent of the interval used`)}"><i style="width:${pct}%"></i></div>`;
    const form = open
      ? `<div class="hcare-day"><label>Done on <input type="date" id="hcare-day" min="2020-01-01" max="${today()}" value="${today()}"></label>
          <button type="button" class="btn small" data-hcare="save-day" data-head="${esc(head.head)}" data-task="${esc(t.id)}">Save</button>
          <button type="button" class="btn small" data-hcare="cancel-day">Cancel</button></div>`
      : '';

    return `<li class="hcare-task" data-status="${esc(t.status)}">
      <div class="hcare-task-top"><b>${esc(t.name)}</b><span class="hcare-chip" data-status="${esc(t.status)}">${esc(WORDS[t.status] || t.status)}</span></div>
      ${t.status === 'unrecorded' ? '' : `<p class="hcare-reason">${esc(t.reason)}</p>`}${bar}
      <details class="hcare-how"><summary>How to do it</summary><p>${esc(t.how)}</p><p class="field-hint">${esc(`Snapmaker's guide: ${t.published}.`)}</p></details>
      <div class="hcare-buttons"><button type="button" class="btn small" data-hcare="done" data-head="${esc(head.head)}" data-task="${esc(t.id)}" aria-label="${esc(`Done today: ${who}`)}">Done today</button>
        <button type="button" class="btn small" data-hcare="day" data-head="${esc(head.head)}" data-task="${esc(t.id)}" aria-expanded="${open}" aria-label="${esc(`Done on another day: ${who}`)}">Done on another day</button></div>${form}</li>`;
  }

  function headHtml(h) {
    const row = (k, v, hint) =>
      `<div><dt>${k}</dt><dd>${v}${hint ? `<small>${hint}</small>` : ''}</dd></div>`;
    const hrs = h.prints ? `${figure(h.hours)} h` : '—';
    const care = h.care
      ? `<span class="hcare-chip" data-status="${esc(h.care)}">${esc(WORDS[h.care] || h.care)}</span>`
      : '';

    return `<article class="hcare-head" data-head="${esc(h.head)}" data-care="${esc(h.care || '')}" aria-labelledby="hcare-h-${esc(h.head)}">
      <h4 class="hcare-head-h" id="hcare-h-${esc(h.head)}">Head ${esc(h.head.replace(/^T/, ''))} <span class="hcare-code">${esc(h.head)}</span> ${care}</h4>
      <dl class="hcare-figs">${row('Tool changes', figure(h.tool_changes), 'counted by the printer')}${row('Retries', figure(h.retries))}${row('Errors', figure(h.errors))}
        ${row('Print hours', hrs, h.prints === 1 ? '1 print' : h.prints ? `${h.prints} prints` : 'none counted')}</dl>
      ${h.reported ? '' : '<p class="field-hint">The printer did not report counts for this head.</p>'}
      ${h.tasks.length ? `<ul class="hcare-tasks">${h.tasks.map(t => taskHtml(h, t)).join('')}</ul>` : ''}</article>`;
  }

  function logHtml() {
    const rows = data.log || [];
    if (!rows.length) return '';
    return `<details class="hcare-log"><summary>What you recorded (${rows.length})</summary><ul>${rows
      .map(
        r =>
          `<li><b>${esc(r.head)}</b> · ${esc(r.task_name)} · done ${esc(day(r.done_on))}<span class="hcare-meta">recorded ${esc(stamp(r.recorded_at))}${
            r.counters && typeof r.counters.tool_changes === 'number'
              ? `, at ${figure(r.counters.tool_changes)} tool changes`
              : ''
          }</span></li>`
      )
      .join('')}</ul></details>`;
  }

  function said() {
    const s = data.printer_said;
    if (!s) return '';
    return `<div class="hcare-said" role="note"><p><b>The printer asked for this itself</b> on ${esc(stamp(s.at))} (code ${esc(s.code)}).</p>
      ${s.words ? `<p class="hcare-quote">${esc(s.words)}</p>` : ''}
      <p class="field-hint">The message is for the printer as a whole, so it shows above every head. It goes away when you have recorded every care job after it.</p></div>`;
  }

  function sources() {
    const guide = safeUrl(data.guide),
      video = safeUrl(data.video);
    const link = (u, text) =>
      `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
    return `<p class="field-hint">The jobs and how often come from Snapmaker's maintenance guide for the U1's core parts. A pogo pin is a small spring contact on the head's dock.
      ${guide ? link(guide, 'Read the guide') : ''}${guide && video ? ' · ' : ''}${video ? link(video, 'Watch the video') : ''}</p>`;
  }

  function draw() {
    const host = $('pp-heads-body');
    if (!host) return;
    if (!data) {
      host.innerHTML = `<p class="field-hint">${
        state && state.printer_id
          ? 'The printer did not answer, so there are no head counts to show.'
          : 'No printer is connected. Connect one, or turn on demo data, to see its heads.'
      }</p>`;
      pushTwin();
      return;
    }

    if (!data.heads.length) {
      host.innerHTML =
        '<p class="field-hint">The printer reports no heads, so there is nothing to track.</p>';
      pushTwin();
      return;
    }

    const lines = summaryLines();

    host.innerHTML = `${
      data.u1
        ? `<ul class="hcare-sum" role="status" aria-live="polite">${lines.map(([k, text]) => `<li data-status="${esc(k)}">${esc(text)}</li>`).join('')}</ul>`
        : '<p class="field-hint">The care jobs are Snapmaker\'s, written for the U1, so this printer shows only its own counts.</p>'
    }
      ${data.u1 && counts().unrecorded ? '<p class="field-hint">A job with no record has no date to count from. Press Done on the day you last did it (use Done on another day), or today if you do it now.</p>' : ''}
      ${data.u1 ? said() : ''}
      <div class="hcare-heads">${data.heads.map(headHtml).join('')}</div>
      ${data.other_prints ? `<p class="field-hint">${esc(apartLine(data))}</p>` : ''}
      ${
        data.u1
          ? `<form class="hcare-limit" id="hcare-limit-form"><label for="hcare-limit">Your own limit, in tool changes <small>(optional)</small></label>
          <input type="number" id="hcare-limit" min="1" max="1000000" step="1" inputmode="numeric" value="${data.limit == null ? '' : esc(String(data.limit))}">
          <button type="submit" class="btn small">Save the limit</button>
          ${data.limit == null ? '' : '<button type="button" class="btn small" data-hcare="clear-limit">Remove it</button>'}</form>
        <p class="field-hint">${esc(limitLine(data.limit))}</p>`
          : ''
      }
      ${data.u1 ? logHtml() : ''}${sources()}
      ${data.demo ? '<p class="demo-note">Demo counts, made up</p>' : ''}`;
    pushTwin();
  }

  /* ---------- the twin ---------- */
  function marks() {
    const out = {};
    if (!data || !data.u1) return out;
    data.heads.forEach(h => {
      if (h.care === 'due_soon' || h.care === 'overdue') out[h.head] = h.care;
    });
    return out;
  }

  function pushTwin() {
    if (twinModel && typeof twinModel.setHeadCare === 'function') twinModel.setHeadCare(marks());
  }

  /* The Workshop script owns the twin and hands its model over (as it does for the bed mesh), so this card never reaches for it. */
  function twin(model) {
    if (model === twinModel) return;
    twinModel = model || null;
    pushTwin();
  }

  /* ---------- loading ---------- */
  async function load() {
    const body = await read('/api/printer/heads');
    data = live(body) && Array.isArray(body.heads) ? body : null;
    draw();
  }

  function schedule() {
    clearInterval(timer);
    timer = setInterval(() => {
      if (!document.hidden && state && state.printer_id) load();
    }, REFRESH_MS);
  }

  /* ---------- actions ---------- */
  async function record(button, body) {
    const r = await runCommand(button, '/api/printer/heads/done', body, {
      sending: 'Saving…',
      done: 'Care recorded',
      failed: 'Could not record it'
    });
    if (r.ok) {
      askDay = null;
      data = r.result.body;
      draw();
    }

    return r.ok;
  }

  async function act(button) {
    const what = button.dataset.hcare,
      head = button.dataset.head,
      task = button.dataset.task;
    if (what === 'done') {
      await record(button, { head, task });
      return;
    }
    if (what === 'day') {
      askDay = askDay && askDay.head === head && askDay.task === task ? null : { head, task };
      draw();
      if (askDay && $('hcare-day')) $('hcare-day').focus();
      return;
    }

    if (what === 'cancel-day') {
      askDay = null;
      draw();
      return;
    }

    if (what === 'save-day') {
      const on = ($('hcare-day') || {}).value;
      if (!on) {
        toast('Pick the day first', 'warn');
        return;
      }
      await record(button, { head, task, on });
      return;
    }

    if (what === 'clear-limit') {
      const r = await runCommand(
        button,
        '/api/printer/heads/limit',
        { limit: null },
        { sending: 'Removing…', done: 'Limit removed', failed: 'Could not remove the limit' }
      );
      if (r.ok) load();
    }
  }

  async function saveLimit(form) {
    const raw = $('hcare-limit').value.trim();
    if (raw === '') {
      toast('Type a number of tool changes, or press Remove it', 'warn');
      return;
    }
    const limit = Number(raw);
    const r = await runCommand(
      form.querySelector('button[type="submit"]'),
      '/api/printer/heads/limit',
      { limit },
      { sending: 'Saving…', done: 'Limit saved', failed: 'Could not save the limit' }
    );
    if (r.ok) load();
  }

  function onState(s) {
    const prev = state;
    state = s;
    if (!s) return;
    if (!prev || prev.printer_id !== s.printer_id) {
      printerId = s.printer_id;
      data = null;
      askDay = null;
      draw();
      if (s.printer_id) load();
      schedule();
      return;
    }

    const was = prev.state === 'printing' || prev.state === 'paused',
      now = s.state === 'printing' || s.state === 'paused';
    if (was && !now) load(); // a print just ended: the counters moved
  }

  function init() {
    const host = $('pp-heads-body');
    if (!host) return;
    host.addEventListener('click', e => {
      const b = e.target.closest('[data-hcare]');
      if (b && !b.disabled) act(b);
    });
    host.addEventListener('submit', e => {
      if (e.target.id === 'hcare-limit-form') {
        e.preventDefault();
        saveLimit(e.target);
      }
    });

    window.addEventListener('dv-state', e =>
      drawSafely('The head care notes', () => onState(e.detail))
    );
    draw();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return {
    load,
    twin,
    marks,
    get data() {
      return data;
    }
  };
})();

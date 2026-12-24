/* day-plan.js: "Fit it to your day" in Confirm Print (backend/day_plan.py).
 * When the print's stops (filament changes, pauses the file asks for) and its end fall if it starts now, and the earliest
 * start that puts every one of them in the hours you are usually around, with a button that queues the file for that
 * time. Advice only: Start print stays as it was. Called by renderGate after every draw, like ColourRuns. */
const DayPlan = (() => {
  const tz = () => -new Date().getTimezoneOffset(); // minutes east of UTC, as the server wants it

  function clock(at) {
    const d = new Date(at.epoch * 1000);
    const time = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const today = new Date();
    const tomorrow = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1);
    if (d.toDateString() === today.toDateString()) return time;
    if (d.toDateString() === tomorrow.toDateString()) return I18n.t('{time} tomorrow', { time });
    return I18n.t('{time} on {day}', { time, day: d.toLocaleDateString([], { weekday: 'long' }) });
  }

  function what(m) {
    if (m.end) return I18n.t('the end');
    if (m.what === 'a filament change') return I18n.t('a filament change');
    if (m.what === 'a pause the file asks for') return I18n.t('a pause the file asks for');
    if (/^a hand swap: /.test(m.what))
      return I18n.t('a hand swap ({what})', { what: m.what.slice(13) });
    return I18n.t('a pause');
  }

  const hourText = h =>
    new Date(2000, 0, 1, h).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  /* One option as a line of words and a bar: the print from start to end, a dot for each stop, filled when you are around. */
  function optionHtml(o, total, filename) {
    const away = o.moments.filter(m => !m.around);
    const stops = o.moments.filter(m => !m.end);
    let words;

    if (!away.length) {
      words = stops.length
        ? I18n.t('done at {end}, and every stop is while you are around.', { end: clock(o.finish) })
        : I18n.t('done at {end}, while you are around.', { end: clock(o.finish) });
    } else {
      const list = away
        .map(m => I18n.t('{what} at {time}', { what: what(m), time: clock(m.at) }))
        .join(', ');
      words = I18n.t('done at {end}. Outside your hours: {list}.', { end: clock(o.finish), list });
    }

    const dots = o.moments
      .map(m => {
        const share = Math.max(0, Math.min(1, (m.at.epoch - o.start.epoch) / total));
        return `<span class="dp-dot${m.around ? '' : ' away'}${m.end ? ' end' : ''}" style="left:${(share * 100).toFixed(2)}%" title="${esc(what(m) + ', ' + clock(m.at))}"></span>`;
      })
      .join('');
    const title =
      o.kind === 'now' ? I18n.t('Start now') : I18n.t('Start at {time}', { time: clock(o.start) });
    const button =
      o.kind === 'best'
        ? `<button class="btn small" type="button" data-dp-start="${o.start.epoch}" data-dp-file="${esc(filename)}">${esc(I18n.t('Start at {time}', { time: clock(o.start) }))}</button>`
        : '';

    return `<div class="dp-option${o.kind === 'best' ? ' best' : ''}"><p><b>${esc(title)}:</b> ${esc(words)}</p>
      <div class="dp-bar" aria-hidden="true">${dots}</div>${button}</div>`;
  }

  function sectionHtml(plan, filename) {
    if (!plan || !plan.known || !Array.isArray(plan.options)) return '';
    const h = plan.hours;
    const parts = plan.options.map(o => optionHtml(o, plan.total_s, filename));
    const notes = [];

    if (plan.busy_until)
      notes.push(
        I18n.t('The printer is busy until about {time}, so the plan starts then.', {
          time: clock(plan.busy_until)
        })
      );

    if (plan.unknown_stops)
      notes.push(
        I18n.t('The file doesn’t say when {count} of its stops come.', {
          count: plan.unknown_stops
        })
      );

    (plan.short_spools || []).forEach(s =>
      notes.push(
        I18n.t(
          '{head}’s spool may run out partway (it needs {need} g, about {left} g are left). The printer pauses for a new one at a time the file can’t tell.',
          {
            head: s.toolhead,
            need: Math.round(s.grams_needed),
            left: Math.round(s.grams_remaining)
          }
        )
      )
    );
    if (plan.options.length === 1 && plan.options[0].away)
      notes.push(I18n.t('No start in the next day and a half puts more of it in your hours.'));
    if (plan.options.some(o => o.kind !== 'now'))
      notes.push(
        I18n.t(
          'Deja Vu1 starts a planned print, so it has to be running then: on a computer, or on the printer with its phone page on.'
        )
      );

    const opts = n =>
      Array.from(
        { length: 24 },
        (_, i) => `<option value="${i}"${i === n ? ' selected' : ''}>${esc(hourText(i))}</option>`
      ).join('');

    return `<div class="gate-day" role="group" aria-labelledby="dp-h">
      <h3 class="fd-h" id="dp-h">Fit it to your day</h3>
      ${parts.join('')}
      ${notes.map(n => `<p class="field-hint">${esc(n)}</p>`).join('')}
      <p class="field-hint dp-hours">${esc(I18n.t('Your hours: {from} to {to}.', { from: hourText(h.from), to: hourText(h.to) }))}
        <button class="btn small ghost" type="button" data-dp-change>Change</button></p>
      <div class="dp-hours-edit" hidden>
        <label>From <select id="dp-from">${opts(h.from)}</select></label>
        <label>To <select id="dp-to">${opts(h.to)}</select></label>
        <button class="btn small" type="button" data-dp-save>Save my hours</button>
      </div>
    </div>`;
  }

  async function into(body, gate) {
    if (!body || !gate || !gate.filename || gate.error) return;
    const plan = await getJSON(
      api(`/api/day-plan?file=${encodeURIComponent(gate.filename)}&tz=${tz()}`)
    ).catch(() => null);
    if (!body.isConnected || body.querySelector('.gate-day')) return;
    const html = sectionHtml(plan, gate.filename);
    const after = body.querySelector('.gate-grid');
    if (html && after) after.insertAdjacentHTML('afterend', html);
  }

  async function onClick(e) {
    const body = e.currentTarget;
    const start = e.target.closest('[data-dp-start]');

    if (start) {
      const go = document.getElementById('confirm-go');
      const r = await postJSON(api('/api/queue/add'), {
        filename: start.dataset.dpFile,
        start_at: Number(start.dataset.dpStart),
        override: !!(go && go.dataset.override === '1')
      });

      if (!r.ok) {
        toast((r.body && r.body.error) || I18n.t('The file couldn’t be planned'), 'warn');
        return;
      }
      toast(
        I18n.t('Planned. It starts at {time}; the queue shows it.', {
          time: clock({ epoch: Number(start.dataset.dpStart) })
        }),
        'ok'
      );
      if (typeof closeDialog === 'function') closeDialog(document.getElementById('confirm-dialog'));
      if (typeof loadQueue === 'function') loadQueue();

      return;
    }

    if (e.target.closest('[data-dp-change]')) {
      const edit = body.querySelector('.dp-hours-edit');
      if (edit) edit.hidden = !edit.hidden;
      return;
    }

    if (e.target.closest('[data-dp-save]')) {
      const r = await postJSON('/api/day-plan/hours', {
        from: Number(document.getElementById('dp-from').value),
        to: Number(document.getElementById('dp-to').value)
      });
      if (!r.ok) {
        toast((r.body && r.body.error) || I18n.t('Your hours weren’t saved'), 'warn');
        return;
      }
      const old = body.querySelector('.gate-day');
      if (old) old.remove();
      into(body, { filename: (typeof wsState !== 'undefined' && wsState.confirmFile) || '' });
    }
  }

  function wire() {
    const body = document.getElementById('confirm-body');
    if (body) body.addEventListener('click', onClick);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  return { into, sectionHtml };
})();

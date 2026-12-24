/* head-swap.js: which head prints which colour, in Confirm Print.
 *
 * A sliced file names its colours T0, T1 and so on, and the printer sends each one to a head through its head map. When a spool sits on a
 * different head than the file was sliced for, a person can send a colour to another head here, for this one print, without slicing again.
 *   - each colour row gets a "Prints on" list that names what every head holds;
 *   - a refusal that a swap would clear comes with a button for it (the server works that out: backend/print_gate.py);
 *   - the change is sent to the printer at once (it only takes it while idle) and read back, then Confirm Print checks the file again
 *     against the heads that will really print;
 *   - the printer clears the map by itself when a print ends. If the dialog is closed without starting, the map the printer held when the
 *     dialog opened is put back, so a head change never lingers for a print started from somewhere else.
 * The server refuses the same things whatever this page shows (backend/head_map.py).
 */
'use strict';
window.HeadSwap = (() => {
  const ROUTE = '/api/printer/control/head-map';
  const HEAD = /^T[0-3]$/;
  let file = null,
    first = null,
    changed = false,
    bound = false;

  const busy = s => s && (s.state === 'printing' || s.state === 'paused');
  const plain = table => table.every((head, i) => head === i);

  function option(head, held, chosen) {
    const what =
      held.loaded === false
        ? 'nothing loaded'
        : held.loaded == null && !held.name && !held.material
          ? 'not reported'
          : [held.name, held.material].filter(Boolean).join(' · ') || 'filament loaded';
    return `<option value="${esc(head)}"${chosen ? ' selected' : ''}>${esc(head)} · ${esc(what)}</option>`;
  }

  /* Adds the head lists and the map line to a freshly drawn Confirm Print. Called by renderGate after every draw. */
  function into(body, gate) {
    const map = gate && gate.head_map;
    if (!body || !map) return;
    if (gate.filename !== file) {
      file = gate.filename;
      changed = false;
      first = null;
    }

    if (!first) first = map.table.slice();
    bind();
    for (const row of body.querySelectorAll('.gate-fil[data-th]')) {
      const colour = row.dataset.th;
      if (!HEAD.test(colour)) continue;
      const at = Number(colour.slice(1)),
        now = `T${map.table[at]}`;

      if (map.can_change) {
        const choices = map.heads.map(h => option(h.head, h, h.head === now)).join('');
        row.insertAdjacentHTML(
          'beforeend',
          `<label class="gf-head"><span>Prints on</span>
          <select data-head-for="${esc(colour)}" aria-label="${esc(`Print ${colour}'s colour on`)}">${choices}</select></label>`
        );
      } else if (now !== colour) {
        row.insertAdjacentHTML(
          'beforeend',
          `<span class="gf-head-note">Prints on ${esc(now)}, as the printer's head map says</span>`
        );
      }
    }

    const heading = body.querySelector('#gate-fil-h');

    if (heading && !plain(map.table)) {
      heading.insertAdjacentHTML(
        'afterend',
        `<div class="gate-heads" role="status"><p>${esc(map.words)}. This lasts for one print: the printer clears it when the print ends.</p>
        ${map.can_change ? '<button class="btn small" type="button" data-head-reset="1">Put back</button>' : ''}</div>`
      );
    }
  }

  async function redraw() {
    const dialog = $('confirm-dialog');
    if (!file || !dialog || !dialog.open) return;
    const gate = await getJSON(api(`/api/print/confirm?file=${encodeURIComponent(file)}`)).catch(
      () => null
    );
    if (!gate || gate.filename !== file || !dialog.open) return;
    WorkshopCamera.renderGate(gate);
    if (window.Recall) Recall.intoConfirm($('confirm-body'), file);
  }

  async function send(payload, done) {
    const r = await runCommand(null, ROUTE, payload, { failed: 'Head change refused' });
    if (r.ok) {
      changed = true;
      if (done) toast(done(r.result.body), 'info');
    }
    await redraw();
    return r.ok;
  }

  /* The button a refusal offers: send this colour to that head. */
  async function swap(colour, head) {
    return HEAD.test(colour) && HEAD.test(head)
      ? send({ colour, head }, body => `${body.words}.`)
      : false;
  }

  function bind() {
    if (bound) return;
    bound = true;
    const body = $('confirm-body');

    body.addEventListener('change', e => {
      const select = e.target.closest('select[data-head-for]');
      if (!select) return;
      select.disabled = true;
      send({ colour: select.dataset.headFor, head: select.value }, body => `${body.words}.`);
    });

    body.addEventListener('click', e => {
      if (!e.target.closest('[data-head-reset]')) return;
      send({ reset: true }, () => 'Every colour prints on its own head.');
    });
    $('confirm-dialog').addEventListener('close', () => {
      if (!$('confirm-dialog').open) putBack();
    }); // a late event must not undo a reopened dialog
  }

  /* The dialog closed. A print that started holds the map for itself (the printer is busy, and clears it when it ends); otherwise give back
   * what the printer held when the dialog opened, so a change made here for a print that never started does not linger. */
  async function putBack() {
    const was = first,
      touched = changed;
    first = null;
    changed = false;
    file = null;
    if (!touched || !was || busy(typeof lastPrinterState === 'undefined' ? null : lastPrinterState))
      return;
    const r = await postJSON(api(ROUTE), { table: was });

    if (r.ok) {
      if (r.body.changed) toast('Heads put back as they were.', 'info');
    } else if (!/busy with a print/.test((r.body && r.body.error) || '')) {
      toast(
        `Could not put the heads back: ${(r.body && r.body.error) || 'no answer'}`,
        'bad',
        7000
      );
    }

    if (window.Workshop) Workshop.refreshPrinter();
  }

  return { into, swap, putBack };
})();

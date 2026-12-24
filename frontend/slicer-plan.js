/* slicer-plan.js: carries out a plan the assistant proposed for the Slicer, one step at a time, and tells the assistant what is on the plate.
 *
 * The assistant never reaches into the Slicer: the plate lives in this browser. It sends a plan (backend/assistant_create.py, `slicer_plan`: add a
 * model, clear, arrange, orient, change settings, slice, send) that the chat shows as a card with a button. Pressing the button runs the steps here,
 * through the Slicer's own functions, the same ones its buttons call, so every check the Slicer makes still applies. A step that fails stops the
 * plan and says why in words; nothing after it runs. The last step can only open Confirm Print or add the file to the queue: a print starts only
 * with the owner's own tap in Confirm Print.
 *
 *   SlicerPlan.run(steps, { step(i, state, said), stopped() })   resolves { ok, said, failedAt }
 *   SlicerPlan.context()                                          one short paragraph about the plate while the Slicer is on screen
 */
'use strict';
(() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const MAX_WAIT_MS = 45 * 60 * 1000; // the engine has its own time limit; this only stops a plan waiting for ever

  const hoursWords = h => {
    if (typeof h !== 'number' || !isFinite(h)) return '';
    const minutes = Math.round(h * 60);
    return minutes < 60
      ? `${minutes} min`
      : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')} min`;
  };

  const fresh = () => window.SL && SL.state && SL.state.model;

  async function waitFor(test, ms) {
    const until = Date.now() + ms;
    while (Date.now() < until) {
      if (test()) return true;
      await sleep(100);
    }
    return false;
  }

  /* The Slicer is shown and built before the first step, exactly as Slicer.open does it. */
  async function show() {
    if (!window.Slicer) throw new Error('The Slicer is not available on this page.');
    if (typeof showTab === 'function') showTab('slicer');
    if (window.Sections) Sections.choose('slicer', 'prepare');
    Slicer.ensure();
    if (!(await waitFor(() => fresh() && SL.state.view, 8000)))
      throw new Error('The Slicer did not start.');
  }

  const objects = () => SL.state.model.onPlate();

  const STEPS = {
    async clear() {
      const had = objects().length;
      SL.state.model.clear();
      return had
        ? `Removed ${had} object${had === 1 ? '' : 's'} from the plate. Ctrl Z in the Slicer brings them back.`
        : 'The plate was already empty.';
    },

    async add(step) {
      const m = SL.state.model;
      for (let i = 0; i < step.copies; i++) {
        const before = m.onPlate().length;
        await SL.openFromLibrary(step.file);
        if (m.onPlate().length <= before)
          throw new Error(
            `${step.file} did not go on the plate. The plate may be full, or the file could not be read (the Slicer shows its message).`
          );
      }

      return `${step.file} is on the plate${step.copies > 1 ? ` ${step.copies} times` : ''}.`;
    },

    async arrange() {
      if (!objects().length) throw new Error('The plate is empty, so there is nothing to arrange.');
      await SL.arrange();
      const m = SL.state.model,
        outside = objects().filter(o => !o.hidden && m.isOutside(o)).length;
      if (outside)
        throw new Error(
          `${outside} object${outside === 1 ? '' : 's'} would not fit on the plate. Remove one or scale it down, then run the plan again.`
        );
      return `${objects().length} object${objects().length === 1 ? '' : 's'} arranged.`;
    },

    async orient() {
      if (!objects().length) throw new Error('The plate is empty, so there is nothing to turn.');
      await SL.orient(true);
      return 'Turned to need the least support.';
    },

    async set(step) {
      const state = SL.state;
      for (const row of step.changes) {
        if (!/^[a-z0-9_]{2,60}$/.test(row.key) || row.key.startsWith('__'))
          throw new Error(`${row.key} is not a setting name.`);
        if (!['number', 'boolean', 'string'].includes(typeof row.value))
          throw new Error(`${row.key} has a value the Slicer cannot take.`);
        state.overrides[row.key] = row.value;
      }

      SL.settings.save();
      SL.settings.render();
      SL.settings.scheduleProfile();
      if (SL.prepare) SL.prepare.afterChange('settings', []);
      if (SL.sheet && SL.sheet.refresh) SL.sheet.refresh();

      return `${step.changes.length} setting${step.changes.length === 1 ? '' : 's'} changed for this plate. Reset them from the settings sheet.`;
    },

    async slice(step, hooks) {
      const m = SL.state.model,
        sl = SL.state.slice;
      if (!m.onPlate().filter(o => !o.hidden).length)
        throw new Error('The plate is empty, so there is nothing to slice.');
      if (!m.canSlice()) {
        const why =
          (m.problems({ overhangs: false }).find(p => p.level === 'error') || {}).text ||
          'A model is outside the printable area.';
        throw new Error(`${why} Fix that, then run the plan again.`);
      }

      if (!SL.engineReady()) {
        SL.settings.openEngine();
        throw new Error(
          'The slicing engine is not installed yet. Its card is open in the Slicer: install it, then run the plan again.'
        );
      }

      await SL.preview.slicePlate();

      // A slice that started leaves 'saving' or 'slicing' (or already 'failed'); anything else means the Slicer turned it down and said why on screen.
      if (!['saving', 'slicing', 'failed'].includes(sl.state))
        throw new Error('The Slicer did not start the slice. It says why on the plate.');
      const until = Date.now() + MAX_WAIT_MS;

      while (sl.state === 'saving' || sl.state === 'slicing') {
        if (hooks.stopped()) {
          // The engine's job number arrives with the reply to the start request, a moment after the Slicer says it is slicing.
          await waitFor(() => sl.job || sl.state === 'failed', 5000);
          if (sl.job) {
            const res = await postJSON(`/api/slicer/jobs/${sl.job.id}/cancel`, {}); // the same address the Slicer's own Cancel uses
            if (!res.ok)
              throw new Error(
                `The slice could not be stopped: ${res.body.error || 'the server refused'}. It is still running: use Cancel in the Slicer.`
              );
            if (!(await waitFor(() => sl.state !== 'saving' && sl.state !== 'slicing', 8000)))
              throw new Error('The engine was asked to stop and has not yet. Watch the Slicer.');
          }

          throw new Error('Stopped. The slice was cancelled.');
        }

        if (Date.now() > until)
          throw new Error('The slice is still running. Follow it in the Slicer.');
        await sleep(500);
      }

      if (sl.state === 'failed')
        throw new Error(
          `The slice did not finish: ${String(sl.error || 'no reason given').slice(0, 220)}`
        );
      if (sl.state !== 'done' || !sl.result) throw new Error('The slice ended without a result.');
      const r = sl.result;

      return `Sliced: ${hoursWords(r.hours) || 'time unknown'}${r.grams ? `, ${Math.round(r.grams * 10) / 10} g of filament` : ''}${r.layers ? `, ${r.layers} layers` : ''}.`;
    },

    async send(step) {
      const sl = SL.state.slice,
        r = sl.result;
      if (sl.state !== 'done' || !r || sl.stale)
        throw new Error('There is no fresh slice to send: the plate changed or was not sliced.');
      if (step.to === 'queue') {
        const res = await postJSON(api('/api/queue/add'), { filename: r.name });
        if (!res.ok)
          throw new Error(res.body.error || `${r.name} could not be added to the queue.`);
        return `${r.name} is in the print queue.`;
      }

      if (!window.Workshop || !Workshop.openConfirm)
        throw new Error(
          `Open ${r.name} in Files to print it: Confirm Print is not available here.`
        );
      const asked = Workshop.openConfirm(r.name);
      if (asked && asked.catch) asked.catch(() => {});
      await sleep(80);
      const dialog = document.getElementById('confirm-dialog');

      if (dialog && !dialog.open)
        throw new Error(
          `Confirm Print did not open, because no printer is connected. The G-code is saved in Files as ${r.name}.`
        );

      return `Confirm Print is open for ${r.name}. Only your tap there starts the print.`;
    }
  };

  async function run(steps, hooks) {
    const out = { ok: false, said: '', failedAt: -1 };
    hooks = hooks || {};
    const mark = hooks.step || (() => {});
    const stopped = hooks.stopped || (() => false);

    try {
      await show();
    } catch (e) {
      out.said = e.message;
      out.failedAt = 0;
      mark(0, 'failed', e.message);
      return out;
    }

    for (let i = 0; i < steps.length; i++) {
      if (stopped()) {
        out.said = 'Stopped before this step.';
        out.failedAt = i;
        mark(i, 'wait', out.said);
        return out;
      }

      const step = steps[i];

      if (!STEPS[step.do]) {
        out.said = `The Slicer has no step called ${step.do}.`;
        out.failedAt = i;
        mark(i, 'failed', out.said);
        return out;
      }

      mark(i, 'doing', '');
      try {
        out.said = (await STEPS[step.do](step, { stopped })) || '';
        mark(i, 'done', out.said);
      } catch (e) {
        out.said = (e && e.message) || 'That step did not work.';
        out.failedAt = i;
        mark(i, 'failed', out.said);
        return out;
      }
    }

    out.ok = true;

    return out;
  }

  /* While the Slicer is on screen, what the assistant is told about the plate, so "make them 0.12 layers" or "why can't I slice" is about this plate. */
  function context() {
    const panel = document.getElementById('tab-slicer');
    if (!panel || panel.hidden || !fresh()) return '';
    const state = SL.state,
      m = state.model,
      shown = m.onPlate().filter(o => !o.hidden);
    const names = shown.slice(0, 8).map(o => o.name || o.sourceName || 'object');
    const parts = [
      shown.length
        ? `The Slicer is open. Its plate holds ${shown.length} object${shown.length === 1 ? '' : 's'}: ${names.join(', ')}${shown.length > 8 ? ` and ${shown.length - 8} more` : ''}.`
        : 'The Slicer is open and its plate is empty.'
    ];

    if (shown.length && !m.canSlice()) {
      const why = (m.problems({ overhangs: false }).find(p => p.level === 'error') || {}).text;
      if (why) parts.push(`It cannot be sliced yet: ${why}`);
    }
    const changed = Object.keys(state.overrides || {})
      .slice(0, 12)
      .map(k => `${k} ${state.overrides[k]}`);
    if (changed.length) parts.push(`Settings changed from the preset: ${changed.join(', ')}.`);
    const sl = state.slice;

    if (sl && sl.state === 'done' && sl.result)
      parts.push(
        `The last slice: ${hoursWords(sl.result.hours) || 'time unknown'}${sl.result.grams ? `, ${Math.round(sl.result.grams)} g` : ''}${sl.stale ? ' (the plate changed since)' : ''}.`
      );
    else if (sl && sl.state === 'failed') parts.push('The last slice failed.');
    else if (sl && (sl.state === 'slicing' || sl.state === 'saving'))
      parts.push('A slice is running.');

    return parts.join(' ').slice(0, 1200);
  }

  window.SlicerPlan = { run, context };
})();

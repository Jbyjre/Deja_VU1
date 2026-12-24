/* colour-runs.js: the colours a file prints, by height, in Confirm Print (the reading half).
 *
 * A file whose colours change with height, or that asks the printer to pause, says so under the filament list: the colours in order with the
 * layer and height where each ends, and any pause the file contains. It is read from the file itself (GET /api/print/colours, backend/colour_runs.py)
 * after Confirm Print has drawn, so the dialog never waits for it. The twin's layer slider marks the same changes (twin-layers.js).
 * Changing a file's colours by height is not here: that waits for the slicing engine.
 */
'use strict';
window.ColourRuns = (() => {
  const kept = new Map(); // file -> { at, answer }, for a short while: a redraw of the same dialog asks nothing again
  const FRESH_MS = 20000;

  async function fetchFor(file) {
    const hit = kept.get(file);
    if (hit && Date.now() - hit.at < FRESH_MS) return hit.answer;
    const answer = await getJSON(api(`/api/print/colours?file=${encodeURIComponent(file)}`)).catch(
      () => null
    );
    kept.set(file, { at: Date.now(), answer });
    if (kept.size > 8) kept.delete(kept.keys().next().value);
    return answer;
  }

  /* Adds the sentences under the filament heading of a freshly drawn Confirm Print. Called by renderGate after every draw. */
  async function into(body, gate) {
    if (!body || !gate || !gate.filename) return;
    const answer = await fetchFor(gate.filename);
    const heading = body.querySelector('#gate-fil-h');

    if (
      !answer ||
      !Array.isArray(answer.words) ||
      !answer.words.length ||
      !heading ||
      !body.isConnected
    )
      return;

    if (body.querySelector('.gate-colours')) return;
    const bands = answer.colour && answer.colour.kind === 'by_height' ? answer.colour.bands : [];
    const swatches = bands
      .slice(0, 12)
      .map(
        b =>
          `<span class="gc-band" title="${esc(`${b.tools.join(' and ')}, layers ${b.from} to ${b.to}`)}">${esc(b.tools.join('+'))}</span>`
      )
      .join('');

    heading.insertAdjacentHTML(
      'afterend',
      `<div class="gate-colours" role="note">${answer.words.map(w => `<p>${esc(w)}</p>`).join('')}${swatches ? `<div class="gc-bands" aria-hidden="true">${swatches}</div>` : ''}</div>`
    );
  }

  return { into };
})();

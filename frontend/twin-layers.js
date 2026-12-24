/* twin-layers.js: the layer slider on the 3D twin. While a print runs the twin follows the printer; the slider lets the
 * person look at the print as it stood after any layer, then hands the view back ("Back to live"). The first half is pure (what
 * the slider reads and says) and runs in Node in tests/test_twin_layers.py; the second half is the control (#twin-layers, built
 * in index.html beside the twin's one quiet line). It never changes the printer, it only changes what the picture shows.
 */
'use strict';
const TwinLayers = (() => {
  /* ---- pure ---- */

  /* What the slider shows. info: { count, live (layers laid so far), view (the layer being looked at, or null) } from Twin3D.layerInfo();
   * height(n): the top of layer n in millimetres. Null when there is nothing to slide through. */
  /* The colour a layer is printed in, for the slider's words: bands = the file's colours by layer (backend/colour_runs.py). Only a file whose
   * colours change by height says anything; a one-colour file, a file that mixes colours within layers and a layer outside every band say
   * nothing. */
  function colourAt(bands, layer) {
    if (
      !bands ||
      bands.kind !== 'by_height' ||
      !Array.isArray(bands.bands) ||
      bands.bands.length < 2
    )
      return '';

    const band = bands.bands.find(b => layer >= b.from && layer <= b.to);
    if (!band) return '';
    return band.from === layer && layer > 1
      ? `The colour changes here, to ${band.tools.join(' and ')}.`
      : `Printing with ${band.tools.join(' and ')}.`;
  }

  /* Where the slider's marks go: the first layer of every band after the first, as a share of the slider (0 to 1). */
  function marks(bands, count) {
    if (!bands || bands.kind !== 'by_height' || !Array.isArray(bands.bands) || !(count >= 2))
      return [];
    return bands.bands
      .slice(1)
      .filter(b => b.from > 1 && b.from <= count)
      .map(b => (b.from - 1) / (count - 1));
  }

  function read(info, height, bands) {
    if (!info || !(info.count >= 2)) return null;
    const count = Math.floor(info.count);
    const live = Math.max(0, Math.min(count, Math.floor(info.live || 0)));
    const viewing = info.view !== null && info.view !== undefined;
    const view = viewing ? Math.max(1, Math.min(count, Math.floor(info.view))) : null;
    const at = viewing ? view : Math.max(1, live);
    const z = typeof height === 'function' ? height(at) : null;
    const mm = typeof z === 'number' && isFinite(z) ? `${z.toFixed(2)} mm` : '';
    let text;

    if (viewing && live < count && view !== live) {
      text =
        live > 0
          ? `Layer ${view} of ${count}${mm ? `, ${mm}` : ''}. The printer is at layer ${live}.`
          : `Layer ${view} of ${count}${mm ? `, ${mm}` : ''}. The printer has not started it yet.`;
    } else if (viewing) {
      text = `Layer ${view} of ${count}${mm ? `, ${mm}` : ''}.`;
    } else if (live < 1) {
      text = `No layer is down yet. The print has ${count}.`;
    } else {
      text = `Layer ${live} of ${count}${mm ? `, ${mm}` : ''}.`;
    }

    const colour = colourAt(bands, at);
    if (colour) text += ` ${colour}`;

    return { max: count, value: at, viewing, live, text };
  }

  /* The layer a slider position stands for: null (follow the printer) at or past the layer being laid, else the layer itself. */
  function viewFor(position, info) {
    const n = Math.floor(+position);
    if (!isFinite(n) || !info) return null;
    if (info.live > 0 && n >= info.live) return null;
    return Math.max(1, Math.min(info.count, n));
  }

  /* ---- the control ---- */
  let bar = null;
  let range = null;
  let say = null;
  let back = null;
  let model = null;
  let ticks = null;
  let ticked = '';

  function build() {
    if (bar) return true;
    bar = document.getElementById('twin-layers');
    if (!bar) return false;
    range = document.getElementById('tl-range');
    say = document.getElementById('tl-say');
    back = document.getElementById('tl-live');

    // The marks sit over the slider's track: a wrapper, so the range keeps its own id, size and keys.
    const track = document.createElement('span');

    track.className = 'tl-track';
    range.parentNode.insertBefore(track, range);
    track.appendChild(range);
    ticks = document.createElement('span');
    ticks.className = 'tl-marks';
    ticks.setAttribute('aria-hidden', 'true');
    track.appendChild(ticks);
    range.addEventListener('input', () => {
      if (!model || !model.layerInfo) return;
      model.setLayerView(viewFor(range.value, model.layerInfo()));
      paint();
    });
    back.addEventListener('click', () => {
      if (model) model.setLayerView(null);
      paint();
      range.focus({ preventScroll: true });
    });

    // A drag or the wheel on the strip must not turn the twin behind it. Key presses are never stopped: the page's shortcuts, Halt's H H among
    // them, have to work with the slider focused.
    ['pointerdown', 'wheel'].forEach(type => bar.addEventListener(type, e => e.stopPropagation()));

    return true;
  }

  function paint() {
    if (!bar) return;
    const info = model && model.layerInfo ? model.layerInfo() : null;
    const bands = model && model.layerColours ? model.layerColours() : null;
    const v = read(info, n => (model.layerHeight ? model.layerHeight(n) : null), bands);

    bar.hidden = !v;
    if (!v) return;
    range.max = String(v.max);
    range.min = '1';
    if (document.activeElement !== range || !v.viewing) range.value = String(v.value);
    range.setAttribute('aria-valuetext', v.text);
    if (say.textContent !== v.text) say.textContent = v.text;
    const at = marks(bands, v.max),
      key = at.join(',');

    if (key !== ticked) {
      ticked = key;
      ticks.textContent = '';
      for (const share of at) {
        const tick = document.createElement('i');
        tick.style.left = `calc(8px + (100% - 16px) * ${share.toFixed(4)})`;
        ticks.appendChild(tick);
      }
    }

    back.hidden = !v.viewing;
    bar.classList.toggle('is-viewing', v.viewing);
  }

  /* Called with the twin whenever the printer's state arrives (and with null when there is none). */
  function update(twinModel) {
    model = twinModel || null;
    if (!build()) return;
    paint();
  }

  return { read, viewFor, update, marks, colourAt };
})();
if (typeof window !== 'undefined') window.TwinLayers = TwinLayers;

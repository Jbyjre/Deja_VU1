/* The Slicer by itself on the product page (?demo&only=slicer, welcome-parts.js puts it in a frame). Everything in the Slicer works as in the online demo. A press that
 * would open another screen stays here and says where that screen is, because this window has no way back from it. Loaded by app-demo.js only then. */
(() => {
  'use strict';

  const whole = to => ({
    action: { label: 'Open the demo', run: () => window.open(`./?demo#/${to}`, '_top') }
  });

  let last = 0;

  window.addEventListener('dv-tab', e => {
    if (e.detail.tab === 'slicer') return;
    const to = e.detail.tab === 'control' ? 'printer' : 'files';

    setTimeout(() => {
      location.hash = '#/slice';
      showTab('slicer');
    }, 0);
    if (Date.now() - last < 1500) return;
    last = Date.now();
    toast(
      to === 'printer'
        ? 'Sent to the practice printer. You can watch it print in the whole demo.'
        : 'Only the Slicer is open here. The rest is in the whole demo.',
      'info',
      9000,
      whole(to)
    );
  });

  /* The page's four buttons under the window. Each does what its words say, where it can be seen: the bigger model stays on the plate, the copy is
   * arranged beside the first one, and Paint puts two other heads' colours on it (the paint tool opens, so it can go on by hand). */
  function paint(m, o) {
    const PC = window.SlicerPaint,
      world = PC.placed(o.mesh.positions, o.transform),
      n = world.length / 9;
    let low = 1e9,
      high = -1e9;

    for (let i = 2; i < world.length; i += 3) {
      low = Math.min(low, world[i]);
      high = Math.max(high, world[i]);
    }
    m.checkpoint();
    const arr = new Uint8Array(n);

    for (let t = 0; t < n; t++) {
      const z =
        ((world[t * 9 + 2] + world[t * 9 + 5] + world[t * 9 + 8]) / 3 - low) / (high - low || 1);
      arr[t] = z > 0.82 ? 2 : z > 0.36 ? 3 : 0; // 0 keeps the model's own head, 2 is the second head, 3 the third
    }

    o.paint = arr;
    o.paintRev = (o.paintRev || 0) + 1;
    o.edited = true;
    o.srcKey = null;
    o.item = null;
    m.selected = new Set([o.id]);
    m.changed('paint', [o.id]);
  }

  window.DVDemoOnlyPress = what => {
    const SL = window.SL,
      m = SL && SL.state && SL.state.model;
    if (!m || !m.objects.length) return;
    const o = m.objects.find(x => m.selected.has(x.id)) || m.objects[0];
    if (what === 'slice') return SL.preview.slicePlate();
    if (window.Sections) window.Sections.choose('slicer', 'prepare');
    if (what === 'bigger') {
      m.scaleBy(o.id, 1.3);
      m.drop(o.id, { checkpoint: false });
    }
    if (what === 'copy') {
      m.duplicate([o.id], 1);
      m.arrange();
      SL.state.view.fitAll();
    } // the app leaves the camera alone; here both must be seen

    if (what === 'paint') {
      paint(m, o);
      const tool = document.querySelector('#sl-t-paint');
      if (tool && tool.getAttribute('aria-pressed') !== 'true') tool.click();
    }
  };

  if (document.body.dataset.tab !== 'slicer') {
    location.hash = '#/slice';
    showTab('slicer');
  }
  parent.postMessage({ dejavu1: 'slicer-ready' }, location.origin);
})();

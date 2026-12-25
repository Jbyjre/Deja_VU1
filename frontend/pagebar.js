// The first row of every screen: its name (the sidebar's words and icon, with
// the printer's name on Printer), its parts as tabs (#pb-parts), and its own
// buttons (#pb-actions) next to the search. Sections (app-shell.js) decides which
// cards show; the row asks it through Rail.goDest.
//
// A button here presses the screen's own button and follows its text, its
// disabled state and whether it shows, so Cancel still asks twice. Halt is on
// the Printer screen (cockpit.js, strip.js).
(() => {
  const $ = id => document.getElementById(id);
  let fleet = [];
  let paintedFor = '';
  let partsFor = '';

  const tabName = () => {
    const tab = document.body.dataset.tab || 'overview';
    return (typeof TAB_NAMES !== 'undefined' && TAB_NAMES[tab]) || tab;
  };

  /* The sidebar's place for the open screen and part: { id, place, label }. */
  function here() {
    if (!window.Rail) return { id: '', place: '', label: tabName() };
    const id = Rail.current();
    const place = Rail.place();
    return { id, place, label: Rail.placeLabel(place) };
  }

  function printerName() {
    const id = typeof currentPrinter !== 'undefined' && currentPrinter;
    const p = fleet.find(f => f.id === id) || fleet[0];
    if (p && p.name) return p.name;
    return id && window.Workshop && Workshop.printerName ? Workshop.printerName(id) || '' : '';
  }

  // the place's own buttons
  function openAddPrinter() {
    const form = $('add-printer-form'),
      find = $('fleet-find');
    if (form) form.open = true;
    if (!find) return;
    // opens the part and any fold it sits in (app.js Sections)
    find.scrollIntoView({ block: 'center' });
    find.focus({ preventScroll: true });
  }

  // Keyed by the part's address. `mirror` copies one of the screen's controls
  // and presses it.
  const ACTIONS = {
    printer: [
      { key: 'pause', mirror: 'ctrl-pause-resume', cls: 'primary' },
      { key: 'cancel', mirror: 'ctrl-cancel', cls: 'danger' }
    ],
    printers: [{ key: 'add-printer', label: 'Add printer', cls: 'primary', run: openAddPrinter }],
    // The card's own button: its words follow the checker ("Set up the colour
    // checker", then what each head sees).
    filament: [
      {
        key: 'colour-bench',
        label: 'Bench test',
        title: 'Measure your spools one by one and get a results report',
        run: () => location.assign('bench.html')
      },
      { key: 'colour-setup', mirror: 'colour-setup-open', cls: 'primary' }
    ],
    files: [
      {
        key: 'convert',
        label: 'Bambu to U1 profiles',
        title: 'Turn a Bambu Studio or other slicer project into Snapmaker U1 profiles',
        run: () => {
          const f = $('cv-file');
          if (f) f.click();
        }
      },
      {
        key: 'photo',
        label: 'Photo to print',
        title: 'Turn a photo into a colour print with the filaments you have loaded',
        run: () => showTab('studio')
      },
      {
        key: 'add-files',
        label: 'Add files',
        cls: 'primary',
        run: () => {
          const f = $('file-upload');
          if (f) f.click();
        }
      }
    ]
  };

  function mirror(btn, src) {
    const copy = () => {
      btn.disabled = src.disabled;
      btn.hidden = src.hidden;
      const words = src.textContent.trim();
      if (words && btn.textContent !== words) btn.textContent = words;
      btn.title = src.title || '';
    };

    copy();
    const w = new MutationObserver(copy);

    w.observe(src, { attributes: true, childList: true, characterData: true, subtree: true });
    return w;
  }

  let watchers = [];

  function paintActions(id) {
    const box = $('pb-actions');
    if (!box) return;
    watchers.forEach(w => w.disconnect());
    watchers = [];
    box.textContent = '';
    (ACTIONS[id] || []).forEach(a => {
      const src = a.mirror ? $(a.mirror) : null;
      if (a.mirror && !src) return;
      const btn = document.createElement('button');

      btn.type = 'button';
      btn.className = `btn ${a.cls || ''}`.trim();
      btn.dataset.pb = a.key;
      btn.textContent = a.label || '';
      if (a.title) btn.title = a.title;
      btn.addEventListener('click', () => {
        if (src) {
          if (!src.disabled) src.click();
        } else a.run();
      });
      if (src) watchers.push(mirror(btn, src));
      box.append(btn);
    });
  }

  // the parts row
  function paintParts(place, destId) {
    const row = $('pb-parts');
    if (!row) return;
    const parts = window.Rail ? Rail.partsOf(place) : [];
    const sig = place + ':' + parts.length;

    if (sig !== partsFor) {
      partsFor = sig;
      row.innerHTML =
        parts.length < 2
          ? ''
          : parts
              .map(
                p => `<button type="button" role="tab" class="pb-part${p.sep ? ' has-sep' : ''}" data-part="${esc(p.id)}"
        aria-selected="false" tabindex="-1">${esc(p.label)}</button>`
              )
              .join('');
    }

    row.hidden = parts.length < 2;
    row.querySelectorAll('[data-part]').forEach(b => {
      const on = b.dataset.part === destId;
      b.setAttribute('aria-selected', String(on));
      b.tabIndex = on ? 0 : -1;
      if (on) slideTo(row, b);
    });
  }

  const row = $('pb-parts');

  if (row) {
    row.addEventListener('click', e => {
      const b = e.target.closest('[data-part]');
      if (b && window.Rail) Rail.goDest(b.dataset.part);
    });
    row.addEventListener('keydown', e => {
      const all = [...row.querySelectorAll('[data-part]')];
      const at = all.indexOf(document.activeElement);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[e.key];
      if (at < 0 || to == null) return;
      e.preventDefault();
      all[(to + all.length) % all.length].focus();
    });
  }

  // the place's name
  function render() {
    const d = here();
    const sub = d.place === 'printer' ? printerName() : '';
    const sig = JSON.stringify([
      d.id,
      d.place,
      d.label,
      sub,
      !!(window.Rail && Rail.practice && Rail.practice())
    ]);
    if (sig === paintedFor) return;
    const placeChanged = !paintedFor || JSON.parse(paintedFor)[0] !== d.id;

    paintedFor = sig;
    $('pb-title').textContent = d.label;
    const icon = $('pb-icon');
    if (icon) icon.innerHTML = window.Rail ? Rail.icon(d.id) : '';
    const line = $('pb-sub');

    if (line) {
      line.textContent = sub;
      line.hidden = !sub;
    }
    paintParts(d.place, d.id);
    if (placeChanged) paintActions(d.id);
  }

  // your-changes.js: a button of your own in a screen's toolbar
  window.PageBar = {
    addPrinter: openAddPrinter,

    add(id, action) {
      const list = ACTIONS[id] || (ACTIONS[id] = []);
      const at = list.findIndex(a => a.key === action.key);
      if (at >= 0) list[at] = action;
      else list.push(action);
      if (here().id === id) paintActions(id);
    }
  };

  window.addEventListener('dv-tab', render);
  window.addEventListener('dv-rail', render);
  ['dv-section', 'dv-printer', 'dv-practice'].forEach(name =>
    window.addEventListener(name, render)
  );
  window.addEventListener('dv-fleet', e => {
    fleet = Array.isArray(e.detail) ? e.detail : [];
    render();
  });
  document.addEventListener('DOMContentLoaded', render);
  render();
})();

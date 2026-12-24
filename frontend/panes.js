// What the working screens share: moving a card into a pane, the divider
// between two panes, and docking the one 3D twin where it is shown. Settings,
// Models and Files are made of panes; the Printer screen and Overview are
// tiles and sheets (cockpit.js, overview.js, deck.js).
//
// A moved card keeps its id, its listeners and what draws into it. If its
// wrapper had data-module-body, that is copied onto the card, so it still
// hides with its module.
//
// A divider is a W3C window splitter: role="separator" with aria-orientation,
// aria-valuenow, min and max. The arrow keys move it 12 px (48 with Shift),
// Home and End go to the limits, Enter collapses and restores the pane, and
// mouse and touch drag it. Sizes are kept in this browser (dejavu1.layout.*),
// and Panes.reset() puts the defaults back (Settings › Look and layout). On a
// phone the panes stack without dividers.
(() => {
  const $ = id => document.getElementById(id);
  const KEY = 'dejavu1.layout.';
  const PHONE = window.matchMedia('(max-width: 720px)');

  const read = (name, fallback) => {
    const v = parseFloat(store.get(KEY + name));
    return Number.isFinite(v) ? v : fallback;
  };

  const splitters = [];

  /* Moves a card into a pane without losing the switch its wrapper carried. */
  function put(id, into) {
    const el = $(id);
    if (!el || !into) return;
    const wrap = el.closest('[data-module-body]');
    if (wrap && wrap !== el && !el.dataset.moduleBody)
      el.dataset.moduleBody = wrap.dataset.moduleBody;
    into.append(el);
  }

  function pane(cls, label) {
    const el = document.createElement('div');
    el.className = `pane ${cls}`;
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', label);
    return el;
  }

  // opts: { host, vars, prop, axis: 'x'|'y', sign: 1 when dragging towards the
  // end grows the pane, label, min, max, def, name, grid }
  function splitter(opts) {
    const { host, prop, axis, sign, label, min, max, def, name } = opts;
    const el = document.createElement('div');

    el.className = `split ${axis === 'y' ? 'h' : 'v'} ${opts.cls || ''}`.trim();
    el.setAttribute('role', 'separator');
    el.setAttribute('aria-orientation', axis === 'y' ? 'horizontal' : 'vertical');
    el.setAttribute('aria-label', label);
    el.tabIndex = 0;
    let before = null; // the size before a collapse

    const limit = () => {
      const size = axis === 'y' ? host.clientHeight : host.clientWidth;
      // a host on a hidden screen has no size to limit by (Reset layout from
      // Settings)
      if (!size) return max;
      const room = size - (opts.keep || 320);
      return Math.max(min, Math.min(max, room));
    };

    const get = () => {
      const v = parseFloat(host.style.getPropertyValue(prop));
      return Number.isFinite(v) ? v : def;
    };

    // Resizing the twin and the camera on every pointer move made dragging
    // rough. While a divider is dragged they keep their size, centred
    // (html.is-resizing in cockpit.css), and draw one frame at the new size
    // when it is let go.
    const announce = now => {
      if (now) window.dispatchEvent(new Event('resize'));
    };

    function set(v, remember, live) {
      v = Math.round(Math.max(0, Math.min(limit(), v)));
      host.style.setProperty(prop, `${v}px`);
      el.setAttribute('aria-valuenow', String(v));
      el.setAttribute('aria-valuemin', '0');
      el.setAttribute('aria-valuemax', String(Math.round(limit())));
      el.dataset.collapsed = v === 0 ? 'true' : 'false';
      if (remember) store.set(KEY + name, String(v));
      announce(!live);
    }

    // The host isn't on the page yet and has no size to limit by, so the saved
    // or default size goes in as it is.
    const first = Math.max(0, Math.min(max, read(name, def)));

    host.style.setProperty(prop, `${first}px`);
    el.setAttribute('aria-valuenow', String(first));
    el.setAttribute('aria-valuemin', '0');
    el.setAttribute('aria-valuemax', String(max));
    el.dataset.collapsed = first === 0 ? 'true' : 'false';
    el.addEventListener('keydown', e => {
      const step = e.shiftKey ? 48 : 12;
      const grow = axis === 'y' ? 'ArrowUp' : sign > 0 ? 'ArrowRight' : 'ArrowLeft';
      const shrink = axis === 'y' ? 'ArrowDown' : sign > 0 ? 'ArrowLeft' : 'ArrowRight';

      if (e.key === grow) set(get() + step, true);
      else if (e.key === shrink) set(get() - step, true);
      else if (e.key === 'Home') set(min, true);
      else if (e.key === 'End') set(limit(), true);
      else if (e.key === 'Enter') {
        if (get() > 0) {
          before = get();
          set(0, true);
        } else set(before || def, true);
      } else return;

      e.preventDefault();
    });

    el.addEventListener('pointerdown', e => {
      if (e.button || PHONE.matches) return;
      e.preventDefault();
      const start = axis === 'y' ? e.clientY : e.clientX;
      const from = get();

      el.setPointerCapture(e.pointerId);
      el.classList.add('dragging');
      document.documentElement.classList.add('is-resizing');
      let raf = 0,
        latest = from;

      const move = ev => {
        latest =
          from +
          sign * ((axis === 'y' ? ev.clientY : ev.clientX) - start) * (axis === 'y' ? -1 : 1);
        if (!raf)
          raf = requestAnimationFrame(() => {
            raf = 0;
            set(latest, false, true);
          }); // once per frame, whatever the mouse sends
      };

      const up = () => {
        cancelAnimationFrame(raf);
        raf = 0;
        el.releasePointerCapture(e.pointerId);
        el.removeEventListener('pointermove', move);
        el.removeEventListener('pointerup', up);
        el.removeEventListener('pointercancel', up);
        el.classList.remove('dragging');
        document.documentElement.classList.remove('is-resizing');
        set(latest, true);
      };

      el.addEventListener('pointermove', move);
      el.addEventListener('pointerup', up);
      el.addEventListener('pointercancel', up);
    });

    el.addEventListener('dblclick', () => set(def, true));
    splitters.push({ el, set, def, name });

    return el;
  }

  // The docked side pane. A host holds a main pane (.dock-main) and a side
  // pane (.dock-side). side() puts one named divider between them and marks
  // the host .side-docked, so shell-panes.css lays them side by side, each
  // scrolling on its own (--dock-side is the side pane's width). The divider
  // is kept by name, so a host whose panes are drawn again (the AI screen)
  // gets it back with its size. Enter folds the side pane to the edge and
  // back, and a double press restores the default width. Under 1100 px the
  // panes stack and the divider hides (CSS).
  const sides = {};

  function side(host, opts) {
    if (!host) return null;
    const main = host.querySelector(':scope > .dock-main'),
      aside = host.querySelector(':scope > .dock-side');

    if (!main || !aside) {
      host.classList.remove('side-docked');
      return null;
    }
    let s = sides[opts.name];

    if (!s || s.host !== host) {
      const el = splitter({
        host,
        prop: '--dock-side',
        axis: 'x',
        sign: -1,
        keep: opts.keep || 420,
        min: opts.min || 240,
        max: opts.max || 560,
        def: opts.def || 340,
        name: opts.name,
        label: opts.label,
        cls: 'dock-split'
      });
      el.title =
        'Drag to resize. Enter folds the side away and brings it back; a double press puts it back as it was.';
      s = sides[opts.name] = { host, el };
    }

    host.classList.add('side-docked');
    if (aside.id) s.el.setAttribute('aria-controls', aside.id);
    if (s.el.previousElementSibling !== main || s.el.parentElement !== host) main.after(s.el);

    return s.el;
  }

  // The twin lives in the stage of the Printer screen (cockpit.js). A sheet
  // that borrowed it keeps it until the sheet closes.
  function dock() {
    const card = $('twin-card');
    const slot = $('p-stage');
    if (!card || !slot) return;
    if (card.parentElement !== slot && !card.closest('.cp-sheet')) {
      slot.prepend(card);
      window.dispatchEvent(new Event('resize'));
    }
    card.dataset.stage = 'printer';
  }

  function reset() {
    Object.keys(localStorage)
      .filter(k => k.startsWith(KEY))
      .forEach(k => {
        try {
          localStorage.removeItem(k);
        } catch (e) {
          /* private window */
        }
      });

    if (window.Deck) Deck.closeAll();
    splitters.forEach(s => s.set(s.def, false));
    try {
      document.dispatchEvent(new CustomEvent('dv-layout-reset'));
    } catch (e) {
      /* no events here */
    }
  }

  // A region that scrolls must be reachable from the keyboard (WCAG 2.1.1):
  // the screens and the panes take a tab stop.
  function scrollers() {
    document.querySelectorAll('.wrap > .tab-panel, .pane, .tm-scroll').forEach(el => {
      if (!el.hasAttribute('tabindex')) el.tabIndex = 0;
      if (el.classList.contains('tab-panel') && !el.hasAttribute('aria-label')) {
        el.setAttribute('role', 'region');
        el.setAttribute(
          'aria-label',
          (typeof TAB_NAMES !== 'undefined' && TAB_NAMES[el.id.replace(/^tab-/, '')]) || 'Screen'
        );
      }
    });
  }

  const unfold = el => (window.Deck ? Deck.unfold(el) : false);

  const expandTwin = on => {
    if (window.Cockpit) {
      if (on) Cockpit.open('twin');
      else Cockpit.close();
    }
  };

  function init() {
    scrollers();
    setTimeout(scrollers, 1500); // panes that settings.js and others add after the page loads
    dock();
    side($('fleet-dock'), {
      name: 'dock-fleet',
      label: 'Resize the Add a printer pane',
      def: 300,
      min: 260
    });

    side(document.querySelector('#projects-card > .pj-body'), {
      name: 'dock-projects',
      label: 'Resize the project details pane',
      def: 340,
      min: 260
    });

    window.addEventListener('dv-tab', () => {
      dock();
      scrollers();
    });
  }

  window.Panes = {
    reset,
    dock,
    put,
    splitter,
    side,
    unfold,
    expandTwin,
    layoutKeys: () => splitters.map(s => s.name)
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();

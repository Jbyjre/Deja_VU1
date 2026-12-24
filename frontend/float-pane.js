/* float-pane.js: a panel taken out of its place and floated as a small window you can move, size, pin and put back.
 *
 * FloatPane.float(name, el, opts) moves `el` (never a copy: its id, listeners and whatever draws into it stay) into a glass window with a
 * title bar. The bar drags it (pointer events, kept inside its area), the arrow keys move it 12 px (Shift 48) while the bar has the focus,
 * the corner sizes it, Pin keeps it over every screen (only where opts.pin is true; unpinned it shows on the screen it was floated from
 * and hides on the others), and Put back returns the panel to opts.home (an element, or a function that returns one). Where it sits,
 * its size, whether it is pinned and whether it is floating are kept in this browser under dejavu1.layout.float.<name>, so Reset layout
 * (Panes.reset clears every dejavu1.layout key and fires dv-layout-reset) puts every panel back. opts.container floats it inside an area
 * (the Slicer) instead of over the whole window. A window opened with the keyboard takes the focus; Escape on its bar puts it back.
 *
 * Used by the G-code console (pinnable over every screen: cockpit.js) and the Slicer's object list (inside the Slicer: slicer-prepare.js).
 * A deck sheet whose card is floating brings the window forward instead of taking the card (deck.js asks FloatPane.holds).
 */
'use strict';
window.FloatPane = (() => {
  const KEY = 'dejavu1.layout.float.';
  const PHONE = window.matchMedia('(max-width: 720px)');
  const wins = {};
  let top = 60;

  const read = name => {
    try {
      return JSON.parse(store.get(KEY + name) || '{}') || {};
    } catch (e) {
      return {};
    }
  };

  const keep = (name, patch) => store.set(KEY + name, JSON.stringify({ ...read(name), ...patch }));
  const screenNow = () => document.body.dataset.tab || '';
  const ICON = {
    pin: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4h6l-1 6 3 3H7l3-3zM12 13v7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/></svg>',
    back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14l-4-4 4-4M5 10h9a5 5 0 0 1 0 10h-3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };

  const areaOf = w => {
    if (w.container) {
      const r = w.container.getBoundingClientRect();
      return { left: 0, top: 0, width: r.width, height: r.height };
    }
    return { left: 0, top: 0, width: window.innerWidth, height: window.innerHeight };
  };

  /* Keeps the window inside its area, its bar always reachable. */
  function place(w, x, y, width, height) {
    const a = areaOf(w);
    width = Math.round(Math.max(w.minW, Math.min(width, a.width - 16)));
    height = Math.round(Math.max(w.minH, Math.min(height, a.height - 16)));
    x = Math.round(Math.max(8, Math.min(x, a.width - width - 8)));
    y = Math.round(Math.max(8, Math.min(y, a.height - height - 8)));
    Object.assign(w.win.style, {
      left: x + 'px',
      top: y + 'px',
      width: width + 'px',
      height: height + 'px'
    });

    w.box = { x, y, w: width, h: height };
  }

  const save = w => keep(w.name, { ...w.box, open: true, pin: w.pinned });

  function show(w) {
    const here = w.pinned || !w.screen || screenNow() === w.screen;
    w.win.hidden = !here;
  }

  function setPin(w, on) {
    w.pinned = !!on;
    const b = w.win.querySelector('[data-fp="pin"]');
    if (b) {
      b.setAttribute('aria-pressed', String(w.pinned));
      b.title = w.pinned
        ? 'Pinned: it stays over every screen. Press to unpin.'
        : 'Pin it over every screen';
    }

    w.win.classList.toggle('fp-pinned', w.pinned);
    show(w);
  }

  function front(w) {
    w.win.style.zIndex = String(++top);
  }

  function drag(w, e) {
    if (e.button || e.target.closest('button')) return;
    e.preventDefault();
    const bar = e.currentTarget;
    const from = { px: e.clientX, py: e.clientY, ...w.box };

    bar.setPointerCapture(e.pointerId);
    w.win.classList.add('fp-moving');
    const onMove = ev =>
      place(w, from.x + ev.clientX - from.px, from.y + ev.clientY - from.py, from.w, from.h);

    const up = () => {
      bar.removeEventListener('pointermove', onMove);
      bar.removeEventListener('pointerup', up);
      bar.removeEventListener('pointercancel', up);
      w.win.classList.remove('fp-moving');
      save(w);
    };

    bar.addEventListener('pointermove', onMove);
    bar.addEventListener('pointerup', up);
    bar.addEventListener('pointercancel', up);
  }

  function size(w, e) {
    if (e.button) return;
    e.preventDefault();
    e.stopPropagation();
    const grip = e.currentTarget;
    const from = { px: e.clientX, py: e.clientY, ...w.box };

    grip.setPointerCapture(e.pointerId);
    const onMove = ev =>
      place(w, from.x, from.y, from.w + ev.clientX - from.px, from.h + ev.clientY - from.py);

    const up = () => {
      grip.removeEventListener('pointermove', onMove);
      grip.removeEventListener('pointerup', up);
      grip.removeEventListener('pointercancel', up);
      save(w);
      window.dispatchEvent(new Event('resize'));
    };

    grip.addEventListener('pointermove', onMove);
    grip.addEventListener('pointerup', up);
    grip.addEventListener('pointercancel', up);
  }

  function float(name, el, opts = {}) {
    if (!el || wins[name]) {
      if (wins[name]) {
        front(wins[name]);
        wins[name].win.hidden = false;
      }
      return wins[name] || null;
    }

    const saved = read(name);
    const w = {
      name,
      el,
      home: opts.home,
      screen: opts.screen || screenNow(),
      container: opts.container || null,
      minW: opts.minW || 260,
      minH: opts.minH || 160,
      canPin: !!opts.pin,
      pinned: false,
      box: null,
      onBack: opts.onBack
    };

    // Where the panel came from, so Put back finds the same place when no home was given
    w.mark = document.createComment(` ${name} floats; it comes back here `);
    el.before(w.mark);
    const win = document.createElement('section');

    win.className = 'fp-win';
    win.dataset.float = name;
    win.setAttribute('role', 'dialog');
    win.setAttribute('aria-label', opts.title || name);
    win.innerHTML = `<div class="fp-bar" tabindex="0" title="Drag to move it. Arrow keys move it too; Escape puts it back.">
        <span class="fp-title">${esc(opts.title || name)}</span>
        ${w.canPin ? `<button type="button" class="fp-btn" data-fp="pin" aria-pressed="false" aria-label="Pin over every screen">${ICON.pin}</button>` : ''}
        <button type="button" class="fp-btn" data-fp="back" aria-label="Put it back" title="Put it back where it was">${ICON.back}<span>Put back</span></button>
      </div><div class="fp-body"></div><div class="fp-size" aria-hidden="true"></div>`;
    w.win = win;
    (w.container || document.body).append(win);
    win.querySelector('.fp-body').append(el);
    const a = areaOf(w);
    let width = saved.w || opts.width || 420,
      height = saved.h || opts.height || 360;

    // a first float opens near the right edge, or where opts.at(area, width, height) says ({x, y, w}: the console keeps clear of Halt)
    const first =
      !Number.isFinite(saved.x) && typeof opts.at === 'function'
        ? opts.at(a, width, height) || {}
        : {};
    if (!saved.w && first.w) width = first.w;
    const x = Number.isFinite(saved.x)
      ? saved.x
      : Number.isFinite(first.x)
        ? first.x
        : a.width - width - 96;
    const y = Number.isFinite(saved.y) ? saved.y : Number.isFinite(first.y) ? first.y : 84;

    place(w, x, y, width, height);
    const bar = win.querySelector('.fp-bar');

    bar.addEventListener('pointerdown', e => {
      if (!PHONE.matches) drag(w, e);
    });
    win.querySelector('.fp-size').addEventListener('pointerdown', e => size(w, e));
    win.addEventListener('pointerdown', () => front(w), true);
    bar.addEventListener('keydown', e => {
      if (e.target !== bar) return;
      const step = e.shiftKey ? 48 : 12;
      const moves = {
        ArrowLeft: [-step, 0],
        ArrowRight: [step, 0],
        ArrowUp: [0, -step],
        ArrowDown: [0, step]
      };

      if (moves[e.key]) {
        place(w, w.box.x + moves[e.key][0], w.box.y + moves[e.key][1], w.box.w, w.box.h);
        save(w);
        e.preventDefault();
      } else if (e.key === 'Escape') {
        back(name);
        e.preventDefault();
      }
    });

    win.addEventListener('click', e => {
      const b = e.target.closest('[data-fp]');
      if (!b) return;
      if (b.dataset.fp === 'pin') {
        setPin(w, !w.pinned);
        save(w);
      } else back(name);
    });

    wins[name] = w;
    setPin(w, w.canPin && !!(opts.pinned !== undefined ? opts.pinned : saved.pin));
    front(w);
    save(w);
    if (opts.focus) bar.focus({ preventScroll: true });
    window.dispatchEvent(new Event('resize'));
    document.dispatchEvent(new CustomEvent('dv-float', { detail: { name, open: true } }));

    return w;
  }

  function back(name, remember = true) {
    const w = wins[name];
    if (!w) return;
    const home = typeof w.home === 'function' ? w.home() : w.home;

    if (home) home.append(w.el);
    else if (w.mark.isConnected) w.mark.before(w.el);
    w.mark.remove();
    const hadFocus = w.win.contains(document.activeElement);

    w.win.remove();
    delete wins[name];
    if (remember) keep(name, { open: false });
    if (w.onBack) w.onBack();
    if (hadFocus) {
      const b = document.querySelector(`[data-float-open="${name}"]`);
      if (b) b.focus({ preventScroll: true });
    }
    window.dispatchEvent(new Event('resize'));
    document.dispatchEvent(new CustomEvent('dv-float', { detail: { name, open: false } }));
  }

  const isFloating = name => !!wins[name];
  const wasOpen = name => !!read(name).open;

  /* A card with this id is floating: the window comes forward (deck.js uses it so a sheet never takes a floating card). */
  function holds(id) {
    const w = Object.values(wins).find(x => x.el.id === id || x.el.querySelector('#' + id));
    if (!w) return false;
    w.win.hidden = false;
    front(w);
    return true;
  }

  const state = () =>
    Object.fromEntries(
      Object.values(wins).map(w => [w.name, { pinned: w.pinned, screen: w.screen }])
    );

  window.addEventListener('dv-tab', () => Object.values(wins).forEach(show));
  window.addEventListener('resize', () =>
    Object.values(wins).forEach(w => {
      if (w.box && !w.win.hidden) place(w, w.box.x, w.box.y, w.box.w, w.box.h);
    })
  );
  document.addEventListener('dv-layout-reset', () =>
    Object.keys(wins).forEach(n => back(n, false))
  );

  return { float, back, isFloating, wasOpen, holds, state };
})();

// The opening scene. On a fresh start the 3D printer fills the screen for
// three seconds, turning slowly. Then the camera pulls back, the printer
// settles into its place on the Printer screen, and the rest of the app rises
// in around it. On another screen it fades away.
//
// It is the Printer screen's own twin, docked into a full-screen layer and
// handed back. It doesn't play on a reload or Back, with reduced motion, in an
// automated browser (?intro shows it there), without graphics acceleration
// (?intro=force plays it anyway), or with the switch in Settings › Preferences
// off. ?nointro skips it once, and any click, key or Skip ends it.
//
// If the printer can't be drawn within about three seconds (no printer and no
// demo data, or no WebGL 2), the cover from theme-boot.js (html.intro-pending)
// lifts without a scene. "Play the opening scene" in the command bar plays it
// again.
(() => {
  const $ = id => document.getElementById(id);
  const root = document.documentElement;
  const KEY = 'dejavu1.pref.intro';
  const HOLD_MS = 3000,
    GIVE_UP_MS = 3400,
    PULL_MS = 760;
  const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let playing = false;

  const lift = () => root.classList.remove('intro-pending', 'demo-boot');

  // The online demo (html.demo-boot, set in theme-boot.js) downloads its
  // recording first, behind a loading screen. Its countdown starts when the
  // recording is in (app.js adds html.is-tour), with a hard stop so the page
  // can't stay covered.
  const DEMO_CAP_MS = 11500,
    DEMO_SETTLE_MS = 600;
  const demoBoot = () => root.classList.contains('demo-boot');
  const touring = () => root.classList.contains('is-tour');
  const noServer = () => typeof serverMissing === 'function' && serverMissing();

  const click = sel => {
    const b = document.querySelector(sel);
    if (b) b.click();
  };

  // Without graphics acceleration, drawing the printer full screen takes
  // hundreds of milliseconds a frame, so the scene doesn't play there.
  // ?intro=force plays it anyway.
  function drawsInSoftware() {
    if (/[?&]intro=force\b/.test(location.search)) return false;
    return !!(window.Cockpit && Cockpit.software && Cockpit.software());
  }

  function twinReady() {
    const card = $('twin-card');
    return !!card && card.dataset.twinEngine === '3d' && !!card.querySelector('#twin-model canvas');
  }

  function play(opts) {
    if (playing || reduced()) {
      lift();
      return false;
    }
    const card = $('twin-card');

    if (!card || !twinReady() || drawsInSoftware()) {
      lift();
      return false;
    }
    playing = true;
    const home = { parent: card.parentElement, next: card.nextSibling };
    const spinBtn = $('twin-spin');
    const spinWas = !!spinBtn && spinBtn.getAttribute('aria-pressed') === 'true';

    const layer = document.createElement('div');

    layer.id = 'intro';
    layer.setAttribute('role', 'dialog');
    layer.setAttribute('aria-label', 'Opening scene');
    layer.innerHTML = `<div class="intro-bg" id="intro-bg"></div><div class="intro-stage" id="intro-stage"></div>
      <div class="intro-foot"><span class="intro-brand">Deja Vu1</span><span class="intro-name" id="intro-name"></span>
        <button type="button" class="intro-skip" id="intro-skip">Skip</button></div>`;
    document.body.append(layer);
    const stage = $('intro-stage');

    stage.append(card);
    card.dataset.stage = 'intro';
    const nameEl = $('intro-name');
    const who = $('pp-name');

    if (nameEl && who && who.textContent && !I18n.same(who.textContent, 'Printer'))
      nameEl.textContent = who.textContent;
    lift(); // the layer covers the page now: the plain cover can go
    window.dispatchEvent(new Event('resize'));
    if (spinBtn && !spinWas) spinBtn.click(); // turn slowly
    // close up: the pull-back is the camera moving away
    for (let i = 0; i < 3; i++) click('[data-twin="zoom-in"]');
    requestAnimationFrame(() => requestAnimationFrame(() => layer.classList.add('is-in')));

    let finished = false,
      timer = 0;

    const end = () => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      layer.remove();
      document.removeEventListener('keydown', skip, true);
      root.classList.remove('intro-reveal');
      if (window.Panes && Panes.dock) Panes.dock();
      if (card.closest('#intro')) home.parent.insertBefore(card, home.next);
      card.style.transform = '';
      card.style.opacity = '';
      card.dataset.stage = 'printer';
      window.dispatchEvent(new Event('resize'));
      playing = false;
    };

    const pull = fast => {
      if (finished || layer.classList.contains('is-leaving')) return;
      clearTimeout(timer);
      layer.classList.add('is-leaving');
      root.classList.add('intro-reveal');
      if (spinBtn && !spinWas && spinBtn.getAttribute('aria-pressed') === 'true') spinBtn.click();
      click('[data-twin="reset"]'); // the camera sets back (the twin's own 0.5 s move)
      const target = $('p-stage');
      const onPrinter =
        // (a fixed element has no offsetParent)
        document.body.dataset.tab === 'control' && target && target.getClientRects().length > 0;
      const ms = fast ? 380 : PULL_MS;

      if (!card.animate) {
        end();
        return;
      }
      const f = card.getBoundingClientRect();
      let anim;
      const r = onPrinter ? target.getBoundingClientRect() : null;
      // the room fills the window: nothing to shrink onto
      const full = !!r && r.width > innerWidth * 0.94 && r.height > innerHeight * 0.94;

      if (full) {
        // The printer already fills the window on this screen, so only the
        // camera moves while the colour settles and the glass rises in.
        anim = $('intro-bg').animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: ms,
          easing: 'ease-out',
          fill: 'forwards'
        });
      } else if (onPrinter) {
        // The card is the whole screen. It shrinks evenly onto the stage while
        // the layer's window closes down to the stage's box, so the printer
        // isn't squashed.
        const s = Math.max(r.height / f.height, r.width / f.width);
        const dx = r.left + r.width / 2 - (f.left + f.width / 2),
          dy = r.top + r.height / 2 - (f.top + f.height / 2);

        stage.animate(
          [
            { clipPath: 'inset(0px 0px 0px 0px round 0px)' },
            {
              clipPath: `inset(${r.top}px ${innerWidth - r.right}px ${innerHeight - r.bottom}px ${r.left}px round 18px)`
            }
          ],
          { duration: ms, easing: 'cubic-bezier(.65,0,.2,1)', fill: 'forwards' }
        );
        anim = card.animate(
          [{ transform: 'none' }, { transform: `translate(${dx}px, ${dy}px) scale(${s})` }],
          { duration: ms, easing: 'cubic-bezier(.65,0,.2,1)', fill: 'forwards' }
        );
      } else {
        stage.animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: ms,
          easing: 'ease-in',
          fill: 'forwards'
        });
        anim = card.animate([{ transform: 'none' }, { transform: 'scale(0.92)' }], {
          duration: ms,
          easing: 'cubic-bezier(.65,0,.2,1)',
          fill: 'forwards'
        });
      }

      if (!full)
        $('intro-bg').animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: ms,
          delay: onPrinter ? ms * 0.15 : 0,
          easing: 'ease-out',
          fill: 'forwards'
        });

      layer.querySelector('.intro-foot').animate([{ opacity: 1 }, { opacity: 0 }], {
        duration: Math.min(260, ms),
        fill: 'forwards'
      });

      anim.onfinish = () => setTimeout(end, 40);
      setTimeout(end, ms + 400); // in case an animation doesn't report its end
    };

    const skip = e => {
      if (e && e.type === 'keydown') e.preventDefault();
      pull(true);
    };

    layer.addEventListener('pointerdown', () => skip());
    $('intro-skip').addEventListener('click', e => {
      e.stopPropagation();
      skip();
    });
    document.addEventListener('keydown', skip, true);
    timer = setTimeout(() => pull(false), (opts && opts.hold) || HOLD_MS);
    return true;
  }

  function start() {
    if (!root.classList.contains('intro-pending')) {
      bootWatch();
      return;
    }
    const t0 = performance.now();
    const boot = demoBoot();
    let since = boot ? 0 : t0;
    const poll = setInterval(() => {
      const now = performance.now();
      if (!since && touring()) since = now;
      if (twinReady() && since && (!boot || now - since > DEMO_SETTLE_MS)) {
        clearInterval(poll);
        setTimeout(() => play(), 120);
      } else if ((since && now - since > GIVE_UP_MS) || now - t0 > DEMO_CAP_MS || noServer()) {
        clearInterval(poll);
        lift();
      }
    }, 80);
  }

  // No opening scene, but the demo's loading screen is up: lift it once the
  // demo printers are drawn.
  function bootWatch() {
    if (!demoBoot()) return;
    const t0 = performance.now();
    let since = 0;
    const poll = setInterval(() => {
      const now = performance.now();
      if (!since && touring()) since = now;
      const drawn = since && now - since > DEMO_SETTLE_MS && (twinReady() || now - since > 2500);
      if (drawn || noServer() || now - t0 > DEMO_CAP_MS) {
        clearInterval(poll);
        root.classList.remove('demo-boot');
      }
    }, 100);
  }

  window.DVIntro = {
    replay: opts => play(Object.assign({ hold: HOLD_MS }, opts || {})),
    // `store` falls back to the tab's memory where saved settings are blocked
    on: () => store.get(KEY) !== 'off',
    set: on => store.set(KEY, on ? 'on' : 'off')
  };
  start();
})();

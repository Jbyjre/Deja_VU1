/* The online demo's own help: what to try, what works in a web page and what needs the app. The "Online demo" button in the toolbar opens it.
 * Only the public demo loads this (app-demo.js loadDemoParts). A step ticks itself when the visitor has done it. */
window.DemoGuide = (() => {
  'use strict';
  const KEY = 'dejavu1.demo.tried',
    done = new Set();
  let panel = null,
    calm = 0;

  try {
    JSON.parse(sessionStorage.getItem(KEY) || '[]').forEach(id => done.add(id));
  } catch (_) {
    /* private window: ticks last until the page closes */
  }

  const sims = () => Object.values(tour.sim.printers),
    made = () => (window.DemoSlicer ? DemoSlicer.made : new Map());

  const wait = (find, act, tries = 40) => {
    const el = find();
    if (el) act(el);
    else if (tries) setTimeout(() => wait(find, act, tries - 1), 150);
  };

  const one = sel => () => {
    const el = document.querySelector(sel);
    return el && el.offsetParent !== null ? el : null;
  };

  const openBar = then => {
    const bar = document.getElementById('demo-deck');
    if (bar && bar.classList.contains('is-min')) bar.querySelector('[data-dk=min]').click();
    then();
  };

  const TRY = [
    {
      id: 'screen',
      title: 'Press the custom UI',
      text: 'It’s what the U1’s touchscreen shows, and the buttons work.',
      at: 'screen',
      ok: () => !!document.querySelector('#tab-screen .ds[data-pressed]')
    },
    {
      id: 'spool',
      title: 'Load the wrong spool',
      text: 'The colours are readings from my own spools. The head turns red when it’s wrong.',
      at: 'printer',
      ok: () => sims().some(s => Object.keys(s.spools || {}).length),
      then: () => openBar(() => wait(one('#demo-deck [data-dk-head]'), el => el.click()))
    },
    {
      id: 'ai',
      title: 'See a hook the AI designed',
      text: 'You can turn it around and compare its two versions.',
      at: 'ai',
      ok: () => document.body.dataset.tab === 'ai',
      then: () =>
        wait(one('#ai-parts-card, #ai-parts, .ai-parts'), el =>
          el.scrollIntoView({ block: 'start', behavior: 'smooth' })
        )
    },
    {
      id: 'slice',
      title: 'Slice something',
      text: 'There’s a Benchy on the plate already, or bring an STL of your own.',
      at: 'slice',
      ok: () => made().size > 0
    },
    {
      id: 'print',
      title: 'Print what you sliced',
      text: 'Send it to whichever printer is free.',
      at: 'slice',
      ok: () => sims().some(s => made().has(s.file))
    },
    {
      id: 'layer',
      title: 'Check a first layer',
      text: 'Swap two spools and the camera check catches it on the first layer.',
      at: 'printer',
      ok: () => Object.keys(tour.sim.layer).length > 0,
      then: () => wait(one('#cp-dock [data-open="layer"]'), el => el.click())
    },
    {
      id: 'break',
      title: 'Break something',
      text: 'Run out of filament, jam a nozzle or pull the Wi-Fi, and see what the app does.',
      at: 'printer',
      ok: () => sims().some(s => s.trouble),
      then: () => openBar(() => wait(one('#demo-deck [data-dk=break]'), el => el.click()))
    }
  ];
  const HERE =
    'You can run, pause and speed up prints, load spools, slice (your own STL too) and press the printer’s screen. Every screen of the app is here to look at.';
  const NEEDS =
    'Connecting your own printer, camera, AI or colour sensor, and slicing with Snapmaker Orca’s engine. Nothing is saved here either, so a reload puts everything back.';
  const NOTES = {
    ai: 'This chat is an example, but the app really made the part, its sizes and its 3D view. In the app you connect your own AI.',
    files:
      'These are sample files. Press one to see its layers, its checks and a 3D view. If you want to try a file of your own, open it in the Slicer.',
    models:
      'You can try the converter on the sample projects here. The app takes your own as well, and it finds models in your Downloads folder.',
    automations:
      'Make a rule and you can watch it go off. Try Halfway there, then speed Lenny up. It’s gone again when you reload.',
    maintenance: 'Mark a job as done and its count starts again, until you reload the page.',
    modules:
      'You can change the look, the accent colour and the room here. Updates, backups and connections need the app.'
  };

  const tick =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  const pill = () => document.getElementById('tour-bar');

  function check() {
    let more = false;
    for (const t of TRY)
      if (!done.has(t.id) && t.ok()) {
        done.add(t.id);
        more = true;
      }

    if (!more) return;
    try {
      sessionStorage.setItem(KEY, JSON.stringify([...done]));
    } catch (_) {
      /* private window */
    }

    count();
    if (panel) paint();
  }

  function count() {
    const p = pill();
    if (!p) return;
    let n = p.querySelector('.demo-pill-n');
    if (!n) {
      n = document.createElement('span');
      n.className = 'demo-pill-n';
      p.append(n);
    }

    n.textContent = `${done.size}/${TRY.length}`;
    n.title = `${done.size} of ${TRY.length} things tried`;
  }

  function paint() {
    const row = t =>
      `<li><button type="button" data-dg="${t.id}"${done.has(t.id) ? ' class="is-done"' : ''}><i>${tick}</i><span><b>${esc(t.title)}</b><small>${esc(t.text)}</small></span></button></li>`;
    panel.innerHTML = `<header><h2 id="dg-title">Things to try</h2><button type="button" class="dg-x" data-dg-close aria-label="Close">&times;</button></header>
      <ol class="dg-try">${TRY.map(row).join('')}</ol>
      <div class="dg-two"><section><h3>Works here</h3><p>${esc(HERE)}</p></section><section><h3>Needs the app</h3><p>${esc(NEEDS)}</p></section></div>
      <footer><a class="btn primary" href="welcome.html#install">Get it for your U1</a><button type="button" class="btn" data-dg-film>Watch the film</button></footer>`;
  }

  function open() {
    if (panel) {
      close();
      return;
    }
    panel = document.createElement('section');
    panel.className = 'dg';
    panel.id = 'demo-guide';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-labelledby', 'dg-title');
    paint();
    document.body.append(panel);
    pill()?.setAttribute('aria-expanded', 'true');
    panel.addEventListener('click', e => {
      const b = e.target.closest('[data-dg]');
      if (e.target.closest('[data-dg-close]')) close();
      else if (e.target.closest('[data-dg-film]')) {
        close();
        openDemoWelcome();
      } else if (b) go(b.dataset.dg);
    });

    setTimeout(() => document.addEventListener('pointerdown', away, true), 0);
    document.addEventListener('keydown', esc_, true);
    panel.querySelector('[data-dg]').focus({ preventScroll: true });
  }

  const away = e => {
    if (panel && !panel.contains(e.target) && !pill()?.contains(e.target)) close();
  };

  const esc_ = e => {
    if (e.key === 'Escape' && panel) {
      e.preventDefault();
      e.stopPropagation();
      close();
      pill()?.focus();
    }
  };

  function close() {
    if (!panel) return;
    panel.remove();
    panel = null;
    pill()?.setAttribute('aria-expanded', 'false');
    document.removeEventListener('pointerdown', away, true);
    document.removeEventListener('keydown', esc_, true);
  }

  /* Goes where a step is done and opens the control it starts with. */
  function go(id) {
    const t = TRY.find(x => x.id === id);
    if (!t) return;
    close();
    const here = tour.rec.printers.find(p =>
      ['printing', 'paused'].includes((tourState(p) || {}).state)
    );

    if (
      t.at === 'printer' &&
      here &&
      (tourState(currentPrinter || tour.rec.default_printer) || {}).state !== 'printing' &&
      window.Workshop &&
      Workshop.selectPrinter
    )
      Workshop.selectPrinter(here, null, true);

    if (window.Rail && Rail.goDest) Rail.goDest(t.at);
    else location.hash = '#/' + t.at;
    if (t.then) setTimeout(t.then, 700);
  }

  /* A press the demo had to refuse: the button in the toolbar says so for a moment, the same way every time. */
  let pressed = 0;

  for (const kind of ['pointerdown', 'keydown'])
    document.addEventListener(
      kind,
      () => {
        pressed = Date.now();
      },
      true
    );

  function refused() {
    const p = pill();
    if (!p || Date.now() - pressed > 4000) return; // something the page tried by itself is not worth a word
    p.classList.add('is-needed');
    const long = p.querySelector('.demo-pill-long');
    if (long) long.textContent = 'This needs the app';
    clearTimeout(calm);
    calm = setTimeout(() => {
      p.classList.remove('is-needed');
      if (long) long.textContent = 'Online demo';
    }, 4200);
  }

  /* One line at the top of a place that can do less here than in the app. */
  function note(tab) {
    const text = NOTES[tab],
      host = document.getElementById('tab-' + tab);
    if (!text || !host || host.querySelector(':scope > .dg-note')) return;
    const p = document.createElement('p');
    p.className = 'dg-note';
    p.innerHTML = `<b>Online demo</b><span>${esc(text)}</span>`;
    host.prepend(p);
  }

  /* The Printer screen place: the screen itself first, and the steps for a real printer folded under it. */
  const LOOKS = [
    ['enhanced', 'Enhanced', 'Snapmaker’s own layout, with more in it.'],
    [
      'dashboard',
      'Dashboard',
      'It has dials like a car, and they turn amber while something heats up.'
    ],
    ['halo', 'Halo', 'One big ring shows how far the print is.'],
    ['timer', 'Timer', 'It counts down like the clock on an oven.'],
    ['twin', 'Twin', 'The printer itself is drawn on the home page.'],
    ['dots', 'Dots', 'A field of dots that leans toward your finger when you touch it.'],
    [
      'big',
      'Big and simple',
      'For when you’re wearing gloves, or reading it from across the room.'
    ],
    ['daylight', 'Light', 'A white one, for a bright room.'],
    ['night', 'Night', 'It’s dim enough for a bedroom.'],
    ['contrast', 'High contrast', 'Black and white, with larger words.']
  ];
  const STARTS = [
    ['printing', 'Printing'],
    ['ready', 'Waiting'],
    ['trouble', 'Something went wrong']
  ];
  const PAGES = [
    ['Go to files', 'Files'],
    ['Filament of a head', 'Spools'],
    ['temps open', 'Temperatures'],
    ['Go to controls', 'Controls'],
    ['video', 'Play a video']
  ];
  const VIDEO =
    'I filmed this on my U1. Snapmaker has a repair video for 165 of the error codes, and it plays right on the printer. You can also paste any YouTube link in the app. The U1 plays it without sound.';

  function screenPlace() {
    const page = document.querySelector('#tab-screen .ps-page');
    if (!page || document.getElementById('dsp') || !window.DemoScreen) return;
    const card = document.createElement('section');

    card.className = 'card liquid-glass';
    card.id = 'dsp';

    const row = (list, attr, on) =>
      list
        .map(
          ([id, name]) =>
            `<button type="button" ${attr}="${id}" aria-pressed="${id === on}">${esc(name)}</button>`
        )
        .join('');

    card.innerHTML = `<div class="dsp"><div class="dsp-screen"></div><div><h2>A custom UI for your U1’s screen</h2><p>You can press it. These are the real pages, drawn by the program that runs on the printer, so pause the print, heat the bed or open a file.</p>
      <h3>Go to a page</h3><div class="dsp-row">${row(PAGES, 'data-ds-page', '')}</div>
      <h3>What the printer is doing</h3><div class="dsp-row">${row(STARTS, 'data-ds-start', 'printing')}</div><h3>Look</h3><div class="dsp-row">${row(LOOKS, 'data-ds-look', 'enhanced')}</div><p class="dsp-say" role="status">${esc(LOOKS[0][2])}</p></div></div>`;
    const real = document.createElement('details');

    real.className = 'dsp-real card liquid-glass';
    real.innerHTML = '<summary>How you put it on your own printer</summary>';
    real.append(...page.childNodes);
    page.append(card, real);
    page.classList.add('is-demo');
    const screen = DemoScreen.mount(card.querySelector('.dsp-screen'));

    const press = (attr, id) =>
      card
        .querySelectorAll(`[${attr}]`)
        .forEach(b => b.setAttribute('aria-pressed', String(b.getAttribute(attr) === id)));

    let film = null;

    const endFilm = () => {
      if (film) {
        film.remove();
        film = null;
      }
    };

    const playFilm = () => {
      endFilm();
      const video = (film = Object.assign(document.createElement('video'), {
        poster: 'demo/u1-video.webp',
        controls: true,
        loop: true
      }));

      video.setAttribute(
        'aria-label',
        'A U1 playing Snapmaker’s Toolhead Swapping Anomaly video on its own screen'
      );
      card.querySelector('.dsp-screen').append(video);

      const start = () =>
        Film.clip(video, 'demo/u1-video.mp4')
          .then(() => video.play())
          .catch(() => {});

      if (window.Film) start();
      else
        document.body.append(
          Object.assign(document.createElement('script'), { src: 'film.js', onload: start })
        );

      card.querySelector('.dsp-say').textContent = VIDEO;
    };

    card.addEventListener('click', e => {
      const b = e.target.closest('[data-ds-look], [data-ds-start], [data-ds-page]');
      if (!b) return;
      endFilm();
      press('data-ds-page', b.dataset.dsPage || '');
      if (b.dataset.dsPage === 'video') playFilm();
      else if (b.dataset.dsPage) screen.open(b.dataset.dsPage);
      else if (b.dataset.dsLook) screen.look(b.dataset.dsLook);
      else {
        screen.start(b.dataset.dsStart);
        press('data-ds-start', b.dataset.dsStart);
      }
    });

    card.addEventListener('ds-look', e => {
      press('data-ds-look', e.detail);
      const l = LOOKS.find(x => x[0] === e.detail);
      card.querySelector('.dsp-say').textContent = l ? l[2] : '';
    });
  }

  function visit(tab) {
    note(tab);
    if (tab === 'screen') screenPlace();
  }

  window.addEventListener('dv-tab', e => visit(e.detail.tab));
  const showing = document.querySelector('.tab-panel:not([hidden])');
  if (showing) visit(showing.id.replace('tab-', ''));
  setInterval(() => {
    if (!document.hidden) check();
  }, 700);
  count();

  return { open, go, refused, TRY };
})();

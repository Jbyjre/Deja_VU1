/* The product page's own script: the bench chart, the printer's screen, the glass highlight and the Copy buttons. welcome-parts.js has the
   other parts to press and film.js plays the film. Nothing runs on scroll. */
(() => {
  'use strict';
  const results = document.getElementById('results');
  if (results && window.BENCHMARK && window.drawBenchChart) window.drawBenchChart(results, window.BENCHMARK);

  /* The printer's screen: its own pages, to press (demo-screen.js), loaded when the section comes near. A look somebody designed is a picture over it. */
  const looks = document.getElementById('looks');
  if (looks) {
    const panel = looks.querySelector('.panel'), picture = panel.querySelector('img');
    const say = looks.querySelector('.under');
    const buttons = [...looks.querySelectorAll('[data-look]')];
    let screen = null;
    const pages = [...looks.querySelectorAll('[data-page]')], markPage = id => pages.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.page === id)));
    const VIDEO = 'I filmed this on my U1. Snapmaker has a repair video for 165 of the error codes, and it plays right on the printer while you fix it. You can also paste any YouTube link in the app. The U1 plays it without sound.';
    const TROUBLE = 'When something goes wrong, the screen tells you what happened and what to do about it. Press the buttons to go through the steps.';
    let film = null;
    // The printer playing Snapmaker's video, filmed on a real U1, in place of the screen.
    const endFilm = () => { if (film) { film.remove(); film = null; } };
    const playFilm = () => {
      endFilm();
      film = Object.assign(document.createElement('video'), { src: 'demo/u1-video.mp4', muted: true, playsInline: true, controls: true, loop: true });
      film.setAttribute('aria-label', 'A U1 playing Snapmaker’s Toolhead Swapping Anomaly video on its own screen');
      panel.append(film);
      film.play().catch(() => {});
      say.textContent = VIDEO;
    };
    const openPage = async id => {
      if (!screen) return;
      markPage(id);
      if (id === 'video') { playFilm(); return; }
      endFilm();
      const now = buttons.find(b => b.getAttribute('aria-pressed') === 'true');
      if (now && now.dataset.look.startsWith('my-')) { mark('dashboard'); picture.hidden = true; await screen.look('dashboard'); }
      if (now) say.textContent = now.dataset.say;
      if (id === 'home' || id === 'trouble') await screen.start(id === 'home' ? 'printing' : 'trouble');
      else await screen.open(id);
      if (id === 'trouble') say.textContent = TROUBLE;
    };
    pages.forEach(b => b.addEventListener('click', () => openPage(b.dataset.page)));
    const mark = id => buttons.forEach(b => {
      b.setAttribute('aria-pressed', String(b.dataset.look === id));
      if (b.dataset.look === id) say.textContent = b.dataset.say;
    });
    const choose = b => {
      const id = b.dataset.look, own = id.startsWith('my-');
      endFilm();
      mark(id);
      markPage('home');
      if (screen && !own) { picture.hidden = true; screen.look(id); return; }
      picture.src = `img/looks/${id}.webp`;
      picture.alt = `The ${b.textContent} look during a print.`;
      picture.hidden = false;
    };
    buttons.forEach(b => b.addEventListener('click', () => choose(b)));
    const load = () => {
      const style = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: 'demo-screen.css' });
      const script = Object.assign(document.createElement('script'), { src: 'demo-screen.js' });
      script.onload = () => {
        const host = document.createElement('div'), chosen = buttons.find(b => b.getAttribute('aria-pressed') === 'true');
        const own = chosen.dataset.look.startsWith('my-');
        panel.append(host);
        screen = window.DemoScreen.mount(host, { look: own ? 'dashboard' : chosen.dataset.look });
        host.addEventListener('ds-look', e => {
          panel.classList.add('is-live');
          if (!buttons.find(b => b.getAttribute('aria-pressed') === 'true').dataset.look.startsWith('my-')) picture.hidden = true;
          if (!picture.hidden) return;
          mark(e.detail);
        });
      };
      document.head.append(style, script);
    };
    new IntersectionObserver((seen, watch) => { if (seen.some(x => x.isIntersecting)) { watch.disconnect(); load(); } }, { rootMargin: '500px' }).observe(looks);
  }

  const glass = [...document.querySelectorAll('.glass')];
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    let queued = false;
    addEventListener('pointermove', (e) => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => {
        queued = false;
        for (const el of glass) {
          const r = el.getBoundingClientRect();
          if (e.clientX < r.left - 80 || e.clientX > r.right + 80 || e.clientY < r.top - 80 || e.clientY > r.bottom + 80) continue;
          el.style.setProperty('--mx', `${((e.clientX - r.left) / r.width) * 100}%`);
          el.style.setProperty('--my', `${((e.clientY - r.top) / r.height) * 100}%`);
        }
      });
    }, { passive: true });
  }
  for (const btn of document.querySelectorAll('[data-copy]')) {
    btn.addEventListener('click', async () => {
      const text = btn.dataset.copy;
      let ok = false;
      try { await navigator.clipboard.writeText(text); ok = true; }
      catch (err) {
        const area = Object.assign(document.createElement('textarea'), { value: text });
        area.style.position = 'fixed'; area.style.opacity = '0';
        document.body.appendChild(area); area.select();
        try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
        area.remove();
      }
      btn.textContent = ok ? 'Copied' : 'Select and copy';
      setTimeout(() => { btn.textContent = 'Copy'; }, 1800);
    });
  }
})();

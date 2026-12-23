/* The product page's own script: the results grid, the look picker, the glass highlight and the Copy buttons.
   film.js plays the film. Nothing runs on scroll. */
(() => {
  'use strict';
  const results = document.getElementById('results');
  if (results && window.BENCHMARK && window.drawBenchGrid) {
    window.drawBenchGrid(results, window.BENCHMARK, {
      four: ['Names the right spool', 'Four loaded, 1,365 different loads'],
      all: ['Gets all four heads right at once', 'One mistake fails the whole load'],
      hard: ['Names it on the hard shelf', 'See-through and marble spools too'],
      false: ['False alarms', 'The right spool, flagged anyway']
    });
  }

  /* The printer's screen: its own pages, to press (demo-screen.js), loaded when the section comes near. A look somebody designed is a picture over it. */
  const looks = document.getElementById('looks');
  if (looks) {
    const panel = looks.querySelector('.panel'), picture = panel.querySelector('img');
    const say = looks.querySelector('.under');
    const buttons = [...looks.querySelectorAll('[data-look]')];
    let screen = null;
    const mark = id => buttons.forEach(b => {
      b.setAttribute('aria-pressed', String(b.dataset.look === id));
      if (b.dataset.look === id) say.textContent = b.dataset.say;
    });
    const choose = b => {
      const id = b.dataset.look, own = id.startsWith('my-');
      mark(id);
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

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

  /* A look for the printer's screen: press a name and the panel shows it. */
  const looks = document.getElementById('looks');
  if (looks) {
    const picture = looks.querySelector('img');
    const say = looks.querySelector('.under');
    const buttons = [...looks.querySelectorAll('[data-look]')];
    buttons.forEach(b => {
      const src = `img/looks/${b.dataset.look}.webp`;
      b.addEventListener('pointerenter', () => { new Image().src = src; });
      b.addEventListener('click', () => {
        buttons.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
        picture.src = src;
        picture.alt = `The ${b.textContent} look during a print.`;
        say.textContent = b.dataset.say;
      });
    });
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

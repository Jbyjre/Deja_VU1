/* The product page's own script: things answer when they are pointed at, focused or pressed. Nothing runs on scroll.
   film.js plays the film; benchmark/data.js holds the bench readings. */
(() => {
  'use strict';
  const all = (q, root = document) => [...root.querySelectorAll(q)];
  const $ = id => document.getElementById(id);
  const mouse = e => e.pointerType === 'mouse';

  /* The film's parts: pointing at a small picture shows it large where the film will play. */
  const peek = document.querySelector('.film-peek');
  const words = document.querySelector('[data-film-words]');
  const clock = document.querySelector('[data-film-clock]');
  const said = words && [words.textContent, clock.textContent];
  const part = b => {
    if (!peek || !peek.isConnected) return;
    if (b) {
      peek.hidden = false;
      peek.src = b.querySelector('img').src;
      words.textContent = `Start at “${b.querySelector('b').textContent}”`;
      clock.textContent = b.querySelector('i').textContent;
    } else [words.textContent, clock.textContent] = said;
    peek.classList.toggle('is-on', !!b);
  };
  all('[data-film-at]').forEach(b => {
    b.addEventListener('pointerenter', e => mouse(e) && part(b));
    b.addEventListener('focus', () => part(b));
    b.addEventListener('pointerleave', () => part(null));
    b.addEventListener('blur', () => part(null));
  });

  /* The printer photo: a circle opens a card. A mouse opens it by resting there; a press keeps it open. */
  const point = $('point');
  if (point) {
    const spots = all('.spot', point);
    let kept = null;
    let timer = 0;
    const show = key => spots.forEach(s => {
      const on = s.dataset.spot === key;
      s.classList.toggle('is-open', on);
      s.setAttribute('aria-expanded', String(on));
      $(`peek-${s.dataset.spot}`).hidden = !on;
    });
    const later = (key, wait) => {
      clearTimeout(timer);
      timer = setTimeout(() => show(key), wait);
    };
    spots.forEach(s => {
      const key = s.dataset.spot;
      s.addEventListener('pointerenter', e => mouse(e) && later(key, 90));
      s.addEventListener('pointerleave', e => mouse(e) && later(kept, 350));
      s.addEventListener('click', () => {
        clearTimeout(timer);
        kept = kept === key ? null : key;
        show(kept);
      });
      const card = $(`peek-${key}`);
      card.addEventListener('pointerenter', () => clearTimeout(timer));
      card.addEventListener('pointerleave', e => mouse(e) && later(kept, 350));
    });
    document.addEventListener('keydown', e => {
      if (e.key !== 'Escape') return;
      kept = null;
      show(null);
    });
  }

  /* A list beside a picture: the line pointed at changes the picture. */
  all('[data-swap]').forEach(box => {
    const picture = box.querySelector('.swap-pic img');
    const say = box.querySelector('.swap-pic p');
    const lines = all('[data-pic]', box);
    let timer = 0;
    const pick = b => {
      lines.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      if (picture.getAttribute('src') !== b.dataset.pic) picture.src = b.dataset.pic;
      picture.alt = b.dataset.alt;
      say.textContent = b.dataset.say;
    };
    lines.forEach(b => {
      b.addEventListener('pointerenter', e => {
        if (!mouse(e)) return;
        new Image().src = b.dataset.pic;            // on its way while the pointer settles
        clearTimeout(timer);
        timer = setTimeout(() => pick(b), 70);
      });
      b.addEventListener('pointerleave', () => clearTimeout(timer));
      b.addEventListener('click', () => pick(b));
      b.addEventListener('focus', () => b.matches(':focus-visible') && pick(b));
    });
    pick(lines.find(b => b.getAttribute('aria-pressed') === 'true') || lines[0]);
  });

  /* The camera picture under a glass. Without a mouse the glass sits on the strand. */
  const glass = $('glass');
  if (glass) {
    const lens = $('lens');
    const picture = glass.querySelector('img');
    const ZOOM = 2.6;
    const STRAND = [0.52, 0.61];
    const place = (x, y) => {                        // x and y in the box; the picture covers it, cut at the sides
      const b = glass.getBoundingClientRect();
      const scale = Math.max(b.width / picture.naturalWidth, b.height / picture.naturalHeight);
      const w = picture.naturalWidth * scale;
      const h = picture.naturalHeight * scale;
      const left = (b.width - w) * 0.6;
      const top = (b.height - h) * 0.5;
      const px = x === undefined ? left + w * STRAND[0] : x;
      const py = y === undefined ? top + h * STRAND[1] : y;
      lens.hidden = false;
      const half = lens.clientWidth / 2;
      lens.style.left = `${px}px`;
      lens.style.top = `${py}px`;
      lens.style.backgroundImage = `url("${picture.currentSrc || picture.src}")`;
      lens.style.backgroundSize = `${w * ZOOM}px ${h * ZOOM}px`;
      lens.style.backgroundPosition = `${half - (px - left) * ZOOM}px ${half - (py - top) * ZOOM}px`;
    };
    const rest = () => picture.naturalWidth && place();
    const follow = e => {
      const b = glass.getBoundingClientRect();
      if (picture.naturalWidth) place(e.clientX - b.left, e.clientY - b.top);
    };
    glass.addEventListener('pointermove', follow);
    glass.addEventListener('pointerdown', follow);
    glass.addEventListener('pointerleave', e => mouse(e) && (lens.hidden = true));
    if (matchMedia('(hover: none)').matches) {
      if (picture.complete) rest();
      picture.addEventListener('load', rest);
      addEventListener('resize', rest);
    }
  }

  /* Two screens in one frame. */
  all('.wipe input').forEach(input => {
    const set = () => input.parentElement.style.setProperty('--x', `${input.value}%`);
    input.addEventListener('input', set);
    set();
  });

  /* Load a spool: the maker's colour of the one the file wants, against the sensor's reading of the one picked. */
  const bench = window.BENCHMARK;
  if (bench && $('tryit')) {
    const SHOWN = ['R5', 'M7', 'M5', 'R7', 'R8', 'R4', 'M8', 'R1', 'M4', 'M2', 'L1'];
    const spool = new Map(bench.spools.map(s => [s.id, s]));
    const plain = s => s.name.replace(/\s*\((closest|probably)[^)]*\)/, '').replace(/^(Hyper PLA|Prusa) /, '');
    const shown = SHOWN.filter(id => spool.has(id));
    const last = s => s.reads[s.reads.length - 1];
    let want = 'M8';
    let loaded = 'R4';
    const draw = id => {
      const asked = spool.get(want);
      const read = last(spool.get(id));
      const off = read.d_after[bench.order.indexOf(want)];
      const [match, close] = bench.limits.after;
      const same = id === want;
      $('ty-want').style.background = $('ty-asked').style.background = asked.hex;
      $('ty-want-name').textContent = plain(asked);
      $('ty-saw').style.background = read.after;
      const say = $('ty-say');
      const [head, tail, colour] = off <= match
        ? same ? ['Right spool.', 'Print it.', '#1d7a3a'] : ['Looks right.', `It’s fooled: that is ${plain(spool.get(id))}.`, '#8a5a00']
        : off <= close ? ['Close. Have a look.', same ? 'It is the right one, and the app asks you to check.' : 'The app asks you to check before you start.', '#8a5a00']
          : ['Wrong spool.', 'You’d hear about it before the print starts.', '#c0271c'];
      say.style.setProperty('--v', colour);
      say.replaceChildren(Object.assign(document.createElement('b'), { textContent: head }), `${tail} Colour difference ${off.toFixed(1)}; under ${match} is a match.`);
      all('button', $('ty-reels')).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id === loaded)));
    };
    shown.forEach(id => {
      const b = document.createElement('button');
      const s = spool.get(id);
      b.type = 'button';
      b.dataset.id = id;
      b.title = `${s.brand} ${plain(s)}`;
      b.setAttribute('aria-label', `Load ${s.brand} ${plain(s)}`);
      b.style.setProperty('--c', s.hex);
      b.addEventListener('pointerenter', e => mouse(e) && draw(id));
      b.addEventListener('click', () => {
        loaded = id;
        draw(id);
      });
      $('ty-reels').append(b);
    });
    $('ty-reels').addEventListener('pointerleave', () => draw(loaded));
    $('ty-next').addEventListener('click', () => {
      want = shown[(shown.indexOf(want) + 3) % shown.length];
      draw(loaded);
    });
    draw(loaded);
  }
})();

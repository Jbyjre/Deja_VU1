/* The product page's little film engine. A scene is a function of time, so it can be played, paused, stepped and checked frame by frame.
 *   Show.make(host, { beats, draw, onEnd })   beats: [{ at, hold, say }], seconds. `say` is the line above the picture, `hold` a moment that shows the beat finished.
 * Nothing plays before a press. With "reduce motion" on, a show is a row of stills that change by themselves and can be stepped. */
window.Show = (() => {
  'use strict';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v)),
    lerp = (a, b, u) => a + (b - a) * u;
  const EASE = {
    lin: u => u,
    out: u => 1 - (1 - u) ** 3,
    in: u => u ** 3,
    io: u => (u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2),
    soft: u => 1 - (1 - u) ** 5,
    back: u => 1 + 2.1 * (u - 1) ** 3 + 1.1 * (u - 1) ** 2
  };
  const ramp = (t, a, b, e = 'out') => EASE[e](clamp((t - a) / (b - a)));

  /* The value at t of a list of [time, value or values], eased from one to the next. */
  const keys = (t, list, e = 'io') => {
    if (t <= list[0][0]) return list[0][1];
    for (let i = 1; i < list.length; i++) {
      const [t1, v1, own] = list[i],
        [t0, v0] = list[i - 1];
      if (t < t1) {
        const u = EASE[own || e]((t - t0) / (t1 - t0));
        return Array.isArray(v1) ? v1.map((v, k) => lerp(v0[k], v, u)) : lerp(v0, v1, u);
      }
    }

    return list[list.length - 1][1];
  };

  /* Where an element is: x and y in % of itself, s its size, r its turn, o how much of it shows. Written only when it changed. */
  function put(el, { x = 0, y = 0, s = 1, r = 0, o = 1 }) {
    const tf =
        x || y || s !== 1 || r
          ? `translate(${x.toFixed(2)}%, ${y.toFixed(2)}%) scale(${s.toFixed(4)})${r ? ` rotate(${r.toFixed(2)}deg)` : ''}`
          : 'none',
      op = o >= 1 ? '1' : o <= 0.001 ? '0' : o.toFixed(3);
    if (el._tf !== tf) {
      el._tf = tf;
      el.style.transform = tf;
    }
    if (el._op !== op) {
      el._op = op;
      el.style.opacity = op;
      el.style.visibility = op === '0' ? 'hidden' : 'visible';
    }
  }

  /* Moves a picture that fills its frame so that the box [left, top, width, height], in % of it, fills the frame instead. */
  function look(el, [x, y, w, h], max = 6) {
    const k = clamp(Math.min(100 / w, 100 / h), 1, max),
      go = (at, size) => clamp(50 - (at + size / 2) * k, 100 - 100 * k, 0),
      tf = `translate(${go(x, w).toFixed(3)}%, ${go(y, h).toFixed(3)}%) scale(${k.toFixed(4)})`;

    if (el._tf !== tf) {
      el._tf = tf;
      el.style.transformOrigin = '0 0';
      el.style.transform = tf;
    }
  }

  /* Text that arrives a letter at a time, without the box growing: the rest is there and clear. */
  function type(el, text, u) {
    const n = Math.round(text.length * clamp(u));
    if (el._n === n && el._text === text) return;
    el._n = n;
    el._text = text;
    const rest = document.createElement('span');
    rest.className = 'unsaid';
    rest.textContent = text.slice(n);
    el.replaceChildren(text.slice(0, n), rest);
  }

  function make(host, scene) {
    const beats = scene.beats,
      length = scene.length;
    let t = 0,
      last = 0,
      raf = 0,
      playing = false,
      beat = -1;

    const beatAt = time => {
      let i = 0;
      while (i + 1 < beats.length && time >= beats[i + 1].at) i++;
      return i;
    };

    function draw() {
      const i = beatAt(t);
      if (i !== beat) {
        beat = i;
        if (scene.onBeat) scene.onBeat(i, beats[i]);
      }
      scene.draw(
        still ? (beats[i].hold ?? (beats[i + 1] ? beats[i + 1].at - 0.05 : length)) : t,
        i
      );
      if (scene.onTime) scene.onTime(t, i);
    }

    function tick(now) {
      if (!playing) return;
      t = Math.min(length, t + Math.min(0.1, (now - last) / 1000));
      last = now;
      draw();
      if (t >= length) {
        stop();
        host.classList.add('is-done');
        if (scene.onEnd) scene.onEnd();
        return;
      }

      raf = requestAnimationFrame(tick);
    }

    function stop() {
      playing = false;
      cancelAnimationFrame(raf);
      host.classList.remove('is-playing');
      if (scene.onState) scene.onState(false, t >= length);
    }

    const api = {
      play(from) {
        if (from !== undefined) t = from;
        else if (t >= length) t = 0;
        host.classList.remove('is-done');
        host.classList.add('is-playing', 'is-begun');
        if (playing) return api;
        playing = true;
        last = performance.now();
        if (scene.onState) scene.onState(true, false);
        draw();
        raf = requestAnimationFrame(tick);
        return api;
      },
      pause: stop,
      toggle() {
        if (playing) stop();
        else api.play();
      },
      seek(time) {
        t = clamp(time, 0, length);
        draw();
      },
      get time() {
        return t;
      },
      get playing() {
        return playing;
      },
      get beat() {
        return beat;
      },
      length,
      beats
    };

    host.show = api; // the page's checks step through a show with this

    return api;
  }

  const ICON = {
    play: 'M8 5.2v13.6L19 12z',
    pause: 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z',
    again: 'M12 5a7 7 0 1 1-6.7 9h2.2A5 5 0 1 0 12 7v3.4L6.8 6 12 1.6z'
  };
  const icon = name =>
    `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[name]}" fill="currentColor"/></svg>`;

  /* A show in a frame of its own: the line on top, the picture under it, one button, and a mark per beat to step to it.
   *   box: .show > .show-view (the picture). Adds .show-line and .show-bar. */
  function frame(box, scene, { start = 'Show me', done = 'Play it again' } = {}) {
    const view = box.querySelector('.show-view'),
      line = box.querySelector('.show-line');
    const bar = document.createElement('div');

    bar.className = 'show-bar';
    bar.innerHTML = `<button type="button" class="btn show-play">${icon('play')}<span>${start}</span></button><div class="show-marks">${scene.beats.map((b, i) => `<button type="button" data-beat="${i}" aria-label="Step ${i + 1} of ${scene.beats.length}"><i></i></button>`).join('')}</div>`;
    view.after(bar);
    const button = bar.querySelector('.show-play'),
      marks = [...bar.querySelectorAll('[data-beat]')],
      first = line.textContent;
    let label = '';

    const word = (name, text) => {
      if (label !== text) {
        label = text;
        button.innerHTML = `${icon(name)}<span>${text}</span>`;
      }
    };

    const show = make(box, {
      ...scene,
      onBeat(i, b) {
        line.textContent = b.say;
        if (scene.onBeat) scene.onBeat(i, b);
      },
      onTime(t, i) {
        marks.forEach((m, k) => {
          const end = scene.beats[k + 1] ? scene.beats[k + 1].at : scene.length,
            u = clamp((t - scene.beats[k].at) / (end - scene.beats[k].at));
          m.firstChild.style.transform = `scaleX(${u.toFixed(3)})`;
          m.toggleAttribute('aria-current', k === i);
        });

        if (scene.onTime) scene.onTime(t, i);
      },
      onState(on, over) {
        word(on ? 'pause' : over ? 'again' : 'play', on ? 'Pause' : over ? done : 'Go on');
        if (scene.onState) scene.onState(on, over);
      }
    });

    button.addEventListener('click', () => show.toggle());
    view.addEventListener('click', e => {
      if (!box.classList.contains('is-begun') && !e.target.closest('button, a')) show.play();
    });
    bar.querySelector('.show-marks').addEventListener('click', e => {
      const m = e.target.closest('[data-beat]');
      if (m) show.play(scene.beats[+m.dataset.beat].at);
    });
    if (scene.rest) scene.rest();
    else scene.draw(0, 0);
    line.textContent = first;

    return show;
  }

  return { make, frame, icon, still, clamp, lerp, ramp, keys, put, look, type };
})();

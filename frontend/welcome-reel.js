/* The four cards at the top of the product page. Pressing one opens a stage over the page and plays that feature, and the next one follows by itself, so one press
 * shows all four in about forty seconds. Each scene is a function of time (welcome-motion.js). Escape, the cross or a press beside it closes it. */
(() => {
  'use strict';
  const doors = [...document.querySelectorAll('[data-reel]')];
  if (!doors.length) return;
  const { clamp, lerp, ramp, keys, put, look, still, icon } = Show;
  const $ = (sel, root) => root.querySelector(sel),
    all = (sel, root) => [...root.querySelectorAll(sel)];
  const pic = name => `img/${name}`;

  const SCENES = {
    checker: {
      name: 'Colour checker',
      length: 10.4,
      beats: [
        { at: 0, hold: 2.6, say: 'A small sensor on the side of the printer.' },
        { at: 2.8, hold: 6.4, say: 'It looks at the plastic, so the brand doesn’t matter.' },
        { at: 6.9, hold: 10.2, say: 'The wrong spool gets caught before you print.' }
      ],
      html: `<div class="cut a"><div class="fill zoom"><img class="fill" src="${pic('u1-checker-wired.jpg')}" alt="The colour checker on the side of a U1"></div></div><div class="cut b lab"></div><div class="cut c app-side"></div>`,
      build(root) {
        const inside = Lab.lab($('.b', root));
        $('.c', root).innerHTML = Lab.gate();
        const gate = $('.gate', root),
          parts = [...all('.pairs div', gate), $('p', gate)];

        return t => {
          look(
            $('.zoom', root),
            keys(
              t,
              [
                [0, [0, 0, 100, 100]],
                [3, [18, 16, 34, 34]]
              ],
              'io'
            )
          );
          put($('.a', root), { o: 1 });
          put($('.b', root), { o: ramp(t, 2.6, 3.1) });
          if (t > 2.4 && t < 7.4)
            inside.put(t, { on: ramp(t, 2.9, 3.4), split: ramp(t, 3.3, 5.6, 'lin'), run: t * 40 });
          put($('.c', root), { o: ramp(t, 6.7, 7.2) });
          put(gate, {
            y: 12 * (1 - ramp(t, 6.8, 7.6, 'soft')),
            s: 0.82 + 0.06 * ramp(t, 6.8, 7.6, 'soft')
          });
          parts.forEach((p, i) =>
            put(p, {
              y: 16 * (1 - ramp(t, 7.2 + i * 0.5, 7.7 + i * 0.5)),
              o: ramp(t, 7.2 + i * 0.5, 7.6 + i * 0.5)
            })
          );
        };
      }
    },
    ai: {
      name: 'Your own AI',
      length: 11.4,
      beats: [
        { at: 0, hold: 3.6, say: 'It watches the print and tells you what it sees.' },
        { at: 4, hold: 7.4, say: 'It makes the part you ask for.' },
        { at: 7.8, hold: 11.2, say: 'It even changes the app for you.' }
      ],
      html: `<div class="cut a"><div class="fill zoom"><img class="fill" src="${pic('u1-strand.jpg')}" alt="A red and yellow duck being printed, seen by the U1’s camera"></div><p class="r-note"><img src="img/logos/claude-colour.svg" alt="">There’s a thin strand of filament on the front of the duck. The rest looks fine.</p></div>
        <div class="cut b r-pale"><canvas class="fill"></canvas><p class="r-ask">Design a phone stand with a slot for the charging cable.</p></div>
        <div class="cut c"><img class="fill" src="${pic('own-plain.webp')}" alt="The app in blue"><img class="fill own-orange" src="${pic('own-orange.webp')}" alt=""><p class="r-ask r-right">Make it orange, and add a card with my four heads.</p><div class="r-card"><b>My heads</b>${[
          ['#f07a35', '186 °C'],
          ['#17191d', '184 °C'],
          ['#3d82f6', '33 °C'],
          ['#f4f4f2', '33 °C']
        ]
          .map(
            ([c, d], i) => `<p><i style="background:${c}"></i>Head ${i + 1}<span>${d}</span></p>`
          )
          .join('')}</div></div>`,
      build(root) {
        const canvas = $('canvas', root),
          stand = window.Stand && Stand.mount(canvas),
          [ask1, ask2] = all('.r-ask', root),
          orange = $('.own-orange', root);
        if (!stand)
          canvas.replaceWith(
            Object.assign(document.createElement('img'), {
              className: 'fill',
              src: pic('ai-part.jpg'),
              alt: 'A phone stand the AI made'
            })
          );

        return t => {
          const near =
            root.clientWidth < 600
              ? [
                  [24, 27, 62, 66],
                  [26, 30, 58, 60]
                ]
              : [
                  [30, 30, 46, 48],
                  [33, 34, 42, 44]
                ]; // a phone's stage already crops the sides
          look(
            $('.zoom', root),
            keys(
              t,
              [
                [0, [0, 0, 100, 100]],
                [0.5, [0, 0, 100, 100]],
                [2.2, near[0]],
                [4.4, near[1]]
              ],
              'io'
            )
          );
          put($('.r-note', root), {
            y: 30 * (1 - ramp(t, 1.9, 2.5, 'soft')),
            o: ramp(t, 1.9, 2.3)
          });
          put($('.b', root), { o: ramp(t, 3.9, 4.3) });
          if (stand && t > 3.7 && t < 8.4) {
            stand.state.built = ramp(t, 4.5, 6.9, 'lin');
            stand.state.yaw = -1.35 + (t - 4) * 0.34;
            stand.state.pitch = 0.36;
            stand.draw();
          }

          put(ask1, { y: 30 * (1 - ramp(t, 4, 4.5)), o: ramp(t, 4, 4.4) });
          put($('.c', root), { o: ramp(t, 7.7, 8.1) });
          put(ask2, { y: 30 * (1 - ramp(t, 7.9, 8.4)), o: ramp(t, 7.9, 8.3) });
          orange.style.setProperty('--ox', '30%');
          orange.style.setProperty('--oy', '20%');
          orange.style.setProperty('--r', `${(ramp(t, 8.8, 9.8, 'io') * 150).toFixed(1)}%`);
          const u = ramp(t, 9.4, 10.3, 'soft');

          put($('.r-card', root), {
            x: 40 * (1 - u),
            y: 30 * (1 - u),
            s: 1.12 - 0.12 * u,
            r: 4 * (1 - u),
            o: ramp(t, 9.4, 9.7)
          });
        };
      }
    },
    screen: {
      name: 'Custom UI',
      length: 11.6,
      beats: [
        { at: 0, hold: 3.4, say: 'The U1’s own touchscreen, redone.' },
        { at: 3.6, hold: 7, say: 'Pick a look, or make your own.' },
        { at: 7.4, hold: 11.4, say: 'It plays videos too. I filmed this one on my U1.' }
      ],
      html: `<div class="cut a r-pale"><div class="glassy one">${['home', 'files', 'spool', 'trouble'].map(n => `<img class="fill" src="img/reel/${n}.webp" alt="">`).join('')}</div></div>
        <div class="cut b r-pale"><div class="r-looks">${['enhanced', 'halo', 'daylight', 'timer', 'my-ember', 'big', 'dashboard', 'dots', 'my-neon', 'my-sunset', 'my-sky', 'contrast'].map(n => `<div class="glassy"><img src="img/looks/${n}.webp" alt=""></div>`).join('')}</div></div>
        <div class="cut c r-dark"><video class="fill" poster="demo/u1-video.webp" loop></video></div>`,
      build(root) {
        const pages = all('.one img', root),
          tiles = all('.r-looks .glassy', root),
          video = $('video', root);
        Film.clip(video, 'demo/u1-video.mp4');

        return (t, i, on) => {
          put($('.a', root), { o: 1 });
          put($('.one', root), { s: lerp(0.9, 1.03, ramp(t, 0, 4, 'out')) });
          pages.forEach((p, k) => {
            const at = k * 0.95;
            put(p, {
              x: k ? 100 * (1 - ramp(t, at, at + 0.42, 'soft')) : 0,
              o: k ? (t > at ? 1 : 0) : 1
            });
          });

          put($('.b', root), { o: ramp(t, 3.5, 3.9) });
          put($('.r-looks', root), { y: lerp(4, -5, ramp(t, 3.5, 7.8, 'lin')) });
          tiles.forEach((d, k) => {
            const at = 3.6 + ((k * 5) % 12) * 0.07;
            put(d, { s: 0.7 + 0.3 * ramp(t, at, at + 0.55, 'back'), o: ramp(t, at, at + 0.25) });
          });
          put($('.c', root), { o: ramp(t, 7.3, 7.7) });
          put(video, { s: lerp(1.08, 1, ramp(t, 7.3, 11, 'out')) });
          if (on && t > 7 && !still) {
            if (video.paused) video.play().catch(() => {});
          } else if (!video.paused) video.pause();
        };
      }
    },
    slicer: {
      name: 'Bundled slicer',
      length: 11.2,
      beats: [
        { at: 0, hold: 2, say: 'Bring in a model and turn it any way you like.' },
        { at: 2.2, hold: 7, say: 'Slice it and look through every layer.' },
        { at: 7.7, hold: 11, say: 'It checks the file against your printer, and then you print.' }
      ],
      html: `<div class="cut a"><video class="fill" poster="media/slicer.webp"></video></div><div class="cut b"><div class="fill zoom"><img class="fill" src="${pic('slicer-confirm.jpg')}" alt="The Confirm print window: Everything checks out"></div></div>`,
      build(root) {
        const video = $('video', root);
        Film.clip(
          video,
          video.canPlayType('video/mp4; codecs="avc1.640028"')
            ? 'media/slicer.mp4'
            : 'media/slicer.webm'
        );

        return (t, i, on) => {
          put($('.a', root), { o: 1 });
          const at = Math.min(t, 7.55);

          if (on && t < 7.5 && !still) {
            if (video.paused) video.play().catch(() => {});
            if (Math.abs(video.currentTime - at) > 0.4) video.currentTime = at;
          } else {
            if (!video.paused) video.pause();
            if (Math.abs(video.currentTime - at) > 0.08 && video.readyState) video.currentTime = at;
          }

          put($('.b', root), { o: ramp(t, 7.6, 8) });
          look(
            $('.zoom', root),
            keys(
              t,
              [
                [7.6, [0, 0, 100, 100]],
                [8.2, [0, 0, 100, 100]],
                [10.2, root.clientWidth < 600 ? [2, 2, 96, 96] : [22, 12, 56, 56]]
              ],
              'io'
            )
          );
        };
      }
    }
  };
  const ORDER = Object.keys(SCENES);

  let box = null,
    now = null,
    show = null,
    built = {};

  function make() {
    box = document.createElement('dialog');
    box.className = 'reel';
    box.setAttribute('aria-label', 'The four big features');
    box.innerHTML = `<div class="reel-top"><div class="reel-tabs" role="tablist" aria-label="The four features">${ORDER.map(id => `<button type="button" role="tab" data-scene="${id}" aria-selected="false">${SCENES[id].name}<i></i></button>`).join('')}</div><button type="button" class="reel-x" aria-label="Close">&times;</button></div>
      <p class="reel-line" role="status"></p><div class="reel-stage">${ORDER.map(id => `<div class="rs" data-rs="${id}"></div>`).join('')}</div>
      <div class="reel-foot"><button type="button" class="btn reel-play"></button><button type="button" class="btn reel-next"></button></div>`;
    document.body.append(box);
    box.addEventListener('click', e => {
      const tab = e.target.closest('[data-scene]');
      if (tab) play(tab.dataset.scene);
      else if (e.target === box || e.target.closest('.reel-x')) box.close();
      else if (e.target.closest('.reel-play')) show.toggle();
      else if (e.target.closest('.reel-next')) {
        const n = ORDER[ORDER.indexOf(now) + 1];
        if (n) play(n);
        else box.close();
      }
    });

    box.addEventListener('keydown', e => {
      const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (d && ORDER[ORDER.indexOf(now) + d]) {
        e.preventDefault();
        play(ORDER[ORDER.indexOf(now) + d]);
        $(`[data-scene="${now}"]`, box).focus();
      }
    });

    box.addEventListener('close', () => {
      if (box.open) return;
      if (show) show.pause();
      all('video', box).forEach(v => v.pause());
    });
  }

  const buttons = (on, over) => {
    const last = now === ORDER[ORDER.length - 1];
    $('.reel-play', box).innerHTML = on
      ? `${icon('pause')}Pause`
      : over
        ? `${icon('again')}Play it again`
        : `${icon('play')}Go on`;
    $('.reel-next', box).textContent = last
      ? 'Done'
      : `Next: ${SCENES[ORDER[ORDER.indexOf(now) + 1]].name}`;
  };

  function play(id) {
    if (show) show.pause();
    all('video', box).forEach(v => v.pause());
    now = id;
    const scene = SCENES[id],
      root = $(`[data-rs="${id}"]`, box),
      k = ORDER.indexOf(id),
      tabs = all('[data-scene]', box);

    if (!built[id]) {
      root.innerHTML = scene.html;
      built[id] = scene.build(root);
    }
    all('.rs', box).forEach(r => {
      r.style.opacity = r === root ? '1' : '0';
      r.style.visibility = r === root ? 'visible' : 'hidden';
    });
    tabs.forEach((b, i) => {
      b.setAttribute('aria-selected', String(i === k));
      b.tabIndex = i === k ? 0 : -1;
      b.style.setProperty('--u', i < k ? 1 : 0);
    });
    show = Show.make(box, {
      beats: scene.beats,
      length: scene.length,
      draw(t, i) {
        built[id](t, i, show && show.playing);
      },
      onBeat(i, b) {
        $('.reel-line', box).textContent = b.say;
      },
      onTime(t) {
        tabs[k].style.setProperty('--u', clamp(t / scene.length).toFixed(3));
      },
      onState: buttons,
      onEnd() {
        const next = ORDER[k + 1];
        if (next && box.open) play(next);
      }
    });

    show.play(0);
  }

  function open(id, door) {
    if (!box) make();
    const from = $('img', door).getBoundingClientRect();

    box.showModal();
    play(id);
    $(`[data-scene="${id}"]`, box).focus({ preventScroll: true });
    if (still) return;

    // The card grows into the stage.
    const to = box.getBoundingClientRect(),
      s = from.width / to.width;

    box.animate(
      [
        {
          transform: `translate(${from.left + from.width / 2 - to.left - to.width / 2}px, ${from.top + from.height / 2 - to.top - to.height / 2}px) scale(${s})`,
          opacity: 0.3
        },
        { opacity: 1, offset: 0.5 },
        { transform: 'none', opacity: 1 }
      ],
      { duration: 420, easing: 'cubic-bezier(.2, .9, .2, 1)' }
    );
  }

  for (const door of doors) {
    $('b', door).insertAdjacentHTML('beforeend', icon('play'));
    door.addEventListener('click', () => open(door.dataset.reel, door));
  }
  window.Reel = {
    open: id =>
      open(
        id,
        doors.find(d => d.dataset.reel === id)
      ),
    seek: t => {
      show.pause();
      show.seek(t);
    },
    get scene() {
      return now;
    },
    get show() {
      return show;
    }
  }; // the page's checks step through it
})();

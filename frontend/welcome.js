// The product page's printer screen and its tour, the glass highlight, the
// install line for each system and the Copy buttons. welcome-parts.js has the
// other shows, welcome-reel.js the four cards, film.js the film.
(() => {
  'use strict';

  // The printer's screen (demo-screen.js), loaded when the section comes near.
  // "Show me around" goes through its pages; pressing the screen or a look
  // stops that.
  const looks = document.getElementById('looks');

  if (looks) {
    const panel = looks.querySelector('.panel'),
      picture = panel.querySelector('img'),
      wall = [...document.querySelectorAll('[data-look]')];
    const { ramp, clamp } = Show;
    let screen = null,
      film = null,
      ready = null;
    const mark = id =>
      wall.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.look === id)));
    const nameOf = id => wall.find(b => b.dataset.look === id).textContent.trim();

    // A look as a picture over the screen: the ones somebody designed exist
    // only as that.
    const cover = id => {
      picture.src = `img/looks/${id}.webp`;
      picture.alt = `The ${nameOf(id)} look during a print.`;
      picture.hidden = false;
      mark(id);
    };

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
        loop: true
      }));

      video.setAttribute(
        'aria-label',
        'A U1 playing Snapmaker’s Toolhead Swapping Anomaly video on its own screen'
      );
      panel.append(video);
      Film.clip(video, 'demo/u1-video.mp4')
        .then(() => video.play())
        .catch(() => {
          video.controls = true;
        });
    };

    const load = () =>
      ready ||
      (ready = new Promise(done => {
        const style = Object.assign(document.createElement('link'), {
            rel: 'stylesheet',
            href: 'demo-screen.css'
          }),
          script = Object.assign(document.createElement('script'), { src: 'demo-screen.js' });

        script.onload = () => {
          const host = document.createElement('div');
          panel.append(host);
          screen = window.DemoScreen.mount(host, { look: 'dashboard' });
          host.addEventListener('ds-look', e => {
            if (film) return;
            if (!tour.playing) mark(e.detail);
            if (!tour.playing || tour.beat < 7) picture.hidden = true;
            done();
          });
        };

        document.head.append(style, script);
      }));

    const go = async (name, start) => {
      endFilm();
      await load();
      if (start) await screen.start(start);
      else await screen.open(name);
      picture.hidden = true;
    };

    // the tour
    const tap = Object.assign(document.createElement('span'), { className: 'tap' });

    panel.append(tap);
    const order = [
      'enhanced',
      'halo',
      'daylight',
      'timer',
      'big',
      'twin',
      'dots',
      'night',
      'contrast',
      'my-ember',
      'my-neon',
      'my-sunset',
      'my-sky',
      'my-carbon',
      'dashboard'
    ];
    const beats = [
      {
        at: 0,
        say: 'This is a print. You see how far it is, what’s hot and how long it still takes.',
        run: () => go('', 'printing')
      },
      {
        at: 3.4,
        tap: 'Stop the print',
        say: 'If you press Stop it asks first, so a finger in the wrong place doesn’t end the print.'
      },
      {
        at: 6.8,
        tap: 'Go to files',
        say: 'Your files are on it, so you can start one without the computer.'
      },
      {
        at: 9.8,
        tap: 'Filament of a head',
        say: 'Press a head and it tells you which spool is in it.'
      },
      { at: 12.6, tap: 'temps open', say: 'You can heat any head or the bed from here.' },
      {
        at: 15.6,
        say: 'When something goes wrong, it says what happened and what to do about it.',
        run: () => go('', 'trouble')
      },
      {
        at: 19.6,
        say: 'It can play Snapmaker’s repair video while you fix it, or any YouTube link you send it. I filmed this one on my U1.',
        run: playFilm
      },
      {
        at: 25.6,
        say: 'And you pick how it looks.',
        run: () => {
          endFilm();
          screen.start('printing');
        }
      }
    ];
    let spot = null,
      shown = '';
    const tour = Show.frame(
      looks,
      {
        beats,
        length: 31.8,
        rest() {},
        onBeat(i, b) {
          spot = null;
          shown = '';
          if (i < 7 && !picture.hidden && screen) picture.hidden = true;
          if (b.run) b.run();
          else go(b.tap);
        },
        draw(t, i) {
          // The button that leads to the next page lights up, as it does under
          // a finger, just before the page opens.
          const next = beats[i + 1],
            u = next && next.tap && screen ? clamp((t - next.at + 0.75) / 0.75) : 0;
          if (u > 0 && !spot) spot = screen.where(next.tap);
          if (u > 0 && spot)
            ['left', 'top', 'width', 'height'].forEach((side, n) => {
              tap.style[side] = `${spot[n]}%`;
            });
          tap.style.opacity =
            u > 0 && spot ? String(Math.min(1, u * 3) * (1 - ramp(u, 0.85, 1))) : '0';
          if (i === 7) {
            const id = order[Math.min(order.length - 1, Math.floor((t - 25.8) / 0.4))] || order[0];
            if (id !== shown) {
              shown = id;
              cover(id);
            }
          }
        },
        onEnd() {
          looks.querySelector('.show-line').textContent =
            'Your turn. Press the screen, or pick a look below.';
          endFilm();
          picture.hidden = true;
          mark('dashboard');
          if (screen) screen.look('dashboard');
        }
      },
      { start: 'Show me around', done: 'Show me again' }
    );

    panel.addEventListener('pointerdown', () => {
      if (tour.playing && !film) tour.pause();
    });

    // Starts once most of the screen is in view, waits when it leaves and goes
    // on when it comes back. After a press on the screen, a look or the
    // buttons it no longer starts on its own.
    let mine = true,
      waiting = false;

    const theirs = () => {
      mine = false;
    };

    panel.addEventListener('pointerdown', theirs);
    looks.querySelector('.show-bar').addEventListener('click', theirs);
    for (const b of wall) b.addEventListener('click', theirs);
    if (!Show.still)
      new IntersectionObserver(
        seen => {
          const part = seen[seen.length - 1].intersectionRatio;
          if (!mine) return;
          if (part >= 0.6 && (waiting || (!tour.playing && tour.time === 0))) {
            waiting = false;
            tour.play();
          } else if (part < 0.2 && tour.playing) {
            waiting = true;
            tour.pause();
          }
        },
        { threshold: [0, 0.2, 0.6] }
      ).observe(panel);

    for (const b of wall)
      b.addEventListener('click', async () => {
        if (tour.playing) tour.pause();
        endFilm();
        const id = b.dataset.look;
        looks.scrollIntoView({ block: 'nearest', behavior: Show.still ? 'auto' : 'smooth' });
        cover(id);
        if (!id.startsWith('my-')) {
          await load();
          await screen.start('printing');
          await screen.look(id);
        }
      });

    new IntersectionObserver(
      (seen, watch) => {
        if (seen.some(x => x.isIntersecting)) {
          watch.disconnect();
          load();
          wall
            .map(b => b.querySelector('img'))
            .forEach(i => {
              i.loading = 'eager';
            });
        }
      },
      { rootMargin: '500px' }
    ).observe(looks);
  }

  const glass = [...document.querySelectorAll('.glass')];

  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    let queued = false;
    addEventListener(
      'pointermove',
      e => {
        if (queued) return;
        queued = true;
        requestAnimationFrame(() => {
          queued = false;
          for (const el of glass) {
            const r = el.getBoundingClientRect();
            if (
              e.clientX < r.left - 80 ||
              e.clientX > r.right + 80 ||
              e.clientY < r.top - 80 ||
              e.clientY > r.bottom + 80
            )
              continue;

            el.style.setProperty('--mx', `${((e.clientX - r.left) / r.width) * 100}%`);
            el.style.setProperty('--my', `${((e.clientY - r.top) / r.height) * 100}%`);
          }
        });
      },
      { passive: true }
    );
  }

  // Install: this computer's line first. Without scripts all three show.
  const systems = document.getElementById('os-pick');

  if (systems) {
    const buttons = [...systems.querySelectorAll('[data-os]')],
      agent = navigator.userAgent;
    const pick = os => {
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.os === os)));
      document.querySelectorAll('.os-way').forEach(w => {
        w.hidden = w.dataset.for !== os;
      });
    };

    // An iPad says it is a Mac, but a Mac has no touchscreen.
    const handheld =
      /Android|iPhone|iPad|iPod/i.test(agent) ||
      (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);
    buttons.forEach(b => b.addEventListener('click', () => pick(b.dataset.os)));
    pick(/Mac/i.test(agent) ? 'mac' : /Linux|X11|CrOS/i.test(agent) ? 'linux' : 'win');
    systems.hidden = false;

    if (handheld) {
      pick('win');
      document.getElementById('install-phone').hidden = false;
      const send = document.getElementById('install-send'),
        url = 'https://deja-vu1.pages.dev/#install';
      send.addEventListener('click', async () => {
        try {
          if (navigator.share) await navigator.share({ title: 'Install Deja Vu1', url });
          else {
            await navigator.clipboard.writeText(url);
            send.textContent = 'Link copied';
          }
        } catch (err) {
          if (err.name !== 'AbortError') send.textContent = 'Type the address instead';
        }
      });
    }
  }

  for (const btn of document.querySelectorAll('[data-copy]')) {
    btn.addEventListener('click', async () => {
      const text = btn.dataset.copy;
      let ok = false;

      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch (err) {
        const area = Object.assign(document.createElement('textarea'), { value: text });
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        try {
          ok = document.execCommand('copy');
        } catch (e) {
          ok = false;
        }

        area.remove();
      }

      btn.textContent = ok ? 'Copied' : 'Select and copy';
      setTimeout(() => {
        btn.textContent = 'Copy';
      }, 1800);
    });
  }
})();

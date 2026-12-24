/* The product page's shows: how the colour checker works, an AI looking at a print, a part being made, the app being changed, the slicer in its frame, the wall of
 * features and the full-size pictures. Each one starts with a press, except the wall, which comes in once when somebody gets to it. */
(() => {
  'use strict';
  const { still, clamp, ramp, keys, put, look } = Show;
  const $ = (sel, root = document) => root.querySelector(sel),
    all = (sel, root = document) => [...root.querySelectorAll(sel)];
  const wait = ms => new Promise(done => setTimeout(done, still ? Math.min(ms, 60) : ms));

  const make = (tag, cls, html = '') => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    el.innerHTML = html;
    return el;
  };

  /* ---- inside the sensor's case: the strand, the light and the eight bands. The heights are real readings from the bench test (benchmark/data.js):
   *      a Prusament Royal Blue spool and an Anycubic red one, and the colour is what the sensor made of them. Used here and in the first card. ---- */
  const BANDS = {
    blue: [0.105, 0.373, 0.343, 0.105, 0, 0, 0, 0.013],
    red: [0.293, 0.018, 0.037, 0.01, 0.032, 0.43, 1.03, 1.087]
  };
  const READ = { blue: '#003e9e', red: '#f54041' },
    SPOOL = { blue: '#04518e', red: '#b94547' };
  const LIGHT = [
    '#7d4dff',
    '#4a62ff',
    '#19a5ff',
    '#19c37d',
    '#a3d92b',
    '#ffc931',
    '#ff8a2b',
    '#ff4b3e'
  ];

  function lab(root) {
    const id = `lab${Math.random().toString(36).slice(2, 7)}`;
    root.innerHTML = `<svg viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>
      <linearGradient id="${id}t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".22" stop-color="#fff" stop-opacity=".1"/><stop offset=".55" stop-color="#000" stop-opacity=".12"/><stop offset="1" stop-color="#000" stop-opacity=".66"/></linearGradient>
      <linearGradient id="${id}c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".62"/><stop offset="1" stop-color="#fff" stop-opacity=".1"/></linearGradient>
      <radialGradient id="${id}g"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".35" stop-color="#fff" stop-opacity=".32"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>
      <g class="strand"><rect x="-600" y="560" width="2400" height="150" class="a"/><rect x="0" y="560" width="0" height="150" class="b"/><g class="grain" stroke="#fff" stroke-opacity=".07" stroke-width="5">${Array.from({ length: 44 }, (_, i) => `<path d="M${-600 + i * 56} 560q14 75 0 150"/>`).join('')}</g><rect x="-600" y="560" width="2400" height="150" fill="url(#${id}t)"/></g>
      <g class="lamp"><path d="M250 96h100l150 474H100z" fill="url(#${id}c)"/><rect x="236" y="70" width="128" height="34" rx="9" fill="#fff"/><ellipse cx="300" cy="86" rx="190" ry="90" fill="url(#${id}g)"/><ellipse cx="300" cy="584" rx="230" ry="56" fill="url(#${id}g)" opacity=".8"/></g>
      <g class="rays">${LIGHT.map((c, i) => `<path d="M320 570Q${520 + i * 34} 540 ${614 + i * 66} 470" fill="none" stroke="${c}" stroke-width="4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>`).join('')}</g>
      <g class="bars">${LIGHT.map((c, i) => `<rect x="${590 + i * 66}" y="150" width="48" height="306" rx="10" fill="#fff" fill-opacity=".07"/><rect class="bar" x="${590 + i * 66}" y="150" width="48" height="306" rx="10" fill="${c}"/>`).join('')}</g></svg>`;

    // A stage that is as tall as it is wide (a phone) sees the same scene from further away.
    new ResizeObserver(() =>
      $('svg', root).setAttribute(
        'viewBox',
        root.clientWidth < root.clientHeight * 1.2 ? '80 -120 1040 1040' : '0 0 1200 800'
      )
    ).observe(root);

    const q = s => $(s, root),
      bars = all('.bar', root),
      rays = all('.rays path', root);

    return {
      put(t, o = {}) {
        const { on = 1, split = 1, from = 'blue', to = from, change = 0, run = 0 } = o,
          x = -40 + 1300 * change;
        q('.lamp').style.opacity = on.toFixed(3);
        q('.a').setAttribute('fill', SPOOL[from]);
        q('.b').setAttribute('fill', SPOOL[to]);
        q('.b').setAttribute('x', '-60');
        q('.b').setAttribute('width', Math.max(0, change ? x + 60 : 0).toFixed(1));
        q('.grain').setAttribute('transform', `translate(${((t * 46 + run) % 56).toFixed(1)} 0)`);
        const swap = ramp(change, 0.12, 0.5, 'io');

        bars.forEach((b, i) => {
          const u = ramp(split, 0.25 + i * 0.06, 0.55 + i * 0.06, 'back'),
            v =
              clamp((BANDS[from][i] + (BANDS[to][i] - BANDS[from][i]) * swap) / 1.1, 0.012, 1) * u,
            h = 306 * v;
          b.setAttribute('y', (456 - h).toFixed(1));
          b.setAttribute('height', Math.max(0, h).toFixed(1));
          b.setAttribute('rx', Math.min(10, h / 2).toFixed(1));
        });

        rays.forEach((r, i) => {
          const v = BANDS[from][i] + (BANDS[to][i] - BANDS[from][i]) * swap;
          r.setAttribute(
            'stroke-dashoffset',
            (1 - ramp(split, i * 0.03, 0.34 + i * 0.03)).toFixed(3)
          );
          r.setAttribute('stroke-opacity', (0.12 + Math.min(1, v) * 0.88).toFixed(3));
        });
      }
    };
  }

  /* The app's answer: the colour in the file beside the colour the sensor saw. */
  const gate = () =>
    `<div class="gate"><h4>Before you print</h4><div class="pairs"><div><i style="--c:${SPOOL.red}"></i><b>Red</b>Your file wants this</div><div><i style="--c:${READ.blue}"></i><b>Blue</b>The sensor saw this in head 1</div></div><p>Head 1 has the wrong colour in it. Change the spool, or print anyway.</p></div>`;

  window.Lab = { lab, gate };

  /* ---- the colour checker ---- */
  const checker = $('#show-checker');

  if (checker) {
    const view = $('.show-view', checker),
      photo = $('.ck-photo', view),
      shot = $('img', photo);
    const close = make(
      'div',
      'ck-layer ck-close',
      '<img src="img/u1-checker-sensor.jpg" width="720" height="904" loading="lazy" alt="The blue AS7341 sensor board out of its case, lit, with coloured wires, the printed lid and a green Pico W."><img src="img/u1-checker-strand.jpg" width="780" height="812" loading="lazy" alt="The black sensor case on its holder, with a strand of grey filament going in at the right.">'
    );
    const dark = make('div', 'ck-layer lab'),
      app = make('div', 'ck-layer app-side', gate());

    view.append(close, dark, app);
    const inside = lab(dark),
      [one, two] = all('img', close),
      card = $('.gate', app);

    Show.frame(
      checker,
      {
        length: 23,
        beats: [
          {
            at: 0,
            hold: 3,
            say: 'It hooks onto the side of the printer, where the filament goes in.'
          },
          {
            at: 3.6,
            hold: 6.6,
            say: 'The blue board is the sensor. It sits in a case you print yourself, and the filament runs right under it.'
          },
          {
            at: 7.8,
            hold: 12.4,
            say: 'It shines white light on the plastic and splits what comes back into eight colours. This is a blue spool of mine.'
          },
          {
            at: 13.2,
            hold: 17,
            say: 'Now a red one. Red sends back very different light, so it can tell the two apart.'
          },
          {
            at: 17.8,
            hold: 22.6,
            say: 'The app compares that with your file. If you put blue where it wants red, you know before you print.'
          }
        ],
        rest() {
          look(shot, [0, 0, 100, 100]);
        },
        draw(t) {
          put(photo, { o: 1 - ramp(t, 3.5, 4.1) });
          look(
            shot,
            keys(t, [
              [0, [0, 0, 100, 100]],
              [0.3, [0, 0, 100, 100]],
              [2.6, [17, 14, 38, 38]],
              [4.2, [22, 19, 28, 28]]
            ])
          );
          put(close, { o: ramp(t, 3.4, 4) * (1 - ramp(t, 7.6, 8.1)) });
          put(one, {
            y: 9 * (1 - ramp(t, 3.5, 4.5, 'soft')),
            s: 1 + 0.02 * ramp(t, 4, 8, 'lin'),
            o: ramp(t, 3.5, 4.1)
          });
          put(two, {
            y: 12 * (1 - ramp(t, 5, 6, 'soft')),
            s: 1 + 0.02 * ramp(t, 5, 8, 'lin'),
            o: ramp(t, 5, 5.6)
          });
          put(dark, { o: ramp(t, 7.6, 8.1) * (1 - ramp(t, 17.6, 18.1)) });
          if (t > 7.4 && t < 18.3)
            inside.put(t, {
              on: ramp(t, 8.2, 8.8),
              split: ramp(t, 8.9, 11.4, 'lin'),
              to: 'red',
              change: ramp(t, 13.4, 15.4, 'lin')
            });

          put(app, { o: ramp(t, 17.6, 18.1) });
          put(card, {
            y: 14 * (1 - ramp(t, 17.8, 18.7, 'soft')),
            s: 0.94 + 0.06 * ramp(t, 17.8, 18.7, 'soft')
          });
          const [w, l] = all('.pairs div', card),
            warn = $('p', card);

          put(w, { y: 20 * (1 - ramp(t, 18.3, 18.9)), o: ramp(t, 18.3, 18.8) });
          put(l, { y: 20 * (1 - ramp(t, 19.1, 19.7)), o: ramp(t, 19.1, 19.6) });
          put(warn, { s: 0.96 + 0.04 * ramp(t, 20.1, 20.6, 'back'), o: ramp(t, 20.1, 20.5) });
        }
      },
      { start: 'Show me how it works' }
    );
  }

  /* ---- words that arrive the way an answer does, one after another ---- */
  async function speak(box, html, alive) {
    box.innerHTML = html;
    if (still) return;
    const words = [];
    const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT),
      nodes = [];

    while (walk.nextNode()) nodes.push(walk.currentNode);
    for (const n of nodes) {
      const bit = document.createDocumentFragment();
      for (const w of n.textContent.split(/(?<=\s)/)) {
        const s = make('span', 'unsaid');
        s.textContent = w;
        bit.append(s);
        words.push(s);
      }

      n.replaceWith(bit);
    }

    for (let i = 0; i < words.length; i += 2) {
      if (!alive()) return;
      words[i].className = '';
      if (words[i + 1]) words[i + 1].className = '';
      await wait(46);
    }
  }

  /* ---- an AI looks at a print. The picture is from the U1's own camera; Claude's answers were written from it. How each one connects is from docs/ai-assistant.md. ---- */
  const ASK = {
    stop: 'Should I stop it?',
    why: 'Why did that happen?',
    next: 'How do I avoid it next time?'
  };
  const AI = {
    claude: {
      name: 'Claude',
      colour: '#d97757',
      how: 'You sign in with the Claude plan you already have, through Claude Code.',
      say: '<p>There’s a thin strand of filament hanging down the front of the duck, and a small tangle at the top where it’s printing now. The duck itself looks fine: it’s flat on the plate and the layers are even. I’d let it finish. The strand should pull off by hand.</p>',
      stop: '<p>I wouldn’t. One loose strand won’t ruin the print. I’d stop it if the tangle at the top grows, or if the duck comes loose, because then the next layers have nothing to land on.</p>',
      why: '<p>Most likely the filament is a bit damp or the nozzle a bit too hot, so it drips while the head moves. This print also swaps between red and yellow a lot, and every swap is another chance for a string.</p>',
      next: '<p>Dry the spool first, since that’s the most common cause. If it still strings, print 5 °C cooler and try something small before the next duck.</p>'
    },
    chatgpt: {
      name: 'ChatGPT',
      colour: '#10a37f',
      how: 'You press Continue with ChatGPT and sign in with the plan you already have.',
      say: '<p><b>Minor stringing, nothing urgent.</b></p><ul><li>The duck is flat on the plate</li><li>The layers look even</li><li>One loose strand runs down the front</li></ul><p>You can keep printing. Want me to look again in a few minutes?</p>',
      stop: '<p><b>No, let it run.</b> Stop it if you see:</p><ul><li>the duck moving on the plate</li><li>plastic piling up on the nozzle</li><li>loose loops where a layer should be</li></ul>',
      why: '<p><b>The two usual causes:</b></p><ol><li>Damp filament</li><li>A nozzle that’s a little too hot</li></ol><p>All the red and yellow swaps add to it, too.</p>',
      next: '<p><b>Try these in order:</b></p><ol><li>Dry the spool</li><li>Print 5 °C cooler</li><li>Run a small stringing test first</li></ol>'
    },
    gemini: {
      name: 'Gemini',
      colour: '#5b8cff',
      how: 'You paste a key from Google AI Studio.',
      say: '<p>The print is going well, with one thing to note.</p><ul><li><b>Stringing:</b> a fine strand hangs down the front of the duck.</li><li><b>Bed adhesion:</b> the duck is flat on the plate.</li><li><b>Layers:</b> even, with no shift.</li></ul><p>I recommend you <b>continue printing</b>.</p>',
      stop: '<p><b>No, there’s no need to stop.</b> The strand is on the surface and doesn’t affect how strong the print is. Check again if it grows into a tangle.</p>',
      why: '<p>Stringing happens when melted plastic leaks from the nozzle while it moves. <b>Common causes</b> are damp filament and a high nozzle temperature.</p>',
      next: '<p>To reduce stringing:</p><ul><li><b>Filament:</b> dry it before you print.</li><li><b>Temperature:</b> lower it by about 5 °C.</li></ul>'
    }
  };
  const SEEN = [
    ['The duck is standing straight', [41, 44, 30, 38]],
    ['Its edges are flat on the plate', [41, 66, 28, 18]],
    ['The block behind it is the prime tower', [17, 38, 29, 32]],
    ['A loose strand on the front', [45, 45, 13, 32], true]
  ];
  const ZOOM = 2.1; // the camera picture turns to blocks much past twice
  const watch = $('#ai-watch');

  if (watch) {
    const picture = $('.ai-view img', watch),
      say = $('.talk-say', watch),
      asks = $('.ai-ask', watch);
    let turn = 0,
      who = null;

    asks.innerHTML = Object.entries(ASK)
      .map(([id, text]) => `<button type="button" data-ask="${id}">${text}</button>`)
      .join('');
    say.innerHTML =
      '<p class="ai-how">You’ll see where it looks and what it writes back. After that you can ask it something.</p>';

    async function start(id) {
      const mine = ++turn,
        alive = () => mine === turn,
        ai = AI[id];

      who = id;
      all('[data-ai]', $('.ai-pick', watch)).forEach(b =>
        b.setAttribute('aria-pressed', String(b.dataset.ai === id))
      );
      asks.hidden = true;
      look(picture, [0, 0, 100, 100]);
      const list = make('ul', 'steps-seen');

      list.style.setProperty('--who', ai.colour);
      say.replaceChildren(list);
      for (const [text, box, odd] of SEEN) {
        const li = make('li', 'come is-now');
        li.textContent = text;
        li.firstChild.textContent = 'Looking closer…';
        list.append(li);
        look(picture, box, ZOOM);
        await wait(1150);
        if (!alive()) return;
        li.textContent = text;
        li.className = odd ? 'is-odd' : '';
        await wait(260);
        if (!alive()) return;
      }

      await wait(250);
      if (!alive()) return;
      const it = make('div', 'it come');

      it.dataset.ai = id;
      say.append(it);
      await speak(it, ai.say, alive);
      if (!alive()) return;
      say.append(make('p', 'ai-how come', `${ai.how}`));
      asks.hidden = false;
      asks.classList.add('come');
    }

    watch.addEventListener('click', async e => {
      const pick = e.target.closest('[data-ai]'),
        ask = e.target.closest('[data-ask]');
      if (pick && pick.tagName === 'BUTTON') {
        start(pick.dataset.ai);
        return;
      }
      if (!ask || !who) return;

      const mine = ++turn,
        alive = () => mine === turn,
        id = ask.dataset.ask;

      const me = make('p', 'me come'),
        it = make('div', 'it');

      me.textContent = ASK[id];
      it.dataset.ai = who;
      say.replaceChildren(me);
      look(picture, id === 'next' ? [0, 0, 100, 100] : SEEN[3][1], ZOOM);
      await wait(520);
      if (!alive()) return;
      it.classList.add('come');
      say.append(it);
      await speak(it, AI[who][id], alive);
    });
  }

  /* ---- a part being made, then to turn and to change ---- */
  const part = $('#part');

  if (part) {
    const view = $('.part-view', part),
      canvas = $('canvas', part),
      lines = $('.part-sizes', part),
      hint = $('.part-hint', part),
      say = $('.talk-say', part),
      asks = $('.part-ask', part),
      go = $('.part-go', part);
    const stand = window.Stand && Stand.mount(canvas),
      first = say.innerHTML;

    if (!stand) {
      // no 3D in this browser: the picture of the app's own AI page instead
      view.innerHTML =
        '<img src="img/ai-part.jpg" width="1920" height="1080" loading="lazy" alt="The AI page of the app: a blue phone stand in 3D with its size and weight, and the conversation that made it at the right.">';
      $('img', view).style.cssText = 'width:100%;height:100%;object-fit:cover';
      go.hidden = true;
    } else {
      const s = stand.state,
        mm = () => stand.sizes().map(v => Math.round(v));
      let raf = 0,
        seen = false,
        touched = false,
        made = false,
        grab = null,
        spin = 0,
        last = 0,
        building = 0,
        morphing = 0,
        sizes = 0,
        turn = 0;
      const WORDS = { phone: 'phone', tablet: 'tablet', back: 'back' };

      // A size line runs along the edge of the part's box that is outermost on screen, stood off it: the width and depth below, the height at the left.
      const AXES = [
        [2, 'low'],
        [0, 'low'],
        [1, 'left']
      ];

      function measure() {
        lines.style.opacity = sizes.toFixed(2);
        if (sizes <= 0) return;

        const w = canvas.clientWidth,
          h = canvas.clientHeight,
          b = stand.bounds(),
          at = p => {
            const [x, y] = stand.spot(p);
            return [x * w, y * h];
          };

        const small = w < 480,
          off = small ? 10 : 18,
          centre = at([0, 1, 2].map(i => (b.lo[i] + b.hi[i]) / 2));

        lines.setAttribute('viewBox', `0 0 ${w} ${h}`);
        lines.innerHTML = AXES.map(([axis, side]) => {
          const [i, j] = [0, 1, 2].filter(k => k !== axis);
          const edges = [
            [0, 0],
            [0, 1],
            [1, 0],
            [1, 1]
          ].map(([p, q]) =>
            [b.lo, b.hi].map(end => {
              const v = [];
              v[axis] = end[axis];
              v[i] = (p ? b.hi : b.lo)[i];
              v[j] = (q ? b.hi : b.lo)[j];
              return at(v);
            })
          );
          const score = ([a, c]) => (side === 'left' ? -(a[0] + c[0]) : a[1] + c[1]);
          const [a, c] = edges.reduce((best, e) => (score(e) > score(best) ? e : best));
          const dx = c[0] - a[0],
            dy = c[1] - a[1],
            l = Math.hypot(dx, dy) || 1;
          if (l < 34) return '';
          let nx = -dy / l,
            ny = dx / l;

          if (nx * ((a[0] + c[0]) / 2 - centre[0]) + ny * ((a[1] + c[1]) / 2 - centre[1]) < 0) {
            nx = -nx;
            ny = -ny;
          }
          const [p, q] = [a, c].map(([x, y]) => [x + nx * off, y + ny * off]),
            reach = 9 + Math.abs(nx) * (small ? 16 : 22);
          const m = [(p[0] + q[0]) / 2 + nx * reach, (p[1] + q[1]) / 2 + ny * reach],
            mm = Math.round(b.hi[axis] - b.lo[axis]);
          const tick = ([x, y]) =>
            `<line x1="${x - nx * 5}" y1="${y - ny * 5}" x2="${x + nx * 5}" y2="${y + ny * 5}"/>`;

          return `<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}"/>${tick(p)}${tick(q)}<text x="${m[0]}" y="${m[1] + 5}"${small ? ' style="font-size:12px"' : ''}>${mm} mm</text>`;
        }).join('');
      }

      function frame(now) {
        raf = 0;
        const dt = Math.min(0.05, (now - last) / 1000) || 0;

        last = now;
        if (building) {
          const u = clamp((now - building) / (still ? 1 : 3600));
          s.built = u;
          s.yaw = -1.05 + 0.33 * ramp(u, 0, 1, 'io');
          if (u >= 1) building = 0;
        }

        if (morphing) {
          const u = clamp((now - morphing) / (still ? 1 : 900));
          stand.blend(ramp(u, 0, 1, 'io'));
          if (u >= 1) morphing = 0;
        }

        if (!grab && Math.abs(spin) > 0.0004) {
          s.yaw += spin;
          spin *= 0.94;
        } else if (!touched && !building && !still) s.yaw += dt * 0.16;
        if (made && !building && sizes < 1) sizes = Math.min(1, sizes + dt * 2.5);
        stand.draw();
        measure();
        if (
          seen &&
          (building ||
            morphing ||
            Math.abs(spin) > 0.0004 ||
            (!touched && !still) ||
            (made && sizes < 1))
        )
          ask();
      }

      const ask = () => {
        if (!raf) raf = requestAnimationFrame(frame);
      };

      new IntersectionObserver(list => {
        seen = list[list.length - 1].isIntersecting;
        if (seen) {
          last = performance.now();
          ask();
        }
      }).observe(view);
      new ResizeObserver(ask).observe(canvas);

      const touch = () => {
        touched = true;
        hint.hidden = true;
      };

      canvas.addEventListener('pointerdown', e => {
        if (building) return;
        touch();
        grab = [e.clientX, e.clientY, s.yaw, s.pitch];
        spin = 0;
        canvas.setPointerCapture(e.pointerId);
      });

      canvas.addEventListener('pointermove', e => {
        if (!grab) return;
        const to = grab[2] - (e.clientX - grab[0]) * 0.009;
        spin = clamp(to - s.yaw, -0.09, 0.09);
        s.yaw = to;
        s.pitch = clamp(grab[3] + (e.clientY - grab[1]) * 0.007, 0.04, 1.35);
        ask();
      });

      for (const type of ['pointerup', 'pointercancel'])
        canvas.addEventListener(type, () => {
          grab = null;
          ask();
        });

      canvas.addEventListener('keydown', e => {
        const d = {
          ArrowLeft: [0.16, 0],
          ArrowRight: [-0.16, 0],
          ArrowUp: [0, 0.1],
          ArrowDown: [0, -0.1]
        }[e.key];
        if (!d) return;
        e.preventDefault();
        touch();
        s.yaw += d[0];
        s.pitch = clamp(s.pitch + d[1], 0.04, 1.35);
        ask();
      });

      const STEPS = [
        ['A base with a slot for the cable', 0],
        ['Two lips to hold the phone', 700],
        ['A back that leans', 1500],
        ['Two braces behind it', 2500]
      ];

      async function build() {
        const mine = ++turn,
          alive = () => mine === turn;
        go.hidden = true;
        asks.hidden = true;
        hint.hidden = true;
        made = false;
        sizes = 0;
        touched = false;
        spin = 0;
        s.pitch = 0.42;
        if (stand.shape !== 'phone') {
          stand.aim('phone');
          stand.blend(1);
        }
        say.innerHTML = first;
        building = performance.now() + 250;
        s.built = 0;
        last = performance.now();
        ask();
        const list = make('ul', 'steps-seen');

        say.append(list);
        let past = 0;

        for (const [text, at] of STEPS) {
          await wait(at - past + (at ? 0 : 250));
          past = at;
          if (!alive()) return;
          const li = make('li', 'come');
          li.textContent = text;
          list.append(li);
        }

        await wait(1300);
        if (!alive()) return;
        made = true;
        ask();
        const [x, y, z] = mm(),
          it = make('div', 'it come');

        say.append(it);
        await speak(
          it,
          `<p>Done. It’s ${z} mm wide, ${x} mm deep and ${y} mm tall, and it’s ready to slice. Want anything changed?</p>`,
          alive
        );
        if (!alive()) return;
        asks.hidden = false;
        asks.classList.add('come');
        if (!touched) hint.hidden = false;
      }

      const ASKS = {
        tablet: [
          'Make it wide enough for a tablet',
          () => `<p>It’s ${mm()[2]} mm wide now. I kept the first one too.</p>`
        ],
        back: [
          'Lean it back more',
          () => '<p>It leans back 36° now, and it was 23°. The braces moved with it.</p>'
        ],
        phone: ['Go back to the first one', () => '<p>Here’s the first one again.</p>']
      };

      asks.innerHTML =
        Object.entries(ASKS)
          .map(([id, [text]]) => `<button type="button" data-part="${id}">${text}</button>`)
          .join('') + '<button type="button" data-part="again">Watch it again</button>';
      go.innerHTML = `${Show.icon('play')}<span>${go.textContent}</span>`;
      go.addEventListener('click', build);
      asks.addEventListener('click', async e => {
        const b = e.target.closest('[data-part]');
        if (!b) return;
        const id = b.dataset.part;

        if (id === 'again') {
          build();
          return;
        }

        const mine = ++turn,
          alive = () => mine === turn,
          me = make('p', 'me come');

        me.textContent = ASKS[id][0];
        say.replaceChildren(me);
        stand.aim(WORDS[id]);
        morphing = performance.now();
        last = performance.now();
        ask();
        while (morphing && alive()) await wait(80); // the sizes it names are the finished part's
        if (!alive()) return;
        const it = make('div', 'it come');

        say.append(it);
        speak(it, ASKS[id][1](), alive);
      });
    }
  }

  /* ---- the app, changed by an AI: it writes the card, and the card goes into the app ---- */
  const own = $('#own');

  if (own) {
    const view = $('.own-view', own),
      say = $('.talk-say', own),
      orange = $('.own-orange', own);
    const HEADS = [
      ['#f07a35', 186, 224],
      ['#17191d', 184, 214],
      ['#3d82f6', 33, 561],
      ['#f4f4f2', 33, 197]
    ];
    const CARD = {
      heads: [
        '',
        `<h4>My heads</h4>${HEADS.map(([c, t, n], i) => `<p><i style="--c:${c}"></i>Head ${i + 1}<span>${t} °C · ${n} swaps</span></p>`).join('')}`,
        [72.2, 62]
      ],
      clock: [' is-clock', '<h4>Done at</h4><b>10:58</b><span>51 min to go</span>', [72.2, 32]]
    };
    const JOBS = {
      heads: [
        'Add a card with my four heads and how often each one was swapped in.',
        'script.js',
        ['YourChanges.onPrinter(state => {', '  fillCard(state.toolheads);', '});'],
        'Done. It’s on your Printer page. Drag it wherever you like.'
      ],
      clock: [
        'Show me in big numbers when the print will be done.',
        'script.js',
        ['YourChanges.onPrinter(state => {', '  clock.textContent = doneAt(state);', '});'],
        'Done. You can read it from across the room. Drag it wherever you like.'
      ],
      orange: [
        'Make everything orange.',
        'style.css',
        ['html {', '  --accent: #f07a35;', '}'],
        'Done. Every button and bar uses it.'
      ]
    };
    let who = 'claude',
      turn = 0,
      done = {};
    const fit = () => own.style.setProperty('--q', `${view.clientWidth / 100}px`);

    new ResizeObserver(fit).observe(view);
    fit();

    const paint = (r, at = [50, 50]) => {
      orange.style.setProperty('--ox', `${at[0]}%`);
      orange.style.setProperty('--oy', `${at[1]}%`);
      orange.style.setProperty('--r', `${r}%`);
    };

    function place(card, x, y) {
      const w = view.clientWidth,
        h = view.clientHeight;
      card.style.left = `${clamp(x, 0, 100 - (card.offsetWidth / w) * 100)}%`;
      card.style.top = `${clamp(y, 0, 100 - (card.offsetHeight / h) * 100)}%`;
    }

    function movable(card) {
      card.tabIndex = 0;
      card.setAttribute('role', 'group');
      card.setAttribute('aria-label', 'The new card. Drag it, or move it with the arrow keys.');
      let grab = null;

      card.addEventListener('pointerdown', e => {
        grab = [e.clientX, e.clientY, card.offsetLeft, card.offsetTop];
        card.setPointerCapture(e.pointerId);
      });
      card.addEventListener('pointermove', e => {
        if (grab)
          place(
            card,
            ((grab[2] + e.clientX - grab[0]) / view.clientWidth) * 100,
            ((grab[3] + e.clientY - grab[1]) / view.clientHeight) * 100
          );
      });

      for (const type of ['pointerup', 'pointercancel'])
        card.addEventListener(type, () => {
          grab = null;
        });
      card.addEventListener('keydown', e => {
        const d = { ArrowLeft: [-2, 0], ArrowRight: [2, 0], ArrowUp: [0, -3], ArrowDown: [0, 3] }[
          e.key
        ];
        if (!d) return;
        e.preventDefault();
        place(
          card,
          (card.offsetLeft / view.clientWidth) * 100 + d[0],
          (card.offsetTop / view.clientHeight) * 100 + d[1]
        );
      });
    }

    const HAND =
      'data:image/svg+xml,' +
      encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M5 3l13.500 7.800-6 1.600-3.200 5.600z" fill="#14171b" stroke="#fff" stroke-width="1.600" stroke-linejoin="round"/></svg>'
      );

    async function build(id) {
      const mine = ++turn,
        alive = () => mine === turn,
        [text, file, code, answer] = JOBS[id];

      all('.own-fly', own).forEach(x => x.remove());
      all('[data-own]', own).forEach(b =>
        b.setAttribute('aria-pressed', String(b.dataset.own === id))
      );
      const me = make('p', 'me come');

      me.textContent = text;
      say.replaceChildren(me);
      await wait(620);
      if (!alive()) return;
      const box = make('div', 'own-code come', `<span>your-changes/${file}</span>`);

      say.append(box);
      for (const line of code) {
        await wait(260);
        if (!alive()) return;
        const s = make('span', 'new');
        s.textContent = `+ ${line}`;
        box.append(s);
      }

      await wait(420);
      if (!alive()) return;
      if (id === 'orange') {
        done.orange = !still;
        const t0 = performance.now();

        const grow = now => {
          if (!alive() && !done.orange) return;
          const u = ramp((now - t0) / (still ? 1 : 1100), 0, 1, 'io');
          paint(150 * u, [12, 30]);
          view.style.setProperty('--own', '#f07a35');
          if (u < 1) requestAnimationFrame(grow);
        };

        requestAnimationFrame(grow);
        await wait(1100);
      } else {
        const [cls, html, at] = CARD[id],
          old = $(`.own-card[data-id="${id}"]`, view);
        if (old) old.remove();
        const card = make('div', `own-card${cls}`, html);

        card.dataset.id = id;

        // It takes shape in the conversation first, small, then a pointer carries it over to its place in the app.
        const seat = make('div', 'own-made come');

        say.append(seat);
        const fly = card.cloneNode(true);

        fly.classList.add('own-fly');
        fly.style.cssText = 'position:relative;z-index:9;pointer-events:none';
        seat.append(fly);
        await wait(900);
        if (!alive()) {
          fly.remove();
          return;
        }
        const a = fly.getBoundingClientRect(),
          v = view.getBoundingClientRect(),
          dx = v.left + (v.width * at[0]) / 100 - a.left,
          dy = v.top + (v.height * at[1]) / 100 - a.top;

        if (!still) {
          const hand = make('img');
          hand.src = HAND;
          hand.alt = '';
          hand.style.cssText =
            'position:absolute;right:12%;bottom:-10%;width:26px;height:26px;filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))';
          fly.append(hand);
          const lift =
            '0 calc(var(--q) * 3.4) calc(var(--q) * 5) calc(var(--q) * -1) rgba(20,35,70,.5)';

          await fly
            .animate(
              [
                { transform: 'none' },
                {
                  transform: 'scale(1.06) rotate(-1.6deg)',
                  boxShadow: lift,
                  offset: 0.16,
                  easing: 'cubic-bezier(.5, 0, .15, 1)'
                },
                {
                  transform: `translate(${dx}px, ${dy}px) scale(1.06) rotate(1.2deg)`,
                  boxShadow: lift,
                  offset: 0.84,
                  easing: 'ease-out'
                },
                { transform: `translate(${dx}px, ${dy}px)` }
              ],
              { duration: 1500 }
            )
            .finished.catch(() => {});
        }

        seat.remove();
        view.append(card);
        place(card, ...at);
        movable(card);
        if (!still)
          card.animate(
            [{ transform: 'scale(1.02)' }, { transform: 'scale(.985)' }, { transform: 'none' }],
            { duration: 260, easing: 'ease-out' }
          );

        if (!alive()) return;
      }

      const it = make('div', 'it come');
      if (who === 'claude') it.dataset.ai = 'claude';
      say.append(it);
      await speak(it, `<p>${answer}</p>`, alive);
    }

    own.addEventListener('click', e => {
      const w = e.target.closest('[data-who]'),
        b = e.target.closest('[data-own]');
      if (w) {
        who = w.dataset.who;
        all('[data-who]', own).forEach(x => x.setAttribute('aria-pressed', String(x === w)));
      }
      if (b) build(b.dataset.own);
    });
  }

  /* ---- the Slicer, in a frame: the online demo with everything else left out (demo-only.js) ---- */
  const live = $('#live-slicer');

  if (live) {
    const go = $('.live-go', live),
      doing = $('.live-do', live);
    let frame = null;

    const say = text => {
      go.textContent = text;
    };

    addEventListener('message', e => {
      if (
        !frame ||
        e.origin !== location.origin ||
        e.source !== frame.contentWindow ||
        (e.data || {}).dejavu1 !== 'slicer-ready'
      )
        return;

      const t0 = Date.now(),
        timer = setInterval(() => {
          const SL = frame.contentWindow.SL,
            there = SL && SL.state && SL.state.model && SL.state.model.objects.length;
          if (!there && Date.now() - t0 < 12000) return;
          clearInterval(timer);
          live.classList.add('is-on');
          go.hidden = true;
          doing.hidden = false;
        }, 150);
    });

    go.addEventListener('click', () => {
      if (frame) return;
      say('Opening…');
      frame = Object.assign(document.createElement('iframe'), {
        title: 'The Slicer, working',
        src: './?demo&only=slicer&nointro#/slice'
      });
      $('.live-view', live).append(frame);
      setTimeout(() => {
        if (!live.classList.contains('is-on')) {
          say('Open it on its own page');
          go.addEventListener('click', () => {
            location.href = './?demo#/slice';
          });
        }
      }, 25000);
    });

    doing.addEventListener('click', e => {
      const b = e.target.closest('[data-do]'),
        page = frame && frame.contentWindow;
      if (b && page && page.DVDemoOnlyPress) page.DVDemoOnlyPress(b.dataset.do); // demo-only.js, inside the window
    });
  }

  /* ---- every feature at once: they burst out from under the heading when somebody gets here, once ---- */
  const wall = $('.wall');

  if (wall && !still) {
    const items = all('li', wall);
    items.forEach(li => {
      li.style.opacity = '0';
    });
    new IntersectionObserver(
      (list, eye) => {
        if (!list.some(x => x.isIntersecting)) return;
        eye.disconnect();
        const box = wall.getBoundingClientRect(),
          cx = box.left + box.width / 2,
          cy = box.top + Math.min(box.height / 2, innerHeight * 0.3);

        items.forEach((li, i) => {
          const r = li.getBoundingClientRect(),
            dx = cx - r.left - r.width / 2,
            dy = cy - r.top - r.height / 2,
            far = Math.hypot(dx, dy) / Math.max(box.width, 600);
          const run = li.animate(
            [
              { opacity: 0, transform: `translate(${dx * 0.92}px, ${dy * 0.92}px) scale(.2)` },
              { opacity: 1, offset: 0.3 },
              { opacity: 1, transform: 'none' }
            ],
            {
              duration: 560 + far * 420,
              delay: far * 260 + (i % 7) * 16,
              easing: 'cubic-bezier(.16, 1.06, .3, 1)',
              fill: 'backwards'
            }
          );

          li.style.opacity = '';
          run.onfinish = () => run.cancel();
        });
      },
      { rootMargin: '0px 0px -30% 0px' }
    ).observe(wall);
  }

  /* ---- any picture marked data-big opens at full size ---- */
  let big = null;

  const openBig = img => {
    if (!big) {
      big = document.createElement('dialog');
      big.className = 'fullsize';
      big.innerHTML = '<img alt=""><button type="button" aria-label="Close">&times;</button>';
      big.addEventListener('click', () => big.close());
      document.body.append(big);
    }

    const shown = $('img', big);

    shown.src = img.currentSrc || img.src;
    shown.alt = img.alt;
    big.setAttribute('aria-label', img.alt);
    big.showModal();
  };

  document.addEventListener('click', e => {
    const img = e.target.closest('img[data-big]');
    if (img) openBig(img);
  });
  document.addEventListener('keydown', e => {
    if (
      (e.key === 'Enter' || e.key === ' ') &&
      e.target.matches &&
      e.target.matches('img[data-big]')
    ) {
      e.preventDefault();
      openBig(e.target);
    }
  });

  all('img[data-big]').forEach(img => {
    img.tabIndex = 0;
    img.setAttribute('role', 'button');
  });
})();

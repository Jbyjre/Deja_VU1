/* The printer's screen, to press. Every page here was drawn by the program that runs on the U1 (onprinter/), on a made-up printer, and every button leads
 * where that program went (tools/online-demo/record_screen.py). It runs in the page alone: nothing reaches a printer.
 *   DemoScreen.mount(host, { look, start })  puts one into an element and answers { look(id), start(id), open(name) }.
 *   open(name) goes to the page that the button of that name leads to, by the shortest way from Home: open('Go to files'). */
window.DemoScreen = (() => {
  'use strict';
  const W = 480,
    H = 320,
    ROOT = 'demo/screen/',
    decks = new Map(),
    sheets = new Map();

  const deckOf = look => {
    if (!decks.has(look))
      decks.set(
        look,
        fetch(`${ROOT}${look}.json`)
          .then(r => {
            if (!r.ok) throw new Error('missing');
            return r.json();
          })
          .catch(e => {
            decks.delete(look);
            throw e;
          })
      );

    return decks.get(look);
  };

  const sheet = (look, n) => {
    const src = `${ROOT}${look}-${n}.webp`;
    if (!sheets.has(src))
      sheets.set(
        src,
        new Promise((done, fail) => {
          const i = new Image();
          i.onload = () => done(i);
          i.onerror = () => {
            sheets.delete(src);
            fail(new Error('missing'));
          };
          i.src = src;
        })
      );

    return sheets.get(src);
  };

  function mount(host, options = {}) {
    let start = options.start || 'printing',
      page = 0,
      deck = null,
      turn = 0,
      fade = 0;
    host.classList.add('ds');
    host.innerHTML =
      '<div class="ds-glass"><canvas width="480" height="320" aria-hidden="true"></canvas><div class="ds-hits"></div><p class="ds-said" role="status"></p></div>';
    const canvas = host.querySelector('canvas'),
      ctx = canvas.getContext('2d'),
      hits = host.querySelector('.ds-hits'),
      said = host.querySelector('.ds-said');

    function say(words, bad) {
      clearTimeout(fade);
      said.textContent = words;
      said.className = `ds-said is-on${bad ? ' is-bad' : ''}`;
      fade = setTimeout(() => {
        said.className = 'ds-said';
      }, 2600);
    }

    async function show(n, words) {
      const mine = ++turn,
        here = deck;
      const img = await sheet(deck.look, Math.floor(n / deck.sheet)).catch(() => null);
      if (mine !== turn || here !== deck) return;
      if (!img) {
        say('This page did not load. Try again.', true);
        return;
      }
      page = n;
      const spot = n % deck.sheet;

      ctx.drawImage(
        img,
        (spot % deck.across) * W,
        Math.floor(spot / deck.across) * H,
        W,
        H,
        0,
        0,
        W,
        H
      );
      const keep = hits.contains(document.activeElement);

      hits.replaceChildren(
        ...deck.pages[n].hits.map(([x, y, w, h, name, go]) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.setAttribute('aria-label', name);
          b.style.cssText = `left:${(x / W) * 100}%;top:${(y / H) * 100}%;width:${(w / W) * 100}%;height:${(h / H) * 100}%`;
          b.addEventListener('click', () => press(go));
          return b;
        })
      );
      if (keep && hits.firstChild) hits.firstChild.focus({ preventScroll: true });
      if (words) say(words[0], words[1]);

      // The pictures the next press may need start loading now.
      new Set(
        deck.pages[n].hits.map(h => (Array.isArray(h[5]) ? Math.floor(h[5][0] / deck.sheet) : -1))
      ).forEach(k => {
        if (k >= 0) sheet(deck.look, k).catch(() => null);
      });
    }

    function press(go) {
      host.dataset.pressed = '1';
      if (!go) {
        say('This one needs the printer. It works on your U1.');
        return;
      }
      if (go.look) {
        api.look(go.look);
        return;
      }
      show(go[0], go.length > 1 ? [go[1], go[2]] : null);
    }

    const api = {
      async look(id) {
        try {
          deck = await deckOf(id);
          await show(deck.starts[start] ?? deck.starts.printing);
          host.dispatchEvent(new CustomEvent('ds-look', { detail: id, bubbles: true }));
        } catch (_) {
          say('That look is not in this demo.', true);
        }
      },
      async start(id) {
        start = id;
        if (deck) await show(deck.starts[id] ?? deck.starts.printing);
      },
      /* The button to press on the page that shows now to get nearer to the page called `name`: its left, top, width and height in % of the screen, or null. */
      where(name) {
        if (!deck) return null;
        const seen = new Set([page]),
          queue = [[page, null]];

        while (queue.length) {
          const [at, first] = queue.shift();
          for (const h of deck.pages[at].hits) {
            if (!Array.isArray(h[5]) || h[5].length !== 1) continue;
            const start = first || h;

            if (h[4] === name)
              return [
                (start[0] / W) * 100,
                (start[1] / H) * 100,
                (start[2] / W) * 100,
                (start[3] / H) * 100
              ];

            if (!seen.has(h[5][0])) {
              seen.add(h[5][0]);
              queue.push([h[5][0], start]);
            }
          }
        }

        return null;
      },
      async open(name) {
        if (!deck) return;
        const seen = new Set([deck.starts.printing]),
          queue = [deck.starts.printing];

        while (queue.length) {
          const steps = deck.pages[queue.shift()].hits.filter(
            h => Array.isArray(h[5]) && h[5].length === 1
          );
          const found = steps.find(h => h[4] === name);

          if (found) {
            await show(found[5][0]);
            return;
          }
          for (const h of steps)
            if (!seen.has(h[5][0])) {
              seen.add(h[5][0]);
              queue.push(h[5][0]);
            }
        }

        say('That page is not in this demo.', true);
      },
      get page() {
        return page;
      }
    };

    api.look(options.look || 'enhanced');

    return api;
  }

  return { mount };
})();

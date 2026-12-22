/* The colour checker's benchmark page: draws benchmark/data.js (written by tools/bench-score.py from the bench file).
 * No figure is typed in here; what the page says in numbers comes from that file or is checked against it (tests/test_bench_score.py). */
(() => {
  'use strict';
  const B = window.BENCHMARK, $ = id => document.getElementById(id);
  if (!B) return;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const run = B.scores.runs[0].groups, main = run.published;
  const spool = new Map(B.spools.map(s => [s.id, s]));
  const shelf = B.order.map(id => spool.get(id));
  const short = s => s.name.replace('Blue (probably Cyan)', 'Cyan').replace(/\s*\((closest|probably)[^)]*\)/, '').replace(/^(Hyper PLA|Prusa) /, '').replace(' (transparent)', '').replace(' (HABBK-102)', '');
  const ink = hex => { const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? '#15181d' : '#fff'; };

  /* ---- the tooltip, on hover, keyboard focus and tap ---- */
  const tip = $('tip');
  const showTip = el => {
    tip.textContent = el.dataset.tip;
    tip.hidden = false;
    const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect(), at = +(el.dataset.top || 0) * r.height;
    tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2)) + 'px';
    tip.style.top = Math.max(8, r.top + at - t.height - 34) + 'px';
  };
  const tips = root => {
    ['pointerover', 'focusin', 'click'].forEach(type => root.addEventListener(type, e => { const el = e.target.closest('[data-tip]'); if (el) showTip(el); }));
    ['pointerout', 'focusout'].forEach(type => root.addEventListener(type, () => { tip.hidden = true; }));
  };
  addEventListener('scroll', () => { tip.hidden = true; }, { passive: true });
  const press = (attr, value) => document.querySelectorAll(`[data-${attr}]`).forEach(b => b.setAttribute('aria-pressed', String(b.dataset[attr] === value)));

  /* ---- the bars ---- */
  const WORDS = { 2: 'Two', 3: 'Three', 4: 'Four' };
  const bars = $('bars'), at = {};
  bars.innerHTML = [0, 25, 50, 75, 100].map(v => `<div class="gridline" style="bottom:${v}%"><span>${v}${v === 100 ? ' %' : ''}</span></div>`).join('')
    + main.after.told_apart.map(row => `<div class="group">${['guess', 'before', 'after'].map(kind =>
      `<button type="button" class="bar ${kind}" data-size="${row.size}" data-kind="${kind}"><i></i><b></b></button>`).join('')}<div class="gname">${WORDS[row.size]} loaded</div></div>`).join('');
  tips(bars);
  function drawBars(metric) {
    press('metric', metric);
    const whole = metric === 'whole';
    $('board-title').textContent = whole ? 'Every head named right at once' : 'Right spool, named';
    $('board-sub').textContent = whole ? 'Share of loads with no mistake in any head' : 'Share of spools the checker names correctly';
    bars.querySelectorAll('.bar').forEach(el => {
      const size = +el.dataset.size, kind = el.dataset.kind;
      const pick = side => main[side].told_apart.find(r => r.size === size);
      const row = pick(kind === 'before' ? 'before' : 'after'), value = kind === 'guess' ? (whole ? row.chance_whole : row.chance) : (whole ? row.whole : row.one);
      el.style.setProperty('--v', value);
      el.dataset.top = 1 - value / 100;
      el.querySelector('b').textContent = kind === 'guess' ? String(Math.round(value * 10) / 10) : value.toFixed(1);
      const who = { guess: 'Guessing', before: 'Release 0.23.4, before this test', after: 'Now' }[kind];
      el.dataset.tip = `${who}: ${value} % ${whole ? 'of loads with every head right' : 'of spools named right'}. ${kind === 'guess' ? 'What you would get with your eyes shut.' : `All ${row.loads.toLocaleString('en')} ways to load ${WORDS[size].toLowerCase()} of the ${row.spools} spools were tried.`}`;
      el.setAttribute('aria-label', `${WORDS[size]} loaded. ${el.dataset.tip}`);
    });
    const four = main.after.told_apart.find(r => r.size === 4);
    $('bars-source').textContent = `${main.after.spools} solid spools with a published colour, every possible load tried (${four.loads.toLocaleString('en')} loads of four). Measured ${new Date(B.date + 'T12:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}.`;
  }
  document.querySelectorAll('[data-metric]').forEach(b => b.addEventListener('click', () => drawBars(b.dataset.metric)));
  drawBars('one');

  /* ---- load the printer yourself ---- */
  let loaded = ['R7', 'M8', 'R4', 'R1'], version = 'after';
  const readOf = s => s.reads[s.reads.length - 1];
  const guessFor = (id, among) => {
    const d = readOf(spool.get(id))[`d_${version}`];
    return among.reduce((best, other) => d[B.order.indexOf(other)] < d[B.order.indexOf(best)] ? other : best);
  };
  $('shelf').innerHTML = shelf.map(s => `<button type="button" class="spool" data-spool="${esc(s.id)}"><img src="bench/spools/${esc(s.id)}.jpg" alt="" width="480" height="170" loading="lazy"><span>${esc(short(s))}, ${esc(s.brand)}</span></button>`).join('');
  function drawHeads() {
    press('version', version);
    $('shelf').querySelectorAll('.spool').forEach(b => b.setAttribute('aria-pressed', String(loaded.includes(b.dataset.spool))));
    let right = 0;
    $('heads').innerHTML = [0, 1, 2, 3].map(i => {
      const id = loaded[i];
      if (!id) return `<div class="head empty"><p class="hn">T${i}</p><p>Empty. Pick a spool below.</p></div>`;
      const s = spool.get(id), read = readOf(s), guess = guessFor(id, loaded), ok = guess === id;
      right += ok;
      return `<div class="head" style="--c:${esc(s.hex)}"><p class="hn">T${i}</p><button type="button" class="out" data-out="${esc(id)}" aria-label="Take ${esc(short(s))} out">&times;</button>
        <p class="nm">${esc(short(s))}</p>
        <div class="pair"><span style="background:${esc(s.hex)}"></span><span style="background:${esc(read[version])}"></span></div>
        <div class="pair-l"><span>published</span><span>sensor read</span></div>
        <p class="says">Checker says <b>${esc(short(spool.get(guess)))}</b></p><span class="${ok ? 'mark-ok' : 'mark-no'}" role="img" aria-label="${ok ? 'Right' : 'Wrong'}">${ok ? '&#10003;' : '&#10005;'}</span></div>`;
    }).join('');
    const n = loaded.length;
    $('verdict').textContent = n < 2 ? 'Load at least two, so there is something to tell apart.'
      : right === n ? `All ${WORDS[n].toLowerCase()} named right.`
        : `${right} of ${n} named right. ${version === 'after' ? 'You found one of the mix-ups it still makes.' : 'Switch to Now to see the same readings after the fixes.'}`;
  }
  $('shelf').addEventListener('click', e => {
    const b = e.target.closest('[data-spool]');
    if (!b) return;
    const id = b.dataset.spool;
    if (loaded.includes(id)) loaded = loaded.filter(x => x !== id);
    else loaded = loaded.length < 4 ? [...loaded, id] : [...loaded.slice(1), id];
    drawHeads();
  });
  $('heads').addEventListener('click', e => { const b = e.target.closest('[data-out]'); if (b) { loaded = loaded.filter(x => x !== b.dataset.out); drawHeads(); } });
  document.querySelectorAll('[data-version]').forEach(b => b.addEventListener('click', () => { version = b.dataset.version; drawHeads(); }));
  $('try-random').addEventListener('click', () => { loaded = B.order.slice().sort(() => Math.random() - .5).slice(0, 4); drawHeads(); });
  $('try-hard').addEventListener('click', () => { loaded = ['M6', 'M7', 'M3', 'R5']; version = 'after'; drawHeads(); });
  drawHeads();

  /* ---- every reading against every spool ---- */
  const matrix = $('matrix'), out = $('readout');
  const kindOf = (d, same, side) => {
    const [match, close] = B.limits[side], word = d <= match ? 'match' : d <= close ? 'close' : 'mismatch';
    return word === 'match' ? (same ? 'match' : 'slip') : word === 'close' ? 'close' : same ? 'false' : 'none';
  };
  let side = 'after';
  matrix.innerHTML = '<span></span>' + shelf.map(s => `<span class="sw" style="background:${esc(s.hex)}" title="${esc(short(s))}"></span>`).join('')
    + shelf.map((r, y) => `<span class="sw row" style="background:${esc(r.hex)}" title="${esc(short(r))}"></span>` + shelf.map((c, x) =>
      `<button type="button" class="cell" data-y="${y}" data-x="${x}" tabindex="${x === 0 && y === 0 ? 0 : -1}"></button>`).join('')).join('');
  const cells = [...matrix.querySelectorAll('.cell')];
  const describe = el => {
    const row = shelf[+el.dataset.y], col = shelf[+el.dataset.x], d = readOf(row)[`d_${side}`][+el.dataset.x], same = row === col, kind = kindOf(d, same, side);
    const says = { match: 'A match, and it is the right spool.', slip: 'It passes as a match, and it is the wrong spool.', close: same ? 'Close enough to ask for a second look at the right spool.' : 'Close, so it asks for a second look.',
      false: 'The right spool, and it would have been flagged.', none: 'Clearly a different spool.' }[kind];
    return `${short(row)} under the sensor${same ? ', against its own published colour' : `, against ${short(col)}`}: difference ${d}${side === 'before' ? ' on the old scale' : ''}. ${says}`;
  };
  function drawMatrix() {
    press('matrix', side);
    const count = { slip: 0, false: 0 };
    cells.forEach(el => {
      const y = +el.dataset.y, x = +el.dataset.x, kind = kindOf(readOf(shelf[y])[`d_${side}`][x], x === y, side);
      el.className = `cell c-${kind}${x === y ? ' diag' : ''}`;
      el.textContent = kind === 'slip' ? '\u00d7' : kind === 'false' ? '!' : '';
      el.setAttribute('aria-label', describe(el));
      if (kind in count) count[kind] += 1;
    });
    out.textContent = `${count.false} of ${shelf.length} right spools flagged, ${count.slip} wrong pairings passed, counting see-through and estimated spools. Point at a square to read it.`;
  }
  matrix.addEventListener('pointerover', e => { const c = e.target.closest('.cell'); if (c) out.textContent = describe(c); });
  matrix.addEventListener('focusin', e => { const c = e.target.closest('.cell'); if (c) out.textContent = describe(c); });
  matrix.addEventListener('click', e => { const c = e.target.closest('.cell'); if (c) out.textContent = describe(c); });
  matrix.addEventListener('pointerleave', drawMatrix);
  matrix.addEventListener('keydown', e => {
    const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], c = e.target.closest('.cell');
    if (!move || !c) return;
    e.preventDefault();
    const x = Math.max(0, Math.min(shelf.length - 1, +c.dataset.x + move[0])), y = Math.max(0, Math.min(shelf.length - 1, +c.dataset.y + move[1]));
    const next = cells[y * shelf.length + x];
    c.tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  });
  document.querySelectorAll('[data-matrix]').forEach(b => b.addEventListener('click', () => { side = b.dataset.matrix; drawMatrix(); }));
  drawMatrix();

  /* ---- what changed: three spools that show it ---- */
  const green = spool.get('R1'), black = spool.get('L1'), lavender = spool.get('M5');
  const swallowed = B.first_holder.find(r => r.id === 'R1');
  const chip = (hex, title, line) => `<figure><div class="chip" style="background:${esc(hex)}"></div><figcaption><b>${esc(title)}</b>${esc(line)}</figcaption></figure>`;
  const CHANGES = [
    ['The holder is white now', 'The first holder was black and swallowed the light. The same green spool came out nearly black. The build guide now says white.',
      [[swallowed.read, 'Black holder', `${swallowed.de} off`], [green.hex, 'Published', green.brand + ' ' + short(green).toLowerCase()], [readOf(green).after, 'White holder', `${readOf(green).de_after} off`]]],
    ['Black corrects itself', 'The black reference was set with nothing in the holder, where white walls bounce light back. Real black filament is darker than that, so it all came out as pure black. The app now lowers its black when a strand proves it wrong.',
      [[readOf(black).before, 'Before', `${readOf(black).de_before} off`], [black.hex, 'Published', short(black)], [readOf(black).after, 'Now', `${readOf(black).de_after} off`]]],
    ['Brightness counts half', 'Push a strand a millimetre further from the sensor and it reads darker, but its hue stays put. The app now compares colours the way textile mills do, with brightness at half weight. Lavender gained the most.',
      [[readOf(lavender).before, 'Before', `${readOf(lavender).de_before} off`], [lavender.hex, 'Published', short(lavender)], [readOf(lavender).after, 'Now', `${readOf(lavender).de_after} off`]]]
  ];
  $('changes').innerHTML = CHANGES.map(([title, text, chips]) => `<li><div><h3>${esc(title)}</h3><p>${esc(text)}</p></div><div class="steps">${chips.map(c => chip(...c)).join('')}</div></li>`).join('');

  /* ---- the table ---- */
  const from = { maker: 'the maker', measured: 'a colour meter', estimate: 'our estimate' };
  const swatch = hex => `<span class="hex"><i style="background:${esc(hex)}"></i>${esc(hex)}</span>`;
  const dimOnly = B.first_holder.filter((r, i, all) => !spool.has(r.id) && all.findIndex(x => x.id === r.id) === i).map(r => ({ ...r, reads: [] }));
  $('spools').tBodies[0].innerHTML = B.spools.concat(dimOnly).map(s => {
    const own = s.reads.length ? readOf(s) : null, dim = B.first_holder.find(r => r.id === s.id);
    const who = `<div class="who"><img src="bench/spools/${esc(s.id)}.jpg" alt="" width="480" height="170" loading="lazy"><div>${esc(short(s))}<small>${esc(s.brand)}${s.material ? `, ${esc(s.material)}` : ''}</small></div></div>`;
    return `<tr><td>${who}</td><td>${swatch(s.hex)}</td><td>${own ? swatch(own.before) : dim ? swatch(dim.read) : ''}</td><td>${own ? swatch(own.after) : 'only met the black holder'}</td><td class="n">${own ? own.de_after.toFixed(1) : ''}</td><td>${esc(from[s.source] || '')}</td></tr>`;
  }).join('');
})();

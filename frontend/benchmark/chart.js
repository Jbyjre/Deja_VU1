/* The bench test as a measured chart, on the benchmark page, the product page and in the README's picture
   (tools/marketing-images/bench-chart.js). Every figure is worked out from data.js; none is typed here. */
window.drawBenchChart = (box, B, { spools = true } = {}) => {
  const esc = s =>
    String(s).replace(
      /[&<>"]/g,
      c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]
    );

  const run = B.scores.runs[0].groups;
  const four = (group, rule) => run[group][rule].told_apart.find(t => t.size === 4);
  const say = n => n.toLocaleString('en-GB');
  const pct = v => `${v === 100 ? '100' : v.toFixed(1)}%`;

  const share = (name, group, key) => {
    const now = four(group, 'after'),
      was = four(group, 'before');
    return {
      name,
      n: `${say(now.loads)} loads`,
      guess: now[key === 'one' ? 'chance' : 'chance_whole'],
      was: was[key],
      now: now[key],
      text: [pct(was[key]), pct(now[key])]
    };
  };

  const was = run.published.before.warnings,
    is = run.published.after.warnings;
  const caught = w => w.wrong.mismatch + w.wrong.close;

  const count = (name, hit, tried, noun, low) => ({
    name,
    n: `${tried} ${noun}`,
    low,
    was: (hit[0] / tried) * 100,
    now: (hit[1] / tried) * 100,
    text: hit.map(h => (h ? pct((h / tried) * 100) : '0%'))
  });

  const groups = [
    {
      title: 'Naming the spool, with four loaded',
      rows: [
        share('One head', 'published', 'one'),
        share('All four heads at once', 'published', 'whole'),
        share('All four, colour named on the label', 'label', 'whole'),
        share('One head, difficult spools added', 'all', 'one'),
        share('All four, difficult spools added', 'all', 'whole')
      ]
    },
    {
      title: 'Warnings',
      rows: [
        count('Wrong spool caught', [caught(was), caught(is)], is.wrong.tried, 'pairings'),
        count(
          'False alarms (lower is better)',
          [was.right.mismatch, is.right.mismatch],
          is.right.tried,
          'readings',
          true
        )
      ]
    }
  ];

  const change = r => {
    const up = r.now > r.was,
      by = Math.round(Math.abs(r.now - r.was) * 10) / 10;
    return `<td class="bc-d${up === !r.low ? ' is-good' : ''}">${up ? '+' : '−'}${by.toFixed(1)}</td>`;
  };

  const row = r => `<tr><th scope="row">${esc(r.name)}</th><td class="bc-n">${esc(r.n)}</td>
    <td class="bc-plot" aria-hidden="true"><div>${r.guess === undefined ? '' : `<i class="g" style="left:${r.guess}%"></i>`}<i class="l" style="left:${Math.min(r.was, r.now)}%;width:${Math.abs(r.now - r.was)}%"></i><i class="b" style="left:${r.was}%"></i><i class="a" style="left:${r.now}%"></i></div></td>
    <td class="bc-v">${esc(r.text[0])}</td><td class="bc-v is-now">${esc(r.text[1])}</td>${change(r)}</tr>`;

  const ticks = [0, 25, 50, 75, 100]
    .map(t => `<span style="left:${t}%">${t}${t === 100 ? '%' : ''}</span>`)
    .join('');

  /* How far each spool's reading landed from its published colour, on the scale the app warns by (brightness at half weight). */
  const own = s => last(s).d_after[B.order.indexOf(s.id)];

  const last = s => s.reads[s.reads.length - 1],
    short = s =>
      s.name
        .replace('Blue (probably Cyan)', 'Cyan')
        .replace(/\s*\((closest|probably)[^)]*\)/, '')
        .replace(/^(Hyper PLA|Prusa) /, '')
        .replace(' (transparent)', '')
        .replace(' (HABBK-102)', '');

  const [match, warn] = B.limits.after,
    TOP = 20;
  const solid = new Set(['label', 'published']);
  const byError = list => list.filter(s => s.reads.length).sort((a, b) => own(a) - own(b));
  const sets = [
    byError(B.spools.filter(s => solid.has(s.group))),
    byError(B.spools.filter(s => !solid.has(s.group)))
  ];
  const verdict = d =>
    d <= match ? 'a match' : d <= warn ? 'close, so it asks you to look again' : 'a warning';
  const told = s =>
    `${short(s)}, ${s.brand}: read as ${last(s).after}, published as ${s.hex}. That is ${own(s).toFixed(1)} apart, ${verdict(own(s))}.`;
  const dot = s =>
    `<button type="button" class="bc-s" data-told="${esc(told(s))}" aria-label="${esc(told(s))}"><span class="bc-col"><i style="bottom:${(own(s) / TOP) * 100}%;background:${esc(last(s).after)}"></i></span><b style="background:${esc(s.hex)}"></b></button>`;
  const levels = [0, 5, 10, 15, 20]
    .map(v => `<span style="bottom:${(v / TOP) * 100}%">${v}</span>`)
    .join('');
  const limit = (v, words) =>
    `<div class="bc-limit" style="bottom:${(v / TOP) * 100}%"><span>${words}</span></div>`;

  box.classList.add('bc');
  box.innerHTML = `<ul class="bc-key"><li><i class="g"></i>Guessing</li><li><i class="b"></i>Before the fixes</li><li><i class="a"></i>After the fixes</li></ul>
    <table class="bc-table"><thead><tr><th scope="col">Test</th><th scope="col" class="bc-n">Tried</th><th scope="col" class="bc-plot"><div>${ticks}</div><span class="bc-hide">Chart</span></th><th scope="col" class="bc-v">Before</th><th scope="col" class="bc-v">After</th><th scope="col" class="bc-d">Points</th></tr></thead>
    ${groups.map(g => `<tbody><tr class="bc-g"><th scope="rowgroup" colspan="6">${esc(g.title)}</th></tr>${g.rows.map(row).join('')}</tbody>`).join('')}</table>
    ${
      spools
        ? `<div class="bc-spools"><h3>How far each reading was from the real colour</h3>
      <p>One column per spool. The dot is the colour the sensor read, and the square under it is the published colour. Distance is CIEDE2000 with brightness at half weight.</p>
      <div class="bc-field"><div class="bc-axis" aria-hidden="true">${levels}${limit(match, `${match}: up to here is a match`)}${limit(warn, `${warn}: past here it warns`)}</div>
        ${sets.map((list, i) => `<div class="bc-set" style="flex:${list.length}" role="group" aria-label="${i ? 'Difficult spools' : 'Solid spools'}">${list.map(dot).join('')}</div>`).join('')}</div>
      <div class="bc-names" aria-hidden="true">${sets.map((list, i) => `<span style="flex:${list.length}">${i ? `${list.length} difficult<span class="bc-more">: see-through, marble or no published colour</span>` : `${list.length} solid spools with a published colour`}</span>`).join('')}</div>
      <p class="bc-told" role="status"></p></div>`
        : ''
    }`;
  const out = box.querySelector('.bc-told');
  if (!out) return;
  const rest = 'Press a spool for its numbers.';

  out.textContent = rest;
  for (const kind of ['pointerover', 'focusin', 'click'])
    box.addEventListener(kind, e => {
      const s = e.target.closest('.bc-s');
      if (s) out.textContent = s.dataset.told;
    });

  box.querySelector('.bc-field').addEventListener('pointerleave', () => {
    out.textContent = rest;
  });
};

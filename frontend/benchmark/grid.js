/* The results grid: one list of tests, worked out from data.js, drawn by the benchmark page and by the picture tool
   (tools/marketing-images/bench-grid.js). No figure is typed here. */
window.benchGrid = B => {
  const run = B.scores.runs[0].groups;
  const told = (group, rule, size) => run[group][rule].told_apart.find(t => t.size === size);
  const share = (group, size, key) => ({
    now: told(group, 'after', size)[key],
    before: told(group, 'before', size)[key],
    guess: told(group, 'after', size)[key === 'one' ? 'chance' : 'chance_whole'],
    loads: told(group, 'after', size).loads
  });
  const pct = n => (n === 100 ? '100%' : `${n.toFixed(1)}%`);
  const n = x => x.toLocaleString('en-GB');
  const rate = (id, name, about, v, more) => {
    const up = Math.round((v.now - v.before) * 10) / 10;
    return { id, name, about, now: pct(v.now), before: pct(v.before), guess: pct(v.guess), better: up > 0, tag: up > 0 ? `+${up.toFixed(1)}` : 'same', ...more };
  };
  const two = share('published', 2, 'one'), three = share('published', 3, 'one'), four = share('published', 4, 'one');
  const all = share('published', 4, 'whole'), label = share('label', 4, 'whole'), hard = share('all', 4, 'one'), hardAll = share('all', 4, 'whole');
  const was = run.published.before.warnings, is = run.published.after.warnings;
  const caught = w => w.wrong.mismatch + w.wrong.close;
  const lost = caught(is) - caught(was);
  return [
    { title: 'Name the right spool', rows: [
      rate('two', '2 spools loaded', `${n(two.loads)} different loads`, two),
      rate('three', '3 spools loaded', `${n(three.loads)} different loads`, three),
      rate('four', '4 spools loaded', `A full U1, ${n(four.loads)} different loads`, four, { key: true })
    ] },
    { title: 'Get all four heads right at once', rows: [
      rate('all', '4 spools loaded', 'One mistake fails the whole load', all, { key: true }),
      rate('label', 'Same, with the colour named on the label', `${n(label.loads)} different loads`, label, { key: true })
    ] },
    { title: 'The hard shelf', rows: [
      rate('hard', 'Name the right spool, 4 loaded', 'See-through, marble and unlisted colours too', hard),
      rate('hardall', 'All four right at once', `${n(hard.loads)} different loads`, hardAll)
    ] },
    { title: 'Warn at the right time', rows: [
      { id: 'false', name: 'False alarms on the right spool', about: 'Lower is better', now: `${is.right.mismatch} of ${is.right.tried}`, before: `${was.right.mismatch} of ${was.right.tried}`,
        guess: '', better: is.right.mismatch < was.right.mismatch, tag: is.right.mismatch ? `${is.right.mismatch - was.right.mismatch}` : 'fixed', key: true },
      { id: 'caught', name: 'Wrong spools caught', about: 'A warning, or a request to look again', now: `${caught(is)} of ${is.wrong.tried}`, before: `${caught(was)} of ${was.wrong.tried}`,
        guess: '', better: lost > 0, tag: lost ? `${lost > 0 ? '+' : '−'}${Math.abs(lost)}` : 'same' }
    ] }
  ];
};

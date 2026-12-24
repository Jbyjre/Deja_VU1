/* The Slicer's cost and history-corrected time (frontend/slicer-estimates.js) in Node. Prints one line per check ("ok ..." or "FAIL ...");
 * tests/test_slicer_estimates.py runs it. With a file argument it reads a list of { settings, heads, hours } cases and prints the figures as JSON,
 * so the test can compare them with backend/cost_calculator.py. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.window = globalThis;
vm.runInThisContext(
  fs.readFileSync(path.join(__dirname, '..', 'frontend', 'slicer-estimates.js'), 'utf8'),
  { filename: 'slicer-estimates.js' }
);
const E = globalThis.SlicerEstimates;

if (process.argv[2] === '--bed') {
  fs.writeSync(1, JSON.stringify({ table: E.BED_TABLE, aliases: E.BED_ALIASES }) + '\n');
  process.exit(0);
}

if (process.argv[2]) {
  const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const out = cases.map(c => {
    const r = E.cost(c.settings, c.heads, c.hours);
    return r && { filament: r.filament, energy: r.energy, total: r.total };
  });
  fs.writeSync(1, JSON.stringify(out) + '\n'); // not console.log: exiting right after it cuts a long answer off at the pipe's 64 KB
  process.exit(0);
}

let failed = 0;

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (!ok) failed++;
};

const settings = {
  filament_price_per_kg: { PLA: 20, PETG: 25 },
  electricity_rate_per_kwh: 0.15,
  printer_watts: 250
};

/* cost */
const one = E.cost(settings, [{ head: 0, material: 'PLA', grams: 100 }], 2);

check(
  one && one.filament === 2 && one.energy === 0.08 && one.total === 2.08,
  'one head: 100 g of PLA at $20/kg and 2 h at 250 W and $0.15/kWh is $2.08'
);
const two = E.cost(
  settings,
  [
    { head: 0, material: 'pla', grams: 50 },
    { head: 2, material: 'PETG', grams: 40 }
  ],
  1
);

check(
  two && two.filament === 2 && two.lines.length === 2 && two.lines[0].material === 'PLA',
  'two heads add up; a material is matched without regard to case and named as the table spells it'
);
const unknown = E.cost(settings, [{ head: 1, material: 'TPU', grams: 10 }], 1);

check(
  unknown && unknown.assumed === true && unknown.lines[0].perKg === E.FALLBACK_PRICE_PER_KG,
  'a material with no price is counted at the fallback price and marked as assumed'
);
check(
  E.cost(settings, [{ head: 0, material: 'PLA', grams: 0 }], 2) === null,
  'no filament used: no figure'
);
check(
  E.cost(settings, [{ head: 0, material: 'PLA', grams: 10 }], 0) === null,
  'no time: no figure'
);
check(
  E.cost(null, [{ head: 0, material: 'PLA', grams: 10 }], 1) === null,
  'no prices from the server: no figure'
);
check(
  E.cost({ filament_price_per_kg: { PLA: 20 } }, [{ head: 0, material: 'PLA', grams: 10 }], 1) ===
    null,
  'prices without a wattage or a rate: no figure'
);
check(
  E.cost(settings, [{ head: 0, material: 'PLA', grams: 'abc' }], 1) === null,
  'grams that are not a number: no figure'
);
check(
  E.cost(
    { ...settings, filament_price_per_kg: { PLA: '24.5' } },
    [{ head: 0, material: 'PLA', grams: 100 }],
    1
  ).filament === 2.45,
  'a price sent as text is read as a number'
);
check(
  E.round2(0.125) === 0.12 && E.round2(0.375) === 0.38 && E.round2(1.005) === 1,
  'rounding to cents follows Python: half to even, and only a true tie'
);
check(E.money(2.1) === '$2.10', 'money has two decimals');

/* history */
const facts = {
  facts: [
    {
      kind: 'time',
      printer: 'u1-a',
      printer_name: 'Workshop U1',
      percent: 12,
      count: 5,
      prints: []
    },
    { kind: 'time', printer: 'u1-b', printer_name: 'Garage U1', percent: -8, count: 4, prints: [] },
    { kind: 'time', printer: 'u1-c', printer_name: 'Few U1', percent: 40, count: 2, prints: [] },
    { kind: 'filament', percent: 5, count: 5 }
  ]
};
const fact = E.timeFact(facts, 'u1-a');

check(fact && fact.printer_name === 'Workshop U1', 'the time fact of the chosen printer is found');
check(E.timeFact(facts, 'u1-z') === null, 'a printer with no fact gets none');
check(E.timeFact(facts, 'u1-c') === null, 'a fact built on fewer than three prints is not used');
check(
  E.timeFact(null, 'u1-a') === null && E.timeFact({}, 'u1-a') === null,
  'no answer from the server is not an error'
);
check(Math.abs(E.corrected(2, fact) - 2.24) < 1e-9, '2 h at +12 % is 2.24 h');
check(Math.abs(E.corrected(2, E.timeFact(facts, 'u1-b')) - 1.84) < 1e-9, '2 h at -8 % is 1.84 h');
check(
  E.corrected(0, fact) === null && E.corrected(2, null) === null,
  'nothing to correct: no figure'
);
check(
  E.corrected(2, { percent: -100 }) === null,
  'a history that would make the print take no time is not used'
);
check(
  E.factWords(fact) === 'Workshop U1 takes 12 % longer than its estimates (5 prints).',
  'the words are the ones Printer, Prints uses'
);
check(
  E.factWords(E.timeFact(facts, 'u1-b')) ===
    'Garage U1 finishes 8 % sooner than its estimates (4 prints).',
  'a faster printer is worded as sooner'
);
check(
  E.factWords({ kind: 'time', printer_name: 'Steady U1', percent: 1, count: 3 }) ===
    'Steady U1 finishes on its estimates (3 prints).',
  'within two percent is worded as on the estimates'
);

/* bed temperature against Snapmaker's table */
check(
  E.bedRow('PETG') === 'PETG' &&
    E.bedRow('petg-cf') === 'PETG CF' &&
    E.bedRow('PA (Nylon)') === 'PA' &&
    E.bedRow('pla+') === 'PLA',
  'a material word finds its row whatever its case, dashes or alias'
);
check(
  E.bedRow('TPE') === null &&
    E.bedRow('') === null &&
    E.bedRow(null) === null &&
    E.bedRow('constructor') === null &&
    E.bedRow('__proto__') === null,
  'a word with no row finds none, and no word reaches an object property'
);
check(E.bedWords('T0 (PLA)', 'PLA', 60, 60).length === 0, 'inside the range: nothing to say');
check(
  E.bedWords('T0 (PLA)', 'PLA', 55, 65).length === 0,
  'the two ends of the range are inside it'
);
const low = E.bedWords('T1 (PETG)', 'PETG', 45, 70);

check(
  low.length === 1 &&
    low[0] ===
      "T1 (PETG) bed is set to 45 °C, outside the 60 to 80 °C Snapmaker's guide gives for PETG on the textured PEI plate.",
  'a bed under the range is worded with the range and its row'
);
const both = E.bedWords('T2 (ABS)', 'ABS', 110, 70);

check(
  both.length === 2 && /first-layer bed is set to 70 °C/.test(both[1]),
  'the bed and the first layer are each worded'
);
check(
  E.bedWords('T0 (TPE)', 'TPE', 200, 200).length === 0,
  'a material with no row in the table gets no warning'
);
check(
  E.bedWords('T0 (PLA)', 'PLA', null, undefined).length === 0 &&
    E.bedWords('T0 (PLA)', 'PLA', NaN, NaN).length === 0,
  'a bed temperature that is not known gets no warning'
);

process.exit(failed ? 1 : 0);

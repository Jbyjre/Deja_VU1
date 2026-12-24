/* slicer-estimates.js: the two figures the Slicer's Preview adds to the slicer's own time and grams. What the slice costs at the prices
 * kept in the Print cost card, and the print time corrected by how this printer's own finished prints compared with their estimates.
 * Both are estimates and say so; neither is shown without the figures it stands on (no prices, no history: no figure).
 *
 * `cost` repeats backend/cost_calculator.py's compute_job_cost (the same formula and rounding, so the figure here and the one in
 * Confirm Print agree); tests/test_slicer_estimates.py checks the two against each other on thousands of inputs.
 * Pure functions, so tests/slicer_estimates_check.js runs them in Node. The page parts are at the end and only run in a browser. */
'use strict';
const SlicerEstimates = (() => {
  const FALLBACK_PRICE_PER_KG = 20; // cost_calculator._FALLBACK_PRICE_PER_KG: what a material with no price is counted at
  const MIN_HISTORY = 3; // recall.MIN_PRINTS_FOR_A_FACT: the server sends no time fact below it

  const number = v => {
    if (typeof v === 'number') return Number.isFinite(v) ? v : null;
    if (typeof v === 'string' && v.trim() !== '') {
      const n = Number(v);
      return Number.isFinite(n) ? n : null;
    }
    return null;
  };

  /* Python's round(x, 2): half to even, and only a true tie counts as one. */
  const round2 = x => {
    const s = x * 100;
    const f = Math.floor(s);
    if (s - f === 0.5) return (f % 2 === 0 ? f : f + 1) / 100;
    return Math.round(s) / 100;
  };

  const priceKey = (prices, material) => {
    const want = String(material || '')
      .trim()
      .toLowerCase();
    return Object.keys(prices || {}).find(k => k.trim().toLowerCase() === want) || null;
  };

  /* settings: the answer of GET /api/cost/settings. heads: [{ head, material, grams }]. hours: the slicer's own estimate.
   * Returns null when there is nothing honest to say, else { lines, filament, energy, total, watts, rate, assumed }. */
  function cost(settings, heads, hours) {
    const prices = settings && settings.filament_price_per_kg;
    const watts = number(settings && settings.printer_watts);
    const rate = number(settings && settings.electricity_rate_per_kwh);
    if (!prices || watts === null || rate === null || !(hours > 0)) return null;
    const lines = [];
    let filament = 0;

    for (const h of heads || []) {
      const grams = number(h.grams);
      if (!(grams > 0)) continue;
      const key = priceKey(prices, h.material);
      const perKg = key === null ? FALLBACK_PRICE_PER_KG : number(prices[key]);
      if (perKg === null) continue;
      filament += (grams / 1000) * perKg;
      lines.push({
        head: h.head,
        material: key === null ? String(h.material || '').trim() : key,
        grams,
        perKg,
        assumed: key === null
      });
    }

    if (!lines.length) return null;
    const energy = (watts / 1000) * hours * rate;

    return {
      lines,
      filament: round2(filament),
      energy: round2(energy),
      total: round2(filament + energy),
      watts,
      rate,
      assumed: lines.some(l => l.assumed)
    };
  }

  /* The time fact the server keeps for one printer (GET /api/prints/facts), or null. */
  function timeFact(answer, printerId) {
    const list = answer && Array.isArray(answer.facts) ? answer.facts : [];
    return (
      list.find(
        f =>
          f.kind === 'time' &&
          f.printer === printerId &&
          f.count >= MIN_HISTORY &&
          number(f.percent) !== null
      ) || null
    );
  }

  /* The slicer's hours scaled by what this printer's finished prints did against their estimates. */
  function corrected(hours, fact) {
    if (!fact || !(hours > 0)) return null;
    const out = hours * (1 + fact.percent / 100);
    return out > 0 ? out : null;
  }

  const money = n => '$' + n.toFixed(2);

  /* The same words Printer, Prints uses for this fact (recall.js), so one sentence has one translation. */
  function factWords(f) {
    if (Math.abs(f.percent) < 2)
      return `${f.printer_name} finishes on its estimates (${f.count} prints).`;
    return f.percent > 0
      ? `${f.printer_name} takes ${f.percent} % longer than its estimates (${f.count} prints).`
      : `${f.printer_name} finishes ${-f.percent} % sooner than its estimates (${f.count} prints).`;
  }

  /* ---- bed temperature against Snapmaker's table ---------------------------------------------------------------------- */
  /* The bed range Snapmaker's multi-colour printing guide gives for the textured PEI plate, row by row: the same table backend/control_safety.py
   * keeps (tests/test_slicer_estimates.py compares the two). A material with no row gets no warning. */
  const BED_TABLE = {
    PLA: [55, 65],
    PETG: [60, 80],
    TPU: [30, 35],
    PVA: [55, 65],
    PCTG: [65, 85],
    PET: [80, 100],
    ABS: [90, 100],
    ASA: [90, 100],
    PA: [60, 100],
    PC: [80, 100],
    'PLA CF': [55, 65],
    'PETG CF': [60, 80],
    'PET CF': [70, 100],
    'ABS GF': [90, 100],
    'ASA CF': [90, 100],
    'PA6 CF': [60, 100]
  };
  const BED_ALIASES = {
    NYLON: 'PA',
    'PA NYLON': 'PA',
    'PA (NYLON)': 'PA',
    PA6: 'PA',
    'PLA+': 'PLA',
    'PETG+': 'PETG'
  };

  function bedRow(material) {
    if (typeof material !== 'string') return null;
    const word = material
      .toUpperCase()
      .replace(/[-_]/g, ' ')
      .split(/\s+/)
      .filter(Boolean)
      .join(' ');
    const row = BED_ALIASES[word] || word;
    return Object.prototype.hasOwnProperty.call(BED_TABLE, row) ? row : null;
  }

  /* The sentences for a head whose bed temperatures fall outside the table's range, or [] when they sit inside it or the material has no row.
   * `head` is how the head is named ("T1 (PETG)"); `bed` and `first` are the filament's bed and first-layer bed in degrees, or null. */
  function bedWords(head, material, bed, first) {
    const row = bedRow(material);
    if (!row) return [];
    const [low, high] = BED_TABLE[row],
      out = [];
    const outside = n => Number.isFinite(n) && (n < low || n > high);

    if (outside(bed))
      out.push(
        `${head} bed is set to ${bed} °C, outside the ${low} to ${high} °C Snapmaker's guide gives for ${row} on the textured PEI plate.`
      );
    if (outside(first))
      out.push(
        `${head} first-layer bed is set to ${first} °C, outside the ${low} to ${high} °C Snapmaker's guide gives for ${row} on the textured PEI plate.`
      );

    return out;
  }

  /* ---- the page ---------------------------------------------------------------------------------------------------------------------- */
  async function load(read) {
    const [prices, history] = await Promise.all([
      read('/api/cost/settings').catch(() => null),
      read('/api/prints/facts').catch(() => null)
    ]);
    return { prices, history };
  }

  return {
    cost,
    timeFact,
    corrected,
    factWords,
    money,
    load,
    round2,
    bedRow,
    bedWords,
    BED_TABLE,
    BED_ALIASES,
    FALLBACK_PRICE_PER_KG,
    MIN_HISTORY
  };
})();

window.SlicerEstimates = SlicerEstimates;

/* The colour checker's shared drawings and words (frontend/colour-look.js) in Node: every state says something, the
 * colour's name comes from the server when it sends one, and text from a sensor or a file is escaped. Prints one line
 * per check ("ok ..." or "FAIL ..."); tests/test_colour_look.py runs it. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.window = globalThis;

globalThis.esc = s =>
  String(s == null ? '' : s).replace(
    /[&<>"']/g,
    c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]
  );

for (const file of ['colour-guide.js', 'colour-look.js']) {
  vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'frontend', file), 'utf8'), {
    filename: file
  });
}

const L = globalThis.ColourLook;

let failed = 0;

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (!ok) failed++;
};

const raw = peak => ({
  f1: 100,
  f2: 200,
  f3: 300,
  f4: 400,
  f5: 500,
  f6: 600,
  f7: peak,
  f8: 700,
  clear: 900,
  nir: 50
});

/* never an empty answer */
const statuses = [
  undefined,
  'no_sensor',
  'no_reading',
  'stale',
  'unreadable',
  'uncalibrated',
  'low_confidence',
  'reading',
  'something_new'
];

for (const status of statuses) {
  const s = L.state(status ? { status } : null);
  check(
    s.title.trim() && s.words.trim() && ['ok', 'warn', 'wait', 'off'].includes(s.tone),
    `${status || 'nothing'} still has a title, words and a tone`
  );
  const html = L.hero(status ? { status } : null, { act: true });
  check(
    /class="cl-strand"/.test(html) && /cl-title">[^<]+</.test(html),
    `${status || 'nothing'} draws the strand and a title`
  );
}

check(
  L.state({ status: 'reading' }).tone !== 'ok',
  'a reading with no colour is not shown as a colour'
);
check(
  L.state({ status: 'reading', detected_hex: 'red' }).hex === '',
  'a colour that is not #RRGGBB is never painted'
);

/* a real reading */
const seen = L.state({ status: 'reading', detected_hex: '#F26A1B', age_s: 2.4 });

check(
  seen.tone === 'ok' &&
    seen.hex === '#f26a1b' &&
    /^Sees /.test(seen.title) &&
    /2 s ago/.test(seen.words),
  'a reading names the colour and how old it is'
);
check(
  L.state({ status: 'reading', detected_hex: '#ffb3b3', detected_name: 'light red' }).name ===
    'light red',
  "the server's colour name wins, so every screen says the same word"
);
check(
  L.name('#ffb3b3', 'light red') === 'light red' && L.name('#00ff00').length > 0,
  'a colour always has a name'
);
check(
  /Demo reading/.test(
    L.state({ status: 'reading', detected_hex: '#123456', simulated: true }).words
  ),
  'a demo reading says it is a demo'
);
check(
  /Last steady colour, 4 s ago/.test(
    L.state({ status: 'reading', detected_hex: '#123456', held: true, age_s: 4 }).words
  ),
  'a held reading says it is the last steady one'
);
check(
  /data-hex="#f26a1b"/.test(L.strand('#F26A1B')) && /data-has="0"/.test(L.strand('')),
  'the strand carries the colour it shows, or an outline without one'
);

/* the fix button goes to the right step */
const step = st => (L.hero(st, { act: true }).match(/data-cl-step="(\w+)"/) || [])[1];

check(step(null) === 'build', 'no checker opens the build step');
check(step({ status: 'stale' }) === 'connect', 'an old reading opens the connection step');
check(
  step({ status: 'uncalibrated', calibration: { state: 'needs_white' } }) === 'cal',
  'no white card opens step 6'
);
check(
  step({ status: 'unreadable', reading: { quality_flags: ['saturated'] } }) === 'gain',
  'too much light opens the brightness step'
);
check(
  step({ status: 'reading', detected_hex: '#123456' }) === undefined,
  'a good reading has no fix button'
);
check(
  /data-cl-head="T1"/.test(L.hero({ status: 'stale' }, { act: true, head: 'T1' })),
  'the fix button names the head'
);

/* comparing colours */
const cmp = L.compare(
  [
    { who: 'The file asks for', hex: '#FF0000' },
    { who: '<b>x</b>', hex: '' }
  ],
  'mismatch',
  'You can still print.'
);

check(
  /Different colour/.test(cmp) && /You can still print/.test(cmp),
  'a different colour says so and that printing is still allowed'
);
check(!/<b>x<\/b>/.test(cmp) && /&lt;b&gt;/.test(cmp), 'text from outside is escaped');
check(
  /No colour/.test(cmp) && /background:#ff0000/.test(cmp),
  'a missing colour says so in words, a known one is painted'
);

/* the light strip */
const spec = L.spectrum({ raw: raw(30000), quality_flags: [], settings: { full_scale: 65535 } });

check((spec.match(/class="cs-bar cl-band/g) || []).length === 8, 'eight bands of light');
check(
  /cl-best[^>]*title="630 nm/.test(spec) &&
    /mostly|Most of the light coming back is orange, at 46 %/.test(spec),
  'the strongest band is marked and named with its share of the range'
);
check(
  /not yet a colour/.test(spec) &&
    !/not yet a colour/.test(L.spectrum({ raw: raw(3000) }, { calibrated: true })),
  'it says the bars are light, not yet a colour, until the white card is recorded'
);
check(
  /Too much light/.test(L.spectrum({ raw: raw(65535), quality_flags: ['saturated'] })),
  'too much light says how to fix it'
);
check(/No light reading yet/.test(L.spectrum(null)), 'no reading still says something');
check(
  /<\/i>[^<]+</.test(L.pill({ status: 'reading', detected_hex: '#f26a1b' })) &&
    /Waiting/.test(L.pill({ status: 'no_reading' })),
  'the small pill always has words'
);

console.log(failed ? `${failed} failed` : 'all passed');
process.exit(failed ? 1 : 0);

/* The colour checker window's guidance (frontend/colour-guide.js) and its report text (frontend/colour-report.js) in Node: both are plain
 * decisions and words with no page behind them. Prints one line per check ("ok ..." or "FAIL ..."); tests/test_colour_guide.py runs it. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.window = globalThis;
for (const file of ['colour-guide.js', 'colour-report.js']) {
  vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'frontend', file), 'utf8'), {
    filename: file
  });
}

const G = globalThis.ColourGuide;
const R = globalThis.ColourReport;

let failed = 0;

const check = (ok, what) => {
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
  if (!ok) failed++;
};

const bands = peak => ({
  f1: 100,
  f2: peak / 2,
  f3: peak,
  f4: peak / 3,
  f5: 90,
  f6: 80,
  f7: 70,
  f8: 60
});

const reading = (peak, flags, full) => ({
  raw: bands(peak),
  quality_flags: flags || [],
  settings: full ? { full_scale: full } : {}
});

/* how bright a reading is */
check(G.level(reading(32768)) === 50, "half the chip's range reads as 50 %");
check(
  G.level(reading(1000, [], 1000)) === 100,
  "the chip's own full scale is used when the reading names it"
);
check(G.level(null) === 0 && G.level({}) === 0, 'no reading is 0 %, not an error');

/* the line above the meter */
check(G.readingState(null).key === 'none', 'no reading yet is its own state');
check(
  G.readingState(reading(60000, ['saturated'])).key === 'clipping' &&
    G.readingState(reading(60000, ['saturated'])).tone === 'bad',
  'a saturated reading is clipping and bad'
);
check(
  G.readingState(reading(30000, ['unstable'])).key === 'moving',
  'an unstable reading is moving'
);
check(G.readingState(reading(50, ['low_light'])).key === 'dim', 'a low-light reading is dim');
check(
  G.readingState(reading(30000, ['unstable', 'saturated'])).key === 'clipping',
  'clipping outranks moving'
);
check(
  /50 %/.test(G.readingState(reading(32768)).words) &&
    G.readingState(reading(32768)).key === 'steady',
  'a clean reading says how bright it is'
);

/* may this reading be a reference? */
const white = G.judge(reading(32768), 'white');

check(
  white.ok && white.flags.length === 0 && !white.what && !white.fix,
  'a clean reading can be the white reference'
);
const clip = G.judge(reading(65535, ['saturated']), 'white');

check(
  !clip.ok &&
    clip.flag === 'saturated' &&
    clip.fixable &&
    /clipping/.test(clip.what) &&
    /Find the right brightness/.test(clip.fix),
  'a clipped white is fixable and the words point at Find the right brightness'
);
const dim = G.judge(reading(40, ['low_light']), 'white');

check(!dim.ok && dim.flag === 'low_light' && dim.fixable, 'a dim white is fixable');
const moving = G.judge(reading(30000, ['unstable']), 'white');

check(
  !moving.ok && moving.flag === 'unstable' && !moving.fixable && /steady|shakes/.test(moving.fix),
  'a moving white is never fixed by changing the brightness; the words say to hold it steady'
);
const both = G.judge(reading(65535, ['saturated', 'unstable']), 'white');

check(
  both.flag === 'saturated' && !both.fixable,
  'clipping and moving together: the brightness is not touched while the target moves'
);
check(
  G.judge(reading(40, ['low_light']), 'dark').ok,
  'a dark reference is dim on purpose: low light never stops it'
);
check(
  !G.judge(reading(300, ['unstable']), 'dark').ok &&
    G.judge(reading(300, ['unstable']), 'dark').flag === 'unstable',
  'a dark reading that is moving stops, in words, as the server refuses it too'
);
const leak = G.judge(reading(65535, ['saturated']), 'dark');

check(
  !leak.ok && !leak.fixable && /lid|open space/.test(leak.fix),
  'a dark reading that clips is a light leak: the words say close the lid or point at open space'
);
check(
  !G.judge(reading(30000, ['made_up_flag']), 'white').ok &&
    G.judge(reading(30000, ['made_up_flag']), 'white').what.length > 0,
  'a flag nobody listed still stops the reading and still has words'
);

/* the light's next setting */
check(
  [20, 12, 10, 8, 6, 5, 4].map(v => G.dimmer(v)).join() === '10,10,6,6,4,4,',
  'the light goes 20 or 12 to 10, then 6, then 4, then nowhere'
);
check(
  G.dimmer(undefined) === 6 && G.dimmer(null) === 6,
  'an unknown light is treated as the default 10 mA and goes to 6'
);

/* the brightness answer in words */
check(
  /lowered to 6 mA/.test(G.brightnessWords({ ok: true, message: 'Done.' }, 6)) &&
    !/lowered/.test(G.brightnessWords({ ok: true, message: 'Done.' }, 0)),
  'a success mentions the light only when the window lowered it'
);
for (const [code, word] of [
  ['too_bright', /further from the sensor/],
  ['too_dark', /5 mm/],
  ['unsettled', /Hold the white target still/],
  ['led_off', /light is off/]
]) {
  check(
    word.test(G.brightnessWords({ ok: false, code }, 0)),
    `the answer "${code}" says what to do`
  );
}

check(
  G.brightnessWords({ ok: false, code: 'brand_new', message: 'Odd.' }, 0) === 'Odd.' &&
    /did not answer/.test(G.brightnessWords({ ok: false }, 0)),
  'an answer with a code nobody listed shows its own message, or says the sensor did not answer'
);

/* a strand in step 7 */
check(
  G.strandWords(['unstable']) === 'The reading is moving: hold the strand still.',
  'a moving strand says to hold it still'
);
check(
  G.strandWords(['saturated', 'low_light']).split('. ').length >= 2 ||
    G.strandWords(['saturated', 'low_light']).split(': ').length >= 3,
  'two flags give two sentences'
);
check(G.strandWords([]) === '', 'no flags, no words');

/* where the person is */
const none = {
  build: false,
  connect: false,
  find: false,
  test: false,
  gain: false,
  cal: false,
  done: false
};

check(
  G.next(none).key === 'build' && G.next(none).number === 1 && /step 2/.test(G.next(none).words),
  'nothing done: build it, and the words point on to step 2 for the Wi-Fi or USB'
);
check(
  G.next({ ...none, connect: true }).key === 'find',
  'connected, none found: wait for it in step 3'
);
const waiting = G.next({ ...none, connect: true }, { waiting: 1 });

check(
  waiting.key === 'find' && /waiting in step 3/.test(waiting.words),
  'a Pico is waiting for a head: say so'
);
check(G.next({ ...none, connect: true, find: true }).key === 'test', 'found: run the channel test');
check(
  G.next({ ...none, connect: true, find: true, test: true }).key === 'gain',
  'tested: set the brightness'
);
check(
  G.next({ ...none, connect: true, find: true, test: true, gain: true }).key === 'cal',
  'bright enough: record the references'
);
check(
  G.next({ ...none, connect: true, find: true, gain: true }).key === 'cal',
  'the channel test is advice: nobody is sent back to it once the brightness is set'
);
check(
  G.next({ ...none, connect: true, find: true, cal: true }).key === 'done',
  'references recorded: put a strand in front of it'
);
const finished = G.next({
  ...none,
  connect: true,
  find: true,
  test: true,
  gain: true,
  cal: true,
  done: true
});

check(
  finished.key === 'finished' && finished.number === 0,
  'everything done: it says so, with no step to go to'
);
const quiet = G.next(
  { ...none, connect: true, find: true, gain: true, cal: true, done: true },
  { quietFor: G.QUIET_AFTER_S }
);

check(
  quiet.key === 'quiet' && /12 seconds/.test(quiet.words),
  'a Pico silent for 12 seconds is named, whatever step the person is on'
);
check(
  G.next({ ...none, connect: true, find: true }, { quietFor: G.QUIET_AFTER_S - 1 }).key === 'test',
  'a gap under 12 seconds is normal and says nothing'
);

/* the report for a message */
const base = {
  when: 'now',
  version: '1',
  firmware: '1.0.1',
  connection: {},
  marks: [
    ['connect', 'ok'],
    ['cal', 'todo']
  ],
  sensors: [],
  unassigned: [],
  usb: {},
  test: {},
  secrets: ['HomeNet', 'correct-horse']
};
const text = R.text({
  ...base,
  calNote: { ok: true, message: 'White reference recorded on HomeNet.', notes: ['Close the lid.'] },
  gainNote: { ok: false, message: 'Too dark with correct-horse.' }
});

check(
  /Last reference: recorded: White reference recorded on <hidden>\. \(Close the lid\.\)/.test(text),
  'the report says the last reference was recorded, with the notes'
);
check(
  !/HomeNet|correct-horse/.test(text),
  'the report blanks the Wi-Fi name and password wherever they appear'
);
check(/Brightness: failed/.test(text), 'a failed brightness is called failed');
check(
  /Last reference: not recorded: Wait for a new reading/.test(
    R.text({ ...base, calNote: { ok: false, message: 'Wait for a new reading.' } })
  ),
  'a refused reference is called not recorded, with the reason'
);
check(
  !/undefined|null|NaN/.test(R.text(base)),
  'a report with nothing in it holds no undefined, null or NaN'
);

process.exit(failed ? 1 : 0);

/* colour-guide.js: what the colour checker's setup window tells you to do next, and why a reading cannot be used yet.
 *
 * Words and decisions only: no page, no requests, so Node can run it (tests/test_colour_guide.py) and colour-setup.js draws it.
 * Loads before colour-setup.js. A reading is the server's: { raw, quality_flags, settings: { full_scale } }. */
const ColourGuide = (() => {
  const BAND_NAMES = ['f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8'];
  const FULL_SCALE = 65535;
  const QUIET_AFTER_S = 12; // a Pico sends about every 2 s: this long without one means something is wrong
  const PRIORITY = ['saturated', 'low_light', 'unstable'];

  /* The brightest of the eight bands as a share of what the chip can count, in percent with one decimal. */
  function level(reading) {
    const full = Number(reading && reading.settings && reading.settings.full_scale) || FULL_SCALE;
    const top = Math.max(
      0,
      ...BAND_NAMES.map(name => Number(reading && reading.raw && reading.raw[name]) || 0)
    );
    return Math.round((top / full) * 1000) / 10;
  }

  /* How the latest reading looks right now, whatever it is for: a line for the meter in step 6. */
  function readingState(reading) {
    if (!reading) return { key: 'none', tone: 'wait', level: 0, words: 'No reading yet.' };
    const flags = reading.quality_flags || [];
    const here = level(reading);

    if (flags.includes('saturated'))
      return {
        key: 'clipping',
        tone: 'bad',
        level: here,
        words: 'Clipping: more light reaches the sensor than it can count.'
      };

    if (flags.includes('unstable'))
      return {
        key: 'moving',
        tone: 'wait',
        level: here,
        words: 'Moving: something in front of the sensor is changing.'
      };

    if (flags.includes('low_light'))
      return {
        key: 'dim',
        tone: 'wait',
        level: here,
        words: 'Very dim: almost no light reaches the sensor.'
      };

    return {
      key: 'steady',
      tone: 'ok',
      level: here,
      words: `Steady: the brightest band is at ${here} % of the chip's range.`
    };
  }

  /* Why a reading cannot be a reference, and what to do. `job` is 'white' (the target in place) or 'dark' (the target taken
   * away); a dark reference is dim on purpose, so low light never stops it. */
  const REFUSAL = {
    white: {
      saturated: [
        'The sensor is clipping, so the white target is brighter than the chip can count.',
        'Press Find the right brightness with the white target in place, then try again.'
      ],
      low_light: [
        'Almost no light reached the sensor.',
        "Hold the white target flat in front of the sensor, and check that the sensor's light is on."
      ],
      unstable: [
        'The reading kept moving.',
        'Rest the white target flat on something steady, or put it in the holder, so nothing shakes.'
      ]
    },
    dark: {
      saturated: [
        'A lot of light reached the sensor.',
        'In the holder, close the lid. On the bench, point the sensor into open space away from lamps and surfaces.'
      ],
      unstable: [
        'The reading kept moving.',
        'Keep the sensor still and nothing moving in front of it.'
      ]
    }
  };

  /* Can this reading be a reference for `job`? `fixable` means the window can lower or raise the brightness itself. */
  function judge(reading, job) {
    const flags = ((reading && reading.quality_flags) || []).filter(
      f => !(job === 'dark' && f === 'low_light')
    );
    const flag = PRIORITY.find(f => flags.includes(f)) || flags[0] || null;
    const pair = (REFUSAL[job] && REFUSAL[job][flag]) || [
      'The sensor flagged this reading.',
      "Fix the light or the target's position and try again."
    ];

    return {
      ok: flags.length === 0,
      flag,
      flags,
      level: level(reading),
      fixable:
        job === 'white' &&
        !flags.includes('unstable') &&
        (flag === 'saturated' || flag === 'low_light'),
      what: flag ? pair[0] : '',
      fix: flag ? pair[1] : ''
    };
  }

  /* What a flagged reading means when a strand is in front of the sensor (step 7). */
  function strandWords(flags) {
    const parts = [];
    if (flags.includes('saturated'))
      parts.push(
        "Too much light reaches the sensor: check the holder's lid and the light setting."
      );
    if (flags.includes('low_light'))
      parts.push('Almost no light reaches the sensor: is the strand in front of it?');
    if (flags.includes('unstable')) parts.push('The reading is moving: hold the strand still.');
    return parts.join(' ');
  }

  /* After the brightness command, in words. `result` is { ok, code, message }; `lowered` is the light's setting when the window
   * had to lower it. */
  function brightnessWords(result, lowered) {
    if (result.ok) {
      const tail = lowered ? ` The light was lowered to ${lowered} mA to get there.` : '';
      return `${result.message}${tail}`;
    }
    switch (result.code) {
      case 'too_bright':
        return 'Still too bright with the dimmest light and the lowest gain. Move the white target a little further from the sensor and try again.';
      case 'too_dark':
        return 'Almost no light even at the highest gain. Put the white target flat in front of the sensor, about 5 mm away, and try again.';
      case 'unsettled':
        return 'The light level kept changing. Hold the white target still and try again.';
      case 'led_off':
        return 'The sensor\'s light is off. Press Apply under "Or set the gain and the light by hand" to turn it on.';
      default:
        return result.message || 'The sensor did not answer.';
    }
  }

  /* The light's next setting when it is too bright: 20 or more goes to 10, then 6, then the lowest the chip allows (4). */
  function dimmer(led) {
    const now = Number(led) || 10;
    if (now > 10) return 10;
    if (now > 6) return 6;
    return now > 4 ? 4 : null;
  }

  /* Where the person is, and what to do. `marks` says which steps are done; `facts` is { waiting, quietFor, head }.
   * The channel test is advice: nobody is sent back to it once the brightness or a reference exists. */
  const NEXT = {
    build: [
      1,
      'Print the holder, put the program on the Pico and wire the sensor to it. Then, in step 2, give the Pico your Wi-Fi details or plug it in with the USB cable, and power it.'
    ],
    find: [
      3,
      'Wait for the Pico to show up in step 3 (up to a minute), then give it a head and press Assign.'
    ],
    test: [4, 'Run the channel test. It takes two quick readings and proves every band works.'],
    gain: [5, 'Put the white target where the filament goes and press Find the right brightness.'],
    cal: [
      6,
      'Record the white reference. Hold the white target still in front of the sensor, then press the button. The window waits for a steady reading by itself.'
    ],
    done: [7, 'Put a strand of filament in front of the sensor. Its colour shows up in step 7.']
  };

  function next(marks, facts = {}) {
    const pick = key => ({
      key,
      number: NEXT[key][0],
      words: NEXT[key][1],
      title: `Next, step ${NEXT[key][0]}`
    });

    if (facts.quietFor >= QUIET_AFTER_S) {
      return {
        key: 'quiet',
        number: 0,
        title: 'The Pico has gone quiet',
        words: `No reading for ${Math.round(facts.quietFor)} seconds. Check that the Pico has power and that Deja Vu1 is running on this computer. The Pico's own light says more: see "What the Pico's light means" in step 3.`
      };
    }

    if (!marks.connect) return pick('build');
    if (!marks.find) {
      const found = Number(facts.waiting) > 0;
      return found
        ? {
            key: 'find',
            number: 3,
            title: 'Next, step 3',
            words: 'A colour checker is waiting in step 3. Choose a head and press Assign.'
          }
        : pick('find');
    }

    if (marks.done && marks.cal)
      return {
        key: 'finished',
        number: 0,
        title: 'Set up',
        words:
          'Everything is set up. Confirm Print now shows what the sensor reads next to the colour your file asks for.'
      };

    if (!marks.cal) {
      if (!marks.test && !marks.gain) return pick('test');
      if (!marks.gain) return pick('gain');
      return pick('cal');
    }

    return pick('done');
  }

  return { level, readingState, judge, strandWords, brightnessWords, dimmer, next, QUIET_AFTER_S };
})();
window.ColourGuide = ColourGuide;

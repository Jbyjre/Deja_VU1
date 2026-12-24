/* colour-look.js: how the colour checker's reading looks, everywhere it shows.
 *
 * One plain answer for every state of a head's checker (never an empty box), and four ways to draw it:
 *   strand(hex)     a strand of filament passing the sensor's window, in the colour it sees (the setup window, the card)
 *   hero(sensor)    that strand with the answer in words beside it ("Sees orange") and the one thing to do next
 *   compare(rows)   the file's colour, the printer's report and the checker's view side by side (Confirm Print, the card)
 *   spectrum(read)  the eight bands of light as a rainbow strip with plain colour names (setup step 4)
 *   pill(sensor)    a dot and a name for small places (the 3D twin's spool card, the page bar)
 * The words come from the sensor's status; nothing here decides whether a print may start (the checker only advises).
 * Pure functions on plain objects, so the tests run them in Node. Needs esc() and, when it is on the page, I18n and colourWords(). */
const ColourLook = (() => {
  const HEX = /^#[0-9a-f]{6}$/i;

  /* The page's translator when it is loaded, asked at the moment a text is drawn; the English words otherwise (Node). */
  const I18n = {
    t: text => {
      const real = typeof window !== 'undefined' && window.I18n;
      return real && real.t ? real.t(text) : text;
    }
  };

  const safe = text =>
    typeof esc === 'function'
      ? esc(text)
      : String(text == null ? '' : text)
          .replace(/&/g, '&amp;')
          .replace(/</g, '&lt;')
          .replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;')
          .replace(/'/g, '&#39;');

  let uid = 0;

  /* The names the server gives (colour_map.colour_name). Each is listed whole so a language can translate it. */
  const serverNames = () => ({
    white: I18n.t('white'),
    black: I18n.t('black'),
    grey: I18n.t('grey'),
    'light grey': I18n.t('light grey'),
    'dark grey': I18n.t('dark grey'),
    brown: I18n.t('brown'),
    pink: I18n.t('pink'),
    magenta: I18n.t('magenta'),
    red: I18n.t('red'),
    'dark red': I18n.t('dark red'),
    'light red': I18n.t('light red'),
    orange: I18n.t('orange'),
    'dark orange': I18n.t('dark orange'),
    'light orange': I18n.t('light orange'),
    yellow: I18n.t('yellow'),
    'dark yellow': I18n.t('dark yellow'),
    'light yellow': I18n.t('light yellow'),
    green: I18n.t('green'),
    'dark green': I18n.t('dark green'),
    'light green': I18n.t('light green'),
    teal: I18n.t('teal'),
    'dark teal': I18n.t('dark teal'),
    'light teal': I18n.t('light teal'),
    blue: I18n.t('blue'),
    'dark blue': I18n.t('dark blue'),
    'light blue': I18n.t('light blue'),
    purple: I18n.t('purple'),
    'dark purple': I18n.t('dark purple'),
    'light purple': I18n.t('light purple')
  });

  /* A colour's name: the server's when it sent one (so a sentence from the server and the screen say the same word),
   * otherwise the page's own namer. */
  function name(hex, given) {
    const names = given ? serverNames() : null;
    if (names && Object.prototype.hasOwnProperty.call(names, given)) return names[given];
    if (!HEX.test(hex || '')) return '';
    return (typeof colourWords === 'function' && colourWords(hex)) || hex.toLowerCase(); // never an empty name
  }

  /* -- colour arithmetic for the shading (sRGB, enough for a highlight and a shadow) ---------------------------- */
  const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

  const hexOf = parts =>
    '#' +
    parts
      .map(v =>
        Math.round(Math.max(0, Math.min(255, v)))
          .toString(16)
          .padStart(2, '0')
      )
      .join('');

  const mix = (hex, toward, t) => hexOf(rgb(hex).map((v, i) => v + (rgb(toward)[i] - v) * t));

  /* Relative luminance (WCAG), to pick a readable mark on top of the colour. */
  function luminance(hex) {
    const [r, g, b] = rgb(hex).map(v => {
      const c = v / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  /* -- the answer for one head ------------------------------------------------------------------------------------ */

  /* tone: ok (a colour), warn (something to fix), wait (nothing new yet), off (no checker).
   * step: the setup step that fixes it (connect, find, gain, cal, done), or '' when nothing needs doing. */
  function state(sensor) {
    const s = sensor || {};
    const hex = HEX.test(s.detected_hex || '') ? s.detected_hex.toLowerCase() : '';
    const age = s.age_s == null ? null : Math.max(0, Math.floor(s.age_s));
    const cal = s.calibration || {};
    const flags = (s.reading && s.reading.quality_flags) || [];
    const base = {
      tone: 'wait',
      hex: '',
      name: '',
      step: '',
      title: '',
      words: '',
      age,
      simulated: !!s.simulated,
      status: s.status || 'no_sensor'
    };

    if (!s.status || s.status === 'no_sensor') {
      return {
        ...base,
        tone: 'off',
        step: 'build',
        title: I18n.t('No colour checker on this head'),
        words: I18n.t('Set up the colour checker to see the colour of the filament here.')
      };
    }

    if (s.status === 'reading' && hex) {
      const n = name(hex, s.detected_name);

      return {
        ...base,
        tone: 'ok',
        hex,
        name: n,
        title: `Sees ${n}`,
        words: s.simulated
          ? I18n.t('Demo reading. No sensor is connected.')
          : s.held
            ? `Last steady colour, ${age} s ago. Hold the strand still.`
            : age == null
              ? I18n.t('Fresh reading.')
              : `Read ${age} s ago.`
      };
    }

    if (s.status === 'stale') {
      return {
        ...base,
        step: 'connect',
        title: I18n.t('The last reading is old'),
        words: I18n.t(
          'The checker stopped sending. Check its power and its Wi-Fi, or the USB cable.'
        )
      };
    }

    if (s.status === 'unreadable') {
      const why =
        typeof ColourGuide !== 'undefined' && ColourGuide.strandWords && flags.length
          ? ColourGuide.strandWords(flags)
          : '';

      return {
        ...base,
        tone: 'warn',
        step: flags.includes('saturated') || flags.includes('low_light') ? 'gain' : 'done',
        title: I18n.t("Can't see the filament clearly"),
        words:
          why ||
          I18n.t(
            'Close the lid, keep the strand still in the window, then wait for the next reading.'
          )
      };
    }

    if (s.status === 'uncalibrated') {
      const changed = cal.state === 'settings_changed';
      return {
        ...base,
        tone: 'warn',
        step: 'cal',
        title: changed ? I18n.t('The brightness changed') : I18n.t('Needs the white card'),
        words: changed
          ? I18n.t('Record the white reference again so the colours stay true.')
          : I18n.t(
              'Light is arriving. Record the white reference in step 6 and the colour shows here.'
            )
      };
    }

    if (s.status === 'low_confidence') {
      return {
        ...base,
        tone: 'warn',
        step: 'done',
        title: I18n.t('Not sure of this colour'),
        words: I18n.t('Hold the strand still in the window, or try another piece of filament.')
      };
    }

    return {
      ...base,
      step: 'connect',
      title: I18n.t('Waiting for the first reading'),
      words: I18n.t('Check the checker has power, and is on the same Wi-Fi or plugged in by USB.')
    };
  }

  /* -- drawings -------------------------------------------------------------------------------------------------- */

  /* A strand of filament passing the sensor's window. Without a colour the strand is an outline, so the drawing is
   * never blank and never pretends. size: 'big' (setup window), 'mid' (card), 'small' (lists). */
  function strand(hex, opts) {
    const o = opts || {};
    const size = o.size || 'mid';
    const id = `cl${++uid}`;
    const has = HEX.test(hex || '');
    const c = has ? hex.toLowerCase() : '';
    const label =
      o.label ||
      (has ? `Filament the sensor sees as ${name(c, o.given)}` : I18n.t('No colour to show yet'));
    const fill = has
      ? `<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="${mix(c, '#ffffff', 0.55)}"/><stop offset=".28" stop-color="${mix(c, '#ffffff', 0.12)}"/>
          <stop offset=".62" stop-color="${c}"/><stop offset="1" stop-color="${mix(c, '#000000', 0.45)}"/></linearGradient>`
      : '';
    const body = has
      ? `<rect class="cl-fil" x="0" y="34" width="240" height="22" rx="11" fill="url(#${id})"/>
         <rect class="cl-sheen" x="-60" y="37" width="46" height="5" rx="2.5" fill="#ffffff" opacity=".45"/>`
      : '<rect class="cl-fil cl-none" x="2" y="35" width="236" height="20" rx="10" fill="none" stroke-dasharray="5 5"/>';

    return `<svg class="cl-strand" data-size="${size}" data-has="${has ? '1' : '0'}" viewBox="0 0 240 90" role="img" aria-label="${safe(label)}"${has ? ` data-hex="${c}"` : ''}>
      <defs>${fill}</defs>
      <path class="cl-beam" d="M108 22 L96 34 L144 34 L132 22 Z"/>
      ${body}
      <rect class="cl-box" x="92" y="2" width="56" height="22" rx="5"/>
      <rect class="cl-eye" x="112" y="16" width="16" height="6" rx="2"/>
      <rect class="cl-box" x="92" y="66" width="56" height="22" rx="5"/>
      <rect class="cl-box cl-clip" x="88" y="30" width="6" height="30" rx="2"/>
      <rect class="cl-box cl-clip" x="146" y="30" width="6" height="30" rx="2"/>
    </svg>`;
  }

  /* The answer, large: the strand, the words, and the one button that fixes what is missing.
   * opts.head names the head, opts.act adds the button (data-cl-step, handled by the page that shows it). */
  function hero(sensor, opts) {
    const o = opts || {};
    const s = state(sensor);
    const ink = s.hex && luminance(s.hex) > 0.6 ? 'dark' : 'light';
    const named = o.head && names[o.head];
    const headText = o.head ? (named ? `Head ${o.head}, ${named}` : `Head ${o.head}`) : '';
    const button =
      o.act && s.step && s.tone !== 'ok'
        ? `<button type="button" class="btn small${s.tone === 'off' ? ' primary' : ''}" data-cl-step="${s.step}"${o.head ? ` data-cl-head="${safe(o.head)}"` : ''}>${safe(o.actLabel || fixLabels()[s.step] || I18n.t('Open the setup'))}</button>`
        : '';

    return `<div class="cl-hero" data-tone="${s.tone}" data-size="${o.size || 'mid'}" data-status="${safe(s.status)}">
      ${strand(s.hex, { size: o.size || 'mid', given: sensor && sensor.detected_name })}
      <div class="cl-say">
        ${headText ? `<span class="cl-head">${safe(headText)}</span>` : ''}
        <strong class="cl-title">${safe(s.title)}</strong>
        ${s.hex ? `<span class="cl-code" data-ink="${ink}"><i style="background:${s.hex}"></i>${s.hex}</span>` : ''}
        <span class="cl-words">${safe(s.words)}</span>
        ${button}
      </div>
    </div>`;
  }

  const fixLabels = () => ({
    build: I18n.t('Set up the colour checker'),
    connect: I18n.t('Check the connection'),
    find: I18n.t('Give it a head'),
    gain: I18n.t('Fix the brightness'),
    cal: I18n.t('Record the white card'),
    done: I18n.t('Check the colour')
  });

  /* Two or three colours side by side. rows: [{ who, hex, name }] in order (the file, the printer, the checker); a row
   * without a colour says so in words. verdict: match | close | mismatch | '' with the sentence under it. */
  function compare(rows, verdict, sentence) {
    const tiles = rows
      .map(row => {
        const has = HEX.test(row.hex || '');
        const n = has ? row.name || name(row.hex, row.given) : '';
        return `<div class="cl-tile" data-has="${has ? '1' : '0'}">
        <span class="cl-swatch"${has ? ` style="background:${row.hex.toLowerCase()}"` : ''}></span>
        <span class="cl-who">${safe(row.who)}</span>
        <strong>${safe(has ? n : row.none || I18n.t('No colour'))}</strong>
        ${has ? `<code>${row.hex.toLowerCase()}</code>` : ''}
      </div>`;
      })
      .join('<span class="cl-vs" aria-hidden="true"></span>');
    const mark =
      {
        match: I18n.t('Same colour'),
        close: I18n.t('Close, worth a look'),
        mismatch: I18n.t('Different colour')
      }[verdict] || '';

    return `<div class="cl-compare" data-verdict="${safe(verdict || '')}">
      <div class="cl-tiles">${tiles}</div>
      ${mark || sentence ? `<p class="cl-verdict">${mark ? `<b>${safe(mark)}</b> ` : ''}${safe(sentence || '')}</p>` : ''}
    </div>`;
  }

  /* The sensor's eight bands as colours people know, strongest light marked. This is light coming back, not yet a
   * colour: the sentence under it says so until the white card is recorded. */
  const bands = () => [
    ['f1', 415, I18n.t('violet'), 'oklch(52% 0.2 300)'],
    ['f2', 445, I18n.t('deep blue'), 'oklch(50% 0.2 270)'],
    ['f3', 480, I18n.t('blue'), 'oklch(62% 0.16 245)'],
    ['f4', 515, I18n.t('cyan'), 'oklch(72% 0.13 195)'],
    ['f5', 555, I18n.t('green'), 'oklch(74% 0.18 140)'],
    ['f6', 590, I18n.t('yellow'), 'oklch(85% 0.17 95)'],
    ['f7', 630, I18n.t('orange'), 'oklch(70% 0.18 50)'],
    ['f8', 680, I18n.t('red'), 'oklch(58% 0.2 27)']
  ];

  function spectrum(reading, opts) {
    const o = opts || {};
    if (!reading || !reading.raw) {
      return `<div class="cl-spectrum" data-empty="1"><p class="cl-spec-say">${safe(I18n.t('No light reading yet. Once the checker sends one, the eight colours of light it sees show here.'))}</p></div>`;
    }
    const full = (reading.settings && reading.settings.full_scale) || 65535;
    const BANDS = bands();
    const values = BANDS.map(([key]) => Math.max(0, Number(reading.raw[key] || 0)));
    const top = Math.max(full * 0.1, ...values);
    const best = values.indexOf(Math.max(...values));
    const level = Math.round((Math.max(...values) / full) * 100);
    const bars = BANDS.map(([key, nm, word, paint], i) => {
      const share = Math.max(0.03, Math.min(1, values[i] / top));
      return `<div class="cs-bar cl-band${i === best ? ' cl-best' : ''}" title="${nm} nm: ${values[i]}">
        <span class="cl-band-fill" style="--fill:${paint};--share:${share.toFixed(3)}"></span>
        <span class="cl-band-name">${safe(word)}</span>
      </div>`;
    }).join('');
    const flags = reading.quality_flags || [];
    const say = flags.includes('saturated')
      ? I18n.t(
          'Too much light: the brightest colour is off the scale. Press Find the right brightness.'
        )
      : flags.includes('low_light')
        ? I18n.t(
            'Very little light comes back. Check the light is on and the filament sits in the window.'
          )
        : `Most of the light coming back is ${BANDS[best][2]}, at ${level} % of the sensor's range.`;
    const s = reading.settings || {};
    const numbers = BANDS.map(([key, nm], i) => `${nm} nm: ${values[i]}`)
      .concat([`Clear: ${Number(reading.raw.clear || 0)}`, `NIR: ${Number(reading.raw.nir || 0)}`])
      .concat(s.gain ? [`Gain: ${s.gain}`] : [], s.led_ma ? [`Light: ${s.led_ma} mA`] : [], [
        `Full scale: ${full}`
      ]);

    return `<div class="cl-spectrum">
      <div class="cs-bars cl-bands" role="img" aria-label="${safe(`Light the sensor sees, strongest in ${BANDS[best][2]}`)}">${bars}</div>
      <p class="cl-spec-say"><span class="cs-dot" data-state="${flags.length ? 'wait' : 'ok'}"></span><span>${safe(say)}</span></p>
      ${o.calibrated ? '' : `<p class="field-hint">${safe(I18n.t('This is light, not yet a colour. Step 6 (the white card) turns it into the colour of the filament.'))}</p>`}
      <details class="cl-raw"><summary>${safe(I18n.t('Numbers for each band'))}</summary>
        <p class="field-hint">${safe(numbers.join(' · '))}</p>
      </details>
    </div>`;
  }

  /* A dot and a name, for small places. Always says something. */
  function pill(sensor) {
    const s = state(sensor);
    const words = s.tone === 'ok' ? s.name : s.title;
    return `<span class="cl-pill" data-tone="${s.tone}"><i${s.hex ? ` style="background:${s.hex}"` : ''}></i>${safe(words)}</span>`;
  }

  /* The names the person gave each head's sensor (Options in the setup window), from any colour answer's prefs. */
  let names = {};

  function setNames(prefs) {
    const given = prefs && prefs.names;
    if (given && typeof given === 'object')
      names = Object.fromEntries(
        Object.entries(given).filter(([k, v]) => /^T[0-3]$/.test(k) && typeof v === 'string')
      );
  }

  return { state, name, strand, hero, compare, spectrum, pill, luminance, setNames };
})();
window.ColourLook = ColourLook;

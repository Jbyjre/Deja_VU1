// Loads frontend/i18n.js with each language's file and prints the texts it
// mixes up: an English text without a translation has to stay as it is, and a
// sentence with a name or a figure in it still has to be translated.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const FRONT = path.join(__dirname, '..', 'frontend');
const read = name => JSON.parse(fs.readFileSync(path.join(FRONT, 'strings', name), 'utf8'));

async function load(lang) {
  const element = () => ({ append() {}, classList: { add() {}, remove() {} } });
  const kept = {};
  const page = {
    URLSearchParams,
    console,
    location: { search: `?lang=${lang}` },
    localStorage: { getItem: k => kept[k] ?? null, setItem: (k, v) => (kept[k] = v) },
    document: {
      readyState: 'loading',
      addEventListener() {},
      createElement: element,
      head: element(),
      documentElement: element()
    },
    setTimeout: () => 0,
    clearTimeout() {},
    fetch: async url => ({ ok: true, json: async () => read(path.basename(url)) })
  };
  page.window = page;
  vm.createContext(page);
  vm.runInContext(fs.readFileSync(path.join(FRONT, 'i18n.js'), 'utf8'), page);
  await page.I18n.ready;
  return page.I18n;
}

// Sentences of the server and the page with words around a name or a figure
// that a two-word pattern ("{0} on {1}") would also fit.
const WHOLE = [
  "The printer's screen is on the left of your desk",
  'Turn the printer on at the switch',
  'When the bed is clean, start the print from here'
];
const VALUES = [
  'Big Bertha',
  '12',
  'boat_v2.gcode',
  'PETG',
  '0.4',
  'T1',
  'Garage U1',
  '3 h 20 min'
];
const SLOT = /\{\w+\}/g;

(async () => {
  const en = read('en.json');
  const wrong = [];
  for (const { code } of read('languages.json').languages || read('languages.json')) {
    if (code === 'en' || !fs.existsSync(path.join(FRONT, 'strings', `${code}.json`))) continue;
    const theirs = read(`${code}.json`);
    const { t } = await load(code);
    for (const text of WHOLE) if (t(text) !== text) wrong.push(`${code}: ${text} => ${t(text)}`);
    let lost = 0;
    for (const [key, text] of Object.entries(en)) {
      if (!theirs[key]) {
        if (!text.match(SLOT) && t(text) !== text) wrong.push(`${code}: ${text} => ${t(text)}`);
      } else if (text.match(SLOT) && theirs[key] !== text) {
        let i = 0;
        const said = text.replace(SLOT, () => VALUES[i++ % VALUES.length]);
        if (t(said) === said) lost++;
      }
    }
    if (lost > 5) wrong.push(`${code}: ${lost} sentences with a name or figure stay in English`);
  }
  wrong.slice(0, 40).forEach(line => console.log(line));
  process.exit(wrong.length ? 1 : 0);
})();

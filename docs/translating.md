# Translating Deja Vu1

Deja Vu1 comes in ten languages. English is the original, and every other language is a file of translated words next to
the English list. If a text has no translation yet, you see it in English, so a language can grow a bit at a time.

If you speak one of these as your first language, **please read it and tell me what sounds wrong**. They are machine
translated and no native speaker has read them yet, so treat them as first drafts. A correction as [an issue](https://github.com/Jbyjre/Deja_VU1/issues)
is enough, and you don't need to know any code.

| Language | Added | How it was made |
|---|---|---|
| Spanish | 23 November 2026 | Machine translated from the English |
| German | 9 December 2026 | Machine translated from the English |
| French, Simplified Chinese | 11 December 2026 | Machine translated from the English |
| Traditional Chinese | 14 December 2026 | Converted from the Simplified Chinese with OpenCC's Taiwan phrase table (`s2twp`, from the `opencc-python-reimplemented` package, Apache 2.0, not shipped with the app), with three changes: 質量 to 品質, 實時 to 即時 and Chinese quotation marks to 「」 |
| Italian, Brazilian Portuguese, Japanese, Korean | 14 December 2026 | Machine translated from the English, with the earlier languages next to it. Informal "tu" for Italian, "você" for Portuguese, and the polite forms for Japanese and Korean |

I'm stopping at ten for now. The rest of this page is for whoever translates the next batch of texts: how it works, how to
run it, and what to check. [What was checked](#what-was-checked) says what's known about the result.

## What you see

You pick a language in Settings, Look, Appearance, **Language**. The browser remembers it, and the page reloads so every
screen starts again in that language. Dates and times follow it too, but numbers keep the decimal point.

On a first start, setup begins with a Language step. It lists each language by its own name (Español (Spanish)). If your
browser's own language is there, that button is marked and a line says so, but nothing changes until you press one. Then the page reloads
and setup goes on in that language. If you press Continue it stays in English, and the step doesn't come back. A browser that blocks saved
settings doesn't get this step, because it would forget the choice when the page reloads.

`?lang=de` opens one visit in German and saves it (`?lang=fr` French, `?lang=zh-CN` Simplified Chinese, `?lang=zh-TW` Traditional Chinese, `?lang=it` Italian, `?lang=pt-BR` Brazilian Portuguese, `?lang=ja` Japanese, `?lang=ko` Korean). `?lang=pseudo` shows every catalogued text accented
and about a third longer. It saves nothing, and it shows which text is missing from the list and
which doesn't fit.

## The pieces

| File | What it is |
|---|---|
| `frontend/strings/en.json` | Every text on screen, each under a ten-character key made from the words themselves. `tools/i18n.py extract` writes it, so don't edit it by hand. |
| `frontend/strings/<code>.json` | The same keys, translated. One file per language. |
| `frontend/strings/languages.json` | The languages the picker can offer: 20 now. Arabic and Hebrew wait until the layout can be mirrored right to left. |
| `frontend/strings/meta.json` | How many texts each language has, when it was translated, and the commit it was made from. |
| `frontend/i18n.js` | Loads the English list and the chosen language, then puts translations on the page: text, `title`, `placeholder`, `aria-label`, `alt` and `data-tip`, as they appear and whenever they change. |
| `tools/i18n_scan.py` | Finds the texts in `index.html`, the scripts and the server modules whose sentences reach the screen. |
| `tools/i18n.py` | `extract`, `status`, `todo`, `merge`, `check`, `meta`, `languages`. |
| `tools/translate.py` | Translates a list through the AI connected in Deja Vu1, with every answer checked. |
| `tools/translation-glossary.json` | Names that stay as written (Deja Vu1, Klipper, G-code, PLA) and screen names that are translated once and reused. |

A key is made from the words. The same words always give the same key, so a text that changed gets a
new key and shows up as missing, and a text that is gone drops out of every language at the next merge.

A text with no translation yet shows in English in every language, the rest of the page stays translated, and nothing breaks.
New texts are written in English and stay English until the next translation round.

### Sentences made of pieces

A sentence the code builds from pieces (`Couldn't change ${name}: ${why}`) is listed as
`Couldn't change {0}: {1}`. The page matches the finished sentence against that pattern, translates
the sentence, and puts the pieces back where the translation wants them, so a language may reorder
them. A piece that is a whole text of its own ("on", "Sign in") is translated too. A short pattern such as
`{0} on {1}` only takes names and figures as its pieces. It would fit many whole sentences too, and turn
one without a translation into a mix of two languages. `tests/i18n_match_check.js` checks that.

Some pieces are English word endings or small English words that change with a count:
`{0} setting{1} changed` gets "" or "s" in `{1}`, and a sentence may get "it" or "them". A slot glued
to a word may be empty, and it is read as that word's ending first, so a slot that follows it
(`{0} gate{1}{2}`) cannot take the "s" away. A translation chooses its own words for such a piece
with a **choice slot**: the English piece, an equals sign, and the words to show for it.

```text
{0} {1|=Einstellung|s=Einstellungen} geändert       1 Einstellung geändert / 3 Einstellungen geändert
Verschiebe {2|it=es|them=sie} auf eine andere Platte.
```

An option without an equals sign is the default. The English list has no choice slots. The checks count a
choice slot as its piece, so `{1|...}` still has to appear exactly once.

## What is translated

- Every word in `index.html` and in the scripts the page loads.
- The sentences the server sends that people read as written: Confirm Print, maintenance, the colour
  check, slicing and why a slice failed, the engine install, the queue, the fleet, discovery, backups
  and the rest listed in `BACKEND_FILES` in `tools/i18n_scan.py`.
- A message from `alert`, `confirm` and `prompt`.

## What is not translated

- The product page (`welcome.html`), the offline page, and the documents in `docs/`. `translate.py doc`
  translates a document.
- Tester mode's panels, its 22 questions and its report. The report goes to the developer in English.
- Error code guides, which come from Snapmaker's wiki in Snapmaker's words.
- The version history's release notes.
- Names and figures that arrive as data: printer names, file names, spool names, temperatures, dates
  inside a model's own file.
- The marks drawn on the 3D printer and its plate (`snapmaker`, the build volume label).
- Right-to-left languages.
- Texts that the scanner cannot see: a word the code assembles letter by letter, or a sentence that
  reaches the page in two separate pieces with markup between them. The check below lists them.

## A round of translation

A round runs every 5 to 10 merges. `python3 tools/i18n.py status` says how many merges have passed
since the last one and how many texts each language lacks. The first round of a new language stays open
until I've looked at it.

1. Branch from the latest `main`.
2. Write the English list from the code:

   ```bash
   python3 tools/i18n.py extract
   python3 tools/i18n.py status
   ```

3. For each language in `languages.json` (a first round may start with a few), hand the missing texts
   to a translator and store what comes back.

   If the AI connected in Deja Vu1 is the translator:

   ```bash
   python3 tools/translate.py catalogue frontend/strings/en.json --to de
   python3 tools/i18n.py meta --stamp
   ```

   If someone or something else translates:

   ```bash
   python3 tools/i18n.py todo de --out /tmp/todo-de.json
   # translate every value under "items" as the "instructions" in that file say,
   # write {"chosen": {...screen names...}, "translations": {key: translation}} to /tmp/answers-de.json
   python3 tools/i18n.py merge de /tmp/answers-de.json
   ```

   `todo` sends only the texts the language lacks, with the instructions, the names that stay as
   written and the files each text came from, which tells the translator whether "Open" is a button
   or a state. `merge` checks every answer and stores the good ones. It refuses an answer that loses
   or changes a placeholder (`{0}`, `{name}`, `%s`), an HTML tag, code, a link or a `[[term]]`, that
   translates a kept name, that changes the line breaks, that is empty, or that is far longer than the
   English. A refused text stays English and is listed.

4. Check:

   ```bash
   python3 tools/i18n.py check
   python3 -m unittest tests.test_i18n
   node tools/i18n-check.js
   node tools/text-audit.js --lang de --widths 1366,390
   ```

   `text-audit.js --lang` takes any installed language. Run it for the languages whose words run
   longest and read what it reports. Fix a label that no longer fits in CSS, in its own pull request.
5. Commit the files in `frontend/strings/` and `tools/translation-glossary.json`, nothing else. Open a
   pull request titled for what an owner gets ("Deja Vu1 in German, French and Spanish"). Say in the
   body which languages, how many texts each, how many were refused, and what the checks found.

A new language is a lot of work, about 9,800 texts. Later rounds send only what changed.

### Reviewing a round

`python3 tools/i18n.py review de` prints what to read first: texts identical to the English, texts in
a language with its own script that contain none of it, the translations that grew most compared with
the English (the labels that may not fit), and a sample of pairs that is the same each time.

- Open the app in the language: Settings › Look, under Language. Walk through Overview, Printer, Files, Slicer,
  Settings and the Confirm Print window.
- Read 30 texts per language with a native speaker or a second translator: five buttons, five
  sentences with pieces in them, five tooltips.
- Look for English left in the middle of a screen. `?i18n=debug` and `I18n.misses()` in the browser
  console list the texts that were seen and not found.
- `status` and `check` show no refused text. The count in `meta.json` equals the keys in the file.

## Writing text in the app

Write English as before. A few habits keep it translatable:

- Write a whole sentence as one template string. Two pieces glued with `+` become two fragments.
- A sentence with words in it that must change with a language goes through
  `I18n.t('Saved {name}', { name })` when it doesn't reach the page as one text node (a canvas label,
  a `title` set on a non-DOM object).
- Don't compare what is on screen with an English word. A heading found by its words, a card sorted
  by its title: use `I18n.same(text, 'Farm history')`, `I18n.source(text)` for one text, or
  `I18n.englishText(element)` for an element. Run `node tools/i18n-check.js`: it opens every screen in
  English and in the pseudo language and reports a screen that is built differently.
- Don't compare the DOM with a string you computed to decide whether to redraw. Keep the last string
  you drew (the 3D printer's tags did this: `tags._drawn`).
- Mark text that has to stay as it is with `translate="no"` or `data-no-i18n`.

You don't need to run `extract` when you add text. The next round does it.

## What was checked

The checks ran in Chromium on Linux with the demo data. No native speaker has read any of the languages yet, nobody has
tried one on a phone, and Chinese hasn't been looked at on Windows, where the font is a different one.

| Language | When | Texts at the time | Labels that didn't fit |
|---|---|---|---|
| Spanish | 23 November 2026 | 6,278 | The Readings table's "Cabezal" heading broke into three lines at 390 px |
| German | 9 December 2026, in a browser on 12 December | 7,323 | None. "Home all" and "Mark done" were shortened before the check |
| French, Simplified Chinese | 11 December 2026, in a browser on 12 December | 7,965 | None. Ten French labels were shortened before the check |
| Italian, Brazilian Portuguese | 14 December 2026 | 8,702 | The Slicer's view buttons broke "Dall'alto" and "Traseira" into three lines |
| Japanese, Korean | 14 December 2026 | 8,702 | None |
| Traditional Chinese | 14 December 2026 | 8,702 | This check wasn't run on it |

`tools/i18n.py check` found 0 refused and 0 stale texts in every language. `tools/i18n-check.js` opened all 19 screens in
English and in the pseudo language, with no script error and no screen built differently, and `tools/text-audit.js` went
through 90 to 104 screens in each language at 1366 and 390 px. On the last count, on 12 December, the screens showed 3,692
texts. 2,687 of them came from the catalogue, and 569 different ones stayed English (names, figures, units, release notes).

On average a German text is 21% longer than the English one, a French one 25% and a Spanish one 19%. Chinese takes about 72%
of the width.

### Choices made for each language

- German says "du", Spanish "tú", French and Italian "tu", Portuguese "você" and Chinese 你. Japanese and Korean use the
  polite forms.
- Printer words follow what people who print call them: Druckbett, Düse, Druckkopf and Referenzfahrt in German; plateau, buse,
  tête, bobine and mise à l'origine in French; 热床, 喷嘴, 工具头, 料盘, 耗材 and 归零 in Chinese.
- Six screen names have to read the same everywhere (Confirm Print, Needs you, Print a file, Warm up, Start over, Ask).
  They're in `tools/translation-glossary.json`.
- French has a no-break space before `: ; ! ?` and inside « guillemets ». Chinese uses its own punctuation and a space between
  Chinese and Latin words ("打印 3 个零件"). German and French break a long word at a syllable (`:lang(de)`, `:lang(fr)` in
  `style.css`).
- The app's fonts only have Latin letters, so Chinese, Japanese and Korean use the font the computer already has.

### What went wrong, and what fixed it

These are worth knowing before you add text:

- A slot has to be allowed to be empty. Until the German round "1 setting changed" never matched, because the slot for the
  "s" wanted at least one letter.
- With two slots side by side ("No live link to {0}{1}.") the page can't tell where the first one ends. A translation that
  put words between them cut a name in two ("与 P 没有实时连接rinter A"), so such pieces stay together and a test checks it.
- A slot with a space in it splits at the space. "The biggest change is {0} {1}" took "0.073" and "mm at the front right"
  apart, so the unit is now part of the sentence. Another 35 texts have two slots with only a space between them, and
  nobody has looked at how those read.
- A plural chosen by count swallowed the space after it ("3 Tore· best run of 5").
- One English word can be two different ones. "Close" for a colour that's nearly right was translated as the verb in every
  language, so it says "Close call" now. "T1 on" gave a translator nothing to go on, and became "T1 on the toolhead".
- A joined line matches no sentence. "Layer 113 of 240", "Dock T3 error" and "is paused" were put together from pieces and
  stayed English in the middle of translated screens. Each one is a whole sentence now.
- The scan only finds what it reads. The print check, the Head care, Calibrate and Bed mesh sheets and the time-left reasons
  came from server files that weren't in `BACKEND_FILES`, and they were English in every language until they were added.
- Choosing a language didn't reload the page, because every address ends in `#/place` and going to the same address only
  moves within it.
- `I18n.dateLanguage()` took an empty list of locales as a choice, so French and German showed "4:34 AM". Now it's "16:34".
- Long words show which layouts are too tight. The step names in the setup header ran over the Skip button (at 1280 px in
  English too), the tool list on the Printer screen was a fixed 172 px, and on a phone every sheet kept an empty side panel
  of 240 px, which cut off the 3D printer's buttons.

### Still English

- The release notes, the product page, the guides, and Snapmaker's own words for its error codes.
- Printer, file and spool names, and what a printer calls its own macros ("light on").
- "Insecure origins treated as secure" in the phone's install steps, because Chrome shows that name in English.
- "Electricity ($ per kWh)", which the scanner takes for code, and the Telegram set-up paragraph, whose links split it up.
- The jog buttons' spoken labels ("Move Y plus, away from the bed") in German, Spanish and Chinese, and two short pieces that
  get added to a finished sentence ("since 10:32", " · best run of 5").

`?i18n=debug` and `I18n.misses()` list what was seen and not found.

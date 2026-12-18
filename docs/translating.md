# Translating Deja Vu1

Deja Vu1 can show its words in another language. English is the original. Every other language is a
file of translated words that sits next to the English list, and the page puts the translation where
the English text would appear. A text without a translation shows in English, so a language can grow
a round at a time.

This page says how it works, how a round of translation runs, and what to check in the result.
Spanish is the first language installed (23 November 2026), German the second (9 December 2026), and
French and Simplified Chinese the third and fourth (11 December 2026). An AI wrote each in one session
and no native speaker has read any of them yet, so treat them as first drafts. Traditional Chinese, the fifth
(14 December 2026), was converted from the Simplified Chinese with OpenCC's Taiwan phrase table (`s2twp`, from the
`opencc-python-reimplemented` package, Apache 2.0, used on the developer's computer and not shipped), with three
changes of our own: 質量 to 品質, 實時 to 即時 and Chinese quotation marks to 「」:
Italian, Brazilian Portuguese, Japanese and Korean, the sixth to ninth (14 December 2026), were written by an AI
from the English with the earlier languages beside it, in the informal "tu" for Italian, "você" for Portuguese and the
polite forms for Japanese and Korean; no native speaker has read them. With them the list holds ten languages, English
included, and stops there for now. [What was checked](#what-was-checked) says what is known.

## What an owner sees

Settings, Look, Appearance, **Language**. The list shows English and every language whose
file is installed. Choosing one saves the choice in this browser and reloads the page, so every
screen starts again in that language. Dates and times follow the language too. Numbers keep the
decimal point the page already writes.

**On a first start**, setup opens with a Language step before the others whenever a language besides
English is installed and this browser has not chosen one. It lists English and each installed
language by its own name (Español (Spanish)). When the browser's own language is installed, that
button is highlighted and a line says so; nothing changes until a button is pressed. Pressing a
language other than the one on screen saves it and reloads the page, so setup goes on in that
language. Continue keeps English and remembers that choice, and the step does not come back. A
browser that blocks saved settings is not offered the step, because the choice would be lost at the
reload.

`?lang=de` opens one visit in German and saves it (`?lang=fr` French, `?lang=zh-CN` Simplified Chinese, `?lang=zh-TW` Traditional Chinese, `?lang=it` Italian, `?lang=pt-BR` Brazilian Portuguese, `?lang=ja` Japanese, `?lang=ko` Korean). `?lang=pseudo` shows every catalogued text accented
and about a third longer. It saves nothing, and it is how text that is missing from the list and
text that does not fit are found.

## The pieces

| File | What it is |
|---|---|
| `frontend/strings/en.json` | Every text on screen, each under a ten-character key made from the words themselves. Written by `tools/i18n.py extract`, never by hand. |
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
New texts are written in English and stay English until a translation round is run on purpose.

### Sentences made of pieces

A sentence the code builds from pieces (`Couldn't change ${name}: ${why}`) is listed as
`Couldn't change {0}: {1}`. The page matches the finished sentence against that pattern, translates
the sentence, and puts the pieces back where the translation wants them, so a language may reorder
them. A piece that is a whole text of its own ("on", "Sign in") is translated too.

Some pieces are English word endings or small English words that change with a count:
`{0} setting{1} changed` gets "" or "s" in `{1}`, and a sentence may get "it" or "them". A slot glued
to a word may be empty, and it is read as that word's ending first, so a slot that follows it
(`{0} gate{1}{2}`) cannot take the "s" away. A translation chooses its own words for such a piece
with a **choice slot**: the English piece, an equals sign, and the words to show for it.

```text
{0} {1|=Einstellung|s=Einstellungen} geändert       1 Einstellung geändert / 3 Einstellungen geändert
Verschiebe {2|it=es|them=sie} auf eine andere Platte.
```

An option without an equals sign is the default. English never uses choice slots. The checks count a
choice slot as its piece, so `{1|...}` still has to appear exactly once.

## What is translated

- Every word in `index.html` and in the scripts the page loads.
- The sentences the server sends that people read as written: Confirm Print, maintenance, the colour
  check, slicing and why a slice failed, the engine install, the queue, the fleet, discovery, backups
  and the rest listed in `BACKEND_FILES` in `tools/i18n_scan.py`.
- A message from `alert`, `confirm` and `prompt`.

## What is not translated

- The product page (`welcome.html`), the offline page, and the documents in `docs/`. `translate.py doc`
  translates a document on its own.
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
since the last one and how many texts each language lacks. **The first round is made and left open.
A maintainer reviews it before it merges.**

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

   If another AI is the translator:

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

A first round is large: about 6,200 texts, roughly 61,000 tokens of English per language, so about
1.2 million tokens in and as many out for 20 languages. Later rounds send only what changed.

### Reviewing a round

`python3 tools/i18n.py review de` prints what to read first: texts identical to the English, texts in
a language with its own script that contain none of it, the translations that grew most compared with
the English (the labels that may not fit), and a sample of pairs that is the same each time.

- Open the app in the language: Settings, Language. Walk through Overview, Printer, Files, Slicer,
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
  `I18n.t('Saved {name}', { name })` when it never reaches the page as one text node (a canvas label,
  a `title` set on a non-DOM object).
- Never compare what is on screen with an English word. A heading found by its words, a card sorted
  by its title: use `I18n.same(text, 'Farm history')`, `I18n.source(text)` for one text, or
  `I18n.englishText(element)` for an element. Run `node tools/i18n-check.js`: it opens every screen in
  English and in the pseudo language and reports a screen that is built differently.
- Never compare the DOM with a string you computed to decide whether to redraw. Keep the last string
  you drew (the 3D printer's tags did this: `tags._drawn`).
- Mark text that must never change with `translate="no"` or `data-no-i18n`.

You do not need to run `extract` when you add text. The next round does it.

## What was checked

**Spanish, 23 November 2026** (Chromium on Linux, demo data).

- **The translation:** 6,278 of 6,278 texts. `python3 tools/i18n.py check`: 6,278 good, 0 refused,
  0 stale. Every placeholder, tag, code string and link came back as written, and no answer repeats or
  drops a `{0}`. The six screen names that must read the same everywhere (Confirm Print, Needs you, Print
  a file, Warm up, Start over, Ask) are recorded in `tools/translation-glossary.json`.
- **Every screen:** `node tools/i18n-check.js` opens all 19 screens and every part of them in English
  and in pseudo: no script error and no screen built differently (0 and 0). It saw 2,426 distinct visible texts; 424 are not in the list:
  300 are release notes, 122 are figures, units, file and printer names, and demo data, and 2 are the
  halves of the Telegram set-up sentence.
- **Fit:** `node tools/text-audit.js --lang es --widths 1366,390` (very long names, light theme):
  90 screens, 0 findings. The first run found one: the Readings table's "Cabezal" heading broken
  into three lines at 390 px, which is why that heading no longer wraps.
- **Setup:** `node tools/setup-walk.js` has 30 checks, 11 of them on the Language step: it comes first,
  both languages are offered by their own names, a Spanish browser sees Spanish suggested and nothing
  saved, pressing Español reloads the page in Spanish and setup goes on at its first step ("Paso 1 de
  7"), Continue keeps English and the step does not come back.
- **What the audit found and fixed:** choosing a language in Settings or in setup did not reload the
  page, because every address ends in `#/place` and replacing a page with its own address only moves
  within it (the first language ever chosen on a real address showed this). The Readings table's
  "Cabezal" heading broke into pieces at phone width. Sixteen server and page sentences were built from a
  bare English word ("1 maintenance **task** overdue", "was cancelled", "were left out", a nozzle or
  hotend swap): Spanish would have shown English inside a Spanish sentence. Each is now a whole
  sentence per case (`TestSentencesStayWhole` keeps it that way for the server).
- **English that remains in Spanish, on purpose or not yet fixed:** the version history's release notes,
  the product page and the documents; the words a printer reports about itself ("docked", "active",
  "cavity fan"); printer, file and spool names; the name of a Chrome flag in the phone's install steps
  ("Insecure origins treated as secure", which Chrome shows in English); the label "Electricity ($ per
  kWh)", which the scanner reads as code; and the Telegram set-up paragraph, whose links split it
  into pieces. `?i18n=debug` and `I18n.misses()` list what is seen and not found.

Not checked: a native speaker's reading (the first thing to do: `python3 tools/i18n.py review es`, then
the steps under "Reviewing a round"), a phone, searching the command bar in Spanish, a real printer
with the app in Spanish, and how the Snapmaker error-code guides read next to Spanish screens (they
stay in Snapmaker's English).

**German, 9 December 2026** (no browser: this cloud sandbox has no Chromium, so the checks that open
the page could not run).

- **The translation:** 7,323 of 7,323 texts, in the informal "du" that matches the friendly English and
  the Spanish "tú". `python3 tools/i18n.py check`: 7,323 good, 0 refused, 0 stale, for German and for
  Spanish. The six screen names are recorded in `tools/translation-glossary.json` (Confirm Print is
  "Druck bestätigen", written in „quotes“ inside a sentence so it reads as a name). Printer words follow
  common German 3D-printing use: Druckbett, Düse, Druckkopf, Referenzfahrt for homing, Filament, Slicer.
- **Plurals:** 45 sentences glue an English ending or pick an English word by count. Each now uses a
  choice slot. Before this, a sentence with one of something ("1 setting changed") never matched,
  because a slot had to hold at least one letter: in Spanish too. Running `frontend/i18n.js` in Node
  with the real German and Spanish files: every choice slot gives the right words for each of its
  English pieces (90 German and 2 Spanish cases). Across 1,358 Spanish and 1,314 German sentences with
  pieces, the change alters one result in each: "{0} left" has two translations that differ only in a
  capital letter, and the other one is now chosen.
- **Fit:** German texts are on average 20% longer than the English and 1.4% longer than the Spanish,
  which passed the fit audit. German labels that ran far past the Spanish were shortened ("Home all" is
  "Alle referenzieren", "Mark done" is "Erledigt"). German breaks a long compound word at a syllable
  with a hyphen (`:lang(de)` in `style.css`); code, fields and names keep their letters.
- **Tests:** `python3 -m unittest tests.test_i18n` adds German: every text present, the picker name,
  the screen names, every piece once, well-formed choice slots, and the "du" form throughout.

Not checked then, and run on 12 December (see below):
`node tools/i18n-check.js` (it now has a plural scenario), `node tools/text-audit.js --lang de --widths
1366,390`, `node tools/setup-walk.js`, and a walk through the screens in German. Not checked either: a
native speaker's reading, a phone, a real printer with the app in German. English that stays in German
is the same as in Spanish (release notes, the product page, printer-reported words, names), plus a few
English pieces the code adds to a finished sentence (", about $12", " · best run of 5").

**French and Simplified Chinese, 11 December 2026** (no browser here either, so the checks that open the
page did not run).

- **The translation:** 7,965 of 7,965 texts in each, after the 653 texts added up to release 0.20.68 were
  also translated into German and Spanish. `python3 tools/i18n.py check`: 7,965 good, 0 refused, 0 stale,
  for all four languages. French speaks to the owner as "tu" (never "vous"), writes buttons as an
  infinitive ("Enregistrer") and uses French spacing: a no-break space before `: ; ! ?` and inside
  « guillemets », so a mark never starts a line on its own. Chinese speaks as 你 (never 您), uses Chinese
  punctuation (，。：？！“”) and puts a space between Chinese and Latin words or figures ("打印 3 个零件").
  Printer words: plateau, buse, tête, bobine, découper and mise à l'origine in French; 热床, 喷嘴, 工具头,
  料盘, 耗材, 切片 and 归零 in Chinese. The six screen names are in `tools/translation-glossary.json`
  ("Confirmer l'impression", 确认打印).
- **Names that read the same everywhere:** a label quoted in a sentence ("press « Lire les valeurs
  actuelles »") was checked against the label itself across all 7,965 texts; 13 French and 27 Chinese
  texts were changed so a label and its mentions match.
- **Plurals:** Chinese has no plural form, so a glued English "s" becomes an empty choice
  (`{1|=|s=}`); French chooses its own words like German does (`{1|=paramètre modifié|s=paramètres
  modifiés}`). Running `frontend/i18n.js` in Node with the real files: 116 French and 112 Chinese choice
  cases give the right words.
- **A loader fix for every language:** two pieces side by side in English ("No live link to {0}{1}.",
  where {1} is " since 10:32") have no word between them, so the page cannot tell where the first ends.
  A translation that put words between them cut a name in two ("与 P 没有实时连接rinter A"). The Chinese
  sentences now keep such pieces together, a test checks every language for it, and when a translation
  chooses words for one of the two pieces ("Move {3} {4}{5}" with {4|plus=plus|minus=moins}) the page
  now reads that piece as one of its English words. That also finishes "5 devices are paired: …, and
  more" in German and Spanish, where "and more" stayed English before.
- **Fit:** French texts are on average 25% longer than the English (Spanish 19%, German 21%); ten French
  labels that ran far past the Spanish and German were shortened ("Échelle" for Scale). French breaks a
  long word at a syllable like German (`:lang(fr)` in `style.css`). Chinese text is 41% of the English
  in characters and about 72% of its width, so it is the shortest. The app's own fonts carry Latin
  letters only, so `style.css` gives Chinese pages the Chinese font every computer already has (PingFang
  SC on a Mac, Microsoft YaHei on Windows, Noto Sans CJK SC on Linux): nothing is downloaded. Chinese
  breaks between characters by itself; `line-break: strict` keeps a comma or full stop from starting a
  line, and headings lose their tight letter spacing.
- **Tests:** `python3 -m unittest tests.test_i18n` adds French and Chinese (every text present and still
  passing the checks, the picker name, the screen names, every piece once, well-formed choices, tu and
  你, French spacing, Chinese punctuation, the font stack with nothing downloaded), one check on glued
  pieces in every language and three that run the page's lookup in Node.

Not checked then, and run for the French and Chinese texts on 12 December (see below): `node tools/i18n-check.js`
(it has a new side-by-side scenario), `node tools/text-audit.js --lang fr --widths 1366,390` and the
same with `--lang zh-CN`, `node tools/setup-walk.js`, and a walk through the screens in each language
(on Windows for the Chinese font, too). Not checked either: a native speaker's reading, a phone, a real
printer. English that stays is the same as in German.

**All four languages in a browser, 12 December 2026** (Chromium on Linux, demo data). The checks the three
translation rounds above could not run were run together on the merged code.

- **The translation:** 8,079 of 8,079 texts in each of Spanish, German, French and Simplified Chinese.
  `python3 tools/i18n.py check`: 8,079 good, 0 refused, 0 stale, for all four. The 99 texts of the colour
  checker's readings and the Send to phone window, the 12 of the white and dark reference refusals and the
  12 short time and heating texts below were translated in this round.
- **Every screen:** `node tools/i18n-check.js` opens all 19 screens and every part of them in English and in
  the pseudo language: 0 script errors and 0 screens built differently. 3,668 visible texts were seen; 2,614
  came from the catalogue and 586 stayed English (names, figures, units, release notes). The loader's own
  scenarios (`--runtime`): 32 ok, 0 failed.
- **Fit:** `node tools/text-audit.js --lang <code> --widths 1366,390` for French, Simplified Chinese,
  German and Spanish: 100 screens each, 0 findings. The first Spanish run found the Farm desk's "Cabezal"
  heading broken into three lines at 390 px; the heading no longer breaks.
- **Setup:** `node tools/setup-walk.js` has 54 checks. It never opened the setup header in another language, and
  the audit above skips setup, so neither saw that the strip of nine step names ran over the title and the
  Skip button in French, German, Spanish and the pseudo language at 1366 px (and in English at 1280 px). The
  strip now measures itself and shows only the numbers and the current step's name when the names do not fit
  (`fitSteps` in `launchpad.js`). The walk measures the header in six languages at 1366, 1280, 1024 and 390 px,
  on step 1 and step 8, and fails on the old code in 9 cases.
- **A fix found by that run:** a plural chosen by count ("{1|=Tor|s=Tore}") swallowed the space after it, so
  German showed "3 Tore· best run of 5". The loader now leaves a space next to the following piece alone
  (`test_the_space_before_the_next_piece_stays_after_a_chosen_word`, German, French and Chinese).
- **Words that were stuck in English or had the wrong sense:** the five sentences of the print check ("Filament
  colour mismatch detected before this print starts", "2 maintenance tasks overdue: ...", "Dock error on T1") came
  from a server file the scan did not read. The "Match" and "Mismatch" chips of the Right colour loaded? card
  showed the raw English word. In the Files colours panel a colour that was near the file's showed "Close", which
  every language translated as the verb ("Fermer", "Schließen", "Cerrar", "关闭"); it now says "Close call".
- **Sentences, not pieces:** the colour names ("dark red", "light grey") and the three sentences that say
  whether the printer's report matches the checker's reading were built from English pieces in the page.
  Each is now a whole text, so every language translates them.

- **Found by looking at the Printer screen in French and Spanish (demo data, 1366 and 1100 px):** the tool list on
  the left (`#cp-dock`) was a fixed 172 px, so "Ventilateurs et lumière" (203 px needed) and "Mantenimiento de
  cabezales" (234 px) ran past the edge; it is now `width: max-content` with a 172 px minimum and a limit of
  260 px or 38 % of the window, and stays 48 px icons-only below 1080 px. The text audit did not flag it because it
  only reports a control less than half visible. "{0} h ago", "{0} d ago", "{0} s ago", "{0} ago", "{0} fed" and
  "{0} ran" had fewer than four letters outside their slots, so the scanner took them for code and left them
  English; `tools/i18n_scan.py` now keeps a slot string with "ago", "fed" or "ran" in it (words such as "of" and
  "on" stay out on purpose: a pattern that starts with a slot and holds only "of" would also catch a model called
  "Lord of the Rings"). The heating line built "Heating: T0 177 of 220°" as one sentence with English inside its
  slot; each figure now sits in its own element and is its own text ("head {0} {1} of {2}°").

Still English in a translated page, on purpose or not yet fixed: the jog buttons' spoken labels
("Move Y plus, away from the bed") in German, Spanish and Chinese, and the two short pieces the code adds to a
finished sentence ("since 10:32", " · best run of 5").

**Head care, Calibrate and Bed mesh, 12 December 2026 (second round).** Listing the on-screen texts that stay
English (`node tools/i18n-check.js --show 600`, demo data) found the sentences of the Head care, Calibrate and
Bed mesh sheets, which come from `backend/head_wear.py`, `calibrate_view.py`, `calibrate_jobs.py`,
`calibrate_read.py`, `calibrate_records.py` and `mesh_history.py`. The scan did not read those files, so they
were English in every language.

- **The scan reads them now.** `tools/i18n_scan.py` lists the six files and leaves out format templates
  ("Kp %.3f, Ki %.3f, Kd %.3f") and the patterns the server matches printer output with (7 regular expressions
  left the catalogue; nothing showed them on screen).
- **The bed mesh notes are whole sentences.** `mesh_history.py` joined its tilt, curve and twist notes from English
  pieces ("the back is {0} higher than the front" and "...", a place followed by its X and Y), and the loader
  translates a piece only when it is a whole text of its own. Each fact is a sentence now: a tilt gives one line
  for front to back and one for left to right, a bump's place and its X and Y are two lines, and a curve names
  its shape before the colon. The place names ("at the back right") and the shape names (Bowl, Dome, Saddle,
  Curve) are whole texts that fill a slot. The English is the same, except that the front and back edges line
  says "sit ... above the middle" like the left and right one.
- **A slot with a space in it splits at the space.** "The biggest change is {0} {1}" held "0.073 mm" in its first
  slot, so the pattern took "0.073" and "mm at the front right" and the place stayed English. The unit is part
  of the sentence now ("{0} mm {1}"). Other sentences with two slots side by side have the same weakness
  (35 texts in the catalogue have two slots separated by a space); none of them was opened to see whether it shows.
- **The translation:** 137 more texts in each of Spanish, German, French and Simplified Chinese, 8,308 in all.
  `python3 tools/i18n.py check`: 8,308 good, 0 refused, 0 stale, for all four.
- **Checked:** `node tools/i18n-check.js`: 0 script errors and 0 screens built differently; 3,683 visible texts,
  2,671 from the catalogue (72.5 per cent, was 71.3) and 578 different texts still English (was 586); none of the
  six files' sentences is among them. The notes of a bed mesh show only once a mesh is kept, which that check
  does not do, so two made-up meshes were kept for the demo printer and the Printer screen's Bed mesh card was
  read in French and Chinese with a kept mesh opened: the advice, its source label, the tilt, the small parts, the
  biggest change with its place, its X and Y, and the spread all read in the language. The first run of this
  showed the slot split above.

Still English on a translated page, not fixed: state words that the printer or the demo sends ("docked", "active",
"empty", "mid-print", "T0 on"), "Paused · 72%", "All 5", the count in the Kept meshes heading ("2 of 30") and clock
times such as "4:34 AM" (the browser's own 12-hour form, also the dates in the kept list), file names, and the version history's release notes (English by design). Not checked: a native
speaker's reading in any of the four, a phone, a real printer, Chinese on Windows.

**State words, clock times and the new screens, 12 December 2026 (third round).**

- **State words.** A head's state as the printer sends it (docked, active, parked, empty) and the calibration and queue
  states (done, failed, skipped, waiting) go through the catalogue (`headStatusWord` in `telemetry.js`, the state
  table in `calibrate-care.js`). The Kept meshes count is one text, "{kept} of {max} kept", and the maintenance
  run's progress is "{percent}% · about {minutes} min".
- **Clock times.** `I18n.dateLanguage()` took an empty list of locales as a choice and handed the browser's own
  English form back; an empty list now means the page's language, so "4:34 AM" reads "16:34" in French and German.
- **New texts:** 50 in each of Spanish, German, French and Simplified Chinese (the status colours and room colour
  choices, the spool accent's notes, the Slicer's colour matching sentences, the state words), 8,356 in all.
  Two Slicer labels that the scanner read as numbered pieces ("Remove {15}", "Printed by head T{0}") are whole
  texts with named slots now. `python3 tools/i18n.py check`: 8,356 good, 0 refused, 0 stale, for all four.
- **Checked:** `node tools/i18n-check.js --show 300`: 0 script errors and 0 screens built differently; 3,692 visible
  texts, 2,687 from the catalogue (72.8 per cent) and 569 different texts still English (was 578).

Still English on a translated page, not fixed: "mid-print", "T0 on", "All 5", file names and the release notes, and the
35 catalogue texts with two slots side by side (none opened). Not checked: a native speaker's reading, a phone, a real
printer, Chinese on Windows.

**The head on the toolhead, the Needs you count and the cost line, 12 December 2026 (fourth round).** The texts that
`node tools/i18n-check.js` still listed as English on the Overview, the Printer screen, Prints and Practice printers were
built from pieces:

- The Printer screen's picked-up head ("T1 on") and its temperature row ("T1 · on the toolhead") are
  `I18n.t('{head} on the toolhead', ...)` and `I18n.t('{head} · on the toolhead', ...)`. The button now reads "T1 on the
  toolhead" in English too: "on" alone gave a translator nothing to go on.
- The Overview's Needs you button ("All 5") is `I18n.t('All {count}', ...)`.
- The running print's cost line is one text, "{spent} (est. total once done: {total}), {percent}% complete".
- Practice printers' "with half mid-print" wrapped a choice in the middle of a sentence. It is "Already printing" followed
  by a choice of 0%, 25%, 50%, 75% or 100%, so no sentence is split around it.

Five new texts, translated in the four languages (`python3 tools/i18n.py check`: 8,356 good in each, 0 refused, 0 stale;
"none", "half", "most", "all" and "· on the toolhead" left the catalogue with their last use). "light on" on the Printer
screen is the name of the printer's own macro and stays as the printer reports it. Not checked: a native speaker's reading.

**The twin sheet at 390 px.** With demo data the audit reported the twin's pick buttons (T0 to T3, Bed, Chamber)
cut off by the sheet in French, Spanish and German (`printer / sheet twin@390`). The cause was not the words: on a
phone every sheet kept an empty side panel of 240 px (`.cp-side`) even with nothing in it, so the Digital twin
sheet's main part got 394 px, its 3D picture shrank to no height and the rows laid over each other, in English
too. `frontend/cockpit.css` hides the panel when a sheet has nothing for it (the `has-side` class that `deck.js`
sets), lets the twin sheet scroll and keeps the 3D picture at 220 px or more. `node tools/text-audit.js --lang
<code> --widths 1366,390 --dark --only printer,maintenance`: 0 findings in English, Spanish, German, French and
Chinese (64 screens each); the 3D picture measures 220 px in English, French and Chinese at 390 px. A phone with
real graphics was not tried.

**Italian, Brazilian Portuguese, Japanese and Korean, 14 December 2026** (Chromium on Linux, demo data). Written by an AI in
one session, 29 parts of 300 texts each, every part through `tools/i18n.py merge`; no native speaker has read them.

- **The translation:** 8,702 of 8,702 texts in each of the nine languages. `python3 tools/i18n.py check`: 8,702 good, 0
  refused, 0 stale, for all nine. Every count word is chosen by number, and two pieces side by side in English stay side by
  side (`tests/test_i18n.py`, 72 tests).
- **Fit:** `node tools/text-audit.js --lang <code> --widths 1366,390`: 104 screens each. Japanese and Korean: 0 findings.
  Italian and Brazilian Portuguese found one each: the Slicer's view buttons are 30 px wide and broke
  "Dall'alto" and "Traseira" into three lines. The buttons now grow to their word, and the plate tabs beside them are
  placed from what both measure, so the two never overlap (the plate tabs covered two of the view buttons at 1024 px even
  in English). Then `--widths 1366,1024,390 --only slice,layers`: 0 findings in Italian, Brazilian Portuguese, French and
  English; at 1024 px the page no longer scrolls sideways (a hover label at the end of the toolbar reached past the window).
- **Screens looked at:** Settings in Japanese, Overview in Korean, the Printer screen in Italian at 390 px and the Slicer in
  Brazilian Portuguese. Japanese and Korean use the computer's own fonts (IPAGothic and WenQuanYi in this sandbox).
- **What looking found and fixed, in every language:** Overview showed English in the middle of translated lines: "Layer 113
  of 240", "the file's estimate and how this print is running", "next one done 20:33", "Dock T3 error", "is paused". Those
  lines were built by joining pieces, and a joined line matches no sentence; each piece is now put in the reader's language
  first, and each Needs you line is one whole sentence with the printer's name filled in. The four time-left reasons come from
  `backend/print_eta.py`, which the scan now reads. "2 maintenance overdue" read as a printer called 2 in most languages and
  now reads as a count. 24 texts are new in all nine languages. The French Slicer's block names broke mid-word at 1024 px
  ("IMPRI-MANTE", "TÊT-ES"); a block's name now stays whole and what sits beside it moves under it.

**22 November 2026**, before a real language existed: the pseudo language and a two-text German
stand-in. 25 loader scenarios (English fetches nothing, text added later and changed in place is
translated, pieces move in a pattern, code and `translate="no"` stay, attributes and dialogs are
translated, a missing language file leaves the page in English, the picker lists what is installed); all
19 screens and every part of them in English and in pseudo (putting the old English-only lookup back
made 17 screens differ); `text-audit.js --lang pseudo` on 270 screens at three widths, light and dark.

---
paths:
  - "frontend/**"
---

# Frontend notes

Plain HTML, CSS and JavaScript: no framework, no build, served as-is. **Everything in `frontend/` is
published** (Cloudflare serves it as the product page and the online demo), so never put notes,
keys or private text here. Every change shows in the online demo: check `/?demo` on a static
server.

**Direction (18 and 19 November 2026, built in the SHELL cluster):** each working screen is one connected, technical surface (the printer,
plate, files, camera and readings flowing into each other, edge to edge, no gaps, no explainer paragraphs), Glass by default everywhere, dark
mode at least as good as light. Cards stay only where a small, self-contained task belongs in one (a setting, a confirmation, a short form).
"Building blocks" below says what every screen is made from.

## Load order and shared names

- Scripts: `theme-boot.js` and `i18n.js` in `<head>`, then `app.js` and its six parts (below) → `tester.js` → `tester-study.js` → `float-pane.js` → `layout.js` → `orb.js` → `backdrop.js` → `viewer3d.js` →
  `ar.js` → `twin3d-scene.js` → `twin3d-part1.js` → `twin3d-part2.js` → `twin3d-part3.js` → `twin3d.js` → `twin-sure.js` → `twin-touch.js` → `twin-layers.js` → `workshop-part1.js` … `workshop-part3.js` → `file-folders.js` → `workshop-part4.js` → `workshop-part5.js` →
  `workshop.js` → `player.js` → `studio.js` → `layer-stack.js` →
  `farm-part1.js` → `farm-part2.js` → `farm.js` → `farm-cams.js` → `guide.js` → `launchpad.js` → `phone.js` → `share.js` → `explain.js` → `versions.js` → `finder.js`
  → `desk.js` → `telemetry.js` → `printer-page.js` → `printer-extras.js` → `mesh-care.js` → `head-care.js` → `calibrate-care.js` → `safe-controls.js` → `head-swap.js` → `colour-runs.js` → `colour-split.js` → `colour-bridge.js` → `colour-guide.js` → `colour-look.js` → `colour-report.js` → `colour-setup.js` → `logbook.js` → `errorhelp.js` →
  `insights.js` → `projects.js` → `printer-files.js` → `prints.js` → `printroom.js` → `gcode-view.js` → `slicer-cut.js` → `slicer-sequence.js` → `slicer-model.js` → `slicer-paintcore.js` → `slicer-scene.js` → `slicer-ui.js` → `slicer-prepare.js` → `slicer-cutui.js` → `slicer-paint.js` → `slicer-keys.js` → `slicer-settings.js` → `slicer-filament.js` → `slicer-sets.js` → `slicer-calibrate.js` → `slicer-help.js` → `slicer-sheet.js` → `slicer-estimates.js` → `slicer-path.js` → `slicer-preview.js` → `slicer-order.js` → `slicer-colours.js` → `slicer.js` → `slicer-plan.js` →
  `backup.js` → `maker.js` → `assistant-part1.js` → `assistant-part2.js` → `assistant.js` → `parts.js` → `panes.js` → `deck.js` → `cockpit.js` → `overview.js` → `settings.js` → `strip.js` → `linkorb.js` → `text.js` → `pagebar.js` → `activity.js` → `rail.js` → `intro.js`. The arcade loads on demand (`loadGames()`). `tester.js` loads
  right after the app parts (it wraps `fetch`, `toast` and `syncModuleBodies`, which they define).
- CSS: `style.css` → `style-games.css` → `style-layout.css` → `workshop.css` → `workshop-files.css` → `projects.css` → `printer-files.css` → `workshop-panels.css` → `farm.css` → `farm-cams.css` → `printer.css` →
  `guide.css` → `assistant.css` → `parts.css` → `tester.css` → `errorhelp.css` → `colour-setup.css` → `linkorb.css` → `theme.css` → `theme-screens.css` → `theme-shell.css` → `dark.css` →
  `shell.css` → `shell-panes.css` → `cockpit.css` → `twin-touch.css` → `twin-layers.css` → `glass.css` → `text.css` → `looks.css`.

## Split files (18 and 19 November 2026)

The big files were split into parts of one area each so a session reads only what it needs. Every part's header
says what it holds; `tests/frontend_parts.py` lists the families, and tests read a family whole (`read_frontend`).

| Family | Parts, in load order |
|---|---|
| `app.js` (scripts, `index.html`) | `app.js` (helpers, server check, demo routing), `app-demo.js` (the demo's simulation), `app-shell.js` (saved settings, hints, which printer, honest commands, units, tab title, accent, connection, preview, tabs, `SECTIONS`, the ribbon), `app-modules.js` (maintenance, LED rings, colour check, printer control), `app-print.js` (skip an object, watch-only, filament, what changed), `app-extras.js` (extras, pairing, notifications, updates, cost, smart home, the games loader, the highlight), `app-start.js` (start-up, stopped answering) |
| `games.js` (`GAME_PARTS` in `app-extras.js`) | `games.js`, `games-classic.js`, `games-arcade.js`, `games-shell.js`, `games-puzzle.js`, `games-v2.js`, `games-world.js` |
| `theme.css` | `theme.css` (the design system), `theme-screens.css`, `theme-shell.css` (phone layout, page bar) |
| `workshop.css` | `workshop.css`, `workshop-files.css`, `workshop-panels.css` |
| `backend/tester_report.py` | `tester_report.py` (numbers, findings, zip) and `tester_report_render.py` (report.html, findings.md, README) |
| `workshop.js` (closure `Workshop`) | `workshop-part1.js` … `workshop-part5.js` (definitions, each handing its names on as `WorkshopPart1` … `WorkshopPart5`; each header lists what it holds), then `workshop.js` (takes the names back, wires the page's listeners and timers, returns the `Workshop` API) |
| `twin3d.js` (closure `Twin3D`) | `twin3d-part1.js` (shapes, materials, maths, drawing helpers; `Twin3DPart1`), `twin3d-part2.js` (the print on the plate and the live scene: `setPrint`, `follow`, `stepFx`, `placeOf`, `liveScene`, `screenUpdate`; `Twin3DPart2`), `twin3d-part3.js` (tags, the engineering drawing and picking: `renderTags`, `renderDrawing`, `drawSheet`, `pickAt`; `Twin3DPart3`), then `twin3d.js` (`create()`: setup, drawing on screen, pointer and keyboard input, the public calls) |
| `assistant.js` (closure `Assistant`) | `assistant-part1.js`, `assistant-part2.js` (`AssistantPart1`, `AssistantPart2`), then `assistant.js` |
| `farm.js` (closure `Farm`) | `farm-part1.js`, `farm-part2.js` (`FarmPart1`, `FarmPart2`), then `farm.js` (also `planLayers` and `LayerPlanner`) |
| `style.css` | `style.css` (the base), `style-games.css`, `style-layout.css` (footer, responsive, accessibility, preview) |

How to split a classic script safely (what this split found): the parts share one global scope, but **function
hoisting stops at a file's edge**. Cut only between top-level statements, and check that nothing which runs while
the page loads (a `const x = someFunction`, a call, a timer started at load) reaches a function or `var` from a
later part. A name declared twice keeps its last declaration in one file but the latest-loaded one across files,
and a load-time reassignment (`renderGame = ...`) must stay in the same part as any later declaration of that name.
Timers that settle which functions are active go at the end of the last part. Prove it: the parts with their headers
removed equal the old file, and in Chromium every top-level name has the same type and source before and after.
A closure file (`const X = (() => { ... })()`) splits differently (19 November): pure definitions move into part files
that each run their own small closure and return their names; the main file takes them back with
`const { a, b } = XPart1;` at the top of its closure and keeps the code that wires the page. Variables the code changes
while it runs live on one shared object (`wsState` in workshop, `aiState` in the assistant), so every part sees the
same value: read and write `wsState.printerState`, never a copy. Code that runs once per instance (the twin's `create()`, 12 December)
moves into an `install(shared)` that `create()` calls where the code used to sit: `shared` holds what was set up before, handed over once,
and the function's own `let` values as getters and setters, so a part writes `shared.print = ...` and both files see it. A new
changing value a part needs gets an accessor in `shared`; a getter alone makes a stray write fail loudly. Order follows what depends on what, so one screen's
code can sit in more than one part: search the family (`grep -n "function renderFiles" frontend/workshop*.js`).
- `app.js` defines the shared globals: `$`, `esc`, `api()`, `getJSON`, `postJSON`, `paint()`,
  `doneAt()`, `hoursLeft()`, `toast`, `showTab`, `currentPrinter`, `demoOn`. A top-level `const` in
  a classic script is not a `window` property, so shared modules assign `window.Orb`,
  `window.Guide`, `window.Versions` and so on. A script that uses a later one at start-up waits for
  `DOMContentLoaded`.

## Rules the screens depend on

- Translations (`i18n.js`, `strings/`, `docs/translating.md`): with English chosen the file does nothing and fetches nothing. With another
  language it loads `strings/en.json` and `strings/<code>.json`, translates every text node and the attributes `title`, `placeholder`,
  `aria-label`, `alt`, `data-tip`, `data-title` and `label` as they appear and change (a MutationObserver), matches a sentence with pieces
  (`{0}`) as a pattern (a translation may answer a glued ending or a count word with a choice slot, `{1|=Spule|s=Spulen}`;
  `docs/translating.md`), translates `alert`, `confirm` and `prompt`, and writes dates in the language. It skips `pre`, `code`, `kbd`, `samp`,
  `textarea`, `[translate="no"]` and `[data-no-i18n]`. So: write English as before, a whole sentence in one string; **never compare what is
  on screen with an English word** (`I18n.same(text, 'English')`, `I18n.source(text)`, `I18n.englishText(el)`; `Sections.titleOf`, explain.js and
  finder.js do); **never compare the DOM with a string you computed to skip a redraw** (keep what you drew, as `tags._drawn` in twin3d.js does).
  A text that reaches no DOM node as one piece goes through `I18n.t('Saved {name}', { name })`. `?lang=pseudo` accents and lengthens every
  catalogued text (nothing is saved), `?i18n=debug` makes `I18n.misses()` list what was seen and not found. The picker is in Settings,
  Appearance (`#language-choice`); on a first start setup opens with a Language step (`launchpad.js`, only while a language besides English is installed, none was chosen and
  `I18n.canSave()`; a browser language that is installed is highlighted, never applied by itself). `I18n.setLanguage` reloads with `location.reload()` when the address would not change (every address ends in `#/place`).
  Installed: es, de, fr, zh-CN (11 Dec 2026), zh-TW (14 Dec 2026, converted from zh-CN with OpenCC `s2twp`; `html:lang(zh-TW)` names the Traditional fonts), it, pt-BR, ja and ko (14 Dec 2026, written by an AI; `html:lang(ja)` and `html:lang(ko)` name each system's Japanese and Korean fonts, Korean keeps words whole with `word-break: keep-all`, Italian and Portuguese break at a syllable like German and French). Ten languages with English is the limit for now. Two pieces side by side in English (`{0}{1}`) stay side by side in a translation unless one is a choice
  slot with no default (the loader then reads it as one of its English pieces); `tests/test_i18n.py` checks it. Chinese gets system CJK fonts from
  `html:lang(zh-CN)` in `style.css` (nothing downloaded); German and French break long words at a syllable (`:lang(de)`, `:lang(fr)`).
  **A line joined from pieces matches no sentence:** translate each piece first (`I18n.t(`${n} printing`)`, or `I18n.t('{name} is paused', { name })` when a printer's name leads, because a name that is itself a sentence pattern otherwise matches it), then join (Overview's Needs you and progress line, 14 December 2026). A server or page sentence with a changing word is written as one whole sentence per case, never `${n === 1 ? 'task' : 'tasks'}` (`TestSentencesStayWhole`). Check a screen with `node tools/i18n-check.js` and its fit with `node tools/text-audit.js --lang pseudo`.

- Escape everything that reaches `innerHTML` with `esc()`, including file metadata.
- Panels on the 5-second refresh render through `paint()`; it skips unchanged HTML and stops the
  entrance animation replaying.
- `drawSafely(part, fn)`: one failing part no longer skips the rest; the first failure per part is a
  toast naming it.
- Honest controls: a button says what it is sending, then shows only what the printer reports. A
  refused command shows as refused, in words.
- With no printer and no demo, data routes return `{"connected": false, "demo": false}`; screens
  show empty states, never zeroes.
- **Never `:has()` on `html` or `body`** (`tests/test_frontend_refresh.py`): the browser then checks the whole page whenever a reading changes, which took
  most of a phone's time. `app-shell.js` names what is showing in `body[data-shown~="quick|more|pill|orb|sheet|part"]`; add a name there. `body[data-tab]` names the screen.
- Accessibility: `theme.css` loads late, so its reduced-transparency and increased-contrast blocks
  repeat the overrides with selectors at least as specific as the rules they override.
- The app and product page carry no "untested" or "simulated only" notes; demo data stays labelled.
- Idle printers are never grey or "down": Pause/Cancel are hidden unless a print runs; idle offers
  Print a file and Warm up.

## Places and screens

- The frame (`#shell`, a grid of sidebar and working surface; `html.has-shell` is set in `theme-boot.js` before paint). There is no top bar and no bottom bar.
  `rail.js` (loaded second to last) is the sidebar of nine places: Overview, Printer, Printer screen, Slicer, Files, Models, AI, Maintenance, Settings, plus a "More" group
  (Automations, Photo studio, Games). A place is one or more screens (`data-tab` panels) and the parts of them (`SECTIONS`); `DEST` lists every
  address a link can name (`#/<dest>`, `#/printer/<id>`) with its place, and `OLD` maps old names. **The sidebar rests as icons (60 px) in every place** and
  opens to 212 px over the page, never moving it, and above a sheet (z-index 40). `wireOpen` opens it when the pointer rests on the icons 110 ms (`INTENT_MS`) or on
  a 10 px strip at the window's left edge 140 ms (`.rail-edge`, so a flick to the edge is never missed), or when a keyboard focus lands in it (never for touch). While
  it is open the pointer's distance from it decides how soon it goes: inside it plus a 14 px margin (`SLACK_PX`) it stays; beside it, 1.5 s (`LINGER_MS`); over
  170 px away or out of the window, 0.45 s (`FAR_MS`); a press anywhere outside, 0.12 s (`CLICK_MS`); 0.6 s (`CHOSEN_MS`) after leaving once a place was chosen from it;
  focus that Tabs out of it, 0.24 s. A closing countdown is never made longer, and the pointer coming back cancels it. An open printer menu and a keyboard focus
  inside it (`:focus-visible`, so a mouse click leaves nothing that pins it) keep it open; Escape closes it. `tools/pagebar-walk.js` checks every one of these with a real
  pointer. `dejavu1.rail.mode` = `wide` keeps it open (the fold button, `[`, or Settings › Always open);
  anything else is the hover sidebar. The open and close are one `width` transition on `.rail-card` (0.3 s, ease-out quint) with the labels fading in after it.
  It reads `dv-tab`, `dv-section`, `dv-printer` and `dv-fleet`. Items carry `aria-label` that starts with the visible label, never `title`. A new place needs a
  `PLACES` row, a `DEST` row and an icon (`tests/test_rail.py`). `#rail-menu` is a child of `body` (the card's backdrop-filter would trap a fixed child).
  **Practice printers** (the simulated printers part of Printer) are hidden until Settings › Printers & connection › Show Practice printers is on
  (`dejavu1.pref.practice`; `shownDest` in rail.js hides the part, the command bar entry and a `#/sandbox` link, which opens All printers; `dv-practice` repaints
  the toolbar).
- The toolbar edge (`pagebar.js`, `#topbar`, the first row of the working surface; `tests/test_pagebar.py`, `node tools/pagebar-walk.js` is the
  browser walk of the whole frame): the place's icon and name (the printer's name beside it on Printer), its parts as `role="tab"` buttons in
  `#pb-parts` (from `Rail.partsOf`; a place with one part shows no row), the place's own buttons in `#pb-actions` and the search. A button in
  `ACTIONS` presses a control the screen already has (`mirror` copies its words, disabled state and hidden state) or runs a function (`run`): Pause and Cancel
  appear only while a print runs, Files has "Bambu to U1 profiles" (opens the converter's file chooser) and Add files. Halt is not in it. Everything the old banner
  carried and other scripts write to by id (`#printer-chip`, `#demo-toggle`, `#ver-chip`, `#pb-help`) is kept in the hidden holder `.tb-hold`; `#pb-tabs` stays
  hidden for `Sections`' own part buttons. The search (`finder.js`) is the command bar: the input at rest, a centred sheet while it has focus
  (`.feature-finder:focus-within`). It lists every place, part, settings group and action with its shortcut (`hint`); a new action goes in `ACTIONS` with its keys.
- **The connection orb (COCKPIT.4, 2 December 2026; `linkorb.js`, `linkorb.css`, `#link-orb`)**: a small floating pill on every screen for the selected printer: a dot (green connected, amber slow, quiet or
  reconnecting, red offline, grey for a practice printer, demo data or connecting) and the delay in milliseconds. `LinkOrb.read(state, { now, demo })` is pure: not real → `sim` (no delay, ever), `link_lost` →
  `wait` (never connected), `lost` or, after 120 s, `off`; a median delay of 250 ms or more → `slow`; **`quiet` only while printing** (an idle printer can send nothing for minutes and be well; its pings still answer);
  otherwise `live`, with the number only when the server timed one. It reads `dv-state` (and `unreachablePrinter()` when a printer was added but sends no state). Drag it (pointer events, kept inside the window,
  remembered as fractions in `dejavu1.linkorb.pos`), arrow keys move it 12 px (Shift 48), "Put it back" returns it. Its corner is bottom, right of the Printer screen's tool palette (the sidebar's width plus 212 px, plus 90 px under
  1100 px, above the dock on a phone, and 66 px higher while the print bar shows there, which sits on the same line); on the Slicer it sits under the left dock, which ends 54 px up while the orb shows (15 December 2026: it covered the view bar's 3D button). Pressing it opens a details card (`GET /api/printers/diagnostics`, every 2.5 s while open): the delay (middle, best, worst, how many timed), the last reading's age, since when
  connected, the address reached, the reason in words from the printer's own `last_error` (the registry's `link` text can still say "Connected"), **Try again now** (`POST /api/printers/retry`) and **Halt**
  (`window.Halt.run`, which `strip.js` exports: the same function, the same refusals), plus a way into Connection settings (`data-sec-open="connection"`). Halt in it is `#c8102e` with white text and names `:not(#dv)`.
  `tools/linkorb-check.js` (`tests/test_linkorb_browser.py`) drives it against the Moonraker stand-in as its own process.
- **The G-code console and the printer's own buttons (COCKPIT.3, 2 December 2026; `console-view.js`, `console-view.css`, the macro rows in `printer-page.js` `renderMacros` and `printer.css`)**: `ConsoleView` is called by the page's
  own functions (`loadPrinterConsole` → `render`, `sendGcode` → `refused`, `gcodeSuggestions` → `setSuggestions`, `gcodeKeys` → `key`). A server log entry (`{time, kind, detail}`, newest first) becomes a row by `classify`: `gcode` →
  command (tag `>`), `response` → error if it begins `!!` (tag kept, text stripped), info if `//`, else plain; `error` → error; anything else (`pause`, `temperature`) → action; a refusal is kept in the view only (the server never ran it)
  with its words. Filters All, Commands, Answers, Problems (remembered, `dejavu1.console.filter`); Copy (the lines in view, plain text); Clear hides what is there now and says the printer keeps its own log. Saved commands
  (`dejavu1.gcode.snippets`, 30): Save, a press puts one in the box, × removes. Suggestions are a combobox over a listbox, not a `datalist`: matched on the first word, macros with the printer's own description, ArrowDown/Up pick,
  Tab or Enter takes the pick (Enter does not send), Escape closes, and with the list closed the arrows walk the history. The log refreshes by itself every 4 s while the card is on screen (never in the online demo).
  **The console is hidden on phones on purpose** (`printer.css`, "computer-only tools"). The buttons sheet groups macros by the words of their names (`PrinterExtras.macroTraits`, `groupMacros`: Heating, Filament, Calibration,
  Motion, Printing, Lights and fans, Other; a name is split at underscores, so EXECUTE is not CUT) and shows the description the printer gives; a macro whose name or description says erase, reset, restart, flash, permanent,
  firmware and the like carries "asks first" and `askFirst` puts the question, with the reason, before it runs (for a macro that takes settings, at the Run press). `tools/console-check.js` (`tests/test_console_browser.py`) feeds the
  log by answering the one route and runs on demo data.
- The floating dock (`strip.js`, `<footer id="strip">`, `html.has-shell .strip`): **no bar along the bottom**. A fixed column in the bottom right corner holds the
  notification orb with its toasts (`orb.js`; its colour follows the link through `data-link`), the Ask button (`assistant.js` builds it; strip.js adopts it),
  Tester mode's "Something felt off" (`tester.js` moves it into `.strip-end`) and `#conn`/`#watch-only-pill`, which show only when something is off: demo data ("Simulated"),
  watch-only, or no answer (a live link says nothing). **The "continue on this computer" offer is one message in the orb** (`checkHandoff`, workshop-part5.js: `toast(text, 'info', 12000, { action: { label: 'Open here', run: go } })`, offered once per `offer.at`, held while the pointer rests on it); it was a dock row that folded into a message after 9 s until 12 December 2026, and on a phone it stacked a fourth thing above the print pill and the bottom bar. On a phone `initDockStack` puts only the print pill in the thumb dock's column. Every screen keeps its last 60 px clear (`.tab-panel::after`; `scroll-padding` also scrolls a focused control clear of it). The printers are chosen in the sidebar (its printer row opens a menu); Find is in the toolbar. **Halt** (`strip.js` runs it, `cockpit.js` builds its
  button `#strip-halt` and the note `#strip-halted`) is on the Printer screen and on no other: `H H` still stops the selected printer from any place (an
  emergency stop should not depend on the open screen), through `runCommand` so a refusal is shown in words, then offers Restart firmware
  (`/api/printer/control/restart`, refused unless the printer reports an error). Settings › Halt "Ask before Halt" (`dejavu1.pref.haltAsk`) adds a second press.
  Halt is #c8102e with white text in every look.
- Slicer (`slicer*.js`, `slicer.css`, `u1-plate.js`; `data-tab` `slicer`, parts Prepare and Preview; old `#/slice`, `#/layers`, `#/prepare` links open it): a dock of glass blocks
  at the left (Printer with the Engine button, Heads, Process, Objects), the plate in the free area (the 3D view draws the U1's own plate from `U1Plate`
  in the app's room colours; `U1Plate` is shared with the twin's and the other viewers' plate), a floating toolbar, view buttons, a plate switcher, an
  inspector and a Slice bar. Built from the shared tokens, so it follows light, dark and the accessibility fallbacks. Details in `slicing.md` "The Slicer".
  **The view buttons grow to their word and the plate tabs are placed from measurements** (14 December 2026): `slicer-prepare.js` writes `--sl-views-w`, `--sl-views-h` and
  `--sl-plates-w` on `#sl-prepare` and sets `.sl-plates-up` when the tabs do not fit beside the view bar clear of the floating dock's corner (280 px, `CORNER`, the same in `slicer.css`); the
  limits name `#sl-views` and `#sl-plates` by id because glass.css's panel spacing rule outranks any class. `.sl` clips sideways overflow (a toolbar hover label made the page scroll at 1024 px).
  Block names (`.sl-bt`) never wrap or hyphenate; `.sl-bh` wraps what sits beside them. The connection orb sits under the left dock there (`linkorb.css`, `slicer.css`).
- The Printer screen place (`screen-setup.js`, `screen-setup.css`, `#tab-screen`, `#/screen`; 18 December 2026) puts Deja Vu1's screen on the U1's touch screen. It loads nothing at start-up: it asks `GET /api/printer-screen` only when the place opens and every 4 s while it is shown, and the Overview offers it once (`#ps-offer`, `dejavu1.screen.prompt`) for a real, connected printer. Four steps (`li.ps-step` with `data-state` ok, wait, bad), one primary button (`#ps-try`, Put it on my printer), a bar from `GET /api/printer-screen/job`, and the way back on the same page. The password field is never put in `store`. Settings › Look's card only links here (`#slk-setup`). Not the same as the Printer tab below (`cockpit.js`). The Videos card (`#ps-video`, read by `screen-remote.js` `readVideo` when the place opens and on Check again, never polled) shows `GET /api/screen-video`: ready, the reason, the install commands for what is missing (yt-dlp, FFmpeg, Deno) or the module's Turn on button.
- Printer screen (`cockpit.js`, `cockpit.css`, `deck.js`): **the printer is the room.** The 3D scene (`#p-stage`, no card, no head) is a fixed layer the size of the window,
  behind the sidebar and the toolbar, and everything else floats over it as glass. The twin frames itself from three CSS values read where it sits (`--twin-fit`,
  `--twin-dx`, `--twin-dy`; `fit` in twin3d.js `resize()` and `matrices()`), so the printer sits in the free area and a sheet or the opening scene gets the same framing by
  setting the same values. The readings sit on the machine: each head, the bed and the chamber carry their temperature in a tag drawn by twin3d.js (`renderTags`, `tagTemp`,
  `.t3-tag` with a leader line to the part); pressing a tag, a head, a spool, the bed or the chamber light opens that part's small card (`twin-touch.js`, see `twin.md`). Once a print's layers are known, a glass strip above the twin's quiet line (`#twin-layers`, `twin-layers.js`) lets a person look at the print as it stood after any layer and press Back to live (see `twin.md`). **The palette never covers a card above it** (11 December 2026, when it grew to ten buttons and hid the Saved print card's Discard button at 1366 by 800): `cockpit.js` `build()` measures where the left stack ends (`clearBelowCards`, a ResizeObserver on `#cp-left`, the variable `--cp-left-bottom` on the cockpit) and `cockpit.css` caps the palette's `max-height` by it (it scrolls when the window is too short for both) and shortens its buttons to 32 px under 880 px of height; on a phone the palette is a row again and the cap is off. `tools/livefix-check.js --only resume` is the check that caught it (a real click on a card the palette could cover). Over the scene: the "This print" card top left (`#tile-job`; its foot is the
  tune row `#tile-tune`), Halt top right and the camera window under it (`#tile-cam`, `#cp-cam-slot`), and a tool palette of labelled buttons at the left (`#cp-dock`: Temperatures,
  Move, Extrude, Fans & lights, Bed mesh, Buttons, Console, Print; icons only under 1100 px, each with a title). The messages stay clear because they stack in the bottom right
  corner. **Nothing scrolls, and nothing is a rail or a divider.** A press on a tile, a tag or a palette button opens a **sheet**
  (`Deck.create`; `data-open="name"`). **The camera window moves** (13 December 2026, `camMover` in cockpit.js): a grip at its bottom left (`#cp-cam-grip`, shown on hover and focus, hidden on a phone) drags it anywhere in the room, arrow keys move it 12 px (Shift 48), Home or a double press puts it back; the place is kept as fractions in `dejavu1.layout.cockpit-cam`, so Reset layout clears it (`Panes.reset` fires `dv-layout-reset`). A sheet is a dialog over the screen that holds the existing card(s) (moved, never rebuilt, so ids and listeners stay) and brings
  others beside them (`SHEETS` in cockpit.js: Move, Extrude, Tune, Printer's own buttons, Console, Fans & lights and This print bring the twin and/or the camera).
  Cards not on show wait in `#cp-hold` (laid out off screen at a real size). The twin and the camera are one shared instance each: a sheet takes them and hands
  them back on close; `Panes.dock()` skips the twin while it sits in a sheet. Escape, the close button and the dim area close a sheet; focus is kept inside and
  returns to what opened it; `Deck.unfold(el)` (called from the `scrollIntoView` hook in app-shell.js) opens the sheet that holds a card a tour, the search or a
  "Print a file…" button points at. The twin turns by itself on this screen (`autoSpin`; never with reduced motion, **never where drawing is in software**
  (`Cockpit.software()` reads the renderer from the twin's context), stops under the pointer); `Panes.expandTwin(true)` opens the twin sheet (the walks use it).
  `#cp-job` is the "This print" sheet's own card (progress, time left with where the figure comes from, `etaWords`, the old head's Pause/Cancel). **The camera window takes
  the picture's own shape** (`shape()` in printer-page.js reads the first frame's size into `--cam-ar` on the camera card; the picture is `object-fit: contain`, so the whole
  of it shows and nothing is cropped). On a phone the scene is a rounded picture at the top of the page, then the tool palette (scrolling sideways), the print card and the camera.
- **The printers wall (COCKPIT.2, 9 December 2026; `farm-cams.js`, `farm-cams.css`, Printer > All printers):** each fleet card (`renderFleet`, workshop-part5.js) carries a picture button
  (`.fc-cam`, `data-open` = the printer, named "Open printer <name>") above its figures, and each head shows the spool it holds (`.fc-dock-what`: colour name and material from the fleet row's `docks`
  `name` and `material`; "empty" with a dashed chip when `loaded` is false). `FarmCams` asks for **one still at a time** (`/api/camera/snapshot?printer=<id>`, never the live stream: a browser keeps six
  connections to one address): every 3 s for a printing printer, 8 s otherwise, 20 s when the link is lost, only for a card on screen (IntersectionObserver), only while the list is shown and the
  tab is visible, the most overdue first (`pick`). A picture that stops coming stays, dimmed, with the printer's own words and its age; with none it is the words alone (`say`, `failure`). A simulated
  printer's picture is the server's labelled drawing, and the online demo draws the same one in `tourCameraFrame` (app-demo.js), so nothing needs a new recording. **Cards or Wall** (a `pill-toggle`,
  `dejavu1.fleet.layout`; without a choice, four printers or more start as a wall: `layoutFor`) and **Live pictures** (`dejavu1.fleet.pictures`) are remembered. The wall hides each card's temperatures,
  queue and Open button and keeps the picture, the state, the progress ring, the file and the heads. `tools/farm-cams-check.js` (`tests/test_farm_cams_browser.py`) drives it on demo data.
- Overview (`overview.js`): no 3D printer. The camera is the hero (`#ov-camera`: a glass window with the picture at its own shape, whole, capped at `min(51vh, 500px)` so Overview fits one screen at 1366 by 900; `#cp-hold` is `height: 0; overflow: hidden`, because its off-screen cards added 23 px of scroll), the
  selected printer's status is a compact card under it (`#ov-now`: state, file, progress with a tick at every tenth, the figures in a grid that wraps by width) and a row
  of chips (Temperatures, Quick control, Maintenance, Totals, Phone) opens sheets; the side is Needs you (the first three; "All N" opens the rest) and every printer
  (`#ov-printers`, the first five). It has its own deck (`Deck.create({ id: 'ov' })`).
- Opening scene (`intro.js`, last script; cover set in `theme-boot.js` as `html.intro-pending`): on a fresh start (navigation type `navigate`, not a reload) the
  twin card is borrowed into a full-screen layer, close up and turning, for 3 s (`.intro-stage` carries the room's `--twin-*` framing); then the camera pulls back
  (`[data-twin="reset"]`) to exactly where the Printer screen draws the printer, the layer's colour fades and the frame rises in (`html.intro-reveal`), and the card is docked
  back. Where the stage does not fill the window (a phone) the old shrink onto the stage runs instead. Off for reduced motion, an automated browser
  (`?intro` forces it), software drawing (`?intro=force` plays it anyway), Settings › Opening scene off, `?nointro`, or when the twin is not ready in 3.4 s; a click,
  a key or Skip ends it; the cover is also lifted by a 5.2 s timer so a page is never left covered. Replay: the command bar's "Play the opening scene". A first start
  (no saved screen and no Settings › Open on) opens on Printer.
- Ready to print (`loadHealth`, workshop-part2.js; the card was "Print health"): a quiet ring with a knob at its end (`#g-needle`, kept for `tools/testfix-check.js`),
  one of four kind phrases (Ready to go, Nearly there, Worth a look, Not ready yet) and what would help listed as gains ("+8 Overdue: ..."), never as penalties. The
  score is still Confirm Print's (`backend/print_gate.py`); blocked stays red and under 55. Its explainer is keyed `ready to print` in explain.js.
- AI print watch (`watchCard`, assistant-part1.js): the picture box is the printer's live camera (`PrinterPage.attachCam`; one player kept between redraws of the
  page, `watchCamHost`) with brackets, what the AI looks for, its last verdict and, on a real printer, a small copy of the picture it last judged; `Check now` runs a scan
  line over it (`.is-looking`, transform only).
- Time left (`hoursLeft`, `etaWords`, app-shell.js): the server's one estimate (`state.eta`, backend/print_eta.py); the old elapsed/progress guess remains only as the
  fallback for the static demo's recording. Show `etaWords(state)` beside a time so the figure says where it comes from.
- Files (29 November 2026; a fourth part on 10 December): four parts, **Projects** (`#projects-card`, `projects.js`, `projects.css`; `#/files` opens it), **Library** (`#/library`: the file library, the file detail with
  its viewer, `#orca-import`, the converter banner `#convert-card`, `#studio-link`) and **Queue**. Projects is one list of the library and the slicers' recent projects (`GET /api/projects`), with
  search, sort (remembered), source chips, List or Grid (remembered), a preview pane, and **Open** as the main action (and **Open in Snapmaker Orca** for a .3mf when the server names `slicer_app`, `data-reveal="orca"`, never in the online demo): `POST /api/projects/open`, then `Slicer.open(name)` for a model or project
  (G-code goes to the Library viewer). A dialog (`#pj-report`) interrupts only when the converter could not carry something over, the colours exceed the heads or the file would not convert; otherwise a toast
  says it in one line, and the words stay in the preview pane. The slicers' folders are asked about once (`#pj-ask`, `[data-allow]`; the demo never asks); the list reloads when the part opens, when the
  window gets focus, and every 8 s while it shows (`visible()`), and again after 1.2 s while `pending > 0`. "Continue where you left off" is the library's most recently opened file (the Slicer restores its
  own last plate by itself: `SL.restoreProject`). The toolbar has Bambu to U1 profiles, Photo to print and Add files; the command bar has Projects from your slicers and Open my last project.
  `tools/projects-check.js` (`tests/test_projects_browser.py`) drives all of it at 1366 and 390 px in light and dark. **Its contrast probe lays translucent layers over the room's own gradient
  colours (the body's background image) when nothing opaque sits behind; a probe that assumes white measures a pale room that is not there** (`tools/colour-plan-check.js` still assumes white).
  `tools/text-audit.js` lists `library` as a place, because `#/files` no longer opens it.
- **On the printer (FILES.4, 10 December 2026; `printer-files.js`, `printer-files.css`, `#printer-files-card`, `#/printerfiles`, the `onprinter` part of Files):** the G-code files the selected printer holds
  (`GET /api/printer/files?limit=500`, see `printer-link.md`), as a list or a grid (`dejavu1.printerfiles.view`, sort `dejavu1.printerfiles.sort`) with the slicer's picture in each
  (`<img data-hide-on-error>` over a `G-code` tile; no picture is an empty 204). It reads again every 10 s while the part is on screen, when the window gets focus, when the part opens and when a print
  starts or ends (`dv-state`). Choosing: a checkbox per file (24 px), All, a bar (`#prf-bar`) with Rename (only for one), Download, Delete and Clear; the file being printed shows "Printing now" and its box is
  disabled. **Print…** copies the file into the library (`POST /api/printer/files/fetch`) and opens Confirm Print (`Workshop.openConfirm`), held while any print runs. Rename and delete are dialogs
  (`#prf-dialog`): a refusal shows inside the rename dialog in words and keeps it open; delete lists up to six names, says the printer has no bin and focuses "Keep them". A simulated printer says
  it holds no files and no printer says so (the online demo records `limit=500` for the route: `VARIANTS` in `tools/online-demo/record.py`). The pointer starts in a new page's top left corner, which opens the
  sidebar over the first column: a check that clicks a checkbox moves the pointer first. Its List and Grid buttons carry `data-prf-view`, never `data-view`: the Slicer, the twin and Files' other parts read `[data-view]`, and `tools/projects-check.js` finds its Grid button by it. `tools/printer-files-check.js` (`tests/test_printer_files_browser.py`) drives it against the Moonraker stand-in.
- **Send to phone (FILES.4, 11 December 2026; `share.js`, the `.share-link` rule at the end of the phone sheet's styles in `guide.css`).** Any button with `data-share-kind` (`library` or `timelapse`) and `data-share-name` opens a sheet built from the pairing sheet's own classes (`phone-dialog`, `phone-sheet`, `phone-qr`, `phone-status`, `phone-type`): `Share.open` posts `/api/share`, draws the server's QR rows with `Phone.qrSvg(rows, label)`, shows the link once (never stored by the page), counts down the ten minutes, asks `GET /api/share` every 2.5 s whether the phone opened it and offers Copy, Stop sharing (`/api/share/stop`) and Done (the link keeps working). The buttons are in the library file detail (`workshop-part4.js`, both action rows) and the kept time-lapse rows (`workshop-part3.js`). In the online demo `Share.open` only says it needs the program on a computer. The server answers only a browser on this computer, so a page opened by the network address shows the server's words. Its buttons measure 34 px like the app's others (the pairing sheet's `min-height: 44px` rule loses to a later rule: an old quirk, not changed). `tools/share-check.js` (`tests/test_share_browser.py`) drives it, telling the server this computer's address is 192.168.1.20 because the sandbox has none.
- **Your changes (15 December 2026; `your-changes.js`, after `plugins.js`; `#yours-card`, Settings group `yours`; styles `.yrs-` at the end of `style.css`; backend `your_changes.py`).**
  `window.YourChanges` loads `/api/your-changes/style.css` as the last stylesheet and `/api/your-changes/script.js` after every script once `/api/your-changes`
  says `active` (never in the online demo or without a server; `?mine=0` or `?safe=1` skips one visit). `noteStamp` (called by `watchServer` with the alive answer's
  `your_changes`) swaps a changed stylesheet in place and offers a reload for a changed script. A throw from the person's script (`run`, and a window `error` whose
  file is theirs) is one toast with **Open without them**. The calls the guide (`backend/reference/your-changes-guide.md`) promises are `ready`, `onPlace`, `onPrinter`,
  `onTheme`, `addButton` (through `PageBar.add(id, action)`), `addStyle`, `go`, `place` and `file`; `tests/test_your_changes.py` `ThePage` checks they exist, so a renamed
  call changes the guide in the same commit. The card's setup, open and switch work only from this computer; on another device it says so. Named "Your changes"
  because the first-run setup already has a step called "Make it yours" (the look).
- Privacy card (`privacy.js`, `privacy.css`, `#privacy-card`, in Settings' Help group): draws `privacy.json` the first time Settings opens (a static file, so the online demo needs no route); every text through `esc()`. `tools/privacy-check.js`
  (`tests/test_privacy_browser.py`) checks it at 1366 and 390 px in light and dark. Its texts come from the JSON and are not in the translation catalogue.
- Settings (`settings.js`): Preferences' cards are moved into the Settings screen, `SECTIONS.modules` sorts every card into a group (Printers &
  connection, Look, Preferences, Phone & away, Security, Alerts & smart home, Tester mode, Updates, Plugins, Advanced, Help), the left list shows one group at a time and the
  search shows every card that mentions the words. **Look** is the Appearance card alone (13 December 2026: at 1200 px and wider a two-column grid, pictures on the left, the `.ap-side` choices on the right; the
  background buttons keep their hint in `title`); **Preferences** is `#prefs-card` beside `#layout-card` (glass.css, `.set-body` grid only while both show and no search miss is listed). `#/prefs` opens Preferences and `#/look` opens Look. **Find, test and add a printer** is one card, `#fleet-add-card`, whose home is Printer › All printers; `settings.js` `lend()` moves it into Printers &
  connection whenever Settings opens and back when All printers opens (moved, never rebuilt; both `SECTIONS` rules name it), so the orb's Connection settings lands on real controls. A printer that is not
  connected has **Try again now** (`/api/printers/retry`) and its reason as a sentence (`.reg-why`) under a short label. Demo data is in Advanced (`#demo-toggle` stays as a hidden input that `#demo-setting` mirrors).
- Maintenance (`app-modules.js`, `shell-panes.css`): `#mt-band` is a readouts band whose Overdue, Due soon and OK cells are buttons that filter `#tasks` (press the
  same one again for all; `renderTasks()` redraws and keeps the focus) beside the printer's totals; each `.task` row has three cells (name and description,
  gauge, actions) with a hairline under it and a 3 px status stripe, flat in every look. Overview's small `.task` rows are untouched. Files: the whole
  `#tab-files` takes a dropped file (`html.is-dropping` outlines the surface, `#file-drop` is the label) and an empty library is one dashed button
  (`#file-empty`). AI with none connected: the headline and the three gains as rows beside it (`.ai-intro`).
- **Screens that fit one window at 1366 by 900 (SHELL.8, 13 December 2026; measure with `document.scrollingElement.scrollHeight - innerHeight`):** the Farm desk's cards are three columns at 1240 px and wider (`farm.css`; layout.js places them, card order Best, Now, Heads, Worth, Filament) and Farm history is its own part (`farmhistory`); the Heads card shows 4 rows (`HEADS_SHOWN`) with Show all in its head; Upkeep at 1200 px and wider is a grid with the task list on the left and Error codes, the logbook and the swap card on the right (`shell-panes.css`, only while Filament is not the part shown); Models is two columns at 1200 px with the sites as 72 px rows (nine sites since 14 December 2026: Snapmaker Space joined, and Snapmaker Account joined the Snapmaker links) and the profile converter as a button in the sites' head (`#models-to-profiles`; the old pointer card is gone); the empty Library is `min(30vh, 230px)` tall. **All printers no longer grows with the number of printers** (13 December 2026): the printers and Find, test and add a printer are two panes of `#fleet-dock` (`Panes.side`, below) that scroll by themselves, so the page itself never scrolls at 1366 by 900 with any number of printers. The demo camera picture writes its labels at y = 46 so the page's own camera labels do not cover them (`timelapse.simulated_frame`, `tourCameraFrame`).
- Tabs: Overview (glance tiles, no twin); Printer (data-tab `control`, kept for saved tabs and
  tours: the cockpit above);
  Preferences (`prefs`). Photo studio has no tab button.
- Sections (`app.js` `SECTIONS`, `window.Sections`): Printer, Printers, Files, Care and Settings show
  one part at a time. Cards are sorted by `#id`, `.class` or the start of their h2 title; a card no
  rule names joins the first part. A new card on those screens needs a rule.
  `Sections.reveal` opens the part of anything scrolled to. The toolbar edge's parts row (`#pb-parts`) replaces `Sections`' own
  buttons (`.sec-bar`, kept hidden in `#pb-tabs` for ids); `Sections.choose(tab, key)` is still the one way to open a part. "Everything" is gone.
- `colour-bridge.js` + `colour-setup.js` + `colour-setup.css` (after `printer-extras.js`): the colour checker's setup window (`#colour-setup`, opened by
  `#colour-setup-open` on the Right colour loaded? card). `ColourBridge` is the USB route (Web Serial, only after Connect or an earlier allow; posts a reading
  only when its sensor has a head and the Pico is not already sending by Wi-Fi). `ColourSetup` makes `settings.toml` (`tomlString`, `tomlFor`, `problems`),
  lists sensors that wait for a head (Wi-Fi ones from the server, a USB one from the cable), runs the channel test, brightness (a command: over USB it is answered
  at once, over Wi-Fi it rides the next reading), the references and the bench. **The Wi-Fi password is used in this window only: never send it to a route.**
  A switched-off module shows a notice at the top (`#cs-module-live`; its button uses the global `[data-turn-on]` handler) and the address and printer problems wait until the app has answered
  (`problems(v, known)`; the module-off answer is not connection info). Up to three of this computer's addresses start ticked (the Pico keeps four, `problems` refuses more). **Copy the report**
  (`diagnosticsText`, `collectDiagnostics`) writes plain English for a message and blanks the Wi-Fi name, password and pairing code wherever they appear: add every new private field to `secrets`.
  **The setup is offered in four places, all with the module off or demo data on** (`#colour-setup-bar` is never hidden any more): the toolbar of the Filament screen (`ACTIONS.filament` in pagebar.js),
  the Right colour loaded? card (`#colour-setup-open`), the search bar (`ACTIONS` in finder.js) and Settings, Optional extras (a `[data-colour-setup]` button on the colour checker row; one document-level
  handler in colour-setup.js opens the window for anything carrying that attribute). A new place that offers the setup only needs that attribute.
  **Options** (`#cs-options`, 19 December 2026) at the end of the window save one change at a time to `/api/colorcheck/prefs` and say Saved or why not in `#cs-o-say`; head names reach the cards
  through `ColourLook.setNames(prefs)` (from `/api/colorcheck` and `/api/colorcheck/sensors`). The card's checker colour is the second `.cl-tile` of `ColourLook.compare` (the old `.seen-text` is gone).
  `tools/colour-setup-check.js` drives all of it with the real firmware as a stand-in Pico and a fake `navigator.serial`. **Keep diagnostics out of it** (request listeners, a fault handler, extra
  logging): they changed the timing enough to make the Pico steps fail about half the time, and the untouched script passed 3 of 3 (27 November). **The "requests unanswered for 15 s" lead of 27 November was the window's own timer, not the server or the network (29 November):** a dialog's `close` event is a queued task, so it can arrive after the window was opened again, and the handler cleared the new window's refresh interval; Turn it on then stayed on "Turning on…". Every `close` handler that stops work now starts with `if (dialog.open) return;` (`colour-setup.js`, `phone.js`, `player.js`, `plugins.js`, `replay.js`; `TestDialogCloseHandlers` in `tests/test_frontend_refresh.py` reads them all), and `--only entry` closes and reopens the window in one go to prove it. `noteModules` (app.js) fires `dv-modules` each time the page reads the module list; the setup window listens and refreshes at once. Never stop a timer, a video or a plugin in a bare `close` handler.
- `printer-page.js` + `printer.css`: the Printer page, the Overview cards, the camera view (`.pcam`,
  at most five pictures a second, only while visible) and Preferences.
- `workshop.js`: live WebSocket with a polling fallback (asks once a second and retries the WebSocket
  every 10 s); `nudgeLive` reconnects on visibilitychange, online and bfcache pageshow. Fleet cards,
  Needs you, files, dialogs, morph animations.
- `launchpad.js`: setup (skippable), the desktop-app card, update settings. One quiet offer after the first real connection (`offerDesktop`: a message
  with "See how", once, key `dejavu1.desktopOffer`; never on a phone, in the demo, in the installed app or when the launcher already opens a window). Browser-only names never
  enter requests. Setup has seven steps on a computer and five on a phone (`PHONE_STEPS`: no code to scan,
  no desktop app or updates, a Home Screen step instead; a phone is a narrow screen with a coarse pointer).
  Continue on the printer step connects a typed address first (`connectPrinter`; a second Continue skips it);
  a printer already in the list is reused. Its flags go through `store` (app.js), which falls back from
  localStorage to sessionStorage to the page's memory. `tools/setup-walk.js` checks all of it in Chromium. `phone.js`: the QR sheet and `?pair=` redemption; `Phone.install()` picks install
  steps (Chrome installs only from https, localhost or a flagged address).
- `errorhelp.js` + `errorhelp.css`: the error code window (a `glass-dialog`), the one-line strip (`ErrorHelp.strip(problem)`) the print tile, Overview card and logbook
  share, the Care tab's "Error codes" lookup card (`#error-codes`, named in `SECTIONS`) and "What the printer said lately". Anything with
  `data-errhelp="CODE"` opens the window (a capture-phase handler that stops the press, so a strip inside a tile does not also open the tile's sheet). Guides arrive as
  plain blocks from `/api/errors/guide` and go through `esc()`. YouTube loads only after the play button (`youtube-nocookie.com`, `referrerpolicy` set because the
  app sends no referrer and the player refuses with Error 153 without one); the page's own address goes to YouTube, which the line under the button says. The
  online demo's `tourGet` answers `/api/errors/guide` with a note and the wiki's link, and records a few codes (`error_variants` in record.py).
- **"What the printer said lately" (`loadSaid` in `errorhelp.js`)** draws the printer's `messages` (newest first, 8): the kinds Problem, Error reply, Shutdown and, from CARE.6, Update waiting, Update, Processor, Announcement and Power, an announcement's "Read more" link only when it is https (`rel="noopener noreferrer"`). It reloads on a `printer_problem` or `printer_notice` live event while the card is on screen; the `printer_notice`
  event is also a toast (`workshop-part5.js`). `tests/test_printer_announcements.py` checks both as source.
- `explain.js`: an ⓘ after each known card title (HELP, keyed by the title's letters and digits) and
  `[[word]]` glossary links. Write notes in plain words. `tests/test_explain.py` fails when a note's
  card is renamed. `finder.js` (Ctrl/Cmd+K) ignores the ⓘ button; `tests/test_finder.py`. Its search box lives at the right of the top bar (`.feature-finder`) and moves into the phone's More sheet.
- `guide.js`: tours. The quick tour (`Guide.everything()`) is nine stops; keep it short. More detail
  lives in `Guide.screen(tab)`, 1 to 4 stops per screen.
- `orb.js`: the notification orb (in the floating dock); `toast()` hands every message to `Orb.notify`. One translucent
  sphere tinted by `--orb-tint`, no centre dot.
- `versions.js` + `versions.json`: Version & updates, the header chip and each version's tour.
- `layout.js`: two-column card grids (`.grid-2`, `.desk-grid`) fill without holes. Each card gets rows as
  tall as itself (1 px rows) and the next card goes in the shorter column; grids that follow each other
  are wrapped in one `.flow-run`. A card in a grid needs no rule; a new full-width card goes outside one.
- - Phone layout (≤ 720 px, end of `theme.css`): `.desk-only` cards hide on phones, `.phone-only` the
  reverse; give new computer-only cards `desk-only`. Keep the first phone screen short.
- `sw.js` caches only `offline.html`, never API replies or commands.
- **Product page** (`welcome.html`; `welcome.css`, `welcome-parts.css`; 23 December 2026): the film (YouTube's player, one press), four cards (colour checker, your own AI,
  custom UI, bundled slicer) that play their animations in a dialog over the page (`welcome-reel.js`), a section per feature, the wall of features, a "when this happens" table,
  and install. `welcome-motion.js` is the little film engine (`Show`: a scene is a function of time). `welcome-parts.js` has the colour checker show, the AI answers that zoom in
  on the duck, the phone stand being built (`welcome-stand.js`, its shade in `welcome-stand-shade.js`), the app-change drag, the Slicer itself in a frame
  (`/?demo&only=slicer`, `demo-only.js`) and the wall. `welcome.js` has the film and the printer's screen (tour that plays when in view until someone presses, looks, the clip
  `demo/u1-video.mp4`). Every photo and window is whole, never cut off; no circles, arrows or handwriting on photos; no film chapters; a press starts each show (reduced motion
  steps through stills). Pictures come from `tools/marketing-images/` (`export.py`, `slicer-clip.js`, `stand-shade.js`; `readme-loops.js` records the four animations and the
  stand for the README). `tools/readme-images/check-marketing.js` checks the page.
- **Benchmark page** (`benchmark.html`, `benchmark/`): `benchmark/data.js` is written by `tools/bench-score.py`; `tests/test_bench_score.py` holds the figures.
  `benchmark/chart.js` (`drawBenchChart`) draws the chart there and in the link-preview pictures (`tools/marketing-images/bench-chart.js`). Every chart says its date and sample size.
- **The demo is calm and the visitor runs it.** Nothing is broken until they break it. `demo-controls.js` is the bar at the bottom of the Printer screen (time, speed,
  spools, trouble, names; it folds to a small button on other screens) and `demo-camera.js` draws the camera. The trouble it offers is recorded by
  `tools/online-demo/record.py --trouble`. Neither file does anything outside the online demo.
- **What a visitor can do, and what needs the app.** `loadDemoParts()` (`app-demo.js`) loads the demo's own scripts; the app's page never names them.
  `demo-guide.js` is the "Online demo" button: things to try, what works here, a line on each place that is only shown, and the orange "This needs the app" when a press is refused
  (every refusal starts "Not in the online demo"). `demo-slicer.js` + `demo-slicer-worker.js` slice the plate in the browser and say so: never call it the app's engine.
  `demo-screen.js` is the printer's screen to press; its pages come from `tools/online-demo/record_screen.py`, run again after a change in `onprinter/dvscreen`.
  Rules (Automations) run on the practice printers until a reload.
- `welcome.html` is served first on a static host: `/api/modules` returns 404 there and `app.js` hands
  over to it. `/?demo` and `/?dashboard` skip that. Social-card tags use the public site's
  absolute URL (`test_link_preview_image_is_the_bundled_card`).
- **The public site** is the Cloudflare Pages project `deja-vu1` (https://deja-vu1.pages.dev): it publishes `frontend/` from `main` when a file there
  changed, about a minute after the merge, with no build command. `frontend/404.html` is read by that host only. Keep it: without it Pages answers every unknown
  address with `index.html` and 200, and `/api/modules` no longer says "no server here". Files are at most 25 MiB each. The first address, a workers.dev
  one, belongs to the Worker in `wrangler.jsonc`, which publishes `tools/old-address/_redirects` and forwards every page. Never put it back in a link.
- `desk.js` (Farm desk in Printers), `telemetry.js` (Overview readout, fed by workshop's `dv-state`
  event), `logbook.js` (Care), `insights.js`, `printroom.js` (four-head editor), `backup.js`.

- `tester.js` + `tester-study.js` + `tester.css`: Tester mode. `tester.js` records from the first start once `serverReady()` has
  resolved and the module list says the module is on, never in the online demo (`tour.on`) or without a server, and never sends
  `/api/tester/*` calls itself into the record. A control is named by its id, an action attribute from `ACTION_ATTRS` (never
  `data-file`, `data-id`, `data-printer`) or, last, its own words with file names replaced. Presses carry how they were made, the
  order, where they landed and the pause before them; clicks are timed to the next paint (a task queued from inside
  `requestAnimationFrame`) and wait up to 300 ms for the requests they started. Only trusted events are recorded. The setup
  wizard and the guided tour are watched from outside (MutationObservers on `#setup-dialog`, `#setup-step` and `<html>`'s
  `guide-open`); `launchpad.js` and `guide.js` are not changed for it. The tester's own panels carry `tester-ui`, which the
  recorder leaves out. `#tester-dock` holds the "Something felt off" button (`#tester-felt`, flat on purpose: glass behind the moving 3D
  view cost frames) and is hidden while the guided tour is open; there is no chip, hub, welcome panel or end-of-test panel, and nothing
  appears with the first-run setup. `#tester-note` takes a tag and the error just before it (a lost server is recorded but never turns the
  button into an alert). `tester-study.js` is the 22 questions: the dialog `#tester-q` (opened by `#tester-answer` in Settings or
  `Tester.answer()`), nine steps and a last one that saves the report; "Didn't try it" only on the two optional questions. The Settings
  card (`#tester-card`) has no switch (an "Always on" pill, `#tester-progress`, Answer the questions, View report, Save tester report,
  Delete tester data) and `#tester-off-note` for a run started with `DEJAVU_TESTER=0`. In the demo it shows `SAMPLE` figures that must
  match `tester-report-sample.html` (`python3 tools/tester-sample-report.py`; `tests/test_tester.py` checks both); the questions never
  show there.
- Reads that fail: `getJSON` (app-demo.js) asks again once after 0.7 s and then throws `ServerLost` (`quiet: true`), which no page shows
  as an error; a global `unhandledrejection` listener swallows network losses and asks `watchServer` (app-start.js) to look at once.
  The "stopped answering" strip appears only after `QUIET_MS` (10 s) of silence. Commands (`postJSON`) are never retried.
- The time-lapse list (`loadTimelapse`, workshop-part5.js; `loadPrinterVideos`, part3) draws into three boxes (`#tl-note`, `#tl-flips`,
  `#tl-printer`) and replaces one only when its HTML changed; a failed or refused read leaves what is drawn (a switched-off module adds a
  note and dims it). Keep a copy is a server job: the press returns at once, `/api/timelapse/jobs` is polled while one runs and the
  row shows "Copying 63%". Do not hold a long request open from the page: a browser keeps at most six connections to one address.
- The Printer page camera (`printer-page.js` `startCam`) tries a saved stream address, then WebRTC where offered, then the live stream, then
  still pictures, skipping what fails (remembered per printer until reload) and saying which is showing in `.pcam-note`.
- The 3D twin draws again only when `twinSignature()` (workshop-part2.js) changes, it follows a print, or something moves; its drawing
  steps down in resolution (`twin3d.js` `adaptQuality`) when a draw is slow and waits 2.5 times a slow draw's cost. `tools/freeze-profile.js`
  shows where a screen's freezes come from; `tools/testfix-check.js` holds the browser checks for all of this.
- **The helper is named Vu (AI.4, 14 December 2026):** the panel's title is "Vu, your helper", the instructions open with "You are Vu", Esc stops a running answer (a second Esc closes the panel), and a `plugin_draft` proposal draws `pluginHTML` (the checks in words, Add this plugin posts `/api/plugins` `install`; a new plugin starts off). The Ask button keeps its word.
- `assistant.js` + `assistant.css`: the AI assistant's Ask button and panel (`.liquid-glass.deep`, a
  right-edge strip, a sheet on phones). Views: chat (your message is drawn at once with `is-sending` and
  replaced by the server's copy; steps as a toolpath; results as cards from `m.card`: printer gauges,
  slice, model with thumbnail, spools, care, queue, rule), history (saved conversations from
  `/api/assistant/chats`), connect (plans first: Claude Code sign-in and Sign in with ChatGPT run from the
  form, local, then keys behind a fold with the one note on keys, `KEY_NOTE`) and settle. The header chip
  (`#ai-who`) switches the AI and model. Hand-offs (`page` with `spot`, `confirm_print`, `ui` theme/tour)
  run once, only for steps that arrive live (`autoFrom`), never when an old conversation is reopened.
  `goTo(place, spot)` opens a place, reveals the card's part and lights it (`.ai-spot`); files open
  through Files first (`openFile`). Suggestions show only on the first few opens (`dejavu1.ai.opens`).
  It also draws the AI tab (`#ai-page`): features first (`watchCard`, `FEATURES`), set-up as small
  cards (`#ai-setup`). `html.ai-on` and the shortcuts in `SPOTS`, the Automations "Describe a rule" card
  and the AI presets exist only while an AI is connected; `afterDisconnect()` removes them all and the
  launcher turns into a quiet round button (`is-quiet`). With none, nothing else in the app may mention
  AI. `.ai-glow` is the one-minute welcome (transform and opacity only). It wraps `window.toast` to offer
  "Explain the last warning". Photos are shrunk in the browser (`shrink`, under 1 MB as JPEG). In the
  online demo (`tour.on`) it never calls the server: a scripted helper sends the demo's own simulated
  commands and says what it is. Model text goes through `rich()`, which escapes first.
- **Parts card and Slicer plan (CREATE, 10 December 2026; `parts.js`, `parts.css`, `slicer-plan.js`, the plan card in `assistant-part1.js`).** `Parts` (`window.Parts`: `attach`, `refresh`, `context`, `node`, `show`, `onScreen`) owns one persistent
  `<section id="ai-parts">` that `connectedPage()` slots into the AI screen (`#ai-parts-slot`, `Parts.attach(slot)` after every redraw; reads `/api/parts`, at most every 4 s). It shows the part and version picked (a version list, 3D view through `DV3D.Viewer`
  with the thumbnail as fallback, size, volume, weight if solid for the chosen material, shell badge), Open in Slicer, Build on this version, Download, Rename, Forget, Measure again and "Ask for a change" (`Assistant.ask`), and a permanent
  library picker (`#pt-more`) to start a part from an STL, 3MF or OBJ. Weight is volume times density worked out in the browser, named a ceiling. `context()` says which part and version are on screen only while the card is visible, and
  `onScreenContext()` (assistant-part2.js) joins it with `SlicerPlan.context()` (the plate's objects, why it cannot slice, settings changed from the preset, the last slice) into the message's `context`.
  A `slicer` proposal draws `planHTML` (steps with `is-wait|doing|done|failed` marks; **Nothing changes until you press Run this in the Slicer**). `SlicerPlan.run(steps, {step, stopped})` carries each step out through the Slicer's own
  buttons and checks that each did its work (the plate count grew, the slice reached a state, Confirm Print's dialog opened) rather than trusting a toast: a step that fails stops the plan with its reason. **A plan never starts a print:**
  `send` opens Confirm Print (`Workshop.openConfirm`) or posts `{filename}` to `/api/queue/add`. Stop waits for the job to exist, posts `/api/slicer/jobs/<id>/cancel` **without `api()`** (that adds `?printer=` and the job's own printer must match) and says
  so honestly when the cancel was refused. Never write `{ file }` to the queue route: it reads `filename` (`TestEveryQueueButtonSendsTheKeyTheServerReads` reads every post in the scripts; the Slicer's own Add to the queue menu item was wrong until
  10 December). `tools/parts-check.js` (53 checks, `tests/test_parts_browser.py`) and `tools/plan-check.js` (35, `tests/test_plan_browser.py`) drive both at 1366 and 390 px in light and dark against stand-ins (`STAND_IN_DELAY` slows the
  stand-in engine so Stop has a job to cancel). The online demo turns the recorded part in the same 3D view.
- **Bed mesh care (CARE.2, 10 December 2026; `mesh-care.js`, styles at the end of `printer.css`, `#pp-mesh-care` inside the Bed mesh card).** `MeshCare` (`window.MeshCare`: `load`, `paintTwin`, `twin`) draws four blocks under the map and redraws each alone: what the mesh says
  (the words and the one thing to do from `/api/printer/mesh/history`, a layer height remembered in `dejavu1.meshLayer`, Keep it), the guided measure (a form whose Start stays off until "The bed is clear" is ticked, the job's steps in a `role="status"` list, Stop that
  goes off once probing begins and says why; it polls `/api/printer/mesh/measure` every 2 s only while a job runs), the kept meshes (a thumbnail each on **one shared colour scale**, View, a two-step Forget, the comparison with the mesh before it) and the twin's
  box. Its classes start with `mcare-` because `mc-` is the printer's own buttons (`printer.css`). The Bed mesh sheet now brings the twin along (`cockpit.js` `SHEETS.mesh`). **The twin's model is private to the Workshop script**, so `workshop-part2.js` hands it over with
  `MeshCare.twin(twin.model)` as it does for `TwinLayers`; a script must never look for `twin` itself. Painting: `twin.model.setBedMesh(mesh, colour)` redraws the plate texture (`plateArt`, `paintMesh`, `PLATE_AT` equal to `bc` in `twin3d-scene.js`, a source test checks) and the colours
  go through `underLight` first, because the twin's light turns any flat colour on the plate pale (a plate colour of 40 of 255 shows as 174): the map's colours are squeezed into the 156 to 248 that can show and turned back into what must be put on the plate, so the tints keep the
  map's hues and order but are paler. The checkbox shows the mesh only while the twin's case is see-through or off, so a button next to it presses the twin's own **See-through** and **Top** buttons. The online demo's recording holds three kept meshes on each idle practice printer
  and answers Measure, Keep and Forget with a refusal in words (`tourPost`). `tools/mesh-check.js` (`tests/test_mesh_browser.py`) drives it on demo data at 1366 light, 1366 dark and 390 px, including a pixel check that the lowest corner paints blue at the front left.
- **Head care (CARE.1, 10 December 2026; `head-care.js`, styles at the end of `printer.css`, `#pp-heads` and `#pp-heads-body` in `index.html`, module `maintenance`).** `HeadCare` (`window.HeadCare`: `load`, `twin`, `marks`, `data`) is a sheet on the Printer screen
  (dock button "Head care", `SHEETS.heads` in `cockpit.js` with the twin beside it; the dock template takes an optional module per item, default `printer_control`). It reads `/api/printer/heads` and draws a summary line, the printer's own message
  (Snapmaker's sentence), a card per head (tool changes "counted by the printer", retries, errors, print hours and prints) and two task rows per head (status chip, reason, progress bar, "How to do it", **Done today**, **Done on another day** with a date
  field whose `max` is today), the limit form, a log of what was recorded and the guide and video links (https only, `rel="noopener noreferrer"`). A task nobody recorded shows no reason sentence, one hint line says it once. It reloads on a printer
  change, when a print ends and every 5 minutes while visible, and hands the twin `{T0: 'overdue' | 'due_soon'}` for the heads that need care (`twin.md`). Classes start with `hcare-`; one delegated listener on `data-hcare` attributes, no inline handlers.
  **The Farm desk's "Heads across your printers" card** (`#dk-heads` in `desk.js`, from `/api/fleet/heads`, kept as `data.wear`): a 3-column table (head, tool changes with retries and errors beneath, care chip with the last-care date beneath),
  the first 12 rows and a "Show all N heads" toggle; **keep it at three columns, four stacked the header at 390 px** (the text audit found 80 findings). The online demo answers Done and Limit with a refusal in words (`app-demo.js`); its recording holds care
  records seeded by `tools/online-demo/record.py`. `tools/heads-check.js` (85 checks, `tests/test_heads_browser.py`) drives it at 1366 light, 1366 dark and 390 px on three practice printers, then the desk.
- **Calibrate (CARE.3, 11 December 2026; `calibrate-care.js`, styles at the end of `printer.css` with classes that start `ccal-`, `#pp-calibrate` and `#pp-calibrate-body` in `index.html`, module `printer_control`).** `CalibrateCare` (`window.CalibrateCare`: `load`, `data`) is a sheet on the Printer screen (dock button "Calibrate" after Head care,
  `SHEETS.calibrate` in `cockpit.js` with the twin beside it). It reads `/api/printer/calibrate` and draws four blocks that each redraw alone: heater tuning (a heater and a target, a note that a run cannot be stopped except by Halt, the tunings kept), vibration compensation (the
  settings the printer runs now, a Read button, a "plate is clear" box that must be ticked before Start, the runs kept), head offsets (a table of each head's X, Y and Z in millimetres, Keep a copy, the change since the copy kept) and flow and pressure advance (pressure advance and smooth time per head,
  Snapmaker's guidance, a button to the Slicer's calibration prints at `#/slice`), then a source note (demo data is labelled). A run's steps are a `role="status"` list; the page polls `/api/printer/calibrate/job` every 2 s **only while a run lasts** and reloads every 20 s while the sheet is visible.
  A button that cannot be used says why in words (`whyNot(kind)`), and every other printer control is refused by the server while a run lasts. One delegated listener on `data-ccal` attributes, no inline handlers; numbers sit in `.ccal-num` (no wrapping). The online demo shows recorded readings and answers every
  button that would change something with a refusal in words (`app-demo.js`). `tools/calibrate-check.js` (92 checks, `tests/test_calibrate_browser.py`) drives it at 1366 light, 1366 dark and 390 px on practice printers, including a held card on the printing one.
- **More colours than heads in Files (COLOUR.6, 12 December 2026; `colour-split.js`, styles after `.cm-status` in `workshop-files.css`, classes `cs-way`, `cs-name`, `cs-cost`, `cs-list`).**
  `renderColours` (`workshop-part4.js`) calls `ColourSplit.show(entry, data, stillOpen)` into `#fd-split-host`: with `data.over` it fetches `GET /api/colours/split` and shows the
  two ways (Split into jobs, One print with hand swaps), each dimmed with the server's reason when it cannot help; with `data.hand_swaps` (a saved copy) it lists the pauses and
  offers Slice with the pauses (`POST /api/slicer/slice` with the copy as it is). Every sentence is built whole from the plan in the script (one per count case); the list does
  not use `.cm-merges`, so `tools/colour-plan-check.js` locators stay unique. The online demo refuses the saves and the slice in words. `tools/colour-split-check.js`.
- **Confirm Print: head swap, colours by height, bonding and commands (COLOUR.2, COLOUR.3, COLOUR.5, SLICER.9, 11 December 2026; `head-swap.js`, `colour-runs.js`, styles at the end of `workshop-files.css` with classes `gf-head`, `gate-heads`, `gate-colours`, `gc-band`).** `renderGate` (`workshop-part3.js`) gives each filament row `data-th` and an `id="gate-fil-h"` heading,
  then hands the dialog's body to `HeadSwap.into(body, gate)` and `ColourRuns.into(body, gate)`. **HeadSwap** adds a "Prints on" list to each row (and a sentence with a Put back button) when `gate.head_map.can_change`; a change posts `/api/printer/control/head-map` through `runCommand` and the gate redraws; the fix buttons of kind `head` (`data-fix-colour`, `data-fix-head`) do the same
  (`workshop-part5.js`). **Closing the dialog puts the table back** to what the printer held when it opened, unless a print has started (`lastPrinterState` busy), and its `close` handler starts with `if (!$('confirm-dialog').open)` like every dialog's. **ColourRuns** reads `GET /api/print/colours?file=` (cached 20 s) and writes what the file contains
  (one colour, colours by height, mixed within layers, a pause command and where) with a chip per band under the filament heading; it says what the file holds and never what the printer does with a pause. The layer slider (`twin-layers.js`) gets tick marks where the file changes colour (`.tl-track`, `.tl-marks`) and its words add "Printing with T0." or "The colour changes here, to T2."
  (`twin3d.js` hands the bands to the slider as `print.bands`). Bonding sentences and the command check arrive as `gate.info` and `gate.warnings` lines in the dialog's usual lists: no script of their own. The online demo refuses a head change in words (`app-demo.js`). `tools/head-swap-check.js` (`tests/test_head_swap_browser.py`) drives it at 1366 light, 1366 dark and 390 px on the practice printers.
- **Safe controls (CARE.5, 11 December 2026; `safe-controls.js`, styles at the end of `printer.css` with classes that start `psb-`, `#pp-safe-lock` in the Move card and `#pp-safe-bed` under the bed temperature in the Temperatures card, module `printer_control`).** `SafeControls` (`window.SafeControls`: `load`, `data`) reads
  `GET /api/printer/safety` and draws two notes that each redraw alone through `paint()` (so a redraw never takes the keyboard focus from the plate list). The **lock line** (`role="status"`, hidden until it has words) says which controls wait and why: with a print running or paused, one sentence naming homing,
  moving, extruding, head changes, feeding, motors off, probing and the printer's own buttons and what still works; away from a print only what moves the head (a lost link, a calibration, a printer that has not said it is homed). **The bed suggestion** shows the middle of Snapmaker's range for the materials in the heads on the chosen plate,
  the range it comes from, the source link (https only, `rel="noopener noreferrer"`, `.keep` so "I know my way around" cannot hide a figure's source), the limits Deja Vu1 holds the heads and bed to (the printer's own when it gives them) and **Set bed to X, which sends only when pressed** (`runCommand` to
  `/api/printer/control/bed-temperature`); the plate list posts `/api/printer/safety/plate`. It asks again when the printer's state signature (state, link, homed axes, active head, each head's material) changes (debounced 250 ms), when the section is shown and every 15 s while visible. A read in flight is
  never dropped: a second `load()` waits and reads once more. **The printer's own buttons and Motors off are disabled while a print runs** (`printer-page.js` `renderMacros`; the old "Run it anyway?" question is gone from there and from the macro form in `printer-extras.js`, because the server refuses a macro in a print) and the online demo refuses a macro during a print in words
  (`app-demo.js` `moves`). The warm-up presets (`DEFAULT_PRESETS` in `printer-page.js`) are common usual-spool numbers and are not Snapmaker's; the suggestion beside them is. `tools/safe-controls-check.js` (`tests/test_safe_controls_browser.py`) drives it at 1366 light, 1366 dark and 390 px on practice printers
  (the idle one gets a PLA and a PETG spool through the app's own filament route first), and the recorder seeds the same two spools on `u1-garage` so the online demo shows the suggestion.
- `app.js` `Familiar`: after four opens and three screens used, `html.familiar` hides the "Show me this
  screen" buttons and the intro line (Preferences → Beginner tips, or Ctrl+K "tips", brings them back).
- `rail.js` keyboard: `GO_KEYS` (G then a letter), Alt+1 to 9 (the nine places), `[` keeps the sidebar open or lets it close by itself, `H H` is Halt (`strip.js`), `?` opens
  `#kb-sheet`; `typing()` skips text fields but not switches. `OLD` maps fleet, control, library, care, modules, autoprint, prepare, jobs and materials.

## Glass and text systems (21 November 2026)

**Glass (`glass.css`, loaded after `cockpit.css`).** Two grades under one rule (Apple's Materials guidance): controls and navigation (the sidebar, the toolbar, the tool
palette, readings on the printer, sheets) are Liquid Glass, tier 3 and 4; content panels (cards, fleet cards, Settings groups, Overview's side panels) are the quieter
frosted material, tier 2 (`--m-tint`, `--g-blur`). Everything sits over **the room**: a neutral cool field with a faint 32 px grid (`body` background in glass.css),
the dots (`backdrop.js`) and, softly, the colours of the loaded filaments (`.pool-a`, `.pool-b`). No panel is opaque paper and no glass sits on glass. A card inside the
Printer room, Overview or a sheet is excluded from the generic card rule (`:not(.cp *):not(.ovd *)`): those are laid out by cockpit.css. The look is technical on purpose:
16 px panels, 10 px controls, hairline rims, flat buttons, rectangular tags on leader lines, gauge ticks on progress bars, viewfinder corners on the camera, mono figures.
Reduced transparency makes every panel solid, increased contrast adds borders, reduced motion removes the glints (end of glass.css and cockpit.css).
**Panel spacing and the specificity trap.** Panels are 14 px apart on every screen: the one floating-panel rule gives each panel `margin: 0 0 14px`, a grid or flex stack that
already has a `gap` (`.grid-2`, `.flow-run`, `.desk-grid`, `.ov-grid`, `.fleet-grid`, `.set-body`) takes it off its panels, and a wrapper's own top margin is zero. The rule carries two
`:not()` exclusions, so it is more specific than any plain `.card` or `.fleet-card` rule: **a later rule for the same panels must name the same exclusions or it silently loses**
(this is how the printer cards lost their padding and stacked cards lost their gap, on screens that looked fine). The audit's `flush`, `tight` and `uneven` checks find it.
**A panel whose heading is all that shows** (its body `[hidden]`, its `.card-sub` hidden for "I know my way around") has no line under its heading (glass.css, `:has()`), so it reads
as one row, not an empty box. **Dark mode and raw colours:** a tile drawn with a raw light colour (`rgba(255, 255, 255, .6)`) needs a line in `dark.css` or it is pale grey under white
text in dark (Readings' figures and History's findings were); prefer the tokens. **Fold toggles** (`details > summary`) are flex rows with `gap: 8px`, because a flex row drops the
space after a text marker; `.log` toggles draw a chevron. **Farm:** a job bar under 7% of the day is labelled just after it (`.dk-tag`) when the lane has room; `.dk-scroll` hides
its vertical overflow because the marker for now is drawn 9,999 px tall.

**Text (`text.css`, `text.js`).** One rule set for text that does not fit. Prose wraps and a long unbroken word wraps too (`overflow-wrap: anywhere`, which also lets flex
and grid items shrink to it). Names and labels are one line with an ellipsis (the selector list at the top of text.css; add a new kind of name there); a button keeps its words and
only a label that carries a printer or file name may shrink. Nothing is under 11 px (the floor list at the end). `text.js` does three things: it puts the full text in the
`title` of anything cut when the pointer rests on it, it cuts a file name in the middle (`.mt`: start gives way, extension and version stay; the cut falls between words), and
it adds `<wbr>` hints after `_ - . /` in long names inside wrapped text. **`node tools/text-audit.js`** is the check: every screen, each sheet and Settings group, at 1366, 1024
and 390 px (`--dark` adds dark, `--focus` tabs through every screen, `--only a,b` limits it), with the server's answers rewritten on the way so every printer, file and task name
is about 70 characters longer and the WebSocket is off. It reports clipped, outside, hidden (a control a box cuts away or pushes out of the window: text cut away whole is not "clipped" text), collide, stacked (text forced down one or two characters a line), flush (text touching its panel's edge: the panel lost its padding), overlap, tight (panels under 8 px apart), uneven (panels 8 to 48 px apart but not 14), wrap, mute, tiny, target, unnamed and focus findings and exits 1 on any;
`tests/test_text_system.py` runs it. Run it after any change to a screen.

## Building blocks (the SHELL frame)

Every screen is made from these. Reuse them; add a variant only when a screen needs one, and say so here. `design/shell/PLAN.md` (private
repository) holds the reasons.

| Block | Where | What to know |
|---|---|---|
| Frame | `#shell`, `shell.css` | Grid: sidebar, working surface (`main.wrap`). 8 px gutters. At 720 px and less the surface is the page and the dock is fixed at the bottom. |
| Surface | `html.has-shell .wrap`, `shell-panes.css` | Paper, one shape. A `.card` inside it has no box: it is a cell with a hairline under it, its `h2` is a small mono-caps label, and `.card-head` is a 38 px row. Write cards as before; do not add backgrounds, borders or shadows to them. |
| Toolbar edge | `#topbar`, `pagebar.js` | The place's name, its parts (`Rail.partsOf`), its buttons (`ACTIONS`), the search. Parts never open another place. |
| Activity tray | `#act-btn` in `#topbar`, `activity.js` | Long jobs in words (slicing, the engine install, uploads, a print starting, time-lapse copies) with one button each to where they belong. It only reads; jobs that run in the page report with `Activity.add()`, the rest it asks the server about. |
| Pane, divider | `panes.js` | `.pane` scrolls by itself; `.split` is a W3C window splitter. Put cards in a pane with `Panes.put`; give a new divider a name so Reset layout covers it. |
| Docked side pane | `Panes.side(host, opts)`, `.dock-fill`, `.dock-main`, `.dock-side`, `shell-panes.css` | SHELL.1, 13 December 2026. A host holding a `.dock-main` and a `.dock-side` gets one named divider (`dock-fleet`, `dock-projects`, `dock-ai`) and `.side-docked`: two panes side by side, each scrolling by itself, the side's width in `--dock-side`. Enter on the divider folds the side away and back, a double press restores the default. At 1100 px and wider and 560 px and taller only; below that the panes stack. Used by All printers (`#fleet-dock`), Files › Projects (`.pj-body`, the list and the chosen project) and the AI screen's set-up cards. A child of a docked pane that must keep its height (a picture, a title) needs `flex-shrink: 0`, as `.pj-preview > *` has. |
| Floating panel | `float-pane.js` (`FloatPane.float(name, el, opts)`, `holds`, `wasOpen`, `state`; event `dv-float`) | SHELL.7, 13 December 2026. Moves a card (never a copy) into a glass window with a title bar: drag, arrow keys, a size corner, Pin (over every screen, only with `opts.pin`), Put back to `opts.home`. Kept in `dejavu1.layout.float.<name>`, so Reset layout puts it back. Used by the G-code console (`#gcode-float`, pinnable, cockpit.js; its first float opens between the left cards and Halt with the camera, `clearOfHalt` through `opts.at`, because Halt sits under floating windows) and the Slicer's Objects list (inside the Slicer area). A deck sheet whose card floats brings the window forward instead (deck.js). Settings › Preferences › Floating windows says what floats in whole sentences. On a phone the Slicer's Float button is hidden and a floating window sits full width above the dock, with no dragging or sizing. `node tools/panes-check.js` (`tests/test_panes_browser.py`) drives the panes and the floating windows. |
| Stage | `.stage` | The main view that fills the space (the twin). Tiles dock around it. |
| Tile, sheet | `cockpit.js`, `overview.js`, `deck.js`, `cockpit.css` | A tile is a glance (a few figures, one press); a sheet is the pop-up it opens, holding existing cards and bringing the twin and camera along. A screen that is a glance never scrolls. |
| Readouts, row | `.readouts`, `.ro`, `.row` | Mono figures with units; a row is dot or meter, title, mono sub-line and one action, 44 px high. |
| Floating card | dialogs, `.orb-panel`, the command bar, a deck sheet | The card that stays: a confirmation, a short form, one setting, a sheet. Floating, so the strongest shadow (a deck sheet is solid paper: it holds content, so no glass). |
| Halt, orb | `strip.js`, `cockpit.js` | See "The floating dock" and "Printer screen" above. |

- **Glass by tier** (the `liquid-glass` skill): the sidebar is tier 4 (anchored: soft, wide shadow, edge lensing), the open sidebar overlay, the orb panel and the
  floating dock's pills are tier 3, segmented controls tier 1. The working surface is paper because it is content; never put glass on glass.
- **Tokens:** `shell.css` redefines the existing names (`--bg`, `--text`, `--text-dim`, `--text-faint`, `--hair`, `--paper`, `--paper-solid`, `--raised`,
  `--edge`) in OKLCH and adds `--well` (sunk: inputs, segmented tracks), `--surface`, `--surface-2`, `--hair-strong`, `--accent-soft`, `--halt`. Dark is
  built first: lighter surfaces show elevation, accent and states are desaturated, the room is deep blue. Never use a raw colour in a screen.
- **Words:** no explainer line without a reason. A static `.card-sub` or `.field-hint` has no `id` and is hidden for "I know my way around"
  (`html[data-experience]`, `DVTheme.experience()`) and, after a few visits, for "New to 3D printing" (`html.familiar`). A line with an `id`, a
  `role="status"` or `aria-live`, or `.keep` is live or essential and stays. Names truncate with an ellipsis and keep the full name in `aria-label`.
- **A new screen** needs: a `DEST` row and place in `rail.js`, parts in `SECTIONS`, a Workbench and Control room check (solid panel, one hairline),
  a dark check, a 390 px check, and its actions in the command bar. `node tools/pagebar-walk.js --shots <folder>` takes the pictures.

## Looks and theme

- `theme-boot.js` sets `data-theme` (light|dark), `data-theme-pref` (light|dark|system, default
  light), `data-ui` (glass by default | workbench | control) and `data-density`
  (comfortable | compact) before paint, and fires `dv-theme`, `dv-ui`, `dv-density`. It also sets `data-states`
  (standard | safe: blue, orange and vermilion status tokens and a shape per state, all in `looks.css`) and `data-room`
  (blue | graphite | sand, Glass only: the room tokens, never the text tokens), firing `dv-states` and `dv-room`.
  Scripts read a state colour with `stateColour('--ok', fallback)` (app-shell.js), never a fixed hex. The accent
  `spool` follows the active head's filament (`accentFromSpool` keeps text at 4.5:1 or falls back to Sky Blue);
  `tests/test_world_looks.py` checks all three.
- `dark.css` tokens sit on `html[data-theme="dark"]:not(#dv)`. A new card, chip or pop-up with a
  white background needs a dark rule. Never invert pictures, swatches or the print; drawings stay
  white paper.
- `looks.css` (last): Workbench and Control room share rules under
  `:root:is([data-ui="workbench"], [data-ui="control"]):not(#ui)`. Never put an id inside `:is()`
  (`tests/test_looks.py`). The emergency stop stays #c8102e in every look. A new Glass component
  needs a Workbench check: solid panel, one hairline, `--wb-r` radii.
- Measure contrast with colours converted by the browser (a 1x1 canvas), not by parsing `rgb()`.
- Glass: a `backdrop-filter` blur of about 1.5 px or more erases the 5 px layer lines; the clear bars
  use `#lg-lens-clear` with a 0.4 px blur. Content cards drop their blur while the background moves.
- `backdrop.js`: Dots by default plus Constellation, Flow, Layer lines, Still; every dot is one
  colour (the set's own or Settings → Appearance → Dot colour). It draws only while something moves;
  reduced motion turns it Still. New surprises go in its SURPRISES section. Any look but Glass is
  Still.

## Games (`games.js` and its six parts)

Every game timer goes through `frameEvery()` (rAF-driven fixed steps). `fitGameCanvas()` sizes the
canvas. `tests/test_frontend_refresh.py` reads the arcade as text: keep it independent of spacing. `loadGames()`
loads the parts one after another and, after a failure, only the parts still missing (a part run twice would
declare its names twice). The two start-up timers that settle the active game functions sit at the end of
`games-world.js`.

## Online demo

Where no server answers `/api/health`, `app.js` `startTour()` answers `/api/` from
`demo/recording.json`; POSTs are simulated in `tourSim` and `tourControl`. A new or changed GET
route needs `python3 tools/online-demo/record.py` (about 3 minutes) and a commit of `frontend/demo/`
(`tests/test_online_demo.py`). A feature that can't work in a recording says so in words.
The demo simulates single-printer commands (`tourControl`, including Feed, chamber light, fans and sensor
toggles, remembered in `sim.tuning` and shown in the twin) and the fleet bar (`tourBroadcast`, with the
real answer's words); a cancel parks the head. A command in `HANDS_ON` also needs its name in the route
pattern in `tourPost`, or the demo refuses it. Halt (`estop`) puts the simulated printer into `sim.mode = 'error'` (heaters off) until Restart firmware, which the demo
refuses unless the printer reports an error, as the server does. `/api/print/preview?file=` is recorded per sample file, and
`tourGet` asks for the file on the plate, so a print started in the demo is drawn from its own layers.

## Security card and the page policy (1 December 2026)

- Settings, **Security** (`security.js`, `security.css`, `#security-card`, group `security` in `SECTIONS.modules`): the three choices as radios (`POST /api/pairing/mode`), the readouts, where it can
  be reached, the paired devices (the list itself is the Phone & away card's `loadDevices`, which now shows browser, address and last seen), what other devices did lately, a restart notice
  (`POST /api/app/restart`), Unpair all and Clear, and "What protects it, and what does not" with the headers as the server sends them. It reads `GET /api/security`; the online demo
  has no such route (`NOT_RECORDED`) and the card says so. A page open when the owner chooses "only this computer" shows `#only-here` (`showOnlyHere`, app-demo.js).
- **No inline handlers, no inline scripts, no `eval`** (`tests/test_security.py` reads every script and page). A picture that may fail or must be measured uses `data-hide-on-error` or
  `data-tiny-check` (two capture-phase listeners at the top of `app.js`). A plugin pane is `iframe.src` of `/api/plugins/pane-frame`, sandboxed `allow-scripts` only.
- **`strip.js` recentres a focused control under the floating dock only for the keyboard** (`:focus-visible`) and never for a scroll area. It used to centre the focused pane on every press
  on plain text, so a radio or checkbox row in a scrolled Settings group moved under the pointer and the click was lost (38 px at every window size). `tools/security-check.js` presses a
  row with the real mouse and fails when the screen moves.
- **When a print stops (22 December 2026).** `black-box.js` (`#pp-box`, Cockpit sheet `box`), `finish-print.js` (`#finish-dialog`; any `[data-finish-file]` button opens it), `sounds.js` (two cards
  in Settings, Alerts; settings belong to the device in `localStorage`), `ai-apps.js` (Settings, Advanced), all styled in `print-care.css`, between `printer.css` and `guide.css`.
  One stop reaches the page as up to three events: `Sounds.onEvent` says only the most urgent. Text that must always show is not a `.field-hint` (the short-text setting hides those).
  Check with `node tools/print-care-check.js`.

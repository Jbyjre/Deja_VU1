---
paths:
  - "README.md"
  - "CHANGELOG.md"
  - "CREDITS.md"
  - "CONTRIBUTING.md"
  - "SECURITY.md"
  - "docs/**"
  - "tools/readme-images/**"
  - "frontend/welcome.html"
---

# Public text and pictures

Judges and forum readers ask three things of a Snapmaker Innovation Fund entry: what did the author
write, is it tested and reproducible, and who gets credit. Write so the answers are easy to find.
Load the stop-slop skill before writing.

## Words

- Say who does what, state the fact, stop. No em dashes, no "not X, it's Y" turns, no stock praise
  (seamless, robust, powerful), no adverbs for emphasis, no lists of three by habit.
- Write for U1 owners: what they can do. PR titles, merge messages, commits and the CHANGELOG
  follow the same rule (PR titles become release notes).
- No personal information: no names, school, location, emails, chat history or "the owner said".
- Never remove or soften the AI-assistance disclosure (README, `CREDITS.md`, commit trailers).
- Never name a studied project as the source of a feature. `CREDITS.md` lists what Deja Vu1 talks
  to, ships and builds on, with each licence.
- Keep the README short: what it is, how to try it, how to install, what was tested, where the
  docs are. History goes in the CHANGELOG; evidence in `docs/testing.md`.

- Lead with the big features, by size: the colour checker, the AI (print watch, part design, changes to the app), the printer's new
  screen and its video, the slicer. Confirm Print, the black box and Print only the rest are supporting details, never a headline.
- The film sits near the top of the README, the product page and the demo's first card: `film.md` lists every place a new cut goes.

## Claims

- Deja Vu1 runs on a real Snapmaker U1 with stock firmware, and every part that works with the printer has been run on it
  (WLED light strips excepted). Never write that such a part has not been run on a real U1. `docs/testing.md` is the dated
  record of what ran where, and `docs/evidence/README.md` holds photos from the printer; change every copy of a fact
  together.
- Hardware that isn't built (the LED dock rings, spool scales) is "not built", never working.
- An engine build is "tested" only with a recorded run (`backend/engine_support.py`).
- Quote a test count and date only from a run you made, and update every copy: README,
  `tools/readme-images/boards.html` (re-render), `docs/slicer-workspace-validation.md`,
  `docs/testing.md`.
- The app and product page carry no "untested" notes. The app itself labels demo data as demo data. Marketing pictures show
  sample printers with no demo label inside the picture; the README and `docs/testing.md` still say what ran on a real U1 and
  what stood in for it, so a picture never has to.
- `img/brand-loop.png` is AI-generated conceptual artwork, not a print or accessory; captions say so.

## Pictures (`tools/readme-images/`)

- `README.md` there says how each picture was made. The explainer boards and the social card are
  HTML (`boards.html`, `card.html` + `card.css` + `card.js` + `card.json`) rendered by `render.js`
  (Playwright; `--card` for the card only). `sync.py` copies renders into `docs/img/`,
  `frontend/img/` and `tools/readme-images/img/`.
- Boards quote figures from the code (test count, sensor count, Confirm Print checks): update them
  when those change.
- `frontend/img/social-card.png` (1200 × 630) is named by absolute URL on the published worker in
  `index.html` and `welcome.html`.
- `check-marketing.js` checks the product page and the recorded demo.
- Full-page screenshots draw sticky and fixed elements in the wrong place; use viewport shots.
- The README, social and product-page pictures come from `tools/marketing-images/` (its `README.md` says how: real pages of the
  app and the printer screen's own drawing code on sample printers, composed into scenes, then linted for banned words, edge
  margins and overlapping text). `tools/readme-images/sync.py` no longer overwrites the product-page pictures. A scene says
  nothing about a real printer that `docs/testing.md` does not record.
- `docs/hardware-modules.md` Module 3 is the colour checker design. Keep the README's hardware line,
  `color_check.py`'s docstring, `docs/architecture.md` and the explain.js note in step with it.

## The AI docs (`docs/ai/`, `llms.txt`, `llms-full.txt`, `AGENTS.md`)

- Written for assistants, not for readers: long, dense, one topic per file. They follow the same word rules as every public text
  and carry the same evidence labels as `docs/testing.md` (Real U1, Stand-in, Not built). Never claim more than `docs/testing.md`.
- `docs/ai/generated/*`, `llms-full.txt` and `frontend/llms.txt` are produced by `python3 tools/build_ai_docs.py` from the code and
  the guides it lists. They hold no version number or date, so a release never makes them stale. Run it after a route, module,
  script, test file name, `DEJAVU_*` setting, module switch, language or listed guide changes. `python3 tools/build_ai_docs.py --check`
  is part of `tools/preflight.py`. Resolve a merge conflict in a generated file by running the script again.
- The paste blocks in `docs/ai/install.md` and `run-and-update.md` must equal the ones in `docs/getting-started.md` (the script checks). The README holds the install block only.
- `llms-full.txt` never holds `CLAUDE.md` or `.claude/rules/`, which tell the maintainer's sessions to merge their own work.
  `AGENTS.md` tells outside agents to open a pull request and leave the merge to the maintainer.
- No demo address in any of them: link to the README's "Try it first" (`tools/demo-address.py` allows one host).

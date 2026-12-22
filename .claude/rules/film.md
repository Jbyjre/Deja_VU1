---
paths:
  - "frontend/media/**"
  - "frontend/film.js"
  - "frontend/welcome.html"
  - "frontend/app-demo.js"
  - "README.md"
  - "docs/img/film.jpg"
  - "tools/film_check.py"
---

# The film: every place a new cut has to reach

The film is one of the most important things a visitor sees, so it sits at the top of the README, the product page and the
online demo's first card. **A session that changes the film is not done until every row below shows the new cut.**

The film is made in the private repository (`promo/film/`). There, `bash web.sh` writes rows 1 to 4 here in one go.

| # | Place | File | How it is updated |
|---|---|---|---|
| 1 | The film itself, for the web | `frontend/media/film/` (pieces, list, captions, `film.json`) | `web.sh` |
| 2 | The still on the product page and in the demo | `frontend/img/film-poster.jpg` | `web.sh`, a title frame of the film |
| 3 | The README's picture with the play button | `docs/img/film.jpg` | `web.sh` |
| 4 | Captions | `frontend/media/film/captions.vtt` | `web.sh`, from the film's `.srt` |
| 5 | Product page, top: length and the four "Jump to" times | `frontend/welcome.html`, `#film` | by hand, when the length or a scene's start changes |
| 6 | Demo's first card: length | `frontend/app-demo.js`, `openDemoWelcome` | by hand, when the length changes |
| 7 | README, near the top: length in the picture's words | `README.md` | by hand, when the length changes |
| 8 | YouTube, and the forum entry's film link | outside the repository | the owner uploads; give them the file, title, description and music line |

Then:

1. `python3 tools/film_check.py` (part of `tools/preflight.py`) fails when a place still has the old cut.
2. Press play on `welcome.html`, press each "Jump to" button, and play it in `/?demo&welcome`, at 1366 and 390 px.
3. Merge with `[marketing video]` in the merge message when nothing but the film changed: that merge makes no release.

The web copy is a few seconds shorter than the film in the private repository on purpose; `web.sh` makes it so, and the times on the page are the web copy's.

Keep `id="film"`, `[data-film]`, `data-film-play` and `data-film-at`: `film.js` and links from outside use them. The film is not in the
download (`NOT_PACKAGED` in `backend/app_updates.py`). It stays in short pieces: the site's host sends whole files only, so one
long file could not be jumped through and an iPhone would refuse it. Only words that are in the film go in its captions.

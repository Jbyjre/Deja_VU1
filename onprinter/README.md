# onprinter

Deja Vu1 for the Snapmaker U1's own touchscreen. The guide for people is [docs/on-printer.md](../docs/on-printer.md).

- `dvscreen/`: the screen program, standard-library Python 3.7+ with no packages. `python3 -m dvscreen --sim out/`
  draws every page in every look into PNG files, without a printer.
- `scripts/`: what runs on the printer (`install.sh`, `start.sh`, `stop.sh`, `gui-launcher.sh`, `phone-page.sh`).
- `install-on-printer.py`: the phone-only install; runs on the printer from a downloaded release and unpacks only what
  the printer needs.
- `install-from-computer.py`: copies `onprinter/`, `backend/` and `frontend/` to `/userdata/dejavu1` over `ssh` and
  runs `install.sh`. The app's Install button (`backend/on_printer.py`, `open_installer`) opens it in a window of its
  own with the word `pause`, so the window waits for Enter before it closes.
- `dvscreen/watch.py`: the heartbeat the launcher watches and the corner hold that asks for Snapmaker's screen.
- `dvscreen/looks.py`: the eleven built-in looks in four levels, `mix()` and `clean()`, which checks a look file the
  same way here and in the app's look maker (`backend/screen_looks.py`). The guide for a person's own AI is
  `frontend/screen-look-ai-guide.md`; a test keeps its keys in step with `clean()`.
- `dvscreen/ui.py` and `ui_more.py`: the pages; `icons.py` (drawn, animated icons and the turning U1), `walls.py`,
  `sound.py` (tunes written as WAV, played only when a sound card and a player are there), `filemeta.py` (time,
  grams, colours and pictures from slicer files, one plate of a `.gcode.3mf`), `firmware.py`, `colourcheck.py`.

Tests: `python3 -m unittest tests.test_onprinter_screen tests.test_screen_looks tests.test_screen_extras`. Fonts: `tools/make-screen-fonts.py` bakes Inter (SIL Open
Font License, `dvscreen/fonts/LICENSE-Inter.txt`).

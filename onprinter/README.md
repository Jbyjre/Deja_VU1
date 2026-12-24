# onprinter

Deja Vu1 for the Snapmaker U1's own touchscreen. The guide for people is [docs/on-printer.md](../docs/on-printer.md).

- `dvscreen/`: the screen program, standard-library Python 3.7+ with no packages. `python3 -m dvscreen --sim out/`
  draws every page in every look into PNG files, without a printer.
- `scripts/`: what runs on the printer (`install.sh`, `start.sh`, `stop.sh`, `gui-launcher.sh`, `screen-keeper.sh`,
  `phone-page.sh`). `gui-launcher.sh` only holds the place of Snapmaker's screen program for the printer's supervisor;
  `screen-keeper.sh` runs Deja Vu1's screen, one copy at a time.
- `install-on-printer.py`: the phone-only install; runs on the printer from a downloaded release and unpacks only what
  the printer needs.
- `install-from-computer.py`: copies `onprinter/`, `backend/` and `frontend/` to `/userdata/dejavu1` over `ssh` and
  runs `install.sh`. The app's Printer screen place runs the same steps itself (`backend/screen_setup.py`), with the
  password typed on the page; its fallback (`backend/on_printer.py`, `open_installer`) opens this script in a window of
  its own with the word `pause`, so the window waits for Enter before it closes. `install.sh` prints a `  step <name>`
  line before its checks, the switch and the wait, which the app turns into its progress bar.
- `dvscreen/watch.py`: the heartbeat the keeper watches and the corner hold that asks for Snapmaker's screen.
- `dvscreen/ui_stock.py` and `ui_stock_pages.py`: the stock layout, which follows Snapmaker's own screen (status bar, Home,
  Control with Toolheads, Movement and More, Filament with Loading and Unloading, and the sheets they open). Enhanced,
  Light, Night and High contrast use it. Every look is flat: plain cards on a plain wall.
- `dvscreen/twin_pic.py` and `twin_frames.bin`: pictures of the app's 3D twin for the start-up. `tools/bake-screen-twin.js`
  photographs the twin in a browser, `tools/make-screen-twin.py` takes its gradient out and packs the file.
- `dvscreen/clip.py` and `reel.py`: a video played on the screen for filming (`tools/make-screen-clip.py` makes the file from a
  video; `python3 -m dvscreen --reel OUT` makes a reel of the screen's own pages).
- `dvscreen/live.py`, `gtrack.py` and `ui_live.py`: the live twin. `gtrack.py` reads the G-code file being printed in a
  background thread (outer walls, top and bottom skin, overhangs; thinned to 90,000 pieces; every piece keeps its byte
  offset) and matches the head's live position to the piece near the printer's file position. `live.py` draws the twin's
  geometry (`twin.py`) as filled, smooth-edged polygons: the Case, Open or Drawing style, four angles, the print laid down
  once into a sprite and shifted as the bed lowers, longer strokes while it turns. `ui_live.py` decides when it shows
  (no touch for the chosen minutes during a print), drag-to-turn and the Spin, View and Style buttons, and the Twin look's Home.
- `dvscreen/dotfield.py`: the dots that lean toward a finger (Dots look, any look with a `dots` wall). `ui_timer.py`: the Timer
  look and the rolling digits. `ui_inbox.py`: the screen watches its looks folder and offers a new or changed look file with
  Use it and Not now.
- `dvscreen/looks.py`: the ten built-in looks in four levels (five older ones kept so a printer set to them still opens), `mix()` and `clean()`, which checks a look file the
  same way here and in the app's look maker (`backend/screen_looks.py`). The guide for a person's own AI is
  `frontend/screen-look-ai-guide.md`; a test keeps its keys in step with `clean()`, and `backend/screen_looks.py` `read_pasted()` reads what an AI wrote back.
- `dvscreen/ui.py`, `ui_more.py`, `ui_style.py` (panels, tiles, the tab bar, page slides) and `ui_plus.py` (Make it
  yours, Speaker and alerts with the light flash, the queue, the note, the welcome): the pages; `glass.py` (frosted
  panels: the wall blurred once per look, then tiles with a bent edge, a lit rim and two shadows), `vec.py` (soft-edged
  shapes), `icons.py` (drawn, animated icons), `startup.py` and `twin.py` (the start-up's fallback: a 3D drawing of the U1 from
  the app twin's measurements and a progress bar that moves only on real steps), `ui_tools.py` (Filament,
  Temperatures, Calibrate and the Dashboard dials), `phrases.py` (the home lines), `spool.py` (drawn spools), `walls.py`,
  `sound.py` (tunes written as WAV, played only when a sound card and a player are there), `filemeta.py` (time,
  grams, colours and pictures from slicer files, one plate of a `.gcode.3mf`), `firmware.py`, `colourcheck.py`.

Tests: `python3 -m unittest tests.test_onprinter_screen tests.test_screen_looks tests.test_screen_extras tests.test_screen_glass_and_notes tests.test_screen_colours tests.test_screen_motion tests.test_screen_tools tests.test_screen_startup tests.test_screen_stock tests.test_screen_clip tests.test_screen_live tests.test_screen_smooth tests.test_screen_truth tests.test_screen_new_looks tests.test_screen_inbox tests.test_screen_looks_paste`. Fonts: `tools/make-screen-fonts.py` bakes Inter (SIL Open
Font License, `dvscreen/fonts/LICENSE-Inter.txt`).

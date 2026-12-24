# onprinter

Deja Vu1 for the Snapmaker U1's own touchscreen. If you want to put it on your printer, read
[docs/on-printer.md](../docs/on-printer.md). This page is about the code.

To draw every page in every look into PNG files without a printer:

```
cd onprinter && python3 -m dvscreen --sim out/
```

## The programs

- `dvscreen/` is the screen itself: Python 3.7 or newer, standard library only.
- `scripts/` is what runs on the printer. `gui-launcher.sh` takes the place of Snapmaker's screen program for the printer's
  supervisor, and `screen-keeper.sh` runs Deja Vu1's screen, one copy at a time. `install.sh` prints a `  step <name>` line
  before each part, and the app turns those into its progress bar.
- `install-from-computer.py` copies `onprinter/`, `backend/` and `frontend/` to `/userdata/dejavu1` over `ssh` and runs
  `install.sh`. The app's Printer screen page does the same steps itself (`backend/screen_setup.py`) and opens this script in a
  terminal window if that doesn't work.
- `install-on-printer.py` runs on the printer, for an install with only a phone. It unpacks what the printer needs from a
  downloaded release.

## Inside `dvscreen/`

| Files | What they do |
|---|---|
| `__main__.py`, `loop.py` | The options and the main loop |
| `ui.py`, `ui_more.py`, `ui_style.py`, `ui_plus.py`, `ui_tools.py` | The pages: panels and the tab bar, Make it yours, the queue, Filament, Temperatures, Calibrate |
| `ui_stock.py`, `ui_stock_pages.py` | The layout that follows Snapmaker's own screen. Enhanced, Light, Night and High contrast use it |
| `ui_timer.py`, `dotfield.py` | The Timer look with its rolling digits, and the dots that lean toward a finger |
| `looks.py` | The built-in looks. `mix()` makes a new one from parts of others, and `clean()` checks a look file here and in the app's look maker |
| `ui_inbox.py` | Offers a look that arrived from the app, with Use it and Not now |
| `live.py`, `gtrack.py`, `ui_live.py` | The live twin, below |
| `startup.py`, `twin.py`, `twin_pic.py`, `twin_frames.bin` | The start-up: pictures of the app's 3D twin, or a drawing of the U1 if they can't be used |
| `canvas.py`, `vec.py`, `glass.py`, `icons.py`, `spool.py`, `walls.py` | Drawing: the buffer and the fonts, soft shapes, frosted panels, icons, spools, wallpapers |
| `moon.py`, `filemeta.py`, `firmware.py`, `colourcheck.py`, `errors.py` | The printer's state, details from slicer files, the firmware, the colour checker, error codes |
| `sound.py`, `phrases.py` | Tunes, played only if the printer has a sound card and a player, and the lines on the home page |
| `watch.py`, `safety.py`, `ui_safe.py` | The heartbeat the keeper watches, the corner you hold to get Snapmaker's screen back, and what happens after a crash |
| `clip.py`, `reel.py` | A video played on the screen, for filming |

**The live twin.** `gtrack.py` reads the G-code file that's printing in a background thread: outer walls, top and bottom skin
and overhangs, thinned to 90,000 pieces, each with its place in the file. It matches the head's live position to the piece
nearest the printer's file position. `live.py` draws the printer as smooth polygons in one of three styles from four angles.
The print is drawn once into a picture that moves down with the bed, so a frame stays cheap. `ui_live.py` decides when it
shows, which is after the minutes you chose without a touch during a print.

## Tools

- `tools/bake-screen-twin.js` photographs the twin in a browser, and `tools/make-screen-twin.py` packs the pictures.
- `tools/make-screen-fonts.py` bakes Inter (SIL Open Font License, `dvscreen/fonts/LICENSE-Inter.txt`).
- `tools/make-screen-clip.py` turns a video into a file `clip.py` can play.

A look can also be written by somebody's own AI. Its guide is `frontend/screen-look-ai-guide.md`, and a test keeps the names in
it in step with `clean()`.

## Tests

The files are `tests/test_onprinter_screen.py` and `tests/test_screen_*.py`:

```
python3 -m unittest discover -s tests -t . -p "test_*screen*.py"
```

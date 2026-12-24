# Marketing pictures

Everything that makes the pictures in the README, on the product page and in link previews. None of it is needed to run
Deja Vu1. It needs Node with Playwright and a Chromium, Python 3 and Pillow.

The pictures are built in three steps, so a change in the app is one command away from a fresh set.

1. **Shots.** `node tools/marketing-images/shots.js` starts the app in a temporary folder with the sample printers, opens
   each screen in a real browser at 1440 by 900 (and 390 by 844 for the phone), in light and dark, and saves
   2x PNGs to `out/shots/`. Pass `--only name,name`, `--theme light` or `--force` to take some again.
   `app_for_pictures.py` starts the app with its three practice printers (Lenny, Big Bertha, Walter), and `lib.js` hides what a picture should not carry: camera panels, connection chips and the labels that
   mark the sample printers. The app's own code is not changed. `lenny.js` does the same for the online demo's control bar.
2. **Printer screen.** `python3 tools/marketing-images/printer_screens.py` draws the printer's 480 by 320 screen pages with the
   screen app's own code and saves them at 960 by 640 to `out/screens/`.
3. **Pictures.** `node tools/marketing-images/compose/render.js` draws them (`compose/photos.js`, `compose/kit.js`, `compose/base.css`) and saves `out/img/<name>.png` at 1600 by 900 and `@1.2x` at 1920 by 1080. Before it
   draws a picture it checks the words and the layout: no em dashes, curly quotes or stock praise, nothing that says demo or
   simulated, no text outside the canvas or on top of other text. A picture that fails is not written; add `--draft` to see it in
   `out/draft/`.

`python3 tools/marketing-images/export.py` then writes the files the repository serves: `frontend/img/*` (product page and
`social-card.png`, both also used by the README), `docs/img/marketing/*.jpg` (the guides and the forum entry) and
`docs/img/social-preview-1280x640.png` (upload it under Settings, Social preview). `export.py --library DIR` writes the whole set at 1920 by 1080 for posting. It also writes the product page's animation pictures: `frontend/img/own-*.webp` (the app before and after
"it can change the app for you", from step 1) and `frontend/img/reel/*.webp` (the printer screen pages the Custom UI card flips through, from step 2).

The bench chart has its own script. `node tools/marketing-images/bench-chart.js` draws it from `frontend/benchmark/data.js` for the README (light and
dark) and for link previews. `node tools/marketing-images/slicer-steps.js` takes the layer preview and the Confirm Print pictures from the
online demo, because the stand-in slicing engine in step 1 only makes cubes.

Two more make the product page's moving parts. `node tools/marketing-images/slicer-clip.js` records the short slicer clip in the Slicer card
(`frontend/media/slicer.webm` and `.mp4`; it needs ffmpeg). `node tools/marketing-images/stand-shade.js frontend` works out the shade in the
corners of the 3D phone stand again (`frontend/welcome-stand-shade.js`); run it after changing the stand's shape in `welcome-stand.js`.

The README cannot run anything, so `node tools/marketing-images/readme-loops.js` records the product page's four card animations as
looping pictures (`docs/img/readme/*.avif`) and takes the still of the finished stand (`part.jpg`). Run it after changing a card or the
stand; `--test` saves a few frames to look at first. It needs ffmpeg with the AV1 encoder.

The "By the numbers" picture is not part of this: `tools/readme-images/render.js` draws it from `boards.html` and
`tests/test_public_numbers.py` keeps its figures in step with the code.

Two folders hold what the pictures need. `src/part-chat.jpg` is a real conversation with a Claude plan that built a phone stand, on the
app connected to a U1 (19 December 2026), and `src/spools.jpg` is the shelf of spools the
benchmark measured. `mine/` holds the two "Your changes" files behind the orange "My heads" card.

## Rules for new pictures

- The big features lead: the colour checker, the AI, the custom UI and its video, the bundled slicer. `hero` holds the one line that the
  README, the product page and both link previews share, so change all of them together.
- Figures come from the code or the docs, with the file named in a comment next to the figure. Do not show anything the app
  has not done.
- Photos and video frames from the printer live in `docs/img/u1/` (see `docs/evidence/README.md`). A caption says only what the photo shows. Check a new frame for serial numbers, addresses and
  names before it goes in.
- The printer screen pictures are drawn by the screen app itself, and the pictures say so.
- One short line with the real thing beside it, on the same pale page as the product page. A photo or a window of the app is shown whole and
  never cut to fill a box. Nothing is drawn on top of a photo: no circles, arrows or handwriting.
- Fonts are the ones in `frontend/fonts/`. Colours: ink `#14171b`, blue `#0b56c4`.
- Words follow the README: plain, specific, no lists of three by habit, and every claim something the app does.

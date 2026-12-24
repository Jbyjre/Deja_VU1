"""
Draws the README pictures of the printer's own screen from the screen's code, so they always match the printer:
docs/img/onprinter-looks.jpg, onprinter-features.jpg and the two moving pictures.

    python3 tools/readme-images/onprinter.py

Needs Pillow (only for packing the pictures into a JPEG and GIFs; the screen itself draws with no packages).
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from PIL import Image   # noqa: E402

from dvscreen import canvas, sim   # noqa: E402

OUT = os.path.join(ROOT, "docs", "img")
TMP = tempfile.mkdtemp(prefix="dvscreen-pics-")
SCENES = {s[0]: s for s in sim.scenes()}


def picture(cv):
    path = os.path.join(TMP, "frame.png")
    cv.to_png(path)
    return Image.open(path).convert("RGB")


def shot(look, name):
    _name, state, first, second = SCENES[name]
    app = sim.make(state, look)
    for step in (first, second):
        if step:
            sim._step(app, step)
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return picture(cv)


def grid(cells, out):
    im = Image.new("RGB", (1488, 676), (12, 14, 18))
    for i, (look, name) in enumerate(cells):
        im.paste(shot(look, name), (12 + (i % 3) * 492, 12 + (i // 3) * 332))
    im.save(os.path.join(OUT, out), quality=88, optimize=True)


def moving(look, scene, count, secs, out, ms):
    frames = [picture(cv).quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE)
              for cv in sim.frames(look, scene, count, secs)]
    frames[0].save(os.path.join(OUT, out),
                   save_all=True,
                   append_images=frames[1:],
                   duration=ms,
                   loop=0,
                   optimize=True)


def main():
    grid([(look, "home-printing")
          for look in ("enhanced", "daylight", "night", "dashboard", "halo", "big")],
         "onprinter-looks.jpg")
    grid([("enhanced", "start-up"), ("enhanced", "filament"), ("enhanced", "temperatures"),
          ("enhanced", "calibrating"), ("enhanced", "error-message"), ("enhanced", "up-next")],
         "onprinter-features.jpg")
    moving("enhanced", "home-printing", 15, 3.0, "onprinter-moving-icons.gif", 200)
    moving("enhanced", "start-up", 40, 4.0, "onprinter-start-up.gif", 100)
    print("Drew the printer screen pictures in docs/img")


if __name__ == "__main__":
    main()

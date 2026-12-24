"""Draws single pictures of the U1's own touchscreen (Deja Vu1's screen) for the marketing pictures.

    python3 tools/marketing-images/printer_screens.py [output-folder]

Each picture is the screen's real drawing code at its real size, 480 by 320, with made-up printer states, the same way
tools/readme-images/onprinter.py draws the README's pictures. Nothing here talks to a printer. Pillow is only used to
write the PNG files out at 2x with a smooth filter.
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from PIL import Image  # noqa: E402

from dvscreen import canvas, sim  # noqa: E402

OUT = (os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(__file__), "out", "screens"))
TMP = tempfile.mkdtemp(prefix="dvscreen-marketing-")
SCENES = {scene[0]: scene for scene in sim.scenes()}

# (look, scene) pairs the marketing pictures use. Add one here, then use "<look>-<scene>.png" in a composition.
WANTED = [("enhanced", "home-printing"), ("enhanced", "home-idle"), ("enhanced", "error-message"),
          ("enhanced", "filament"), ("enhanced", "temperatures"), ("enhanced", "calibrating"),
          ("enhanced", "up-next"), ("enhanced", "queue"), ("enhanced", "files"),
          ("enhanced", "controls"), ("enhanced", "help"), ("enhanced", "settings"),
          ("enhanced", "start-up"), ("enhanced", "live"), ("enhanced", "clock-face"),
          ("enhanced", "your-ai"), ("daylight", "home-printing"), ("night", "home-printing"),
          ("dashboard", "home-printing"), ("halo", "home-printing"), ("big", "home-printing"), ]


def draw(look, name):
    _name, state, first, second = SCENES[name]
    app = sim.make(state, look)
    for step in (first, second):
        if step:
            sim._step(app, step)
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    path = os.path.join(TMP, "frame.png")
    cv.to_png(path)
    return Image.open(path).convert("RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    for look, name in WANTED:
        try:
            picture = draw(look, name)
        except Exception as error:  # a scene a look does not have is skipped, and said so
            print("skipped", look, name, "-", error)
            continue
        picture.resize((960, 640), Image.LANCZOS).save(os.path.join(OUT, f"{look}-{name}.png"))
        print("wrote", f"{look}-{name}.png")


if __name__ == "__main__":
    main()

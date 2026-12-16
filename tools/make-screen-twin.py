"""
Pack pictures of the app's 3D twin into onprinter/dvscreen/twin_frames.bin, the file the printer's start-up screen plays.

Run tools/bake-screen-twin.js first (it photographs the twin swinging, one PNG per step), then:

    python3 tools/make-screen-twin.py <folder with twin-000.png ...> [--out onprinter/dvscreen/twin_frames.bin]

The screen program has no WebGL and no image library, so the file holds what it can copy fast: every picture shrunk
to the screen's size (the twin's own studio backdrop is the start-up wall, so the picture has no edge to match) and
compressed on its own with zlib, so one picture opens without the rest.

Layout (little-endian): b"DVT2", u16 width, u16 height, u16 pictures, pictures * u32 compressed sizes, then each
picture's zlib stream of width * height * 3 RGB bytes. Needs Pillow (a computer's tool: the printer never runs this).
"""

import argparse
import glob
import os
import struct
import sys
import zlib

from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "onprinter", "dvscreen", "twin_frames.bin")
W, H = 480, 320


def load(folder):
    files = sorted(glob.glob(os.path.join(folder, "twin-*.png")))
    if len(files) < 2:
        sys.exit("need at least two pictures named twin-000.png, twin-001.png ... in " + folder)
    return [Image.open(f).convert("RGB").resize((W, H), Image.LANCZOS) for f in files]


def pack(frames):
    blobs = [zlib.compress(im.tobytes(), 9) for im in frames]
    return b"DVT2" + struct.pack("<3H", W, H, len(frames)) + b"".join(struct.pack("<I", len(b)) for b in blobs) + \
        b"".join(blobs)


WALL = os.path.join(HERE, "..", "onprinter", "dvscreen", "twin_wall.bin")
DARK, LIGHT = (12, 14, 16), (44, 82, 62)     # the wall's two ends: the graphite of every look, and its light green, dimmed


def wall_picture(frame):
    """The glass look's wall: the twin seen out of focus, in the screen's own graphite and light green, dim enough that
    words on a frosted panel keep their contrast. Only luminance is kept, so no stray colour comes with it."""
    big = frame.resize((int(W * 1.45), int(H * 1.45)), Image.LANCZOS)
    left, top = int(W * 0.30), int(H * 0.06)
    crop = big.crop((left, top, left + W, top + H))
    grey = ImageOps.autocontrast(crop.convert("L").filter(ImageFilter.GaussianBlur(13)), cutoff=1)
    grey = grey.point(lambda v: int(255 * (v / 255.0) ** 1.45))
    return Image.merge("RGB", [grey.point(lambda v, a=a, b=b: int(a + (b - a) * v / 255.0)) for a, b in zip(DARK, LIGHT)])


def pack_wall(img):
    return b"DVW1" + struct.pack("<2H", W, H) + zlib.compress(img.tobytes(), 9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--preview", help="write a PNG of the first, middle and last picture")
    ap.add_argument("--wall", default=WALL, help="where to write the glass look's wall picture (twin_wall.bin)")
    a = ap.parse_args()
    frames = load(a.folder)
    data = pack(frames)
    with open(a.out, "wb") as fh:
        fh.write(data)
    print("%d pictures of %dx%d, %d KB" % (len(frames), W, H, len(data) // 1024))
    wall = wall_picture(frames[len(frames) // 2])
    with open(a.wall, "wb") as fh:
        fh.write(pack_wall(wall))
    print("wall picture written to %s" % a.wall)
    if a.preview:
        wall.save(a.preview.replace(".png", "-wall.png"))
    if a.preview:
        sheet = Image.new("RGB", (W * 3 + 16, H + 8), (40, 40, 40))
        for i, k in enumerate((0, len(frames) // 2, len(frames) - 1)):
            sheet.paste(frames[k], (4 + i * (W + 4), 4))
        sheet.save(a.preview)


if __name__ == "__main__":
    main()

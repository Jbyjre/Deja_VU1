"""
Pack pictures of the app's 3D twin into onprinter/dvscreen/twin_frames.bin, the file the printer's start-up screen plays.

Run tools/bake-screen-twin.js first (it photographs the twin swinging, one PNG per step), then:

    python3 tools/make-screen-twin.py <folder with twin-000.png ...> [--out onprinter/dvscreen/twin_frames.bin]

The screen program has no WebGL and no image library, so the file holds what it can copy fast: every picture shrunk
to the screen's size (the twin's studio gradient is taken out and the printer sits on the screen's flat wall colour) and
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

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "onprinter", "dvscreen", "twin_frames.bin")
W, H = 480, 320


sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))
from dvscreen import canvas, looks   # noqa: E402

FLAT = canvas.rgb(looks.BUILTIN["enhanced"]["wall_top"])      # the screen's own wall colour: flat, no gradient
EDGE_LOW, EDGE_HIGH = 3, 25          # how far a pixel must differ from the studio backdrop to count as printer


def flatten(im):
    """Take the twin's studio gradient away: the backdrop is a plain top-to-bottom ramp, so every pixel is compared with
    its own row's backdrop colour, and whatever matches it is replaced by the screen's flat wall colour."""
    w, h = im.size
    rows = Image.new("RGB", (w, h))
    px = im.load()
    rows.putdata([px[2, y] for y in range(h) for _x in range(w)])
    diff = ImageChops.difference(im, rows)
    r, g, b = diff.split()
    alpha = ImageChops.lighter(ImageChops.lighter(r, g), b).point(
        lambda v: max(0, min(255, (v - EDGE_LOW) * 255 // (EDGE_HIGH - EDGE_LOW))))
    return Image.composite(im, Image.new("RGB", (w, h), FLAT), alpha)


def load(folder):
    files = sorted(glob.glob(os.path.join(folder, "twin-*.png")))
    if len(files) < 2:
        sys.exit("need at least two pictures named twin-000.png, twin-001.png ... in " + folder)
    return [flatten(Image.open(f).convert("RGB")).resize((W, H), Image.LANCZOS) for f in files]


def pack(frames):
    blobs = [zlib.compress(im.tobytes(), 9) for im in frames]
    return b"DVT2" + struct.pack("<3H", W, H, len(frames)) + b"".join(struct.pack("<I", len(b)) for b in blobs) + \
        b"".join(blobs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--preview", help="write a PNG of the first, middle and last picture")
    a = ap.parse_args()
    frames = load(a.folder)
    data = pack(frames)
    with open(a.out, "wb") as fh:
        fh.write(data)
    print("%d pictures of %dx%d, %d KB" % (len(frames), W, H, len(data) // 1024))
    if a.preview:
        sheet = Image.new("RGB", (W * 3 + 16, H + 8), (40, 40, 40))
        for i, k in enumerate((0, len(frames) // 2, len(frames) - 1)):
            sheet.paste(frames[k], (4 + i * (W + 4), 4))
        sheet.save(a.preview)


if __name__ == "__main__":
    main()

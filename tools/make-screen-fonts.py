"""
Bake the printer screen's fonts (onprinter/dvscreen/fonts/*.dvf) from Inter (SIL Open Font Licence).

The screen runs on the printer's own Python with no packages, so it cannot read a font file. This tool, run on a
computer that has Pillow, draws each character once and stores its grey levels; the screen then only copies them.

    python3 tools/make-screen-fonts.py [path/to/inter/folder]

File layout (all little-endian): b"DVF1", u16 line height, u16 ascent, u16 glyph count, then per glyph:
u32 code point, i16 x offset, i16 y offset (from the top of the line), u16 advance, u16 width, u16 height, then
width*height bytes of coverage (0-255). The whole file after the header is zlib-compressed.
"""

import os
import struct
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "onprinter", "dvscreen", "fonts")
# name: (file, pixel size)
FONTS = {
    "small": ("Inter-Medium.otf", 13),
    "body": ("Inter-Medium.otf", 16),
    "title": ("Inter-SemiBold.otf", 20),
    "big": ("Inter-SemiBold.otf", 30),
    "huge": ("Inter-Bold.otf", 50),
}
CHARS = [c for c in range(32, 127)] + [c for c in range(160, 256)] + [
    0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC, 0x2190, 0x2192, 0x2191,
    0x2193, 0x2713, 0x2715, 0x00B0, 0x2212, 0x00D7, 0x25B6, 0x23F8, 0x25A0, 0x2039, 0x203A, 0x00B7
]


def bake(path, size):
    font = ImageFont.truetype(path, size)
    ascent, descent = font.getmetrics()
    line = ascent + descent
    out = []
    for cp in sorted(set(CHARS)):
        ch = chr(cp)
        try:
            if font.getmask(ch).size == (0, 0) and ch != " ":
                continue
        except Exception:
            continue
        left, top, right, bottom = font.getbbox(ch)
        adv = int(round(font.getlength(ch)))
        w, h = max(0, right - left), max(0, bottom - top)
        img = Image.new("L", (max(1, w), max(1, h)), 0)
        if w and h:
            ImageDraw.Draw(img).text((-left, -top), ch, font=font, fill=255)
        data = img.tobytes() if w and h else b""
        out.append(struct.pack("<IhhHHH", cp, left, top, adv, w, h) + data)
    body = zlib.compress(b"".join(out), 9)
    return b"DVF1" + struct.pack("<HHH", line, ascent, len(out)) + body


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/inter"
    os.makedirs(OUT, exist_ok=True)
    for name, (file, size) in FONTS.items():
        blob = bake(os.path.join(folder, file), size)
        with open(os.path.join(OUT, name + ".dvf"), "wb") as fh:
            fh.write(blob)
        print(name, size, len(blob), "bytes")


if __name__ == "__main__":
    main()

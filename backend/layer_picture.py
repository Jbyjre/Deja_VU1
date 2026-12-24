"""
A drawn camera picture of a file's first layer, for practice printers and the tests, and a small PNG writer to
show it. The camera sits above and in front of the bed. `fault` puts a mistake into the picture so the check
can be seen to catch it: "swap" loads two spools the wrong way round, "missing" leaves one head's plastic out,
"patchy" punches holes into one head's printing.
"""

import random
import struct
import zlib

import layer_check

# Where the bed's corners (0,0), (270,0), (270,270), (0,270) appear, as fractions of the picture.
BED_CORNERS = [(0, 0), (270, 0), (270, 270), (0, 270)]
PICTURE_CORNERS = [(0.13, 0.93), (0.87, 0.93), (0.73, 0.2), (0.27, 0.2)]
PLATE = (86, 80, 70)
ROOM = (36, 38, 42)
UNKNOWN = (200, 200, 200)
FAULTS = ("swap", "missing", "patchy")


def camera():
    return layer_check.homography(BED_CORNERS, PICTURE_CORNERS)


class Frame:
    """The same interface as a decoded camera picture (`width`, `height`, `pixel`)."""

    def __init__(self, width, height, data):
        self.width, self.height, self.data = width, height, data

    def pixel(self, x, y):
        k = (y * self.width + x) * 3
        return self.data[k], self.data[k + 1], self.data[k + 2]

    def png(self):
        return png(self.width, self.height, self.data)


def _invert(h):
    a, b, c, d, e, f, g, i, j = h
    cofactors = [e * j - f * i, -(b * j - c * i), b * f - c * e, -(d * j - f * g), a * j - c * g,
                 -(a * f - c * d), d * i - e * g, -(a * i - b * g), a * e - b * d]
    det = a * cofactors[0] + b * cofactors[3] + c * cofactors[6]
    return [value / det for value in cofactors]


def _faulty(fault, paint, colours, rng):
    tools = sorted(set(paint.values()))
    if fault == "swap" and len(tools) > 1:
        first, second = tools[0], tools[1]
        colours = dict(colours)
        colours[first], colours[second] = colours[second], colours[first]
    elif fault == "missing":
        gone = tools[-1]
        paint = {spot: tool for spot, tool in paint.items() if tool != gone}
    elif fault == "patchy":
        mine = sorted(spot for spot, tool in paint.items() if tool == tools[0])
        holes = set()
        while len(holes) < 0.45 * len(mine):
            cx, cy = rng.choice(mine)
            holes.update(
                (cx + a, cy + b) for a in range(-7, 8) for b in range(-7, 8) if a * a + b * b <= 49)
        paint = {
            spot: tool for spot, tool in paint.items() if not (tool == tools[0] and spot in holes)
        }
    return paint, colours


def draw(first, colours, fault=None, width=480, height=270, seed=7, light=(1.0, 1.0, 1.0)):
    """What the camera would see of `first` (`layer_check.read_first_layer`), in `colours` ({"T0": "#rrggbb"})."""
    rng = random.Random(seed)
    noise = [rng.choice((-4, -2, 0, 0, 2, 4)) for _ in range(4096)]
    paint = dict(first["paint"])
    tools = {t: layer_check.parse_hex(colours.get(f"T{t}")) or UNKNOWN for t in set(paint.values())}
    if fault in FAULTS:
        paint, tools = _faulty(fault, paint, tools, rng)
    inv = _invert(camera())
    data = bytearray(width * height * 3)
    k = 0
    for y in range(height):
        v = (y + 0.5) / height
        shade = 0.9 + 0.18 * (1 - v)
        gains = [shade * channel for channel in light]
        for x in range(width):
            u = (x + 0.5) / width
            w = inv[6] * u + inv[7] * v + inv[8]
            bx = (inv[0] * u + inv[1] * v + inv[2]) / w * layer_check.BED
            by = (inv[3] * u + inv[4] * v + inv[5]) / w * layer_check.BED
            grain = noise[(x * 7919 + y * 104729) & 4095]
            if -3 <= bx <= 273 and -12 <= by <= 281:
                tool = paint.get((int(bx), int(by))) if 0 <= bx < 270 and 0 <= by < 270 else None
                if tool is None:
                    colour = PLATE
                    grain += noise[(int(bx * 1.7) * 31 + int(by * 1.3)) & 4095]
                else:
                    colour = tools[tool]
                    grain //= 2
            else:
                colour = ROOM
                grain = 0
            for c in range(3):
                value = int(colour[c] * gains[c]) + grain
                data[k + c] = 0 if value < 0 else 255 if value > 255 else value & 0xFC
            k += 3
    return Frame(width, height, data)


def png(width, height, rgb):
    """An RGB picture as PNG bytes."""
    row = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(
            ">I",
            zlib.crc32(tag + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))

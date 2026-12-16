"""
The start-up picture: the app's own 3D twin of the U1, swinging slowly from side to side.

The printer's screen cannot run WebGL, so it plays pictures of the real twin that tools/bake-screen-twin.js
photographed in a browser (tools/make-screen-twin.py packs them into twin_frames.bin next to this file). Each picture
is the whole screen, so the twin's own studio backdrop is the start-up wall and nothing has to be matched. A picture
opens with zlib when it is first needed and is kept while the start-up shows; `forget()` drops them after.

Standard library only. When the file is missing or damaged `available()` is False and the start-up draws the
older Python model (twin.py) instead.
"""

import math
import os
import struct
import zlib

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "twin_frames.bin")
WALL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "twin_wall.bin")
PERIOD = 10.0            # seconds for one swing from the left end to the right end and back
PHASE = -0.9             # where in the swing the start-up begins: side-on, turning through the three-quarter view
KEEP = 6                 # pictures kept open at once (the swing moves one step at a time)
_INFO = {}
_KEPT = {}


def _read(path=None):
    """The file's header, or None when it is missing or not a twin file. Cached per path."""
    path = path or FILE
    if path in _INFO:
        return _INFO[path]
    info = None
    try:
        with open(path, "rb") as fh:
            head = fh.read(10)
            if head[:4] == b"DVT2" and len(head) == 10:
                w, h, n = struct.unpack("<3H", head[4:10])
                sizes = struct.unpack("<%dI" % n, fh.read(4 * n))
                if n >= 2 and w and h and len(sizes) == n:
                    info = {"path": path, "w": w, "h": h, "n": n, "sizes": sizes, "start": 10 + 4 * n}
    except (OSError, struct.error):
        info = None
    _INFO[path] = info
    return info


def available(path=None):
    return _read(path) is not None


def count(path=None):
    info = _read(path)
    return info["n"] if info else 0


def picture(i, path=None):
    """One picture as (w, h, rgb bytes), or None when it cannot be read."""
    info = _read(path)
    if not info:
        return None
    i = max(0, min(info["n"] - 1, int(i)))
    key = (info["path"], i)
    got = _KEPT.get(key)
    if got is None:
        try:
            with open(info["path"], "rb") as fh:
                fh.seek(info["start"] + sum(info["sizes"][:i]))
                raw = zlib.decompress(fh.read(info["sizes"][i]))
        except (OSError, zlib.error):
            return None
        if len(raw) != info["w"] * info["h"] * 3:
            return None
        if len(_KEPT) >= KEEP:
            _KEPT.pop(next(iter(_KEPT)))
        got = _KEPT[key] = (info["w"], info["h"], raw)
    return got


_WALL = {}


def wall(path=None):
    """The glass look's wall, the twin out of focus, as (w, h, rgb bytes), or None when the file is missing."""
    path = path or WALL_FILE
    if path not in _WALL:
        got = None
        try:
            with open(path, "rb") as fh:
                head = fh.read(8)
                if head[:4] == b"DVW1":
                    w, h = struct.unpack("<2H", head[4:8])
                    raw = zlib.decompress(fh.read())
                    if len(raw) == w * h * 3:
                        got = (w, h, raw)
        except (OSError, struct.error, zlib.error):
            got = None
        _WALL[path] = got
    return _WALL[path]


def forget():
    _KEPT.clear()


def position(t, moving=True, steps=None):
    """Which picture shows `t` seconds in: a smooth swing there and back, or the three-quarter view when still."""
    n = steps or count()
    if n < 2:
        return 0
    if not moving:
        return n // 2
    p = 0.5 + 0.5 * math.sin(2 * math.pi * t / PERIOD + PHASE)
    return int(round(p * (n - 1)))


def pixel(i, x, y, path=None):
    """One pixel of a picture, for the words' background."""
    pic = picture(i, path)
    if not pic:
        return (16, 20, 28)
    w, h, raw = pic
    x, y = max(0, min(w - 1, x)), max(0, min(h - 1, y))
    o = (y * w + x) * 3
    return (raw[o], raw[o + 1], raw[o + 2])


def draw(cv, t, moving=True, path=None):
    """Paint the picture for `t` seconds in over the whole canvas. Returns the picture's number, or None when there
    is none to draw (the caller then draws its own)."""
    i = position(t, moving)
    pic = picture(i, path)
    if not pic:
        return None
    w, h, _raw = pic
    ox, oy = (cv.w - w) // 2, (cv.h - h) // 2
    if ox > 0 or oy > 0:                           # a screen larger than the picture: the rest takes its edge colour
        cv.fill(0, 0, cv.w, cv.h, pixel(i, 0, h - 1, path))
    cv.blit(pic, ox, oy)
    return i


__all__ = ["available", "count", "picture", "position", "pixel", "draw", "forget", "wall"]

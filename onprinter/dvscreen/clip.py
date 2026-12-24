"""
Play a short video on the printer's screen, for filming it (a phone held up to the screen, the screen playing a clip).

The screen has no video decoder, so a clip is a file of pictures made on a computer (tools/make-screen-clip.py turns a
video into one, `python3 -m dvscreen --reel` makes one from the screen's own pages). The pictures are 480x320, cut to what
the screen can show (5, 6 and 5 bits of red, green and blue), and stored as the change from the picture before, packed with
zlib, with a whole picture every KEY pictures so playback can start anywhere. Standard library only.

File layout (little-endian): b"DVC1", u16 width, u16 height, u16 frames a second, u32 pictures, u32 byte size of each
picture's stream, then the streams. A picture's stream is zlib of width * height * 3 bytes: RGB for a whole picture, the
change from the one before (a byte-wise XOR) for the others.
"""

import os
import struct
import zlib

NAME = "screen-clip.dvc"
KEY = 15                     # a whole picture this often
_LOW = {0: bytes(v & 0xF8 for v in range(256)), 1: bytes(v & 0xFC for v in range(256))}


def quantise(rgb):
    """Cut RGB bytes to what a 565 screen shows, so the pictures compress and nothing the screen could show is lost."""
    out = bytearray(len(rgb))
    out[0::3] = rgb[0::3].translate(_LOW[0])
    out[1::3] = rgb[1::3].translate(_LOW[1])
    out[2::3] = rgb[2::3].translate(_LOW[0])
    return bytes(out)


def _xor(a, b):
    n = len(a)
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(n, "little")


class Packer:
    """Builds a clip one picture at a time, so a long clip never has to sit in memory whole."""

    def __init__(self, w, h, fps):
        self.w, self.h, self.fps = w, h, fps
        self.blobs, self._prev = [], None

    def add(self, rgb):
        cur = quantise(rgb)
        key = len(self.blobs) % KEY == 0 or self._prev is None
        self.blobs.append(zlib.compress(cur if key else _xor(cur, self._prev), 6))
        self._prev = cur

    def data(self):
        return b"DVC1" + struct.pack("<3HI", self.w, self.h, self.fps, len(self.blobs)) + \
            b"".join(struct.pack("<I", len(b)) for b in self.blobs) + b"".join(self.blobs)


def pack(frames, w, h, fps):
    """The file's bytes for a list of RGB pictures (each w * h * 3 bytes)."""
    packer = Packer(w, h, fps)
    for raw in frames:
        packer.add(raw)
    return packer.data()


class Clip:
    """An opened clip file. `frame(i)` gives picture i as (w, h, rgb bytes); asking in order is cheapest."""

    def __init__(self, path):
        self.path = path
        self.w = self.h = self.fps = self.count = 0
        self.ok = False
        self._offsets = []
        self._last = None            # (index, rgb) of the picture decoded last
        try:
            with open(path, "rb") as fh:
                head = fh.read(14)
                if head[:4] != b"DVC1" or len(head) < 14:
                    return
                self.w, self.h, self.fps, self.count = struct.unpack("<3HI", head[4:14])
                sizes = struct.unpack("<%dI" % self.count, fh.read(4 * self.count))
        except (OSError, struct.error):
            return
        if not (self.w and self.h and 1 <= self.fps <= 60 and self.count >= 1
                and len(sizes) == self.count):
            return
        start, self._offsets = 14 + 4 * self.count, []
        for n in sizes:
            self._offsets.append((start, n))
            start += n
        self.ok = True

    @property
    def seconds(self):
        return self.count / float(self.fps) if self.ok else 0.0

    def _read(self, i):
        start, n = self._offsets[i]
        with open(self.path, "rb") as fh:
            fh.seek(start)
            return zlib.decompress(fh.read(n))

    def frame(self, i):
        if not self.ok:
            return None
        i = max(0, min(self.count - 1, int(i)))
        try:
            if self._last and self._last[0] == i:
                return self.w, self.h, self._last[1]
            first = i - i % KEY
            if self._last and first <= self._last[0] < i:
                # carry on from the picture before
                first, cur = self._last[0] + 1, self._last[1]
            else:
                cur = None
            for k in range(first, i + 1):
                data = self._read(k)
                cur = data if k % KEY == 0 or cur is None else _xor(cur, data)
            self._last = (i, cur)
            return (self.w, self.h, cur) if len(cur) == self.w * self.h * 3 else None
        except (OSError, zlib.error, ValueError):
            return None


def index_at(clip, seconds):
    """The picture to show `seconds` after the start, or None when the clip has ended."""
    i = int(seconds * clip.fps)
    return i if 0 <= i < clip.count else None


def default_path(config_dir):
    return os.environ.get("DEJAVU_CLIP") or os.path.join(config_dir or ".", NAME)

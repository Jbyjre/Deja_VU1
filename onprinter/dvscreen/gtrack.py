"""
The toolpath of the print that is running, read from its G-code file, for the live twin.

Only what the twin draws is kept: the outer walls and the top and bottom surfaces (the part's outside), as short straight
pieces with where each one starts in the file, its height and the head that lays it. The file is read in a background
thread, a little at a time, so the screen and the printer's own work never wait on it; a file that is too large, or one
the screen cannot read, gives no track and the twin follows the head alone.

`nearest()` is how the print is kept in step with the printer. The printer says how far into the file it is (a byte
position that runs a little ahead of the head, because it plans moves in advance) and where the head is right now. The
piece of path nearest the head, among those around that position in the file, is where the print really is.
"""

import array
import bisect
import itertools
import os
import threading
import time

MAX_FILE = 120 * 1024 * 1024         # a bigger file is not read
MAX_PIECES = 90000                   # at most this many pieces are kept, thinned evenly
CLOSE = 1.0                  # squared millimetres: a piece this close to the head is taken at once
WINDOW = 96 * 1024                  # how far around the file position `nearest` looks, in bytes
KEEP_WORDS = ("outer", "external", "wall-outer", "top", "bottom", "overhang", "skin")


def _wanted(name):
    name = name.lower()
    return any(w in name for w in KEEP_WORDS)


class Track:
    def __init__(self, path):
        self.path = path
        self.size = 0
        self.read = 0                          # bytes read so far
        self.done = False
        self.failed = ""
        self.at = array.array("l")             # where each piece starts in the file
        self.xy = array.array("f")             # x0, y0, x1, y1 for each piece
        self.z = array.array("f")
        self.tool = array.array("b")
        self.top = 0.0                         # the tallest layer seen
        self.stop = threading.Event()
        self.lock = threading.Lock()
        # (the z array it was worked out from, layer heights, highest z so far)
        self._heights = None

    # -- reading ----------------------------------------------------------------------------------------------------
    def start(self):
        try:
            self.size = os.path.getsize(self.path)
        except OSError:
            self.failed = "The file is not on the printer."
            self.done = True
            return self
        if self.size > MAX_FILE:
            self.failed = "The file is too big to follow."
            self.done = True
            return self
        threading.Thread(target=self._work, daemon=True).start()
        return self

    def _work(self):
        # a breath every few thousand lines so the screen stays smooth while it reads
        self.load(pause=0.002)

    def load(self, pause=0.0):
        """Read the whole file now, in this thread, and mark the track done (or failed, with the reason in words)."""
        try:
            self.size = os.path.getsize(self.path)
            self.parse(self.path, self.stop, pause)
        except Exception as exc:         # noqa: BLE001 - an odd file is told in words, it never ends the thread unseen
            self.failed = "The file could not be read: %s" % exc
        finally:
            self.done = True
        return self

    def parse(self, path, stop=None, pause=0.0):
        """Read the whole file. Public so a test (or a caller that wants it done now) can run it in the foreground."""
        x = y = z = e = 0.0
        absolute_e, tool, kind, keep = True, 0, "", False
        offset, lines = 0, 0
        pieces = []
        with open(path, "rb") as fh:
            for raw in fh:
                start = offset
                offset += len(raw)
                lines += 1
                if raw[:1] == b";":
                    if raw.startswith(b";TYPE:"):
                        kind = raw[6:].strip().decode("latin-1")
                        keep = _wanted(kind)
                    continue
                if not raw or raw[0] not in (71, 77, 84):        # G, M, T
                    continue
                words = raw.split(b";", 1)[0].split()
                if not words:
                    continue
                cmd = words[0]
                if cmd in (b"G1", b"G0"):
                    nx, ny, nz, ne = x, y, z, e
                    for w in words[1:]:
                        c = w[:1]
                        try:
                            v = float(w[1:])
                        except ValueError:
                            continue
                        if c == b"X":
                            nx = v
                        elif c == b"Y":
                            ny = v
                        elif c == b"Z":
                            nz = v
                        elif c == b"E":
                            ne = v
                    extruded = ne != e and (ne > e if absolute_e else ne > 0)
                    if keep and extruded and (nx != x or ny != y):
                        pieces.append((start, x, y, nx, ny, nz, tool))
                    x, y, z = nx, ny, nz
                    e = ne if absolute_e else 0.0
                elif cmd == b"G92":
                    for w in words[1:]:
                        if w[:1] == b"E":
                            try:
                                e = float(w[1:])
                            except ValueError:
                                pass
                elif cmd == b"M82":
                    absolute_e = True
                elif cmd == b"M83":
                    absolute_e = False
                elif cmd[:1] == b"T" and cmd[1:].isdigit():
                    tool = int(cmd[1:]) % 4
                if lines % 4000 == 0:
                    self.read = offset
                    if stop is not None and stop.is_set():
                        return
                    if pause:
                        time.sleep(pause)
        self.read = offset
        self._keep(pieces)

    def _keep(self, pieces):
        # thin evenly: keep every n-th, never a whole region
        if len(pieces) > MAX_PIECES:
            n = -(-len(pieces) // MAX_PIECES)
            pieces = pieces[::n]
        at, xy, zs, tools = array.array("l"), array.array("f"), array.array("f"), array.array("b")
        for start, x0, y0, x1, y1, z, tool in pieces:
            at.append(start)
            xy.extend((x0, y0, x1, y1))
            zs.append(z)
            tools.append(tool)
        with self.lock:
            self.at, self.xy, self.z, self.tool = at, xy, zs, tools
            self.top = max(zs) if len(zs) else 0.0

    # -- asking -----------------------------------------------------------------------------------------------------
    def count(self):
        return len(self.at)

    def ready(self):
        return self.done and not self.failed and len(self.at) > 0

    def percent(self):
        return 100 if self.done else int(100 * self.read / max(1, self.size))

    def piece(self, i):
        j = i * 4
        return self.xy[j], self.xy[j + 1], self.xy[j + 2], self.xy[j + 3], self.z[i], self.tool[i]

    def nearest(self, position, head, hint=None):
        """The index of the piece at the head. `position` is how far into the file the printer says it is, `head` is
        (x, y, z). Looks only at pieces within WINDOW bytes of the position; returns None when there are none."""
        with self.lock:
            at = self.at
            if not len(at):
                return None
            lo = bisect.bisect_left(at, position - WINDOW)
            hi = bisect.bisect_right(at, position + WINDOW // 4)
            if hi <= lo:
                return min(len(at) - 1, max(0, lo - 1)) if lo else None
            hx, hy, hz = head
            best, best_d = None, 1e18
            # newest first: the file runs ahead of the machine
            for i in range(hi - 1, lo - 1, -1):
                j = i * 4
                d = (self.xy[j + 2] - hx)**2 + (self.xy[j + 3]
                                                - hy)**2 + 100.0 * (self.z[i] - hz)**2
                if d < best_d:
                    best, best_d = i, d
                    if d < CLOSE:
                        # within a millimetre of the head: that is the piece
                        break
            return best

    # -- layers (for looking back through the print) ------------------------------------------------------------------
    def _levels(self):
        """(the heights of the layers, lowest first, and the highest z reached by each piece so far). Worked out once per
        read of the file."""
        with self.lock:
            kept = self._heights
            if kept is not None and kept[0] is self.z:
                return kept[1], kept[2]
            zs = self.z
            levels = sorted({round(z, 2) for z in zs})
            reach = array.array("f", itertools.accumulate(zs, max))
            self._heights = (zs, levels, reach)
            return levels, reach

    def layers(self):
        """How many layers the file has: each distinct height, to a hundredth of a millimetre, counts once."""
        return len(self._levels()[0])

    def layer_end(self, layer):
        """The index of the last piece up to the top of layer `layer` (1 is the first layer, the numbers are kept inside
        the file's range), or None when nothing has been read. A piece that comes later in the file but sits lower is not
        counted: the part is shown as it stood when that layer was done."""
        levels, reach = self._levels()
        if not levels:
            return None
        z = levels[max(1, min(len(levels), int(layer))) - 1]
        return max(0, bisect.bisect_right(reach, z + 0.005) - 1)

    def height_of(self, layer):
        """How high the top of layer `layer` is, in millimetres, or None when nothing has been read."""
        levels = self._levels()[0]
        return levels[max(1, min(len(levels), int(layer))) - 1] if levels else None

    def upto_position(self, position):
        """The index of the last piece that starts before a byte position (the sure part of the print)."""
        with self.lock:
            return bisect.bisect_right(self.at, position) - 1

"""
A tiny drawing surface for the printer screen, in pure Python.

Pixels are kept in the display's own layout (4 bytes each, blue-green-red-unused on the U1's 32-bit panel), so a
finished frame is copied to the screen in one step. Every fill works a whole row at a time with slice assignment,
which keeps a full redraw cheap on the printer's small processor. Glass panels need no per-pixel blending: the
wallpapers are vertical gradients, so a see-through panel is one blended colour per row.
"""

import os
import struct
import math
import zlib

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def rgb(hexstr):
    """'#RRGGBB' -> (r, g, b). Anything else is grey, never an error on screen."""
    try:
        h = str(hexstr).lstrip("#")
        if len(h) == 8:
            h = h[:6]
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except (ValueError, IndexError):
        return (128, 128, 128)


def mix(a, b, t):
    """a blended toward b by t (0..1)."""
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


def luminance(c):
    return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255.0


class Font:
    """A baked font (tools/make-screen-fonts.py): grey levels per character, drawn by copying."""

    def __init__(self, path):
        with open(path, "rb") as fh:
            blob = fh.read()
        if blob[:4] != b"DVF1":
            raise ValueError("not a screen font: " + path)
        self.line, self.ascent, count = struct.unpack_from("<HHH", blob, 4)
        data = zlib.decompress(blob[10:])
        self.glyphs = {}
        pos = 0
        for _ in range(count):
            cp, ox, oy, adv, w, h = struct.unpack_from("<IhhHHH", data, pos)
            pos += 14
            self.glyphs[cp] = (ox, oy, adv, w, h, data[pos:pos + w * h])
            pos += w * h
        self.fallback = self.glyphs.get(ord("?"))
        self._cache = {}

    def glyph(self, ch):
        return self.glyphs.get(ord(ch)) or self.fallback

    def width(self, text):
        return sum(self.glyph(c)[2] for c in str(text))

    def rows(self, ch, fg, bg, order):
        """The character's pixel rows, already blended from bg to fg, in the display's byte order. Cached."""
        key = (ch, fg, bg)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        ox, oy, adv, w, h, cov = self.glyph(ch)
        lut = [bytes(_px(mix(bg, fg, i / 255.0), order)) for i in range(0, 256, 17)]
        rows = []
        for y in range(h):
            line = cov[y * w:(y + 1) * w]
            # Fully clear pixels are skipped (None) so a glyph never paints a box over what is behind it.
            rows.append([(lut[v // 17] if v > 8 else None) for v in line])
        hit = (ox, oy, adv, w, h, rows)
        if len(self._cache) > 6000:
            self._cache.clear()
        self._cache[key] = hit
        return hit

    def wrap(self, text, width):
        """Words into lines no wider than width. A word longer than the line is cut."""
        out = []
        for para in str(text).split("\n"):
            line = ""
            for word in para.split(" "):
                trial = (line + " " + word) if line else word
                if self.width(trial) <= width:
                    line = trial
                    continue
                if line:
                    out.append(line)
                while self.width(word) > width and len(word) > 1:
                    cut = len(word)
                    while cut > 1 and self.width(word[:cut]) > width:
                        cut -= 1
                    out.append(word[:cut])
                    word = word[cut:]
                line = word
            out.append(line)
        return out


_FONTS = {}


def font(name):
    if name not in _FONTS:
        _FONTS[name] = Font(os.path.join(FONT_DIR, name + ".dvf"))
    return _FONTS[name]


def _px(c, order):
    if order == "rgbx":
        return (c[0], c[1], c[2], 255)
    return (c[2], c[1], c[0], 255)


_CORNERS = {}
_RINGS = {}


def _split(v):
    """A position as a whole pixel and a fraction in quarters (0, 0.25, 0.5 or 0.75), so the tables below stay few."""
    whole = int(math.floor(v))
    q = round((v - whole) * 4) / 4.0
    if q >= 1.0:
        whole, q = whole + 1, 0.0
    return whole, q


def _cover(px, py, qx, qy, r):
    """How much of the pixel centred at (px, py) a box with its left edge at qx, top edge at qy and corner radius r covers
    (the box runs on to the right and down)."""
    cx, cy = qx + r, qy + r
    dx, dy = cx - px, cy - py
    if dx > 0 and dy > 0:
        sd = math.hypot(dx, dy) - r
    elif dx > 0:
        sd = qx - px
    elif dy > 0:
        sd = qy - py
    else:
        sd = -1.0
    v = 0.5 - sd
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)


def _corner_rows(r, qx, qy):
    """The top-left corner square (r + 1 pixels each way) as rows of (first fully covered column, [(column, share), ...]),
    worked out once per radius and fraction."""
    key = (r, round(qx * 4), round(qy * 4))
    got = _CORNERS.get(key)
    if got is None:
        size = r + 1
        got = []
        for j in range(size):
            partial, full = [], size
            for i in range(size):
                v = _cover(i + 0.5, j + 0.5, qx, qy, r)
                if v >= 0.999:
                    full = i
                    break
                if v > 0.0:
                    partial.append((i, v))
            got.append((full, partial))
        _CORNERS[key] = got
    return got


def _band(i, q, t):
    """How much of pixel i a band of thickness t that starts q pixels in covers."""
    return max(0.0, min(i + 1.0, q + t) - max(float(i), q))


def _ring_corner(r, t, qx, qy):
    """The ring's corner square: the outer shape's coverage minus the inner shape's, as rows of shares."""
    key = (r, t, round(qx * 4), round(qy * 4))
    got = _RINGS.get(key)
    if got is None:
        size = r + 1
        got = []
        for j in range(size):
            row = []
            for i in range(size):
                outer = _cover(i + 0.5, j + 0.5, qx, qy, r)
                inner = _cover(i + 0.5, j + 0.5, qx + t, qy + t, max(0, r - t)) if r > 0 else \
                    _cover(i + 0.5, j + 0.5, qx + t, qy + t, 0)
                row.append(max(0.0, outer - inner))
            got.append(row)
        _RINGS[key] = got
    return got


class Canvas:
    def __init__(self, width, height, order="bgrx"):
        self.w, self.h, self.order = width, height, order
        self.buf = bytearray(width * height * 4)
        self.clip = (0, 0, width, height)

    # -- colour helpers ---------------------------------------------------------------------------------------
    def px(self, c):
        return bytes(_px(c, self.order))

    def get(self, x, y):
        x = max(0, min(self.w - 1, int(x)))
        y = max(0, min(self.h - 1, int(y)))
        i = (y * self.w + x) * 4
        b = self.buf[i:i + 3]
        return (b[0], b[1], b[2]) if self.order == "rgbx" else (b[2], b[1], b[0])

    def set_clip(self, x=0, y=0, w=None, h=None):
        w = self.w if w is None else w
        h = self.h if h is None else h
        self.clip = (max(0, x), max(0, y), min(self.w, x + w), min(self.h, y + h))

    def _span(self, x0, x1, y):
        cx0, cy0, cx1, cy1 = self.clip
        if y < cy0 or y >= cy1:
            return None
        x0, x1 = max(x0, cx0), min(x1, cx1)
        return (x0, x1) if x1 > x0 else None

    # -- shapes -----------------------------------------------------------------------------------------------
    def hline(self, x0, x1, y, c):
        s = self._span(int(x0), int(x1), int(y))
        if s:
            i = (int(y) * self.w + s[0]) * 4
            self.buf[i:i + (s[1] - s[0]) * 4] = self.px(c) * (s[1] - s[0])

    def fill(self, x, y, w, h, c):
        for yy in range(int(y), int(y + h)):
            self.hline(x, x + w, yy, c)

    def gradient(self, x, y, w, h, top, bottom):
        h = max(1, int(h))
        for i in range(h):
            self.hline(x, x + w, y + i, mix(top, bottom, i / max(1, h - 1)))

    def _insets(self, r, h):
        out = []
        for i in range(h):
            if i < r:
                d = r - i - 0.5
            elif i >= h - r:
                d = i - (h - r) + 0.5
            else:
                out.append((0, 0.0))
                continue
            edge = r - (max(0.0, r * r - d * d)) ** 0.5
            out.append((int(edge), edge - int(edge)))
        return out

    # -- smooth rounded shapes: every edge pixel takes the exact share of it the shape covers ---------------------
    def _blend(self, x, y, col, v):
        """One pixel moved toward col by v (0 to 1), inside the clip."""
        cx0, cy0, cx1, cy1 = self.clip
        if x < cx0 or x >= cx1 or y < cy0 or y >= cy1 or v <= 0.0:
            return
        i = (y * self.w + x) * 4
        b = self.buf
        inv = 1.0 - v
        o = (2, 1, 0) if self.order == "bgrx" else (0, 1, 2)
        b[i] = int(b[i] * inv + col[o[0]] * v + 0.5)
        b[i + 1] = int(b[i + 1] * inv + col[o[1]] * v + 0.5)
        b[i + 2] = int(b[i + 2] * inv + col[o[2]] * v + 0.5)

    def blend_row(self, x0, x1, y, col, v):
        """Every pixel of a row moved toward col by v, whatever is under it (a fade over words)."""
        cx0, cy0, cx1, cy1 = self.clip
        x0, x1, y = max(int(x0), cx0), min(int(x1), cx1), int(y)
        if y < cy0 or y >= cy1 or x1 <= x0 or v <= 0.0:
            return
        b = self.buf
        inv = 1.0 - v
        o = (2, 1, 0) if self.order == "bgrx" else (0, 1, 2)
        add = [col[o[k]] * v + 0.5 for k in range(3)]
        start = (y * self.w + x0) * 4
        for k in range(3):
            row = b[start + k:(y * self.w + x1) * 4:4]
            b[start + k:(y * self.w + x1) * 4:4] = bytes(int(p * inv + add[k]) for p in row)

    def _blend_span(self, x0, x1, y, col, v):
        """A row of pixels moved toward col by v. One mixed colour when what is under it is one colour (a plain wall or
        card), pixel by pixel when it is not."""
        a, m, b = self.get(x0, y), self.get((x0 + x1) // 2, y), self.get(x1 - 1, y)
        if a == m == b:
            self.hline(x0, x1, y, mix(a, col, v))
        else:
            for px in range(x0, x1):
                self._blend(px, y, col, v)

    def rrect(self, x, y, w, h, r, c, alpha=1.0, rim=None, border=None):
        """
        A rounded box with smooth edges. x and y may be fractions of a pixel (a card gliding in lands between pixels,
        so it moves smoothly); w and h are whole pixels. alpha < 1 blends it over what is already drawn, one colour per
        row. border draws a smooth one-pixel outline in that colour; rim lights the top edge.
        """
        w, h = int(round(w)), int(round(h))
        if w < 1 or h < 1:
            return
        r = max(0, min(int(r), (w - 1) // 2, (h - 1) // 2))
        x0, qx = _split(x)
        y0, qy = _split(y)
        rows = h + 1
        R = r + 1
        tl, tr = _corner_rows(r, qx, qy), _corner_rows(r, 1.0 - qx, qy)
        bl, br = _corner_rows(r, qx, 1.0 - qy), _corner_rows(r, 1.0 - qx, 1.0 - qy)
        # the share of the first and last column the box covers
        left, right = 1.0 - qx, qx
        top, bottom = 1.0 - qy, qy
        for j in range(rows):
            yy = y0 + j
            if yy < self.clip[1] or yy >= self.clip[3]:
                continue
            # between the corners the row is covered fully, except the first and last, which take their fractional share
            vm = top if j == 0 else (bottom if j == rows - 1 else 1.0)
            if j < R:
                lrow, rrow = tl[j], tr[j]
            elif j > rows - 1 - R:
                lrow, rrow = bl[rows - 1 - j], br[rows - 1 - j]
            else:
                lrow = rrow = None
            if lrow is None:
                lo, hi = x0 + 1, x0 + w
                partial = ((x0, left), (x0 + w, right))
            else:
                lo, hi = x0 + lrow[0], x0 + w + 1 - rrow[0]
                partial = [(x0 + i, v) for i, v in lrow[1]] + [(x0 + w - i, v) for i, v in rrow[1]]
            col = c
            if alpha < 1.0:
                col = mix(self.get(x0 + w // 2, yy), c, alpha)
            # an outlined card: no fill at all, so what is behind it stays (the dot field)
            if alpha < 0.12:
                continue
            if hi > lo and vm > 0.0:
                if vm >= 0.999:
                    self.hline(lo, hi, yy, col)
                else:
                    self._blend_span(lo, hi, yy, col, vm)
            for px, v in partial:
                self._blend(px, yy, col, v)
        if border is not None:
            self.outline(x, y, w, h, r, border, 1)
        if rim is not None and h > 2:
            xi, yi = int(round(x)), int(round(y))
            inset = max(0, r - 1)
            self.hline(xi + inset + 1, xi + w - inset - 1, yi, rim)

    def outline(self, x, y, w, h, r, c, thick=2):
        """A rounded outline `thick` pixels wide with nothing filled inside, for a chosen item's ring. Smooth edges."""
        w, h = int(round(w)), int(round(h))
        t = max(1, int(thick))
        if w < 2 * t + 1 or h < 2 * t + 1:
            return
        r = max(0, min(int(r), (w - 1) // 2, (h - 1) // 2))
        # a band thicker than the corner: draw it as thin rings, one inside another
        if t > max(1, r):
            for k in range(t):
                self.outline(x + k, y + k, w - 2 * k, h - 2 * k, max(0, r - k), c, 1)
            return
        x0, qx = _split(x)
        y0, qy = _split(y)
        rows, R = h + 1, r + 1
        for j in range(rows):
            yy = y0 + j
            if yy < self.clip[1] or yy >= self.clip[3]:
                continue
            top_zone, bottom_zone = j < R, j > rows - 1 - R
            if top_zone or bottom_zone:
                vt = _band(j, qy, t) if top_zone else 0.0
                vb = _band(rows - 1 - j, 1.0 - qy, t) if bottom_zone else 0.0
                v = max(vt, vb)
                if v > 0.0:
                    # between the corners: the straight top or bottom
                    for px in range(x0 + R, x0 + w + 1 - R):
                        self._blend(px, yy, c, v)
                jj, qyy = (j, qy) if top_zone else (rows - 1 - j, 1.0 - qy)
                for left in (True, False):
                    tab = _ring_corner(r, t, qx if left else 1.0 - qx, qyy)
                    for i, share in enumerate(tab[jj]):
                        if share > 0.0:
                            self._blend(x0 + i if left else x0 + w - i, yy, c, share)
            else:                                                       # the straight sides
                for i in range(t + 1):
                    for left in (True, False):
                        share = _band(i, qx if left else 1.0 - qx, t)
                        if share > 0.0:
                            self._blend(x0 + i if left else x0 + w - i, yy, c, share)

    def blit_canvas(self, src, x, y):
        """Copy a whole canvas of the same pixel order onto this one with its top-left at (x, y), cut to the clip."""
        cx0, cy0, cx1, cy1 = self.clip
        x, y = int(x), int(y)
        x0, x1 = max(cx0, x), min(cx1, x + src.w)
        if x1 <= x0:
            return
        for yy in range(max(cy0, y), min(cy1, y + src.h)):
            a = ((yy - y) * src.w + (x0 - x)) * 4
            o = (yy * self.w + x0) * 4
            self.buf[o:o + (x1 - x0) * 4] = src.buf[a:a + (x1 - x0) * 4]

    def blend_mask(self, m, x, y, c):
        """Paint colour c through a vec.Mask whose top-left sits at (x, y): solid runs copied, edges blended."""
        full, edges = m.runs()
        x, y = int(x), int(y)
        for yy, a, b in full:
            self.hline(x + a, x + b, y + yy, c)
        cx0, cy0, cx1, cy1 = self.clip
        for ex, ey, v in edges:
            px, py = x + ex, y + ey
            if cx0 <= px < cx1 and cy0 <= py < cy1:
                self.hline(px, px + 1, py, mix(self.get(px, py), c, v))

    def disc(self, cx, cy, r, c):
        """A filled circle with a soft edge."""
        from .vec import disc
        m = disc(r)
        self.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), c)

    def circle(self, cx, cy, r, c):
        self.disc(cx, cy, r, c)

    def line(self, x0, y0, x1, y1, c, thick=2):
        """A straight line `thick` pixels wide with round ends and smooth edges."""
        from .vec import Mask
        pad = thick + 2
        left, top = int(min(x0, x1) - pad), int(min(y0, y1) - pad)
        m = Mask(int(abs(x1 - x0)) + 2 * pad + 1, int(abs(y1 - y0)) + 2 * pad + 1)
        m.line(x0 - left, y0 - top, x1 - left, y1 - top, thick)
        self.blend_mask(m, left, top, c)

    def ring_outline(self, cx, cy, r, c, thick=2):
        """A circle drawn as a smooth outline."""
        from .vec import ring_mask
        m = ring_mask(r, thick)
        self.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), c)

    def bar(self, x, y, w, h, frac, track, fillc, r=None):
        r = h // 2 if r is None else r
        self.rrect(x, y, w, h, r, track)
        fw = int(w * max(0.0, min(1.0, frac)))
        if fw >= 2:
            self.rrect(x, y, max(fw, min(w, h)), h, r, fillc)

    # -- text -------------------------------------------------------------------------------------------------
    def text(self, x, y, s, fg, fontname="body", bg=None, maxw=None):
        """Draw s with its top-left at (x, y). bg is sampled from the canvas when not given. Returns the width."""
        f = font(fontname)
        s = str(s)
        if maxw is not None and f.width(s) > maxw:
            while s and f.width(s + "…") > maxw:
                s = s[:-1]
            s = s + "…"
        if bg is None:
            bg = self.get(x + 2, y + f.line // 2)
        pen = int(x)
        y = int(y)
        cx0, cy0, cx1, cy1 = self.clip
        for ch in s:
            ox, oy, adv, w, h, rows = f.rows(ch, fg, bg, self.order)
            gx = pen + ox
            for ry, row in enumerate(rows):
                yy = y + oy + ry
                if yy < cy0 or yy >= cy1:
                    continue
                base = (yy * self.w) * 4
                for rx, p in enumerate(row):
                    if p is None:
                        continue
                    xx = gx + rx
                    if cx0 <= xx < cx1:
                        i = base + xx * 4
                        self.buf[i:i + 4] = p
            pen += adv
        return pen - int(x)

    def text_center(self, cx, y, s, fg, fontname="body", bg=None, maxw=None):
        f = font(fontname)
        w = f.width(s)
        if maxw is not None:
            w = min(w, maxw)
        return self.text(int(cx - w / 2), y, s, fg, fontname, bg, maxw)

    def text_right(self, rx, y, s, fg, fontname="body", bg=None):
        return self.text(int(rx - font(fontname).width(s)), y, s, fg, fontname, bg)

    def paragraph(self, x, y, s, fg, width, fontname="body", gap=2, max_lines=None, cut=True):
        """Wrapped text; returns the y below the last line. Lines that would cross the clip's bottom become "…",
        unless cut is False: a scrolling area wants every line counted so it knows how far there is to scroll."""
        f = font(fontname)
        lines = f.wrap(s, width)
        # never a half-drawn line at a clip edge
        room = max(0, int((self.clip[3] - y + gap) // (f.line + gap)))
        if cut and room < len(lines) and (max_lines is None or room < max_lines):
            max_lines = room
            if not room:
                return y
        if max_lines is not None and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip() + "…"
        for line in lines:
            self.text(x, y, line, fg, fontname)
            y += f.line + gap
        return y

    def blit(self, img, x, y):
        """Copy an Image (w, h, rgb rows) onto the canvas, cut to the clip. One slice copy per row and channel."""
        w, h, data = img
        cx0, cy0, cx1, cy1 = self.clip
        x0, x1 = max(cx0, x), min(cx1, x + w)
        if x1 <= x0:
            return
        r, b = (0, 2) if self.order == "rgbx" else (2, 0)
        for yy in range(max(cy0, y), min(cy1, y + h)):
            src = data[((yy - y) * w + (x0 - x)) * 3:((yy - y) * w + (x1 - x)) * 3]
            o = (yy * self.w + x0) * 4
            end = o + (x1 - x0) * 4
            self.buf[o + r:end:4] = src[0::3]
            self.buf[o + 1:end:4] = src[1::3]
            self.buf[o + b:end:4] = src[2::3]
            self.buf[o + 3:end:4] = b"\xff" * (x1 - x0)

    # -- output -----------------------------------------------------------------------------------------------
    def to_png(self, path):
        """Write the frame as a PNG (simulator, tests and screenshots). Standard library only."""
        with open(path, "wb") as fh:
            fh.write(self.png_bytes())

    def png_bytes(self):
        """The frame as PNG bytes."""
        # Channels are moved with slices, a row at a time: fast enough to copy the screen every second or two on the
        # printer (Deja Vu1's live picture, remote.py) where a loop over every pixel would not be.
        w = self.w
        rgb = bytearray(w * 3)
        first, last = (0, 2) if self.order == "rgbx" else (2, 0)
        raw = bytearray()
        for yy in range(self.h):
            row = self.buf[yy * w * 4:(yy + 1) * w * 4]
            rgb[0::3] = row[first::4]
            rgb[1::3] = row[1::4]
            rgb[2::3] = row[last::4]
            raw.append(0)
            raw += rgb

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I",
                                                                     zlib.crc32(body) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",
                                           struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
        return png

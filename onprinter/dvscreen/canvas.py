"""
A tiny drawing surface for the printer screen, in pure Python.

Pixels are kept in the display's own layout (4 bytes each, blue-green-red-unused on the U1's 32-bit panel), so a
finished frame is copied to the screen in one step. Every fill works a whole row at a time with slice assignment,
which keeps a full redraw cheap on the printer's small processor. Glass panels need no per-pixel blending: the
wallpapers are vertical gradients, so a see-through panel is one blended colour per row.
"""

import os
import struct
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
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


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

    def rrect(self, x, y, w, h, r, c, alpha=1.0, rim=None, border=None):
        """
        A rounded box. alpha < 1 blends it over what is already drawn, one colour per row (see the module note).
        rim lights the top edge (glass); border draws a one-pixel outline in that colour.
        """
        x, y, w, h = int(x), int(y), int(w), int(h)
        r = max(0, min(int(r), w // 2, h // 2))
        insets = self._insets(r, h)
        for i, (inset, frac) in enumerate(insets):
            yy = y + i
            if alpha < 1.0:
                under = self.get(x + w // 2, yy)
                col = mix(under, c, alpha)
            else:
                col = c
            self.hline(x + inset, x + w - inset, yy, col)
            if frac > 0.05 and w - 2 * inset > 2:
                # Soften the curve: the edge pixel takes part of the colour.
                for ex in (x + inset, x + w - inset - 1):
                    if self._span(ex, ex + 1, yy):
                        self.hline(ex, ex + 1, yy, mix(col, self.get(ex - 1 if ex == x + inset else ex + 1, yy), frac))
        if border is not None:
            for i, (inset, _f) in enumerate(insets):
                yy = y + i
                if i in (0, h - 1):
                    self.hline(x + inset, x + w - inset, yy, border)
                else:
                    self.hline(x + inset, x + inset + 1, yy, border)
                    self.hline(x + w - inset - 1, x + w - inset, yy, border)
        if rim is not None and h > 2:
            inset = insets[0][0] if insets else 0
            self.hline(x + inset + 1, x + w - inset - 1, y, rim)
            if r > 2 and len(insets) > 1:
                self.hline(x + insets[1][0] + 1, x + w - insets[1][0] - 1, y + 1, mix(rim, self.get(x + w // 2, y + 2), 0.6))

    def outline(self, x, y, w, h, r, c, thick=2):
        """A rounded outline `thick` pixels wide with nothing filled inside, for a chosen item's ring."""
        for k in range(thick):
            xx, yy, ww, hh = int(x) + k, int(y) + k, int(w) - 2 * k, int(h) - 2 * k
            rr = max(0, min(int(r) - k, ww // 2, hh // 2))
            insets = self._insets(rr, hh)
            for i, (inset, _f) in enumerate(insets):
                if i in (0, hh - 1):
                    self.hline(xx + inset, xx + ww - inset, yy + i, c)
                else:
                    nxt = insets[i - 1][0] if i < hh // 2 else insets[min(hh - 1, i + 1)][0]
                    span = max(1, nxt - inset + 1) if nxt > inset else 1
                    self.hline(xx + inset, xx + inset + span, yy + i, c)
                    self.hline(xx + ww - inset - span, xx + ww - inset, yy + i, c)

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
        cx, cy, r = int(cx), int(cy), int(r)
        for dy in range(-r, r + 1):
            dx = int((max(0, r * r - dy * dy)) ** 0.5)
            self.hline(cx - dx, cx + dx + 1, cy + dy, c)

    def line(self, x0, y0, x1, y1, c, thick=2):
        """A straight line `thick` pixels wide, stamped as small squares along its length."""
        dx, dy = x1 - x0, y1 - y0
        steps = max(1, int(max(abs(dx), abs(dy))))
        half = thick / 2.0
        for i in range(steps + 1):
            t = i / steps
            x, y = x0 + dx * t - half, y0 + dy * t - half
            self.fill(int(round(x)), int(round(y)), max(1, int(thick)), max(1, int(thick)), c)

    def ring_outline(self, cx, cy, r, c, thick=2):
        """A circle drawn as an outline."""
        import math
        n = max(12, int(r * 4))
        for i in range(n):
            a = 2 * math.pi * i / n
            self.fill(int(round(cx + math.cos(a) * r - thick / 2)), int(round(cy + math.sin(a) * r - thick / 2)),
                      thick, thick, c)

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
        room = max(0, int((self.clip[3] - y + gap) // (f.line + gap)))   # never a half-drawn line at a clip edge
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
        raw = bytearray()
        for yy in range(self.h):
            raw.append(0)
            row = self.buf[yy * self.w * 4:(yy + 1) * self.w * 4]
            if self.order == "rgbx":
                for i in range(0, len(row), 4):
                    raw += row[i:i + 3]
            else:
                for i in range(0, len(row), 4):
                    raw += bytes((row[i + 2], row[i + 1], row[i]))

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
        return png

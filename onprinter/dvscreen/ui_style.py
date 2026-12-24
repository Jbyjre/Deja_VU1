"""
How the screen's surfaces are drawn: glass or solid panels that know what sits behind them, the navigation bar,
the tiles on the Controls page and the short slide between pages. Kept apart from ui.py, which holds the pages.

Design notes, in one place:
- Spacing comes from one scale (4, 8, 12, 16 pixels). Pages keep a 12 pixel margin and 8 pixels between parts.
- Shapes inside a panel share its curve: inner radius = outer radius minus the gap between them.
- The bar at the bottom shows a pill behind the icon of the page you are on, with the word under it, so the word
  is never covered. The pill glides to the new tab when you change page, and the page slides in from that side.
- Glass is for the parts you touch and the cards that float (bars, tiles, cards); words and lists sit on them.
"""

import os
import re

from . import glass, icons, looks, walls
from .canvas import font, luminance, mix


def _ratio(a, b):
    """Contrast between two colours, as the screen reading rules define it."""
    def lum(c):
        v = [x / 255.0 for x in c]
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

GAP = 8
MARGIN = 12
SLIDE_SECONDS = 0.24
SLIDE_PIXELS = 34
OPEN_SECONDS = 0.22     # a sheet rises and fades in over this long (a quick decelerating entrance)
OPEN_PIXELS = 18
FAST_FRAME = 1.0 / 30   # the gap between frames while a page slides or a sheet opens
TAB_KEYS = ("home", "files", "controls", "help", "settings")
_EXT = re.compile(r"\.(gcode|gco|g|bgcode|3mf|gcode\.3mf)$", re.I)


def nice_name(path):
    """A file's name as people say it: no folder and no .gcode or .3mf on the end."""
    base = os.path.basename(str(path or ""))
    return _EXT.sub("", base) or base


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


_MASKS = {}


def blend_frames(a, b, share):
    """
    Two frames of the same size mixed, `share` (0 to 1) of the way from a to b, in steps of a quarter. The bytes are
    worked as one big number, halving each byte at once, so a whole screen mixes in a few milliseconds of Python.
    """
    q = int(round(max(0.0, min(1.0, share)) * 4))
    if q <= 0:
        return bytes(a)
    if q >= 4:
        return bytes(b)
    n = len(a)
    mask = _MASKS.get(n)
    if mask is None:
        mask = _MASKS[n] = int.from_bytes(b"\xfe" * n, "little")
    x, y = int.from_bytes(a, "little"), int.from_bytes(b, "little")

    def avg(u, v):
        return (u & v) + (((u ^ v) & mask) >> 1)
    mid = avg(x, y)
    out = mid if q == 2 else avg(x, mid) if q == 1 else avg(mid, y)
    return out.to_bytes(n, "little")


class Style:
    # -- material ----------------------------------------------------------------------------------------------------
    def material(self):
        return "flat"          # every panel is a plain card: no shading, glow or frosted glass
        if self.settings.get("clear_panels"):
            return "flat"
        tw = getattr(self, "tweaks", lambda: {})()
        if tw.get("panels") in looks.MATERIALS:
            return tw["panels"]
        m = self.look.get("material")
        if m in looks.MATERIALS:
            return m
        return "glass" if float(self.look.get("panel_alpha", 1)) < 0.6 else "solid"

    def is_light(self):
        return luminance(self.c("text")) < 0.5

    def on_wall(self, cv, x, y, w, h):
        """True when nothing but the wall is drawn where this panel goes (so glass can show the wall through)."""
        key, buf = walls.current(cv, self.look)
        x, y, w, h = int(x), int(y), int(w), int(h)
        for px, py in ((x + w // 2, y + h // 2), (x + 3, y + 3), (x + w - 4, y + 3),
                       (x + 3, y + h - 4), (x + w - 4, y + h - 4)):
            if not (0 <= px < cv.w and 0 <= py < cv.h):
                return False
            o = (py * cv.w + px) * 4
            if cv.buf[o:o + 3] != buf[o:o + 3]:
                return False
        return True

    def frost_for(self, cv, key, buf, tint, strength):
        if self.material() == "solid" or strength >= 0.97:
            fkey = ("solid", cv.w, cv.h, cv.order, tint)
            got = glass._FROST.get(fkey)
            if got is None:
                got = glass._FROST[fkey] = cv.px(tint) * (cv.w * cv.h)
            return got
        return glass.frost(key, buf, cv.w, cv.h, cv.order, tint, strength)

    def surface(self, cv, x, y, w, h, r=None, tint=None, strength=None, rim=True):
        """Draw a raised surface. Returns True when it was drawn as glass or a card with a shadow, False when it
        fell back to a plain fill (it sits on another panel, or the look is flat)."""
        lk = self.look
        r = lk["radius"] if r is None else r
        mat = self.material()
        if mat == "flat" or w < 8 or h < 8 or not self.on_wall(cv, x, y, w, h):
            return False
        key, buf = walls.current(cv, lk)
        colour = tint or self.c("panel")
        if strength is None:
            strength = 1.0 if mat == "solid" else max(0.10, float(lk["panel_alpha"]))
        fr = self.frost_for(cv, key, buf, colour, strength)
        rim_c = self.c("rim") or self.c("border") if rim else None
        if mat == "solid" and not rim_c:
            rim_c = mix(colour, (255, 255, 255), 0.25)
        glass.tile(cv, key, buf, fr, x, y, w, h, r, self.is_light(), rim=rim_c,
                   shadow=1.0, lens=6.0 if mat == "glass" else 0.0)
        return True

    def dot(self, cv, x, y, r, col):
        """A colour dot that stays visible on any panel: a thin ring when the colour is close to the panel's."""
        panel = mix(self.c("wall_top"), self.c("panel"), float(self.look["panel_alpha"]))
        if abs(luminance(col) - luminance(panel)) < 0.15:
            cv.disc(x, y, r, self.c("muted"))
            cv.disc(x, y, r - 1.5, col)
        else:
            cv.disc(x, y, r, col)

    # -- page slide --------------------------------------------------------------------------------------------------
    def begin_slide(self, old, new):
        if not getattr(self, "transitions", True) or self.motion() != "on" or old == new:
            return
        a = TAB_KEYS.index(old) if old in TAB_KEYS else 0
        b = TAB_KEYS.index(new) if new in TAB_KEYS else 0
        self.slide = (self.anim_clock(), 1 if b > a else -1, a)
        self.slide_from = getattr(self, "last_frame", None)

    def sliding(self):
        sl = getattr(self, "slide", None)
        if not sl:
            return None
        t = (self.anim_clock() - sl[0]) / SLIDE_SECONDS
        if t >= 1.0 or t < 0:
            self.slide = None
            return None
        return ease_out(t), sl[1], sl[2]

    def apply_slide(self, cv, y0, y1):
        """
        Move the freshly drawn page sideways by what is left of the slide, showing the wall in the gap, and fade it in
        over the page it replaces, so a tab change reads as one smooth movement.
        """
        s = self.sliding()
        if not s:
            return
        e, direction, _old = s
        off = int(round(SLIDE_PIXELS * (1.0 - e))) * direction
        self._shift_rows(cv, y0, y1, off)
        # Fade through the wall: the old page fades out over the first third, then the new one fades in as it
        # slides, so two pages of words never show on top of each other.
        old = getattr(self, "slide_from", None)
        W = cv.w * 4
        a, b = max(0, int(y0)) * W, min(cv.h, int(y1)) * W
        _key, wall = walls.current(cv, self.look)
        if old is not None and len(old) == len(cv.buf) and e < 0.3:
            cv.buf[a:b] = blend_frames(old[a:b], wall[a:b], 0.5 + e * 1.6)
        elif e < 0.9:
            cv.buf[a:b] = blend_frames(wall[a:b], cv.buf[a:b], (e - 0.3) / 0.6)

    def _shift_rows(self, cv, y0, y1, off):
        if not off:
            return
        _key, wall = walls.current(cv, self.look)
        W = cv.w * 4
        k = abs(off) * 4
        for yy in range(max(0, int(y0)), min(cv.h, int(y1))):
            o = yy * W
            row = cv.buf[o:o + W]
            if off > 0:
                cv.buf[o:o + W] = row[k:] + wall[o + W - k:o + W]
            else:
                cv.buf[o:o + W] = wall[o:o + k] + row[:W - k]

    # -- sheet opening ---------------------------------------------------------------------------------------------
    def note_overlay(self, key):
        """Called before an overlay draws: a new one starts its entrance."""
        if key != getattr(self, "overlay_key", None):
            self.overlay_key = key
            ok = key and getattr(self, "transitions", True) and self.motion() == "on"
            self.overlay_at = self.anim_clock() if ok else None
        self.backdrop = None

    def opening(self):
        """How far the newest sheet is through its entrance, 0 to 1, or None once it has settled."""
        at = getattr(self, "overlay_at", None)
        if at is None:
            return None
        t = (self.anim_clock() - at) / OPEN_SECONDS
        if t >= 1.0 or t < 0:
            self.overlay_at = None
            return None
        return ease_out(t)

    def apply_opening(self, cv, under):
        """Raise the freshly drawn sheet from a little below and fade it in over the page under it."""
        e = self.opening()
        if e is None or under is None:
            return
        off = int(round(OPEN_PIXELS * (1.0 - e)))
        W = cv.w * 4
        back = getattr(self, "backdrop", None)
        if off:
            cv.buf[off * W:] = cv.buf[:len(cv.buf) - off * W]
            if back is not None:
                cv.buf[:off * W] = back[:off * W]
        if back is None or len(back) != len(cv.buf):
            cv.buf[:] = blend_frames(under, cv.buf, 0.25 + e * 0.75)
        elif e < 0.25:
            # the page dims to the sheet's backdrop first
            cv.buf[:] = blend_frames(under, back, 0.5 + e * 2)
        else:
            # then the sheet rises in over it
            cv.buf[:] = blend_frames(back, cv.buf, (e - 0.1) / 0.9)

    def transitioning(self):
        """True while a page slides or a sheet opens, when the screen draws frames quickly."""
        return bool(self.sliding() or self.opening())

    # -- bottom bar --------------------------------------------------------------------------------------------------
    def nav_bar(self, cv, h):
        from .ui import TABS
        y = self.h - h
        lk = self.look
        bx, bw = 6, self.w - 12
        br = min(lk["radius"] + 6, (h - 6) // 2)
        if not self.surface(cv, bx, y + 3, bw, h - 6, br):
            cv.rrect(bx,
                     y + 3,
                     bw,
                     h - 6,
                     br,
                     self.c("panel"),
                     alpha=min(1.0,
                               float(lk["panel_alpha"]) + 0.06),
                     rim=self.c("rim"),
                     border=self.c("border"))
        tw = bw / len(TABS)
        show_icons = self.icon_mode() != "off"
        lf = "body" if self.layout == "big" or lk.get("text_size") == "large" else "small"
        lh = font(lf).line
        # a short bar puts the icon beside the word, inside the pill
        side = show_icons and h < 44
        isz = 0 if not show_icons else (16 if side else max(14, min(22, h - lh - 16)))
        pill_h = (h - 14) if (side or not show_icons) else isz + 6
        on_key = self.page if not self.overlay else None
        on_i = next((i for i, (k, _l) in enumerate(TABS) if k == on_key), None)
        sl = self.sliding()

        def pill_width(label):
            if side or not show_icons:
                return min(tw - 8, (isz + 6 if side else 0) + font(lf).width(label) + 16)
            return min(tw - 10, max(isz + 28, 52))
        top = y + (h - (pill_h if (side or not show_icons) else pill_h + lh)) / 2
        if on_i is not None:
            # The pill is drawn first, so as it glides from the old tab to the new one it passes under the icons.
            pw = pill_width(TABS[on_i][1])
            px = bx + on_i * tw + (tw - pw) / 2
            if sl:
                e, _d, old = sl
                start = bx + old * tw + (tw - pw) / 2
                px = start + (px - start) * e
            cv.rrect(px, top, pw, pill_h, pill_h // 2, self.tinted(self.c("accent"))[0])
        for i, (key, label) in enumerate(TABS):
            x = bx + i * tw
            on = i == on_i
            pw = pill_width(label)
            fg = self.tinted(self.c("accent"))[1] if on else self.c("muted")
            word = (self.c("text") if on else self.c("muted")) if (show_icons and not side) else fg
            if side:
                lw = min(font(lf).width(label), pw - isz - 14)
                left = x + (tw - (isz + 6 + lw)) / 2
                icons.draw(cv, key, left + isz / 2, top + pill_h / 2, isz, fg,
                           self.phase(4.0) if on else 0.0)
                cv.text(left + isz + 6, top + (pill_h - lh) / 2, label, fg, lf, maxw=lw + 1)
            elif show_icons:
                icons.draw(cv, key, x + tw / 2, top + pill_h / 2, isz, fg,
                           self.phase(4.0) if on else 0.0)
                cv.text_center(x + tw / 2, top + pill_h + 1, label, word, lf, maxw=tw - 6)
            else:
                cv.text_center(x + tw / 2, top + (pill_h - lh) / 2, label, fg, lf, maxw=tw - 8)
            if key == "help" and self.state.get("problems"):
                cv.disc(x + tw / 2 + max(isz, 16) / 2 + 4, top + 3, 4.5, self.c("bad"))
            self.hits.append((int(x), y, int(tw), h, "nav", key))

    # -- tiles: an icon over a word, for the Controls page -------------------------------------------------------------
    def danger_colours(self, final=False):
        """A button that stops or cancels. The first step is the surface tinted soft red with red words, so a red
        block never shouts from the page; the final "yes, cancel" is the solid soft red."""
        red = self.c("danger") or self.c("bad")
        if not final:
            return self.tinted(red)
        white = (255, 255, 255)
        dark = self.c("accent_text") if luminance(self.c("accent_text")) < 0.2 else (14, 15, 17)
        return red, white if _ratio(white, red) >= max(4.5, _ratio(dark, red)) else dark

    def surface_colour(self):
        """What a panel looks like on the screen: a see-through panel is mostly the wall behind it."""
        a = float(self.look.get("panel_alpha", 1))
        if self.material() == "glass" or a < 0.6:
            return mix(self.c("wall_top"), self.c("panel"), max(0.10, a) + 0.04)
        return self.c("panel")

    def tinted(self, colour):
        """The surface washed with one working colour, its words in that colour when they read well enough."""
        dark = luminance(self.c("wall_bottom")) < 0.5
        base = self.surface_colour() if dark else (255, 255, 255)
        fill = mix(base, colour, 0.20 if dark else 0.11)
        fg = colour if _ratio(colour, fill) >= 4.5 else self.c("text")
        return fill, fg

    def soft_selected(self):
        """A chosen option: the surface tinted with the green, green words and a one-pixel green ring."""
        return self.tinted(self.c("accent"))

    def raised(self):
        """The chosen segment of a row of choices: one step lighter than its row, the way phones draw it."""
        dark = luminance(self.c("wall_bottom")) < 0.5
        return mix(self.surface_colour(), self.c("text"), 0.17 if dark else 0.09)

    def tile(self, cv, x, y, w, h, label, icon, action, arg=None, kind="normal", sub=None):
        lk = self.look
        r = min(lk["radius"] + 2, h // 2)
        pressed = self.pressed and self.pressed[:2] == (action, arg)
        if kind == "accent":
            fill, fg = self.c("accent"), self.c("accent_text")
        elif kind == "danger":
            fill, fg = self.danger_colours()
        elif kind == "selected":
            fill, fg = self.soft_selected()
        else:
            fill, fg = None, self.c("text")
        tinted = kind in ("danger", "selected")
        if pressed:
            base = fill or self.c("panel")
            fill = mix(base, self.c("text"), 0.22)
        if tinted:
            cv.rrect(
                x, y, w, h, r, fill, border=mix(fill, fg, 0.45) if kind == "selected" else None
            )
            drawn = True
        else:
            drawn = self.surface(cv,
                                 x,
                                 y,
                                 w,
                                 h,
                                 r,
                                 tint=fill,
                                 strength=0.9 if fill is not None else None,
                                 rim=fill is None)
        if not drawn:
            cv.rrect(x,
                     y,
                     w,
                     h,
                     r,
                     fill or self.c("panel"),
                     alpha=1.0 if fill is not None else min(1.0,
                                                            float(lk["panel_alpha"]) + 0.08),
                     rim=self.c("rim") if fill is None else None,
                     border=self.c("border") if fill is None else None)
        lf = self.fonts()["b"]
        if font(lf).width(label) > w - 12:
            lf = "body" if lf not in ("small", "body") else "small"
        lh = font(lf).line
        # longer and shorter ways to say it: the first that fits the tile
        if isinstance(sub, tuple):
            sub = next((words for words in sub if font("small").width(words) <= w - 10), sub[-1])
        show_icon = icon and self.icon_mode() != "off" and h >= lh + 30
        isz = int(min(30, max(18, h * 0.34))) if show_icon else 0
        sub_h = (font("small").line + 1) if sub else 0
        block = isz + (6 if isz else 0) + lh + sub_h
        top = y + (h - block) / 2
        if show_icon:
            moving = icon in ("heat", "fan", "light") and kind != "normal"
            icons.draw(cv, icon, x + w / 2, top + isz / 2, isz, fg,
                       self.phase(1.4) if moving else 0.0)
        cv.text_center(x + w / 2, top + isz + (6 if isz else 0), label, fg, lf, maxw=w - 10)
        if sub:
            cv.text_center(x + w / 2, top + isz + (6 if isz else 0) + lh + 1, sub,
                           fg if fill is not None else self.c("muted"), "small", maxw=w - 10)
        self.hits.append((int(x), int(y), int(w), int(h), action, arg))

    def tile_grid(self, cv, x, y, w, h, items, cols, max_h=96, min_h=44):
        """Lay tiles out in rows that use the height there is. items: (label, icon, action, arg, kind, sub)."""
        rows = max(1, -(-len(items) // cols))
        # more columns rather than tiles that fall off the bottom (big text with the queue and note tiles)
        while cols < 4 and rows * min_h + (rows - 1) * GAP > h + 1:
            cols += 1
            rows = max(1, -(-len(items) // cols))
        th = int(max(min_h, min(max_h, (h - GAP * (rows - 1)) / rows)))
        tw = (w - GAP * (cols - 1)) / cols
        used = rows * th + (rows - 1) * GAP
        top = y + max(0, (h - used) // 2) if used < h else y
        for i, item in enumerate(items):
            r, c = divmod(i, cols)
            ty = top + r * (th + GAP)
            if ty + th > y + h + 1:
                break
            # the last row's tiles share its width when it is not full
            in_row = min(cols, len(items) - r * cols)
            cw = (w - GAP * (in_row - 1)) / in_row if r == rows - 1 else tw
            self.tile(cv, x + c * (cw + GAP), ty, cw, th, *item)

    def segmented(self, cv, x, y, w, h, title, options, action, current):
        """A row of choices on one surface, the chosen one filled (speed 80, 100, 120)."""
        lk = self.look
        r = min(lk["radius"] + 2, h // 2)
        if not self.surface(cv, x, y, w, h, r):
            cv.rrect(x,
                     y,
                     w,
                     h,
                     r,
                     self.c("panel"),
                     alpha=min(1.0,
                               float(lk["panel_alpha"]) + 0.08),
                     rim=self.c("rim"),
                     border=self.c("border"))
        f = self.fonts()["b"]
        pad = 5
        # In the larger looks a long title leaves the choices too little room: step the words down, title first.
        sizes = [f] + [n for n in ("body", "small") if n != f and (n == "small" or f != "small")]
        ft = f
        for ft in sizes:
            if font(ft).width(title) + 2 * MARGIN <= w * 0.45:
                break
        tw = font(ft).width(title) + 2 * MARGIN
        cv.text(x + MARGIN, y + (h - font(ft).line) / 2, title, self.c("muted"), ft)
        inner_r = max(0, r - pad)
        sw = (w - tw - pad * (len(options) + 1)) / len(options)
        for f in sizes:
            if max(font(f).width(label) for label, _value in options) <= sw - 6:
                break
        for i, (label, value) in enumerate(options):
            sx = x + tw + pad + i * (sw + pad)
            on = value == current
            pressed = self.pressed and self.pressed[:2] == (action, value)
            if on or pressed:
                fill = self.raised() if on else mix(self.c("panel"), self.c("text"), 0.25)
                cv.rrect(sx, y + pad, sw, h - 2 * pad, inner_r, fill, alpha=1.0 if on else 0.5)
            elif i and options[i - 1][1] != current:
                cv.fill(int(sx - pad / 2), int(y + h * 0.3), 1, int(h * 0.4),
                        mix(self.c("muted"), self.c("panel"), 0.4))
            cv.text_center(sx + sw / 2, y + (h - font(f).line) / 2, label,
                           self.c("text") if on else self.c("muted"), f, maxw=sw - 6)
            self.hits.append((int(sx), int(y), int(sw), int(h), action, value))

    def page_controls(self, cv, x, y, w, h):
        s = self.state
        busy = s.get("state") in ("printing", "paused")
        light = "Light " + ("off" if s.get("light") else "on")
        light_kind = "selected" if s.get("light") else "normal"
        items = []
        if busy:
            if s.get("state") == "paused":
                items.append(("Resume", "play", "resume", None, "accent", None))
            else:
                items.append(("Pause", "pause", "pause", None, "normal", None))
            items.append(("Cancel print", "stop", "cancel_ask", None, "danger", None))
            items.append((light, "light", "light", None, light_kind, None))
            items.append(("Heaters off", "fan", "cool", None, "normal", None))
            items += self.tool_tiles(busy)
        else:
            items += self.tool_tiles(busy)
            items += [(light, "light", "light", None, light_kind, None),
                      ("Home all", "axes", "home", None, "normal", None),
                      ("Heaters off", "fan", "cool", None, "normal", None)]
        items += list(getattr(self, "extra_controls", lambda busy: [])(busy))
        cols = 2 if self.layout == "big" or len(items) == 4 else (4 if len(items) >= 7 else 3)
        top, area_h = y + GAP, h - 2 * GAP
        if busy:
            seg_h = 56 if self.layout == "big" else (40 if self.layout == "dense" else 48)
            cur = int(round((s.get("speed") or 1) * 100))
            self.segmented(cv, MARGIN, y + h - GAP - seg_h, w - 2 * MARGIN, seg_h, "Speed",
                           [("80%", 80), ("100%", 100), ("120%", 120)], "speed", cur)
            area_h -= seg_h + GAP
        self.tile_grid(cv,
                       MARGIN,
                       top,
                       w - 2 * MARGIN,
                       area_h,
                       items,
                       cols,
                       max_h=110 if self.layout == "big" else 96,
                       min_h=40 if self.layout == "dense" else 48)

    def more_below(self, cv, left, y, right):
        """A quiet "drag for more" note, drawn only where it fits between left and right."""
        words = "Drag up for more"
        wd = font("small").width(words) + 18
        if right - left < wd:
            return
        bx = right - wd
        cv.rrect(bx, y, wd, font("small").line + 2, (font("small").line + 2) // 2,
                 mix(self.c("wall_bottom"), self.c("text"), 0.12))
        cv.text(bx + 9, y + 1, words, self.c("muted"), "small")


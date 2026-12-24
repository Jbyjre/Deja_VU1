"""
The Timer look: an oven-clock Home. The time (or, while printing, the time left) sits in drum windows whose digits roll
up when they change, next to the day; a print adds a ring with its percentage. Every other page is the stock layout's.

The windows are flat: a plain card with a thin split line across the middle, the way an old oven's clock shows its digits.
"""

import math
import time

from . import vec
from .canvas import font, mix
from .ui_stock_pages import GAP, MARGIN, StockPages, TOP
from .ui_style import nice_name

WIN_W, WIN_H = 50, 84


class TimerHome(StockPages):
    def drum(self, cv, key, x, y, ch, dim=False):
        """One digit in its window: the old digit rolls out upward and the new one rolls in from below."""
        r = int(self.look["radius"] * 0.8)
        cv.rrect(x, y, WIN_W, WIN_H, r, mix(self.surface_colour(), self.c("wall_top"), 0.65))
        f = "huge"
        self.roll(cv,
                  key,
                  x + WIN_W / 2.0,
                  y + (WIN_H - font(f).line) / 2.0,
                  ch,
                  self.c("muted") if dim else self.c("text"),
                  f,
                  "center",
                  bleed=int((WIN_H - font(f).line) / 2))
        cv.fill(x + 2, y + WIN_H // 2, WIN_W - 4, 1,
                mix(self.surface_colour(), self.c("wall_top"), 0.95))

    def drums(self, cv, key, x, y, text, dim=False):
        """A row of windows for text such as '15:53' or '2:03'; a colon is drawn as two dots. Returns the width."""
        cx = x
        for i, ch in enumerate(text):
            if ch == ":":
                blink = self.motion() != "on" or int(self.anim_clock()) % 2 == 0
                col = self.c("accent") if blink else mix(self.c("accent"), self.c("wall_top"), 0.7)
                cv.disc(cx + 6, y + WIN_H / 2 - 16, 3.2, col)
                cv.disc(cx + 6, y + WIN_H / 2 + 16, 3.2, col)
                cx += 14
            else:
                self.drum(cv, "%s%d" % (key, i), cx, y, ch, dim)
                cx += WIN_W + 6
        return cx - x - 6

    def ring_big(self, cv, cx, cy, r, thick, frac, track, fill):
        """A flat progress ring, drawn from masks kept for each whole percent so a frame only copies them."""
        pct = max(0, min(100, int(round(frac * 100))))
        key = ("ring", r, thick)
        cache = self.__dict__.setdefault("_big_rings", {})
        m = cache.get(key)
        if m is None:
            m = cache[key] = vec.ring_mask(r, thick)
        cv.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), track)
        if pct:
            arc = cache.get((key, pct))
            if arc is None:
                size = int(r * 2 + thick + 4)
                arc = vec.Mask(size, size)
                a0 = -math.pi / 2
                arc.arc(size / 2.0, size / 2.0, r, a0, a0 + pct / 100.0 * 2 * math.pi - 1e-3, thick)
                if len(cache) > 130:
                    cache.clear()
                cache[(key, pct)] = arc
            cv.blend_mask(arc, int(round(cx - arc.w / 2.0)), int(round(cy - arc.h / 2.0)), fill)

    def home_timer(self, cv, x, y, w, h, busy):
        s = self.state
        top, bot = y + 4, y + h - 6
        lift = self.rise(0, 30)
        hero_h = 112
        self.st_card(cv, MARGIN, top + lift, self.w - 2 * MARGIN, hero_h)
        wy = top + lift + (hero_h - WIN_H) // 2
        if busy:
            left, done_at, _layer = self._job_lines()
            mins = int(round((left or 0) / 60.0))
            text = "%d:%02d" % (mins // 60, mins % 60) if left else "-:--"
            width = self.drums(cv, "tl", MARGIN + 16, wy, text)
            cv.text(MARGIN + 16 + width + 12, wy + WIN_H - font("small").line - 10, "left",
                    self.c("muted"), "small")
            frac = s.get("progress", 0)
            cx, cy = self.w - MARGIN - 16 - 46, top + lift + hero_h // 2
            self.ring_big(cv, cx, cy, 40, 8, frac, self.c("track"),
                          self.c("warn") if s.get("state") == "paused" else self.c("accent"))
            self.roll(cv, "tl_pct", cx, cy - font(self.fonts()["t"]).line // 2,
                      "%d%%" % round(frac * 100), self.c("text"),
                      self.fonts()["t"], "center")
        else:
            self.drums(cv, "tc", MARGIN + 16, wy, self.clock_text())
            day = time.strftime("%a %d %b", time.localtime(self.clock()))
            cv.text_right(self.w - MARGIN - 18, wy + 8, day, self.c("text"), self.fonts()["t"])
            done = s.get("state") == "complete"
            cv.text_right(
                self.w - MARGIN - 18, wy + 8 + font(self.fonts()["t"]).line + 4,
                "Print finished" if done else
                ("Needs a look" if s.get("state") == "error" else "Ready"),
                self.c("ok") if not s.get("problems") else self.c("bad"),
                self.fonts()["b"])
        # the lower row
        ly = top + hero_h + GAP + self.rise(1, 30)
        lh = bot - (top + hero_h + GAP)
        # the filament card gives up a strip, so Settings is always one tap away
        full, lh = lh, lh - 38 - GAP
        self.st_card(cv, MARGIN, ly, 232, lh, "filament_open", None)
        heads = s.get("heads") or []
        for i in range(4):
            hd = next((d for d in heads if d.get("index") == i), None)
            mid = MARGIN + 29 + i * 58
            empty = hd is None or hd.get("loaded") is False or not hd.get("color")
            cy = ly + lh // 2 - 8
            if empty:
                cv.disc(mid, cy, 15, mix(self.surface_colour(), self.c("text"), 0.12))
                cv.disc(mid, cy, 13, self.surface_colour())
                num = self.c("muted")
            else:
                from .canvas import rgb
                col = rgb(hd["color"])
                self.dot(cv, mid, cy, 15, col)
                num = self.on_colour(col)
            cv.text_center(mid, cy - font("small").line // 2 - 1, str(i + 1), num, "small")
            if hd and hd.get("active"):
                self.soft_ring(cv, mid, cy, 19, 2, self.c("accent"))
            mat = (hd or {}).get("material") or "-"
            cv.text_center(mid, cy + 22, mat, self.c("muted"), "small", maxw=54)
        self.st_pill(cv,
                     MARGIN,
                     ly + lh + GAP,
                     232,
                     38,
                     "Settings",
                     "nav",
                     "settings",
                     icon="settings",
                     fontname="body")
        lh = full
        rx = MARGIN + 232 + GAP
        rw = self.w - MARGIN - rx
        self.st_card(cv, rx, ly, rw, lh)
        if busy:
            name = nice_name(s.get("filename") or "") or "Print"
            cv.text(rx + 14, ly + 10, name, self.c("text"), self.fonts()["b"], maxw=rw - 28)
            line = self.hint() and self.hint()[0] or self.fun_line("printing", None)
            ty = ly + 10 + font(self.fonts()["b"]).line + 2
            # wrap onto a second line above the buttons
            room = int((ly + lh - 12 - 38 - 4 - ty) // (font("small").line + 2))
            cv.paragraph(rx + 14,
                         ty,
                         line or "",
                         self.c("muted"),
                         rw - 28,
                         "small",
                         max_lines=max(1, min(2, room)))
            paused = s.get("state") == "paused"
            label = "Resume" if paused else "Pause"
            self.st_pill(cv,
                         rx + 12,
                         ly + lh - 12 - 38, (rw - 36) / 2,
                         38,
                         label,
                         label.lower(),
                         None,
                         "accent" if paused else "normal",
                         fontname="body")
            self.st_pill(cv,
                         rx + 24 + (rw - 36) / 2,
                         ly + lh - 12 - 38, (rw - 36) / 2,
                         38,
                         "Stop",
                         "cancel_ask",
                         None,
                         "danger",
                         fontname="body")
        else:
            last = nice_name(s.get("filename") or "")
            cv.text(rx + 14,
                    ly + 10, ("Last: " + last) if last else "Pick a file to print",
                    self.c("muted"),
                    "small",
                    maxw=rw - 28)
            self.round_small(cv, rx + 14 + 20, ly + lh - 12 - 22, 20, "bulb", "light", None,
                             self.light_on())
            if self.phone_url:
                self.round_small(cv, rx + 14 + 20 + 50, ly + lh - 12 - 22, 20, "phone", "phone",
                                 None, False)
            self.st_pill(cv,
                         rx + rw - 12 - 96,
                         ly + lh - 12 - 44,
                         96,
                         44,
                         "Start",
                         "nav",
                         "files",
                         "accent",
                         fontname=self.fonts()["t"])

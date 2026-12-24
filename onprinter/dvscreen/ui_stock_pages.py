"""
The pages of the stock layout: the Control page with its tabs (Control, Toolheads, Movement, More), the Filament
page with Loading and Unloading, and the small sheets they open (adjust a number, Wi-Fi and camera, one spool).

The layout follows the Snapmaker U1's own screen: a back arrow and a title or tabs on top, rounded cards, a
selected item in the highlight colour, round buttons for push and pull, a ring of arrows for the head. What this adds
is what the stock screen leaves out: animation that follows real readings, a number sheet with presets, a spool you
can look at, and the tools the app has (Calibrate, Queue, Note, Help).

Every number comes from a reading and every button sends something the printer's own firmware decides on: a
refusal is shown in its words. Loading uses the printer's AUTO_FEEDING; unloading uses a macro the printer lists whose
name says UNLOAD and, when there is none, points at Snapmaker's screen rather than guess one.
"""

import math
import re

from . import icons, spool, vec
from .canvas import font, mix, rgb
from .ui_more import More
from .ui_style import ease_out
from .ui_tools import BED_MAX, NOZZLE_MAX, PRESETS, elapsed_words, heater_name

TOP = 62                      # height of the status bar and of every page header
MARGIN, GAP = 10, 8
STOCK_TABS = (
    ("control", "Control"),
    ("heads", "Toolheads"),
    ("move", "Movement"),
    ("more", "More"),
)
STEPS = (("10mm", 10), ("1mm", 1), ("0.1mm", 0.1))
HEAD_PARAM = re.compile(r"^(EXTRUDER|TOOL|TOOLHEAD|T|HEAD|INDEX)$")
TITLES = {"files": "Files", "settings": "Settings", "help": "Help", "filament": "Filament"}
JOG_SPEED = {"X": 100, "Y": 100, "Z": 10}      # mm a second
# what Retract and Extrude move, and how fast (the app's default speed)
EXTRUDE_MM, EXTRUDE_SPEED = 10, 5
# Klipper refuses to extrude colder; the screen says so before it asks
MIN_EXTRUDE_C = 170
TAB_SECONDS = 0.32
ROLL_SECONDS = 0.36


def back(t, c=1.9):
    """Ease-out with a small overshoot: 0 at the start, past 1 for a moment, then settles on 1."""
    t = max(0.0, min(1.0, t)) - 1.0
    return 1.0 + (c + 1.0) * t ** 3 + c * t ** 2


def deg(v):
    return "%d°C" % round(v) if v is not None else "-"


def pretty_mm(v):
    return ("%g" % v) if v is not None else None


class StockPages(More):
    control_tab = "control"
    sel_head = None
    fil_mode = None            # None, "load" or "unload": the Filament page choosing heads
    fil_sel = None
    busy = None                # a long job under way: {"title", "started", "done", "said"}
    # the printer's macros {NAME: gcode text}, read when Unloading is opened
    macros = None
    move_ok_for = None
    _tab_from = None
    _tab_at = -10.0
    _pend = None

    # -- small helpers ------------------------------------------------------------------------------------------
    def light_on(self):
        return bool(self.pending("light", 1.0 if self.state.get("light") else 0.0, 3.0) >= 0.5)

    def light_known(self):
        """False when the printer does not report its light: the screen then shows a dash, not a guess of Off."""
        return self.state.get("light") is not None or "light" in (self._pend or {})

    def heat_tag(self, reading, target=None):
        """('Heating' | 'Cooling' | None, colour key) for a heater: the words that say what its number is doing now."""
        t = reading.get("temp")
        target = reading.get("target") or 0 if target is None else target
        if t is None:
            return None
        if target and t < target - 2:
            return "Heating"
        if not target and t >= 50:
            return "Cooling"
        return None

    def val_colour(self, colour=None):
        """A reading's colour: the usual one, or dim while the printer has not answered for a few seconds (old numbers
        must not look new)."""
        return self.stock_dim() if self.state.get("stale") else (colour or self.c("text"))

    def stock_dim(self):
        """What a reading with nothing behind it looks like: the muted colour, one step into the wall."""
        return mix(self.c("wall_top"), self.c("muted"), 0.55)

    def fit_font(self, text, maxw, names=("big", "title", "body", "small")):
        for n in names:
            if font(n).width(text) <= maxw:
                return n
        return names[-1]

    def pending(self, key, real, hold=4.0):
        """A value just asked for shows at once and is replaced by the printer's own once it agrees or `hold` ends."""
        got = (self._pend or {}).get(key)
        if got is not None:
            if self.clock() - got[1] > hold or (real is not None and abs(real - got[0]) < 0.011):
                self._pend.pop(key, None)
            else:
                return got[0]
        return real

    def set_pending(self, key, value):
        self._pend = dict(self._pend or {})
        self._pend[key] = (value, self.clock())

    def tap_inset(self, action, arg, amp=4.0):
        """How many pixels a pressed button is drawn smaller by: it sinks at once when touched and springs back past its
        size and settles when let go. Zero for a button nobody touched."""
        if action is None:
            return 0.0
        if self.pressed_on(action, arg):
            return amp
        tp = getattr(self, "_tap", None)
        if (tp and tp[0] == action and tp[1] == arg and getattr(self, "transitions", True)
                and self.motion() == "on"):
            t = self.anim_clock() - tp[2]
            if 0 <= t < 0.7:
                return amp * math.exp(-6.0 * t) * math.cos(16.0 * t)
        return 0.0

    def roll(self, cv, key, x, y, text, colour, fontname="body", align="left", bleed=0):
        """Text whose characters roll up like the drum of an old oven clock when they change: the old character slides up
        and out while the new one rises in under it, only where they differ. Numbers line up from the right, so a
        number that gains a digit keeps its units still. Returns the width of the text. `key` names the place, so each
        place remembers what it showed last."""
        text = str(text)
        f = font(fontname)
        width = f.width(text)
        left = x if align == "left" else (x - width if align == "right" else x - width / 2.0)
        rolls = self.__dict__.setdefault("_rolls", {})
        now = self.anim_clock()
        st = rolls.get(key)
        live = self.motion() == "on" and getattr(self, "transitions", True)
        if st is None:
            st = rolls[key] = {"text": text, "old": text, "at": -99.0}
        elif st["text"] != text:
            st["old"], st["text"], st["at"] = st["text"], text, (now if live else -99.0)
        t = (now - st["at"]) / ROLL_SECONDS
        if t >= 1.0 or st["old"] == text:
            cv.text(left, y, text, colour, fontname)
            return width
        e = back(t, 1.3)
        n = max(len(st["old"]), len(text))
        new_p, old_p = text.rjust(n), st["old"].rjust(n)
        lead_new, lead_old = n - len(text), n - len(st["old"])
        bg = cv.get(left + 2, y + f.line // 2)
        line = f.line
        saved = cv.clip
        for p in range(n):
            nc, oc = new_p[p], old_p[p]
            cx = (left + f.width(text[:p - lead_new]) if p >= lead_new else left
                  - f.width(old_p[p:lead_new]))
            if nc == oc:
                if nc != " ":
                    cv.text(cx, y, nc, colour, fontname)
                continue
            cw = max(f.width(nc), f.width(oc), 4)
            cv.clip = (
                max(saved[0], int(cx) - 1),
                max(saved[1], int(y) - bleed),
                min(saved[2], int(cx + cw) + 2),
                min(saved[3], int(y + line) + bleed),
            )
            if oc != " ":
                cv.text(cx, y - e * (line + bleed), oc, mix(colour, bg, min(1.0, e)), fontname)
            if nc != " ":
                cv.text(cx, y + (1.0 - e) * (line + bleed), nc, mix(bg, colour, min(1.0, e)),
                        fontname)
            cv.clip = saved
        return width

    def rolling(self):
        now = self.anim_clock()
        return self.motion() == "on" and any(0 <= now - v["at"] < ROLL_SECONDS for v in
                                              self.__dict__.get("_rolls", {}).values())

    def tapping(self):
        tp = getattr(self, "_tap", None)
        return (bool(self.pressed)
                or bool(tp and 0 <= self.anim_clock() - tp[2] < 0.7 and self.motion() == "on"))

    def rise(self, i=0, dist=34):
        """How far below its place the i-th thing on a page still is: it rises in one after the other and settles with a
        small bounce. Zero once it has arrived, and with motion off."""
        if not getattr(self, "transitions", True) or self.motion() != "on":
            return 0
        t = (self.anim_clock() - getattr(self, "_rise_at", -99.0) - 0.06 * i) / 0.42
        return 0 if t >= 1.0 else int(round((1.0 - back(t)) * dist))

    def rising(self):
        return (self.motion() == "on"
                and self.anim_clock() - getattr(self, "_rise_at", -99.0) < 0.42 + 0.06 * 4)

    def glide(self, key, index):
        """Where a highlight is, in rows, while it slides from the row it was on to the row it is on now, with a bounce."""
        from_i, at, now_i = (self._glides.get(key, (index, -99.0,
                                                    index)) if hasattr(self, "_glides") else
                             (index, -99.0, index))
        if not hasattr(self, "_glides"):
            self._glides = {}
        if now_i != index:
            from_i, at = now_i, self.anim_clock()
            if not getattr(self, "transitions", True) or self.motion() != "on":
                at = -99.0
            self._glides[key] = (from_i, at, index)
        t = (self.anim_clock() - at) / 0.30
        return float(index) if t >= 1.0 else from_i + (index - from_i) * back(t, 1.5)

    def gliding(self):
        return (self.motion() == "on" and any(self.anim_clock() - v[1] < 0.30
                                              for v in getattr(self, "_glides", {}).values()))

    def st_card(self, cv, x, y, w, h, action=None, arg=None, kind="card", r=None):
        """A card of the stock screen. kind: card (the panel), accent (filled with the highlight) or selected."""
        lk = self.look
        r = int(min(lk["radius"] if r is None else r, h // 2))
        fill = None
        if kind == "accent":
            fill = self.c("accent")
        elif kind == "selected":
            fill = self.soft_selected()[0]
        if action is not None and self.pressed_on(action, arg):
            fill = mix(fill or self.surface_colour(), self.c("text"), 0.12)
        k = self.tap_inset(action, arg, 3.5)
        dx, dy, dw, dh = x + k, y + k, w - 2 * k, h - 2 * k
        if fill is not None:
            cv.rrect(dx, dy, dw, dh, r, fill)
        else:
            cv.rrect(dx,
                     dy,
                     dw,
                     dh,
                     r,
                     self.c("panel"),
                     alpha=float(lk["panel_alpha"]),
                     rim=self.c("rim"),
                     border=self.c("border"))
        if action is not None:
            self.hits.append((int(x), int(y), int(w), int(h), action, arg))

    def st_pill(self,
                cv,
                x,
                y,
                w,
                h,
                label,
                action,
                arg=None,
                kind="normal",
                icon=None,
                enabled=True,
                fontname=None):
        """A pill button: accent (the one main thing), normal (a step lighter than the card), danger (soft red)."""
        if kind == "accent":
            fill, fg = self.c("accent"), self.c("accent_text")
        elif kind == "danger":
            fill, fg = self.danger_colours()
        else:
            fill, fg = mix(self.surface_colour(), self.c("text"), 0.10), self.c("text")
        if not enabled:
            fg = self.c("muted")
            fill = mix(self.surface_colour(), self.c("text"), 0.05)
        elif self.pressed_on(action, arg):
            fill = mix(fill, self.c("text"), 0.22)
        k = self.tap_inset(action, arg, 3.0) if enabled else 0.0
        cv.rrect(x + k, y + k, w - 2 * k, h - 2 * k, int((h - 2 * k) // 2), fill)
        f = fontname or self.fit_font(label, w - 24, ("title", "body", "small"))
        fh = font(f).line
        if icon and w >= 70:
            isz = int(fh * 0.95)
            lw = min(font(f).width(label), w - isz - 30)
            left = x + (w - (isz + 7 + lw)) / 2
            icons.draw(cv, icon, left + isz / 2, y + h / 2, isz, fg)
            cv.text(left + isz + 7, y + (h - fh) / 2, label, fg, f, maxw=lw + 1)
        else:
            cv.text_center(x + w / 2, y + (h - fh) / 2, label, fg, f, maxw=w - 12)
        if enabled:
            self.hits.append((int(x), int(y), int(w), int(h), action, arg))

    def on_colour(self, col):
        """Dark or white words for a number sitting on a filament colour: whichever reads better on it."""
        def lum(c):
            v = [x / 255.0 for x in c[:3]]
            v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
        dark, light = (20, 22, 26), (250, 250, 250)
        l = lum(col)
        return (dark if (l + 0.05) / (lum(dark) + 0.05) >= (lum(light) + 0.05) /
                (l + 0.05) else light)

    def soft_ring(self, cv, cx, cy, r, width, colour):
        """A ring with soft edges (the canvas's own outline steps)."""
        m = vec.ring_mask(r, width)
        cv.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), colour)

    def soft_arc(self, cv, cx, cy, r, width, frac, colour):
        """Part of a ring, clockwise from the top, with soft edges: how far a heater has come."""
        size = int(r * 2 + width + 4)
        m = vec.Mask(size, size)
        a0 = -math.pi / 2
        m.arc(size / 2.0, size / 2.0, r, a0, a0 + max(0.05, min(1.0, frac)) * 2 * math.pi - 1e-3,
              width)
        cv.blend_mask(m, int(round(cx - size / 2.0)), int(round(cy - size / 2.0)), colour)

    def soft_dot(self, cv, cx, cy, r, colour):
        m = vec.disc(r)
        cv.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), colour)

    def round_button(self, cv, cx, cy, r, icon, action, arg=None, enabled=True, kind="normal"):
        pressed = enabled and self.pressed_on(action, arg)
        base = self.surface_colour() if kind == "normal" else self.c("accent")
        rest = 0.13 if self.is_light() else 0.08
        fill = mix(base, self.c("text"), 0.20 if pressed else rest) if kind == "normal" else \
            mix(base, self.c("text"), 0.2 if pressed else 0.0)
        rr = r - (self.tap_inset(action, arg, 4.0) if enabled else 0.0)
        cv.disc(cx, cy, rr, fill)
        fg = ((self.c("text") if kind == "normal" else self.c("accent_text"))
              if enabled else self.c("muted"))
        icons.draw(cv, icon, cx, cy, int(rr * 0.9), fg)
        if enabled:
            self.hits.append((int(cx - r), int(cy - r), int(2 * r), int(2 * r), action, arg))

    # -- the header: a back arrow with a title or tabs ------------------------------------------------------------
    def stock_header(self, cv):
        cy = 31
        wall = self.c("wall_top")
        if self.pressed_on("back", None):
            cv.disc(26, cy, 21, mix(wall, self.c("text"), 0.12))
        icons.draw(cv, "back", 26, cy, 24, self.c("text"))
        self.hits.append((0, 0, 64, TOP, "back", None))
        if self.page == "controls":
            self.tab_row(cv, cy)
        else:
            title = self.settings_title() if self.page == "settings" else TITLES.get(self.page, "")
            cv.text_center(self.w / 2,
                           cy - font(self.fonts()["t"]).line // 2,
                           title,
                           self.c("text"),
                           self.fonts()["t"],
                           maxw=self.w - 140)
        cv.fill(12, TOP - 2, self.w - 24, 1, mix(wall, self.c("text"), 0.12))

    def tab_centres(self):
        left, right = 70, self.w - 14
        n = len(STOCK_TABS)
        return [left + (right - left) * (i + 0.5) / n for i in range(n)]

    def tab_row(self, cv, cy):
        centres = self.tab_centres()
        room = centres[1] - centres[0] - 8
        fnt = next((n for n in (self.fonts()["b"], "body", "small")
                    if all(font(n).width(lbl) <= room for _k, lbl in STOCK_TABS)), "small")
        keys = [k for k, _ in STOCK_TABS]
        now_i = keys.index(self.control_tab)
        for i, (key, label) in enumerate(STOCK_TABS):
            on = key == self.control_tab
            cv.text_center(centres[i],
                           cy - font(fnt).line // 2 - 1,
                           label,
                           self.c("text") if on else self.c("muted"),
                           fnt,
                           maxw=centres[1] - centres[0] - 6)
            if not on:                       # the tab you are on is a heading, not a button
                self.hits.append((int(centres[i] - 48), 0, 96, TOP, "tab", key))
        # The underline slides from the old tab to the new one.
        p = 1.0
        if self._tab_from is not None:
            p = back((self.anim_clock() - self._tab_at) / TAB_SECONDS, 1.7)
        start = centres[self._tab_from] if self._tab_from is not None else centres[now_i]
        cx = start + (centres[now_i] - start) * p
        lw = font(fnt).width(STOCK_TABS[now_i][1]) + 14
        cv.rrect(int(cx - lw / 2), TOP - 8, lw, 3, 1, self.c("accent"))

    def tab_moving(self):
        return self._tab_from is not None and self.anim_clock() - self._tab_at < TAB_SECONDS

    # -- the Control page, one tab at a time ------------------------------------------------------------------
    def page_controls(self, cv, x, y, w, h):
        if not self.stocky():
            return super().page_controls(cv, x, y, w, h)
        if self.sel_head is None:
            self.sel_head = (self.active_head() or {"index": 0})["index"]
        getattr(self, "ctl_" + self.control_tab)(cv, x, y, w, h)

    def stat_card(self,
                  cv,
                  x,
                  y,
                  w,
                  h,
                  label,
                  icon,
                  value,
                  action,
                  arg=None,
                  moving=False,
                  chevron=True,
                  colour=None,
                  centred=False,
                  tag=None):
        self.st_card(cv, x, y, w, h, action, arg)
        if centred:
            # a short card: the words and the number in the middle, a chevron to show it opens
            f = self.fit_font(value, w - 40, ("big", "title", "body"))
            block = font("small").line + 4 + font(f).line
            top = y + (h - block) / 2
            cv.text_center(x + w / 2, top, label + ((" · " + tag) if tag else ""),
                           self.c("warn") if tag else self.c("muted"), "small", maxw=w - 40)
            self.roll(cv, "val:%s:%s" % (label, arg), x + w / 2, top + font("small").line + 4,
                      value, self.val_colour(colour), f, "center")
            if chevron:
                icons.draw(cv, "chev", x + w - 20, y + h / 2, 18, self.c("muted"))
            return
        isz = 26
        icons.draw(cv, icon, x + 14 + isz / 2, y + 12 + isz / 2, isz, colour or self.c("text"),
                   self.phase(1.5) if moving and self.icon_mode() != "off" else 0.0)
        if chevron:
            icons.draw(cv, "chev", x + w - 22, y + 25, 18, self.c("muted"))
        sf = self.fonts()["s"]
        lw = cv.text(
            x + 14, y + h - 14 - 36 - font(sf).line, label, self.c("muted"), sf, maxw=w - 28
        )
        if tag and lw + font(sf).width(" · " + tag) < w - 28:
            cv.text(x + 14 + lw, y + h - 14 - 36 - font(sf).line, " · " + tag, self.c("warn"), sf)
        f = self.fit_font(value, w - 28)
        self.roll(cv, "val:%s:%s" % (label, arg), x + 14, y + h - 14 - font(f).line, value,
                  self.val_colour(colour), f)

    def ctl_control(self, cv, x, y, w, h):
        s = self.state
        top, bot = y + 4, y + h - 6
        cw, ch = (w - 2 * MARGIN - GAP) / 2, (bot - top - GAP) / 2
        bed = s.get("bed") or {}
        bt, btar = bed.get("temp"), self.target_of("heater_bed", bed)
        heating = bool(btar) and bt is not None and bt < btar - 2
        speed = self.pending("speed", s.get("speed") if s.get("speed") is not None else 1.0)
        fan = self.pending("fan", s.get("fan"))
        warm = self.c("warn")
        r0, r1, r2, r3 = (self.rise(i, 30) for i in range(4))
        bed_tag = self.heat_tag(bed, btar)
        self.stat_card(cv,
                       MARGIN,
                       top + r0,
                       cw,
                       ch,
                       "Heated Bed Temp",
                       "bed",
                       "%s/%s" % (deg(bt), deg(btar)),
                       "adjust_open",
                       "bed",
                       heating,
                       colour=warm if (heating or bed_tag) else None,
                       tag=bed_tag)
        self.stat_card(cv, MARGIN + cw + GAP, top + r1, cw, ch, "Printing Speed", "gauge",
                       "%d%%" % round(speed * 100), "adjust_open", "speed", False)
        fan_words = "-" if fan is None else ("OFF" if fan < 0.01 else "%d%%" % round(fan * 100))
        self.stat_card(cv, MARGIN, top + ch + GAP + r2, cw, ch, "Fan Speed", "fan", fan_words,
                       "adjust_open", "fan", bool(fan and fan >= 0.01))
        on = self.light_on()
        lx = MARGIN + cw + GAP
        ly = top + ch + GAP + r3
        self.st_card(cv, lx, ly, cw, ch, "light", None)
        icons.draw(cv, "bulb", lx + 27, ly + 25, 26, self.c("accent") if on else self.c("text"),
                   self.phase(2.4) if on and self.icon_mode() != "off" else 0.0)
        self.toggle(cv, lx + cw - 14 - 46, ly + 12, 46, 26, on)
        sf = self.fonts()["s"]
        cv.text(lx + 14, ly + ch - 14 - 36 - font(sf).line, "LED Strip", self.c("muted"), sf)
        word = ("ON" if on else "OFF") if self.light_known() else "-"
        f = self.fit_font(word, cw - 28)
        cv.text(lx + 14, ly + ch - 14 - font(f).line, word,
                self.c("accent") if on else self.c("text"), f)

    def toggle(self, cv, x, y, w, h, on):
        """A switch whose knob springs over to its new side."""
        k = 1.0 if on else 0.0
        at = getattr(self, "_toggle_at", None)
        if at and at[1] == on and self.motion() != "off":
            t = back((self.anim_clock() - at[0]) / 0.28, 2.2)
            k = (1.0 - k) * (1.0 - t) + k * t
        cv.rrect(x, y, w, h, h // 2,
                 self.c("accent") if on else mix(self.surface_colour(), self.c("text"), 0.14))
        cv.disc(x + h / 2 + (w - h) * k, y + h / 2, h / 2 - 3,
                self.c("accent_text") if on else self.c("text"))

    # -- Toolheads ----------------------------------------------------------------------------------------------------
    def ctl_heads(self, cv, x, y, w, h):
        s = self.state
        heads = s.get("heads") or []
        busy = s.get("state") in ("printing", "paused")
        top, bot = y + 4, y + h - 6
        sel = self.sel_head if self.sel_head is not None else 0
        hd = next((d for d in heads if d.get("index") == sel), None) or {"index": sel}
        listw = 120
        # the list of heads: the chosen one filled, a green dot on the one that is on the printer
        self.st_card(cv, MARGIN, top, listw, bot - top)
        n = max(4, len(heads))
        rh = (bot - top - 8) / n
        f = "body" if font("body").width("Toolhead 4") <= listw - 38 else "small"
        pill_at = self.glide("heads", sel)
        cv.rrect(MARGIN + 4, top + 4 + pill_at * rh + 2, listw - 8, rh - 4,
                 int(min(self.look["radius"], (rh - 4) // 2)), self.c("accent"))
        for i in range(n):
            ry = top + 4 + i * rh
            on = abs(pill_at - i) < 0.5
            if not on and self.pressed_on("sel_head", i):
                cv.rrect(MARGIN + 4, ry + 2, listw - 8, rh - 4,
                         int(min(self.look["radius"], (rh - 4) // 2)),
                         mix(self.surface_colour(), self.c("text"), 0.12))
            cv.text(MARGIN + 14, ry + (rh - font(f).line) / 2, "Toolhead %d" % (i + 1),
                    self.c("accent_text") if on else self.c("text"), f, maxw=listw - 38)
            here = next((d for d in heads if d.get("index") == i and d.get("active")), None)
            if here:
                cv.disc(MARGIN + listw - 14, ry + rh / 2, 4,
                        self.c("ok") if not on else self.c("accent_text"))
            if i != sel:                     # the chosen head is already chosen: nothing to press
                self.hits.append((MARGIN, int(ry), listw, int(rh), "sel_head", i))
        # the middle: nozzle line, nozzle temperature, attach
        mx = MARGIN + listw + GAP
        mw = 222
        nozzle = pretty_mm(hd.get("nozzle"))
        words = "Nozzle: %s mm" % nozzle if nozzle else "Nozzle size not reported"
        if hd.get("material"):
            words += " | %s" % hd["material"]
        self.st_card(cv, mx, top, mw, 32, None, r=16)
        cv.text_center(mx + mw / 2,
                       top + (32 - font("small").line) / 2,
                       words,
                       self.c("text"),
                       "small",
                       maxw=mw - 16)
        temp_y, temp_h = top + 40, 92
        t = hd.get("temp")
        target = self.target_of(heater_name(sel), hd) if hd.get("index") is not None else 0
        heating = bool(target) and t is not None and t < target - 2
        tag = self.heat_tag(hd, target)
        self.stat_card(cv,
                       mx,
                       temp_y,
                       mw,
                       temp_h,
                       "Nozzle Temp.",
                       "nozzle",
                       "%s/%s" % (deg(t), deg(target)),
                       "adjust_open", ("nozzle", sel),
                       heating,
                       colour=self.c("warn") if (heating or tag) else None,
                       centred=True,
                       tag=tag)
        ay = temp_y + temp_h + GAP
        attached = bool(hd.get("active"))
        self.st_card(cv, mx, ay, mw, bot - ay, None if attached else "head_pick", sel)
        label = "Attached" if attached else "Attach Toolhead"
        cy = ay + (bot - ay) / 2
        if attached:
            icons.draw(cv, "check", mx + mw / 2 - font("body").width(label) / 2 - 14, cy, 18,
                       self.c("ok"))
        cv.text_center(mx + mw / 2 + (10 if attached else 0), cy - font("body").line / 2, label,
                       self.c("muted") if attached else self.c("text"), "body", maxw=mw - 40)
        # the right: Retract and Extrude, the round buttons, with their words under them
        rx = mx + mw + GAP
        rw = self.w - MARGIN - rx
        cx = rx + rw / 2
        for i, (icon, word, mm) in enumerate(
            (("arrow_up", "RETRACT", -EXTRUDE_MM), ("arrow_down", "EXTRUDE", EXTRUDE_MM))):
            ccy = top + 40 + i * 124
            self.round_button(cv, cx, ccy, 37, icon, "extrude", mm, enabled=not busy)
            cv.text_center(cx, ccy + 44, word, self.c("muted") if busy else self.c("text"), "small")

    # -- Movement -----------------------------------------------------------------------------------------------------
    def ctl_move(self, cv, x, y, w, h):
        s = self.state
        top, bot = y + 4, y + h - 6
        step = getattr(self, "move_step", 10)
        listw = 120
        lh = 3 * 44 + 8
        self.st_card(cv, MARGIN, top, listw, lh)
        sel_i = [v for _l, v in STEPS].index(step) if step in [v for _l, v in STEPS] else 0
        at = self.glide("step", sel_i)
        cv.rrect(MARGIN + 4, top + 4 + at * 44 + 2, listw - 8, 40, 14, self.c("accent"))
        for i, (label, value) in enumerate(STEPS):
            ry = top + 4 + i * 44
            on = abs(at - i) < 0.5
            if not on and self.pressed_on("step", value):
                cv.rrect(MARGIN + 4, ry + 2, listw - 8, 40, 14,
                         mix(self.surface_colour(), self.c("text"), 0.12))
            cv.text_center(MARGIN + listw / 2, ry + 2 + (40 - font("body").line) / 2, label,
                           self.c("accent_text") if on else self.c("text"), "body")
            if value != step:
                self.hits.append((MARGIN, ry, listw, 44, "step", value))
        hy = top + lh + GAP
        self.st_card(cv, MARGIN, hy, listw, bot - hy, "home", None)
        icons.draw(cv, "home", MARGIN + listw / 2, hy + (bot - hy) / 2, 34, self.c("text"))
        # the ring of arrows for X and Y
        cx, cy, r = 252, top + 94, 92
        cv.disc(cx, cy, r,
                mix(self.surface_colour(), self.c("text"), 0.10 if self.is_light() else 0.06))
        cv.disc(cx, cy, 25,
                mix(self.surface_colour(), self.c("wall_bottom"), 0.7 if self.is_light() else 0.9))
        cv.text_center(cx, cy - font("body").line // 2, "XY", self.c("text"), "body")
        for icon, dx, dy, axis, sign in (("tri_up", 0, -62, "Y", 1), ("tri_down", 0, 62, "Y", -1),
                                         ("tri_left", -62, 0, "X", -1), ("tri_right", 62, 0, "X",
                                                                         1)):
            on = self.pressed_on("jog", (axis, sign))
            if on:
                cv.disc(cx + dx, cy + dy, 28, mix(self.surface_colour(), self.c("text"), 0.16))
            icons.draw(cv, icon, cx + dx, cy + dy, 32,
                       self.c("accent") if on else mix(self.c("text"), self.c("muted"), 0.15))
            self.hits.append((int(cx + dx - 32), int(cy + dy - 32), 64, 64, "jog", (axis, sign)))
        # Z
        zx = self.w - MARGIN - 44
        self.round_button(cv, zx, top + 42, 38, "tri_up", "jog", ("Z", 1))
        cv.text_center(zx, top + 94 - font("body").line // 2, "Z", self.c("text"), "body")
        self.round_button(cv, zx, top + 146, 38, "tri_down", "jog", ("Z", -1))
        pos, homed = s.get("pos"), (s.get("homed") or "").lower()
        # an axis the printer has not homed has no known position: it shows a question mark, never an old number
        words = ("   ".join("%s:%s" % (a, ("%.1f" % v) if a.lower() in homed else "?") for a, v in zip("XYZ", pos)) \
            if pos else "Position not reported")
        cv.text_right(self.w - MARGIN - 4, bot - font("small").line - 2, words, self.c("muted"),
                      "small")
        if len(set(homed) & set("xyz")) < 3:
            cv.text(MARGIN + listw + GAP + 4, bot - font("small").line - 2,
                    "Not homed: tap the house", self.c("warn"), "small")
        elif s.get("state") in ("printing", "paused") and self.move_ok_for != s.get("filename"):
            cv.text(MARGIN + listw + GAP + 4, bot - font("small").line - 2, "A print is running",
                    self.c("warn"), "small")

    # -- More: the tools the stock screen does not have ---------------------------------------------------------------
    def ctl_more(self, cv, x, y, w, h):
        q = self.queue()
        job = self.job
        calib = (("Running %s" % elapsed_words(self.clock() - job["started"]))
                 if job and job["done"] is None else None)
        items = [("Temps", "heat", "temps_open", None, "normal", self.temps_summary()),
                 ("Calibrate", "axes", "calibrate_open", None, "normal", calib),
                 ("Queue", "queue", "queue_open", None, "normal",
                  ("%d waiting" % len(q)) if q else "Empty"),
                 ("Leave a note", "note", "note", None, "normal", None),
                 ("Phone", "phone", "phone", None, "normal", None),
                 ("Connections", "wifi", "links_open", None, "normal", None),
                 ("Help", "help", "nav", "help",
                  "danger" if self.state.get("problems") else "normal", "%d problem%s" %
                  (len(self.state["problems"]), "" if len(self.state["problems"]) == 1 else "s")
                  if self.state.get("problems") else None),
                 ("Sensors", "eye", "sensors", None, "normal", None)]
        top = y + 4
        self.tile_grid(
            cv, MARGIN, top, w - 2 * MARGIN, y + h - 6 - top, items, 4, max_h=120, min_h=70
        )

    # -- Filament -----------------------------------------------------------------------------------------------------
    def page_filament(self, cv, x, y, w, h):
        s = self.state
        heads = s.get("heads") or []
        busy = s.get("state") in ("printing", "paused")
        top, bot = y + 6, y + h - 6
        n = max(4, len(heads))
        cw = (w - 2 * MARGIN - GAP * (n - 1)) / n
        ch = 158
        top0 = top + 12
        mode = self.fil_mode
        picked = self.fil_sel or set()
        for i in range(n):
            hd = next((d for d in heads if d.get("index") == i), {"index": i})
            cx = MARGIN + i * (cw + GAP)
            on = i in picked
            top = top0 + self.rise(i, 40)
            self.st_card(cv, cx, top, cw, ch, "fil_pick" if mode else "head_open", i,
                         "selected" if on else "card")
            mid = cx + cw / 2
            col = rgb(hd["color"]) if hd.get("color") else None
            empty = hd.get("loaded") is False or col is None
            rr = 25
            cy = top + 18 + rr
            active = bool(hd.get("active"))
            heating = bool(hd.get("target")) and (hd.get("temp") or 0) < hd["target"] - 3
            if active:
                self.soft_ring(cv, mid, cy, rr + 5, 2, self.c("accent"))
                if self.state.get("state") == "printing" and self.motion() != "off":
                    a = self.phase(2.4) * 6.2832
                    self.soft_dot(cv, mid + math.cos(a) * (rr + 5), cy + math.sin(a) * (rr + 5),
                                  2.8, self.c("accent"))
            if empty:
                cv.disc(mid, cy, rr, mix(self.surface_colour(), self.c("text"), 0.10))
                cv.disc(mid, cy, rr - 2, self.surface_colour())
                num_col = self.c("muted")
            else:
                self.dot(cv, mid, cy, rr, col)
                num_col = self.on_colour(col)
            cv.text_center(mid, cy - font("title").line // 2, str(i + 1), num_col, "title")
            if heating and self.icon_mode() != "off":
                icons.draw(cv, "heat", mid + rr - 2, cy - rr + 4, 14, self.c("warn"),
                           self.phase(1.3))
            # the material, in a darker pill
            mat = hd.get("material") or ("Empty" if empty else "-")
            pw = min(cw - 16, 76)
            py = cy + rr + 16
            cv.rrect(mid - pw / 2, py, pw, 26, 13,
                     mix(self.c("wall_bottom"), self.surface_colour(), 0.5))
            cv.text_center(
                mid, py + (26 - font("body").line) / 2, mat, self.c("text"), "body", maxw=pw - 8
            )
            ic_y = py + 26 + 24
            if mode:
                ring = self.c("accent_text") if on else self.c("muted")
                self.soft_ring(cv, mid, ic_y, 11, 2, ring)
                if on:
                    icons.draw(cv, "check", mid, ic_y, 16, ring)
            else:
                icons.draw(cv, "eye" if active else "pencil", mid, ic_y, 20,
                           self.c("text") if active else self.c("muted"))
        by = bot - 44
        if mode:
            verb = "Load" if mode == "load" else "Unload"
            half = (w - 2 * MARGIN - GAP) / 2
            self.st_pill(cv, MARGIN, by, half, 44, "Cancel", "fil_mode", None)
            n_sel = len(picked)
            self.st_pill(cv,
                         MARGIN + half + GAP,
                         by,
                         half,
                         44,
                         "%s%s" % (verb, (" %d" % n_sel) if n_sel else ""),
                         "fil_go",
                         None,
                         "accent",
                         enabled=bool(n_sel))
        else:
            half = (w - 2 * MARGIN - GAP) / 2
            self.st_pill(
                cv, MARGIN, by, half, 44, "Loading Mode", "fil_mode", "load", enabled=not busy
            )
            self.st_pill(cv,
                         MARGIN + half + GAP,
                         by,
                         half,
                         44,
                         "Unloading Mode",
                         "fil_mode",
                         "unload",
                         enabled=not busy)
            if busy:
                cv.text_center(w / 2, by - font("small").line - 4,
                               "The heads change by themselves during a print", self.c("muted"),
                               "small")

    # -- sheets -------------------------------------------------------------------------------------------------------
    def adjust_spec(self, arg):
        kind, idx = arg if isinstance(arg, tuple) else (arg, None)
        s = self.state
        if kind == "bed":
            r = s.get("bed") or {}
            return {
                "kind": kind,
                "title": "Heated bed",
                "now": r.get("temp"),
                "target": self.target_of("heater_bed", r),
                "lo": 0,
                "hi": BED_MAX,
                "step": 5,
                "unit": "°C",
                "heater": "heater_bed",
                "presets": [("Off", 0)] + [("%s %d°" % (n, b), b) for n, b, _ in PRESETS],
            }
        if kind == "nozzle":
            hd = next((d for d in s.get("heads") or [] if d.get("index") == idx),
                      {"index": idx or 0})
            return {
                "kind": kind, "title": "Toolhead %d nozzle" % ((idx or 0) + 1),
                "now": hd.get("temp"), "target": self.target_of(heater_name(idx or 0), hd), "lo": 0,
                "hi": NOZZLE_MAX, "step": 5, "unit": "°C", "heater": heater_name(idx or 0),
                "presets": [("Off", 0)] + [("%s %d°" % (n, t), t) for n, _, t in PRESETS]
            }
        if kind == "speed":
            cur = self.pending("speed", s.get("speed") if s.get("speed") is not None else 1.0)
            return {
                "kind": kind,
                "title": "Printing speed",
                "now": None,
                "target": round(cur * 100),
                "lo": 10,
                "hi": 300,
                "step": 10,
                "unit": "%",
                "presets": [("70%", 70), ("100%", 100), ("130%", 130), ("160%", 160)],
            }
        fan = self.pending("fan", s.get("fan"))
        return {
            "kind": "fan", "title": "Part cooling fan", "now": None,
            "target": 0 if fan is None else round(fan * 100), "lo": 0, "hi": 100, "step": 10,
            "unit": "%", "presets": [("Off", 0), ("30%", 30), ("60%", 60), ("100%", 100)]
        }

    def overlay_adjust(self, cv):
        f = self.fonts()
        spec = self.adjust_spec(self.overlay_arg)
        x, y, w = self.sheet(cv)
        cv.text(x, y, spec["title"], self.c("text"), f["t"])
        target = spec["target"] or 0
        mid = x + w / 2
        cy = y + 84
        word = ("Off" if not target and spec["kind"] in ("bed", "nozzle", "fan") else "%d%s" %
                (target, spec["unit"]))
        cv.text_center(mid, cy - font("huge").line // 2, word, self.c("text"), "huge")
        arg = self.overlay_arg
        for icon, sign, cx in (("minus", -1, x + 46), ("plus", 1, x + w - 46)):
            new = max(spec["lo"], min(spec["hi"], target + sign * spec["step"]))
            self.round_button(cv, cx, cy, 32, icon, "adj", (arg, new), enabled=new != target)
        if spec["now"] is not None:
            t = spec["now"]
            heating = bool(target) and t < target - 2
            line = "Now %s" % deg(t)
            cv.text_center(mid, cy + 36, line,
                           self.c("warn") if heating else self.c("muted"), f["b"])
            if heating:
                frac = max(0.0, min(1.0, (t - 25) / max(1.0, target - 25)))
                cv.bar(mid - 70, cy + 36 + font(f["b"]).line + 4, 140, 4, frac, self.c("track"),
                       self.c("warn"))
        else:
            cv.text_center(mid, cy + 36, "Set now, no need to confirm", self.c("muted"), f["s"])
        presets = spec["presets"]
        py = self.h - 12 - 12 - 44 - 8 - 38
        cw = (w - GAP * (len(presets) - 1)) / len(presets)
        for i, (label, value) in enumerate(presets):
            kind = "selected" if value == target else "normal"
            self.button(cv, x + i * (cw + GAP), py, cw, 38, label, "adj", (arg, value), kind,
                        "small")
        self.st_pill(cv, x + w - 130, self.h - 12 - 12 - 44, 130, 44, "Done", "close", None,
                     "accent")

    def overlay_links(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Connections", self.c("text"), f["t"])
        level = self.wifi()
        bars = (None if level is None else
                (0 if level < 0.12 else 1 if level < 0.4 else 2 if level < 0.7 else 3))
        route = self.route()
        cam = self.camera
        rows = [("wifi%d" % bars if bars is not None else "wifi3", "Wi-Fi",
                 "No wireless link to read" if level is None else
                 ("%d%%, %s" % (round(level * 100), ("weak", "fair", "good", "strong")[bars]))),
                ("cloud" if route else "cloud_off", "Network",
                 "A route out of the printer's network" if route else
                 ("No route out of the printer's network" if route is False else "Not readable")),
                ("camera", "Camera", "Set up on the printer" if cam else
                 ("None set up on the printer" if cam is False else "Not read yet"))]
        yy = y + font(f["t"]).line + 12
        for icon, name, said in rows:
            cv.rrect(x, yy, w, 46, 12, self.inset_fill())
            icons.draw(cv, icon, x + 26, yy + 23, 24, self.c("text"))
            cv.text(x + 52, yy + 5, name, self.c("text"), f["b"])
            cv.text(x + 52, yy + 25, said, self.c("muted"), f["s"], maxw=w - 64)
            yy += 52
        by = self.h - 12 - 12 - 44
        if self.phone_url:
            self.st_pill(cv, x, by, 190, 44, "Phone link", "phone", None, icon="phone")
        self.st_pill(cv, x + w - 130, by, 130, 44, "Close", "close", None, "accent")

    def overlay_head(self, cv):
        f = self.fonts()
        idx = self.overlay_arg if isinstance(self.overlay_arg, int) else 0
        hd = next((d for d in self.state.get("heads") or [] if d.get("index") == idx),
                  {"index": idx})
        busy = self.state.get("state") in ("printing", "paused")
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Toolhead %d" % (idx + 1), self.c("text"), f["t"])
        col = rgb(hd["color"]) if hd.get("color") else self.c("track")
        empty = hd.get("loaded") is False
        size = 112
        turning = (hd.get("active") and self.state.get("state") == "printing") or not busy
        spool.draw(cv, x + 22 + size / 2, y + font(f["t"]).line + 12 + size / 2, size, col,
                   self.phase(3.0) if turning and self.motion() != "off" else 0.0, empty=empty,
                   flange=self.flange_colour())
        tx = x + size + 44
        lines = [("Material", hd.get("material") or ("Empty" if empty else "Not read")),
                 ("Colour", (self.colour_words(hd["color"])) if hd.get("color") else "Not read"),
                 ("Nozzle",
                  ("%s mm" % pretty_mm(hd.get("nozzle"))) if hd.get("nozzle") else "Not reported"),
                 ("Temperature", "%s / %s" %
                  (deg(hd.get("temp")), deg(self.target_of(heater_name(idx), hd))))]
        ly = y + font(f["t"]).line + 14
        for k, v in lines:
            cv.text(tx, ly, k, self.c("muted"), f["s"])
            cv.text(tx + 96, ly, v, self.c("text"), f["s"], maxw=w - (tx - x) - 100)
            ly += font(f["s"]).line + 8
        by = self.h - 12 - 12 - 44
        bw = (w - 3 * GAP) / 4
        self.st_pill(cv, x, by, bw, 44, "Feed", "feed", idx, enabled=not busy, fontname="body")
        self.st_pill(cv,
                     x + bw + GAP,
                     by,
                     bw,
                     44,
                     "Use",
                     "head_pick",
                     idx,
                     enabled=not busy and not hd.get("active"),
                     fontname="body")
        self.st_pill(cv,
                     x + 2 * (bw + GAP),
                     by,
                     bw,
                     44,
                     "Heat",
                     "adjust_open", ("nozzle", idx),
                     fontname="body")
        self.st_pill(
            cv, x + 3 * (bw + GAP), by, bw, 44, "Close", "close", None, "accent", fontname="body"
        )

    def colour_words(self, hexstr):
        from .ui import colour_name
        return "%s %s" % (colour_name(hexstr), hexstr)

    def overlay_busy(self, cv):
        f = self.fonts()
        job = self.busy
        if not job:
            self.overlay = None
            return
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, job["title"], self.c("text"), f["t"], maxw=w)
        end = job.get("ended") or self.clock()
        took = elapsed_words(end - job["started"])
        if job["done"] is None:
            words, colour = "Working for %s" % took, self.c("accent")
        elif job["done"]:
            words, colour = "Done in %s" % took, self.c("ok")
        else:
            words, colour = "The printer refused", self.c("bad")
        cx, cy = x + 44, y + font(f["t"]).line + 62
        col = rgb(job["colour"]) if job.get("colour") else self.c("accent")
        spool.draw(cv,
                   cx,
                   cy,
                   72,
                   col,
                   self.phase(1.6) if job["done"] is None and self.motion() != "off" else 0.0,
                   flange=self.flange_colour())
        cv.text(x + 100, cy - 24, words, colour, f["b"])
        steps = job.get("steps") or []
        if steps:
            cv.text(x + 100, cy + 2, steps, self.c("muted"), f["s"], maxw=w - 104)
        if job["done"] is False and job.get("said"):
            cv.paragraph(x, cy + 50, job["said"], self.c("bad"), w, f["s"], max_lines=3)
        elif job.get("note") and job["done"] is None:
            cv.paragraph(x, cy + 50, job["note"], self.c("muted"), w, f["s"], max_lines=3)
        self.st_pill(cv, x + w - 140, self.h - 30 - 54, 140, 44,
                     "Close" if job["done"] is not None else "Hide", "busy_close", None,
                     "accent" if job["done"] is not None else "normal")

    def overlay_move_warn(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, "A print is running", self.c("warn"), f["t"])
        cv.paragraph(x,
                     y + font(f["t"]).line + 10,
                     "Moving the head now can spoil the print. Move it anyway?",
                     self.c("text"),
                     w,
                     f["b"],
                     max_lines=3)
        by = self.h - 30 - 54
        self.st_pill(cv, x, by, 160, 44, "Cancel", "close", None)
        self.st_pill(cv, x + w - 180, by, 180, 44, "Move anyway", "move_ok", None, "danger")

    def overlay_no_unload(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, "Unloading", self.c("text"), f["t"])
        cv.paragraph(
            x,
            y + font(f["t"]).line + 10,
            "This printer lists no unload button of its own, so this screen does not guess a "
            "command. Snapmaker's screen has the unload steps.",
            self.c("text"),
            w,
            f["b"],
            max_lines=5)
        by = self.h - 30 - 54
        self.st_pill(cv, x, by, 140, 44, "Close", "close", None)
        self.st_pill(cv, x + w - 220, by, 220, 44, "Snapmaker's screen", "snapmaker_ask", None,
                     "accent")

    # -- Loading and Unloading ----------------------------------------------------------------------------------------
    def unload_macro(self):
        """(name, head setting or None) from the printer's own macros by the app's rule, or None when none is listed."""
        names = [n for n in (self.macros or {}) if "UNLOAD" in n]
        if not names:
            return None

        def rank(n):
            return (0 if n == "UNLOAD_FILAMENT" else
                    1 if "FILAMENT" in n else 2 if n == "UNLOAD" else 3)
        name = sorted(names, key=lambda n: (rank(n), n))[0]
        found = [
            p.upper() for p in re.findall(r"params\.(\w+)",
                                          self.macros.get(name) or "", re.IGNORECASE)
        ]
        return name, next((p for p in found if HEAD_PARAM.match(p)), None)

    def run_busy(self, title, script, note=None, wait=300, colour=None, steps=None):
        """Run a long script with a sheet that shows it working and says plainly what the printer answered."""
        job = {
            "title": title, "started": self.clock(), "done": None, "said": "", "note": note,
            "colour": colour, "steps": steps
        }
        self.busy = job
        self.overlay = "busy"

        def work():
            ok, said = self.client.gcode(script, wait=wait)
            with self.lock:
                job["done"] = bool(ok)
                job["said"] = said
                job["ended"] = self.clock()
                self.dirty = True
            self.say(("%s: done" % title) if ok else "Refused: " + said,
                     bad=not ok,
                     seconds=4 if ok else 8)
        self._async(work)

    def filament_go(self):
        picked = sorted(self.fil_sel or ())
        mode = self.fil_mode
        if not picked:
            return
        if self.state.get("state") in ("printing", "paused"):
            self.say("Not during a print", bad=True)
            return
        heads = self.state.get("heads") or []
        label = ", ".join("Toolhead %d" % (i + 1) for i in picked)
        if mode == "load":
            script = "\n".join("AUTO_FEEDING EXTRUDER=%d" % i for i in picked)
            first = next((h for h in heads if h.get("index") == picked[0]), {})
            self.run_busy("Loading", script, "The printer feeds each head by itself: %s." % label,
                          300, first.get("color"), label)
        else:
            macro = self.unload_macro()
            if not macro:
                self.overlay = "no_unload"
                return
            name, param = macro
            parts = []
            for i in picked:
                if param:
                    parts.append("%s %s=%d" % (name, param, i))
                else:
                    parts += ["T%d" % i, name]
            first = next((h for h in heads if h.get("index") == picked[0]), {})
            self.run_busy("Unloading", "\n".join(parts),
                          "Pull the filament out when the printer asks: %s." % label, 400,
                          first.get("color"), label)
        self.fil_mode, self.fil_sel = None, None

    def read_macros(self):
        def work():
            got = self.client.macros() if hasattr(self.client, "macros") else {}
            with self.lock:
                self.macros = got or {}
                self.dirty = True
        self._once("macros", work)

    # -- jogging and pushing filament -----------------------------------------------------------------------------------
    def jog(self, axis, sign, confirmed=False):
        s = self.state
        if (s.get("state") in ("printing", "paused") and self.move_ok_for != s.get("filename")
                and not confirmed):
            self.overlay, self.overlay_arg = "move_warn", (axis, sign)
            return
        if axis.lower() not in (s.get("homed") or ""):
            self.say("Home the printer first: tap the house", bad=True)
            return
        dist = sign * getattr(self, "move_step", 10)
        pos = s.get("pos")
        if axis == "Z" and pos and pos[2] + dist < 0:
            self.say("Z 0 is the plate: pick a smaller step", bad=True)
            return
        self.gcode("G91\nG1 %s%g F%d\nG90" % (axis, dist, JOG_SPEED[axis] * 60), "Moving %s %g mm" %
                   (axis, dist))

    def push(self, mm):
        s = self.state
        hd = self.active_head()
        sel = self.sel_head if self.sel_head is not None else (hd or {}).get("index")
        if s.get("state") in ("printing", "paused"):
            self.say("Pause the print first: extruding now would push filament into the print",
                     bad=True)
        elif not hd:
            self.say("No head is on the printer: attach one first", bad=True)
        elif sel != hd.get("index"):
            self.say("Attach Toolhead %d first" % (sel + 1), bad=True)
        elif (hd.get("temp") or 0) < MIN_EXTRUDE_C:
            self.say("Heat the head first: the printer won't extrude when it is cold", bad=True)
        else:
            self.gcode("M83\nG1 E%d F%d" % (mm, EXTRUDE_SPEED * 60),
                       ("Pushing %d mm" if mm > 0 else "Pulling back %d mm") % abs(mm))

    def adjust(self, arg, value):
        spec = self.adjust_spec(arg)
        value = int(max(spec["lo"], min(spec["hi"], value)))
        kind = spec["kind"]
        if kind in ("bed", "nozzle"):
            self.set_target(spec["heater"], value)
        elif kind == "speed":
            self.set_pending("speed", value / 100.0)
            self.gcode("M220 S%d" % value,
                       "Speed %d%%" % value,
                       on_fail=lambda: (self._pend or {}).pop("speed", None))
        else:
            self.set_pending("fan", value / 100.0)
            self.gcode("M107" if value == 0 else "M106 S%d" % round(value * 255 / 100.0),
                       "Fan off" if value == 0 else "Fan %d%%" % value,
                       on_fail=lambda: (self._pend or {}).pop("fan", None))

    # -- taps -----------------------------------------------------------------------------------------------------
    def act_stock(self, action, arg):
        """Returns True when the action was one of these. Only the stock layout uses most of them."""
        s = self.state
        if action == "back":
            if self.page == "settings" and self.settings_tab != "menu":
                # a Settings page goes back to the menu first
                self.act("settings_tab", self.settings_back())
            else:
                self.act("nav", "home")
        elif action == "tab":
            if arg != self.control_tab:
                keys = [k for k, _ in STOCK_TABS]
                if getattr(self, "transitions", True) and self.motion() == "on":
                    self._tab_from = keys.index(self.control_tab)
                    self._tab_at = self.anim_clock()
                else:
                    self._tab_from = None
                self._rise_at = self.anim_clock()
                self.control_tab = arg
        elif action == "open_heads":
            self._keep_tab = True            # the page opens on this tab, not on the first one
            try:
                self.act("nav", "controls")
            finally:
                self._keep_tab = False
            self.control_tab, self._tab_from = "heads", None
        elif action == "sel_head":
            self.sel_head = int(arg)
        elif action == "step":
            self.move_step = arg
        elif action == "jog":
            self.jog(arg[0], arg[1])
        elif action == "move_ok":
            self.move_ok_for = s.get("filename")
            self.overlay = None
            if isinstance(self.overlay_arg, tuple):
                self.jog(self.overlay_arg[0], self.overlay_arg[1], True)
        elif action == "extrude":
            self.push(int(arg))
        elif action == "adjust_open":
            self.overlay, self.overlay_arg = "adjust", arg
        elif action == "adj":
            self.adjust(arg[0], arg[1])
        elif action == "links_open":
            self.overlay = "links"
        elif action == "head_open":
            self.overlay, self.overlay_arg = "head", int(arg)
        elif action == "filament_open" and self.stocky():
            self.read_macros()
            self.act("nav", "filament")
        elif action == "fil_mode":
            self.fil_mode, self.fil_sel = arg, set()
            if arg == "unload":
                self.read_macros()
        elif action == "fil_pick":
            self.fil_sel = set(self.fil_sel or ())
            self.fil_sel ^= {int(arg)}
        elif action == "fil_go":
            self.filament_go()
        elif action == "busy_close":
            if self.busy and self.busy["done"] is not None:
                self.busy = None
            self.overlay = None
        elif action == "light" and self.stocky():
            # a second tap before the printer reports the first one switches it back, as a person expects
            want = not self.light_on()
            self.set_pending("light", 1.0 if want else 0.0)
            self._toggle_at = (self.anim_clock(), want)
            self.gcode("SET_LED LED=cavity_led WHITE=%d" % (1 if want else 0),
                       "Light on" if want else "Light off",
                       on_fail=lambda: (self._pend or {}).pop("light", None))
        else:
            return False
        self.dirty = True
        return True

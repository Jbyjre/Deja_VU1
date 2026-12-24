"""
The stock layout's shell: the status bar, the Home page and the animation rules.

Home follows the Snapmaker U1's own screen. Across the top: the toolhead badge with the nozzle's size and
temperature, the bed, the chamber, then the camera, the network and Wi-Fi. Below it a column of three square buttons
on the left, a card with the four filament circles, and a big card with a line of words and the Start button.

Everything moves only when a reading says something is happening: the heat shimmers while a heater climbs, a dot
circles the head that prints, the bar's light runs while a print runs. A still printer draws nothing new, so an idle
screen costs the printer nothing.
"""

import math
import time

from . import device, icons, phrases, vec
from .canvas import font, mix, rgb
from .ui_stock_pages import (GAP, MARGIN, TOP, back, deg, pretty_mm)
from .ui_live import LiveTwin
from .ui_style import nice_name

# The three square buttons on the left of Home: (icon, page it opens, name). Snapmaker's own screen has no labels on
# them; these follow the pages the stock screen has (its controls, its settings, its files).
HOME_TILES = (
    ("sliders", "controls", "Control"),
    ("hex", "settings", "Settings"),
    ("tray", "files", "Files"),
)
DEPTH = {"home": 0, "filament": 2}
FADE_SECONDS = 0.6
CAMERA_POLL_S = 60


class Stock(LiveTwin):
    # True when the printer has a camera set up, False when none, None not read yet
    camera = None
    read_route = staticmethod(device.has_route)
    _route_at = (-99.0, None)
    _chamber_log = None
    _cam_last = -999.0

    def release(self, x, y):
        p = self.pressed
        if p:
            self._tap = (p[0], p[1], self.anim_clock())
        super().release(x, y)

    def booting(self):
        was = getattr(self, "_was_booting", False)
        now = super().booting()
        if was and not now:
            # the start-up is over: Home's cards rise into place
            self._rise_at = self.anim_clock()
        self._was_booting = now
        return now

    # -- readings that are not in the poller's state --------------------------------------------------------------------
    def route(self):
        at, val = self._route_at
        now = self.anim_clock()
        if abs(now - at) >= 15:
            try:
                val = self.read_route()
            except Exception:       # a reader that fails shows nothing, never a wrong answer
                val = None
            self._route_at = (now, val)
        return val

    def tick(self, now):
        super().tick(now)
        if self.stocky() and self.state.get("connected") and now - self._cam_last > CAMERA_POLL_S:
            self._cam_last = now
            self._once("camera", self._read_camera)

    def _read_camera(self):
        rows = self.client.webcams() if hasattr(self.client, "webcams") else None
        with self.lock:
            self.camera = None if rows is None else any(r.get("enabled") for r in rows)
            self.dirty = True

    def note_chamber(self, state):
        """Keep the last minute and a half of chamber readings, to tell whether the chamber is warming up."""
        t = (state.get("chamber") or {}).get("temp")
        if t is None:
            return
        now = self.clock()
        self._chamber_log = [(a, b) for a, b in (self._chamber_log or []) if now - a < 90
                             ] + [(now, t)]

    def chamber_warming(self):
        log = self._chamber_log or []
        return len(log) >= 2 and log[-1][0] - log[0][0] >= 20 and log[-1][1] - log[0][1] >= 0.4

    # -- what moves -----------------------------------------------------------------------------------------------------
    def heating_any(self):
        s = self.state
        bed = s.get("bed") or {}
        if bed.get("target") and (bed.get("temp") or 0) < bed["target"] - 2:
            return True
        return any(
            h.get("target") and (h.get("temp") or 0) < h["target"] - 3
            for h in s.get("heads") or [])

    def fading(self):
        """True while one home line gives way to the next."""
        if (not self.stocky() or self.page != "home" or self.overlay
                or not self.settings.get("phrases")):
            return False
        if self.motion() == "off" or self.state.get("state") in ("printing", "paused"):
            return False
        return self.anim_clock() % phrases.PERIOD > phrases.PERIOD - FADE_SECONDS

    def stock_animating(self):
        if not self.stocky():
            return False
        if (self.tab_moving() or self.fading() or self.tapping() or self.rising() or self.gliding()
                or self.rolling()):
            return True
        at = getattr(self, "_toggle_at", None)
        if at and self.anim_clock() - at[0] < 0.3:
            return True
        if self.overlay in ("head", "busy") or self.page == "filament":
            return True
        if self.page == "home" and not self.overlay:
            return bool(self.heating_any() or self.state.get("state") == "printing"
                        or self.chamber_warming())
        return (self.page == "controls" and self.control_tab in ("control", "heads")
                and self.heating_any())

    def transitioning(self):
        return bool(super().transitioning()
                    or (self.stocky() and (self.tab_moving() or self.fading() or self.tapping()
                                           or self.rising() or self.gliding() or self.rolling())))

    # -- slides between pages: deeper slides in from the right, back slides in from the left ---------------------------
    def begin_slide(self, old, new):
        """A new page does not slide: its cards rise into place one after another (see rise)."""
        if not self.stocky():
            return super().begin_slide(old, new)
        if old != new:
            self._rise_at = self.anim_clock()

    # -- the bar across the top: the status of Home, or the header of every other page ------------------------------------
    def stock_bar(self, cv):
        if self.page == "home" or not self.state.get("connected"):
            self.stock_status(cv)
        else:
            self.stock_header(cv)

    def stock_status(self, cv):
        s = self.state
        cy = 31
        f = "body"
        fh = font(f).line
        warm, text, dim = self.c("warn"), self.c("text"), self.stock_dim()
        live = bool(s.get("connected"))
        # the printer has not answered for a few seconds: dim, so old numbers do not look new
        if s.get("stale"):
            warm = text = dim
        hd = self.active_head() if live else None
        moving = self.icon_mode() != "off"
        t = (hd or {}).get("temp")
        target = (hd or {}).get("target") or 0
        heating = bool(target) and t is not None and t < target - 3
        warm_down = t is not None and t >= 50 and not target
        nz_col = warm if (heating or warm_down) else (text if hd else dim)
        pulse = 0.5 - 0.5 * math.cos(self.phase(1.6) * 6.2832) if (heating and moving) else 0.0
        badge = mix(nz_col, text, pulse * 0.6) if heating else nz_col
        icons.draw(cv, "badge", 26, cy, 28, badge)
        cv.text_center(26, cy - font("small").line // 2 - 1,
                       str(hd["index"] + 1) if hd else "-", badge, "small")
        size = pretty_mm((hd or {}).get("nozzle"))
        word = ("%s | %s" % (size, deg(t))) if size and t is not None else deg(t)
        end = 46 + self.roll(cv, "st_nozzle", 46, cy - fh // 2, word, nz_col, f)
        icons.draw(cv, "chev_down", end + 12, cy, 16, nz_col if hd else dim)
        if live:
            self.hits.append((0, 0, end + 26, TOP, "open_heads", None))
        # the bed
        bed = s.get("bed") or {}
        bt, btar = bed.get("temp"), bed.get("target") or 0
        bed_heat = bool(btar) and bt is not None and bt < btar - 2
        bed_col = (warm if (bed_heat or (bt is not None and bt >= 50 and not btar)) else
                   (text if live else dim))
        bx = end + 30
        icons.draw(cv, "bed", bx + 12, cy, 26, bed_col,
                   self.phase(1.5) if bed_heat and moving else 0.0)
        bend = bx + 28 + self.roll(cv, "st_bed", bx + 28, cy - fh // 2, deg(bt), bed_col, f)
        if live:
            self.hits.append((bx - 6, 0, bend - bx + 12, TOP, "adjust_open", "bed"))
        # the chamber
        ch = s.get("chamber")
        right = 0
        if ch and ch.get("temp") is not None:
            warming = self.chamber_warming()
            col = warm if warming else text
            cx0 = bend + 22
            icons.draw(cv, "chamber", cx0 + 12, cy, 26, col,
                       self.phase(1.8) if warming and moving else 0.0)
            right = cx0 + 28 + self.roll(cv, "st_chamber", cx0 + 28, cy - fh // 2, deg(ch["temp"]),
                                         col, f)
            if live:
                self.hits.append((cx0 - 6, 0, right - cx0 + 12, TOP, "temps_open", None))
        # the camera, the network and Wi-Fi, from the right
        level = self.wifi() if live else None
        bars = (None if level is None else
                (0 if level < 0.12 else 1 if level < 0.4 else 2 if level < 0.7 else 3))
        wx = self.w - 26
        if bars is None:
            icons.draw(cv, "wifi3", wx, cy, 26, dim)
        else:
            col = text if bars >= 2 else warm
            name = "wifi%d" % bars
            icons.draw(
                cv, name, wx, cy, 26, col,
                self.phase(2.6)
                if bars and moving and self.state.get("state") == "printing" else 0.0)
        route = self.route() if live else None
        cx = wx - 40
        icons.draw(cv, "cloud_off" if route is False else "cloud", cx, cy, 26,
                   dim if route is None else (warm if route is False else text))
        camx = cx - 40
        cam = self.camera
        icons.draw(cv, "camera", camx, cy, 26, text if cam else dim)
        if live:
            self.hits.append((camx - 20, 0, self.w - camx + 20, TOP, "links_open", None))

    # -- Home ---------------------------------------------------------------------------------------------------------
    def home_stock(self, cv, x, y, w, h, busy):
        top, bot = y + 4, y + h - 6
        lw = 104
        heights = (80, 76, 76)
        gy = top
        lift = self.rise(0)
        for (icon, target, _name), th in zip(HOME_TILES, heights):
            self.st_card(cv, MARGIN, gy + lift, lw, th, "nav", target)
            on = self.pressed_on("nav", target)
            icons.draw(cv, icon, MARGIN + lw / 2, gy + lift + th / 2, 34,
                       self.c("accent") if on else self.c("text"))
            if target == "settings" and self.state.get("problems"):
                cv.disc(MARGIN + lw - 14, gy + lift + 14, 4.5, self.c("bad"))
            gy += th + GAP
        rx = MARGIN + lw + GAP
        rw = self.w - MARGIN - rx
        self.filament_card(cv, rx, top + self.rise(1), rw, 80)
        self.greeting_card(cv, rx, top + 88 + self.rise(2), rw, bot - top - 88, busy)

    def filament_card(self, cv, x, y, w, h):
        s = self.state
        self.st_card(cv, x, y, w, h, "filament_open", None)
        heads = s.get("heads") or []
        n = 4
        cw = w / n
        printing = s.get("state") == "printing"
        for i in range(n):
            hd = next((d for d in heads if d.get("index") == i), None)
            mid = x + cw * (i + 0.5)
            empty = hd is None or hd.get("loaded") is False or not hd.get("color")
            mat = (hd or {}).get("material") or ("-" if empty else "")
            cv.text_center(mid,
                           y + 8,
                           mat,
                           self.c("text") if not empty else self.c("muted"),
                           "body",
                           maxw=cw - 8)
            cy, r = y + 54, 16
            if hd and hd.get("target") and (hd.get("temp") or 0) < hd["target"] - 3:
                # heating: a ring fills clockwise as the head nears its temperature (the reading, not a pulse)
                frac = max(0.03, min(1.0,
                                     ((hd.get("temp") or 0) - 25) / max(1.0, hd["target"] - 25)))
                self.soft_ring(cv, mid, cy, r + 4, 2,
                               mix(self.surface_colour(), self.c("text"), 0.16))
                self.soft_arc(cv, mid, cy, r + 4, 2.4, frac, self.c("warn"))
            elif hd and hd.get("active"):
                self.soft_ring(cv, mid, cy, r + 4, 2, self.c("accent"))
            if empty:
                cv.disc(mid, cy, r, mix(self.surface_colour(), self.c("text"), 0.12))
                cv.disc(mid, cy, r - 2, self.surface_colour())
                num = self.c("muted")
            else:
                col = rgb(hd["color"])
                self.dot(cv, mid, cy, r, col)
                num = self.on_colour(col)
            cv.text_center(mid, cy - font("small").line // 2 - 1, str(i + 1), num, "small")
            if hd and hd.get("active") and printing and self.motion() != "off":
                a = self.phase(2.4) * 6.2832
                self.soft_dot(cv, mid + math.cos(a) * (r + 4), cy + math.sin(a) * (r + 4), 2.6,
                              self.c("accent"))

    def fun_fade(self, kind):
        """(this line, the next, how far across, 0 to 1) so a home line fades into the next one."""
        lines = ({"idle": phrases.IDLE, "printing": phrases.PRINTING, "done": phrases.DONE
                  }.get(kind) or phrases.IDLE)
        now = self.anim_clock()
        k = int(now // phrases.PERIOD)
        into = now % phrases.PERIOD - (phrases.PERIOD - FADE_SECONDS)
        fade = max(0.0, min(1.0, into / FADE_SECONDS)) if self.motion() != "off" else 0.0
        return lines[k % len(lines)], lines[(k + 1) % len(lines)], fade

    def greeting_card(self, cv, x, y, w, h, busy):
        s = self.state
        self.st_card(cv, x, y, w, h)
        pad = 16
        inner = w - 2 * pad
        card = self.surface_colour()
        if busy:
            self.job_card(cv, x, y, w, h)
            return
        done = s.get("state") == "complete"
        f = self.fonts()["t"]
        by = y + h - 14 - 48
        if self.settings.get("phrases"):
            a, b, fade = self.fun_fade("done" if done else "idle")
            lines = len(font(f).wrap(a, inner)[:2])
            # a line sliding out stays inside the card
            cv.set_clip(x + 4, y + 4, w - 8, 2 * font(f).line + 20)
            cv.paragraph(x + pad,
                         y + 14 - int(fade * 14),
                         a,
                         mix(self.c("text"), card, fade),
                         inner,
                         f,
                         max_lines=2)
            if fade:
                cv.paragraph(x + pad,
                             y + 14 + int((1 - fade) * 14),
                             b,
                             mix(card, self.c("text"), fade),
                             inner,
                             f,
                             max_lines=2)
            cv.set_clip()
        else:
            lines = 1
            cv.text(x + pad,
                    y + 14,
                    "Print finished" if done else
                    ("Needs a look" if s.get("state") == "error" else "Ready to print"),
                    self.c("text"),
                    f,
                    maxw=inner)
        # what goes under the line takes the room that is left above the round buttons: two lines of it, or one
        sy = y + 14 + lines * font(f).line + 8
        room = by - 6 - sy
        sub = max(1, min(2, int(room // (font("small").line + 2))))
        last = nice_name(s.get("filename") or "")
        if self.hint():
            self.draw_hint(cv, x + pad, sy, inner, "small", lines=sub)
        elif self.note():
            self.draw_note(cv, x + pad, sy, min(inner, 260))
        elif last:
            cv.text(x + pad, sy, "Last: " + last, self.c("muted"), "small", maxw=inner)
        # two small round buttons, then the one big pill
        light_on = self.light_on()
        self.round_small(cv, x + pad + 22, by + 24, 22, "bulb", "light", None, light_on)
        if self.phone_url:
            self.round_small(cv, x + pad + 22 + 54, by + 24, 22, "phone", "phone", None, False)
        self.st_pill(cv,
                     x + w - pad - 124,
                     by,
                     124,
                     48,
                     "Start",
                     "nav",
                     "files",
                     "accent",
                     fontname=self.fonts()["t"])
        left_edge = x + pad + 22 + 54 + 22 + (54 if not self.phone_url else 0)
        mid = (left_edge + x + w - pad - 124) / 2.0
        if mid - left_edge > 40:                  # the time, rolling over when a minute passes
            self.roll(cv, "clock", mid, by + 24 - font(self.fonts()["t"]).line // 2,
                      self.clock_text(), self.c("muted"),
                      self.fonts()["t"], "center")

    def clock_text(self):
        return time.strftime("%H:%M", time.localtime(self.clock()))

    def round_small(self, cv, cx, cy, r, icon, action, arg, on):
        pressed = self.pressed_on(action, arg)
        fill = mix(self.surface_colour(), self.c("text"), 0.18 if pressed else 0.09)
        cv.disc(cx, cy, r, fill)
        icons.draw(cv, icon, cx, cy, int(r * 0.95), self.c("accent") if on else self.c("text"),
                   self.phase(2.4) if on and self.icon_mode() != "off" and icon == "bulb" else 0.0)
        self.hits.append((int(cx - r), int(cy - r), int(2 * r), int(2 * r), action, arg))

    def job_card(self, cv, x, y, w, h):
        from .ui import duration_words
        s = self.state
        pad = 16
        inner = w - 2 * pad
        paused = s.get("state") == "paused"
        left, done_at, layer = self._job_lines()
        f = self.fonts()
        name = nice_name(s.get("filename") or "") or "Print"
        cv.text(
            x + pad, y + 10, name, self.c("warn") if paused else self.c("text"), f["t"], maxw=inner
        )
        frac = s.get("progress", 0)
        pct = "%d%%" % round(frac * 100)
        self.roll(cv, "job_pct", x + pad, y + 36, pct, self.c("text"), f["x"])
        rx = x + w - pad
        self.roll(cv, "job_left", rx, y + 38,
                  ("about %s left" % duration_words(left)) if left else "%s so far"
                  % duration_words(s.get("duration") or 0), self.c("text"), f["b"], "right")
        if done_at:
            self.roll(cv, "job_done", rx, y + 38 + font(f["b"]).line + 1, "Done at %s" % done_at,
                      self.c("muted"), f["s"], "right")
        by = max(y + 82, y + 62 + font(f["s"]).line + 6)
        bw = inner
        cv.rrect(x + pad, by, bw, 8, 4, self.c("track"))
        fill = int(round(bw * frac))
        if fill >= 8:
            col = self.c("warn") if paused else self.c("accent")
            cv.rrect(x + pad, by, fill, 8, 4, col)
            if not paused and self.motion() != "off" and fill > 12:
                # slanted stripes run along the filled part while the print runs: flat, and always moving
                stripe, pitch = mix(col, (255, 255, 255), 0.22), 18
                lo, hi = x + pad + 3, x + pad + fill - 3
                shift = int(self.phase(1.0) * pitch)
                for sx in range(x + pad - pitch + shift, hi, pitch):
                    for row in range(8):
                        x0 = max(lo, sx + (7 - row))
                        x1 = min(hi, sx + (7 - row) + 7)
                        if x1 > x0:
                            cv.fill(x0, by + row, x1 - x0, 1, stripe)
        if self.hint():
            self.draw_hint(cv, x + pad, by + 12, inner, "small", lines=1)
        elif self.note():
            self.draw_note(cv, x + pad, by + 10, min(inner, 260))
        else:
            line = self.fun_line("printing", layer or s.get("message"))
            if line:
                cv.text(x + pad, by + 12, line, self.c("muted"), "small", maxw=inner)
        py = y + h - 6 - 36
        label = "Resume" if paused else "Pause"
        self.st_pill(cv,
                     x + pad,
                     py,
                     140,
                     36,
                     label,
                     label.lower(),
                     None,
                     "accent" if paused else "normal",
                     icon="play" if paused else "pause",
                     fontname="body")
        self.st_pill(
            cv, x + pad + 148, py, 96, 36, "Stop", "cancel_ask", None, "danger", fontname="body"
        )

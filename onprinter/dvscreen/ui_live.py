"""
The live twin on the printer's own screen: the machine drawn in 3D, its head where the printer's head is and the print
growing where the print really is (live.py, gtrack.py).

Two ways to see it:
- the Live twin: a print has run for a while with no touch (Settings, Screen: Live twin after) and the screen switches to
  the machine. A touch brings the usual screen back, and so does a pause, a problem or the end of the print;
- the Twin look, whose Home is the machine, always.

The file being printed is read in the background the first time either is wanted; until it is read, the head moves and
the part waits. The printer is asked four times a second while the machine shows.
"""

import os

from . import gtrack, live
from .canvas import font, mix, rgb
from .ui_stock_pages import GAP, MARGIN, TOP
from .ui_style import nice_name
from .ui_timer import TimerHome

LIVE_FRAME_S = 0.125                   # eight pictures a second while the head moves
SIDE_W = 142                           # the column beside the machine on the full-screen view
HOME_W = 262                           # the machine's window on the Twin look's Home
SCENE = (14, 15, 17)
INK, DIM = (236, 238, 240), (150, 154, 160)
ANGLES = {"corner": "Corner", "front": "Front", "side": "Side"}


class LiveTwin(TimerHome):
    # -- the file and the picture -----------------------------------------------------------------------------------
    def track_for(self):
        """The toolpath of the file being printed: read in the background the first time it is asked for, dropped when no
        print runs. None when there is no print or the file is not in the printer's folder."""
        s = self.state
        name = s.get("filename")
        if s.get("state") not in ("printing", "paused") or not name:
            if self.track is not None:
                self.track.stop.set()
            self.track, self.track_file = None, None
            return None
        if name != self.track_file:
            if self.track is not None:
                self.track.stop.set()
            self.track_file = name
            base = os.path.abspath(self.gcode_dir)
            path = os.path.abspath(os.path.join(base, name))
            self.track = gtrack.Track(path).start() if path.startswith(base + os.sep) else None
        return self.track

    def live_picture(self, cv, x, y, w, h):
        """Draw the machine into the box (x, y, w, h) and return the renderer. One renderer per box size."""
        order = getattr(cv, "order", "bgrx")
        key = (w, h, order)
        lv = self.lives.get(key)
        if lv is None:
            lv = self.lives[key] = live.Live(w, h, self.settings.get("live_view"), order)
        view = self.settings.get("live_view")
        if view in live.VIEWS and view != lv.view:
            lv.set_view(view)
        now = self.anim_clock()
        lv.feed(self.state, self.track_for(), now)
        cv.blit_canvas(lv.render(now), x, y)
        return lv

    def live_showing(self):
        """True while a machine is on screen."""
        if self.overlay == "live":
            return True
        return bool(self.layout == "twin" and self.page == "home" and not self.overlay and self.state.get("connected"))

    def live_moving(self):
        """True while the picture changes: the full-screen view always, the Twin look's Home during a print."""
        if self.overlay == "live":
            return True
        return self.live_showing() and self.state.get("state") in ("printing", "paused")

    def wants_fast(self):
        """The main loop asks for four readings a second while this is true."""
        return self.live_moving()

    # -- the full-screen view ---------------------------------------------------------------------------------------
    def live_tick(self):
        s = self.state
        printing = s.get("connected") and s.get("state") == "printing"
        if self.overlay == "live":
            if not printing:                    # a pause, a finish or a problem hands the screen back
                self.overlay = None
                self.dirty = True
            return
        minutes = self.settings.get("live_minutes")
        minutes = 2 if minutes is None else minutes
        if not (printing and minutes) or self.overlay or self.glance or self.booting() or s.get("stale"):
            return
        if self.anim_clock() - self.touched_at >= minutes * 60:
            self.overlay = "live"
            self.dirty = True

    def tick(self, now):
        super().tick(now)
        self.live_tick()

    def overlay_live(self, cv):
        cv.fill(0, 0, self.w, self.h, SCENE)
        side = SIDE_W
        self.hits = [(0, 0, self.w, self.h, "live_stop", None)]
        self.live_picture(cv, 0, 0, self.w - side, self.h)
        self.live_side(cv, self.w - side, side)
        self.angle_pill(cv, 8, 8)

    def angle_pill(self, cv, x, y, w=86, h=28):
        pressed = self.pressed_on("live_view", None)
        cv.rrect(x, y, w, h, h // 2, mix(SCENE, INK, 0.22 if pressed else 0.12))
        cv.text_center(x + w / 2.0, y + (h - font("small").line) // 2,
                       ANGLES.get(self.settings.get("live_view"), "Corner"), INK, "small")
        self.hits.append((x, y, w, h, "live_view", None))

    def live_side(self, cv, x0, w):
        """The column beside the machine: how far, how long, which layer, how hot. Everything comes from the printer."""
        s = self.state
        stale = bool(s.get("stale"))
        ink = DIM if stale else INK
        px, pw = x0 + 8, w - 16
        frac = max(0.0, min(1.0, s.get("progress") or 0.0))
        y = 16
        self.roll(cv, "lv_pct", px, y, "%d%%" % round(frac * 100), ink, "huge")
        y += font("huge").line + 6
        cv.rrect(px, y, pw, 6, 3, mix(SCENE, INK, 0.14))
        if frac > 0:
            cv.rrect(px, y, max(6, int(pw * frac)), 6, 3, self.c("accent"))
        y += 18
        left, done_at, layer = self._job_lines()
        mins = int(round((left or 0) / 60.0))
        text = ("%d:%02d left" % (mins // 60, mins % 60)) if left else "Starting"
        self.roll(cv, "lv_left", px, y, text, ink, self.fonts()["t"])
        y += font(self.fonts()["t"]).line + 2
        if done_at:
            cv.text(px, y, "Done at " + done_at, DIM, "small", maxw=pw)
            y += font("small").line + 4
        if layer:
            cv.text(px, y, layer, DIM, "small", maxw=pw)
            y += font("small").line + 4
        for label, reading in (("Nozzle", self.active_head_temp()), ("Bed", (s.get("bed") or {}).get("temp"))):
            if reading is not None:
                cv.text(px, y, "%s %d\u00b0" % (label, round(reading)), DIM, "small", maxw=pw)
                y += font("small").line + 2
        tr = self.track
        note = None
        if stale:
            note = "No answer: this may be old"
        elif tr is None:
            note = "File not found: head only"
        elif tr.failed:
            note = "Head only: " + tr.failed.lower().rstrip(".")
        elif not tr.done:
            note = "Reading the file %d%%" % tr.percent()
        if note:
            cv.text(px, self.h - 46 - font("small").line, note, self.c("warn"), "small", maxw=pw)
        cv.text(px, self.h - 16 - font("small").line + 2, "Tap to go back", DIM, "small", maxw=pw)

    def active_head_temp(self):
        for h in self.state.get("heads") or []:
            if h.get("active"):
                return h.get("temp")
        return None

    # -- the Twin look's Home -----------------------------------------------------------------------------------------
    def home_twin(self, cv, x, y, w, h, busy):
        s = self.state
        vw = HOME_W
        cv.set_clip(0, y, vw, h)
        self.live_picture(cv, 0, y, vw, h)
        cv.set_clip()
        self.angle_pill(cv, 8, y + 8)
        rx = vw + GAP
        rw = self.w - MARGIN - rx
        top = y + 4
        card_h = 118
        self.st_card(cv, rx, top + self.rise(0, 30), rw, card_h)
        ink = self.c("muted") if s.get("stale") else self.c("text")
        if busy:
            frac = max(0.0, min(1.0, s.get("progress") or 0.0))
            self.roll(cv, "tw_pct", rx + 14, top + 10, "%d%%" % round(frac * 100), ink, "huge")
            by = top + 10 + font("huge").line + 6
            cv.rrect(rx + 14, by, rw - 28, 6, 3, self.c("track"))
            if frac > 0:
                cv.rrect(rx + 14, by, max(6, int((rw - 28) * frac)), 6, 3,
                         self.c("warn") if s.get("state") == "paused" else self.c("accent"))
            left, done_at, _layer = self._job_lines()
            mins = int(round((left or 0) / 60.0))
            text = ("%d:%02d left" % (mins // 60, mins % 60)) if left else "Starting"
            self.roll(cv, "tw_left", rx + 14, by + 12, text, ink, self.fonts()["b"])
        else:
            self.roll(cv, "tw_clock", rx + 14, top + 12, self.clock_text(), ink, "huge")
            done = s.get("state") == "complete"
            cv.text(rx + 14, top + 12 + font("huge").line + 6,
                    "Print finished" if done else ("Needs a look" if s.get("state") == "error" else "Ready"),
                    self.c("ok") if not s.get("problems") else self.c("bad"), self.fonts()["b"])
        fy = top + card_h + GAP
        fh = 64
        self.st_card(cv, rx, fy + self.rise(1, 30), rw, fh, "filament_open", None)
        heads = s.get("heads") or []
        step = (rw - 20) / 4.0
        for i in range(4):
            hd = next((d for d in heads if d.get("index") == i), None)
            mid = rx + 10 + step * (i + 0.5)
            cy = fy + 24
            if hd is None or hd.get("loaded") is False or not hd.get("color"):
                cv.disc(mid, cy, 12, mix(self.surface_colour(), self.c("text"), 0.12))
                cv.disc(mid, cy, 10, self.surface_colour())
                num = self.c("muted")
            else:
                col = rgb(hd["color"])
                self.dot(cv, mid, cy, 12, col)
                num = self.on_colour(col)
            cv.text_center(mid, cy - font("small").line // 2 - 1, str(i + 1), num, "small")
            if hd and hd.get("active"):
                self.soft_ring(cv, mid, cy, 15, 2, self.c("accent"))
            cv.text_center(mid, cy + 18, (hd or {}).get("material") or "-", self.c("muted"), "small", maxw=int(step) - 2)
        by = y + h - 8 - 40
        if busy:
            paused = s.get("state") == "paused"
            label = "Resume" if paused else "Pause"
            bw = (rw - 6) / 2.0
            self.st_pill(cv, rx, by, bw, 40, label, label.lower(), None, "accent" if paused else "normal", fontname="body")
            self.st_pill(cv, rx + bw + 6, by, bw, 40, "Stop", "cancel_ask", None, "danger", fontname="body")
        else:
            self.st_pill(cv, rx, by, rw, 40, "Start a print", "nav", "files", "accent", fontname="body")

    # -- taps -------------------------------------------------------------------------------------------------------
    def live_act(self, action, arg):
        if action == "live_stop":
            self.overlay = None
            self.touched_at = self.anim_clock()
            return True
        if action == "live_view":
            order = list(live.VIEW_ORDER)
            cur = self.settings.get("live_view")
            nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else order[0]
            self.settings.set("live_view", nxt)
            return True
        if action == "live_after":
            self.settings.set("live_minutes", int(arg))
            return True
        return False

    def act_stock(self, action, arg):
        return self.live_act(action, arg) or super().act_stock(action, arg)

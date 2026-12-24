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
from .ui_inbox import Inbox

LIVE_FRAME_S = 0.125                   # eight pictures a second while the head moves
SIDE_W = 142                           # the column beside the machine on the full-screen view
HOME_W = 262                           # the machine's window on the Twin look's Home
SCENE = (14, 15, 17)
SPIN_PX = 10                           # a finger moving less than this is a tap
# the strip along the machine's right edge for looking back through the layers
SLIDER_W = 30
# a layer left chosen this long with no touch goes back to following the print
SCRUB_BACK_S = 30.0
INK, DIM = (236, 238, 240), (150, 154, 160)
ANGLES = {"corner": "Corner", "front": "Front", "side": "Side", "top": "Top"}


class LiveTwin(Inbox):
    # the layer chosen on the slider (1 is the first), or None while following the print
    scrub = None
    scrub_at = 0.0                     # when a finger last chose one
    scrub_drag = False                 # a finger is on the slider now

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
        view = self.settings.get("live_view")
        view = view if view in live.VIEWS else "corner"
        style = self.settings.get("live_style")
        style = style if style in live.STYLES else "open"
        lv = self.lives.get(key)
        if lv is None:
            lv = self.lives[key] = live.Live(w, h, view, order, style)
        lv.set_style(style)
        tr = self.track_for()
        lv.set_cut(
            tr.layer_end(self.scrub) if self.scrub is not None and self.overlay == "live"
            and tr is not None and tr.ready() else None)
        now = self.anim_clock()
        if self.settings.get("live_spin") and self.spin_from is None and self._spin_at is not None:
            self.turn[0] = (self.turn[0] + live.AUTO_RATE
                            * min(0.5, max(0.0, now - self._spin_at))) % (2 * 3.141592653589793)
        self._spin_at = now
        lv.look(view, self.turn[0], self.turn[1])
        lv.feed(self.state, tr, now)
        cv.blit_canvas(lv.render(now), x, y)
        return lv

    def live_showing(self):
        """True while a machine is on screen."""
        if self.overlay == "live":
            return True
        return bool(self.layout == "twin" and self.page == "home" and not self.overlay
                    and self.state.get("connected"))

    def live_busy(self):
        """True while the machine on screen has a print to follow, so the printer is asked four times a second."""
        if self.overlay == "live":
            return True
        return self.live_showing() and self.state.get("state") in ("printing", "paused")

    def live_moving(self):
        """True while the picture changes by itself: a print is followed, or Spin is on."""
        return self.live_busy() or bool(self.live_showing() and self.settings.get("live_spin"))

    def wants_fast(self):
        """The main loop asks for four readings a second while this is true."""
        return self.live_busy()

    def live_area(self):
        """(x0, y0, x1, y1) of the machine on screen, or None."""
        if self.overlay == "live":
            return 0, 0, self.w - SIDE_W, self.h
        if self.live_showing():
            return 0, TOP, HOME_W, self.h
        return None

    # -- the layer slider (full-screen view) ------------------------------------------------------------------------
    def scrub_layers(self):
        """How many layers the slider spans, or 0 when it has nothing to show: no print, or the file is not read yet."""
        tr = self.track
        if (self.overlay != "live" or self.state.get("state") not in ("printing", "paused")
                or tr is None or not tr.ready()):
            return 0
        n = tr.layers()
        return n if n >= 2 else 0

    def slider_box(self):
        """(x, y, w, h) of the strip: along the machine's right edge, under the buttons."""
        return self.w - SIDE_W - SLIDER_W - 8, 46, SLIDER_W, self.h - 46 - 14

    def on_slider(self, x, y):
        if not self.scrub_layers():
            return False
        bx, by, bw, bh = self.slider_box()
        return bx - 8 <= x < bx + bw + 8 and by - 8 <= y < by + bh + 8

    def scene_accent(self):
        """The look's accent, lightened so it reads on the machine's dark scene in every look (Daylight's is deep green)."""
        return mix(self.c("accent"), (255, 255, 255), 0.45)

    def live_layer_now(self, n):
        """The layer the print is on (1 to n): the printer's own count when it fits the file, else how far along it is."""
        layer, layers = self.state.get("layer"), self.state.get("layers")
        if isinstance(layer, int) and isinstance(layers, int) and layers > 0:
            return max(1, min(n, int(round(layer * n / float(layers)))))
        return max(1, min(n, 1 + int((self.state.get("progress") or 0.0) * (n - 1))))

    def scrub_to(self, y):
        """Put the slider where a finger is: the top of the strip is the last layer, the bottom the first."""
        n = self.scrub_layers()
        if not n:
            return
        _bx, by, _bw, bh = self.slider_box()
        top, span = by + 12, bh - 24                   # the thumb's centre travels between these
        f = max(0.0, min(1.0, 1.0 - (y - top) / float(span)))
        self.scrub = 1 + int(round(f * (n - 1)))
        self.scrub_at = self.anim_clock()
        self.dirty = True

    def layer_slider(self, cv):
        """The strip with a thumb: where the print is now, and where a finger has put it to look back. Drawn only when
        the file is read, so it never promises layers the screen does not have."""
        n = self.scrub_layers()
        if not n:
            return
        bx, by, bw, bh = self.slider_box()
        top, span = by + 12, bh - 24
        cx = bx + bw // 2
        now_layer = self.live_layer_now(n)
        shown = self.scrub if self.scrub is not None else now_layer

        def at(layer):
            return int(top + span * (1.0 - (layer - 1) / float(max(1, n - 1))))
        cv.rrect(cx - 3, by, 6, bh, 3, mix(SCENE, INK, 0.16))
        ny = at(now_layer)
        # how far the print has come
        cv.rrect(cx - 3, ny, 6, by + bh - ny, 3, mix(SCENE, self.c("accent"), 0.6))
        grab = self.scrub is not None
        ty = at(shown)
        cv.rrect(bx, ty - 12, bw, 24, 12, self.scene_accent() if grab else mix(SCENE, INK, 0.5))
        cv.text_center(cx, ty - font("small").line // 2, str(shown), SCENE, "small")
        self.hits.append((bx - 8, by - 8, bw + 16, bh + 16, "live_layer", None))

    def touch_event(self, kind, x, y):
        """A finger on the machine turns it: left and right turn it round, up and down tip it. A tap does not. A finger
        on the strip beside it looks back through the layers instead."""
        super().touch_event(kind, x, y)
        if kind == "down" and self.on_slider(x, y):
            self.scrub_drag, self.spin_from = True, None
            self.scrub_to(y)
            return
        if self.scrub_drag:
            if kind == "move":
                self.pressed = None
                self.scrub_to(y)
            elif kind == "up":
                self.scrub_drag = False
                self.scrub_at = self.anim_clock()
            return
        area = self.live_area()
        if kind == "down":
            inside = area and area[0] <= x < area[2] and area[1] <= y < area[3]
            self.spin_from = (x, y, self.turn[0], self.turn[1], False) if inside else None
        elif kind == "move" and self.spin_from:
            sx, sy, yaw0, pitch0, turning = self.spin_from
            if turning or abs(x - sx) > SPIN_PX or abs(y - sy) > SPIN_PX:
                self.spin_from = (sx, sy, yaw0, pitch0, True)
                self.turn = [
                    yaw0 + (x - sx) * 0.012,
                    max(-1.3, min(1.3, pitch0 + (y - sy) * 0.008))
                ]
                self.pressed = None
                self.dirty = True
        elif kind == "up":
            self.spin_from = None

    # -- the full-screen view ---------------------------------------------------------------------------------------
    def live_tick(self):
        s = self.state
        printing = s.get("connected") and s.get("state") == "printing"
        if self.scrub is not None:
            # A look back lasts while a finger is on it. Left alone, or with no layers to look at, the view goes back to
            # following the print, so the Live twin is never left showing an old layer.
            if self.overlay != "live" or not self.scrub_layers():
                self.scrub, self.scrub_drag = None, False
            elif not self.scrub_drag and self.anim_clock() - self.scrub_at >= SCRUB_BACK_S:
                self.scrub = None
                self.dirty = True
        if self.overlay == "live":
            # a pause, a finish or a problem hands the screen back
            if not printing:
                self.overlay = None
                self.dirty = True
            return
        minutes = self.settings.get("live_minutes")
        minutes = 2 if minutes is None else minutes
        if (not (printing and minutes) or self.overlay or self.glance or self.booting()
                or s.get("stale")):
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
        if self.scrub is not None and self.scrub_layers():
            self.pill(cv, 230, 8, 58, "Live", "live_follow", True)
        self.layer_slider(cv)

    def pill(self, cv, x, y, w, label, action, on=False, h=28, arg=None):
        pressed = self.pressed_on(action, arg)
        cv.rrect(x, y, w, h, h // 2, mix(SCENE, INK, 0.28 if pressed or on else 0.12))
        cv.text_center(x + w / 2.0, y + (h - font("small").line) // 2, label, INK, "small")
        self.hits.append((x, y, w, h, action, arg))

    def angle_pill(self, cv, x, y):
        """The three buttons over the machine: its angle, its style and Spin."""
        names = ANGLES
        view = self.settings.get("live_view")
        style = self.settings.get("live_style")
        self.pill(cv, x, y, 72, names.get(view, "Corner"), "live_view")
        self.pill(cv, x + 78, y, 80, {"open": "Open", "case": "Case",
                                      "drawing": "Drawing"}.get(style, "Open"), "live_style")
        self.pill(cv, x + 164, y, 52, "Spin", "live_spin", bool(self.settings.get("live_spin")))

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
        if self.scrub is not None and self.scrub_layers():
            cv.text(px,
                    y,
                    "Layer %d of %d" % (self.scrub, self.scrub_layers()),
                    self.scene_accent(),
                    "small",
                    maxw=pw)
            y += font("small").line + 2
            cv.text(px, y, "Tap Live to follow", DIM, "small", maxw=pw)
            y += font("small").line + 4
        elif layer:
            cv.text(px, y, layer, DIM, "small", maxw=pw)
            y += font("small").line + 4
        for label, reading in (
            ("Nozzle", self.active_head_temp()),
            ("Bed", (s.get("bed") or {}).get("temp")),
        ):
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
        self.pill(cv, 8, y + h - 8 - 40, 88, "Settings", "nav", h=40, arg="settings")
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
            cv.text(
                rx + 14, top + 12 + font("huge").line + 6, "Print finished" if done else
                ("Needs a look" if s.get("state") == "error" else "Ready"),
                self.c("ok") if not s.get("problems") else self.c("bad"),
                self.fonts()["b"])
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
            cv.text_center(mid,
                           cy + 18, (hd or {}).get("material") or "-",
                           self.c("muted"),
                           "small",
                           maxw=int(step) - 2)
        by = y + h - 8 - 40
        if busy:
            paused = s.get("state") == "paused"
            label = "Resume" if paused else "Pause"
            bw = (rw - 6) / 2.0
            self.st_pill(cv,
                         rx,
                         by,
                         bw,
                         40,
                         label,
                         label.lower(),
                         None,
                         "accent" if paused else "normal",
                         fontname="body")
            self.st_pill(
                cv, rx + bw + 6, by, bw, 40, "Stop", "cancel_ask", None, "danger", fontname="body"
            )
        else:
            self.st_pill(
                cv, rx, by, rw, 40, "Start a print", "nav", "files", "accent", fontname="body"
            )

    # -- taps -------------------------------------------------------------------------------------------------------
    def live_act(self, action, arg):
        if action == "live_stop":
            self.overlay = None
            self.scrub, self.scrub_drag = None, False
            self.touched_at = self.anim_clock()
            return True
        if action == "live_layer":
            # a tap on the slider: the finger already put it there, and a tap must not leave
            return True
        if action == "live_follow":
            self.scrub = None
            return True
        if action == "live_view":
            order = list(live.VIEW_ORDER)
            cur = self.settings.get("live_view")
            nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else order[0]
            self.settings.set("live_view", nxt)
            self.turn = [0.0, 0.0]                     # a preset angle starts from its own place
            return True
        if action == "live_style":
            order = list(live.STYLES)
            cur = self.settings.get("live_style")
            self.settings.set(
                "live_style",
                order[(order.index(cur) + 1) % len(order)] if cur in order else order[1])
            return True
        if action == "live_spin":
            self.settings.set("live_spin", not self.settings.get("live_spin"))
            return True
        if action == "live_after":
            self.settings.set("live_minutes", int(arg))
            return True
        return False

    def act_stock(self, action, arg):
        return self.live_act(action, arg) or super().act_stock(action, arg)

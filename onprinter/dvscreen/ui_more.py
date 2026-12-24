"""
The newer parts of the printer screen, kept apart from ui.py so neither file grows past easy reading:
  - the focus layout (one big progress ring) and the smart hint line on every home page
  - Settings in three tabs (Look, Screen, This printer), choosing which looks show, and a night look
  - files from any slicer: preview pictures, the slicer's name, plate files (.gcode.3mf) and a card for new files
  - error help that remembers: what fixed it last time, a swap test that tells whether a fault followed a part,
    the pattern across past problems, what the printer was doing when it happened, and a live filament sensor test
  - the colour checker's readings with no computer on, and which firmware and screen program the printer runs

Everything here is a note or a one-tap offer. Nothing blocks a print the printer would accept.
"""

import os
import re
import shutil
import time

from . import clip, colourcheck, dotfield, errors, filemeta, firmware, live, looks, sound, startup, twin, twin_pic, walls
from .canvas import Canvas, font, luminance, mix, rgb
from .ui_settings import SettingsPages
from .ui_live_choices import CHOICES
from .ui_style import FAST_FRAME, nice_name

TONES = {
    "on": "Look's own", "soft": "Soft", "bright": "Bright", "chime": "Chime", "wood": "Wood",
    "retro": "Retro", "toy": "Music box"
}

PART_WORDS = {525: "feeder", 523: "part named in the steps (often the feeder or the head's cable)"}
NEW_FILE_POLL_S = 30
COLOUR_POLL_S = 30
SENSOR_POLL_S = 0.7
HINT_STOP_MINUTES = 20
NEAR_DONE_S = 300


def _ago(seconds_then, now):
    return (
        time.strftime("%a %d %b", time.localtime(seconds_then))
        if now - seconds_then > 86400
        else time.strftime("%H:%M today", time.localtime(seconds_then))
    )


def _clean_dict(d, keys):
    return {k: d[k] for k in keys if isinstance(d, dict) and k in d}


class More(SettingsPages):
    """Mixed into ui.App."""

    def more_init(self):
        self.settings_init()
        self.look_page = 0
        self.choose_page = 0
        self.pictures = {}          # file path -> (w, h, rgba) | False, filled in the background
        self._fitted = {}
        self._picture_queue = []
        self._picture_busy = False
        self.own_meta = {}
        self.new_file = None
        self.newest_seen = None
        # {head index: '#RRGGBB'} from the colour checker, None when it isn't heard
        self.colours = None
        self.sensor_states = None
        self.printer_info = None
        self._last = {"files": 0.0, "colour": 0.0, "sensors": 0.0}
        self._pending = set()
        self.sounds = sound.Sounds(self.settings, speaker=False if self.backlight is None else None)
        self.boot_until = 0.0       # set by the main loop: the latest the start-up screen may show
        self.boot_started = 0.0
        self.boot_marks = {}        # start-up step -> when it was first seen done (startup.py)
        self.replay_boot = False
        # the dim clock face shown instead of a dark screen during a print
        self.glance = False
        self._chimed = {}           # file name -> which heads-up tunes already played for it
        self._mix = None
        self.anim_clock = time.time
        # the last touch: the live twin comes up after a quiet spell in a print
        self.touched_at = self.anim_clock()
        self.lives = {}                         # live twin renderers (live.py), one per window size
        # how far a finger has turned the live twin from its preset angle (radians)
        self.turn = [0.0, 0.0]
        self.spin_from = None
        self._spin_at = None
        # the looks folder as last seen; a new file in it is offered (ui_inbox.py)
        self.look_seen = None
        self.look_inbox = []
        self.look_poll = 0.0
        self.track = None                       # the toolpath of the file printing (gtrack.py)
        self.track_file = None
        # the dot field (dotfield.py), made when a look with a dot wall is shown
        self.field = None
        self.clip_path = clip.default_path(
            os.path.dirname(self.custom_looks) if self.custom_looks else None)
        # the clip playing now (clip.py), for filming: the screen plays a video you made
        self.clip = None
        self.clip_at = 0.0

    # -- icons and motion -------------------------------------------------------------------------------------------
    def icon_mode(self):
        mode = self.look.get("icons")
        return mode if mode in ("full", "nav", "off") else "nav"

    def motion(self):
        """'on', 'light' (one frame a second) or 'off' (nothing moves). A look can switch motion off for itself."""
        if self.look.get("motion") == "off":
            return "off"
        m = self.settings.get("animations")
        return m if m in ("on", "light", "off") else "on"

    def phase(self, period):
        """Where a looping animation is, 0 to 1. Stays at 0 when motion is off, so nothing moves."""
        if self.motion() == "off":
            return 0.0
        return (self.anim_clock() % period) / period

    def status_icon(self):
        s = self.state
        if not s.get("connected"):
            return "spool"
        st = s.get("state")
        heating = any(
            h.get("target") and (h.get("temp") or 0) < h["target"] - 3
            for h in s.get("heads") or [])
        if st == "printing":
            return "heat" if heating and (s.get("progress") or 0) < 0.01 else "print"
        if st == "paused":
            return "pause"
        if st == "error" or s.get("problems"):
            return "warn"
        if st == "complete":
            return "check"
        return "heat" if heating else None

    def stock_animating(self):
        return False

    def stocky(self):
        """True for the looks that use the stock screen's shell: a status bar, a back arrow on every page, tabs."""
        return self.layout in looks.STOCK_LAYOUTS

    def booting(self):
        """True while the start-up screen shows: until every start-up step is done and its bar has filled, or until
        boot_until, when a printer that never answered gets its own page."""
        if not self.boot_until:
            return False
        now = self.anim_clock()
        moving = self.motion() != "off"
        if now < self.boot_until:
            startup.mark(self.boot_marks, self.state, now, self.boot_started, moving)
            end = startup.finish_time(self.boot_marks, moving)
            if end is None or now < end:
                return True
        self.boot_until = 0.0
        self.replay_boot = False
        twin.forget()
        twin_pic.forget()
        return False

    def start_boot(self, now, longest=None):
        self.boot_started = now
        self.boot_until = now + (startup.LONGEST if longest is None else longest)
        self.boot_marks = {}

    def boot_time(self):
        return max(0.0, self.anim_clock() - self.boot_started)

    def animating(self):
        """True while something on screen moves, so the main loop draws frames for it."""
        if (self.overlay == "clip" or self.tube_moving()
                or (self.overlay == "live" and self.motion() == "off")):
            return True
        if self.motion() == "off":
            return False
        if self.transitioning() or self.stock_animating() or self.field_active():
            return True
        if self.live_moving():
            return True
        if self.booting() or not self.state.get("connected") or self.overlay == "welcome":
            return True
        if self.icon_mode() == "off":
            return False
        return self.status_icon() in ("print", "heat", "pause", "spool") or self.page == "settings"

    def frame_gap(self):
        """Seconds between frames while something moves: quick for a slide, a sheet or the start-up, slow otherwise."""
        if self.overlay == "clip" and self.clip is not None:
            return 1.0 / max(1, min(30, self.clip.fps))
        if self.tube_moving():
            return self.tube_gap()
        if self.motion() == "light" or (self.motion() == "off" and self.overlay == "live"):
            return 1.0
        if self.live_moving():
            return 0.125
        if self.booting() or self.transitioning() or self.field_active():
            return FAST_FRAME
        return 0.25

    def wait_time(self):
        """How long the main loop waits for a touch before it looks again: short while frames come quickly."""
        return min(0.2, self.frame_gap()) if self.animating() else 0.2

    # -- look picking ---------------------------------------------------------------------------------------------
    def at_night(self, hour=None):
        start, end = (
            int(self.settings.get("night_from") or 22),
            int(self.settings.get("night_to") or 7),
        )
        hour = time.localtime(self.clock()).tm_hour if hour is None else hour
        return start <= hour or hour < end if start > end else start <= hour < end

    def look_key(self):
        if getattr(self, "look_override", None) in self.looks:
            return self.look_override
        night = self.settings.get("night_look")
        if night and night in self.looks and self.at_night():
            return night
        return self.settings.get("look")

    def shown_looks(self):
        every = list(looks.ORDER) + [
            k for k in self.looks if k not in looks.ORDER and k not in looks.RETIRED
        ]
        chosen = self.settings.get("looks_shown")
        if not isinstance(chosen, list) or not chosen:
            return every
        keep = [k for k in every if k in chosen or k == self.settings.get("look")]
        return keep or every

    def wall(self, cv):
        """The wall. A dot wall is a field that reacts to touch (dotfield.py): while it moves the dots are drawn live on
        the plain wall, and once they are back in place the wall with its dots at rest is copied instead."""
        lk = self.look
        if lk.get("wall") == "dots" and self.field is not None and self.motion() != "off":
            if self.field.step(self.anim_clock()):
                walls.paint_plain(cv, lk)
                quiet, lit = walls.dot_colours(lk)
                self.field.draw(cv, quiet, lit)
                return
        walls.paint(cv, lk)

    def touch_event(self, kind, x, y):
        """Every touch the panel reports ('down', 'move', 'up'), so the dot field can follow a finger and a drag."""
        self.touched_at = self.anim_clock()
        if self.look.get("wall") == "dots" and self.motion() != "off":
            if self.field is None:
                self.field = dotfield.Field(self.w, self.h)
            self.field.touch(kind, x, y, self.anim_clock())
            self.dirty = True

    def field_active(self):
        return bool(self.field is not None and self.field.active()
                    and self.look.get("wall") == "dots" and self.motion() != "off")

    # -- background work, one tick per loop of the screen ---------------------------------------------------------
    def tick(self, now):
        s = self.state
        self.flash_tick(self.anim_clock())
        if s.get("state") == "printing" and s.get("filename"):
            done = self._chimed.setdefault(s["filename"], set())
            left = s.get("left")
            if left and left <= NEAR_DONE_S and "near" not in done:
                done.add("near")
                self.notify("soon")
            nxt = self.next_stop()
            if nxt and nxt[0] is not None and nxt[0] <= 5 and ("stop", nxt[1]) not in done:
                done.add(("stop", nxt[1]))
                self.notify("soon")
        if self.overlay == "sensors" and now - self._last["sensors"] > SENSOR_POLL_S:
            self._last["sensors"] = now
            self._once("sensors", self._read_sensors)
        idle = s.get("connected") and s.get("state") not in ("printing", "paused")
        if idle and now - self._last["files"] > NEW_FILE_POLL_S:
            self._last["files"] = now
            self._once("files", self._poll_new_files)
        if self.phone_url and now - self._last["colour"] > COLOUR_POLL_S:
            self._last["colour"] = now
            self._once("colour", self._read_colours)
        self.settings_tick(now)

    def _once(self, name, fn):
        if name in self._pending:
            return

        def work():
            try:
                fn()
            finally:
                self._pending.discard(name)
        self._pending.add(name)
        self._async(work)

    def _read_sensors(self):
        got = self.client.sensors() if hasattr(self.client, "sensors") else None
        with self.lock:
            if got != self.sensor_states:
                self.sensor_states = got
                self.dirty = True

    def _read_colours(self):
        got = colourcheck.read(self.settings.get("phone_port") or 8000)
        with self.lock:
            if got != self.colours:
                self.colours = got
                self.dirty = True

    def _poll_new_files(self):
        rows = self.client.files()
        if not rows:
            return
        newest = rows[0]
        when = float(newest.get("modified") or 0)
        with self.lock:
            self.files = rows
            if self.newest_seen is None:
                self.newest_seen = when
                return
            if when <= self.newest_seen:
                return
            self.newest_seen = when
        path = newest.get("path")
        meta = self.read_own(path)
        with self.lock:
            self.new_file = (path, filemeta.slicer_words(meta))
            self.dirty = True

    def read_printer_info(self):
        def work():
            got = firmware.read(self.client)
            with self.lock:
                self.printer_info = got
                self.dirty = True
        self._async(work)

    # -- files ----------------------------------------------------------------------------------------------------
    def read_own(self, path):
        """What the file says about itself (head and tail only), cached by path and modification time."""
        full = os.path.join(self.gcode_dir, path or "")
        try:
            key = (path, os.path.getmtime(full))
        except OSError:
            return {}
        got = self.own_meta.get(key)
        if got is None:
            got = {} if filemeta.is_plate_file(path) else filemeta.read(full)
            self.own_meta[key] = got
        return got

    def picture(self, path, size, under):
        """The file's preview fitted into a size x size square, or None (asked for in the background)."""
        got = self.pictures.get(path)
        if got is None:
            if path not in self._picture_queue:
                self._picture_queue.append(path)
            if not self._picture_busy:
                self._picture_busy = True
                self._async(self._picture_worker)
            return None
        if got is False:
            return None
        key = (path, size, under)
        fitted = self._fitted.get(key)
        if fitted is None:
            if len(self._fitted) > 64:
                self._fitted.clear()
            fitted = self._fitted[key] = filemeta.fit(got, size, under)
        return fitted

    def _picture_worker(self):
        try:
            while self._picture_queue:
                path = self._picture_queue.pop(0)
                self.pictures[path] = self._load_picture(path) or False
                self.dirty = True
        finally:
            self._picture_busy = False

    def _load_picture(self, path):
        # Moonraker keeps the slicer's pictures as files beside the print (.thumbs); fall back to the file itself.
        meta = self.client.metadata(path) or {}
        thumbs = [
            t for t in meta.get("thumbnails") or []
            if isinstance(t, dict) and t.get("relative_path")
        ]
        if thumbs:
            pick = min(thumbs, key=lambda t: abs(int(t.get("width") or 0) - 96))
            full = os.path.join(self.gcode_dir, os.path.dirname(path), pick["relative_path"])
            try:
                with open(full, "rb") as fh:
                    got = filemeta.decode_png(fh.read())
                if got:
                    return got
            except (OSError, ValueError):
                pass
        own = self.read_own(path)
        pic = filemeta.best_picture(own)
        return filemeta.decode_picture(pic) if pic else None

    def merged_meta(self, name, moonraker):
        meta = filemeta.merge(moonraker, self.read_own(name))
        if filemeta.is_plate_file(name):
            meta["plates"] = filemeta.plates(os.path.join(self.gcode_dir, name))
        return meta

    def print_plate(self, name, member):
        full = os.path.join(self.gcode_dir, name)
        folder = os.path.dirname(full)

        def work():
            import zipfile
            try:
                with zipfile.ZipFile(full) as zf:
                    need = zf.getinfo(member).file_size
                free = shutil.disk_usage(folder).free
                if need + 50e6 > free:
                    self.say(
                        "Not enough room to unpack this plate: it needs %.0f MB, %.0f MB is free." %
                        (need / 1e6, free / 1e6),
                        8,
                        bad=True)
                    return
                self.say("Unpacking the plate", 30)
                new = filemeta.unpack_plate(full, member, folder)
            except (OSError, KeyError, ValueError) as exc:
                self.say("Couldn't unpack the plate: %s" % exc, 8, bad=True)
                return
            rel = os.path.join(os.path.dirname(name), new) if os.path.dirname(name) else new
            ok, said = self.client.command("start", filename=rel)
            self.say(("Starting %s" % new) if ok else "Refused: " + said,
                     bad=not ok,
                     seconds=3 if ok else 6)
        self._async(work)

    # -- the hint line ------------------------------------------------------------------------------------------
    def hint(self):
        """The one most useful line for the home page: (text, colour key, action, arg) or None."""
        s = self.state
        if s.get("stale"):
            return ("No answer from the printer for %d s: these numbers may be old."
                    % round(s["stale"]), "warn", None, None)
        busy = s.get("state") in ("printing", "paused")
        if busy:
            nxt = self.next_stop()
            if nxt and nxt[0] is not None and nxt[0] <= HINT_STOP_MINUTES:
                return self.stop_words(), "warn", None, None
            from . import moon
            if self.scan:
                for head in moon.heads_done(self.scan, s.get("file_position") or 0):
                    hd = next((h for h in s.get("heads") or [] if h.get("index") == head), None)
                    if hd and (hd.get("target") or 0) > 0:
                        return ("%s isn't used again in this print. Tap to turn its heater off."
                                % hd["label"], "accent", "head_off", head)
            for hd in s.get("heads") or []:
                seen = (self.colours or {}).get(hd.get("index"))
                if (seen and hd.get("color")
                        and colourcheck.verdict(seen, hd["color"]) == "different"):
                    from .ui import colour_name
                    return (
                        "The colour checker sees %s on %s. The printer has it as %s."
                        % (colour_name(seen), hd["label"], colour_name(hd["color"])),
                        "warn",
                        None,
                        None,
                    )
            if nxt:
                return self.stop_words(), "muted", None, None
            left = s.get("left")
            if s.get("state") == "printing" and left and left <= NEAR_DONE_S:
                return "Nearly done: about %d min left. Time to clear a spot for the part." % max(1, round(left / 60)), \
                    "ok", None, None
            return None
        if self.new_file:
            path, slicer = self.new_file
            src = (" from " + slicer) if slicer else ""
            return "New: %s%s. Tap to open." % (nice_name(path), src), "accent", "new_file", path
        return None

    def draw_glance(self, cv):
        """The face shown instead of a dark screen while a print runs: one ring, time left, readable from the door.
        The light is turned down, so it costs about as little as the screen being off."""
        s = self.state
        self.wall(cv)
        r = 112
        cx, cy = self.w // 2 - 92, self.h // 2
        prog = s.get("progress") or 0.0
        walls.ring(cv, cx, cy, r, 16, prog, self.c("track"), self.c("accent"))
        pct = "%d%%" % round(prog * 100)
        cv.text_center(cx, cy - font("huge").line // 2, pct, self.c("text"), "huge")
        left, done_at, layer = self._job_lines()
        rx = cx + r + 22
        rw = self.w - rx - 10
        cv.text(rx, cy - 70, duration_words(left) if left else "", self.c("text"), "title", maxw=rw)
        cv.text(rx, cy - 40, "left", self.c("muted"), "body")
        if done_at:
            cv.text(rx, cy - 6, "done %s" % done_at, self.c("text"), "body", maxw=rw)
        if layer:
            cv.text(rx, cy + 20, layer, self.c("muted"), "small", maxw=rw)
        for i, hd in enumerate((s.get("heads") or [])[:4]):
            col = rgb(hd["color"]) if hd.get("color") else self.c("track")
            self.dot(cv, rx + 10 + i * 26, cy + 58, 9, col)
            if hd.get("active"):
                cv.ring_outline(rx + 10 + i * 26, cy + 58, 13, self.c("accent"), 2)
        cv.text_right(self.w - 10, self.h - 24, time.strftime("%H:%M",
                                                              time.localtime(self.clock())),
                      self.c("muted"), "body")
        cv.text(10, self.h - 22, "Tap to wake", self.c("muted"), "small")

    def draw_hint(self, cv, x, y, w, fontname=None, lines=1, bottom=None):
        """The helpful line. With `bottom`, its lines and its press area stop above that edge (the head tiles)."""
        got = self.hint()
        if not got:
            return y
        text, colour, action, arg = got
        f = fontname or self.fonts()["s"]
        if bottom is not None:
            if font(f).line > bottom - y and font("small").line <= bottom - y:
                f = "small"
            lines = max(1, min(lines, int((bottom - y) // font(f).line)))
        end = cv.paragraph(x, y, text, self.c(colour), w, f, max_lines=lines)
        if action:
            low = end + 2 if bottom is None else min(end + 2, bottom)
            self.hits.append((x - 4, y - 2, w + 8, low - (y - 2), action, arg))
        return end

    # -- the focus layout -----------------------------------------------------------------------------------------
    def home_focus(self, cv, x, y, w, h, busy):
        f = self.fonts()
        s = self.state
        strip = 56
        r = int(min((h - strip - 16) / 2, 96))
        cx, cy = 16 + r, y + 6 + r
        prog = s.get("progress", 0) if busy else 0.0
        walls.ring(cv, cx, cy, r, max(10, r // 6), prog, self.c("track"), self.c("accent"))
        left, done_at, layer = self._job_lines()
        if busy:
            pct = "%d%%" % round(prog * 100)
            fname = "huge" if font("huge").width(pct) < 2 * (r - r // 6) - 12 else "big"
            cv.text_center(cx, cy - font(fname).line // 2 - 8, pct, self.c("text"), fname)
            cv.text_center(cx, cy + font(fname).line // 2 - 6,
                           ("done %s" % done_at) if done_at else "", self.c("muted"), f["s"])
        else:
            cv.text_center(cx, cy - font(f["t"]).line // 2,
                           "Ready" if s.get("state") != "error" else "Needs a look", self.c("text"),
                           f["t"])
        rx = cx + r + 18
        rw = w - rx - 10
        if busy:
            cv.text(rx, y + 8, nice_name(s.get("filename") or ""), self.c("text"), f["b"], maxw=rw)
            cv.text(
                rx, y + 32, duration_words(left) if left else "-", self.c("text"), "big", maxw=rw
            )
            cv.text(rx,
                    y + 72,
                    "left" + ((" · " + layer) if layer else ""),
                    self.c("muted"),
                    f["s"],
                    maxw=rw)
            self.draw_hint(cv, rx, y + 94, rw, lines=3)
            paused = s.get("state") == "paused"
            bw = (rw - 8) / 2
            by = y + h - strip - 50
            self.button(cv, rx, by, bw, 42, "Resume" if paused else "Pause",
                        "resume" if paused else "pause", None, "accent" if paused else "normal")
            self.button(cv, rx + bw + 8, by, bw, 42, "Stop", "cancel_ask", None, "danger")
        else:
            last = nice_name(s.get("filename") or "")
            cv.paragraph(rx,
                         y + 10,
                         ("Last: " + last) if last else "Pick a file from the printer's storage.",
                         self.c("muted"),
                         rw,
                         f["b"],
                         max_lines=2)
            self.draw_hint(cv, rx, y + 60, rw, lines=3)
            by = y + h - strip - 50
            self.button(cv, rx, by, rw * 0.6, 42, "Print a file", "nav", "files", "accent")
            self.button(cv, rx + rw * 0.6 + 8, by, rw * 0.4 - 8, 42, "Phone", "phone", None)
        self.heads_strip(cv, 10, y + h - strip, w - 20, strip - 4, show_target=False)

    def look_tile(self, cv, key, tx, ty, tw, th, action="look"):
        """A look's tile: a small drawing of the home page as that look lays it out, in its own colours."""
        lk = self.looks[key]
        top, bottom = rgb(lk["wall_top"]), rgb(lk["wall_bottom"])
        panel, accent, track = rgb(lk["panel"]), rgb(lk["accent"]), rgb(lk["track"])
        text = rgb(lk["text"])
        glassy = lk.get("material") == "glass" or float(lk.get("panel_alpha", 1)) < 0.6
        card = mix(top, panel, max(0.14, float(lk["panel_alpha"]))) if glassy else panel
        rim = rgb(lk["rim"]) if glassy and lk.get("rim") else None
        cv.rrect(tx, ty, tw, th, 10, top)
        ph = th - 24
        cv.gradient(tx + 2, ty + 2, tw - 4, ph, top, bottom)
        x0, y0, iw = tx + 7, ty + 7, tw - 14
        ih = ph - 10
        r = 3 if lk.get("radius", 12) < 10 else 5
        layout = lk.get("layout")
        # the wall's own dots, so the tile shows what the wall is
        if lk.get("wall") == "dots":
            dot = mix(top, text, 0.22)
            for gy in range(int(ty + 8), int(ty + ph), 9):
                for gx in range(int(tx + 8), int(tx + tw - 4), 9):
                    cv.disc(gx, gy, 1.1, dot)
        if layout == "timer":
            hero = ih * 0.58
            cv.rrect(x0,
                     y0,
                     iw,
                     hero,
                     r,
                     card,
                     rim=rim,
                     border=rgb(lk["border"]) if lk.get("border") else None)
            win, ww_ = mix(card, top, 0.55), (iw - 12 - 9) / 4.0
            for k in range(4):
                wx = x0 + 6 + k * (ww_ + 3)
                cv.rrect(wx, y0 + 5, ww_, hero - 10, 2, win)
                cv.fill(int(wx), int(y0 + hero / 2), int(ww_), 1, card)
            cv.rrect(x0, y0 + hero + 4, iw, ih - hero - 4, r, card)
            cv.fill(int(x0 + 5), int(y0 + hero + 4 + (ih - hero - 4) / 2 - 1), int(
                (iw - 10) * 0.42), 3, accent)
        elif layout == "twin":
            vw = iw * 0.56
            cv.fill(int(x0), int(y0), int(vw), int(ih), mix(top, (0, 0, 0), 0.55))
            cx, cy, s = x0 + vw / 2.0, y0 + ih / 2.0 + 2, min(vw, ih) / 3.0
            live.fill_poly_aa(cv, [(cx - s, cy - s * 0.1), (cx, cy - s * 0.65),
                                   (cx + s, cy - s * 0.1), (cx, cy + s * 0.45)],
                              mix(top, text, 0.55))
            live.fill_poly_aa(cv, [(cx - s, cy - s * 0.1), (cx, cy + s * 0.45), (cx, cy + s * 1.0),
                                   (cx - s, cy + s * 0.45)], mix(top, text, 0.3))
            live.fill_poly_aa(cv, [(cx + s, cy - s * 0.1), (cx, cy + s * 0.45), (cx, cy + s * 1.0),
                                   (cx + s, cy + s * 0.45)], mix(top, text, 0.18))
            cv.fill(int(cx - 2), int(cy - s * 0.2), 5, 3, accent)
            side = iw - vw - 4
            cv.rrect(x0 + vw + 4, y0, side, ih * 0.58, r, card, rim=rim)
            cv.fill(int(x0 + vw + 8), int(y0 + ih * 0.58 - 8), int((side - 8) * 0.42), 3, accent)
            cv.rrect(x0 + vw + 4, y0 + ih * 0.58 + 4, side, ih * 0.42 - 4, r, card)
        elif layout == "gauges":
            rr = int(min(15, ih / 1.8))
            mid = int(tx + tw / 2)
            walls.arc(cv, mid, int(y0 + rr + 1), rr, 4, 0.42, track, accent)
            for side in (-1, 1):
                walls.arc(cv, int(mid + side * (rr + 11)), int(y0 + 8), 6, 2,
                          0.7 if side < 0 else 0.55, track, accent)
        elif layout == "focus":
            rr = min(15, ih // 2)
            walls.ring(cv, int(tx + tw / 2), int(y0 + ih / 2), int(rr), 4, 0.42, track, accent)
        elif layout == "big":
            cv.rrect(x0, y0, iw, ih * 0.62, r, card, rim=rim)
            cv.fill(int(x0 + 5), int(y0 + ih * 0.62 - 8), int((iw - 10) * 0.42), 3, accent)
            cv.fill(int(x0 + 5 + (iw - 10) * 0.42), int(y0 + ih * 0.62 - 8), int((iw - 10) * 0.58),
                    3, track)
            bw2 = (iw - 4) / 2
            cv.rrect(x0, y0 + ih * 0.62 + 4, bw2, ih * 0.38 - 4, r, card, rim=rim)
            cv.rrect(x0 + bw2 + 4, y0 + ih * 0.62 + 4, bw2, ih * 0.38 - 4, r,
                     mix(card, accent, 0.22))
        elif layout == "dense":
            cw2, chh = (iw - 4) / 3, (ih - 3) / 2
            for k in range(6):
                cx2, cy2 = x0 + (k % 3) * (cw2 + 2), y0 + (k // 3) * (chh + 3)
                cv.rrect(cx2, cy2, cw2, chh, 2, card, rim=rim)
                cv.fill(int(cx2 + 3), int(cy2 + chh - 5), int((cw2 - 6) * (0.3 + 0.12 * k)), 2,
                        accent if k == 0 else mix(card, text, 0.35))
        else:
            big_w = iw * 0.66
            cv.rrect(x0, y0, big_w, ih * 0.6, r, card, rim=rim)
            cv.fill(int(x0 + 5), int(y0 + 5), int(big_w * 0.36), 4, mix(card, text, 0.75))
            cv.fill(int(x0 + 5), int(y0 + ih * 0.6 - 8), int((big_w - 10) * 0.42), 3, accent)
            cv.fill(int(x0 + 5 + (big_w - 10) * 0.42), int(y0 + ih * 0.6 - 8),
                    int((big_w - 10) * 0.58), 3, track)
            cv.rrect(x0 + big_w + 4, y0, iw - big_w - 4, ih * 0.6, r, card, rim=rim)
            hw = (iw - 6) / 4
            for k in range(4):
                cv.rrect(x0 + k * (hw + 2), y0 + ih * 0.6 + 4, hw, ih * 0.4 - 4, 2,
                         mix(card, accent, 0.25) if k == 0 else card, rim=rim)
        tier = lk.get("tier")
        if tier and tier != "preset" and looks.TIER_WORDS.get(tier) != lk["label"]:
            word = looks.TIER_WORDS.get(tier, "")
            if lk.get("made_with") == "ai":
                word = "Your AI"
            elif lk.get("made_with") == "mix":
                word = "Mix"
            pw = font("small").width(word) + 10
            base = rgb(lk["wall_top"])
            cv.rrect(tx + tw - pw - 4, ty + ph - 18, pw, 18, 9, mix(base, accent, 0.24))
            cv.text(tx + tw - pw + 1, ty + ph - 18, word,
                    accent if luminance(base) < 0.4 else rgb(lk["text"]), "small")
        on = self.settings.get("look") == key
        fill, fg = self.tinted(self.c("accent")) if on else (self.raised(), self.c("text"))
        cv.rrect(tx, ty + th - 22, tw, 22, 6, fill)
        cv.text_center(tx + tw / 2, ty + th - 21, lk["label"], fg, "small", maxw=tw - 6)
        if on:
            cv.outline(tx - 2, ty - 2, tw + 4, th + 4, 12, self.c("accent"))
        self.hits.append((tx, ty, tw, th, action, key))

    def settings_look(self, cv, y, w, h):
        keys = self.shown_looks()
        per_row, rows = 4, 2
        per_page = per_row * rows
        pages = max(1, (len(keys) + per_page - 1) // per_page)
        self.look_page = min(self.look_page, pages - 1)
        tw = (w - 20 - 8 * (per_row - 1)) / per_row
        th = min(76, (h - 52) / rows - 6)
        for i, key in enumerate(keys[self.look_page * per_page:(self.look_page + 1) * per_page]):
            r, col = divmod(i, per_row)
            self.look_tile(cv, key, 10 + col * (tw + 8), y + r * (th + 6), tw, th)
        by = y + h - 42
        bw = (w - 20 - 3 * 6 - (2 * 46 if pages > 1 else 0)) / 3
        self.button(cv, 10, by, bw, 36, "Choose looks", "choose", None, fontname="small")
        self.button(cv, 10 + bw + 6, by, bw, 36, "Mix two", "mix", None, fontname="small")
        tuned = bool(self.tweaks())
        self.button(cv, 10 + 2 * (bw + 6), by, bw, 36, "Make it yours" + (" •" if tuned else ""),
                    "customise", None, "selected" if tuned else "normal", "small")
        if pages > 1:
            px = 10 + 3 * (bw + 6)
            self.button(cv, px, by, 40, 36, "‹", "look_page", -1, enabled=self.look_page > 0)
            self.button(
                cv, px + 46, by, 40, 36, "›", "look_page", 1, enabled=self.look_page < pages - 1
            )

    def settings_screen(self, cv, y, w, h):
        f = self.fonts()
        label_w = 26 + max(
            font(f["s"]).width(t) for t in ("Screen off after", "Brightness", "At night",
                                            "While printing", "Live twin after", "Home lines"))
        cw = (w - label_w - 10 - 3 * 6) / 4
        rows = [("Screen off after", "sleep", [("Never", 0), ("2 min", 2), ("5 min", 5),
                                               ("10 min", 10)], self.settings.get("sleep_minutes")),
                ("Brightness", "bright", [("30%", 0.3), ("55%", 0.55), ("80%", 0.8), ("100%", 1.0)],
                 float(self.settings.get("brightness") or 0.8))]
        by = y + h - 42
        # six rows always clear the buttons below, even in Big
        step = min(38, (by - 6 - (y + 4)) // 6)
        bh = min(30, step - 6)
        yy = y + 4
        for label, action, choices, cur in rows:
            cv.text(14, yy + 6, label, self.c("muted"), f["s"])
            for i, (text, v) in enumerate(choices):
                on = abs(float(cur or 0) - float(v)) < 0.01
                self.button(cv, label_w + i * (cw + 6), yy, cw, bh, text, action, v,
                            "selected" if on else "normal", "small")
            yy += step
        night = self.settings.get("night_look")
        cv.text(14, yy + 6, "At night", self.c("muted"), f["s"])
        name = self.looks[night]["label"] if night in self.looks else "Same look"
        self.button(cv, label_w, yy, 2 * cw + 6, bh, name, "night_look", None,
                    "selected" if night else "normal", "small")
        hours = "%02d:00 to %02d:00" % (int(self.settings.get("night_from") or 22),
                                        int(self.settings.get("night_to") or 7))
        self.button(cv,
                    label_w + 2 * (cw + 6),
                    yy,
                    2 * cw + 6,
                    bh,
                    hours,
                    "night_hours",
                    None,
                    fontname="small")
        yy += step
        cv.text(14, yy + 6, "While printing", self.c("muted"), f["s"])
        glance = bool(self.settings.get("glance"))
        self.button(cv, label_w, yy, 2 * cw + 6, bh, "Clock face", "glance", True,
                    "selected" if glance else "normal", "small")
        self.button(cv, label_w + 2 * (cw + 6), yy, 2 * cw + 6, bh, "Go dark", "glance", False,
                    "normal" if glance else "selected", "small")
        yy += step
        cv.text(14, yy + 6, "Live twin after", self.c("muted"), f["s"])
        after = self.settings.get("live_minutes")
        after = 2 if after is None else after
        for i, (text, v) in enumerate(CHOICES):
            self.button(cv, label_w + i * (cw + 6), yy, cw, bh, text, "live_after", v,
                        "selected" if after == v else "normal", "small")
        yy += step
        cv.text(14, yy + 6, "Home lines", self.c("muted"), f["s"])
        fun = bool(self.settings.get("phrases"))
        self.button(cv, label_w, yy, 2 * cw + 6, bh, "Fun lines", "phrases", True,
                    "selected" if fun else "normal", "small")
        self.button(cv, label_w + 2 * (cw + 6), yy, 2 * cw + 6, bh, "Facts only", "phrases", False,
                    "normal" if fun else "selected", "small")
        self.button(cv, 10, by, 150, 36, "On my phone", "phone", None, fontname="small")
        self.button(
            cv, 168, by, 190, 36, "Snapmaker's screen", "snapmaker_ask", None, fontname="small"
        )
        cv.text(366, by + 2, "Deja Vu1", self.c("muted"), "small")
        cv.text(366, by + 18, self.version or "", self.c("muted"), "small", maxw=w - 372)

    def settings_printer(self, cv, y, w, h):
        f = self.fonts()
        info = self.printer_info
        rows = firmware.words(info) if info else [("Firmware", "Reading")]
        net = self.wifi_state or {}
        if net.get("connected"):
            row = net.get("ssid") or "joined"
            if self.net_shown():
                row = "%s, address %s" % (row, net.get("ip") or "not given yet")
            rows.append(("Wi-Fi", row))
        if net.get("mac") and self.net_shown():
            rows.append(("Wi-Fi MAC", net["mac"]))
        if self.version:
            rows.append(("Deja Vu1", self.version))
        if self.colours:
            rows.append(
                ("Colour checker", "readings for %s" % ", ".join("head %d" % (i + 1)
                                                                 for i in sorted(self.colours))))
        else:
            rows.append(
                ("Colour checker", "not heard from. Point it at this printer's phone page."))
        if getattr(self.client, "needs_key", False):
            rows.append(
                ("Moonraker",
                 "asks for a key. Put it in screen.json as moonraker_key; the guide says how."))
        yy = y + 2
        key_w = 12 + max(font(f["s"]).width(k) for k, _v in rows)
        for k, v in rows:
            if yy + font(f["s"]).line > y + h - 48:
                break
            cv.text(14, yy, k, self.c("muted"), f["s"])
            yy = cv.paragraph(
                14 + key_w, yy, v, self.c("text"), w - 28 - key_w, f["s"], max_lines=2) + 4
        by = y + h - 42
        self.button(cv, 10, by, 170, 36, "Firmware update", "snapmaker_ask", None, fontname="small")
        self.button(cv, 188, by, 150, 36, "On my phone", "phone", None, fontname="small")
        if os.path.isfile(self.clip_path):
            self.button(cv, 346, by, 124, 36, "Play clip", "clip_play", None, fontname="small")

    def overlay_clip(self, cv):
        """A video made on a computer, shown over the whole screen. A touch stops it; it stops by itself at the end, or
        starts again when Screen settings say Loop (settings key clip_loop)."""
        c = self.clip
        i = clip.index_at(c, self.anim_clock() - self.clip_at) if c else None
        if i is None and c and self.settings.get("clip_loop"):
            self.clip_at = self.anim_clock()
            i = 0
        pic = c.frame(i) if i is not None else None
        if pic is None:
            self.overlay, self.clip = None, None
            return
        cv.fill(0, 0, self.w, self.h, (0, 0, 0))
        cv.blit(pic, (self.w - pic[0]) // 2, (self.h - pic[1]) // 2)
        self.hits = [(0, 0, self.w, self.h, "clip_stop", None)]

    def settings_sound(self, cv, y, w, h):
        f = self.fonts()
        label_w = 26 + max(
            font(f["s"]).width(t) for t in ("Sound", "Volume", "At night", "Moving parts"))
        cw = (w - label_w - 10 - 3 * 6) / 4
        style = self.settings.get("sound") or "on"
        night = "quiet" if self.settings.get("quiet_at_night") else "same"
        tone = style if style in TONES else "on"
        rows = [("Sound", "sound_set", [("Off", "off"), ("On", "on" if style == "off" else tone),
                                        ("Tone: " + TONES[tone], "tone_next")],
                 "on_any" if style != "off" else "off"),
                ("Volume", "volume", [("25%", 0.25), ("50%", 0.5), ("75%", 0.75), ("100%", 1.0)],
                 self.settings.get("volume")),
                ("At night", "night_sound", [("Quiet", "quiet"), ("Same", "same"),
                                             ("Taps on", "tap_on"),
                                             ("Taps off", "tap_off")], night),
                ("Moving parts", "animations", [("On", "on"), ("Light", "light"), ("Off", "off"),
                                                ("Replay start", "boot")], self.motion())]
        yy = y + 2
        for label, action, choices, cur in rows:
            cv.text(14, yy + 5, label, self.c("muted"), f["s"])
            for i, (text, v) in enumerate(choices):
                if isinstance(v, float):
                    on = abs(float(cur if cur is not None else 0.6) - v) < 0.13
                else:
                    on = cur == v or (v == "tap_on" and self.settings.get("tap_sound")) or \
                        (v == "tap_off" and not self.settings.get("tap_sound")) or \
                        (cur == "on_any" and i == 1)
                bx = label_w + i * (cw + 6)
                if v == "tone_next":
                    self.button(cv,
                                bx,
                                yy,
                                2 * cw + 6,
                                28,
                                text,
                                "tone_next",
                                None,
                                enabled=style != "off",
                                fontname="small")
                    continue
                self.button(cv, bx, yy, cw, 28, text, action, v, "selected" if on else "normal",
                            "small")
            yy += 33
        by = y + h - 40
        self.button(
            cv, 10, by, 170, 34, "Speaker and alerts", "sound_setup", None, fontname="small"
        )
        if self.sounds.speaker:
            note = "Speaker found. Tunes play on start, finish, pauses and problems."
        else:
            note = "No speaker yet. The light can flash instead; everything else works the same."
        cv.paragraph(190, by - 2, note, self.c("muted"), w - 200, "small", max_lines=2)

    def overlay_mix(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Mix looks", self.c("text"), f["b"], maxw=w)
        cv.text_right(x + w, y + 3, "Tap a part to change it", self.c("muted"), "small")
        picks = self.mix_picks()
        parts = [("layout", "Layout from"), ("colours", "Colours from"), ("wall", "Wall from"),
                 ("extras", "Icons, motion, sound")]
        lw = 12 + max(font("small").width(t) for _k, t in parts)
        bw = 124
        for i, (part, words) in enumerate(parts):
            yy = y + 32 + i * 40
            cv.text(x, yy + 8, words, self.c("muted"), "small")
            self.button(cv, x + lw, yy, bw, 34, self.looks[picks[part]]["label"], "mix_cycle", part,
                        fontname="small")
        px = x + lw + bw + 12
        img = self.mix_preview(picks)
        cv.rrect(px - 3, y + 29, img[0] + 6, img[1] + 6, 6, self.c("border") or self.c("track"))
        cv.blit(img, px, y + 32)
        cv.paragraph(px,
                     y + 40 + img[1],
                     "Mixed from the four looks on the left",
                     self.c("muted"),
                     x + w - px,
                     "small",
                     max_lines=2)
        by = self.h - 62
        self.button(cv, x, by, 120, 40, "Back", "close")
        self.button(cv, self.w - 24 - 170, by, 170, 40, "Save and use", "mix_save", None, "accent")

    def mix_preview(self, picks):
        """The home page drawn whole with the mixed look, shrunk to a third: the real thing, not a sketch."""
        key = tuple(sorted(picks.items()))
        cached = getattr(self, "_mix_img", None)
        if cached and cached[0] == key:
            return cached[1]
        saved = (self.hits, self.overlay, self.page, self.toast, self.dirty)
        self.looks["_mix_preview"] = looks.clean(looks.mix(self.looks, picks))
        self.look_override = "_mix_preview"
        self.overlay, self.page, self.toast = None, "home", None
        try:
            full = Canvas(self.w, self.h)
            self.render(full)
        finally:
            self.look_override = None
            self.looks.pop("_mix_preview", None)
            self.hits, self.overlay, self.page, self.toast, self.dirty = saved
        img = shrink(full, 3)
        self._mix_img = (key, img)
        return img

    def mix_picks(self):
        if not getattr(self, "_mix", None):
            cur = self.settings.get("look") if self.settings.get("look") in self.looks else "glass"
            self._mix = {"layout": cur, "colours": cur, "wall": cur, "extras": cur}
        return self._mix

    def save_mix(self):
        import json
        data = looks.mix(self.looks, self.mix_picks())
        folder = self.custom_looks
        if not folder:
            return None
        os.makedirs(folder, exist_ok=True)
        n = 1
        while os.path.exists(os.path.join(folder, "mix-%d.json" % n)):
            n += 1
        name = "mix-%d" % n
        tmp = os.path.join(folder, name + ".json.part")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        os.replace(tmp, os.path.join(folder, name + ".json"))
        self.looks = looks.all_looks(folder)
        key = "custom-" + name
        return key if key in self.looks else None

    def overlay_choose(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Which looks show in Settings", self.c("text"), f["b"], maxw=w)
        every = list(looks.ORDER) + [
            k for k in self.looks if k not in looks.ORDER and k not in looks.RETIRED
        ]
        chosen = self.shown_looks()
        per_page = 12
        pages = max(1, (len(every) + per_page - 1) // per_page)
        self.choose_page = min(self.choose_page, pages - 1)
        cw = (w - 8) / 2
        for i, key in enumerate(every[self.choose_page * per_page:(self.choose_page + 1)
                                      * per_page]):
            r, col = divmod(i, 2)
            bx, by = x + col * (cw + 8), y + 28 + r * 34
            on = key in chosen
            tier = looks.TIER_WORDS.get(self.looks[key].get("tier"), "")
            self.button(cv, bx, by, cw, 30,
                        ("✓ " if on else "   ") + self.looks[key]["label"] + " · " + tier,
                        "choose_toggle", key, "selected" if on else "normal", "small")
        by = self.h - 62
        if pages > 1:
            self.button(cv, x, by, 60, 40, "›" if self.choose_page == 0 else "‹", "choose_page",
                        None)
        self.button(cv, self.w - 24 - 120, by, 120, 40, "Done", "close")

    # -- error help ---------------------------------------------------------------------------------------------
    def problem_context(self, state):
        """What the printer was doing just before a problem: kept with the problem in the history."""
        s = state or {}
        hd = next((h for h in s.get("heads") or [] if h.get("active")), None)
        ctx = {
            "file": os.path.basename(s.get("filename") or "")[:60],
            "progress": round(s.get("progress") or 0, 3)
        }
        if s.get("layer"):
            ctx["layer"], ctx["layers"] = s.get("layer"), s.get("layers")
        if hd:
            ctx["head"], ctx["temp"] = hd.get("label"), round(hd.get("temp") or 0)
        return ctx

    def note_problem(self, code, when):
        """A problem the screen has just seen: finish a swap test that was waiting for it."""
        info = errors.explain(code) or {}
        swap = self.settings.get("swap")
        if not isinstance(swap, dict) or swap.get("result") is not None:
            return
        if (info.get("module") == swap.get("module") and info.get("head")
                and when > float(swap.get("when") or 0)):
            swap = dict(swap, result=info["head"], result_code=code, result_when=when)
            self.settings.set("swap", swap)

    def swap_words(self, info):
        swap = self.settings.get("swap")
        if not isinstance(swap, dict) or swap.get("module") != info.get("module"):
            return None
        part = "the " + ("feeder" if swap["module"] == 525 else "part")
        a, b = swap["from"], swap["to"]
        res = swap.get("result")
        if res is None:
            return "Swap test running: you moved %s from head %d to head %d. Print again; this screen will say " \
                   "where the fault shows up next." % (part, a, b)
        if res == b:
            return "Swap test: the fault moved to head %d with %s, so %s is the likely cause." % (
                b, part, part)
        if res == a:
            return "Swap test: the fault stayed on head %d after %s moved away, so look at what stayed: the cable, " \
                   "the socket or the head itself." % (a, part)
        return "Swap test: the fault showed up on head %d this time, so it isn't tied to one head's part." % res

    def pattern_words(self, info):
        if not info.get("module"):
            return None
        same = []
        for row in self.history:
            other = errors.explain(row["code"]) or {}
            if other.get("module") == info["module"] and (other.get("level") or 0) >= 1:
                same.append((row["seen"], other.get("head")))
        if len(same) < 2:
            return None
        heads = sorted(set(h for _t, h in same if h))
        since = _ago(min(t for t, _h in same), self.clock())
        if len(heads) == 1:
            where = ", always on head %d" % heads[0]
        elif heads:
            where = ", on heads %s" % " and ".join(str(h) for h in heads)
        else:
            where = ""
        return "The %s has reported problems %d times since %s%s." % (
            info.get("module_name", "part").lower(),
            len(same),
            since,
            where,
        )

    def context_words(self, code):
        row = next((r for r in self.history if r["code"] == code and r.get("ctx")), None)
        ctx = (row or {}).get("ctx")
        if not ctx:
            return None
        bits = []
        if ctx.get("head"):
            bits.append("%s at %s°" % (ctx["head"], ctx.get("temp")))
        if ctx.get("layer"):
            bits.append("layer %s of %s" % (ctx["layer"], ctx.get("layers") or "?"))
        if ctx.get("file"):
            bits.append(ctx["file"])
        return ("When it happened: " + ", ".join(bits) + ".") if bits else None

    def fix_words(self, code):
        fix = (self.settings.get("fixes") or {}).get(code)
        if not isinstance(fix, dict) or not fix.get("step"):
            return None
        return "Last time (%s) this fixed it: %s" % (
            _ago(float(fix.get("when") or 0), self.clock()),
            fix["step"],
        )

    def memory_lines(self, code, info):
        return [t for t in (self.fix_words(code), self.swap_words(info), self.pattern_words(info),
                            self.context_words(code)) if t]

    def overlay_swap(self, cv):
        f = self.fonts()
        info = errors.explain(self.overlay_arg) or {}
        x, y, w = self.sheet(cv)
        head = info.get("head")
        cv.text(x, y, "Find which part is at fault", self.c("text"), f["t"], maxw=w)
        part = PART_WORDS.get(info.get("module"), "suspect part")
        yy = cv.paragraph(
            x, y + 34,
            "Some faults follow a part. Swap the %s on head %s with the same part on another head, "
            "then print again. This screen remembers the swap and tells you next time whether the "
            "fault moved with the part or stayed." % (part, head), self.c("text"), w, f["s"])
        cv.paragraph(x, yy + 4, "Switch the printer off before you swap parts.", self.c("warn"), w,
                     f["s"])
        others = ([i for i in range(1,
                                    len(self.state.get("heads") or []) + 1) if i != head]
                  or [1, 2, 3, 4])
        bw = (w - 8 * (len(others) - 1)) / max(1, len(others))
        by = self.h - 112
        for i, other in enumerate(others[:3]):
            self.button(cv,
                        x + i * (bw + 8),
                        by,
                        bw,
                        40,
                        "Swapped with %d" % other,
                        "swap_done",
                        other,
                        fontname="small")
        self.button(cv, self.w - 24 - 120, self.h - 62, 120, 40, "Back", "error", self.overlay_arg)

    def overlay_fixed(self, cv):
        f = self.fonts()
        code = self.overlay_arg
        info = errors.explain(code) or {}
        x, y, w = self.sheet(cv)
        cv.text(x, y, "What fixed it?", self.c("text"), f["t"])
        cv.text(x,
                y + 30,
                "Next time this code shows, the screen puts your fix first.",
                self.c("muted"),
                f["s"],
                maxw=w)
        steps = info.get("steps") or []
        yy = y + 54
        for i, step in enumerate(steps[:4]):
            self.button(
                cv, x, yy, w, 30, "Step %d: %s" % (i + 1, step), "fixed_pick", i, fontname="small"
            )
            yy += 34
        by = self.h - 62
        self.button(
            cv, x, by, (w - 8) / 2, 40, "Something else", "fixed_pick", -1, fontname="small"
        )
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 40, "Back", "error", code)

    def overlay_sensors(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Filament sensor test", self.c("text"), f["t"])
        yy = cv.paragraph(
            x, y + 32,
            "Push filament in or pull it out and watch the dot. A dot that doesn't change "
            "points at that sensor or its cable.", self.c("muted"), w, f["s"])
        states = self.sensor_states
        if states is None:
            cv.text(x, yy + 10, "Asking the printer", self.c("muted"), f["b"])
        elif not states:
            cv.paragraph(x, yy + 10,
                         "The printer reports no filament sensors to Moonraker on this firmware.",
                         self.c("text"), w, f["b"])
        else:
            cw = (w - 8) / 2
            for i, (name, there) in enumerate(sorted(states.items())[:8]):
                r, col = divmod(i, 2)
                bx, by = x + col * (cw + 8), yy + 8 + r * 40
                self.panel(cv, bx, by, cw, 34)
                colour = (self.c("ok") if there else
                          (self.c("muted") if there is False else self.c("warn")))
                cv.circle(bx + 18, by + 17, 10, colour)
                words = "filament there" if there else ("empty" if there is False else "no answer")
                # the U1 names its four feeder sensors e0_filament to e3_filament
                head = re.match(r"e(\d)_filament$", name)
                label = "Head %d" % (int(head.group(1)) + 1) if head else name.replace("_", " ")
                cv.text(bx + 36, by + 2, label, self.c("text"), "small", maxw=cw - 42)
                cv.text(bx + 36, by + 17, words, self.c("muted"), "small", maxw=cw - 42)
        self.button(cv, self.w - 24 - 120, self.h - 62, 120, 40, "Close", "close")

    def error_extra_buttons(self, cv, x, by, w, code, info):
        items = [("It's fixed", "fixed", code)]
        if info.get("module") in PART_WORDS and info.get("head"):
            items.append(("Find the cause", "swap", code))
        if info.get("module") in (523, 525):
            items.append(("Sensor test", "sensors", None))
        bw = (w - 8 * (len(items) - 1)) / len(items)
        for i, (label, action, arg) in enumerate(items):
            self.button(cv, x + i * (bw + 8), by, bw, 34, label, action, arg, fontname="small")

    # -- what each new tap does ---------------------------------------------------------------------------------
    def act_more(self, action, arg):
        """Returns True when the action was one of these."""
        if action == "clip_play":
            got = clip.Clip(self.clip_path)
            if not got.ok:
                self.say("No clip to play: put %s in the screen's folder" % clip.NAME, bad=True)
            else:
                self.clip, self.clip_at, self.overlay = got, self.anim_clock(), "clip"
            return True
        if action == "clip_stop":
            self.overlay, self.clip = None, None
            return True
        if action == "look_page":
            self.look_page = max(0, self.look_page + arg)
        elif action == "choose":
            self.overlay, self.choose_page = "choose", 0
        elif action == "choose_page":
            self.choose_page = 1 - self.choose_page
        elif action == "mix":
            self._mix = None
            self.overlay = "mix"
        elif action == "mix_cycle":
            every = list(looks.ORDER) + [
                k for k in self.looks if k not in looks.ORDER and k not in looks.RETIRED
            ]
            picks = self.mix_picks()
            cur = picks.get(arg)
            picks[arg] = every[(every.index(cur) + 1) % len(every)] if cur in every else every[0]
        elif action == "mix_save":
            try:
                key = self.save_mix()
            except OSError:
                key = None
            if key:
                self.settings.set("look", key)
                shown = list(self.shown_looks())
                if key not in shown:
                    self.settings.set("looks_shown", shown + [key])
                self.overlay = None
                self.say("Saved as %s and switched to it." % self.looks[key]["label"], 4)
            else:
                self.say("Couldn't save the mix here.", 4, bad=True)
        elif action == "glance":
            self.settings.set("glance", bool(arg))
        elif action == "sound_set":
            self.settings.set("sound", arg)
            self.sounds.play("test", self.look)
        elif action == "tone_next":
            keys = list(TONES)
            cur = self.settings.get("sound")
            nxt = keys[(keys.index(cur) + 1) % len(keys)] if cur in keys else keys[1]
            self.settings.set("sound", nxt)
            self.sounds.play("test", self.look)
        elif action == "volume":
            self.settings.set("volume", arg)
            self.sounds.play("test", self.look)
        elif action == "night_sound":
            if arg in ("quiet", "same"):
                self.settings.set("quiet_at_night", arg == "quiet")
            else:
                self.settings.set("tap_sound", arg == "tap_on")
        elif action == "phrases":
            self.settings.set("phrases", bool(arg))
        elif action == "animations":
            if arg == "boot":
                self.start_boot(self.anim_clock())
                self.replay_boot = True
            else:
                self.settings.set("animations", arg)
        elif action == "sound_test":
            if not self.sounds.speaker:
                self.say("No speaker found. Plug in a USB speaker, then restart the screen.", 5)
            else:
                self.sounds.play("test", self.look)
        elif action == "choose_toggle":
            shown = list(self.shown_looks())
            if arg in shown and len(shown) > 1:
                shown.remove(arg)
            elif arg not in shown:
                shown.append(arg)
            self.settings.set("looks_shown", shown)
        elif action == "night_look":
            options = [None] + self.shown_looks()
            cur = self.settings.get("night_look")
            nxt = options[(options.index(cur) + 1) % len(options)] if cur in options else options[1]
            self.settings.set("night_look", nxt)
        elif action == "night_hours":
            pairs = [(22, 7), (21, 7), (23, 7), (22, 6), (20, 8)]
            cur = (int(self.settings.get("night_from") or 22),
                   int(self.settings.get("night_to") or 7))
            nxt = pairs[(pairs.index(cur) + 1) % len(pairs)] if cur in pairs else pairs[0]
            self.settings.set("night_from", nxt[0])
            self.settings.set("night_to", nxt[1])
        elif action == "head_off":
            name = "extruder" if arg == 0 else "extruder%d" % arg
            self.gcode("SET_HEATER_TEMPERATURE HEATER=%s TARGET=0" % name, "Head %d's heater off" %
                       (arg + 1))
        elif action == "new_file":
            self.new_file = None
            self.act("file", arg)
        elif action == "sensors":
            self.overlay, self.sensor_states = "sensors", None
            self._last["sensors"] = 0.0
        elif action in ("swap", "fixed"):
            self.overlay, self.overlay_arg = action, arg
        elif action == "swap_done":
            info = errors.explain(self.overlay_arg) or {}
            self.settings.set(
                "swap", {
                    "module": info.get("module"), "from": info.get("head"), "to": arg,
                    "code": self.overlay_arg, "when": self.clock()
                })
            self.say(
                "Swap noted. Print again and this screen will tell you where the fault shows up.", 6
            )
            self.overlay = "error"
        elif action == "fixed_pick":
            code = self.overlay_arg
            steps = (errors.explain(code) or {}).get("steps") or []
            fixes = dict(self.settings.get("fixes") or {})
            if arg >= 0 and arg < len(steps):
                fixes[code] = {"step": steps[arg][:200], "when": self.clock()}
            else:
                fixes.pop(code, None)
            self.settings.set("fixes", dict(list(fixes.items())[-30:]))
            self.say("Noted. It shows first next time." if arg >= 0 else "Noted.", 3)
            self.dismissed.add(code)
            self.overlay = None
        elif action == "plate":
            self.overlay = None
            self.page = "home"
            self.print_plate(*arg)
        else:
            return False
        return True


def duration_words(seconds):
    from .ui import duration_words as words
    return words(seconds)


def rgba_from_canvas(cv):
    """(w, h, rgba) from a canvas: the simulator's made-up file pictures."""
    out = bytearray(cv.w * cv.h * 4)
    for y in range(cv.h):
        for x in range(cv.w):
            r, g, b = cv.get(x, y)
            o = (y * cv.w + x) * 4
            out[o:o + 4] = bytes((r, g, b, 255))
    return cv.w, cv.h, bytes(out)


__all__ = ["More", "rgba_from_canvas", "Canvas", "luminance"]


def shrink(cv, step):
    """A canvas made `step` times smaller by taking every step-th pixel, as an (w, h, rgb) image for blit."""
    w, h = cv.w // step, cv.h // step
    out = bytearray(w * h * 3)
    r, b = (0, 2) if cv.order == "rgbx" else (2, 0)
    for y in range(h):
        o = y * step * cv.w * 4
        row = cv.buf[o:o + w * step * 4]
        d = y * w * 3
        out[d:d + w * 3:3] = row[r::4 * step][:w]
        out[d + 1:d + w * 3:3] = row[1::4 * step][:w]
        out[d + 2:d + w * 3:3] = row[b::4 * step][:w]
    return (w, h, bytes(out))

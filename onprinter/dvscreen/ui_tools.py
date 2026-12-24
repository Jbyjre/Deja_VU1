"""
The printer's own jobs on the Controls page: filament for each head, the calibration runs and setting a heater's
temperature. Every command is one the U1's own software takes, the same ones Deja Vu1's computer app sends
(backend/printer_control.py): AUTO_FEEDING EXTRUDER=n feeds a head, T0 to T3 picks a head, BED_MESH_CALIBRATE
maps the bed, SHAPER_CALIBRATE tunes the vibration compensation, PID_CALIBRATE tunes a heater and
SET_HEATER_TEMPERATURE sets a target. The printer can refuse any of them; a refusal shows in its own words.

A running calibration gets a card with real steps, never a made-up percentage: a step is ticked only when the printer
shows it happened (its axes report homed, its heater reached the target, its command came back finished).

Jobs that only Snapmaker's screen guides (unloading, reading a spool's tag, flow and the head offsets, which need
hands on the nozzles) open that screen instead of pretending.
"""

import time

from . import icons, spool, walls
from .canvas import font, mix, rgb
from .ui_style import Style, nice_name

# the screen stops here; the printer refuses anything above its own limit
NOZZLE_MAX, BED_MAX = 300, 110
PRESETS = (("PLA", 60, 210), ("PETG", 80, 240), ("TPU", 50, 225))

CALIBRATIONS = {
    "mesh": {
        "title": "Bed map",
        "about": "Homes, then probes the plate to measure how flat it is.",
        "short": "Measures how flat the plate is",
        "clear": True,
        "seconds": 1800,
    },
    "shaper": {
        "title": "Vibration",
        "about": "Shakes the head along X and Y to tune smoother fast moves.",
        "short": "Tunes smoother fast moves",
        "clear": True,
        "seconds": 1800,
    },
    "pid_head": {
        "title": "Heater tune: head",
        "about": "Heats the head in use to 210° and tunes how it holds that temperature.",
        "clear": False,
        "seconds": 1800,
    },
    "pid_bed": {
        "title": "Heater tune: bed",
        "about": "Heats the bed to 60° and tunes how it holds that temperature.",
        "clear": False,
        "seconds": 2400,
    },
}


def elapsed_words(seconds):
    seconds = max(0, int(seconds))
    if seconds < 60:
        return "%d s" % seconds
    if seconds < 3600:
        return "%d min %02d s" % (seconds // 60, seconds % 60)
    return "%d h %02d min" % (seconds // 3600, (seconds % 3600) // 60)


def heater_name(index):
    return "extruder" if index == 0 else "extruder%d" % index


class Tools(Style):
    # the calibration running now: {"key", "started", "done": None/True/False, "said", "peak"}
    job = None
    pending_targets = None  # heater -> target just sent, shown until the printer reports it

    # -- what the Controls page offers ---------------------------------------------------------------------------
    def tool_tiles(self, busy):
        if busy:
            return [("Temperatures", "heat", "temps_open", None, "normal", self.temps_summary())]
        job = self.job
        took = elapsed_words(self.clock() - job["started"]) if job and job["done"] is None else None
        calib_sub = ("Running %s" % took, took) if took else None
        return [("Filament", "spool", "filament_open", None, "normal", self.filament_summary()),
                ("Calibrate", "axes", "calibrate_open", None, "normal", calib_sub),
                ("Temperatures", "heat", "temps_open", None, "normal", self.temps_summary())]

    def filament_summary(self):
        heads = self.state.get("heads") or []
        loaded = sum(1 for hd in heads if hd.get("loaded"))
        return "%d of %d loaded" % (loaded, len(heads)) if heads else None

    def temps_summary(self):
        hd = self.active_head() if hasattr(self, "active_head") else None
        bed = self.state.get("bed") or {}
        bits = []
        if hd and hd.get("temp") is not None:
            bits.append("%d°" % round(hd["temp"]))
        if bed.get("temp") is not None:
            bits.append("%d°" % round(bed["temp"]))
        return " · ".join(bits) or None

    # -- filament -------------------------------------------------------------------------------------------------
    def inset_fill(self):
        """A card inside a sheet: a step lighter (or darker on white) than the sheet itself."""
        sheet = mix(self.c("wall_top"), self.c("panel"),
                    min(0.25,
                        float(self.look["panel_alpha"]) * 1.5))
        return mix(sheet, self.c("text"), 0.07)

    def flange_colour(self):
        return mix(self.c("wall_bottom"), self.c("text"), 0.30 if self.is_light() else 0.22)

    def overlay_filament(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        busy = self.state.get("state") in ("printing", "paused")
        cv.text(x, y, "Filament", self.c("text"), f["t"])
        heads = self.state.get("heads") or []
        n = max(1, len(heads))
        gap = 8
        cw = (w - gap * (n - 1)) / n
        top = y + font(f["t"]).line + 8
        bottom = self.h - 70
        bh = 30
        # {head index: '#RRGGBB'} from the colour checker
        seen_by = getattr(self, "colours", None) or {}
        lines_h = font(f["b"]).line + font(f["s"]).line * (2 if seen_by else 1)
        size = int(max(26, min(cw - 18, 66, bottom - top - 26 - lines_h - bh - 14)))
        for i, hd in enumerate(heads):
            cx = x + i * (cw + gap)
            active = hd.get("active")
            if active:
                cv.rrect(cx,
                         top,
                         cw,
                         bottom - top,
                         self.look["radius"],
                         self.soft_selected()[0],
                         border=self.c("accent"))
            else:
                cv.rrect(cx, top, cw, bottom - top, self.look["radius"], self.inset_fill())
            col = rgb(hd["color"]) if hd.get("color") else self.c("track")
            empty = hd.get("loaded") is False
            turning = active and self.state.get("state") == "printing"
            spool.draw(cv, cx + cw / 2, top + 10 + size / 2, size, col,
                       self.phase(3.0) if (turning or not busy) and self.motion() != "off" else 0.0,
                       empty=empty, flange=self.flange_colour())
            ty = top + 16 + size
            cv.text_center(cx + cw / 2,
                           ty,
                           hd.get("label") or "Head %d" % (i + 1),
                           self.c("text"),
                           f["b"],
                           maxw=cw - 8)
            ty += font(f["b"]).line
            t = hd.get("temp")
            mat = hd.get("material") or ("Empty" if empty else "Unknown")
            if t is not None:
                mat += " · %d°" % round(t)
            cv.text_center(cx + cw / 2, ty, mat, self.c("muted"), f["s"], maxw=cw - 8)
            self.checker_line(cv, cx, cw, ty + font(f["s"]).line, hd,
                              seen_by.get(hd.get("index", i)), f["s"])
            by = bottom - bh - 8
            half = (cw - 16) / 2
            self.button(
                cv, cx + 6, by, half, bh, "Feed", "feed", i, enabled=not busy, fontname="small"
            )
            if active:
                cv.text_center(cx + 10 + half * 1.5,
                               by + (bh - font("small").line) / 2,
                               "In use",
                               self.c("accent"),
                               "small",
                               maxw=half)
            else:
                self.button(cv,
                            cx + 10 + half,
                            by,
                            half,
                            bh,
                            "Use",
                            "head_pick",
                            i,
                            enabled=not busy,
                            fontname="small")
        note = "During a print the heads change by themselves." if busy else \
            "Unloading and reading a spool's tag are on Snapmaker's screen."
        cv.paragraph(x, self.h - 58, note, self.c("muted"), w - 140, f["s"], max_lines=2)
        self.button(cv, self.w - 24 - 120, self.h - 62, 120, 40, "Close", "close")

    def checker_line(self, cv, cx, cw, y, hd, seen, fontname):
        """What the colour checker sees on this head: a dot in that colour and its name, amber when it differs from
        what the printer reports. A note only: nothing here stops a print."""
        if not seen:
            return
        from .ui import colour_name
        from . import colourcheck
        words = colour_name(seen).capitalize()
        differs = hd.get("color") and colourcheck.verdict(seen, hd["color"]) == "different"
        ink = self.c("warn") if differs else self.c("text")
        fh = font(fontname).line
        tw = min(cw - 44, font(fontname).width(words))
        left = cx + (cw - tw - 36) / 2
        mid = y + fh / 2
        # the checker's eye, then what it sees
        icons.draw(cv, "eye", left + 7, mid, 14, self.c("muted"))
        cv.disc(left + 23, mid, 6, self.c("muted"))
        cv.disc(left + 23, mid, 5, rgb(seen))
        cv.text(left + 34, y, words, ink, fontname, maxw=cw - 44)

    # -- temperatures ---------------------------------------------------------------------------------------------
    def heater_rows(self):
        rows = []
        for hd in self.state.get("heads") or []:
            rows.append((heater_name(hd["index"]), hd.get("label") or "Head %d" %
                         (hd["index"] + 1), hd, NOZZLE_MAX, "nozzle"))
        rows.append(("heater_bed", "Bed", self.state.get("bed") or {}, BED_MAX, "bed"))
        return rows

    def target_of(self, heater, reading):
        pend = (self.pending_targets or {}).get(heater)
        if pend is not None:
            if abs((reading.get("target") or 0) - pend[0]) < 0.5 or self.clock() - pend[1] > 5:
                self.pending_targets.pop(heater, None)
            else:
                return pend[0]
        return reading.get("target") or 0

    def overlay_temps(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Temperatures", self.c("text"), f["t"])
        rows = self.heater_rows()
        top = y + font(f["t"]).line + 6
        chips_h = 34
        bottom = self.h - 62 - chips_h - 10
        rh = min(40, (bottom - top) / max(1, len(rows)))
        bw = 40
        for i, (heater, label, reading, top_limit, icon) in enumerate(rows):
            ry = top + i * rh
            mid = ry + rh / 2
            t = reading.get("temp")
            target = self.target_of(heater, reading)
            heating = target and t is not None and t < target - 2
            colour = self.c("warn") if heating else (self.c("text") if target else self.c("muted"))
            icons.draw(cv, icon, x + 10, mid, 16, colour, self.phase(1.6) if heating else 0.0)
            cv.text(x + 26, mid - font(f["s"]).line / 2, label, self.c("text"), f["s"], maxw=90)
            now = ("%d°" % round(t)) if t is not None else "-"
            cv.text(x + 112, mid - font(f["b"]).line / 2, now, colour, f["b"])
            if heating:
                frac = max(0.0, min(1.0, (t - 25) / max(1.0, target - 25)))
                cv.bar(x + 112, mid + font(f["b"]).line / 2, 44, 3, frac, self.c("track"),
                       self.c("warn"))
            rx = x + w
            self.button(cv,
                        rx - 52,
                        ry + 3,
                        52,
                        rh - 6,
                        "Off",
                        "temp_set", (heater, 0),
                        fontname="small",
                        enabled=bool(target))
            self.button(cv,
                        rx - 52 - 6 - bw,
                        ry + 3,
                        bw,
                        rh - 6,
                        "+5",
                        "temp_set", (heater,
                                     min(top_limit,
                                         (target or 0) + 5 if target else self.start_target(icon))),
                        fontname="small")
            word = ("%d°" % round(target)) if target else "Off"
            tw = 62
            cv.text_center(rx - 52 - 6 - bw - 6 - tw / 2, mid - font(f["b"]).line / 2, word,
                           self.c("text") if target else self.c("muted"), f["b"])
            self.button(cv,
                        rx - 52 - 6 - bw - 6 - tw - 6 - bw,
                        ry + 3,
                        bw,
                        rh - 6,
                        "-5",
                        "temp_set", (heater, max(0, (target or 0) - 5)),
                        fontname="small",
                        enabled=bool(target))
        cy = self.h - 62 - chips_h - 4
        cwid = (w - 140 - 8 * len(PRESETS)) / len(PRESETS)
        for i, (name, bed, noz) in enumerate(PRESETS):
            self.button(cv,
                        x + i * (cwid + 8),
                        cy,
                        cwid,
                        chips_h,
                        "%s %d°" % (name, noz),
                        "temp_preset", (bed, noz),
                        fontname="small")
        self.button(cv, x + w - 132, cy, 132, chips_h, "All off", "cool", fontname="small")
        cv.paragraph(x,
                     self.h - 58,
                     "A preset heats the head in use and the bed (PLA 60°, PETG 80°, TPU 50°).",
                     self.c("muted"),
                     w - 140,
                     f["s"],
                     max_lines=2)
        self.button(cv, self.w - 24 - 120, self.h - 62, 120, 40, "Close", "close")

    def start_target(self, icon):
        return 60 if icon == "bed" else 200

    def set_target(self, heater, target):
        self.pending_targets = dict(self.pending_targets or {})
        self.pending_targets[heater] = (target, self.clock())
        name = "the bed" if heater == "heater_bed" else \
            "head %d" % (1 if heater == "extruder" else int(heater[len("extruder"):]) + 1)
        self.gcode("SET_HEATER_TEMPERATURE HEATER=%s TARGET=%d" % (heater, target),
                   ("%s off" % name.capitalize()) if not target else "Heating %s to %d°" %
                   (name, target),
                   on_fail=lambda: (self.pending_targets or {}).pop(heater, None))

    # -- the dashboard layout: dials like a car's ----------------------------------------------------------------
    def dial(self, cv, cx, cy, r, thick, frac, colour, ticks=10, target=None, shine=None):
        """One dial: the arc, tick marks inside it, a mark for the set temperature and a bright tip where it ends."""
        # a plain arc: no glowing tip
        walls.arc(cv, cx, cy, r, thick, frac, self.c("track"), colour, shine=None)
        muted = self.c("muted")
        for i in range(ticks + 1):
            major = i in (0, ticks // 2, ticks)
            x0, y0 = walls.arc_point(cx, cy, r - thick - 3, i / ticks)
            x1, y1 = walls.arc_point(cx, cy, r - thick - (10 if major else 6), i / ticks)
            cv.line(x0, y0, x1, y1, muted, 2 if major else 1)
        if target is not None:
            x0, y0 = walls.arc_point(cx, cy, r + 2, target)
            x1, y1 = walls.arc_point(cx, cy, r - thick - 1, target)
            cv.line(x0, y0, x1, y1, self.c("text"), 3)
        if frac > 0.004:
            tx, ty = walls.arc_point(cx, cy, r - thick / 2.0, min(1.0, frac))
            cv.disc(tx, ty, thick / 2.0 + 1.5, mix(colour, self.c("text"), 0.55))

    def heat_dial(self, cv, cx, cy, r, name, reading, most):
        """A small temperature dial, 0 to `most` degrees, amber while heating and green once it holds."""
        f = self.fonts()
        reading = reading or {}
        t, target = reading.get("temp"), reading.get("target") or 0
        heating = bool(target) and t is not None and t < target - 2
        idle = mix(self.c("track"), self.c("text"), 0.45)
        colour = self.c("warn") if heating else (self.c("accent") if target else idle)
        shine = (self.phase(1.6), self.c("text")) if heating and self.motion() != "off" else None
        thick = max(6, r // 6)
        self.dial(cv, cx, cy, r, thick, (t or 0) / float(most), colour, ticks=6,
                  target=(target / float(most)) if target else None, shine=shine)
        word = "%d°" % round(t) if t is not None else "-"
        big = f["t"] if font(f["t"]).width(word) < 2 * (r - thick) - 14 else f["b"]
        cv.text_center(cx, cy - font(big).line // 2 - 2, word, self.c("text"), big)
        cv.text_center(cx, cy + r * 0.56, name, self.c("muted"), f["s"])
        cv.text_center(cx, cy + r * 0.56 + font(f["s"]).line,
                       ("to %d°" % round(target)) if target else "off",
                       self.c("warn") if heating else self.c("muted"), f["s"])

    def home_gauges(self, cv, x, y, w, h, busy):
        f = self.fonts()
        s = self.state
        strip = 56
        gh = h - strip - 8
        r = int(min(gh / 1.72, 104))
        cx, cy = w / 2.0, y + 6 + r
        thick = max(10, r // 8)
        paused = s.get("state") == "paused"
        prog = s.get("progress", 0) if busy else (1.0 if s.get("state") == "complete" else 0.0)
        moving = busy and not paused and self.motion() != "off"
        self.dial(cv, cx, cy, r, thick, prog, self.c("warn") if paused else self.c("accent"),
                  shine=(self.phase(2.8), self.c("text")) if moving else None)
        inner = 2 * (r - thick) - 24
        left, done_at, layer = self._job_lines()
        if busy:
            pct = "%d%%" % round(prog * 100)
            big = "huge" if font("huge").width(pct) < inner else "big"
            cv.text_center(cx, cy - r * 0.62, pct, self.c("text"), big)
            if paused:
                words = "Paused"
            elif left:
                words = "%s left" % duration_words(left)
            else:
                words = "%s so far" % duration_words(s.get("duration") or 0)
            wy = cy - r * 0.62 + font(big).line + 2
            cv.text_center(
                cx, wy, words, self.c("warn") if paused else self.c("text"), f["b"], maxw=inner
            )
            if done_at and not paused:
                cv.text_center(cx,
                               wy + font(f["b"]).line,
                               "Done at %s" % done_at,
                               self.c("muted"),
                               f["s"],
                               maxw=inner)
            readout = self.fun_line("printing", layer or s.get("message"))
        else:
            ready = "Ready" if s.get("state") != "error" else "Needs a look"
            cv.text_center(cx, cy - r * 0.50, ready, self.c("text"), f["t"])
            last = nice_name(s.get("filename") or "")
            cv.text_center(cx,
                           cy - r * 0.50 + font(f["t"]).line + 4,
                           ("Last: " + last) if last else "No print yet",
                           self.c("muted"),
                           f["s"],
                           maxw=inner)
            readout = self.fun_line("done" if s.get("state") == "complete" else "idle")
        # When nothing prints, the middle of the dial is empty: the line sits there, clear of the ring.
        ry = cy + r * (0.38 if busy else 0.08)
        if self.hint():
            self.draw_hint(cv, cx - r * 0.62, ry, r * 1.24, lines=2, bottom=y + h - strip - 2)
        elif readout:
            fnt = font(f["s"])
            for i, line in enumerate(fnt.wrap(readout, r * 1.24)[:2]):
                cv.text_center(cx, ry + i * (fnt.line + 1), line, self.c("muted"), f["s"])
        colw = cx - r - 20
        sr = int(min(44, colw / 2 - 2, (gh - 50) / 1.9))
        for side, (name, reading, most) in enumerate((("Nozzle", self.active_head(), NOZZLE_MAX),
                                                       ("Bed", s.get("bed"), BED_MAX))):
            sx = 10 + colw / 2 if side == 0 else w - 10 - colw / 2
            self.heat_dial(cv, sx, y + 10 + sr, sr, name, reading, most)
        by, bh = y + gh - 40, 40
        if busy:
            self.button(cv, 10, by, colw, bh, "Resume" if paused else "Pause",
                        "resume" if paused else "pause", None, "accent" if paused else "normal")
            self.button(cv, w - 10 - colw, by, colw, bh, "Stop", "cancel_ask", None, "danger")
        else:
            self.button(cv, 10, by, colw, bh, "Print", "nav", "files", "accent")
            self.button(cv, w - 10 - colw, by, colw, bh, "Light " +
                        ("off" if s.get("light") else "on"), "light")
        self.heads_strip(cv, 10, y + h - strip, w - 20, strip - 4, show_target=False)

    # -- calibration ----------------------------------------------------------------------------------------------
    def overlay_calibrate(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Calibrate", self.c("text"), f["t"])
        busy = self.state.get("state") in ("printing", "paused")
        running = self.job and self.job["done"] is None
        rows = [("mesh", "axes"), ("shaper", "fan"), ("pid", "heat")]
        top = y + font(f["t"]).line + 6
        rh = (self.h - 70 - top) / len(rows)
        for i, (key, icon) in enumerate(rows):
            ry = top + i * rh
            cv.rrect(x, ry, w, rh - 6, self.look["radius"], self.inset_fill())
            info = CALIBRATIONS["pid_head" if key == "pid" else key]
            title = "Heater tune" if key == "pid" else info["title"]
            about = info.get("short", "")
            about_w = w - (210 if key == "pid" else 160)
            if key == "pid":   # the long sentence where it fits, the short one in the larger looks
                about = next(
                    (words for words in ("How steady a heater holds its heat", "Steady heater heat",
                                         "Steady heat") if font(f["s"]).width(words) <= about_w),
                    "Steady heat")
            icons.draw(cv, icon, x + 20, ry + (rh - 6) / 2, 20, self.c("accent"), 0.0)
            cv.text(x + 40, ry + 6, title, self.c("text"), f["b"], maxw=w - 200)
            cv.text(
                x + 40, ry + 8 + font(f["b"]).line, about, self.c("muted"), f["s"], maxw=about_w
            )
            ok = not busy and not running
            if key == "pid":
                self.button(cv,
                            x + w - 160,
                            ry + (rh - 6) / 2 - 17,
                            74,
                            34,
                            "Head",
                            "calib_ask",
                            "pid_head",
                            fontname="small",
                            enabled=ok)
                self.button(cv,
                            x + w - 80,
                            ry + (rh - 6) / 2 - 17,
                            74,
                            34,
                            "Bed",
                            "calib_ask",
                            "pid_bed",
                            fontname="small",
                            enabled=ok)
            else:
                self.button(cv,
                            x + w - 110,
                            ry + (rh - 6) / 2 - 17,
                            104,
                            34,
                            "Start",
                            "calib_ask",
                            key,
                            fontname="small",
                            enabled=ok)
        by = self.h - 62
        if running:
            self.button(cv, x, by, 200, 40, "Show the running one", "job_open", fontname="small")
        else:
            self.button(
                cv, x, by, 236, 40, "Flow and head offsets", "snapmaker_ask", fontname="small"
            )
        self.button(cv, self.w - 24 - 120, by, 120, 40, "Close", "close")

    def overlay_calib_confirm(self, cv):
        f = self.fonts()
        key = self.overlay_arg
        info = CALIBRATIONS.get(key) or CALIBRATIONS["mesh"]
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, info["title"] + "?", self.c("text"), f["t"], maxw=w)
        yy = cv.paragraph(x, y + font(f["t"]).line + 6, info["about"], self.c("text"), w,
                          f["b"]) + 6
        if info["clear"]:
            yy = cv.paragraph(x, yy,
                              "Take everything off the plate first: the head moves all over it.",
                              self.c("warn"), w, f["s"]) + 4
        cv.paragraph(
            x, yy, "The printer is busy until it finishes. You can leave this card and come back.",
            self.c("muted"), w, f["s"])
        by = self.h - 30 - 54
        self.button(cv, x, by, (w - 8) / 2, 44, "Back", "calibrate_open")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 44, "Start", "calib_go", key,
                    "accent")

    def script_for(self, key):
        s = self.state
        if key == "mesh":
            return "BED_MESH_CALIBRATE" if s.get("homed") == "xyz" else "G28\nBED_MESH_CALIBRATE"
        if key == "shaper":
            return "SHAPER_CALIBRATE"
        if key == "pid_bed":
            return "PID_CALIBRATE HEATER=heater_bed TARGET=60"
        hd = self.active_head() or {"index": 0}
        return "PID_CALIBRATE HEATER=%s TARGET=210" % heater_name(hd["index"])

    def start_job(self, key):
        if self.state.get("state") in ("printing", "paused"):
            self.say("Not during a print", bad=True)
            return
        if self.job and self.job["done"] is None:
            self.overlay = "job"
            return
        hd = self.active_head() or {"index": 0}
        job = {"key": key, "started": self.clock(), "done": None, "said": "", "heated": False,
               "homed_at_start": self.state.get("homed") == "xyz", "head": hd["index"]}
        self.job = job
        self.overlay = "job"
        script = self.script_for(key)

        def work():
            ok, said = self.client.gcode(script, wait=CALIBRATIONS[key]["seconds"])
            with self.lock:
                job["done"] = bool(ok)
                job["said"] = said
                job["ended"] = self.clock()
                self.dirty = True
            title = CALIBRATIONS[key]["title"]
            self.say(("%s finished" % title) if ok else "Refused: " + said,
                     bad=not ok,
                     seconds=4 if ok else 8)
        self._async(work)

    def job_steps(self):
        """(words, done) for each step of the running job, ticked from what the printer reports."""
        job = self.job
        s = self.state
        finished = job["done"] is True
        if job["key"] in ("mesh", "shaper"):
            homed = s.get("homed") == "xyz" or finished
            work = "Probe the plate" if job["key"] == "mesh" else "Shake along X, then Y"
            return [("Home the axes", homed), (work, finished), ("Keep the result", finished)]
        if job["key"] == "pid_bed":
            reading = s.get("bed") or {}
        else:
            reading = next(
                (hd for hd in s.get("heads") or [] if hd["index"] == job.get("head", 0)), {}
            )
        t, target = reading.get("temp"), reading.get("target") or 0
        if target and t is not None and t >= target - 2:
            job["heated"] = True
        return [("Heat up", job["heated"] or finished), ("Cycle around the target", finished),
                ("Keep the result", finished)]

    def overlay_job(self, cv):
        f = self.fonts()
        job = self.job
        x, y, w = self.sheet(cv, 30)
        if not job:
            self.overlay = None
            return
        info = CALIBRATIONS[job["key"]]
        cv.text(x, y, info["title"], self.c("text"), f["t"], maxw=w - 120)
        end = job.get("ended") if job["done"] is not None else self.clock()
        took = elapsed_words(end - job["started"])
        if job["done"] is None:
            state_words, colour = "Running for %s" % took, self.c("accent")
        elif job["done"]:
            state_words, colour = "Finished in %s" % took, self.c("ok")
        else:
            state_words, colour = "The printer refused", self.c("bad")
        cv.text_right(x + w, y + 4, state_words, colour, f["s"])
        steps = self.job_steps()
        done = sum(1 for _, ok in steps if ok)
        top = y + font(f["t"]).line + 14
        # one bar in as many parts as there are steps: a part fills only when the printer shows that step done
        seg_w = (w - 6 * (len(steps) - 1)) / len(steps)
        for i, (_, ok) in enumerate(steps):
            sx = x + i * (seg_w + 6)
            cv.rrect(sx, top, seg_w, 8, 4, self.c("track"))
            if ok:
                cv.rrect(sx, top, seg_w, 8, 4, self.c("ok") if job["done"] else self.c("accent"))
            elif i == done and job["done"] is None and self.motion() != "off":
                # the step under way: a soft light runs along its part, so it reads as working, not stuck
                p = self.phase(1.8)
                lx = sx + (seg_w - 30) * p
                cv.rrect(lx, top, 30, 8, 4, mix(self.c("track"), self.c("accent"), 0.55))
        yy = top + 20
        for i, (words, ok) in enumerate(steps):
            mark = "check" if ok else ("play" if i == done and job["done"] is None else None)
            if mark:
                icons.draw(cv, mark, x + 9, yy + font(f["b"]).line / 2, 16,
                           self.c("ok") if ok else self.c("accent"), 0.0)
            else:
                cv.circle(x + 9, yy + font(f["b"]).line / 2, 3, self.c("muted"))
            cv.text(x + 26,
                    yy,
                    words,
                    self.c("text") if ok or i == done else self.c("muted"),
                    f["b"],
                    maxw=w - 30)
            yy += font(f["b"]).line + 8
        if job["done"] is False and job.get("said"):
            cv.paragraph(x, yy + 2, job["said"], self.c("bad"), w, f["s"], max_lines=3)
        elif job["done"] is None:
            cv.paragraph(x,
                         yy + 2,
                         "The printer reports each step as it happens.",
                         self.c("muted"),
                         w,
                         f["s"],
                         max_lines=2)
        by = self.h - 30 - 54
        self.button(cv, x + w - 140, by, 140, 44, "Close" if job["done"] is not None else "Hide",
                    "job_close")

    # -- taps -----------------------------------------------------------------------------------------------------
    def act_tools(self, action, arg):
        """Returns True when the action was one of these."""
        if action == "filament_open":
            self.overlay, self.overlay_arg = "filament", arg
        elif action == "feed":
            if self.state.get("state") in ("printing", "paused"):
                self.say("Not during a print", bad=True)
            else:
                self.gcode("AUTO_FEEDING EXTRUDER=%d" % int(arg), "Feeding head %d" %
                           (int(arg) + 1))
        elif action == "head_pick":
            if self.state.get("state") in ("printing", "paused"):
                self.say("Not during a print", bad=True)
            else:
                self.gcode("T%d" % int(arg), "Changing to head %d" % (int(arg) + 1))
        elif action == "temps_open":
            self.overlay = "temps"
        elif action == "temp_set":
            heater, target = arg
            self.set_target(heater, int(target))
        elif action == "temp_preset":
            bed, noz = arg
            hd = self.active_head() or {"index": 0}
            self.set_target("heater_bed", bed)
            self.set_target(heater_name(hd["index"]), noz)
        elif action == "calibrate_open":
            self.overlay = "calibrate"
        elif action == "calib_ask":
            self.overlay, self.overlay_arg = "calib_confirm", arg
        elif action == "calib_go":
            self.start_job(arg)
        elif action == "job_open":
            self.overlay = "job"
        elif action == "job_close":
            if self.job and self.job["done"] is not None:
                self.job = None
            self.overlay = None
        else:
            return False
        self.dirty = True
        return True


def duration_words(seconds):
    from .ui import duration_words as words      # ui imports this module, so look it up when needed
    return words(seconds)


__all__ = ["Tools", "CALIBRATIONS", "elapsed_words", "time"]

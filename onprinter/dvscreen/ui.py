"""
The printer screen itself: pages, overlays and what each tap does. Immediate mode: every frame is drawn from the
latest printer state, and each drawn button records where it is so a tap finds it.

Nothing here blocks a print the printer would accept. Notes about colours or materials are only notes, and the
Print button is always there; Cancel asks once because it can't be undone, and that is the only question asked.
"""

import math
import os
import threading
import time

try:
    from urllib.parse import unquote_plus
except ImportError:  # a very small Python without urllib
    def unquote_plus(text):
        return text.replace("+", " ")

from . import device, errors, filemeta, icons, looks, offline, phrases, safety, sound, spool, startup
from .canvas import font, luminance, mix, rgb
from .ui_offline import Offline
from .ui_private import IP_URL, Private
from .ui_safe import Recovery
from .ui_stock import Stock
from .ui_stock_pages import TOP
from .ui_style import nice_name

BUTTON_ICONS = {
    "pause": "pause", "resume": "play", "cancel_ask": "stop", "cancel_yes": "stop",
    "light": "light", "print": "play", "phone": "phone", "heat": "heat", "cool": "fan",
    "home": "home", "sensors": "eye", "choose": "layers", "mix": "mix", "sound_test": "speaker",
    "refresh": "spool", "fw_restart": "settings", "swap": "spool", "snapmaker_ask": "home"
}
TABS = [("home", "Home"), ("files", "Print"), ("controls", "Controls"), ("help", "Help"),
        ("settings", "Settings")]
NAMED = [("black", (20, 20, 20)), ("white", (245, 245, 245)), ("grey", (128, 128, 128)),
         ("red", (220, 40, 40)), ("orange", (245, 140, 30)), ("yellow", (240, 210, 40)),
         ("green", (40, 170, 70)), ("teal", (20, 160, 150)), ("blue", (40, 90, 220)),
         ("light blue", (110, 180, 240)), ("purple", (130, 60, 190)), ("pink", (240, 120, 170)),
         ("brown", (120, 75, 40)), ("beige", (220, 200, 160))]


def colour_name(hexstr):
    if not hexstr:
        return "unknown colour"
    c = rgb(hexstr)
    return min(NAMED, key=lambda n: sum((a - b) ** 2 for a, b in zip(c, n[1])))[0]


def duration_words(seconds):
    if seconds is None:
        return "-"
    m = int(round(seconds / 60.0))
    if m < 60:
        return "%d min" % max(0, m)
    return "%d h %02d min" % (m // 60, m % 60)


def _split(v):
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str) and v:
        return [p.strip() for p in v.replace(",", ";").split(";")]
    return []


def view_key(s):
    """What the screen shows of a state, rounded the way it is drawn: a new frame only when this changes (CPU)."""
    heads = tuple((h.get("material"), h.get("color"), h.get("active"), h.get("loaded"),
                   round(h.get("temp") or 0), round(h.get("target") or 0))
                  for h in s.get("heads") or [])
    bed = s.get("bed") or {}
    left = s.get("left")
    return (s.get("connected"), s.get("why"), s.get("state"), s.get("filename"),
            round((s.get("progress") or 0) * 100), round(left / 60) if left else None,
            s.get("message"), s.get("layer"), s.get("layers"), s.get("speed"),
            round(bed.get("temp") or 0), round(bed.get("target") or 0), s.get("light"),
            tuple(p.get("code") for p in s.get("problems") or []), heads,
            round((s.get("chamber") or {}).get("temp")
                  or 0), None if s.get("fan") is None else round(s["fan"] * 100),
            tuple(round(v, 1) for v in s["pos"]) if s.get("pos") else None, s.get("homed"),
            int((s.get("stale") or 0) // 2))


HISTORY_KEEP = 20          # problems remembered on the printer, newest first
# the same code again within ten minutes is the same event (a restart of this screen, say)
HISTORY_GAP_S = 600


def _clean_history(rows):
    """The saved list of past problems, keeping only entries this screen could have written."""
    out = []
    for r in rows if isinstance(rows, list) else []:
        if (isinstance(r, dict) and isinstance(r.get("code"), str)
                and isinstance(r.get("seen"), (int, float))):
            row = {
                "code": r["code"][:40], "message": str(r.get("message") or "")[:200],
                "seen": float(r["seen"])
            }
            ctx = r.get("ctx")
            if isinstance(ctx, dict):
                row["ctx"] = {
                    k: ctx[k]
                    for k in ("file", "progress", "layer", "layers", "head", "temp")
                    if k in ctx and isinstance(ctx[k], (str, int, float))
                }
            out.append(row)
    return out[:HISTORY_KEEP]


def grouped_history(rows):
    """One row per code, newest first, with how many times it was seen and when first, so a problem that keeps coming
    back stands out."""
    out, by_code = [], {}
    for r in rows:
        g = by_code.get(r["code"])
        if g is None:
            g = by_code[r["code"]] = dict(r, times=0, first=r["seen"])
            out.append(g)
        g["times"] += 1
        g["first"] = min(g["first"], r["seen"])
    return out


class App(Recovery, Private, Offline, Stock):
    def __init__(self,
                 client,
                 settings,
                 w=480,
                 h=320,
                 phone_url="",
                 custom_looks=None,
                 clock=time.time,
                 gcode_dir="/home/lava/printer_data/gcodes",
                 backlight=None,
                 version="",
                 run_async=True):
        self.client = client
        self.settings = settings
        self.w, self.h = w, h
        self.phone_url = phone_url
        self.custom_looks = custom_looks
        self.looks = looks.all_looks(custom_looks)
        self.clock = clock
        self.gcode_dir = gcode_dir
        self.backlight = backlight
        self.version = version
        self.run_async = run_async
        # the program replaces it with one that keeps a file (safety.py)
        self.trouble = safety.Trouble()
        self.state = {"connected": False}
        self.page = "home"
        # the first start says hello
        self.overlay = None if settings.get("welcomed") else "welcome"
        self.overlay_arg = None
        # which of a problem's help links the phone sheet shows (errors.help_links)
        self.phone_pick = 0
        self.hits = []
        self.toast = None
        self.files = None
        self.file_meta = {}
        self.scroll = {"files": 0, "help": 0, "error": 0, "file": 0}
        self.dismissed = set()
        self.history = _clean_history(settings.get("history"))
        self.pause_hidden_for = None
        # the Wi-Fi signal, 0 to 1, or None (the picture maker sets its own)
        self.read_wifi = device.wifi_level
        self._wifi = (-99.0, None)
        self.scan = None
        self.scan_file = None
        self.exit_code = None
        self.dirty = True
        self.pressed = None
        self.lock = threading.RLock()
        self.more_init()

    # -- look helpers -----------------------------------------------------------------------------------------
    @property
    def look(self):
        key = self.look_key()
        return self.tuned(self.looks.get(looks.RETIRED.get(key, key), self.looks["glass"]))

    def c(self, key):
        v = self.look.get(key)
        return rgb(v) if v else None

    @property
    def layout(self):
        return self.look.get("layout", "roomy")

    def fonts(self):
        if self.look.get("text_size") == "large":
            return {"s": "body", "b": "title", "t": "title", "x": "big"}
        if self.layout == "big":
            return {"s": "body", "b": "title", "t": "big", "x": "huge"}
        if self.layout == "dense":
            return {"s": "small", "b": "small", "t": "body", "x": "big"}
        return {"s": "small", "b": "body", "t": "title", "x": "big"}

    def panel(self, cv, x, y, w, h, tint=None, r=None):
        lk = self.look
        if self.surface(cv, x, y, w, h, r, tint=tint, strength=0.45 if tint else None):
            return
        cv.rrect(x, y, w, h, lk["radius"], tint or self.c("panel"), alpha=float(lk["panel_alpha"]),
                 rim=self.c("rim"), border=self.c("border"))

    def button(
        self, cv, x, y, w, h, label, action, arg=None, kind="normal", fontname=None, enabled=True
    ):
        lk = self.look
        if kind == "accent":
            fill, fg, alpha = self.c("accent"), self.c("accent_text"), 1.0
        elif kind == "danger":
            (fill, fg), alpha = self.danger_colours(final=action == "cancel_yes"), 1.0
        elif kind == "selected":
            (fill, fg), alpha = self.soft_selected(), 1.0
        else:
            fill, fg = self.c("panel"), self.c("text")
            alpha = min(1.0, float(lk["panel_alpha"]) + 0.08)
        if not enabled:
            fg = self.c("muted")
        if self.pressed_on(action, arg):
            fill = mix(fill, self.c("text"), 0.25)
        r = min(lk["radius"], h // 2)
        if kind == "selected" or (kind == "danger" and action != "cancel_yes"):
            cv.rrect(
                x, y, w, h, r, fill, border=mix(fill, fg, 0.45) if kind == "selected" else None
            )
        elif not self.surface(cv, x, y, w, h, r, tint=None if kind == "normal" else fill,
                              strength=None if kind == "normal" else 0.9, rim=kind == "normal"):
            if kind == "normal" and self.material() != "flat" and not self.pressed_on(action, arg):
                # one step up from the card it sits on, so it reads as a key
                fill = mix(fill, self.c("text"), 0.07)
            cv.rrect(x, y, w, h, r, fill, alpha=alpha,
                     rim=self.c("rim") if kind == "normal" else None,
                     border=self.c("border") if kind == "normal" else None)
        f = fontname or self.fonts()["b"]
        icon = (BUTTON_ICONS.get(action)
                if self.icon_mode() == "full" and w >= 64 and h >= 26 else None)

        def room(name, with_icon):
            return w - 22 - int(font(name).line * 0.8) if with_icon else w - 12

        # Step down a size until the words fit beside the icon; if even the small size can't, the words win over the icon.
        sizes = [f] + [
            n for n in ("body", "small") if n != f and (n == "small" or f not in ("small", ))
        ]
        for name in sizes:
            f = name
            if font(f).width(label) <= room(f, icon):
                break
        if icon and font(f).width(label) > room(f, icon):
            icon = None
            for name in sizes:
                f = name
                if font(f).width(label) <= room(f, None):
                    break
        fh = font(f).line
        if icon:
            isz = int(fh * 0.8)
            lw = min(font(f).width(label), w - 22 - isz)
            left = x + (w - (isz + 6 + lw)) / 2
            icons.draw(cv, icon, left + isz / 2, y + h / 2, isz, fg, 0.0, bg=fill)
            cv.text(left + isz + 6, y + (h - fh) / 2, label, fg, f, maxw=lw + 1)
        else:
            cv.text_center(x + w / 2, y + (h - fh) / 2, label, fg, f, maxw=w - 10)
        if enabled:
            self.hits.append((x, y, w, h, action, arg))

    def pressed_on(self, action, arg):
        return bool(self.pressed) and self.pressed[:2] == (action, arg)

    # -- state ------------------------------------------------------------------------------------------------
    def update(self, state):
        with self.lock:
            old = self.state
            self.state = state
            if state.get("connected"):
                self.offline_since = None
            elif self.offline_since is None:
                self.offline_since = self.clock()
            self.note_chamber(state)
            before = set(p["code"] for p in old.get("problems", []))
            added = False
            for p in state.get("problems", []):
                recent = any(h["code"] == p["code"] and self.clock() - h["seen"] < HISTORY_GAP_S
                             for h in self.history)
                if p["code"] not in before and not recent:
                    self.history.insert(
                        0, {
                            "code": p["code"], "message": str(p.get("message")
                                                              or "")[:200], "seen": self.clock(),
                            "ctx": self.problem_context(old if old.get("connected") else state)
                        })
                    self.note_problem(p["code"], self.clock())
                    del self.history[HISTORY_KEEP:]
                    added = True
            if added:
                # kept across restarts: a Halt restarts the printer
                self.settings.set("history", list(self.history))
            new_codes = [
                p["code"] for p in state.get("problems", []) if p["code"] not in self.dismissed
            ]
            if new_codes and self.overlay not in ("error", "cancel", "snapmaker"):
                self.overlay, self.overlay_arg = "error", new_codes[0]
                self.scroll["error"] = 0
            if state.get("state") == "paused" and old.get("state") != "paused":
                self.pause_hidden_for = None
            if (state.get("state") in ("printing", "paused")
                    and state.get("filename") != self.scan_file):
                self._start_scan(state.get("filename"))
            if view_key(state) != view_key(old):
                self.dirty = True
            if old.get("connected") and state.get("connected"):
                for event in sound.changes(old, state)[:1]:
                    self.notify(event)
                self.queue_offer(old, state)
            wake = (
                state.get("state") != old.get("state")
                and state.get("state") in ("paused", "complete", "error")
            ) or bool(
                new_codes and set(new_codes) - set(p["code"] for p in old.get("problems", []))
            )
            return wake

    def _start_scan(self, filename):
        from . import moon
        self.scan_file = filename
        self.scan = None
        path = os.path.join(self.gcode_dir, filename or "")
        if not filename or not os.path.isfile(path):
            return

        def work():
            got = moon.scan_pauses(path)
            with self.lock:
                if self.scan_file == filename:
                    self.scan = got
                    self.dirty = True
        self._async(work)

    def next_stop(self):
        """(minutes or None, note) for the next pause the file asks for, or None."""
        from . import moon
        s = self.state
        if not self.scan or s.get("state") not in ("printing", "paused"):
            return None
        left = s.get("left")
        return moon.next_pause(self.scan,
                               s.get("file_position") or 0, left / 60.0 if left else None)

    def _async(self, fn):
        if self.run_async:
            threading.Thread(target=safety.shielded(self.trouble, "a background job", fn),
                             daemon=True).start()
        else:
            fn()

    def say(self, text, seconds=3.0, bad=False):
        self.toast = (text, self.clock() + seconds, bad)
        self.dirty = True

    def send(self, what, done_words, **params):
        def work():
            ok, said = self.client.command(what, **params)
            self.say(done_words if ok else "Refused: " + said, bad=not ok, seconds=3 if ok else 6)
        self._async(work)

    def gcode(self, script, done_words, wait=None, on_fail=None):
        """Send a script. When the printer refuses, `on_fail` takes back whatever the screen showed ahead of the answer, so a
        refused 'heat to 80' never stays on screen as if the printer had agreed."""
        def work():
            ok, said = self.client.gcode(script,
                                         wait=wait or (120 if script.startswith("G28") else None))
            if not ok and on_fail:
                with self.lock:
                    on_fail()
                    self.dirty = True
            self.say(done_words if ok else "Refused: " + said, bad=not ok, seconds=3 if ok else 6)
        self._async(work)

    # -- input ------------------------------------------------------------------------------------------------
    def hit(self, x, y):
        for hx, hy, hw, hh, action, arg in reversed(self.hits):
            if hx <= x < hx + hw and hy <= y < hy + hh:
                return action, arg
        return None

    def press(self, x, y):
        h = self.hit(x, y)
        self.pressed = (h[0], h[1], x, y) if h else None
        self.dirty = True

    def release(self, x, y):
        p = self.pressed
        self.pressed = None
        self.dirty = True
        if not p:
            return
        h = self.hit(x, y)
        if h and h == p[:2]:
            self.sounds.play("tap", self.look, self.at_night())
            self.act(*h)

    def drag(self, dy):
        key = {"files": "files", "help": "help"}.get(self.page)
        if self.overlay in ("error", "file"):
            key = self.overlay
        if key and abs(dy) > 2:
            self.scroll[key] = max(0, self.scroll[key] - int(dy))
            self.pressed = None
            self.dirty = True

    def act(self, action, arg=None):
        s = self.state
        self.dirty = True
        if (self.act_safe(action, arg) or self.act_private(action, arg) or self.act_offline(action, arg) \
                or self.act_stock(action, arg) or self.act_tools(action, arg) \
                or self.act_plus(action, arg) or self.act_settings(action, arg) or self.act_more(action, arg) \
                or self.act_tube(action, arg)):
            return
        if action == "nav":
            if arg == "controls" and not getattr(self, "_keep_tab", False):
                self.control_tab, self._tab_from = "control", None
            self.begin_slide(self.page, arg)
            self.page, self.overlay = arg, None
            if arg == "files":
                self.load_files()
            elif arg == "settings":
                # Settings opens on its menu, as Snapmaker's screen does
                self.settings_tab = "menu"
                self._once("wifi", self.read_wifi_state)
                # A look sent from Deja Vu1 (a phone or the computer) shows the next time Settings opens, no restart
                self.looks = looks.all_looks(self.custom_looks)
        elif action == "close":
            if self.overlay == "error" and self.overlay_arg:
                self.dismissed.add(self.overlay_arg)
            if self.overlay == "pause" or (self.overlay is None and s.get("state") == "paused"):
                self.pause_hidden_for = s.get("filename")      # the pause card's Hide
            self.overlay = None
        elif action == "error":
            self.overlay, self.overlay_arg = "error", arg
            self.scroll["error"] = 0
        elif action == "pause":
            self.send("pause", "Pausing")
        elif action == "resume":
            self.send("resume", "Resuming")
            self.overlay = None
        elif action == "fw_restart":
            self.send("firmware_restart", "Restarting the printer's firmware")
            self.overlay = None
        elif action == "cancel_ask":
            self.overlay = "cancel"
        elif action == "cancel_yes":
            self.overlay = None
            self.send("cancel", "Cancelling the print")
        elif action == "light":
            self.gcode("SET_LED LED=cavity_led WHITE=%d" % (0 if s.get("light") else 1),
                       "Light off" if s.get("light") else "Light on")
        elif action == "heat":
            bed, nozzle = arg
            head = next((h["index"] for h in s.get("heads", []) if h.get("active")), 0)
            name = "extruder" if head == 0 else "extruder%d" % head
            self.gcode(
                "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=%d\n"
                "SET_HEATER_TEMPERATURE HEATER=%s TARGET=%d"
                % (bed, name, nozzle),
                "Heating the bed to %d° and head %d to %d°" % (bed, head + 1, nozzle),
            )
        elif action == "cool":
            self.gcode("TURN_OFF_HEATERS", "Heaters off")
        elif action == "home":
            self.gcode("G28", "Homing")
        elif action == "speed":
            self.gcode("M220 S%d" % arg, "Speed %d%%" % arg)
        elif action == "file":
            self.overlay, self.overlay_arg = "file", arg
            self.scroll["file"] = 0
            if arg not in self.file_meta:
                def work():
                    meta = self.merged_meta(arg, self.client.metadata(arg))
                    with self.lock:
                        self.file_meta[arg] = meta
                        self.dirty = True
                self._async(work)
        elif action == "print":
            self.overlay = None
            self.page = "home"
            self.send("start", "Starting %s" % arg, filename=arg)
        elif action == "scroll":
            key = "error" if self.overlay == "error" else self.page
            self.scroll[key] = max(0, self.scroll.get(key, 0) + arg)
        elif action == "look":
            self.settings.set("look", arg)
        elif action == "sleep":
            self.settings.set("sleep_minutes", arg)
        elif action == "bright":
            self.settings.set("brightness", arg)
            if self.backlight:
                self.backlight.level(arg)
        elif action == "phone":
            self.overlay, self.overlay_arg = "phone", arg
            self.phone_pick = 0
        elif action == "phone_pick":
            self.phone_pick = arg
        elif action == "snapmaker_ask":
            self.overlay = "snapmaker"
        elif action == "snapmaker_yes":
            self.exit_code = 3
        elif action == "refresh":
            self.load_files()

    def load_files(self):
        def work():
            rows = self.client.files()
            with self.lock:
                self.files = rows
                self.dirty = True
        self._async(work)

    # -- drawing ----------------------------------------------------------------------------------------------
    def render(self, cv):
        with self.lock:
            self.hits = []
            cv.set_clip()
            if self.booting():
                startup.draw(cv, (self.c("wall_top"), self.c("wall_bottom"), self.c("text"),
                                  self.c("accent"), self.c("muted")), self.state, self.boot_marks,
                             self.anim_clock(), self.boot_started, self.version or "",
                             self.motion() != "off")
                self.dirty = False
                return
            if self.glance and self.state.get("state") in ("printing", "paused"):
                self.draw_glance(cv)
                self.dirty = False
                return
            if self.overlay == "tube":
                # A video fills the screen: draw only the player, a few times a second (ui_tube.py).
                self.overlay_tube(cv)
                self.draw_toast(cv, 50)
                self.dirty = False
                return
            self.wall(cv)
            stock = self.stocky()
            top = TOP if stock else (34 if self.layout == "big" else 28)
            nav = 0 if stock else {"big": 58, "dense": 40}.get(self.layout, 50)
            if stock:
                self.stock_bar(cv)
            else:
                self.top_bar(cv, top)
            area = (0, top, self.w, self.h - top - nav)
            if not self.state.get("connected"):
                self.page_offline(cv, *area)
            else:
                lift = (self.rise(0) if stock and
                        not (self.page == "home" or
                             (self.page == "controls" and self.control_tab == "control")) else 0)
                if lift:
                    cv.set_clip(0, top, self.w, self.h - top)
                getattr(self, "page_" + self.page)(cv, area[0], area[1] + lift, area[2], area[3])
                self.apply_slide(cv, top, self.h - nav)
            cv.set_clip()
            if not stock:
                self.nav_bar(cv, nav)
            cv.set_clip()
            card = (not self.overlay and self.state.get("state") == "paused" and self.page == "home" and \
                self.pause_hidden_for != self.state.get("filename"))
            self.note_overlay(self.overlay or ("pause" if card else None))
            under = bytes(cv.buf) if self.opening() is not None else None
            if self.overlay:
                getattr(self, "overlay_" + self.overlay)(cv)
            elif card:
                self.overlay_pause(cv)
            self.apply_opening(cv, under)
            self.draw_toast(cv, nav)
            self.last_frame = bytes(cv.buf)
            self.dirty = False

    def state_words(self):
        s = self.state
        if not s.get("connected"):
            return offline.words(s.get("why"), self.offline_seconds(),
                                 s.get("detail") or "")[0], self.c("muted")
        st = s.get("state")
        if st == "printing":
            return "Printing %d%%" % round(s.get("progress", 0) * 100), self.c("accent")
        if st == "paused":
            return "Paused", self.c("warn")
        if st == "error" or s.get("problems"):
            return "Needs a look", self.c("bad")
        if st == "complete":
            return "Finished", self.c("ok")
        if st == "cancelled":
            return "Cancelled", self.c("muted")
        return "Ready", self.c("ok")

    def wifi(self):
        """The Wi-Fi signal, read again at most every ten seconds."""
        at, level = self._wifi
        now = self.anim_clock()
        if abs(now - at) >= 10:
            try:
                level = self.read_wifi()
            except Exception:       # a reader that fails shows no Wi-Fi, never a wrong one
                level = None
            self._wifi = (now, level)
        return level

    def active_head(self):
        heads = self.state.get("heads") or []
        for hd in heads:
            if hd.get("active"):
                return hd
        return heads[0] if heads else None

    def top_temp(self, cv, rx, cy, name, reading, fnt):
        """One reading on the top bar, drawn leftwards from rx: an icon, the temperature, and while it heats a thin
        bar under the number that fills as it nears the set temperature. Returns where it ended on the left."""
        reading = reading or {}
        t, target = reading.get("temp"), reading.get("target") or 0
        word = "%d°" % round(t) if t is not None else "-"
        heating = bool(target) and t is not None and t < target - 2
        hot = bool(target) or (t is not None and t >= 50)
        colour = self.c("warn") if heating else (self.c("text") if hot else self.c("muted"))
        tw = font(fnt).width(word)
        x = rx - tw
        ty = cy - font(fnt).line // 2
        cv.text(x, ty, word, colour, fnt)
        if heating:
            start = min(t, target) if t is not None else 0
            frac = max(0.0, min(1.0, (start - 25) / max(1.0, target - 25)))
            by = ty + font(fnt).line
            cv.rrect(x, by, tw, 2, 1, mix(self.c("wall_top"), self.c("text"), 0.18))
            cv.rrect(x, by, max(2, int(tw * frac)), 2, 1, self.c("warn"))
        moving = (heating or (name == "nozzle" and self.state.get("state") == "printing")) and \
            self.icon_mode() != "off"
        icons.draw(cv, name, x - 10, cy, 15, colour,
                   self.phase(1.4 if name == "nozzle" else 2.2) if moving else 0.0)
        return x - 20

    def top_bar(self, cv, h):
        f = self.fonts()
        words, colour = self.state_words()
        icon = self.status_icon()
        if icon and self.icon_mode() != "off":
            icons.draw(cv, icon, 14, h // 2, 16, colour, self.phase(1.6), bg=self.c("wall_top"))
        else:
            cv.circle(14, h // 2, 5, colour)
        left = 26 + cv.text(26, (h - font(f["b"]).line) // 2, words, self.c("text"), f["b"])
        small = "body" if self.layout == "big" else "small"
        now = self.clock()
        clock = time.strftime("%H:%M", time.localtime(now))
        cv.text_right(self.w - 10, (h - font(f["b"]).line) // 2, clock, self.c("muted"), f["b"])
        x = self.w - 10 - font(f["b"]).width(clock) - 12
        if self.state.get("connected"):
            level = self.wifi()
            if level is not None:
                bars = 0 if level < 0.12 else 1 if level < 0.4 else 2 if level < 0.7 else 3
                wc = self.c("muted") if bars else self.c("bad")
                icons.draw(cv, "wifi", x - 8, h // 2, 15, wc, (0.1, 0.1, 0.4, 0.0)[bars])
                if bars and self.motion() != "off":      # the dot breathes while the link is up
                    a = 0.35 + 0.65 * (0.5 - 0.5 * math.cos(self.phase(2.6) * 6.2832))
                    cv.circle(x - 8, h // 2 + 6, 1.6, mix(self.c("wall_top"), self.c("accent"), a))
                x -= 24
            x = self.top_temp(cv, x, h // 2, "bed", self.state.get("bed"), small) - 4
            x = self.top_temp(cv, x, h // 2, "nozzle", self.active_head(), small)
        room = x - 8 - (left + 12)
        if self.note() and room > 90:
            nh = font("small").line + 6
            self.draw_note(cv, left + 12, (h - nh) // 2, min(room, 260))

    def draw_toast(self, cv, nav):
        if not self.toast:
            return
        text, until, bad = self.toast
        if self.clock() > until:
            self.toast = None
            return
        f = self.fonts()["b"]
        lines = font(f).wrap(text, self.w - 60)[:3]
        th = len(lines) * (font(f).line + 2) + 16
        y = self.h - nav - th - 6
        cv.rrect(20, y, self.w - 40, th, 12,
                 self.c("bad") if bad else mix(self.surface_colour(), self.c("text"), 0.14))
        fg = (255, 255, 255) if bad else self.c("text")
        for i, line in enumerate(lines):
            cv.text_center(self.w / 2, y + 8 + i * (font(f).line + 2), line, fg, f)

    # -- pages ------------------------------------------------------------------------------------------------
    def page_home(self, cv, x, y, w, h):
        busy = self.state.get("state") in ("printing", "paused")
        getattr(self, "home_" + self.layout)(cv, x, y, w, h, busy)

    def fun_line(self, kind, fact=None):
        """A rotating home line. While printing it takes turns with `fact` (the layer): 7 s of fact, 5 s of fun."""
        if not self.settings.get("phrases"):
            return fact
        now = self.anim_clock()
        if fact and kind == "printing" and now % 12.0 < 7.0:
            return fact
        return phrases.pick(kind, now)

    def _job_lines(self):
        s = self.state
        left = s.get("left")
        done_at = time.strftime("%H:%M", time.localtime(self.clock() + left)) if left else None
        layer = (("Layer %s of %s" %
                  (s["layer"], s["layers"])) if s.get("layer") and s.get("layers") else None)
        return left, done_at, layer

    def stop_words(self):
        nxt = self.next_stop()
        if not nxt:
            return None
        mins, note = nxt
        when = (("in about %s"
                 % duration_words(mins * 60)) if mins is not None else "later in this print")
        return "Next stop %s%s" % (when, (": " + note) if note else "")

    def heads_strip(self, cv, x, y, w, h, show_target=True):
        f = self.fonts()
        heads = self.state.get("heads") or []
        n = max(1, len(heads))
        cw = (w - 8 * (n - 1)) / n
        for i, hd in enumerate(heads):
            cx = x + i * (cw + 8)
            # the head in use: lightly tinted with a highlight ring, as a chosen option
            if hd.get("active"):
                cv.rrect(cx,
                         y,
                         cw,
                         h,
                         self.look["radius"],
                         self.soft_selected()[0],
                         border=self.c("accent"))
            else:
                self.panel(cv, cx, y, cw, h)
            col = rgb(hd["color"]) if hd.get("color") else self.c("track")
            empty = hd.get("loaded") is False
            turning = (hd.get("active") and self.state.get("state") == "printing"
                       and self.motion() != "off")
            self.hits.append((cx, y, cw, h, "filament_open", i))     # a head opens its filament
            if h < 64:
                spool.draw(cv,
                           cx + 18,
                           y + h // 2,
                           24,
                           col,
                           self.phase(3.0) if turning else 0.0,
                           empty=empty,
                           flange=self.flange_colour())
                cv.text(cx + 34,
                        y + 5,
                        hd["label"].replace("Head ", "Head "),
                        self.c("muted"),
                        "small",
                        maxw=cw - 38)
                t = hd.get("temp")
                cv.text(cx + 34,
                        y + h - font(f["b"]).line - 4,
                        "%d°" % round(t) if t is not None else "-",
                        self.c("text") if hd.get("target") else self.c("muted"),
                        f["b"],
                        maxw=cw - 38)
                continue
            if (self.icon_mode() != "off" and hd.get("target")
                    and (hd.get("temp") or 0) < hd["target"] - 3):
                icons.draw(cv, "heat", cx + cw - 16, y + 16, 16, self.c("warn"), self.phase(1.2),
                           bg=self.c("panel"))
            r = 9 if self.layout != "big" else 12
            spool.draw(cv,
                       cx + 10 + r,
                       y + 10 + r,
                       2 * r + 6,
                       col,
                       self.phase(3.0) if turning else 0.0,
                       empty=empty,
                       flange=self.flange_colour())
            cv.text(cx + 16 + 2 * r,
                    y + 8,
                    hd["label"].replace("Head ", "H") if self.layout != "roomy" else hd["label"],
                    self.c("text"),
                    f["b"],
                    maxw=cw - 22 - 2 * r)
            t = hd.get("temp")
            temp = "%d°" % round(t) if t is not None else "-"
            if show_target and hd.get("target") and \
                    font(f["b"]).width(temp + " / %d°" % round(hd["target"])) <= cw - 14:
                temp += " / %d°" % round(hd["target"])
            ty = y + h - font(f["b"]).line - 8
            cv.text(cx + 10,
                    ty,
                    temp,
                    self.c("text") if hd.get("target") else self.c("muted"),
                    f["b"],
                    maxw=cw - 14)
            if self.layout != "big" and h > 60 and font(f["b"]).line <= 20:
                mat = hd.get("material") or ("Empty" if hd.get("loaded") is False else "")
                cv.text(cx + 10, y + 12 + 2 * r, mat, self.c("muted"), f["s"], maxw=cw - 14)

    def home_roomy(self, cv, x, y, w, h, busy):
        f = self.fonts()
        s = self.state
        strip_h = 72
        main_h = h - strip_h - 22
        self.panel(cv, 10, y + 8, 312, main_h)
        if busy:
            left, done_at, layer = self._job_lines()
            cv.text(
                24, y + 18, nice_name(s.get("filename") or ""), self.c("text"), f["t"], maxw=284
            )
            pct = "%d%%" % round(s.get("progress", 0) * 100)
            cv.text(24, y + 48, pct, self.c("text"), "huge")
            cv.text(170,
                    y + 56, ("%s left" % duration_words(left)) if left else
                    ("%s so far" % duration_words(s.get("duration") or 0)),
                    self.c("text"),
                    f["b"],
                    maxw=144)
            if done_at:
                cv.text(170, y + 78, "Done at %s" % done_at, self.c("muted"), f["b"])
            cv.bar(24, y + 112, 284, 10, s.get("progress", 0), self.c("track"), self.c("accent"))
            if self.hint():
                self.draw_hint(cv, 24, y + 128, 284, lines=1)
            else:
                line = self.fun_line("printing", layer or s.get("message"))
                if line:
                    cv.text(24, y + 128, line, self.c("muted"), f["s"], maxw=284)
        else:
            cv.text(24, y + 20, "Ready to print" if s.get("state") != "error" else "Needs a look",
                    self.c("text"), f["t"])
            last = nice_name(s.get("filename") or "")
            cv.text(24,
                    y + 46,
                    ("Last: " + last) if last else "Pick a file from the printer's storage.",
                    self.c("muted"),
                    f["b"],
                    maxw=284)
            if self.hint():
                self.draw_hint(cv, 24, y + 70, 284, lines=1)
            else:
                line = self.fun_line("done" if s.get("state") == "complete" else "idle")
                if line:
                    cv.text(24, y + 70, line, self.c("muted"), f["s"], maxw=284)
            self.button(cv, 24, y + main_h - 58, 140, 44, "Print a file", "nav", "files", "accent")
            self.button(cv, 172, y + main_h - 58, 136, 44, "Phone", "phone", None)
        # side panel
        self.panel(cv, 330, y + 8, w - 340, main_h)
        bed = s.get("bed") or {}
        cv.text(344, y + 18, "Bed", self.c("muted"), f["s"])
        bt = bed.get("temp")
        cv.text(344, y + 34, "%d°" % round(bt) if bt is not None else "-", self.c("text"), f["x"])
        if bed.get("target"):
            cv.text(344, y + 72, "to %d°" % round(bed["target"]), self.c("muted"), f["s"])
        if busy:
            label = "Resume" if s.get("state") == "paused" else "Pause"
            self.button(cv, 340, y + main_h - 54, w - 360, 42, label, label.lower(), None,
                        "accent" if label == "Resume" else "normal")
        else:
            self.button(cv, 340, y + main_h - 54, w - 360, 42, "Light " +
                        ("off" if s.get("light") else "on"), "light")
        self.heads_strip(cv, 10, y + 8 + main_h + 8, w - 20, strip_h)

    def home_big(self, cv, x, y, w, h, busy):
        s = self.state
        if busy:
            left, done_at, _layer = self._job_lines()
            cv.text_center(w / 2 - 70, y + 6, "%d%%" % round(s.get("progress", 0) * 100),
                           self.c("text"), "huge")
            cv.text(w / 2 + 20,
                    y + 14,
                    duration_words(left) if left else "-",
                    self.c("text"),
                    "big",
                    maxw=w / 2 - 30)
            cv.text(w / 2 + 20, y + 50, ("left, done %s" % done_at) if done_at else "left",
                    self.c("muted"), "title")
            cv.bar(16, y + 80, w - 32, 14, s.get("progress", 0), self.c("track"), self.c("accent"))
            label = "Resume" if s.get("state") == "paused" else "Pause"
            self.button(cv, 16, y + 102, (w - 44) / 2, 52, label, label.lower(), None, "accent",
                        "big")
            self.button(cv, 28 + (w - 44) / 2, y + 102, (w - 44) / 2, 52, "Stop", "cancel_ask",
                        None, "danger", "big")
            self.draw_hint(cv, 16, y + 158, w - 32, "body", lines=1, bottom=y + h - 62 - 2)
        else:
            cv.text_center(w / 2, y + 8, "Ready", self.c("text"), "huge")
            self.button(cv, 16, y + 80, w - 32, 64, "Print a file", "nav", "files", "accent", "big")
            self.draw_hint(cv, 16, y + 148, w - 32, "body", lines=1, bottom=y + h - 62 - 2)
        self.heads_strip(cv, 10, y + h - 62, w - 20, 56, show_target=False)

    def home_dense(self, cv, x, y, w, h, busy):
        f = self.fonts()
        s = self.state
        self.panel(cv, 8, y + 6, w - 16, 92)
        left, done_at, layer = self._job_lines()
        name = nice_name(s.get("filename") or "") or "No print"
        cv.text(18, y + 12, name, self.c("text"), "body", maxw=w - 140)
        cv.text_right(w - 18, y + 12,
                      "%d%%" % round(s.get("progress", 0) * 100) if busy else self.state_words()[0],
                      self.c("accent"), "body")
        cv.bar(18, y + 34, w - 36, 8,
               s.get("progress", 0) if busy else 0, self.c("track"), self.c("accent"))
        bed = s.get("bed") or {}
        cells = [("Left", duration_words(left) if busy and left else "-"),
                 ("Done at", done_at or "-"),
                 ("Layer", "%s/%s" % (s.get("layer"), s.get("layers")) if s.get("layer") else "-"),
                 ("Speed", "%d%%" % round((s.get("speed") or 1) * 100)),
                 ("Bed", "%s / %s°" %
                  ("%d" % round(bed["temp"]) if bed.get("temp") is not None else "-",
                   round(bed.get("target") or 0)))]
        cw = (w - 36) / len(cells)
        for i, (k, v) in enumerate(cells):
            cv.text(18 + i * cw, y + 50, k, self.c("muted"), f["s"])
            cv.text(18 + i * cw, y + 66, v, self.c("text"), f["s"], maxw=cw - 6)
        rows_y = y + 104
        if self.hint():
            rows_y = self.draw_hint(cv, 14, rows_y, w - 28, lines=1) + 2
        elif s.get("message"):
            cv.text(14, rows_y, s.get("message"), self.c("muted"), f["s"], maxw=w - 28)
            rows_y += 18
        for i, hd in enumerate(s.get("heads") or []):
            ry = rows_y + i * 22
            if ry + 20 > y + h - 44:
                break
            if hd.get("active"):
                cv.rrect(8, ry - 2, w - 16, 22, 4, self.soft_selected()[0], border=self.c("accent"))
            self.dot(cv, 22, ry + 9, 7, rgb(hd["color"]) if hd.get("color") else self.c("track"))
            cv.text(36, ry + 1, hd["label"], self.c("text"), f["s"])
            cv.text(110,
                    ry + 1,
                    hd.get("material") or ("Empty" if hd.get("loaded") is False else "-"),
                    self.c("muted"),
                    f["s"],
                    maxw=90)
            cv.text(210, ry + 1,
                    colour_name(hd.get("color")) if hd.get("color") else "", self.c("muted"),
                    f["s"])
            t = hd.get("temp")
            cv.text_right(
                w - 18, ry + 1, "%s / %d°" %
                ("%d" % round(t) if t is not None else "-", round(hd.get("target") or 0)),
                self.c("text"), f["s"])
        by = y + h - 40
        bw = (w - 16 - 2 * 8) / 3
        if busy:
            paused = s.get("state") == "paused"
            row = [("Resume" if paused else "Pause", "resume" if paused else "pause",
                    "accent" if paused else "normal"),
                   ("Light " + ("off" if s.get("light") else "on"), "light", "normal"),
                   ("Cancel print", "cancel_ask", "danger")]
        else:
            row = [("Print a file", "nav", "accent"),
                   ("Light " + ("off" if s.get("light") else "on"), "light", "normal"),
                   ("Phone", "phone", "normal")]
        for i, (label, action, kind) in enumerate(row):
            self.button(cv, 8 + i * (bw + 8), by, bw, 34, label, action,
                        "files" if action == "nav" else None, kind)

    def page_files(self, cv, x, y, w, h):
        f = self.fonts()
        rows = self.files
        row_h = {"big": 64, "dense": 32}.get(self.layout, 50)
        if self.layout != "dense":
            row_h = max(row_h, font(f["b"]).line + font(f["s"]).line + 18)
        if rows is None:
            if self.files is None and not getattr(self, "_loading", False):
                self.load_files()
            cv.text_center(w / 2, y + h / 2 - 10, "Reading the printer's files", self.c("muted"),
                           f["b"])
            return
        if not rows:
            cv.text_center(w / 2, y + 40, "No print files yet", self.c("text"), f["t"])
            cv.paragraph(
                30, y + 80,
                "Send a sliced file from Deja Vu1, Snapmaker Orca or your phone, then it shows "
                "here.", self.c("muted"), w - 60, f["b"])
            self.button(cv, w / 2 - 70, y + h - 56, 140, 40, "Refresh", "refresh")
            return
        list_w = w - 70
        total = len(rows) * row_h
        self.scroll["files"] = min(self.scroll["files"], max(0, total - h + 12))
        cv.set_clip(0, y, w, h)
        for i, row in enumerate(rows):
            ry = y + 6 + i * row_h - self.scroll["files"]
            if ry + row_h < y or ry > y + h:
                continue
            self.panel(cv, 10, ry, list_w, row_h - 6)
            name = str(row.get("path", ""))
            tx = 22
            if self.layout != "dense" and y <= ry and ry + row_h <= y + h + row_h:
                side = row_h - 14
                under = mix(self.c("wall_top"), self.c("panel"), float(self.look["panel_alpha"]))
                pic = self.picture(name, side, under)
                if pic:
                    cv.blit(pic, 16 + (side - pic[0]) // 2, ry + 4 + (side - pic[1]) // 2)
                tx = 22 + side
            cv.text(tx, ry + 6, nice_name(name), self.c("text"), f["b"], maxw=list_w - tx - 8)
            if self.layout != "dense":
                when = time.strftime("%d %b %H:%M", time.localtime(float(row.get("modified") or 0)))
                kind = "plate file · " if filemeta.is_plate_file(name) else ""
                cv.text(tx,
                        ry + 6 + font(f["b"]).line,
                        "%s%s · %.1f MB" % (kind, when, float(row.get("size") or 0) / 1e6),
                        self.c("muted"),
                        f["s"],
                        maxw=list_w - tx - 8)
            if y <= ry and ry + row_h - 6 <= y + h:
                self.hits.append((10, ry, list_w, row_h - 6, "file", name))
        cv.set_clip()
        most = max(0, total - h + 12)
        self.button(cv,
                    w - 54,
                    y + 8,
                    44, (h - 24) / 2,
                    "↑",
                    "scroll",
                    -row_h * 3,
                    fontname="title",
                    enabled=self.scroll["files"] > 0)
        self.button(cv,
                    w - 54,
                    y + 16 + (h - 24) / 2,
                    44, (h - 24) / 2,
                    "↓",
                    "scroll",
                    row_h * 3,
                    fontname="title",
                    enabled=self.scroll["files"] < most)

    def page_help(self, cv, x, y, w, h):
        f = self.fonts()
        now = self.state.get("problems") or []
        cv.text(14, y + 8, "Problems right now" if now else "No problems right now", self.c("text"),
                f["t"])
        yy = y + 14 + font(f["t"]).line
        live = {p["code"] for p in now}
        before = [p for p in grouped_history(self.history) if p["code"] not in live]
        rows = list(now) + before
        label_at = len(now) if before else -1     # where the "seen before" label goes
        row_h = 12 + font(
            f["b"]).line + (font(f["s"]).line + 2 if self.layout != "dense" else 0) + 6
        room = y + h - 56          # the phone button always keeps its row
        for i, p in enumerate(rows[:6]):
            if i == label_at:
                if yy + font(f["s"]).line + 4 + row_h > room:
                    break
                cv.text(14, yy + (2 if i else 0), "Seen before (kept after a restart):",
                        self.c("muted"), f["s"])
                yy += font(f["s"]).line + (8 if i else 4)
            if yy + row_h > room:
                break
            info = errors.explain(p["code"], p.get("message")) or {}
            self.panel(cv, 10, yy, w - 20, row_h - 6)
            colour = {3: self.c("bad"), 2: self.c("warn")}.get(info.get("level"), self.c("accent"))
            cv.circle(26, yy + (row_h - 6) // 2, 6, colour)
            cv.text(
                40, yy + 6, info.get("headline", p["code"]), self.c("text"), f["b"], maxw=w - 70
            )
            if self.layout != "dense":
                when = (time.strftime("%a %H:%M", time.localtime(p["seen"]))
                        if p.get("seen") else None)
                times = "%d times" % p["times"] if p.get("times", 1) > 1 else None
                line = " · ".join(t for t in (info.get("level_name", ""), times,
                                              errors.label(p["code"]) or "printer message", when)
                                  if t)
                cv.text(40, yy + 6 + font(f["b"]).line, line, self.c("muted"), f["s"], maxw=w - 70)
            self.hits.append((10, yy, w - 20, row_h - 6, "error", p["code"]))
            yy += row_h
        if not rows:
            end = cv.paragraph(
                14, yy + 6,
                "When the printer reports a problem, it opens here in plain words with the "
                "steps to fix it, taken from Snapmaker's own error table.", self.c("muted"), w - 28,
                f["b"])
            yy = end + 8
        hint = "Screen stuck? Hold any corner for 8 seconds for Snapmaker's screen."
        if yy + 2 * font(f["s"]).line + 4 <= room:
            cv.paragraph(14, yy + 4, hint, self.c("muted"), w - 28, f["s"])
        self.button(cv, 14, y + h - 50, 200, 42, "Help on my phone", "phone", None)

    # -- overlays ---------------------------------------------------------------------------------------------
    def sheet(self, cv, pad=12):
        # the page under a sheet takes no taps, not even at its edges
        self.hits = []
        cv.gradient(0, 0, self.w, self.h, mix(self.c("wall_top"), (0, 0, 0), 0.35),
                    mix(self.c("wall_bottom"), (0, 0, 0), 0.35))
        if getattr(self, "overlay_at", None) is not None:
            self.backdrop = bytes(cv.buf)        # what the sheet rises in over (see apply_opening)
        self.sheet_fill = mix(self.c("wall_top"), self.c("panel"),
                              min(0.25,
                                  float(self.look["panel_alpha"]) * 1.5))
        cv.rrect(pad,
                 pad,
                 self.w - 2 * pad,
                 self.h - 2 * pad,
                 self.look["radius"] + 2,
                 self.sheet_fill,
                 rim=self.c("rim"),
                 border=self.c("border") or self.c("track"))
        return pad + 12, pad + 10, self.w - 2 * pad - 24

    def fade_edges(self, cv, x, w, top, bottom, more_above, more_below, colour, depth=14):
        """Words that run on past a scrolling area's edge fade into the sheet instead of ending in a cut line."""
        for i in range(depth):
            a = (i + 1) / float(depth)
            if more_below:
                cv.blend_row(x, x + w, bottom - depth + i, colour, a)
            if more_above:
                cv.blend_row(x, x + w, top + depth - 1 - i, colour, a)

    def overlay_error(self, cv):
        f = self.fonts()
        code = self.overlay_arg
        current = next((p for p in self.state.get("problems", []) if p["code"] == code), None)
        info = (errors.explain(code, (current or {}).get("message"))
                or {"headline": code, "steps": []})
        x, y, w = self.sheet(cv)
        colour = {3: self.c("bad"), 2: self.c("warn")}.get(info.get("level"), self.c("accent"))
        chip = " · ".join(t for t in (info.get("level_name", ""),
                                      errors.label(code) or "printer message") if t)
        cv.rrect(x, y, font("small").width(chip) + 16, 20, 10, colour)
        cv.text(x + 8, y + 2, chip, (0, 0, 0) if luminance(colour) > 0.45 else (255, 255, 255),
                "small")
        yy = cv.paragraph(
            x, y + 26, info.get("headline", ""), self.c("text"), w, f["t"], max_lines=2
        )
        body_top = yy + 2
        body_bottom = self.h - 110
        cv.set_clip(0, body_top, self.w, body_bottom - body_top)
        yy = body_top - self.scroll["error"]
        for line in self.memory_lines(code, info):
            yy = cv.paragraph(x, yy, line, self.c("muted"), w, f["s"], cut=False) + 2
        if info.get("happened"):
            yy = cv.paragraph(x, yy, info["happened"], self.c("text"), w, f["b"], cut=False)
        for i, step in enumerate(info.get("steps", [])):
            cv.text(x, yy + 2, "%d." % (i + 1), self.c("accent"), f["b"])
            yy = cv.paragraph(x + 22, yy + 2, step, self.c("text"), w - 22, f["b"], cut=False)
        if info.get("known_cause"):
            yy = cv.paragraph(x, yy + 4, info["known_cause"], self.c("text"), w, f["b"], cut=False)
        if info.get("printer_said"):
            yy = cv.paragraph(x,
                              yy + 4,
                              "The printer said: " + info["printer_said"],
                              self.c("muted"),
                              w,
                              f["s"],
                              cut=False)
        yy = cv.paragraph(
            x, yy + 4, info.get("effect_words", ""), self.c("muted"), w, f["s"], cut=False
        )
        if info.get("source"):
            yy = cv.paragraph(
                x, yy + 2, "From: " + info["source"], self.c("muted"), w, f["s"], cut=False
            )
        overflow = yy + self.scroll["error"] - body_bottom
        self.fade_edges(cv, x - 2, w + 4, body_top, body_bottom, self.scroll["error"] > 0,
                        overflow - self.scroll["error"] > 0, self.sheet_fill)
        cv.set_clip()
        if overflow > 0:
            self.scroll["error"] = min(self.scroll["error"], overflow + 10)
            self.more_below(cv, x + font("small").width(chip) + 28, y + 2, self.w - 26)
        else:
            self.scroll["error"] = 0
        self.error_extra_buttons(cv, x, self.h - 104, w, code, info)
        by = self.h - 62
        bw = (w - 16) / 3
        if self.state.get("state") == "paused":
            self.button(cv, x, by, bw, 40, "Resume", "resume", None, "accent")
        elif self.state.get("state") == "error":
            # Klipper has shut down or failed to start: a firmware restart is the usual way back.
            self.button(cv,
                        x,
                        by,
                        bw,
                        40,
                        "Restart firmware",
                        "fw_restart",
                        None,
                        "accent",
                        fontname="small")
        else:
            self.button(cv, x, by, bw, 40, "All problems", "nav", "help")
        links = errors.help_links(info)
        self.button(cv, x + bw + 8, by, bw, 40,
                    "Video & help" if info.get("video") else "Help on phone", "phone", links
                    or None)
        self.button(cv, x + 2 * (bw + 8), by, bw, 40, "Got it", "close")

    def overlay_pause(self, cv):
        f = self.fonts()
        s = self.state
        x, y, w = self.sheet(cv, 24)
        cv.text(x, y, "Paused", self.c("warn"), f["t"])
        reason = None
        if s.get("problems"):
            info = errors.explain(s["problems"][0]["code"]) or {}
            reason = info.get("headline")
        reason = reason or s.get("message") or "The print is waiting for you."
        yy = cv.paragraph(
            x, y + font(f["t"]).line + 6, reason, self.c("text"), w, f["b"], max_lines=3
        )
        left, done_at, layer = self._job_lines()
        facts = ["%d%% done" % round(s.get("progress", 0) * 100)]
        if layer:
            facts.append(layer)
        if left:
            facts.append("%s to go" % duration_words(left))
        yy = cv.paragraph(x, yy + 4, " · ".join(facts), self.c("muted"), w, f["s"])
        stop = self.stop_words()
        if stop:
            cv.paragraph(x,
                         yy + 2,
                         stop.replace("Next stop", "After this, the next stop is"),
                         self.c("muted"),
                         w,
                         f["s"],
                         max_lines=2)
        by = self.h - 24 - 54
        if self.icon_mode() != "off":
            icons.draw(cv, "pause", x + w - 14, y + font(f["t"]).line // 2, 20, self.c("warn"), 0.0)
        bar_y = by - 20
        if bar_y > yy + 34:
            done = max(0.0, min(1.0, s.get("progress", 0) or 0))
            cv.rrect(x, bar_y, w, 6, 3, self.c("track"))
            if done > 0.01:
                cv.rrect(x, bar_y, max(6, int(w * done)), 6, 3, self.c("warn"))
        bw = (w - 16) / 3
        self.button(cv, x, by, bw, 42, "Resume", "resume", None, "accent")
        self.button(cv, x + bw + 8, by, bw, 42, "Cancel print", "cancel_ask", None, "danger")
        self.button(cv, x + 2 * (bw + 8), by, bw, 42, "Hide", "close")

    def overlay_cancel(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv, 40)
        cv.text(x, y, "Cancel this print?", self.c("text"), f["t"])
        cv.paragraph(x,
                     y + 34,
                     "It can't be resumed afterwards. %s"
                     % nice_name(self.state.get("filename") or ""),
                     self.c("muted"),
                     w,
                     f["b"],
                     max_lines=3)
        by = self.h - 40 - 54
        self.button(cv, x, by, (w - 8) / 2, 44, "Keep printing", "close")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 44, "Cancel print", "cancel_yes",
                    None, "danger")

    def file_notes(self, meta):
        """What the file wants against what is loaded: notes only, never a reason to refuse."""
        notes = []
        heads = self.state.get("heads") or []
        colours = _split(meta.get("filament_colors") or meta.get("filament_colour"))
        types = _split(meta.get("filament_type"))
        used = set()
        names = _split(meta.get("filament_name"))
        for i, want in enumerate(colours):
            if i >= len(heads):
                if want:
                    notes.append(
                        ("warn",
                         "The file has more colours than the printer has heads (%d)." % len(heads)))
                break
            hd = heads[i]
            want_type = types[i] if i < len(types) else ""
            if not want or (names and i < len(names) and not names[i]):
                continue
            used.add(i)
            if hd.get("loaded") is False:
                notes.append(("warn", "%s is empty; the file uses it for %s %s." %
                              (hd["label"], colour_name(want), want_type)))
            elif hd.get("color") and colour_name(hd["color"]) != colour_name(want):
                notes.append(
                    ("info", "%s has %s, the file was sliced with %s. Fine if that's on purpose." %
                     (hd["label"], colour_name(hd["color"]), colour_name(want))))
            elif (want_type and hd.get("material")
                  and want_type.upper() != str(hd["material"]).upper()):
                notes.append(("info", "%s has %s loaded, the file says %s." %
                              (hd["label"], hd["material"], want_type)))
        return notes

    def finish_if_now(self, meta):
        """(clock time, at night?) for a start right now, or None without an estimate or while busy."""
        if self.state.get("state") in ("printing", "paused"):
            return None
        try:
            secs = float(meta.get("estimated_time") or 0)
        except (TypeError, ValueError):
            return None
        if secs <= 0:
            return None
        at = time.localtime(self.clock() + secs)
        return time.strftime("%H:%M", at), at.tm_hour >= 23 or at.tm_hour < 7

    def overlay_file(self, cv):
        f = self.fonts()
        name = self.overlay_arg
        meta = self.file_meta.get(name)
        x, y, w = self.sheet(cv)
        under = mix(self.c("wall_top"), self.c("panel"),
                    min(0.25,
                        float(self.look["panel_alpha"]) * 1.5))
        pic = self.picture(name, 84, under) if meta is not None else None
        if pic:
            cv.blit(pic, x + w - pic[0], y)
            w -= 96
        cv.text(x, y, nice_name(name), self.c("text"), f["t"], maxw=w)
        yy = y + font(f["t"]).line + 8
        if meta is not None and filemeta.is_plate_file(name):
            return self.plate_card(cv, name, meta, x, yy, w + (96 if pic else 0))
        top, bottom = yy, self.h - 70
        # measure first, so the note about more never covers a line
        cv.set_clip(0, 0, 0, 0)
        end = self._file_body(cv, meta, x, 0, w)
        if end > bottom - top:
            bottom -= font("small").line + 6
        cv.set_clip(0, top, self.w, bottom - top)
        yy = self._file_body(cv, meta, x, top - self.scroll["file"], w)
        overflow = yy + self.scroll["file"] - bottom
        if overflow > 0:
            self.scroll["file"] = min(self.scroll["file"], overflow + 10)
        else:
            self.scroll["file"] = 0
        self.fade_edges(cv, x - 2, w + 4, top, bottom, self.scroll["file"] > 0,
                        overflow - self.scroll["file"] > 0, self.sheet_fill)
        cv.set_clip()
        if overflow > 0:
            self.more_below(cv, x, self.h - 70 - font("small").line - 2, x + w)
        by = self.h - 62
        busy = self.state.get("state") in ("printing", "paused")
        self.button(cv, x, by, (w - 8) / 2, 42, "Back", "close")
        if busy:
            queued = name in self.queue()
            self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 42,
                        "In the queue" if queued else "Print next",
                        "queue_open" if queued else "queue_add", None if queued else name, "accent")
        else:
            self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 42, "Print", "print", name,
                        "accent")

    def _file_body(self, cv, meta, x, yy, w):
        """The file sheet's facts and notes from yy down; returns the y below the last line."""
        f = self.fonts()
        if meta is None:
            cv.text(x, yy, "Reading the file's details", self.c("muted"), f["b"])
        else:
            facts = []
            if meta.get("estimated_time"):
                facts.append("About %s" % duration_words(float(meta["estimated_time"])))
            if meta.get("filament_weight_total"):
                facts.append("%.0f g of filament" % float(meta["filament_weight_total"]))
            if meta.get("layer_height"):
                facts.append("%.2f mm layers" % float(meta["layer_height"]))
            yy = cv.paragraph(x,
                              yy,
                              " · ".join(facts) or "The slicer didn't note the time or weight.",
                              self.c("muted"),
                              w,
                              f["b"],
                              cut=False)
            made = filemeta.slicer_words(meta)
            other = filemeta.for_another_printer(meta)
            if made or other:
                words = ("Sliced in %s" % made) if made else ""
                if other:
                    words += ("%sset up for %s, not a U1. It may still print; check the result." %
                              (". It was " if words else "It was sliced for ", other))
                yy = cv.paragraph(
                    x, yy, words, self.c("warn") if other else self.c("muted"), w, f["s"], cut=False
                )
            end = self.finish_if_now(meta)
            if end:
                words = ("Done about %s if you start now, during the night" if end[1] else
                         "Done about %s if you start now") % end[0]
                yy = cv.paragraph(
                    x, yy, words, self.c("warn") if end[1] else self.c("text"), w, f["s"], cut=False
                )
            yy += 6
            colours = _split(meta.get("filament_colors") or meta.get("filament_colour"))
            for i, col in enumerate(colours[:4]):
                self.dot(cv, x + 10 + i * 30, yy + 10, 10, rgb(col))
            if colours:
                yy += 28
            notes = self.file_notes(meta)
            for level, text in notes[:4]:
                cv.circle(x + 5, yy + font(f["s"]).line // 2, 4,
                          self.c("warn") if level == "warn" else self.c("accent"))
                yy = cv.paragraph(x + 16, yy, text, self.c("text"), w - 16, f["s"], cut=False) + 2
            if notes:
                yy = cv.paragraph(x,
                                  yy + 2,
                                  "These are notes only. Print whenever you're ready.",
                                  self.c("muted"),
                                  w,
                                  f["s"],
                                  cut=False)
        return yy

    def plate_card(self, cv, name, meta, x, yy, w):
        f = self.fonts()
        plates = meta.get("plates")
        busy = self.state.get("state") in ("printing", "paused")
        if plates is None:
            cv.paragraph(
                x, yy,
                "This file couldn't be opened. It may still be copying; try again in a moment.",
                self.c("muted"), w, f["b"])
        elif not plates:
            cv.paragraph(
                x, yy,
                "This is a project that hasn't been sliced yet, so there's nothing to print in it. "
                "Slice it in Snapmaker Orca or Deja Vu1, then send the result.", self.c("text"), w,
                f["b"])
        else:
            yy = cv.paragraph(
                x, yy,
                "A plate file with %d sliced plate%s. Pick one: the screen unpacks it next to "
                "this file, then starts it." % (len(plates), "" if len(plates) == 1 else "s"),
                self.c("muted"), w, f["s"])
            bw = (w - 8) / 2
            for i, member in enumerate(plates[:4]):
                r, col = divmod(i, 2)
                label = "Print plate %s" % member.rsplit("_", 1)[-1].split(".")[0]
                self.button(cv,
                            x + col * (bw + 8),
                            yy + 6 + r * 46,
                            bw,
                            40,
                            label,
                            "plate", (name, member),
                            "accent" if i == 0 else "normal",
                            enabled=not busy)
        self.button(cv, x, self.h - 62, (w - 8) / 2, 42, "Back", "close")

    def overlay_phone(self, cv):
        from . import qr
        f = self.fonts()
        x, y, w = self.sheet(cv)
        links = self.overlay_arg if isinstance(self.overlay_arg, list) else []
        if links:
            # A problem's help: the video first, then the guide, or a search when Snapmaker has no video for it.
            kind, _word, target, what = links[max(0, min(self.phone_pick, len(links) - 1))]
            title = {"video": "Watch it on your phone", "guide": "Read the guide on your phone",
                     "search": "Find a video on your phone"}.get(kind, "Help on your phone")
            if kind == "video" and self.video_offer_ready():
                title = "Watch it here or on a phone"
        else:
            kind, what = None, ""
            target = self.overlay_arg or self.phone_url
            title = "Help on your phone" if self.overlay_arg else "Deja Vu1 on your phone"
        cv.text(x, y, title, self.c("text"), f["t"], maxw=w)
        size = self.h - 2 * 12 - 80
        if target:
            matrix = qr.encode(target)
            if matrix:
                n = len(matrix)
                quiet = 2
                scale = max(1, size // (n + 2 * quiet))
                side = scale * (n + 2 * quiet)
                qx, qy = x, y + font(f["t"]).line + 6
                cv.fill(qx, qy, side, side, (255, 255, 255))
                for r, row in enumerate(matrix):
                    for c_, on in enumerate(row):
                        if on:
                            cv.fill(qx + (c_ + quiet) * scale, qy + (r + quiet) * scale, scale,
                                    scale, (0, 0, 0))
                tx = qx + side + 14
            else:
                tx = x
            tw = self.w - tx - 24
            line = font(f["s"]).line
            limit = self.h - 62 - 6

            def say(text, colour, most):
                # Every line stops above the buttons, whatever the look's text size.
                room = int((limit - yy) // line)
                return (cv.paragraph(tx, yy, text, colour, tw, f["s"], max_lines=min(most, room))
                        if room > 0 else yy)

            yy = y + font(f["t"]).line + 8
            if kind == "search":
                # A long search address is no use to type: give the words to search for instead.
                words = target.split("search_query=", 1)[-1]
                words = " ".join(unquote_plus(words).split())
                yy = say(
                    "Snapmaker has no video for this code. The videos a search finds are other "
                    "people's.",
                    self.c("muted"), 4) + 2
                yy = say("Scan the code, or search YouTube for:", self.c("muted"), 2) + 2
                say(words, self.c("text"), 3)
            else:
                if what:
                    yy = say(what, self.c("text"), 3) + 2
                if self.hides(target):
                    say(
                        "Point your phone's camera at the code. The address stays hidden until you "
                        "press Show address.",
                        self.c("muted"), 4)
                else:
                    yy = say("Point your phone's camera at the code, or type:", self.c("muted"),
                             2) + 4
                    say(target, self.c("text"), 4)
        else:
            cv.paragraph(
                x, y + 40,
                "Deja Vu1's phone page isn't running on this printer right now. It comes with the "
                "install: run the installer again with the phone page switched on.",
                self.c("muted"), w, f["b"])
        bx = self.w - 24 - 120 - 8
        if len(links) > 1:
            # Switch between what there is: Video, Guide, Search.
            for i, (k, word, _t, _w) in reversed(list(enumerate(links))):
                bw = 96
                bx -= bw
                self.button(cv, bx, self.h - 62, bw, 42, word, "phone_pick", i,
                            "normal" if kind == "video" and self.video_offer_ready() else
                            ("accent" if i == self.phone_pick else "normal"))
                bx -= 8
        if kind == "video" and self.video_offer_ready():
            # Deja Vu1 on the computer can send the video to this screen (ui_tube.py).
            self.button(cv, 24, self.h - 62, max(96, bx - 24), 42, "Play here", "tube_play", links,
                        "accent")
        elif target and IP_URL.match(str(target)):
            # The phone page's own address: out of sight unless asked for (ui_private.py).
            shown = self.net_shown()
            self.button(cv, 24, self.h - 62, 150, 42, "Hide address" if shown else "Show address",
                        "hide_net" if shown else "reveal_net", fontname=f["s"])
        self.button(cv, self.w - 24 - 120, self.h - 62, 120, 42, "Close", "close")

    def overlay_snapmaker(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, "Use Snapmaker's screen?", self.c("text"), f["t"], maxw=w)
        by = self.h - 30 - 54
        end = cv.paragraph(
            x, y + 36,
            "Snapmaker's own screen comes up for its settings, updates and wizards. To come back, "
            "hold the bottom left corner for 5 seconds or press Bring it back in Deja Vu1's Printer "
            "screen page. A restart brings it back too.", self.c("muted"), w, f["b"])
        if end + 2 * font(f["s"]).line + 6 <= by:
            cv.paragraph(
                x, end + 4,
                "Holding any corner for 8 seconds switches too, even if this screen stops "
                "responding.", self.c("muted"), w, f["s"])
        self.button(cv, x, by, (w - 8) / 2, 44, "Stay here", "close")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 44, "Switch", "snapmaker_yes", None,
                    "accent")

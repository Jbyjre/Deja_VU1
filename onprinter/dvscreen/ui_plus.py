"""
More of the printer screen: your own changes on top of any look, sound setup with a light flash, a short print
queue, a note for the next person at the printer, and a welcome on the first start.

Nothing here starts a print by itself. The queue only offers the next file when the last one is done, and you
press Start after you have cleared the plate.
"""

from .canvas import font, luminance, mix, rgb
from .ui_style import nice_name
from .ui_tools import Tools

# Your own changes to a look. "Look's" (None) keeps what the look says.
ACCENTS = (None, "#0A84FF", "#30D158", "#FF9F0A", "#FF375F", "#BF5AF2", "#64D2FF")
# The shade each pick takes on a dark look and on a light one, so words in it stay readable (4.5:1 or better).
ACCENT_SHADES = {
    "#0A84FF": ("#6DADFF", "#0961BB"),
    "#30D158": ("#5BC56C", "#007829"),
    "#FF9F0A": ("#EC9412", "#8C5500"),
    "#FF375F": ("#FF7C88", "#AB2E43"),
    "#BF5AF2": ("#CC8BF3", "#8141A4"),
    "#64D2FF": ("#48B9E6", "#006D8F"),
}


def accent_shade(value, look):
    """The shade of a picked highlight that suits this look: lighter on dark walls, deeper on light ones."""
    if value not in ACCENT_SHADES:
        return value
    light = luminance(rgb(look.get("wall_bottom") or "#000000")) > 0.5
    return ACCENT_SHADES[value][1 if light else 0]
TWEAK_ROWS = (
    ("radius", "Corners", ((None, "Look's"), (4, "Square"), (14, "Round"), (22, "Rounder"))),
    ("text_size", "Text", ((None, "Look's"), ("normal", "Normal"), ("large", "Large"))),
    ("wall", "Wall", ((None, "Look's"), ("gradient", "Plain"), ("grid", "Grid"), ("dots", "Dots"),
                      ("stripes", "Stripes"))),
    ("icons", "Icons", ((None, "Look's"), ("full", "All"), ("nav", "Tabs"), ("off", "Off"))),
)
TWEAK_KEYS = ("accent",) + tuple(k for k, _l, _c in TWEAK_ROWS)

# Events that can be switched off one by one, and the ones that can flash the printer's light.
EVENT_WORDS = (("start", "Start"), ("done", "Finish"), ("needs", "Needs you"),
               ("problem", "Problem"), ("file", "New file"), ("soon", "Stop soon"), ("warm",
                                                                                     "Heated"))
FLASH_EVENTS = ("done", "needs", "problem")
FLASH_STEPS = 6               # off and on three times
FLASH_GAP_S = 0.45

QUEUE_MAX = 10
NOTES = ("Please don't start a print", "The plate needs a clean", "A spool is nearly out",
         "This print is for someone: leave it on the plate", "Back soon, leave it running")
NOTE_KEEP_S = 3 * 24 * 3600   # a note older than three days is dropped

AI_GUIDE_URL = "https://github.com/Jbyjre/Deja_VU1/blob/main/frontend/screen-look-ai-guide.md"


def clean_tweaks(data):
    """Only known keys with allowed values, so a hand-edited settings file can't break a look."""
    out = {}
    if not isinstance(data, dict):
        return out
    for key, _label, choices in TWEAK_ROWS:
        allowed = [v for v, _w in choices if v is not None]
        if data.get(key) in allowed:
            out[key] = data[key]
    if data.get("accent") in ACCENTS[1:]:
        out["accent"] = data["accent"]
    return out


class Plus(Tools):
    # -- your own changes on top of a look -----------------------------------------------------------------------
    def tweaks(self):
        return clean_tweaks(self.settings.get("tweaks"))

    def tuned(self, lk):
        """The look with your own changes laid over it. Cached, since the look is read for every colour."""
        tw = self.tweaks()
        if not tw:
            return lk
        key = (id(lk), tuple(sorted((k, str(v)) for k, v in tw.items())))
        cached = getattr(self, "_tuned", None)
        if cached and cached[0] == key:
            return cached[1]
        out = dict(lk)
        for k in ("radius", "text_size", "wall", "icons"):
            if k in tw:
                out[k] = tw[k]
        if "accent" in tw:
            out["accent"] = accent_shade(tw["accent"], lk)
            out["accent_text"] = "#000000" if luminance(rgb(out["accent"])) > 0.45 else "#FFFFFF"
        if out.get("wall") != "gradient":
            out["glow"] = out.get("glow") or out["accent"]
            out["glow2"] = out.get("glow2") or out["wall_bottom"]
        self._tuned = (key, out)
        return out

    def overlay_customise(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        tw = self.tweaks()
        cv.text(x, y, "Make it yours", self.c("text"), f["b"], maxw=w - 150)
        cv.text_right(x + w, y + 3, "Changes any look", self.c("muted"), "small")
        lw = 12 + max(
            font("small").width(t) for t in ("Highlight", ) + tuple(t for _k, t, _c in TWEAK_ROWS))
        yy = y + 30
        cv.text(x, yy + 6, "Highlight", self.c("muted"), "small")
        cx = x + lw + 13
        for value in ACCENTS:
            base = self.looks.get(self.look_key(), self.look)
            col = rgb(accent_shade(value, base)) if value else rgb(base["accent"])
            on = tw.get("accent") == value
            if on:
                cv.disc(cx, yy + 13, 13, self.c("text"))
            self.dot(cv, cx, yy + 13, 10, col)
            if value is None:
                cv.text_center(cx, yy + 6, "L", (0, 0, 0) if luminance(col) > 0.45 else
                               (255, 255, 255), "small")
            self.hits.append((cx - 15, yy - 2, 30, 30, "tweak", ("accent", value)))
            cx += 34
        yy += 32
        for key, label, choices in TWEAK_ROWS:
            cv.text(x, yy + 6, label, self.c("muted"), "small")
            cw = (w - lw - 6 * (len(choices) - 1)) / len(choices)
            for i, (value, words) in enumerate(choices):
                on = tw.get(key) == value
                self.button(cv, x + lw + i * (cw + 6), yy, cw, 26, words, "tweak", (key, value),
                            "selected" if on else "normal", "small")
            yy += 31
        by = self.h - 62
        bw = (w - 16) / 3
        self.button(cv, x, by, bw, 40, "Undo all", "tweak_reset", None, enabled=bool(tw))
        self.button(cv, x + bw + 8, by, bw, 40, "Your own AI", "your_ai", None)
        self.button(cv, x + 2 * (bw + 8), by, bw, 40, "Done", "close", None, "accent")

    def overlay_your_ai(self, cv):
        from . import qr
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "A look from your own AI", self.c("text"), f["b"], maxw=w)
        side = 132
        matrix = qr.encode(AI_GUIDE_URL)
        tx = x
        if matrix:
            n = len(matrix)
            scale = max(1, side // (n + 4))
            size = scale * (n + 4)
            cv.fill(x, y + 30, size, size, (255, 255, 255))
            for r, row in enumerate(matrix):
                for c, dark in enumerate(row):
                    if dark:
                        cv.fill(x + (c + 2) * scale, y + 30 + (r + 2) * scale, scale, scale,
                                (0, 0, 0))
            tx = x + size + 14
        steps = (
            "Scan the code and give the guide to ChatGPT, Claude, Gemini or any AI, with your idea.",
            "It answers with one small file. Open it in Deja Vu1 (Printer screen, Open a file) to "
            "check it.",
            "Send it to the printer from there. It shows here under Choose looks, marked Your AI.")
        yy = y + 30
        for i, step in enumerate(steps):
            cv.text(tx, yy, "%d" % (i + 1), self.c("accent"), f["s"])
            yy = cv.paragraph(tx + 16, yy, step, self.c("text"), x + w - tx - 16, f["s"]) + 6
        by = self.h - 62
        self.button(cv, x, by, (w - 8) / 2, 40, "Back", "customise")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 40, "Done", "close", None, "accent")

    # -- sound and the light ---------------------------------------------------------------------------------------
    def notify(self, event):
        """A printer event: its tune when a speaker and the settings allow it, and a light flash when switched on."""
        muted = self.settings.get("muted_events") or []
        if event in muted:
            return None
        if event in FLASH_EVENTS and self.settings.get("flash_light") and not self.at_night():
            self.flash_light()
        return self.sounds.play(event, self.look, self.at_night())

    def flash_light(self):
        start = self.anim_clock()
        was = bool(self.state.get("light"))
        self._flash = [(start + i * FLASH_GAP_S, (i % 2 == 0) != was) for i in range(FLASH_STEPS)]

    def flash_tick(self, now):
        steps = getattr(self, "_flash", None)
        while steps and steps[0][0] <= now:
            _at, on = steps.pop(0)
            script = "SET_LED LED=cavity_led WHITE=%d" % (1 if on else 0)
            self._async(lambda script=script: self.client.gcode(script))

    def overlay_sound_setup(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        found = self.sounds.speaker
        cv.text(x, y, "Speaker and alerts", self.c("text"), f["b"], maxw=w)
        colour = self.c("ok") if found else self.c("warn")
        self.dot(cv, x + 6, y + 36, 6, colour)
        words = (
            "A speaker is plugged in. Tunes play on the events switched on below." if found else
            "No speaker found. The U1 has no speaker of its own, so plug a USB sound adapter with a "
            "small speaker into a USB port, then press Check again.")
        yy = cv.paragraph(x + 18, y + 28, words, self.c("text"), w - 18, f["s"], max_lines=3) + 6
        cv.text(x, yy + 5, "Alerts for", self.c("muted"), "small")
        lw = 12 + font("small").width("Alerts for")
        muted = self.settings.get("muted_events") or []
        cols = 4
        cw = (w - lw - (cols - 1) * 6) / cols
        for i, (event, label) in enumerate(EVENT_WORDS):
            r, col = divmod(i, cols)
            on = event not in muted
            self.button(cv, x + lw + col * (cw + 6), yy + r * 32, cw, 27, label, "mute_event",
                        event, "selected" if on else "normal", "small")
        yy += 32 * -(-len(EVENT_WORDS) // cols) + 4   # under the last row, however many there are
        cw = (w - lw - 2 * 6) / 3
        cv.text(x, yy + 5, "Light", self.c("muted"), "small")
        flash = bool(self.settings.get("flash_light"))
        self.button(cv, x + lw, yy, 2 * cw + 6, 27, "Flash it on finish and problems",
                    "flash_light", not flash, "selected" if flash else "normal", "small")
        self.button(
            cv, x + lw + 2 * (cw + 6), yy, cw, 27, "Flash now", "flash_now", None, fontname="small"
        )
        by = self.h - 62
        bw = (w - 16) / 3
        self.button(cv, x, by, bw, 40, "Check again", "speaker_check", None)
        self.button(cv, x + bw + 8, by, bw, 40, "Test sound", "sound_test", None)
        self.button(cv, x + 2 * (bw + 8), by, bw, 40, "Done", "close", None, "accent")

    # -- a short queue: it offers the next file, it never starts one ---------------------------------------------
    def queue(self):
        q = self.settings.get("queue")
        return [str(p) for p in q if p][:QUEUE_MAX] if isinstance(q, list) else []

    def queue_add(self, name):
        q = self.queue()
        if name in q:
            self.say("%s is already in the queue." % nice_name(name), 3)
            return
        if len(q) >= QUEUE_MAX:
            self.say(
                "The queue holds %d files. Print or remove one first." % QUEUE_MAX, 4, bad=True
            )
            return
        self.settings.set("queue", q + [name])
        self.say(
            "%s is number %d in the queue. You start it after clearing the plate."
            % (nice_name(name), len(q) + 1),
            5,
        )

    def queue_remove(self, name):
        self.settings.set("queue", [p for p in self.queue() if p != name])

    def queue_offer(self, old, new):
        """When a print finishes and a file waits, show the up-next card. Called on every state change."""
        if new.get("state") == "complete" and old.get("state") != "complete" and self.queue():
            if self.overlay is None:
                self.overlay = "up_next"

    def overlay_up_next(self, cv):
        f = self.fonts()
        q = self.queue()
        x, y, w = self.sheet(cv, 24)
        if not q:
            self.overlay = None
            return
        under = mix(self.c("wall_top"), self.c("panel"),
                    min(0.25,
                        float(self.look["panel_alpha"]) * 1.5))
        pic = self.picture(q[0], 84, under) if hasattr(self, "picture") else None
        if pic:
            cv.blit(pic, x + w - pic[0], y)
            w -= pic[0] + 12
        cv.text(x, y, "Up next", self.c("accent"), f["s"])
        cv.text(x, y + font(f["s"]).line + 2, nice_name(q[0]), self.c("text"), f["t"], maxw=w)
        yy = y + font(f["s"]).line + font(f["t"]).line + 10
        yy = cv.paragraph(
            x,
            yy, "Take the finished print off and check the plate is clean, then start it. "
            "Nothing starts by itself.",
            self.c("muted"),
            w,
            f["s"],
            max_lines=3)
        if len(q) > 1:
            cv.text(x,
                    yy + 4,
                    "Then %d more in the queue." % (len(q) - 1),
                    self.c("muted"),
                    f["s"],
                    maxw=w)
        w = self.w - 2 * 24 - 24
        by = self.h - 24 - 54
        bw = (w - 16) / 3
        self.button(cv, x, by, bw, 42, "Plate's clear, start", "queue_start", q[0], "accent",
                    "small")
        self.button(cv, x + bw + 8, by, bw, 42, "Take it out", "queue_drop", q[0])
        self.button(cv, x + 2 * (bw + 8), by, bw, 42, "Later", "close")

    def overlay_queue(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        q = self.queue()
        cv.text(x, y, "Queue", self.c("text"), f["b"])
        cv.text_right(x + w, y + 3, "%d of %d" % (len(q), QUEUE_MAX), self.c("muted"), "small")
        if not q:
            cv.paragraph(
                x, y + 34,
                "Empty. Open a file while the printer is busy and press Print next to line it "
                "up. When a print finishes, the screen offers the next one; you start it.",
                self.c("muted"), w, f["s"])
        row = 34
        for i, name in enumerate(q[:5]):
            ry = y + 30 + i * row
            cv.text(x, ry + 7, "%d" % (i + 1), self.c("accent"), f["s"])
            cv.text(x + 22, ry + 7, nice_name(name), self.c("text"), f["s"], maxw=w - 130)
            if i:
                self.button(
                    cv, x + w - 98, ry + 2, 44, 28, "Up", "queue_up", name, fontname="small"
                )
            self.button(cv, x + w - 48, ry + 2, 48, 28, "Out", "queue_drop", name, fontname="small")
        if len(q) > 5:
            cv.text(x + 22, y + 30 + 5 * row + 6, "and %d more" % (len(q) - 5), self.c("muted"),
                    "small")
        self.button(cv, x, self.h - 62, w, 40, "Done", "close", None, "accent")

    # -- a note for the next person at the printer --------------------------------------------------------------
    def note(self):
        n = self.settings.get("note")
        if (isinstance(n, dict) and n.get("text") in NOTES
                and self.clock() - float(n.get("when") or 0) < NOTE_KEEP_S):
            return n["text"]
        return None

    def overlay_note(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv)
        cv.text(x, y, "Leave a note on the screen", self.c("text"), f["b"], maxw=w)
        cv.paragraph(x,
                     y + 26,
                     "It shows on Home for the next person, for up to three days.",
                     self.c("muted"),
                     w,
                     "small",
                     max_lines=1)
        cur = self.note()
        for i, text in enumerate(NOTES):
            self.button(cv, x, y + 48 + i * 36, w, 31, text, "note_set", text,
                        "selected" if cur == text else "normal", "small")
        by = self.h - 62
        self.button(
            cv, x, by, (w - 8) / 2, 40, "Clear the note", "note_set", None, enabled=bool(cur)
        )
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 40, "Done", "close", None, "accent")

    def draw_note(self, cv, x, y, w):
        """The note as one line on Home. Returns the height used."""
        text = self.note()
        if not text:
            return 0
        h = font("small").line + 8
        cv.rrect(x, y, w, h, h // 2, mix(self.c("warn"), self.c("wall_bottom"), 0.78))
        self.dot(cv, x + 12, y + h // 2, 4, self.c("warn"))
        cv.text(x + 22, y + 4, "Note: " + text, self.c("text"), "small", maxw=w - 30)
        self.hits.append((x, y, w, h, "note", None))
        return h + 6

    # -- the Controls page gets two more tiles ----------------------------------------------------------------
    def extra_controls(self, busy):
        q = self.queue()
        items = [("Leave a note", "note", "note", None, "normal", None),
                 ("Queue", "queue", "queue_open", None, "normal",
                  ("%d waiting" % len(q)) if q else "Empty")]
        return items

    # -- first start -----------------------------------------------------------------------------------------
    def overlay_welcome(self, cv):
        f = self.fonts()
        step = getattr(self, "welcome_step", 0)
        x, y, w = self.sheet(cv)
        dots_x = x + w - 3 * 14
        for i in range(3):
            self.dot(cv, dots_x + i * 14, y + 8, 4,
                     self.c("accent") if i == step else self.c("track"))
        if step == 0:
            cv.text(x, y, "Hello from Deja Vu1", self.c("text"), f["t"], maxw=w - 50)
            yy = y + font(f["t"]).line + 8
            for line in (
                    "This is a new screen for your U1. It runs on the printer itself, so you don't "
                    "need a computer or your phone open.",
                    "Prints, files, heaters, the light and the printer's own error codes in plain "
                    "words are all here, " +
                ("laid out like Snapmaker's own screen, with more on the Control page's More "
                 "tab." if self.stocky() else "with five tabs along the bottom.")):
                yy = cv.paragraph(x, yy, line, self.c("text"), w, f["s"]) + 6
            room = self.h - 72 - yy
            if room > 50:
                from . import icons
                t = self.anim_clock() if self.motion() != "off" else icons.build_seconds() + 0.5
                sc = min(0.85, room / 130.0)
                icons.build_loop(cv, x + w / 2, int(yy + room / 2 + 50 * sc), sc, t,
                                 (self.c("wall_bottom"), self.c("text"), self.c("accent")))
            nxt = "Next"
        elif step == 1:
            cv.text(x, y, "Pick a look to start", self.c("text"), f["t"], maxw=w - 50)
            keys = [k for k in ("enhanced", "big", "daylight", "contrast") if k in self.looks]
            tw = (w - 3 * 8) / 4
            for i, key in enumerate(keys):
                self.look_tile(cv, key, x + i * (tw + 8), y + font(f["t"]).line + 12, tw, 84,
                               "look")
            cv.paragraph(x,
                         y + font(f["t"]).line + 106,
                         "There are more in Settings, Look, where you can also mix "
                         "two looks or change the colours.",
                         self.c("muted"),
                         w,
                         f["s"],
                         max_lines=2)
            nxt = "Next"
        else:
            cv.text(x, y, "Your way back", self.c("text"), f["t"], maxw=w - 50)
            yy = y + font(f["t"]).line + 8
            for line in (
                "To use Snapmaker's own screen again: Settings, Screen, then Snapmaker's screen.",
                "If this screen ever stops answering, hold any corner for 8 seconds and Snapmaker's "
                "screen comes back.",
            ):
                yy = cv.paragraph(x, yy, line, self.c("text"), w, f["s"]) + 6
            nxt = "Start"
        by = self.h - 62
        self.button(cv, x, by, (w - 8) / 2, 40, "Skip", "welcome_done")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 40, nxt,
                    "welcome_next" if step < 2 else "welcome_done", None, "accent")

    # -- actions ------------------------------------------------------------------------------------------------
    def act_plus(self, action, arg):
        """Returns True when the action was one of these."""
        if action == "customise":
            self.overlay = "customise"
        elif action == "tweak":
            key, value = arg
            tw = self.tweaks()
            if value is None:
                tw.pop(key, None)
            else:
                tw[key] = value
            self.settings.set("tweaks", tw)
        elif action == "tweak_reset":
            self.settings.set("tweaks", {})
        elif action == "your_ai":
            self.overlay = "your_ai"
        elif action == "sound_setup":
            self.overlay = "sound_setup"
        elif action == "mute_event":
            muted = [e for e in (self.settings.get("muted_events") or []) if e != arg]
            if arg not in (self.settings.get("muted_events") or []):
                muted.append(arg)
            self.settings.set("muted_events", muted)
        elif action == "flash_light":
            self.settings.set("flash_light", bool(arg))
        elif action == "flash_now":
            self.flash_light()
            self.say("Flashing the light", 2)
        elif action == "speaker_check":
            from . import sound
            self.sounds.speaker = sound.find_speaker()
            self.say("Speaker found." if self.sounds.speaker else
                     "Still no speaker. Check the plug, then try again.",
                     4,
                     bad=not self.sounds.speaker)
        elif action == "queue_add":
            self.overlay = None
            self.queue_add(arg)
        elif action == "queue_open":
            self.overlay = "queue"
        elif action == "queue_drop":
            self.queue_remove(arg)
            if self.overlay == "up_next" and not self.queue():
                self.overlay = None
        elif action == "queue_up":
            q = self.queue()
            i = q.index(arg) if arg in q else 0
            if i > 0:
                q[i - 1], q[i] = q[i], q[i - 1]
                self.settings.set("queue", q)
        elif action == "queue_start":
            self.queue_remove(arg)
            self.act("print", arg)
        elif action == "note":
            self.overlay = "note"
        elif action == "note_set":
            self.settings.set("note", {"text": arg, "when": self.clock()} if arg else None)
            self.overlay = None
            self.say("Note left on Home." if arg else "Note cleared.", 3)
        elif action == "welcome_next":
            self.welcome_step = getattr(self, "welcome_step", 0) + 1
        elif action == "welcome_done":
            self.settings.set("welcomed", True)
            self.overlay = None
        else:
            return False
        self.dirty = True
        return True


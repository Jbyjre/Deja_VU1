"""
The page for a printer that isn't answering: what is wrong in plain words (offline.py), how long it has been, a button
that asks again at once and a way to Snapmaker's screen. The screen keeps asking by itself either way.
"""

from . import icons, offline


class Offline:
    # when the printer stopped answering, on the screen's clock; None while it answers
    offline_since = None
    poll_now = None            # set by the main loop: asks the printer again at once

    def offline_seconds(self):
        return None if self.offline_since is None else max(0.0, self.clock() - self.offline_since)

    def act_offline(self, action, arg=None):
        if action == "try_now":
            if callable(self.poll_now):
                self.poll_now()
            self.say("Asking the printer again", 2.5)
            return True
        return False

    def page_offline(self, cv, x, y, w, h):
        f = self.fonts()
        s = self.state
        _short, title, text = offline.words(s.get("why"), self.offline_seconds(),
                                            s.get("detail") or "")
        self.panel(cv, 14, y + 14, w - 28, h - 28)
        tx = 34
        if self.motion() != "off":
            icons.build_loop(cv, 86, y + 132, 0.62, self.anim_clock(),
                             (self.surface_colour(), self.c("text"), self.c("accent")))
            tx = 156
        tw = w - tx - 30
        by = y + h - 70
        line = {"s": 14, "b": 18}
        yy = cv.paragraph(tx, y + 28, title, self.c("text"), tw, f["b"], max_lines=2) + 6
        room = max(1, int((by - 6 - yy) // (line["s"] + 2)))
        yy = cv.paragraph(tx, yy, text, self.c("muted"), tw, f["s"], max_lines=min(6, room)) + 4
        seen = s.get("detail")
        if seen and by - 6 - yy >= 2 * (line["s"] - 2):
            cv.paragraph(tx, yy, "Seen: %s" % seen, self.c("muted"), tw, "small", max_lines=2)
        half = (w - 28 - 36) / 2
        self.button(cv, 14 + 12, by, half, 40, "Try now", "try_now", None, "accent")
        self.button(cv, 14 + 12 + half + 12, by, half, 40, "Snapmaker's screen", "snapmaker_ask")

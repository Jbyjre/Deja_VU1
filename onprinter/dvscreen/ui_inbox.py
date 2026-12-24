"""
A look sent from a computer or made by a person's own AI shows up on the printer's screen by itself.

The screen looks in its looks folder every few seconds. A look file that was not there when the screen started, or that
changed since, is checked the way every look is (looks.clean), and the screen offers it: its tile, its name, a line about
it, and Use it or Not now. Nothing changes until a finger says so. What was in the folder at start-up is not news.
"""

import os

from . import looks
from .canvas import font
from .ui_timer import TimerHome

LOOK_POLL_S = 4.0
INBOX_MAX = 6            # looks waiting for an answer; the newest ones win


class Inbox(TimerHome):
    def look_stamp(self):
        """{file name: (modified time, size)} for the looks folder: what a change is noticed by."""
        folder = self.custom_looks
        found = {}
        try:
            if not folder or not os.path.isdir(folder):
                return found
            for name in sorted(os.listdir(folder))[:looks.MAX_CUSTOM * 2]:
                if name.endswith(".json"):
                    st = os.stat(os.path.join(folder, name))
                    found[name] = (int(st.st_mtime), st.st_size)
        except OSError:
            return {}
        return found

    def inbox_tick(self, now):
        if not self.custom_looks:
            return
        if now - self.look_poll >= LOOK_POLL_S:
            self.look_poll = now
            stamp = self.look_stamp()
            if self.look_seen is None:
                self.look_seen = stamp                     # what was there at start-up is not news
            elif stamp != self.look_seen:
                fresh = [n for n, v in stamp.items() if self.look_seen.get(n) != v]
                self.look_seen = stamp
                self.looks = looks.all_looks(self.custom_looks)
                for name in fresh:
                    key = "custom-" + name[:-5]
                    if key in self.looks:
                        if key in self.look_inbox:
                            self.look_inbox.remove(key)
                        self.look_inbox.append(key)
                self.look_inbox = [k for k in self.look_inbox if k in self.looks][-INBOX_MAX:]
        if self.look_inbox and not self.overlay and not self.booting() and not self.glance:
            self.overlay, self.overlay_arg = "new_look", self.look_inbox[0]
            self.dirty = True
        elif self.overlay == "new_look" and self.overlay_arg not in self.looks:
            self.overlay = None                            # the file was taken away again
            self.dirty = True

    def tick(self, now):
        super().tick(now)
        self.inbox_tick(now)

    def overlay_new_look(self, cv):
        key = self.overlay_arg
        lk = self.looks.get(key)
        if lk is None:
            self.overlay = None
            return
        f = self.fonts()
        x, y, w = self.sheet(cv, 18)
        cv.text(x, y, "A new look has arrived", self.c("accent"), f["s"])
        tile_w, tile_h = 188, 126
        ty = y + font(f["s"]).line + 8
        self.look_tile(cv, key, x, ty, tile_w, tile_h, "new_look_use")
        tx = x + tile_w + 16
        tw = w - tile_w - 16
        cv.text(tx, ty, lk["label"], self.c("text"), f["t"], maxw=tw)
        yy = ty + font(f["t"]).line + 4
        if lk.get("about"):
            yy = cv.paragraph(tx, yy, lk["about"], self.c("muted"), tw, f["s"], max_lines=3) + 6
        words = "Made with your AI." if lk.get("made_with") == "ai" else "Sent from Deja Vu1."
        cv.text(tx, yy, words, self.c("muted"), f["s"], maxw=tw)
        waiting = len(self.look_inbox) - 1
        if waiting > 0:
            cv.text(tx,
                    yy + font(f["s"]).line + 4,
                    "%d more waiting." % waiting,
                    self.c("muted"),
                    f["s"],
                    maxw=tw)
        by = self.h - 18 - 12 - 46
        bw = (w - 8) / 2.0
        self.button(cv, x, by, bw, 44, "Use it", "new_look_use", key, "accent")
        self.button(cv, x + bw + 8, by, bw, 44, "Not now", "new_look_skip", key)

    def inbox_act(self, action, arg):
        if action not in ("new_look_use", "new_look_skip"):
            return False
        if arg in self.look_inbox:
            self.look_inbox.remove(arg)
        if self.overlay == "new_look":
            self.overlay = None
        if action == "new_look_use" and arg in self.looks:
            self.settings.set("look", arg)
            self.say("Using %s" % self.looks[arg]["label"])
        return True

    def act_stock(self, action, arg):
        return self.inbox_act(action, arg) or super().act_stock(action, arg)

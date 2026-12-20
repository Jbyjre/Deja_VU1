"""
The video player page of Deja Vu1's screen ("Play here"): Snapmaker's video for an error code, played on this screen with
the pictures made by Deja Vu1 on the computer (tube.py reads them, backend/screen_video.py sends them).

The picture fills the top 480 x 270; the controls sit in the 50 px under it: back ten seconds, pause, forward ten seconds,
the time and Close. A tap on the picture pauses it too. Captions sit over the bottom of the picture when YouTube has them.
Every wait and every failure is said in words; a failure offers the phone's code instead.
"""
from . import tube
from .canvas import font
from .ui_plus import Plus

VIDEO_H = 270
BAR_H = 50


class TubePlayer(Plus):
    tube = None
    tube_from = None                 # the help links the player was opened from, to go back to the phone sheet

    def video_offer_ready(self):
        return tube.offer_from(getattr(self, "video_offer", None)) is not None

    def tube_open(self, links):
        """Start the video named in a problem's help links (errors.help_links). Says why when it cannot."""
        link = next((ln for ln in links or [] if ln[0] == "video"), None)
        vid = tube.video_id(link[2]) if link else None
        offer = tube.offer_from(getattr(self, "video_offer", None))
        if not vid or offer is None:
            self.say("Videos play here when Deja Vu1 on the computer has them switched on", 4.0, bad=True)
            return
        if self.state.get("state") == "printing":
            self.say("Videos play here while the printer is not printing", 4.0, bad=True)
            return
        if self.tube is not None:
            self.tube.close()
        self.tube = tube.Player(offer, vid, link[3])
        self.tube_from = links
        self.overlay = "tube"

    def tube_close(self, back=True):
        p = self.tube
        if p is not None:
            p.close()
            if back and not self.tube_from:
                self.tube_from = [("video", "Video", tube.WATCH + p.vid, p.title)]
        self.tube = None
        if back and self.tube_from:
            self.overlay, self.overlay_arg, self.phone_pick = "phone", self.tube_from, 0
        else:
            self.overlay = None

    def tube_moving(self):
        return self.overlay == "tube" and self.tube is not None

    def tube_gap(self):
        p = self.tube
        fps = (p.head or {}).get("fps") if p else None
        return 1.0 / max(4, min(15, int(fps or 4))) if p and p.state in ("playing", "waiting") else 0.25

    def act_tube(self, action, arg):
        """Returns True when the action was one of these."""
        if action == "tube_play":
            self.tube_open(arg)
        elif action == "tube_close":
            self.tube_close()
        elif action == "tube_toggle" and self.tube:
            if self.tube.state == "ended":
                self.tube.skip(-10 ** 6)
            else:
                self.tube.toggle()
        elif action == "tube_skip" and self.tube:
            self.tube.skip(arg)
        elif action == "tube_phone":
            self.tube_close()
        else:
            return False
        self.dirty = True
        return True

    def overlay_tube(self, cv):
        p = self.tube
        if p is None:
            self.overlay = None
            return
        if p.state == "playing" and self.state.get("state") == "printing":
            p.toggle()                    # a print started: the printer comes first
            self.say("Paused: a print started", 4.0)
        p.tick()
        f = self.fonts()
        w = self.w
        cv.fill(0, 0, w, self.h, (0, 0, 0))
        if p.picture is not None:
            cv.blit(p.picture, (w - p.picture[0]) // 2, 0)
        state = p.state
        self.hits = []
        if state == "failed":
            self.tube_failed(cv, p, f)
            return
        if p.picture is None or state == "ended":
            words = {"connecting": "Getting the video ready on your computer...",
                     "waiting": "Getting the video ready on your computer...",
                     "ended": "That was the whole video."}.get(state, "")
            if words:
                y = VIDEO_H // 2 - font(f["b"]).line
                cv.paragraph(24, y, words, (235, 235, 235), w - 48, f["b"], max_lines=2)
        elif state == "waiting":
            self.tube_chip(cv, f, "Waiting for the next pictures")
        elif state == "paused":
            self.tube_chip(cv, f, p.title)
        words = p.caption()
        if words and p.picture is not None:
            line = font(f["s"]).line
            text_w = w - 32
            lines = min(2, len(_wrap(words, f["s"], text_w)))
            top = VIDEO_H - 10 - lines * line - 8
            cv.rrect(8, top, w - 16, lines * line + 8, 6, (0, 0, 0), alpha=0.62)
            cv.paragraph(16, top + 4, words, (255, 255, 255), text_w, f["s"], max_lines=2)
        dur = p.duration()
        if dur:
            cv.fill(0, VIDEO_H - 3, w, 3, (60, 60, 60))
            cv.fill(0, VIDEO_H - 3, int(w * max(0.0, min(1.0, p.position / dur))), 3, self.c("accent"))
        self.hits.append((0, 0, w, VIDEO_H, "tube_toggle", None))
        by, bh = VIDEO_H + 5, BAR_H - 10
        self.button(cv, 6, by, 64, bh, "-10 s", "tube_skip", -tube.SKIP_S, fontname="small")
        label = "Play again" if state == "ended" else ("Play" if state == "paused" else "Pause")
        self.button(cv, 76, by, 104, bh, label, "tube_toggle", None, "accent")
        self.button(cv, 186, by, 64, bh, "+10 s", "tube_skip", tube.SKIP_S, fontname="small")
        clock = tube.clock_words(p.position) + (" / " + tube.clock_words(dur) if dur else "")
        cv.text(260, by + (bh - font(f["s"]).line) // 2, clock, (225, 225, 225), f["s"], maxw=w - 260 - 100)
        self.button(cv, w - 6 - 90, by, 90, bh, "Close", "tube_close")
        if p.note:
            self.say(p.note, 4.0)
            p.note = ""

    def tube_chip(self, cv, f, text):
        fn = font(f["s"])
        tw = min(self.w - 32, fn.width(text) + 20)
        cv.rrect(8, 8, tw, fn.line + 8, 6, (0, 0, 0), alpha=0.6)
        cv.text(18, 12, text, (255, 255, 255), f["s"], maxw=tw - 20)

    def tube_failed(self, cv, p, f):
        x, w = 24, self.w - 48
        y = 22
        cv.text(x, y, "The video can't play here", (255, 210, 120), f["t"], maxw=w)
        y += font(f["t"]).line + 10
        cv.paragraph(x, y, p.stream.why or "The video stopped coming from the computer.", (235, 235, 235), w, f["b"],
                     max_lines=5)
        by = self.h - 62
        self.button(cv, x, by, 200, 42, "Scan the code instead", "tube_phone", None, "accent", fontname="small")
        self.button(cv, self.w - 24 - 120, by, 120, 42, "Close", "tube_close")


def _wrap(text, fontname, width):
    """The lines `text` takes at `width`, for sizing the caption's backing."""
    fn = font(fontname)
    lines, cur = [], ""
    for word in str(text).split():
        trial = (cur + " " + word).strip()
        if cur and fn.width(trial) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])

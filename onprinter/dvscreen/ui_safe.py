"""
What the screen does when a page or a button meets a surprise (safety.py writes it down in plain words): back to Home
with a short note, and a plain page of its own when even Home can't be drawn. The colours here are fixed, so this page
still draws when a look is what went wrong.
"""

from .canvas import font, mix

BACKDROP, CARD, INK, DIM, BLUE = (
    (20, 21, 24),
    (38, 40, 45),
    (240, 241, 243),
    (170, 174, 181),
    (70, 140, 230),
)


class Recovery:
    def recover(self, said=None):
        """Back to Home, so one broken page never leaves a broken screen. True when a page or sheet was closed."""
        moved = self.page != "home" or self.overlay is not None
        self.page = "home"
        self.overlay = None
        self.overlay_arg = None
        self.pressed = None
        self.dirty = True
        if moved:
            self.say(said or "That page hit a problem, so you're back at Home.", 5.0, bad=True)
        return moved

    def act_safe(self, action, arg=None):
        if action == "retry":
            self.dirty = True
            return True
        return False

    def render_trouble(self, cv, words=""):
        """The page for a screen that can't draw its own pages: what happened, that the print is not affected, and two
        buttons. Nothing here reads the printer's state or the look, so it draws whatever went wrong."""
        with self.lock:
            self.hits = []
            cv.set_clip()
            w, h = self.w, self.h
            cv.fill(0, 0, w, h, BACKDROP)
            cv.rrect(14, 14, w - 28, h - 28, 12, CARD)
            cv.text(30, 30, "This screen hit a problem", INK, "title", maxw=w - 60)
            y = cv.paragraph(
                30,
                66, "Deja Vu1's screen is still running and tries again by itself. A print that is "
                "running carries on, because the printer runs it by itself.",
                DIM,
                w - 60,
                "body",
                max_lines=4)
            if words:
                cv.paragraph(30, y + 10, words, DIM, w - 60, "small", max_lines=3)
            bw, bh = (w - 28 - 36) // 2, 44
            by = h - 14 - bh - 12
            for i, (label, action) in enumerate(
                (("Try again", "retry"), ("Snapmaker's screen", "snapmaker_yes"))):
                x = 14 + 12 + i * (bw + 12)
                fill = BLUE if i == 0 else mix(CARD, INK, 0.16)
                if self.pressed_on(action, None):
                    fill = mix(fill, INK, 0.25)
                cv.rrect(x, by, bw, bh, 12, fill)
                cv.text_center(
                    x + bw / 2, by + (bh - font("body").line) / 2, label, INK, "body", maxw=bw - 12
                )
                self.hits.append((x, by, bw, bh, action, None))
            self.dirty = False

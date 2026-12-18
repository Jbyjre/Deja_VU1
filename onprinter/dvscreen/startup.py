"""
The start-up screen: the 3D twin of the U1 turning slowly, the name, and a progress bar that moves only when a real
step is done. The steps are what the screen waits for before it can show anything true: itself, the printer
answering, the heads and heaters read, and the firmware saying it is ready. Each finished step slides its share of
the bar in, so the bar never runs ahead of the printer and never sits on a word like "Starting" with nothing behind
it. If the printer does not answer, the words say so and count the seconds, then the screen moves on to its page for
a printer that is not answering.
"""

from . import twin, twin_pic
from .canvas import mix, rgb
from .icons import _ease_out

STEPS = (
    ("screen", "Screen ready", "Getting the screen ready"),
    ("found", "Printer found", "Looking for the printer"),
    ("read", "Heads and heaters read", "Reading the heads and heaters"),
    ("ready", "Firmware ready", "Waiting for the firmware"),
)
FILL = 0.55          # seconds a finished step takes to slide its share of the bar in
STAGGER = 0.22       # steps found done together still fill one after another, so each one shows
HOLD = 0.45          # a full bar stays this long before the home page
LONGEST = 20.0       # after this the screen stops waiting and shows the page for a printer that is not answering
TWIN_STEPS = 64      # positions in one slow swing of the model
TWIN_PERIOD = 8.0    # seconds for one swing


def step_done(state, key):
    if key == "screen":
        return True
    if not state.get("connected"):
        return False
    if key == "found":
        return True
    if key == "read":
        return bool(state.get("heads")) or (state.get("bed") or {}).get("temp") is not None
    if key == "ready":
        return state.get("klippy") in (None, "ready", "shutdown", "error")
    return False


def mark(marks, state, now, start, moving=True):
    """Note the time each step was first seen done, in order: a later step never lands before an earlier one."""
    last = start
    for key, _done, _doing in STEPS:
        if key not in marks:
            if not step_done(state, key):
                break
            if key == "screen":
                marks[key] = start
            else:
                marks[key] = max(now, last + STAGGER) if moving else max(now, last)
        last = marks[key]
    return marks


def progress(marks, now, moving=True):
    """0 to 1: each finished step's share, slid in over FILL seconds (at once when animations are off)."""
    total = 0.0
    for key, _done, _doing in STEPS:
        if key in marks:
            if not moving:
                total += 1.0
            else:
                total += _ease_out(max(0.0, min(1.0, (now - marks[key]) / FILL)))
    return total / len(STEPS)


def finish_time(marks, moving=True):
    """When the start-up can give way to the home page, or None while a step is still open."""
    if len(marks) < len(STEPS):
        return None
    last = max(marks.values())
    return last + FILL + HOLD if moving else last


def doing(marks):
    """The words for what the screen is waiting on now."""
    for key, done, waiting in STEPS:
        if key not in marks:
            return waiting
    return "Ready"


def head_colours(state):
    out = []
    for h in state.get("heads") or []:
        c = h.get("color")
        out.append(rgb(c) if c else (128, 128, 128))
    return out[:4] or None


LIGHT_TEXT, LIGHT_MUTED = (244, 246, 250), (160, 170, 186)    # the twin's studio is dark in every look, so the words are light


def draw(cv, colours, state, marks, now, start, version="", moving=True):
    """One frame of the start-up screen. `colours` is (wall top, wall bottom, text, accent, muted). With the app twin's
    pictures present (twin_frames.bin) the twin's own studio is the wall and the words are light; without them the
    older Python model is drawn on the look's wall."""
    t = max(0.0, now - start)
    p = progress(marks, now, moving)
    words = doing(marks)
    if words == "Looking for the printer" and t >= 4:
        words = "Looking for the printer (%d s)" % int(t)
    if twin_pic.available() and twin_pic.draw(cv, t, moving) is not None:
        accent = colours[3]
        text, muted = LIGHT_TEXT, LIGHT_MUTED
        bw, bh = min(300, cv.w - 80), 6
        bx = (cv.w - bw) // 2
        title_y = int(cv.h * 0.735)
        cv.text_center(cv.w / 2, title_y, "Deja Vu1", text, "title")
        by = int(cv.h * 0.915)
        cv.text(bx, by - 21, words, muted, "small", maxw=bw - 48)
        cv.text_right(bx + bw, by - 21, "%d%%" % int(round(p * 100)), text, "small")
        under = cv.get(bx + 4, by + 3)
        cv.rrect(bx, by, bw, bh, bh // 2, mix(under, (255, 255, 255), 0.18))
        fill = int(round(bw * p))
        if fill >= bh:
            cv.rrect(bx, by, fill, bh, bh // 2, accent)
        if version:
            cv.text_right(cv.w - 8, cv.h - 18, version, mix(muted, under, 0.35), "small")
        return
    _draw_python(cv, colours, state, marks, now, start, version, moving, p, words)


def _draw_python(cv, colours, state, marks, now, start, version, moving, p, words):
    top, bottom, text, accent, muted = colours
    cv.gradient(0, 0, cv.w, cv.h, top, bottom)
    t = max(0.0, now - start)
    # The twin, over the same gradient so its picture has no edge.
    tw, th = int(cv.w * 0.50), int(cv.h * 0.56)
    tx, ty = (cv.w - tw) // 2, int(cv.h * 0.04)
    band = (mix(top, bottom, ty / float(cv.h)), mix(top, bottom, (ty + th) / float(cv.h)))
    step = int(t / TWIN_PERIOD * TWIN_STEPS) if moving else 0
    cv.blit(twin.frame(tw, th, step, TWIN_STEPS, band, made=p, heads=head_colours(state)), tx, ty)
    # The name, then the bar with what it waits on and how far it has come.
    bg = mix(top, bottom, 0.66)
    cv.text_center(cv.w / 2, int(cv.h * 0.62), "Deja Vu1", text, "title", bg=bg)
    bw, bh = min(300, cv.w - 80), 6
    bx, by = (cv.w - bw) // 2, int(cv.h * 0.82)
    cv.text(bx, by - 22, words, muted, "small", maxw=bw - 48)
    cv.text_right(bx + bw, by - 22, "%d%%" % int(round(p * 100)), text, "small")
    cv.rrect(bx, by, bw, bh, bh // 2, mix(bg, text, 0.16))
    fill = int(round(bw * p))
    if fill >= bh:
        cv.rrect(bx, by, fill, bh, bh // 2, accent)
    if version:
        cv.text_right(cv.w - 8, cv.h - 22, version, muted, "small")


__all__ = ["STEPS", "LONGEST", "step_done", "mark", "progress", "finish_time", "doing", "draw"]

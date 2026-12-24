"""
A reel of the screen's own pages in motion: the start-up with the 3D twin, Home, Control with a heating bed, Toolheads,
Movement, Filament, and a print running. It plays the real screen program against a made-up printer, taps buttons the way a
finger does (so the press bounce, the rising cards and the gliding highlight all show) and writes:

  reel.mp4   30 frames a second, three times the screen's size, for an editor (needs ffmpeg)
  reel.dvc   15 frames a second at the screen's own size, for the printer's screen to play (Settings, This printer, Play clip)

    python3 -m dvscreen --reel OUT_FOLDER
"""

import os
import shutil
import subprocess

from . import canvas, clip, sim

FPS = 30
CLIP_EVERY = 2                  # the printer's file keeps every second picture: 15 a second
SECONDS = 31.0
T0 = 1797350000.0

# (seconds, action, argument): a finger presses the button that has this action and argument.
SCRIPT = ((5.0, "nav", "controls"), (7.0, "adjust_open",
                                     "bed"), (8.2, "adj", ("bed", 60)), (9.9, "close", None),
          (10.7, "tab", "heads"), (12.1, "sel_head", 2), (13.5, "tab", "move"), (14.7, "step", 1),
          (15.6, "jog", ("X", 1)), (16.3, "jog", ("Y", 1)), (17.4, "back", None),
          (18.5, "filament_open", None), (20.0, "fil_mode", "load"), (21.0, "fil_pick", 0),
          (21.6, "fil_pick", 2), (22.8, "fil_mode", None), (24.0, "back", None),
          )
HEAT_FROM, PRINT_FROM = 8.2, 25.5


def state_at(t, idle, printing):
    """The made-up printer at t seconds: answering after a moment, a bed that warms once it is asked to, a print later."""
    if t < 0.8:
        return {"connected": False}
    if t < 1.6:
        return dict(idle, klippy="startup", heads=[], bed={"temp": None})
    if t < 3.0:
        return dict(idle, klippy="startup")
    if t >= PRINT_FROM:
        k = min(1.0, (t - PRINT_FROM) / 8.0)
        return dict(
            printing, progress=0.04 + 0.5 * k, left=6400 - 2400 * k, layer=int(14 + 140 * k)
        )
    s = dict(idle, klippy="ready")
    if t >= HEAT_FROM:
        warm = min(60.0, 24.0 + (t - HEAT_FROM) * 4.2)
        s["bed"] = {"temp": warm, "target": 60.0}
        s["chamber"] = {"temp": 24.6 + (warm - 24.0) * 0.12, "target": 0.0}
    return s


def _find(app, action, arg):
    for x, y, w, h, a, g in reversed(app.hits):
        if a == action and g == arg:
            return int(x + w / 2), int(y + h / 2)
    return None


def _rgb(cv):
    b = bytes(cv.buf)
    r, g, bl = (b[2::4], b[1::4], b[0::4]) if cv.order == "bgrx" else (b[0::4], b[1::4], b[2::4])
    out = bytearray(len(r) * 3)
    out[0::3], out[1::3], out[2::3] = r, g, bl
    return bytes(out)


def make(out_dir, seconds=SECONDS, progress=None):
    """Play the script, write reel.dvc and (with ffmpeg) reel.mp4 into out_dir. Returns the paths written."""
    os.makedirs(out_dir, exist_ok=True)
    scenes = {sc[0]: sc[1] for sc in sim.scenes()}
    idle, printing = scenes["home-idle"], sim.DEMO
    app = sim.make({"connected": False}, "enhanced")
    app.transitions = True
    app.start_boot(0.0)
    app.anim_clock = lambda: 0.0
    now = [0.0]
    app.anim_clock = lambda: now[0]
    app.clock = lambda: T0 + now[0]
    packer = clip.Packer(480, 320, FPS // CLIP_EVERY)
    ff = None
    mp4 = os.path.join(out_dir, "reel.mp4")
    if shutil.which("ffmpeg"):
        ff = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
            "480x320", "-r",
            str(FPS), "-i", "-", "-vf", "scale=1440:960:flags=neighbor", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-crf", "14", "-movflags", "+faststart", mp4
        ],
                              stdin=subprocess.PIPE)
    pending = []                            # (when to let go, x, y)
    script = list(SCRIPT)
    total = int(seconds * FPS)
    cv = canvas.Canvas(480, 320)
    for f in range(total):
        now[0] = f / float(FPS)
        t = now[0]
        app.update(state_at(t, idle, printing))
        while script and script[0][0] <= t:
            _when, action, arg = script.pop(0)
            at = _find(app, action, arg)
            if at:
                app.press(*at)
                pending.append((t + 0.14, at))
        for rel in [p for p in pending if p[0] <= t]:
            pending.remove(rel)
            app.release(*rel[1])
        app.render(cv)
        raw = _rgb(cv)
        if f % CLIP_EVERY == 0:
            packer.add(raw)
        if ff:
            ff.stdin.write(raw)
        if progress and f % 60 == 0:
            progress(f, total)
    paths = []
    with open(os.path.join(out_dir, "reel.dvc"), "wb") as fh:
        fh.write(packer.data())
    paths.append(os.path.join(out_dir, "reel.dvc"))
    if ff:
        ff.stdin.close()
        ff.wait()
        paths.append(mp4)
    return paths

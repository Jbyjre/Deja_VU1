"""
Deja Vu1 Screen: run it on the printer, or draw it into pictures anywhere.

    python3 -m dvscreen --config /home/lava/printer_data/config/dejavu1      # on the printer (the launcher does this)
    python3 -m dvscreen --sim OUT_FOLDER                                      # pictures of every page and look

Exit codes the keeper reads (scripts/screen-keeper.sh): 0 stopped, 3 switch to Snapmaker's screen until the printer
restarts, 4 the screen couldn't be made the only copy.
"""

import argparse
import os
import signal
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(HERE))
    __package__ = "dvscreen"

from dvscreen import canvas, device, moon, remote, settings as settings_mod, ui, watch  # noqa: E402

VERSION_FILE = os.path.join(HERE, "VERSION")


def version():
    try:
        with open(VERSION_FILE) as fh:
            return fh.read().strip()
    except OSError:
        return "dev"


def printer_address():
    """This printer's address on the home network (no traffic is sent: a UDP socket only picks a route)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return ""
    finally:
        s.close()


def phone_url(port):
    probe = socket.socket()
    probe.settimeout(0.3)
    try:
        probe.connect(("127.0.0.1", int(port)))
    except OSError:
        return ""
    finally:
        probe.close()
    ip = printer_address()
    return "http://%s:%s/" % (ip, port) if ip else ""


STOCK_FLAG = os.environ.get("DEJAVU_FLAG", "/tmp/dejavu1-use-stock")
HEARTBEAT = os.environ.get("DEJAVU_HEARTBEAT", "/tmp/dejavu1-heartbeat")
LOCK = os.environ.get("DEJAVU_SCREEN_LOCK", "/tmp/dejavu1-screen.lock")
ONLY_COPY_FAILED = 4


def _holder(fh):
    fh.seek(0)
    text = fh.read().strip()
    return int(text) if text.isdigit() else 0


def claim_screen(path=LOCK, wait=4.0, kill=os.kill, clock=time.monotonic, nap=time.sleep):
    """Make this the only copy of the screen on the printer. Two copies drawing into the same screen take turns
    frame by frame, so any earlier copy is asked to stop, then made to stop. Returns the open lock file, which
    must stay open for as long as this copy runs, or None when the screen couldn't be claimed."""
    try:
        import fcntl
    except ImportError:          # not on the printer (Windows): there is only ever one copy there
        return open(os.devnull)
    try:
        fh = open(path, "a+")
    except OSError:
        return None

    def take():
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False
    if not take():
        other = _holder(fh)
        for sig in (signal.SIGTERM, signal.SIGKILL):
            if other and other != os.getpid():
                try:
                    kill(other, sig)
                except OSError:
                    pass
            end = clock() + wait
            while clock() < end:
                if take():
                    break
                nap(0.1)
            else:
                continue
            break
        else:
            fh.close()
            return None
    fh.seek(0)
    fh.truncate()
    fh.write("%d\n" % os.getpid())
    fh.flush()
    return fh


def stop_with_parent():
    """Ask the kernel to stop this copy when the program that started it ends, so a copy can never be left drawing on
    its own after its keeper is gone. Linux only; elsewhere the parent check in the main loop does the same."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(1, int(signal.SIGTERM), 0, 0, 0) == 0     # 1 is PR_SET_PDEATHSIG
    except (OSError, AttributeError, ValueError):
        return False


def parent_gone(expected, getppid=os.getppid):
    """True when the keeper that started this copy has ended (the copy now belongs to the system)."""
    return bool(expected) and getppid() != expected


def ask_for_stock(reason):
    """Write why Snapmaker's screen was asked for, where the launcher and Deja Vu1 on a computer read it."""
    try:
        with open(STOCK_FLAG, "w") as fh:
            fh.write(reason + "\n")
    except OSError:
        pass


def run(config_dir):
    parent = os.environ.get("DEJAVU_PARENT", "")
    parent = int(parent) if parent.isdigit() else 0
    stop_with_parent()
    if parent_gone(parent):
        return 0
    lock = claim_screen()
    if lock is None:
        print("Another copy of Deja Vu1's screen wouldn't stop, so this one didn't start.", file=sys.stderr)
        return ONLY_COPY_FAILED
    os.makedirs(config_dir, exist_ok=True)
    st = settings_mod.Settings(os.path.join(config_dir, "screen.json"))
    fb = device.Framebuffer(st.get("fb"))
    cv = canvas.Canvas(fb.w, fb.h, fb.order)
    try:
        touch = device.Touch(st.get("touch"), fb.w, fb.h, bool(st.get("swap_xy")), bool(st.get("invert_x")),
                             bool(st.get("invert_y")))
    except OSError:
        touch = None
    light = device.Backlight()
    light.power(True)
    light.level(st.get("brightness"))
    client = moon.Moonraker(st.get("moonraker"), api_key=st.get("moonraker_key") or None)
    app = ui.App(client, st, fb.w, fb.h, phone_url(st.get("phone_port")), os.path.join(config_dir, "looks"),
                 gcode_dir=st.get("gcode_dir"), backlight=light, version=version())
    app.start_boot(time.time())
    asks = remote.Remote(config_dir, remote.logs_folder(config_dir, client.roots()))
    asks.attach(client, os.path.join(config_dir, "looks"))
    wake = {"now": False}

    def changed(new):
        if app.update(new):
            wake["now"] = True
    poller = moon.Poller(client, changed)
    poller.start()
    stop = {"code": None}

    def bye(_sig, _frm):
        stop["code"] = 0
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    last_touch = time.time()
    asleep = False
    swallow = False
    last_frame = 0.0
    last_url_check = time.time()
    drag_y = 0
    heart = watch.Heartbeat(HEARTBEAT)
    corner = watch.CornerHold(fb.w, fb.h)
    hinted = False
    while stop["code"] is None and app.exit_code is None:
        if parent_gone(parent):
            stop["code"] = 0         # the keeper is gone: a copy on its own would fight the next one for the screen
            break
        events = []
        if touch and touch.wait(app.wait_time()):
            events = touch.events()
        elif not touch:
            time.sleep(app.wait_time())
        now = time.time()
        if events:
            last_touch = now
            if asleep:
                asleep, swallow = False, True
                light.power(True)
                poller.asleep = False
                poller.kick.set()
                app.dirty = True
        for kind, x, y in events:
            corner.feed(kind, x, y, now)
            app.touch_event(kind, x, y)
            if swallow:
                if kind == "up":
                    swallow = False
                continue
            if kind == "down":
                app.press(x, y)
                drag_y = y
            elif kind == "move" and (app.pressed is None or abs(y - app.pressed[3]) > 12):
                app.drag(y - drag_y)
                drag_y = y
            elif kind == "up":
                app.release(x, y)
        if wake["now"]:
            wake["now"] = False
            last_touch = now
            if asleep:
                asleep = False
                light.power(True)
                poller.asleep = False
        minutes = st.get("sleep_minutes") or 0
        busy = app.state.get("state") in ("printing", "paused")
        if not asleep and not app.glance and minutes and now - last_touch > minutes * 60 and app.overlay not in ("error", "clip", "tube"):
            if busy and st.get("glance"):
                app.glance = True           # a dim clock face instead of a dark screen while a print runs
                light.level(0.25)
                app.dirty = True
            else:
                asleep = True
                light.power(False)
                poller.asleep = True
        if app.glance and (events or not busy or app.state.get("state") == "paused" or app.overlay):
            app.glance = False              # a tap, a pause or a problem brings the full screen back
            light.level(st.get("brightness"))
            app.dirty = True
        app.tick(now)
        wanted = asks.poll(now)
        app.video_offer = getattr(asks, "player", None)      # where Deja Vu1 on the computer sends videos (tube.py)
        if wanted:
            remote.use_look(app, wanted)
        fast = app.wants_fast()
        if fast != poller.fast:
            poller.fast = fast
            poller.kick.set()
        if now - last_url_check > 30:
            app.phone_url = phone_url(st.get("phone_port")) or app.phone_url
            last_url_check = now
        heart.beat(now)
        held = corner.state(now)
        if held == "go":
            ask_for_stock("a corner of Deja Vu1's screen was held")
            app.exit_code = 3
            break
        if held == "hint" and not hinted:
            app.say("Keep holding for Snapmaker's screen", 5.0)
            app.dirty = True
        hinted = held == "hint"
        if os.path.exists(STOCK_FLAG):
            app.exit_code = 3       # Deja Vu1 on a phone or computer asked for Snapmaker's screen
            break
        # A frame costs tens of milliseconds of Python on the printer, so draw only when something on it changed;
        # the clock in the corner needs one frame a minute. Small animations add a few frames a second while something
        # moves (one a second with motion set to light, none with it off).
        toast_over = app.toast and app.clock() > app.toast[1]
        moving = app.animating() and now - last_frame > app.frame_gap()
        if not asleep and (app.dirty or toast_over or moving or now - last_frame > 20.0):
            app.render(cv)
            fb.show(cv)
            last_frame = now
            if asks.wants_frame(now):
                asks.write_frame(cv, now)
                asks.write_note(now, remote.info(app, asleep), force=True)
        elif asks.live(now) and (not asks.frames or now - asks.last_frame > 10.0) and asks.wants_frame(now):
            asks.write_frame(cv, now)       # an idle screen: copy what it shows, so a new watcher sees it at once
            asks.write_note(now, remote.info(app, asleep), force=True)
        if asks.live(now) and now - asks.last_note >= remote.BEAT_S:
            asks.write_note(now, remote.info(app, asleep))
    poller.stop_flag.set()
    fb.close()
    lock.close()
    return app.exit_code if app.exit_code is not None else (stop["code"] or 0)


def main(argv=None):
    p = argparse.ArgumentParser(prog="dvscreen")
    p.add_argument("--config", default="/home/lava/printer_data/config/dejavu1")
    p.add_argument("--sim", metavar="OUT", help="draw every page and look into PNG files, then stop")
    p.add_argument("--reel", metavar="OUT", help="play the screen's pages against a made-up printer into reel.mp4 and reel.dvc, then stop")
    a = p.parse_args(argv)
    if a.sim:
        from dvscreen import sim
        for path in sim.render_all(a.sim):
            print(path)
        return 0
    if a.reel:
        from dvscreen import reel
        for path in reel.make(a.reel, progress=lambda f, n: print("%d%%" % (100 * f // n), flush=True)):
            print(path)
        return 0
    return run(a.config)


if __name__ == "__main__":
    sys.exit(main())

"""
Deja Vu1 Screen: run it on the printer, or draw it into pictures anywhere.

    python3 -m dvscreen --config /home/lava/printer_data/config/dejavu1      # on the printer (the launcher does this)
    python3 -m dvscreen --sim OUT_FOLDER                                      # pictures of every page and look

Exit codes the keeper reads (scripts/screen-keeper.sh): 0 stopped, 3 switch to Snapmaker's screen until the printer
restarts, 4 the screen couldn't be made the only copy, 5 the screen could not draw or read its touch panel, pass after
pass (the keeper starts a fresh copy).
"""

import argparse
import os
import signal
import socket
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(HERE))
    __package__ = "dvscreen"

from dvscreen import canvas, device, loop as loop_mod, moon, remote, safety, settings as settings_mod, ui, watch  # noqa: E402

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
        print("Another copy of Deja Vu1's screen wouldn't stop, so this one didn't start.",
              file=sys.stderr)
        return ONLY_COPY_FAILED
    os.makedirs(config_dir, exist_ok=True)
    st = settings_mod.Settings(os.path.join(config_dir, "screen.json"))
    fb = device.Framebuffer(st.get("fb"))
    cv = canvas.Canvas(fb.w, fb.h, fb.order)
    try:
        touch = device.Touch(st.get("touch"), fb.w, fb.h, bool(st.get("swap_xy")),
                             bool(st.get("invert_x")), bool(st.get("invert_y")))
    except OSError:
        touch = None
    light = device.Backlight()
    light.power(True)
    light.level(st.get("brightness"))
    trouble = safety.Trouble(os.path.join(config_dir, safety.TROUBLE_FILE))
    console = device.Console()
    # the printer's text console must not draw its messages (an address, say) over the picture
    console.take()
    try:
        client = moon.Moonraker(st.get("moonraker"), api_key=st.get("moonraker_key") or None)
        app = ui.App(client,
                     st,
                     fb.w,
                     fb.h,
                     phone_url(st.get("phone_port")),
                     os.path.join(config_dir, "looks"),
                     gcode_dir=st.get("gcode_dir"),
                     backlight=light,
                     version=version())
        app.trouble = trouble
        app.start_boot(time.time())
        asks = remote.Remote(config_dir, remote.logs_folder(config_dir, client.roots()))
        asks.trouble = trouble
        asks.attach(client, os.path.join(config_dir, "looks"))
        loop = loop_mod.Loop(app,
                             st,
                             fb,
                             cv,
                             touch,
                             light,
                             client,
                             asks,
                             watch.Heartbeat(HEARTBEAT),
                             watch.CornerHold(fb.w, fb.h),
                             trouble,
                             STOCK_FLAG,
                             gone=lambda: parent_gone(parent),
                             url_for=lambda: phone_url(st.get("phone_port")),
                             ask_stock=ask_for_stock)

        def bye(_sig, _frm):
            loop.stop_code = 0
        signal.signal(signal.SIGTERM, bye)
        signal.signal(signal.SIGINT, bye)
        return loop.run()
    finally:
        console.give_back()
        fb.close()
        lock.close()


def main(argv=None):
    p = argparse.ArgumentParser(prog="dvscreen")
    p.add_argument("--config", default="/home/lava/printer_data/config/dejavu1")
    p.add_argument("--sim",
                   metavar="OUT",
                   help="draw every page and look into PNG files, then stop")
    p.add_argument(
        "--reel",
        metavar="OUT",
        help=
        "play the screen's pages against a made-up printer into reel.mp4 and reel.dvc, then stop")
    a = p.parse_args(argv)
    if a.sim:
        from dvscreen import sim
        for path in sim.render_all(a.sim):
            print(path)
        return 0
    if a.reel:
        from dvscreen import reel
        for path in reel.make(a.reel,
                              progress=lambda f, n: print("%d%%" % (100 * f // n), flush=True)):
            print(path)
        return 0
    try:
        return run(a.config)
    except Exception as exc:             # noqa: BLE001 - start-up trouble (no screen device, say) is written down in words
        traceback.print_exc()
        safety.Trouble(os.path.join(a.config, safety.TROUBLE_FILE)).note("starting up", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""
Deja Vu1 running on the printer itself, for a phone or tablet on the same Wi-Fi with no computer at all.

onprinter/scripts/phone-page.sh starts the server on the U1 with DEJAVU_ON_PRINTER=1. Then:
  - the printer it runs on is added by itself as "This printer" (Moonraker on 127.0.0.1:7125), once;
  - the phone page can switch the printer's touchscreen between Deja Vu1's screen and Snapmaker's own.

The switch is two small files in /tmp that the screen and its launcher read (onprinter/scripts/gui-launcher.sh):
/tmp/dejavu1-use-stock means Snapmaker's screen until the next restart. Nothing here touches the printer's disk.
On a computer every answer is {"on_printer": false} and nothing can be switched.
"""

import os
import subprocess

import fleet

LOCAL_MOONRAKER = "http://127.0.0.1:7125"
FLAG = os.environ.get("DEJAVU_FLAG", "/tmp/dejavu1-use-stock")
LAUNCHER_MOUNT = "/usr/bin/gui"


def active():
    return os.environ.get("DEJAVU_ON_PRINTER", "").strip().lower() in ("1", "true", "yes", "on")


def setup():
    """On the printer, add the printer itself once. Returns True when it was added now."""
    if not active():
        return False
    try:
        if any(p.get("moonraker_url", "").startswith(LOCAL_MOONRAKER) for p in fleet.registered()):
            return False
        fleet.add("This printer", LOCAL_MOONRAKER)
        return True
    except (OSError, ValueError):
        return False


def _screen_installed(mounts_path="/proc/mounts"):
    try:
        with open(mounts_path, encoding="utf-8") as fh:
            return any(" %s " % LAUNCHER_MOUNT in line for line in fh)
    except OSError:
        return False


def status(mounts_path="/proc/mounts"):
    if not active():
        return {"on_printer": False}
    installed = _screen_installed(mounts_path)
    if not installed:
        screen = "snapmaker"
    else:
        screen = "snapmaker" if os.path.exists(FLAG) else "deja_vu1"
    return {"on_printer": True, "screen_installed": installed, "screen": screen}


def switch_screen(which, run=subprocess.run, mounts_path="/proc/mounts"):
    """Show Deja Vu1's screen or Snapmaker's on the printer's touchscreen, until the next restart."""
    if not active():
        raise ValueError("Switching the printer's screen works when Deja Vu1 runs on the printer itself.")
    if which not in ("deja_vu1", "snapmaker"):
        raise ValueError("Pick deja_vu1 or snapmaker")
    if which == "snapmaker":
        # The screen sees the file within a second and hands over to Snapmaker's screen by itself.
        with open(FLAG, "w", encoding="utf-8") as fh:
            fh.write("asked for from Deja Vu1's phone page\n")
        return status(mounts_path)
    if not _screen_installed(mounts_path):
        raise ValueError("Deja Vu1's screen isn't switched on on this printer. Run the installer's try step first.")
    try:
        os.remove(FLAG)
    except OSError:
        pass
    # Snapmaker's screen is running; once it stops, the printer starts its screen program again, now Deja Vu1's.
    run(["killall", "gui"], capture_output=True, timeout=10)
    return status(mounts_path)

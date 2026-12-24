"""
Which firmware and which screen program this printer is running, read from the printer itself.

The screen works the same on Snapmaker's own firmware (with Root Access) and on the Extended Firmware: both run
Klipper and Moonraker the same way. What differs is where settings live, whether Moonraker asks for a key, and
whether another screen program (HelixScreen and the like) has already taken Snapmaker's place. Nothing here changes
the printer; it only reads files and the process list.
"""

import os

EXTENDED_DIR = "/home/lava/printer_data/config/extended"
OTHER_SCREENS = {
    "helixscreen": "HelixScreen", "guppyscreen": "GuppyScreen", "klipperscreen": "KlipperScreen"
}


def kind(root="/"):
    """'extended' when the Extended Firmware's config folder is there, else 'stock'."""
    return "extended" if os.path.isdir(os.path.join(root, EXTENDED_DIR.lstrip("/"))) else "stock"


def other_screen(root="/"):
    """The name of another screen program that is running, or None. Our own launcher is named gui, like Snapmaker's."""
    proc = os.path.join(root, "proc")
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return None
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, "comm")) as fh:
                name = fh.read().strip().lower()
        except OSError:
            continue
        for key, label in OTHER_SCREENS.items():
            if name.startswith(key[:15]):
                return label
    return None


def gui_taken_by_other(root="/", ours="dejavu1"):
    """True when something other than Deja Vu1 is mounted over Snapmaker's screen program."""
    try:
        with open(os.path.join(root, "proc/mounts")) as fh:
            lines = [ln for ln in fh if " /usr/bin/gui " in ln]
    except OSError:
        return False
    return any(ours not in ln for ln in lines)


def words(info):
    """One plain line per fact for the screen's 'This printer' page."""
    rows = []
    k = info.get("kind")
    rows.append(
        ("Firmware", "Extended Firmware" if k == "extended" else "Snapmaker's own (Root Access)"))
    if info.get("klipper"):
        rows.append(("Klipper", str(info["klipper"])[:40]))
    if info.get("moonraker"):
        rows.append(("Moonraker", str(info["moonraker"])[:40]))
    if info.get("needs_key"):
        rows.append(("Moonraker", "asks for a key: put it in screen.json as moonraker_key"))
    if info.get("other_screen"):
        rows.append(
            ("Other screen", "%s is running too. Only one screen program can draw at a time."
             % info["other_screen"]))
    return rows


def read(client=None, root="/"):
    """Everything this module can tell, in one dict. Moonraker is asked once; a missing answer leaves blanks."""
    info = {"kind": kind(root), "other_screen": other_screen(root)}
    if client is not None and hasattr(client, "info"):
        got = client.info() or {}
        info.update({k: got.get(k) for k in ("klipper", "moonraker", "needs_key") if got.get(k)})
    return info

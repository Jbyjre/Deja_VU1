"""The icon that opens Deja Vu1 again: in the Start menu (Windows), the app menu
(Linux) or the Applications folder (Mac, mac_app.py).

The launcher makes it at the first start and points it at this copy again when
the folder or Python moved. An icon somebody deleted stays deleted. It runs
`start.py --icon`, which starts Deja Vu1 or opens the copy that runs, and shows
a small window when that fails, since there is no console to read.
"""

import json
import os
import struct
import subprocess
import sys

import launch_link
import mac_app

HERE = launch_link.HERE
NOTE = "start-icon.json"
WHERE = {
    "windows": "the Start menu", "mac": "the Applications folder", "linux": "the app menu"
}
_SHORTCUT = (
    "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:DV_PLACE);"
    "$s.TargetPath = $env:DV_PYTHON; $s.Arguments = $env:DV_ARGUMENTS;"
    "$s.WorkingDirectory = $env:DV_FOLDER; $s.IconLocation = $env:DV_ICON;"
    "$s.Description = 'Starts Deja Vu1 and opens it'; $s.Save()"
)


def path(platform=None, env=None):
    env = os.environ if env is None else env
    home = env.get("HOME") or os.path.expanduser("~")
    kind = launch_link._kind(platform)
    if kind == "windows" and env.get("APPDATA"):
        return os.path.join(env["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs",
                            "Deja Vu1.lnk")
    if kind == "mac":
        return mac_app.place(None if env is os.environ else env)
    if kind == "linux":
        data = env.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
        return os.path.join(data, "applications", "deja-vu1.desktop")
    return None


def _picture(size):
    with open(os.path.join(HERE, "frontend", f"icon-{size}.png"), "rb") as f:
        return f.read()


def ico():
    """A Windows icon file: a header and the 192-pixel PNG."""
    png = _picture(192)
    return struct.pack("<HHHBBBBHHII", 0, 1, 1, 192, 192, 0, 0, 1, 32, len(png), 22) + png


def _write(place, data, executable=False):
    os.makedirs(os.path.dirname(place), exist_ok=True)
    with open(place, "wb") as f:
        f.write(data)
    if executable:
        os.chmod(place, 0o755)  # nosec B103: the app's own start script


def _windows(place, python, data_dir, run):
    import autostart
    icon = os.path.join(data_dir, "deja-vu1.ico")
    _write(icon, ico())
    env = dict(os.environ, DV_PLACE=place, DV_PYTHON=autostart.quiet_python(python),
               DV_ARGUMENTS=f'"{os.path.join(HERE, "start.py")}" --icon', DV_FOLDER=HERE,
               DV_ICON=icon)
    done = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _SHORTCUT], env=env,
               capture_output=True, timeout=60, creationflags=0x08000000)
    if done.returncode or not os.path.exists(place):
        raise OSError("Windows didn't make the shortcut")


def _mac(note, place, python, env, run):
    """Whatever became of the icon, the app is what starts Deja Vu1 on a Mac,
    so somebody who deleted it gets a copy out of sight."""
    env = None if env is None or env is os.environ else env
    mac_app.write_start_file(python, env)
    was = note.get("place")
    if was and not os.path.exists(was):
        mac_app.hidden(env, run)
        return None
    mac_app.put(place, run)
    mac_app.remove_older(env, run)
    return place


def _linux(place, python):
    def q(s):
        return '"' + "".join("\\" + c if c in '\\"`$' else c for c in s) + '"'
    _write(place, (
        "[Desktop Entry]\nType=Application\nName=Deja Vu1\n"
        "Comment=Starts Deja Vu1 and opens it in your browser\n"
        f"Exec={q(python)} {q(os.path.join(HERE, 'start.py'))} --icon\nPath={HERE}\n"
        f"Icon={os.path.join(HERE, 'frontend', 'icon-512.png')}\n"
        "Categories=Utility;\nTerminal=false\n").encode())


def _note(data_dir):
    try:
        with open(os.path.join(data_dir, NOTE), encoding="utf-8") as f:
            note = json.load(f)
        return note if isinstance(note, dict) else {}
    except (OSError, ValueError):
        return {}


def make(data_dir, platform=None, env=None, python=None, run=None):
    """Make the icon, or point it at this copy. Returns its path, or None when
    there is nothing to do."""
    place = path(platform, env)
    kind = launch_link._kind(platform)
    python = python or sys.executable
    now = {"place": place, "folder": HERE, "python": python}
    note = _note(data_dir)
    run = run or subprocess.run
    if kind == "mac":
        if not _mac(note, place, python, env, run) or note == now:
            return None
    elif not place or note == now or (note.get("place") == place and not os.path.exists(place)):
        return None
    os.makedirs(data_dir, exist_ok=True)
    if kind == "windows":
        _windows(place, python, data_dir, run)
    elif kind == "linux":
        _linux(place, python)
    with open(os.path.join(data_dir, NOTE), "w", encoding="utf-8") as f:
        json.dump(now, f)
    return place


def status(platform=None, env=None):
    """For setup's last page: whether the icon is there, and where to look."""
    place = path(platform, env)
    kind = launch_link._kind(platform)
    where = WHERE.get(kind, "")
    if kind == "mac" and place != "/Applications/" + mac_app.NAME:
        where = "Applications in your home folder"
    return {"on": bool(place and os.path.exists(place)), "kind": kind, "where": where}


def tell(message, platform=None, run=None):
    """A small window with one message, for a start that has no console."""
    run = run or subprocess.run
    kind = launch_link._kind(platform)
    try:
        if kind == "windows":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Deja Vu1", 0x30)
        elif kind == "mac":
            run(["osascript", "-e", "on run argv", "-e",
                 'display dialog (item 1 of argv) with title "Deja Vu1" buttons {"OK"} '
                 'default button 1', "-e", "end run", message], capture_output=True, timeout=600)
        else:
            run(["notify-send", "Deja Vu1", message], capture_output=True, timeout=20)
    except (OSError, AttributeError, subprocess.SubprocessError):
        pass  # the message is in the launcher's log as well

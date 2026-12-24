"""
Deja Vu1 running on the printer itself, for a phone or tablet on the same Wi-Fi with no computer at all.

onprinter/scripts/phone-page.sh starts the server on the U1 with DEJAVU_ON_PRINTER=1. Then:
  - the printer it runs on is added by itself as "This printer" (Moonraker on 127.0.0.1:7125), once;
  - the phone page can switch the printer's touchscreen between Deja Vu1's screen and Snapmaker's own.

The switch is a small file in /tmp that the screen and its stand-in read (onprinter/scripts/gui-launcher.sh):
/tmp/dejavu1-use-stock means Snapmaker's screen until the next restart; onprinter/scripts/start.sh switches back.
Switching the screen touches nothing on the printer's disk. Whether Deja Vu1 starts again after a restart is the one thing
that does: set_stays() runs onprinter/scripts/install.sh `stay` or `leave`, which put the start-up file in place or take it
away and leave the screen on show alone. status() says plainly what a restart will do and, when Snapmaker's screen is on, why.
On a computer every answer is {"on_printer": false} and nothing can be switched.
"""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlparse

import fleet

LOCAL_MOONRAKER = "http://127.0.0.1:7125"
FLAG = os.environ.get("DEJAVU_FLAG", "/tmp/dejavu1-use-stock")
LAUNCHER_MOUNT = "/usr/bin/gui"
# the folder that holds backend/ and onprinter/
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLER = os.path.join(ROOT, "onprinter", "install-from-computer.py")
INSTALL_MODES = ("check", "try", "keep", "off", "remove")
START_SCRIPT = os.path.join(os.path.dirname(INSTALLER), "scripts", "start.sh")
INSTALL_SCRIPT = os.path.join(os.path.dirname(INSTALLER), "scripts", "install.sh")
BOOT_FILE = os.environ.get("DEJAVU_BOOT_FILE", "/etc/init.d/S99dejavu1")
OEM_FILE = os.environ.get("DEJAVU_OEM_DEBUG", "/oem/.debug")
TROUBLE_LOG = os.environ.get("DEJAVU_TROUBLE_LOG",
                             "/home/lava/printer_data/config/dejavu1/screen-trouble.log")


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


def _first_line(path, limit=200):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return " ".join(fh.readline().split())[:limit]
    except OSError:
        return ""


def _last_line(path, limit=200):
    """The newest non-empty line of a small log, or an empty string."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - 4096))
            text = fh.read().decode("utf-8", "replace")
    except OSError:
        return ""
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return lines[-1][:limit] if lines else ""


def persistence():
    """Will a restart start Deja Vu1 again? Two things must hold: the start-up file is in place, and the printer keeps its
    own changes through a restart (the Extended Firmware's data persistence page: the /oem/.debug file does that, and a
    firmware update takes both away again)."""
    boot = os.path.isfile(BOOT_FILE) and os.access(BOOT_FILE, os.X_OK)
    kept = os.path.exists(OEM_FILE)
    return {"stays": bool(boot and kept), "boot_file": bool(boot), "printer_keeps": bool(kept)}


def status(mounts_path="/proc/mounts"):
    if not active():
        return {"on_printer": False}
    installed = _screen_installed(mounts_path)
    if not installed:
        screen = "snapmaker"
    else:
        screen = "snapmaker" if os.path.exists(FLAG) else "deja_vu1"
    answer = {"on_printer": True, "screen_installed": installed, "screen": screen,
              "files": os.path.isfile(START_SCRIPT), "last_problem": _last_line(TROUBLE_LOG)}
    answer.update(persistence())
    # Why Snapmaker's screen is on, in the words the keeper wrote when it handed over.
    answer["why"] = _first_line(FLAG) if screen == "snapmaker" and os.path.exists(FLAG) else ""
    return answer


def _said(output):
    """What install.sh said in sentences: its check lines (ok, NO, step, note) left out."""
    return [
        line.strip()
        for line in (output or "").splitlines()
        if line.strip() and not line.startswith("  ")
    ]


def _lines_marked(output, mark):
    return [
        line.strip()[len(mark):].strip()
        for line in (output or "").splitlines()
        if line.startswith("  " + mark)
    ]


def set_stays(stay, run=subprocess.run):
    """Deja Vu1 starts after every restart (True) or stops doing that (False). The screen on show now is left alone.
    Returns status() plus `said`, the printer's own sentence about it."""
    if not active():
        raise ValueError(
            "Keeping Deja Vu1 through restarts works when Deja Vu1 runs on the printer itself.")
    if not os.path.isfile(INSTALL_SCRIPT):
        raise ValueError(
            "This copy has no start-up script for the printer, so nothing was changed.")
    try:
        done = run(["sh", INSTALL_SCRIPT, "stay" if stay else "leave"],
                   stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT,
                   universal_newlines=True,
                   timeout=30,
                   env=dict(os.environ, DEJAVU_DIR=ROOT))
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("The printer didn't take that: %s" % str(exc)[:120])
    out = getattr(done, "stdout", "") or ""
    said = _said(out)
    if done.returncode != 0:
        raise ValueError(" ".join(said[:2])
                         or "The printer didn't take that, so nothing was changed.")
    answer = status()
    answer["said"] = " ".join(line for line in said
                              if not line.startswith(("Right now:", "After a restart:")))[:300]
    answer["notes"] = _lines_marked(out, "note")
    return answer


def switch_screen(which, run=subprocess.run, mounts_path="/proc/mounts"):
    """Show Deja Vu1's screen or Snapmaker's on the printer's touchscreen, until the next restart."""
    if not active():
        raise ValueError(
            "Switching the printer's screen works when Deja Vu1 runs on the printer itself.")
    if which not in ("deja_vu1", "snapmaker"):
        raise ValueError("Pick deja_vu1 or snapmaker")
    if which == "snapmaker":
        # The screen sees the file within a second and hands over to Snapmaker's screen by itself.
        with open(FLAG, "w", encoding="utf-8") as fh:
            fh.write("asked for from Deja Vu1's phone page\n")
        return status(mounts_path)
    if not os.path.isfile(START_SCRIPT):
        raise ValueError(
            "This copy has no screen files, so there is no screen to show. Install the newest "
            "update."
        )
    try:
        os.remove(FLAG)
    except OSError:
        pass
    if _screen_installed(mounts_path):
        # start.sh stops anything left of an earlier copy, starts one copy of Deja Vu1's screen and stops Snapmaker's.
        run(["sh", START_SCRIPT], capture_output=True, timeout=60)
        return status(mounts_path)
    # Not switched on yet (a fresh start of the printer): the install script checks the printer, starts the screen and
    # waits for it to draw, and puts Snapmaker's screen back with its reason if it does not.
    try:
        done = run(["sh", INSTALL_SCRIPT, "try"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   universal_newlines=True, timeout=120, env=dict(os.environ, DEJAVU_DIR=ROOT))
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Deja Vu1's screen didn't start: %s" % str(exc)[:120])
    if done.returncode != 0:
        out = getattr(done, "stdout", "") or ""
        reasons = _lines_marked(out, "NO") or _said(out)
        raise ValueError("Deja Vu1's screen didn't start. " + " ".join(reasons[:3])[:300])
    return status(mounts_path)


# -- putting the screen on a printer from this computer (Settings, The printer's screen) --------------------------------
# One press opens a window on this computer that runs onprinter/install-from-computer.py. ssh asks for the printer's
# root password in that window, so the password never passes through Deja Vu1 or the page. The window waits for Enter
# and then closes; nothing keeps running. Only someone at this computer may open it (app_post.py).

def install_info():
    """What the Install button needs: the address of the first real printer added here, and whether ssh is there."""
    address = ""
    try:
        for entry in fleet.registered():
            host = urlparse(entry.get("moonraker_url", "")).hostname or ""
            if host and host not in ("127.0.0.1", "localhost"):
                address = host
                break
    except (OSError, ValueError):
        pass
    return {"on_printer": active(), "ssh": bool(shutil.which("ssh")), "address": address}


def _python():
    """The Python that runs Deja Vu1, but the one with a console window on Windows (pythonw.exe has none)."""
    exe = sys.executable or "python3"
    if os.path.basename(exe).lower() == "pythonw.exe":
        console = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(console):
            return console
    return exe


def installer_command(address, mode, phone=True):
    """The words to run the installer by hand, for a window that could not be opened."""
    argv = ["python3", "onprinter/install-from-computer.py", address, mode
            ] + ([] if phone else ["nophone"])
    return " ".join(shlex.quote(a) for a in argv)


MISSING_FILES = (
    "This copy doesn't have the printer-screen files yet. Open Settings, Version & updates and "
    "press Check for updates, then Install: the update puts them in place")


def files_present():
    """True when this copy holds what the printer needs: the installer, its script and the screen program."""
    folder = os.path.dirname(INSTALLER)
    return (os.path.isfile(INSTALLER)
            and os.path.isfile(os.path.join(folder, "scripts", "install.sh"))
            and os.path.isfile(os.path.join(folder, "dvscreen", "__init__.py")))


def load_installer():
    """onprinter/install-from-computer.py as a module, or ValueError when this copy has no printer-screen files."""
    import importlib.util
    if not files_present():
        # A copy updated by a version from before 0.20.89 gets the onprinter folder with its next update.
        raise ValueError(MISSING_FILES)
    spec = importlib.util.spec_from_file_location("dv_install", INSTALLER)
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    return installer


def open_installer(
    address, mode, phone=True, platform=None, popen=subprocess.Popen, which=shutil.which
):
    """Open a window that puts Deja Vu1's screen on the printer at `address` (or takes it off). Returns what happened."""
    installer = load_installer()
    address = str(address or "").strip()
    if active():
        raise ValueError("Deja Vu1 is already running on this printer.")
    if mode not in INSTALL_MODES:
        raise ValueError("Pick check, try, keep, off or remove")
    if not installer.valid_address(address):
        raise ValueError("Type the printer's IP address, such as 192.168.1.60")
    command = installer_command(address, mode, phone)
    if not which("ssh"):
        return {"opened": False, "reason": "no_ssh", "command": command}
    argv = [_python(), INSTALLER, address, mode] + ([] if phone else ["nophone"]) + ["pause"]
    platform = platform or sys.platform
    cwd = os.path.dirname(os.path.dirname(INSTALLER))
    try:
        if platform.startswith("win"):
            popen(argv,
                  cwd=cwd,
                  creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10),
                  close_fds=True)
            return {"opened": True, "command": command}
        if platform == "darwin":
            # Terminal opens a .command file in a window of its own; the file removes itself as it starts.
            fd, path = tempfile.mkstemp(prefix="dejavu1-install-", suffix=".command")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\nrm -f %s\ncd %s\nexec %s\n" % (
                    shlex.quote(path), shlex.quote(cwd), " ".join(shlex.quote(a) for a in argv)))
            os.chmod(path, 0o700)
            popen(["open", "-a", "Terminal", path])
            return {"opened": True, "command": command}
        for term, lead in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]),
                           ("konsole", ["-e"]), ("xfce4-terminal", ["-x"]), ("xterm", ["-e"])):
            if which(term):
                popen([term] + lead + argv, cwd=cwd, start_new_session=True)
                return {"opened": True, "command": command}
    except OSError:
        pass
    return {"opened": False, "reason": "no_window", "command": command}

"""
Deja Vu1 running on the printer itself, for a phone or tablet on the same Wi-Fi with no computer at all.

onprinter/scripts/phone-page.sh starts the server on the U1 with DEJAVU_ON_PRINTER=1. Then:
  - the printer it runs on is added by itself as "This printer" (Moonraker on 127.0.0.1:7125), once;
  - the phone page can switch the printer's touchscreen between Deja Vu1's screen and Snapmaker's own.

The switch is a small file in /tmp that the screen and its stand-in read (onprinter/scripts/gui-launcher.sh):
/tmp/dejavu1-use-stock means Snapmaker's screen until the next restart; onprinter/scripts/start.sh switches back.
Nothing here touches the printer's disk.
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
INSTALLER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "onprinter",
                         "install-from-computer.py")
INSTALL_MODES = ("check", "try", "keep", "off", "remove")
START_SCRIPT = os.path.join(os.path.dirname(INSTALLER), "scripts", "start.sh")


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
    # start.sh stops anything left of an earlier copy, starts one copy of Deja Vu1's screen and stops Snapmaker's.
    run(["sh", START_SCRIPT], capture_output=True, timeout=60)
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
    argv = ["python3", "onprinter/install-from-computer.py", address, mode] + ([] if phone else ["nophone"])
    return " ".join(shlex.quote(a) for a in argv)


MISSING_FILES = ("This copy doesn't have the printer-screen files yet. Open Settings, Version & updates and press "
                 "Check for updates, then Install: the update puts them in place")


def files_present():
    """True when this copy holds what the printer needs: the installer, its script and the screen program."""
    folder = os.path.dirname(INSTALLER)
    return (os.path.isfile(INSTALLER) and os.path.isfile(os.path.join(folder, "scripts", "install.sh"))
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


def open_installer(address, mode, phone=True, platform=None, popen=subprocess.Popen, which=shutil.which):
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
            popen(argv, cwd=cwd, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10), close_fds=True)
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
        for term, lead in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                           ("xfce4-terminal", ["-x"]), ("xterm", ["-e"])):
            if which(term):
                popen([term] + lead + argv, cwd=cwd, start_new_session=True)
                return {"opened": True, "command": command}
    except OSError:
        pass
    return {"opened": False, "reason": "no_window", "command": command}

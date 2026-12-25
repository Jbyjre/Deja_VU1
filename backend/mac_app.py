"""The Deja Vu1 app on a Mac: puts it in place and starts it.

Its program is backend/mac/main.m, and every Mac gets the same files. macOS
remembers "Deja Vu1 may use the home network" for the app exactly as it is, so
what differs per copy (the folder, the Python) stands in a start file outside
it. An older version made two apps out of scripts, which macOS 15 kept off the
network without asking; they are replaced.
"""

import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ID = "io.github.jbyjre.dejavu1.app"
NAME = "Deja Vu1.app"
OLDER_IDS = ("io.github.jbyjre.dejavu1", "io.github.jbyjre.dejavu1.link")
PARTS = {
    "Info.plist": "Contents/Info.plist",
    "deja-vu1": "Contents/MacOS/deja-vu1",
    "deja-vu1.icns": "Contents/Resources/deja-vu1.icns",
    "CodeResources": "Contents/_CodeSignature/CodeResources",
}
LSREGISTER = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/"
              "LaunchServices.framework/Support/lsregister")
NETWORK_SETTINGS = ("x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension"
                    "?Privacy_LocalNetwork")


def _home(env=None):
    return (os.environ if env is None else env).get("HOME") or os.path.expanduser("~")


def _support(env=None):
    return os.path.join(_home(env), "Library", "Application Support", "Deja Vu1")


def start_file(env=None):
    return os.path.join(_support(env), "start.sh")


def _id(app):
    try:
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            return plistlib.load(f).get("CFBundleIdentifier")
    except (OSError, ValueError, AttributeError, plistlib.InvalidFileException):
        return None


def place(env=None):
    """Where the icon goes: the Applications folder, or the one in the home
    folder when this account may not add apps for everybody."""
    own = os.path.join(_home(env), "Applications", NAME)
    if os.path.exists(own):
        return own
    everybody = os.path.join("/Applications", NAME)
    if _id(everybody) == ID or (env is None and os.access("/Applications", os.W_OK)
                                and not os.path.exists(everybody)):
        return everybody
    return own


def _same(app):
    for name, part in PARTS.items():
        try:
            with open(os.path.join(HERE, "backend", "mac", name), "rb") as ours, open(
                    os.path.join(app, part), "rb") as there:
                if ours.read() != there.read():
                    return False
        except OSError:
            return False
    return True


def put(app, run=subprocess.run):
    """The app at this path, new or brought up to date. A running one keeps
    its old program until it ends, so the folder is swapped as a whole."""
    if _same(app):
        return app
    fresh, old = app + ".new", app + ".old"
    for folder in (fresh, old):
        shutil.rmtree(folder, ignore_errors=True)
    for name, part in PARTS.items():
        target = os.path.join(fresh, part)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(os.path.join(HERE, "backend", "mac", name), "rb") as f:
            data = f.read()
        with open(target, "wb") as f:           # a copied file would keep the download mark
            f.write(data)
    os.chmod(os.path.join(fresh, PARTS["deja-vu1"]), 0o755)  # nosec B103: the app's program
    if os.path.lexists(app):
        os.rename(app, old)
    os.rename(fresh, app)
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(LSREGISTER):
        run([LSREGISTER, "-f", app], capture_output=True, timeout=20)
    return app


def write_start_file(python, env=None):
    """What the app runs. A Python that was removed or replaced since is looked
    for again, the way the install line does it."""
    here, path = shlex.quote(HERE), start_file(env)
    text = (
        "#!/bin/sh\n# Deja Vu1 writes this file at every start; the Deja Vu1 app runs it.\n"
        'PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"\nexport PATH\n'
        f"cd {here} || exit 90\nPY={shlex.quote(python)}\n"
        "\"$PY\" -c '' 2>/dev/null || PY=$(sh frontend/install.sh --python) || exit 91\n"
        f"exec \"$PY\" {shlex.quote(os.path.join(HERE, 'start.py'))} \"$@\"\n")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def remove_older(env=None, run=subprocess.run):
    """The two script apps of version 0.23.16 and before."""
    for name in (NAME, "Deja Vu1 Link.app"):
        app = os.path.join(_home(env), "Applications", name)
        if _id(app) in OLDER_IDS:
            if os.path.exists(LSREGISTER):
                run([LSREGISTER, "-u", app], capture_output=True, timeout=20)
            shutil.rmtree(app, ignore_errors=True)


def current(env=None):
    """The app to start: the icon, or a copy out of sight for somebody who
    deleted the icon."""
    for app in (place(env), os.path.join(_support(env), NAME)):
        if _id(app) == ID:
            return app
    return None


def hidden(env=None, run=subprocess.run):
    return put(os.path.join(_support(env), NAME), run)


def usable():
    """Whether this start can go through the app, which macOS runs with the
    account's own home folder."""
    if sys.platform != "darwin":
        return False
    import pwd
    return os.path.realpath(_home()) == os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)


def model(run=subprocess.run):
    """What kind of Mac this is, such as "Mac14,3, Apple M2, 8 GB"."""
    try:
        said = run(["/usr/sbin/sysctl", "-n", "hw.model", "machdep.cpu.brand_string", "hw.memsize"],
                   capture_output=True, text=True, timeout=5).stdout.split("\n")
        chip = re.sub(r"\((R|TM)\)| CPU| @.*", "", said[1])
        return f"{said[0]}, {chip}, {int(said[2]) // 2 ** 30} GB"
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def running():
    """Whether the app is open, also while it is closing."""
    done = subprocess.run(["pgrep", "-U", str(os.getuid()), "-f",
                           r"Deja Vu1\.app/Contents/MacOS/deja-vu1"], capture_output=True)
    return done.returncode == 0


def launch(app, words):
    """Open the app behind the other windows. False when macOS can't, for
    instance over SSH while nobody is signed in at the Mac. For a moment after
    the app has quit, macOS answers "error -600" and opens nothing."""
    for _ in range(4):
        try:
            done = subprocess.run(["/usr/bin/open", "-g", "-a", app, "--args"] + list(words),
                                  capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return False
        if done.returncode == 0:
            return True
        time.sleep(1)
    return False


def open_network_settings():
    """System Settings at the Local Network switches."""
    if sys.platform != "darwin":
        return False
    return subprocess.call(["/usr/bin/open", NETWORK_SETTINGS]) == 0

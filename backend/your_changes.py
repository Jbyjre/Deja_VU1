"""
Your changes: a folder on this computer where the person, or an AI they run there (Claude Code, Codex, Cursor and the
like), changes how Deja Vu1 looks and works, without forking the project or touching its files.

    <data>/your-changes/
        style.css      added after every stylesheet of the app
        script.js      run after every script of the app has loaded
        files/         pictures and fonts the two can use (/api/your-changes/files/<name>)
        AGENTS.md      the guide an AI reads first (written by Deja Vu1, rewritten at each start)
        CLAUDE.md      points Claude Code at AGENTS.md
        NOTES.md       the person's own notes; never touched

The data folder is outside what an update replaces (a git copy ignores it, a release update never writes there), so
the changes stay through every update and never block one. Nothing here is sent anywhere.

Who may change what: the files are written only by someone at this computer (by hand or by an AI they started); no
route writes them. Switching them on or off and making the folder are for this computer only (app_post.py). A backup
restore can bring the files back, so it holds them off until they are switched on again here (`hold`).
"""

import hashlib
import os
import re
import subprocess
import sys
import threading
import time

import storage

FOLDER = "your-changes"
STYLE = "style.css"
SCRIPT = "script.js"
FILES = "files"
# per file: a stylesheet or script past this is a mistake, not a change
MAX_BYTES = 2_000_000
_FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}\.(png|jpe?g|webp|gif|woff2?|ttf|otf)$",
                        re.I)
TYPES = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp",
    "gif": "image/gif", "woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf",
    "otf": "font/otf"
}
GUIDE_FILES = ("AGENTS.md", "CLAUDE.md")
_GUIDE_SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference",
                             "your-changes-guide.md")
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STARTER_STYLE = """/* Your changes to how Deja Vu1 looks. This file loads after every stylesheet of the app.
   Ask your AI for a change (it reads AGENTS.md in this folder), or write CSS here yourself.
   Saved changes show on this computer within a few seconds; other devices on their next reload. */
"""
STARTER_SCRIPT = """// Your changes to how Deja Vu1 works. This file runs after every script of the app has loaded.
// Ask your AI for a change (it reads AGENTS.md in this folder), or write JavaScript here yourself.
// Reload the page to run a saved change.

YourChanges.ready(() => {
  // For example: YourChanges.addButton('overview', { label: 'Hello', run: () => toast('Hello from your changes') });
});
"""

_lock = threading.Lock()
_stamp_cache = {"at": 0.0, "value": ""}


def folder():
    return os.path.join(storage.DATA_DIR, FOLDER)


def _state_path():
    return os.path.join(storage.DATA_DIR, "your_changes.json")


def _state():
    state = storage.load_json(_state_path(), None)
    if not isinstance(state, dict):
        state = {}
    return {"on": state.get("on", True) is not False, "held": state.get("held") or None}


def _save(state):
    storage.save_json(_state_path(), {"on": bool(state["on"]), "held": state.get("held")})


def _file_row(name, path):
    try:
        info = os.stat(path)
    except OSError:
        return None
    return {"name": name, "bytes": info.st_size, "changed": int(info.st_mtime)}


def _pictures():
    base = os.path.join(folder(), FILES)
    try:
        names = sorted(n for n in os.listdir(base)
                       if _FILE_NAME.match(n) and os.path.isfile(os.path.join(base, n)))
    except OSError:
        return []
    return [row for row in (_file_row(n, os.path.join(base, n)) for n in names[:200]) if row]


def present():
    """Which of the two loaded files exist: {"style": bool, "script": bool}."""
    base = folder()
    return {
        "style": os.path.isfile(os.path.join(base, STYLE)),
        "script": os.path.isfile(os.path.join(base, SCRIPT))
    }


def active():
    """True when the page should load the files: switched on, not held after a restore, and at least one exists."""
    state = _state()
    have = present()
    return state["on"] and not state["held"] and (have["style"] or have["script"])


def stamp():
    """
    A short text that changes when style.css or script.js changes, so an open page notices a saved change. Asked with
    every /api/app/alive (every 4 s from each open page), so it is worked out at most once a second.
    """
    now = time.monotonic()
    with _lock:
        if now - _stamp_cache["at"] < 1.0:
            return _stamp_cache["value"]
    parts = []
    if active():
        for name in (STYLE, SCRIPT):
            try:
                info = os.stat(os.path.join(folder(), name))
                parts.append(f"{name[0]}{info.st_mtime_ns}-{info.st_size}")
            except OSError:
                parts.append(name[0] + "0")
    value = hashlib.sha256(".".join(parts).encode()).hexdigest()[:12] if parts else ""
    with _lock:
        _stamp_cache.update(at=now, value=value)
    return value


def _forget_stamp():
    with _lock:
        _stamp_cache["at"] = 0.0


def status(here=False):
    """What Settings shows. The folder's path is only for a browser on this computer."""
    state = _state()
    base = folder()
    rows = [row for row in (_file_row(n, os.path.join(base, n)) for n in (STYLE, SCRIPT)) if row]
    answer = {
        "on": state["on"],
        "held": state["held"],
        "active": active(),
        "exists": os.path.isdir(base),
        "files": rows,
        "pictures": len(_pictures()),
        "stamp": stamp(),
        "here": bool(here),
    }
    if here:
        answer["folder"] = base
        answer["app_folder"] = APP_ROOT
    return answer


def set_on(on):
    state = _state()
    state["on"] = bool(on)
    if on:
        state["held"] = None
    _save(state)
    _forget_stamp()
    return status(here=True)


def hold(reason):
    """Keep the files off until someone at this computer switches them on again (a backup restore brought them)."""
    state = _state()
    state["held"] = str(reason)[:40]
    _save(state)
    _forget_stamp()


def guide_text():
    """The guide for an AI, with this copy's own folders filled in."""
    with open(_GUIDE_SOURCE, encoding="utf-8") as f:
        text = f.read()
    return text.replace("@FOLDER@", folder()).replace("@APP@", APP_ROOT)


def _write_if_changed(path, text):
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return
    except OSError:
        pass
    storage._write_atomic(path, text)


def refresh_guide():
    """Rewrite AGENTS.md and CLAUDE.md when the folder exists, so the guide always matches the running version."""
    base = folder()
    if not os.path.isdir(base):
        return False
    try:
        _write_if_changed(os.path.join(base, "AGENTS.md"), guide_text())
        _write_if_changed(
            os.path.join(base, "CLAUDE.md"),
            "# Deja Vu1: your changes\n\nRead and follow the guide in this folder:\n\n@AGENTS.md\n")
    except OSError:
        return False
    return True


def setup():
    """Make the folder with the guide and two starter files. Never overwrites a file that is already there."""
    base = folder()
    os.makedirs(os.path.join(base, FILES), exist_ok=True)
    for name, text in ((STYLE, STARTER_STYLE), (SCRIPT, STARTER_SCRIPT), (
            "NOTES.md",
            "# My notes\n\nWhat I changed and why. Deja Vu1 never writes to this file.\n")):
        path = os.path.join(base, name)
        if not os.path.exists(path):
            storage._write_atomic(path, text)
    refresh_guide()
    _forget_stamp()
    return status(here=True)


def read(name):
    """(bytes, content type) for style.css, script.js or files/<picture or font>, or None. Never follows a path."""
    base = folder()
    if name in (STYLE, SCRIPT):
        path = os.path.join(base, name)
        kind = "text/css; charset=utf-8" if name == STYLE else "text/javascript; charset=utf-8"
    elif name.startswith(FILES + "/") and _FILE_NAME.match(name[len(FILES) + 1:]):
        path = os.path.join(base, FILES, name[len(FILES) + 1:])
        kind = TYPES[name.rsplit(".", 1)[1].lower()]
    else:
        return None
    if not os.path.isfile(path) or os.path.islink(path) or os.path.getsize(path) > MAX_BYTES:
        return None
    with open(path, "rb") as f:
        return f.read(), kind


def reveal():
    """Open the folder in this computer's file manager (only ever asked by a browser on this computer)."""
    base = folder()
    if not os.path.isdir(base):
        raise ValueError("Set up your folder first.")
    try:
        if sys.platform.startswith("win"):
            os.startfile(base)                    # nosec B606: the app's own data folder
        elif sys.platform == "darwin":
            subprocess.Popen(["open", base])      # nosec B603 B607: the app's own data folder
        else:
            subprocess.Popen(
                ["xdg-open", base],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)  # nosec B603 B607: the app's own data folder
    except (OSError, AttributeError):
        raise ValueError(
            "This computer has no file manager Deja Vu1 can open. Copy the folder's path instead.")
    return {"ok": True, "words": "Opening your folder."}

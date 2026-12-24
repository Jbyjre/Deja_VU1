"""Settings, Security, Forget all keys: removes every key, token and password Deja
Vu1 keeps on this computer.

Removed: AI keys and a ChatGPT sign-in, paired devices, every settings field
named like a key, token, password, secret or webhook, and the login inside a
saved address (rtsp://user:pass@host), by the rule a backup uses. The copy
storage.py keeps beside each file (`.name.prev`) is cleaned too, or deleted
when the file holds nothing but secrets.

Printers stay in the list and ask for a key again. A login made in Claude Code
or ChatGPT's own program isn't touched; only the connection to it is forgotten.
"""

import json
import os
from pathlib import Path

import ai_providers
import ai_signin
import ai_vault
import backup
import fleet
import pairing
import storage

MAX_FILE_BYTES = 2 * 1024 * 1024          # settings files are small; big ones are caches and models
MAX_FILES = 5000
SKIP_DIRS = set(
    backup._EXCLUDED) | {"engine", "slicer-presets", "library", "timelapse", "thumbnails"}
# Files that hold nothing but secrets or their hashes: the earlier copy is
# deleted.
VAULT_FILES = ("ai_keys.json", "paired_devices.json")


def _files(root):
    """Every settings file and every earlier copy of one in the data folder
    (hidden copies included)."""
    found = []
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".") and not (Path(folder) / d).is_symlink()
        ]
        for name in sorted(names):
            path = Path(folder) / name
            if (path.is_symlink() or not (name.endswith(".json") or
                                          (name.startswith(".") and name.endswith(".json.prev")))):
                continue
            found.append(path)
            if len(found) >= MAX_FILES:
                return found
    return found


def _wipe_file(path, root):
    """Blank the secrets in one JSON file, writing it back without leaving an
    earlier copy. Returns the fields removed."""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return []
    removed = []
    cleaned = backup._clean(data, path.relative_to(root).as_posix(), removed, paths=False)
    if removed:
        # not save_json: it would copy the old file aside
        storage._write_atomic(str(path), json.dumps(cleaned, indent=2))
    return removed


def forget_all():
    """Forget every key. Returns what was removed, in numbers the screen can say."""
    root = Path(storage.DATA_DIR)
    ai = []
    with ai_providers._lock:
        stored = [
            pid for pid, entry in ai_providers._load().items() if isinstance(entry, dict) and entry
        ]
    # also forgets its tested models and picks another AI
    from ai_assistant import forget as forget_ai
    for pid in stored:
        try:
            forget_ai(pid)
            ai.append(ai_providers.provider(pid)["name"])
        # an unknown name in an old file: the sweep below blanks it
        except Exception:
            continue
    try:
        if ai_signin.status_chatgpt().get("signed_in"):
            ai_signin.sign_out_chatgpt()
            ai.append("ChatGPT sign-in")
    except Exception:
        pass
    devices = pairing.unpair_all()

    fields, files = 0, []
    printers = 0
    for path in _files(root):
        removed = _wipe_file(path, root)
        if removed:
            fields += len(removed)
            label = path.name.lstrip(".").replace(".prev", "")
            if not path.name.startswith(".") and label not in files:
                files.append(label)
            if not path.name.startswith(".") and label == "fleet.json":
                printers += sum(1 for r in removed if r.endswith("api_key"))
    # nothing in their earlier copy is worth keeping
    for name in VAULT_FILES:
        try:
            os.remove(storage.prev_path(str(root / name)))
        except OSError:
            pass
    ai_vault.forget_cache()
    try:
        # links that held a key are rebuilt without it
        fleet.sync_real_printers()
    except Exception:
        pass
    return {"ai": ai, "devices": devices, "fields": fields, "files": files, "printers": printers,
            "total": len(ai) + devices + fields}

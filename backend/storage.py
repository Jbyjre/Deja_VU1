"""Reads and writes the small JSON files under backend/data/.

save_json() writes a complete copy to a temporary file beside the real one and
swaps it in with os.replace. A power cut or two saves at the same moment can't
leave half a file, and readers see the old version or the new one.

load_json() renames a damaged file to <name>.corrupt-<time> and restores the
last good copy (.<name>.prev), then the newest safety copy (memory.py), and
starts from the defaults if neither has it. Repairs are noted for the dashboard
to show.
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import time


def _data_dir():
    """Where every module keeps its files: backend/data/, or the DEJAVU_DATA_DIR
    folder.

    Under the test runner, without a folder set, it is a fresh temporary
    folder, because the tests change printers, spools and settings and once
    replaced the real ones.
    """
    named = os.environ.get("DEJAVU_DATA_DIR")
    if named:
        return os.path.abspath(named)
    if "unittest" in sys.modules or "pytest" in sys.modules:
        import atexit
        import shutil
        folder = tempfile.mkdtemp(prefix="dejavu-test-data-")
        os.environ["DEJAVU_DATA_DIR"] = folder      # one folder for the whole run
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
        return folder
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


DATA_DIR = _data_dir()


# larger files keep no previous copy (history caches and the like)
PREV_MAX_BYTES = 4 * 1024 * 1024
_repairs = []                          # what load_json recovered, newest last (shown in Settings)
_repairs_lock = threading.Lock()


def prev_path(path):
    """Where save_json keeps the last good copy of `path`: a hidden file beside it."""
    folder, name = os.path.split(path)
    return os.path.join(folder, f".{name}.prev")


def repairs():
    """What was repaired since the server started: [{file, from, at}]."""
    with _repairs_lock:
        return list(_repairs)


def _note_repair(path, source):
    entry = {
        "file": os.path.basename(path), "from": source, "at": time.strftime("%Y-%m-%dT%H:%M:%S")
    }
    with _repairs_lock:
        _repairs.append(entry)
        del _repairs[:-20]
    sys.stderr.write(f"  Note: {entry['file']} was damaged and has been repaired from {source}\n")


REPLACE_TRIES = 8


def replace_file(source, target, tries=REPLACE_TRIES):
    """os.replace, tried again for a moment. On Windows an antivirus or the search
    indexer can hold the old file open and the swap fails with "access is
    denied", which once stopped an update."""
    for attempt in range(tries):
        try:
            return os.replace(source, target)
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.05 * (attempt + 1))     # about 1.4 s in all with 8 tries


def _write_atomic(path, text):
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        replace_file(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _recover(path):
    """A good earlier version of `path`: (data, where it came from), or (None, None)."""
    try:
        with open(prev_path(path), "r", encoding="utf-8") as fh:
            return json.load(fh), "its last good copy"
    except (OSError, ValueError, UnicodeDecodeError):
        pass
    try:
        import memory                      # safety copies; imported late, it imports this module
        return memory.recover(path)
    except Exception:
        return None, None


def load_json(path, default):
    """The file's contents, or `default` if it is missing and nothing can recover it."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default
    except (ValueError, UnicodeDecodeError):
        # json.JSONDecodeError is a ValueError. Keep the damaged file, then
        # repair it from an earlier good version or start from the defaults.
        aside = f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(path, aside)
        except OSError:
            pass
        data, source = _recover(path)
        if data is not None:
            try:
                _write_atomic(path, json.dumps(data, indent=2))
            except OSError:
                pass
            _note_repair(path, source)
            return data
        sys.stderr.write(
            f"  Warning: {os.path.basename(path)} was damaged and no earlier copy was found; "
            f"moved it to {os.path.basename(aside)} and started fresh\n")
        return default


def _keep_previous(path):
    """Copy the current file to its .prev before it is replaced, if it is good JSON."""
    try:
        if os.path.getsize(path) > PREV_MAX_BYTES:
            return
        with open(path, "r", encoding="utf-8") as fh:
            json.load(fh)
        shutil.copyfile(path, prev_path(path))
    except (OSError, ValueError, UnicodeDecodeError):
        # don't replace a good .prev with a damaged or missing file
        pass


def save_json(path, data, indent=2):
    """Write `data` to `path` in one step, so a reader finds the old file or the
    new one."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=indent)
            fh.flush()
            os.fsync(fh.fileno())
        if os.path.exists(path):
            _keep_previous(path)
        replace_file(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# Tokens and webhook addresses are saved for the dashboard to use but aren't
# sent back out, since anyone who opens the dashboard could read them, and a
# Home Assistant token controls the whole home. The settings pages get a masked
# stand-in, and saving that unchanged keeps the real value.

SECRET_MASK = "••••••••"


def mask_secret(value):
    """'' stays ''; anything else becomes dots, plus its last 4 characters when long."""
    value = str(value or "")
    if not value:
        return ""
    return SECRET_MASK + (value[-4:] if len(value) >= 16 else "")


def mask_address(value):
    """An address for the page: a user name and password inside it
    (rtsp://user:pass@host) become dots, the rest stays."""
    value = str(value or "")
    head, sep, rest = value.partition("://")
    if not sep:
        return value
    netloc, slash, tail = rest.partition("/")
    if "@" not in netloc:
        return value
    return head + "://" + SECRET_MASK + "@" + netloc.rsplit("@", 1)[-1] + slash + tail


def is_masked(value):
    """True for a stand-in produced by mask_secret (so: keep the saved value)."""
    return str(value or "").startswith(SECRET_MASK)

"""
file_library.py
===============

The dashboard's own shelf of print files: G-code ready to print, and STL /
3MF models to look at or convert. Files live in backend/data/files/ on the
machine running the dashboard. When a print is started, the chosen file is
uploaded to the printer the same way Moonraker's own upload works, so the
library is also where "start print from phone" gets its files from.

What it keeps per file: when it was added, opened and last printed (for the
"recent" list), where it came from (upload, sample, converted, edited), and
a cached analysis so the list stays fast - thumbnails, estimated time and
grams, and the pre-flight verdict are worked out once per version of the
file, not on every page load.

This is the dashboard's own storage, like the filament list, so it answers
whether or not a printer is connected. It never contains printer readings.
"""

import base64
import hashlib
import os
import re
import threading
import unicodedata
from datetime import datetime

import gcode_tools
import machines
import mesh_tools
import safe_zip
import sample_files
import storage

_DATA_DIR = storage.DATA_DIR
FILES_DIR = os.path.join(_DATA_DIR, "files")
_INDEX_PATH = os.path.join(_DATA_DIR, "file_index.json")
_THUMB_DIR = os.path.join(_DATA_DIR, "thumbs")
_FOLDERS_PATH = os.path.join(_DATA_DIR, "file_folders.json")

ALLOWED_EXTENSIONS = (".gcode", ".gco", ".g", ".3mf", ".stl", ".obj")
MAX_BYTES = 64 * 1024 * 1024
MAX_FOLDER_NAME = 40
MAX_FOLDERS = 100
_lock = threading.RLock()


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _load_index():
    if not os.path.exists(_INDEX_PATH):
        return {}
    return storage.load_json(_INDEX_PATH, {})


def _save_index(index):
    storage.save_json(_INDEX_PATH, index)


def kind_of(name):
    # Anything but a file name (missing, a number, a list - an odd request)
    # is no kind of file, rather than a crash.
    if not isinstance(name, str):
        return None
    lower = name.lower()
    if lower.endswith((".gcode", ".gco", ".g")):
        return "gcode"
    if lower.endswith(".3mf"):
        return "3mf"
    if lower.endswith(".obj"):
        return "obj"
    if lower.endswith(".stl"):
        return "stl"
    return None


# Latin letters with no accent to take off that still have a plain spelling.
_PLAIN_LATIN = str.maketrans({
    "ß": "ss", "ẞ": "SS", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ø": "o", "Ø": "O", "đ": "d",
    "Đ": "D", "ł": "l", "Ł": "L", "þ": "th", "Þ": "Th", "ð": "d", "Ð": "D", "ı": "i"
})


_RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"
                   } | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def clean_name(name):
    """
    A safe file name: no folders, no hidden files, only ordinary characters, and an extension this library understands.

    Accented letters lose their accent (Käse becomes Kase). Letters of other alphabets cannot stay in a name the printer
    sees too, and turning each into "_" made different names one file (кубик.stl and шарик.stl both became _____.stl, and
    the second replaced the first). A name with such letters keeps its plain part and ends in a short code taken from the
    whole original name: model-3f9a1c.stl. The same name always gives the same result, and a cleaned name cleans to itself.
    """
    name = os.path.basename(str(name or "").replace("\\", "/")).strip()
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.translate(_PLAIN_LATIN))
                    if not unicodedata.combining(c))
    cleaned = re.sub(r"[^A-Za-z0-9._ ()+-]", "_", plain)
    if any(ord(c) > 127 and c.isalnum() for c in plain):
        ext = next(
            (cleaned[-len(e) :] for e in ALLOWED_EXTENSIONS if cleaned.lower().endswith(e)), ""
        )
        stem = re.sub(r"_+", "_", cleaned[:len(cleaned) - len(ext)]).strip("_ .-")
        cleaned = f"{stem or 'model'}-{hashlib.sha1(name.encode('utf-8')).hexdigest()[:6]}{ext}"  # nosec B324: a short code that keeps two names apart, not a security check
    name = cleaned
    # Windows treats CON, NUL, COM1 and the like as devices whatever follows the dot, so saving a file with such a name
    # can hang or write to the console. A trailing "_" makes it an ordinary name (and CON_.stl is already one).
    stem, dot, rest = name.partition(".")
    if stem.rstrip(" ").upper() in _RESERVED_NAMES:
        name = stem.rstrip(" ") + "_" + dot + rest
    if not name or name.startswith("."):
        raise ValueError("That file name isn't allowed")
    if len(name) > 120:
        raise ValueError("File name is too long (120 characters at most)")
    if not name.lower().endswith(ALLOWED_EXTENSIONS):
        raise ValueError("Only .gcode, .3mf, .stl and .obj files can be added")
    return name


def _path(name):
    return os.path.join(FILES_DIR, clean_name(name))


def exists(name):
    try:
        return os.path.isfile(_path(name))
    except ValueError:
        return False


def stamp(name):
    """(size in bytes, modified time) of a library file, or None when it is not there. Cheap: no reading."""
    try:
        st = os.stat(_path(name))
    except (OSError, ValueError):
        return None
    return {"size": st.st_size, "mtime": st.st_mtime_ns}


def free_name(name):
    """`name` if no library file has it, else the same name with -2, -3 ... before the extension (never replaces)."""
    name = clean_name(name)
    if not exists(name):
        return name
    stem, ext = os.path.splitext(name)
    n = 2
    while True:
        tail = f"-{n}{ext}"
        candidate = clean_name(stem[:120 - len(tail)] + tail)
        if not exists(candidate):
            return candidate
        n += 1


def read_bytes(name):
    path = _path(name)
    if not os.path.isfile(path):
        raise ValueError(f"No file called {name} in the library")
    with open(path, "rb") as fh:
        return fh.read()


def read_text(name):
    if kind_of(name) != "gcode":
        raise ValueError("Only G-code files can be opened as text")
    return read_bytes(name).decode("utf-8", errors="replace")


def save(name, data, origin="upload", note=None, source=None):
    """Add or replace a file. Returns its library entry. source: where a model came from (site, page, designer...)."""
    name = clean_name(name)
    if not data:
        raise ValueError("The file is empty")
    if len(data) > MAX_BYTES:
        raise ValueError("Files over 64 MB can't be added")
    with _lock:
        os.makedirs(FILES_DIR, exist_ok=True)
        with open(os.path.join(FILES_DIR, name), "wb") as fh:
            fh.write(data)
        index = _load_index()
        entry = index.get(name, {"added_at": _now()})
        entry.update({"origin": origin, "size": len(data), "summary": None,
                      "modified_at": _now()})
        if note:
            entry["note"] = note
        if source:
            entry["source"] = dict(source)
        elif origin not in ("edited", "restored"):
            # a new file under the same name came from somewhere else
            entry.pop("source", None)
        index[name] = entry
        _save_index(index)
    return describe(name)


def delete(name):
    name = clean_name(name)
    with _lock:
        for path in (os.path.join(FILES_DIR, name), os.path.join(FILES_DIR, name + ".orig"),
                     os.path.join(_THUMB_DIR, name + ".png")):
            if os.path.exists(path):
                os.remove(path)
        index = _load_index()
        index.pop(name, None)
        _save_index(index)
    return list_files()


def touch(name, field):
    """Record that a file was opened or printed, for the recent list."""
    name = clean_name(name)
    with _lock:
        index = _load_index()
        if name in index:
            index[name][field] = _now()
            _save_index(index)


# ---------------------------------------------------------------------------
# Analysis and thumbnails, cached per file version
# ---------------------------------------------------------------------------

def analysis(name):
    """Full G-code analysis (with toolpath) - not cached, it's large."""
    return gcode_tools.analyze(read_text(name))


# The pre-flight check of a large file takes seconds (a million-line file
# is about 10 s here, longer on a Raspberry Pi), and the Confirm Print
# screen, the start itself and the queue each ask for it. Remembered per
# file *version* - its size and modification time - so a file that is
# edited or replaced is always checked again, never answered from memory.
_ANALYSIS_KEEP = 8
_analysis_cache = {}
_analysis_lock = threading.Lock()


def checked(name, machine=None):
    """
    The G-code analysis without a toolpath, for the gate and the queue (a
    copy each time), checked against `machine` (machines.py; the U1 if None).
    """
    import copy
    path = _path(name)
    st = os.stat(path)
    key = (clean_name(name), st.st_mtime_ns, st.st_size, machines.key(machine))
    with _analysis_lock:
        hit = _analysis_cache.get(key)
    if hit is None:
        hit = gcode_tools.analyze(read_text(name), want_toolpath=False, machine=machine)
        with _analysis_lock:
            # older versions
            for old in [k for k in _analysis_cache if k[0] == key[0] and k[1:3] != key[1:3]]:
                del _analysis_cache[old]
            _analysis_cache[key] = hit
            while len(_analysis_cache) > _ANALYSIS_KEEP:
                del _analysis_cache[next(iter(_analysis_cache))]
    return copy.deepcopy(hit)


def _summarize(name):
    kind = kind_of(name)
    data = read_bytes(name)
    summary = {"kind": kind}
    thumb = None
    try:
        if kind == "gcode":
            text = data.decode("utf-8", errors="replace")
            result = gcode_tools.analyze(text, want_toolpath=False)
            summary.update({
                "estimated_hours": result["estimated_hours"],
                "filament_grams": result["filament_grams"],
                "layers": result["layers"],
                "tools_used": result["tools_used"],
                "footprint_mm": result["footprint_mm"],
                "preflight": result["preflight"]["verdict"],
                "materials": result["meta"].get("filament_types"),
                "colours": result["meta"].get("filament_colours"),
            })
            uri = gcode_tools.extract_thumbnail(text)
            if uri:
                thumb = base64.b64decode(uri.split(",", 1)[1])
        else:
            # Streamed: count and bounds exact, the thumbnail from an even
            # sample - a detailed model never has to fit in memory whole.
            model = mesh_tools.summarize(data, name)
            b = model["bounds"]
            summary.update({"triangles": model["count"], "size_mm": b["size"] if b else None,
                            "application": model["info"].get("application")})
            if kind == "3mf":
                z = safe_zip.open_archive(data, "3MF file")
                for part in ("Metadata/plate_1.png", "Metadata/thumbnail.png"):
                    if part in z.namelist():
                        png = safe_zip.read(z, part, limit=8 * 1024 * 1024, what="3MF file")
                        thumb = png if png.startswith(b"\x89PNG\r\n\x1a\n") else None
                        break
                try:
                    import project_plates          # imported here: it imports this module
                    plates = project_plates.describe_data(data)["count"]
                except ValueError:
                    plates = 0
                if plates > 1:
                    summary["plates"] = plates
                # A project sliced in its slicer carries the slicer's own time and weight (Metadata/slice_info.config); the
                # queue, the desk and the cost read them like a G-code file's. None when it was never sliced.
                import project_index           # imported here: it imports this module
                sliced = project_index._slice_info(z)
                summary["sliced"] = sliced
                if sliced:
                    summary["estimated_hours"] = sliced["hours"]
                    summary["filament_grams"] = sliced["grams"]
                    summary["estimate_from"] = "project"
            if thumb is None:
                thumb = mesh_tools.png_thumbnail(model["sample"])
    except (ValueError, KeyError, OSError) as exc:
        summary["error"] = str(exc)
    if thumb:
        os.makedirs(_THUMB_DIR, exist_ok=True)
        with open(os.path.join(_THUMB_DIR, name + ".png"), "wb") as fh:
            fh.write(thumb)
    summary["has_thumbnail"] = bool(thumb)
    return summary


def describe(name):
    name = clean_name(name)
    with _lock:
        index = _load_index()
        entry = index.get(name)
        if entry is None:
            raise ValueError(f"No file called {name} in the library")
        summary = entry.get("summary")
        # a 3MF summarised before the project's own sliced time was read is read again once
        if (not summary or
            (kind_of(name) == "3mf" and "sliced" not in summary and not summary.get("error"))):
            entry["summary"] = _summarize(name)
            index[name] = entry
            _save_index(index)
    return {"name": name, "kind": kind_of(name),
            "has_original": os.path.exists(os.path.join(FILES_DIR, name + ".orig")), **entry}


def thumbnail(name):
    describe(name)          # makes sure it has been generated
    path = os.path.join(_THUMB_DIR, clean_name(name) + ".png")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        return fh.read()


def origins():
    """Each file's origin and note from the index, without opening any file: {name: {"origin", "note"}}."""
    with _lock:
        index = _load_index()
    return {n: {"origin": e.get("origin"), "note": e.get("note")} for n, e in index.items()
            if os.path.isfile(os.path.join(FILES_DIR, n))}


# ---------------------------------------------------------------------------
# Folders: labels on files, one level. The files stay where they are, so no name that the queue, the print record or a project
# remembers ever changes; a folder is a note in the index and an empty one is kept in its own small file.
# ---------------------------------------------------------------------------
def clean_folder(name):
    """A folder name as it is kept: spaces tidied, never empty, never long, no control characters."""
    text = re.sub(r"\s+", " ", str(name if name is not None else "")).strip()
    if not text:
        raise ValueError("Give the folder a name")
    if len(text) > MAX_FOLDER_NAME:
        raise ValueError(f"A folder name can be at most {MAX_FOLDER_NAME} characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ValueError("A folder name can't contain control characters")
    return text


def _stored_folders():
    data = storage.load_json(_FOLDERS_PATH, {})
    listed = data.get("folders") if isinstance(data, dict) else None
    out = []
    for item in listed if isinstance(listed, list) else []:
        if (isinstance(item, str) and item.strip()
                and not any(item.lower() == o.lower() for o in out)):
            out.append(item.strip()[:MAX_FOLDER_NAME])
    return out[:MAX_FOLDERS]


def _same(a, b):
    return a.casefold() == b.casefold()


def _find(names, wanted):
    return next((n for n in names if _same(n, wanted)), None)


def folders():
    """Every folder, the empty ones too, in alphabetical order."""
    with _lock:
        names = _stored_folders()
        for entry in _load_index().values():
            label = entry.get("folder")
            if isinstance(label, str) and label and _find(names, label) is None:
                names.append(label)
    return sorted(names, key=str.casefold)


def _remember(names):
    storage.save_json(_FOLDERS_PATH, {"folders": sorted(names, key=str.casefold)})


def create_folder(name):
    name = clean_folder(name)
    with _lock:
        names = folders()
        if _find(names, name) is None:
            if len(names) >= MAX_FOLDERS:
                raise ValueError(f"There can be at most {MAX_FOLDERS} folders")
            _remember(_stored_folders() + [name])
    return list_files()


def rename_folder(old, new):
    old, new = clean_folder(old), clean_folder(new)
    with _lock:
        names = folders()
        current = _find(names, old)
        if current is None:
            raise ValueError(f"There is no folder called {old}")
        clash = _find(names, new)
        if clash is not None and not _same(clash, current):
            raise ValueError(f"There is already a folder called {clash}")
        index = _load_index()
        for entry in index.values():
            if entry.get("folder") == current:
                entry["folder"] = new
        _save_index(index)
        kept = [n for n in _stored_folders() if not _same(n, current) and not _same(n, new)]
        _remember(kept + [new])
    return list_files()


def delete_folder(name):
    """Remove a folder. Its files stay in the library, in no folder."""
    name = clean_folder(name)
    with _lock:
        current = _find(folders(), name)
        if current is None:
            raise ValueError(f"There is no folder called {name}")
        index = _load_index()
        for entry in index.values():
            if entry.get("folder") == current:
                entry.pop("folder", None)
        _save_index(index)
        _remember([n for n in _stored_folders() if not _same(n, current)])
    return list_files()


def set_folder(name, folder):
    """Put a file in a folder, made if it is new, or take it out of its folder when `folder` is empty."""
    name = clean_name(name)
    with _lock:
        index = _load_index()
        if name not in index or not os.path.isfile(os.path.join(FILES_DIR, name)):
            raise ValueError(f"No file called {name} in the library")
        if folder is None or not str(folder).strip():
            index[name].pop("folder", None)
        else:
            label = clean_folder(folder)
            names = folders()
            known = _find(names, label)
            if known is None:
                if len(names) >= MAX_FOLDERS:
                    raise ValueError(f"There can be at most {MAX_FOLDERS} folders")
                _remember(_stored_folders() + [label])
            index[name]["folder"] = known or label
        _save_index(index)


def move_files(names, folder):
    """Put several files in one folder (or none). Refuses all of them if one name is wrong, so nothing moves halfway."""
    if not isinstance(names, list) or not names:
        raise ValueError("Choose the files to move")
    if len(names) > 500:
        raise ValueError("Move at most 500 files at a time")
    clean = [clean_name(n) for n in names]
    with _lock:
        for n in clean:
            if not exists(n):
                raise ValueError(f"No file called {n} in the library")
        for n in clean:
            set_folder(n, folder)
    return list_files()


def list_files():
    with _lock:
        index = _load_index()
        # Drop entries whose file was removed outside the dashboard.
        missing = [n for n in index if not os.path.isfile(os.path.join(FILES_DIR, n))]
        for n in missing:
            index.pop(n)
        if missing:
            _save_index(index)
        names = list(index)
    files = [describe(n) for n in names]
    files.sort(key=lambda f: f.get("added_at", ""), reverse=True)
    recent = sorted((f for f in files if f.get("last_opened") or f.get("last_printed")),
                    key=lambda f: max(f.get("last_opened") or "", f.get("last_printed") or ""),
                    reverse=True)[:5]
    return {"files": files, "recent": [f["name"] for f in recent], "folders": folders()}


# ---------------------------------------------------------------------------
# Edits (G-code only) - the original is kept the first time
# ---------------------------------------------------------------------------

def save_edit(name, edits):
    """Apply a list of small edits, re-check the file, and save it."""
    if not isinstance(edits, list) or not edits:
        raise ValueError("No edits to apply")
    if len(edits) > 20:
        raise ValueError("Apply at most 20 edits at a time")
    text = read_text(name)
    for edit in edits:
        text = gcode_tools.apply_edit(text, edit)
    name = clean_name(name)
    original = os.path.join(FILES_DIR, name + ".orig")
    with _lock:
        if not os.path.exists(original):
            with open(original, "wb") as fh:
                fh.write(read_bytes(name))
    entry = save(name, text.encode("utf-8"), origin="edited")
    return {"file": entry, "preflight": gcode_tools.preflight(text)}


def restore_original(name):
    name = clean_name(name)
    original = os.path.join(FILES_DIR, name + ".orig")
    if not os.path.exists(original):
        raise ValueError("There is no saved original for this file")
    with open(original, "rb") as fh:
        data = fh.read()
    os.remove(original)
    return save(name, data, origin="restored")


def add_samples():
    added = []
    for sample in sample_files.SAMPLES:
        if not exists(sample):
            save(sample, sample_files.build(sample), origin="sample")
            added.append(sample)
    return {"added": added, **list_files()}


def reset():
    """Empty the library. Useful for tests."""
    with _lock:
        for folder in (FILES_DIR, _THUMB_DIR):
            if os.path.isdir(folder):
                for n in os.listdir(folder):
                    os.remove(os.path.join(folder, n))
        _save_index({})
        if os.path.exists(_FOLDERS_PATH):
            os.remove(_FOLDERS_PATH)

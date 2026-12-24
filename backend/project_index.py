"""
project_index.py
================

The Projects part of Files: one list of everything you can open, whichever
slicer made it, and the one action that matters, Open.

  - listing()   the library's files and the recent projects of every slicer
                found on this computer (Snapmaker Orca, OrcaSlicer, Bambu
                Studio, Creality Print, Elegoo Slicer, QIDI Studio,
                Flashforge Orca, PrusaSlicer), newest first, each with what the
                file says about itself: the slicer, plates, colours and heads,
                and print time and filament when the project was sliced.
                Nothing in the slicers' folders is changed.
  - open_project()   brings a project in (a copy in the library) and, when it
                was made for another printer, sets it up for the U1 by itself
                with the converter, then says in words what carried over and
                what did not. A project the slicer changed since it was
                brought in is brought in again; the earlier copy stays.
  - reveal()    opens the slicer's own file with this computer's .3mf program
                or shows it in the folder, so you can carry on there.

What a file says about itself is read from the project's own parts. The sliced
time and weight are in Metadata/slice_info.config: one <plate> per plate with
<metadata key="prediction"> (estimated seconds) and <metadata key="weight">
(grams), as the Bambu Studio family writes them (checked against the writer
and the reader in OrcaSlicer's bbs_3mf.cpp and PartPlate.cpp, 29 November 2026).
A project that was never sliced has no such part and shows no time.

Paths stay on this computer: the browser only sees names and ids. The slicers' folders are read only after the
person said yes once (set_slicers, shown in Files as a question with two buttons); with no or no answer they are
never opened.
"""

import math
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from xml.parsers import expat

import colour_map
import converter_3mf
import file_library
import orca_import
import project_plates
import safe_zip
import storage

_DATA_DIR = storage.DATA_DIR
_LINKS_PATH = os.path.join(_DATA_DIR, "project_links.json")
_SETTINGS_PATH = os.path.join(_DATA_DIR, "project_settings.json")
_lock = threading.RLock()

SLICE_INFO = "Metadata/slice_info.config"
THUMB_PARTS = ("Metadata/plate_1.png", "Metadata/thumbnail.png")
DETAIL_MAX_BYTES = 96 * 1024 * 1024      # larger projects are listed by name, size and date only
# uncached projects read per listing; the page asks again for the rest
DETAILS_PER_REQUEST = 4
DETAILS_SECONDS = 2.5                    # and a listing never spends longer than this reading them
CACHE_LIMIT = 300
SAFE_OPEN_SUFFIX = ".3mf"
_cache = {}


class ProjectError(ValueError):
    """A request the Projects list can't carry out; the message says why in plain words."""


# ---------------------------------------------------------------------------
# What a project file says about itself
# ---------------------------------------------------------------------------

def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) and 0 <= number < 1e8 else 0.0


def _slice_info(archive):
    """{"hours", "grams"} summed over the plates that were sliced, or None for a project never sliced."""
    if SLICE_INFO not in archive.namelist():
        return None
    try:
        raw = safe_zip.read(archive, SLICE_INFO, limit=4 * 1024 * 1024, what="3MF project")
    except safe_zip.DamagedArchive:
        return None
    total = {"seconds": 0.0, "grams": 0.0, "in_plate": False}

    def start(name, attrs):
        if name == "plate":
            total["in_plate"] = True
        elif name == "metadata" and total["in_plate"]:
            if attrs.get("key") == "prediction":
                total["seconds"] += _num(attrs.get("value"))
            elif attrs.get("key") == "weight":
                total["grams"] += _num(attrs.get("value"))

    def end(name):
        if name == "plate":
            total["in_plate"] = False

    def refuse(*_):
        raise expat.ExpatError("a document type declaration is not allowed")

    parser = expat.ParserCreate()
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.StartDoctypeDeclHandler = refuse
    try:
        parser.Parse(raw, True)
    except (expat.ExpatError, ValueError):
        return None
    if total["seconds"] <= 0:
        return None
    return {"hours": round(total["seconds"] / 3600, 2), "grams": round(total["grams"], 1) or None}


def read_details(source):
    """What a 3MF project says about itself. source is the file's bytes or a path; never raises."""
    out = {
        "slicer": "", "source": "unknown", "ready": False, "has_settings": False, "plates": 1,
        "colours": [], "types": [], "filaments": 0, "heads": 0, "over_heads": False, "sliced": None,
        "thumbnail": False, "error": None
    }
    try:
        info = converter_3mf.inspect(source)
    except converter_3mf.ConversionError as exc:
        out["error"] = str(exc)
        return out
    out.update(slicer=info["source_label"] or info["application"], source=info["source"],
               ready=info["ready"], has_settings=info["has_settings"])
    try:
        filaments = colour_map.read(source)["filaments"]
        # no assignment means the first filament
        used = [f for f in filaments if f["used"]] or filaments[:1]
    except (colour_map.ColourMapError, ValueError):
        used = []
    out.update(colours=[f["colour"] for f in used if f.get("colour")][:8],
               types=sorted({f["type"] for f in used if f.get("type")}), filaments=len(used),
               heads=min(len(used), colour_map.HEADS), over_heads=len(used) > colour_map.HEADS)
    try:
        with safe_zip.open_archive(source, "3MF project") as archive:
            out["sliced"] = _slice_info(archive)
            out["thumbnail"] = any(part in archive.namelist() for part in THUMB_PARTS)
        out["plates"] = max(1, project_plates.describe_data(source)["count"])
    except ValueError:
        pass
    return out


def _cached(key, make):
    with _lock:
        if key in _cache:
            return _cache[key]
    value = make()
    with _lock:
        _cache[key] = value
        while len(_cache) > CACHE_LIMIT:
            _cache.pop(next(iter(_cache)))
    return value


def _is_cached(key):
    with _lock:
        return key in _cache


def _details_for(key, path, size, budget):
    """(details, state): state is ready, pending (asked again later) or too_large (never read here)."""
    if _is_cached(key):
        return _cached(key, None), "ready"
    if size > DETAIL_MAX_BYTES:
        return None, "too_large"
    if budget["left"] <= 0 or time.monotonic() >= budget["until"]:
        budget["pending"] += 1
        return None, "pending"
    budget["left"] -= 1
    return _cached(key, lambda: read_details(path)), "ready"


# ---------------------------------------------------------------------------
# Permission to look in the slicers' folders
# ---------------------------------------------------------------------------

def slicers_allowed():
    """True or False once the person has answered, None while they have not been asked."""
    data = storage.load_json(_SETTINGS_PATH, {})
    value = data.get("slicers") if isinstance(data, dict) else None
    return value if isinstance(value, bool) else None


def set_slicers(allowed):
    """Show the projects in the slicers on this computer (True) or never read their folders (False)."""
    if not isinstance(allowed, bool):
        raise ProjectError("Choose on or off")
    storage.save_json(_SETTINGS_PATH, {"slicers": allowed})
    return {"slicers_allowed": allowed}


def _scan():
    """The slicers' recent projects, only when the person allowed it. Nothing else reads their folders here."""
    return orca_import.scan(presets=False) if slicers_allowed() else []


def _find(item_id):
    return orca_import.find_project(item_id) if slicers_allowed() else None


# ---------------------------------------------------------------------------
# Which library file came from which slicer project
# ---------------------------------------------------------------------------

def _links():
    data = storage.load_json(_LINKS_PATH, {})
    return data if isinstance(data, dict) else {}


def _save_links(links):
    storage.save_json(_LINKS_PATH, links)


def _epoch(iso):
    try:
        return int(datetime.fromisoformat(iso).timestamp())
    except (TypeError, ValueError):
        return 0


def _stat(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return int(st.st_mtime), st.st_size


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------

def _gcode_details(summary):
    colours = [c for c in (summary.get("colours") or []) if isinstance(c, str)]
    return {
        "slicer": "",
        "source": "gcode",
        "ready": True,
        "plates": 1,
        "colours": colours[:8],
        "types": sorted({t for t in (summary.get("materials") or []) if isinstance(t, str)}),
        "filaments": len(summary.get("tools_used") or []),
        "heads": len(summary.get("tools_used") or []),
        "over_heads": False,
        "sliced": (
            {"hours": summary.get("estimated_hours"), "grams": summary.get("filament_grams")}
            if summary.get("estimated_hours")
            else None
        ),
        "error": None,
    }


def _row_for_file(entry, budget, links_by_name):
    name = entry["name"]
    summary = entry.get("summary") or {}
    st = _stat(os.path.join(file_library.FILES_DIR, name))
    row = {
        "key": "file:" + name,
        "open_key": "file:" + name,
        "name": name,
        "kind": entry["kind"],
        "origin": entry.get("origin"),
        "note": entry.get("note"),
        "bytes": entry.get("size") or (st[1] if st else 0),
        "modified": _epoch(entry.get("modified_at")) or (st[0] if st else 0),
        "opened": max(_epoch(entry.get("last_opened")), _epoch(entry.get("last_printed"))),
        "in_files": True,
        "thumbnail": bool(summary.get("has_thumbnail")),
        "plates": summary.get("plates") or 1,
        "triangles": summary.get("triangles"),
        "size_mm": summary.get("size_mm"),
        "details": None,
        "detail_state": "none",
        "from": None,
    }
    if entry["kind"] == "gcode":
        row["details"], row["detail_state"] = _gcode_details(summary), "ready"
    elif entry["kind"] == "3mf" and st:
        row["details"], row["detail_state"] = _details_for(
            ("file", name, st[0], st[1]), Path(file_library.FILES_DIR) / name, st[1], budget
        )
    link = links_by_name.get(name)
    if link:
        row["from"] = {
            "app": link.get("app"), "id": link.get("id"), "name": link.get("name"),
            "changed": False, "listed": False, "u1_copy": link.get("u1_copy")
        }
    return row


def listing():
    """Everything Files can open, newest first. Reads at most a few uncached projects per call (see pending)."""
    index = file_library.list_files()
    links = _links()
    by_name = dict(links)
    budget = {
        "left": DETAILS_PER_REQUEST, "until": time.monotonic() + DETAILS_SECONDS, "pending": 0
    }
    entries = {f["name"]: f for f in index["files"]}
    # A raw copy whose U1 copy exists is shown as one row: the U1 copy, with the original beside it.
    hidden = {name for name, link in links.items()
              if link.get("u1_copy") and link["u1_copy"] in entries and name in entries}
    rows = [_row_for_file(f, budget, by_name) for f in index["files"] if f["name"] not in hidden]
    for row in rows:
        folded = next((n for n, link in links.items() if link.get("u1_copy") == row["name"]), None)
        if folded and not row["from"]:
            link = links[folded]
            row["from"] = {
                "app": link.get("app"), "id": link.get("id"), "name": link.get("name"),
                "changed": False, "listed": False, "u1_copy": row["name"], "original": folded
            }
    # The slicers' own recent lists.
    found = _scan()
    seen_ids, slicers = set(), []
    for app in found:
        count = 0
        for item in app["projects"]:
            if item["id"] in seen_ids:
                continue
            seen_ids.add(item["id"])
            count += 1
            linked = next((r for r in rows if r["from"] and r["from"].get("id") == item["id"]),
                          None)
            if linked:
                now = (item["modified"], item["bytes"])
                was = links.get(linked["from"].get("original") or linked["name"], {})
                linked["from"]["listed"] = True
                linked["from"]["changed"] = (bool(was)
                                             and (was.get("modified"), was.get("bytes")) != now)
                if linked["from"]["changed"]:
                    # Open on a changed row brings the new version in
                    linked["open_key"] = "slicer:" + item["id"]
                continue
            rows.append(_row_for_slicer(item, app["app"], budget))
        slicers.append({"app": app["app"], "count": count})
    rows.sort(key=lambda r: max(r["modified"], r["opened"]), reverse=True)
    recent = [n for n in index["recent"] if n in entries]
    return {
        "projects": rows, "slicers": slicers, "found": bool(found), "pending": budget["pending"],
        "slicers_allowed": slicers_allowed(), "last": recent[0] if recent else None,
        "slicer_app": slicer_app()[1],
        "note": "Nothing in your slicers' folders is changed. A project is copied into Files when "
                "you open it."
    }


def _row_for_slicer(item, app, budget):
    details, state = _details_for(("slicer", item["id"], item["modified"], item["bytes"]),
                                  Path(item["_path"]), item["bytes"], budget)
    return {
        "key": "slicer:" + item["id"], "open_key": "slicer:" + item["id"], "name": item["name"],
        "kind": "3mf", "origin": None, "note": None, "bytes": item["bytes"],
        "modified": item["modified"], "opened": 0, "in_files": False,
        "thumbnail": details["thumbnail"] if details else True,
        "plates": (details or {}).get("plates") or 1, "triangles": None, "size_mm": None,
        "details": details, "detail_state": state, "from": {
            "app": app, "id": item["id"], "name": item["name"], "changed": False, "listed": True,
            "u1_copy": None
        }
    }


# ---------------------------------------------------------------------------
# Thumbnails
# ---------------------------------------------------------------------------

def thumbnail(key):
    """The picture a project carries for its first plate, or None."""
    kind, _, value = str(key or "").partition(":")
    if kind == "file":
        return file_library.thumbnail(value)
    item = _find(value) if kind == "slicer" else None
    if not item:
        return None
    try:
        with safe_zip.open_archive(Path(item["_path"]), "3MF project") as archive:
            for part in THUMB_PARTS:
                if part in archive.namelist():
                    png = safe_zip.read(archive, part, limit=8 * 1024 * 1024, what="3MF project")
                    return png if png.startswith(b"\x89PNG\r\n\x1a\n") else None
    except ValueError:
        return None
    return None


# ---------------------------------------------------------------------------
# Open: bring in, set up for the U1, say what happened
# ---------------------------------------------------------------------------

def _stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _before_name(name):
    stem, dot, ext = name.rpartition(".")
    return file_library.clean_name(f"{stem}-before-{_stamp()}{dot}{ext}")


def _free_name(name):
    """A library name that nothing else uses, keeping the extension."""
    base, dot, ext = name.rpartition(".")
    candidate, n = name, 2
    while file_library.exists(candidate):
        candidate = file_library.clean_name(f"{base}-{n}{dot}{ext}")
        n += 1
    return candidate


def _keep_earlier(name, earlier, replacement):
    """Save the current copy of name under a dated name before it is replaced by different bytes."""
    if file_library.exists(name):
        current = file_library.read_bytes(name)
        if current != replacement:
            kept = _before_name(name)
            file_library.save(kept, current, origin="earlier",
                              note=f"The copy of {name} from before it was brought in again")
            earlier.append(kept)


def says(report, info, name):
    """The short list, in plain words, of what happened to a converted project (no setting names)."""
    words = [f"Made in {info['source_label']}. It is set up for the Snapmaker U1 now."]
    original = report.get("original_printer")
    if original and report.get("source") != "prusa":
        words.append(
            f"The printer was {original}; it is the Snapmaker U1 now, with its real bed and start "
            "code."
        )
    if report.get("layer_height"):
        kept = len(report.get("kept") or [])
        words.append(f"Layer height {report['layer_height']} mm stays"
                     + (f", with the {kept} other settings its maker changed." if kept else "."))
    colours = report.get("colours")
    if colours and colours.get("summary"):
        words.append(f"Colours: {colours['summary']}.")
    for warning in report.get("warnings") or []:
        if isinstance(warning, str) and warning not in words:
            words.append(warning)
    return words[:14]


def open_project(key, plan=None, loaded=None, again=False, convert=True):
    with _lock:
        return _open_project(key, plan, loaded, again, convert)


def _open_project(key, plan, loaded, again, convert):
    """
    Bring the project in and set it up for the U1. key is "file:<name>" or "slicer:<id>".

    Returns {"name": the library file to open in the Slicer, "file": its entry, "original": the copy as it came
    or None, "converted": bool, "source", "source_label", "words": [...], "report", "earlier": [...],
    "unchanged": bool, "problem": None or the converter's own error}. A project that cannot be converted still
    comes in as it is, with "problem" saying why, so nothing is lost.
    """
    kind, _, value = str(key or "").partition(":")
    earlier, links = [], _links()
    if kind == "slicer":
        if not slicers_allowed():
            raise ProjectError(
                "Showing the projects in your slicers is switched off, so this one can't be opened "
                "from here. Turn it on in Files, Projects.")
        item = _find(value)
        if not item:
            raise ProjectError(
                "That project is no longer in your slicer's recent list. Open it in the slicer "
                "once more, or add the file to Files by hand.")
        if item["bytes"] > file_library.MAX_BYTES:
            raise ProjectError("Projects over 64 MB can't be brought in yet.")
        source_path = Path(item["_path"])
        linked = next((n for n, link in links.items() if link.get("id") == value), None)
        now = (item["modified"], item["bytes"])
        if linked and file_library.exists(linked) and not again:
            link = links[linked]
            same = (link.get("modified"), link.get("bytes")) == now
            ready = (link.get("u1_copy")
                     if link.get("u1_copy") and file_library.exists(link["u1_copy"]) else linked)
            if same:
                return _already(ready, linked, link)
        name = linked or file_library.clean_name(item["name"])
        if not linked and file_library.exists(name):
            if file_library.read_bytes(name) == source_path.read_bytes():
                # the same file was added by hand: link it, copy nothing
                pass
            else:
                name = _free_name(name)
        data = source_path.read_bytes()
        if linked:
            _keep_earlier(linked, earlier, data)
        file_library.save(name, data, origin="slicer", note=f"Brought in from {item['app']}")
        link = {"id": value, "app": item["app"], "name": item["name"], "modified": item["modified"],
                "bytes": item["bytes"], "u1_copy": None}
    elif kind == "file":
        name = file_library.clean_name(value)
        if not file_library.exists(name):
            raise ProjectError(f"No file called {name} in Files")
        data = file_library.read_bytes(name)
        link = links.get(name)
    else:
        raise ProjectError("Choose a project from the list")

    result = {
        "name": name, "original": None, "converted": False, "source": None, "source_label": "",
        "words": [], "report": None, "earlier": earlier, "unchanged": False, "problem": None,
        "heads": 0, "over_heads": False
    }
    if file_library.kind_of(name) == "3mf":
        try:
            info = converter_3mf.inspect(data)
        except converter_3mf.ConversionError as exc:
            result["problem"] = exc.as_dict()
            info = None
        if info:
            result.update(source=info["source"], source_label=info["source_label"])
            if info["ready"]:
                made_in = info["application"] or "Snapmaker Orca"
                result["words"] = [
                    f"Already set up for a Snapmaker printer ({made_in}). It opens as it is."
                ]
            elif not info["has_settings"] or info["source"] == "unknown":
                result["words"] = [
                    "This file holds a model and no slicer project, so it opens as a model. Pick "
                    "the printer's heads and the settings in the Slicer."
                ]
            elif not convert:
                result["words"] = [
                    "Converting projects is switched off in Settings, so this one opens as it came."
                ]
            else:
                try:
                    converted, report = converter_3mf.convert(data, plan, loaded)
                except converter_3mf.ConversionError as exc:
                    result["problem"] = exc.as_dict()
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    # Anything else the converter trips on still leaves the project in Files, as it came.
                    result["problem"] = {
                        "error": f"This project could not be set up for the U1 ({exc}). It came in "
                        "as it is.",
                        "code": "CV-900",
                        "stage": "Converting",
                        "action": "",
                    }
                else:
                    u1 = converter_3mf.converted_name(name)
                    _keep_earlier(u1, earlier, converted)
                    file_library.save(u1, converted, origin="converted",
                                      note=f"Converted from {name} ({report['source_label']})")
                    result.update(name=u1, original=name, converted=True, report=report,
                                  words=says(report, info, name))
                    if link is not None:
                        link["u1_copy"] = u1
            colours = (read_details(data) if info else {})
            result["heads"], result["over_heads"] = colours.get("heads", 0), colours.get(
                "over_heads", False)
    if link is not None:
        if not result["converted"]:
            link["u1_copy"] = None
        links[result["original"] or name] = link
        _save_links(links)
    file_library.touch(result["name"], "last_opened")
    result["file"] = file_library.describe(result["name"])
    return result


def _already(ready, raw, link):
    """The project is in Files and its slicer file has not changed since."""
    entry = file_library.describe(ready)
    file_library.touch(ready, "last_opened")
    return {
        "name": ready, "file": entry, "original": raw if ready != raw else None, "converted": ready
        != raw, "source": None, "source_label": link.get("app") or "", "words": [], "report": None,
        "earlier": [], "unchanged": True, "problem": None, "heads": 0, "over_heads": False
    }


# ---------------------------------------------------------------------------
# Carry on in the slicer it came from
# ---------------------------------------------------------------------------

def _path_for(key):
    kind, _, value = str(key or "").partition(":")
    if kind == "slicer":
        item = _find(value)
        if item:
            return Path(item["_path"])
        raise ProjectError(
            "That project is no longer in your slicer's recent list, or showing your slicers' "
            "projects is switched off.")
    if kind == "file":
        name = file_library.clean_name(value)
        if file_library.exists(name):
            return Path(file_library.FILES_DIR) / name
    raise ProjectError("Choose a project from the list")


def slicer_app():
    """
    (program, name) of the Snapmaker Orca on this computer a project can open in by name, or OrcaSlicer when that is the
    only one, or (None, None). It is the program the Slicer already slices with (a chosen path, the engine Deja Vu1
    installed, the usual install folders) or one found in the folders the engine search looks through; nothing is run.
    """
    import slicer_bridge
    paths = [slicer_bridge.slicer_path()[0], slicer_bridge.found_elsewhere()]
    usable = [p for p in paths if p and os.path.isfile(p) and os.access(p, os.X_OK)]
    pick = next((p for p in usable if "snapmaker" in p.lower()), usable[0] if usable else None)
    if not pick:
        return None, None
    return pick, "Snapmaker Orca" if "snapmaker" in pick.lower() else "OrcaSlicer"


def _open_in(program, path):
    """Start the slicer with the project. On a Mac the app is opened by its bundle (open -a), as Finder does."""
    lower = program.lower()
    if sys.platform == "darwin" and ".app/" in lower:
        bundle = program[:lower.index(".app/") + 4]
        subprocess.Popen(["open", "-a", bundle, str(path)])
        return
    kwargs = {
        "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL
    }
    if not sys.platform.startswith("win"):
        kwargs["start_new_session"] = True          # the slicer keeps running when Deja Vu1 stops
    else:
        kwargs["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0x8)
                                   | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    subprocess.Popen(
        [program, str(path)],
        **kwargs)  # nosec B603: the slicer program found above, a path from the slicer's own list


def reveal(key, how):
    """
    Open the file with the program this computer uses for .3mf files ("open"), in Snapmaker Orca by name ("orca"),
    or show it in its folder ("show"). The path comes from the slicer's own recent list or the library, never from
    the browser, and only a .3mf is opened. This starts a program on this computer: the server only calls it for a
    request from this computer.
    """
    if how not in ("open", "show", "orca"):
        raise ProjectError("Choose open, orca or show")
    path = _path_for(key)
    if how in ("open", "orca") and path.suffix.lower() != SAFE_OPEN_SUFFIX:
        raise ProjectError("Only .3mf projects open in a slicer from here.")
    if how == "orca":
        program, name = slicer_app()
        if not program:
            raise ProjectError(
                "Snapmaker Orca was not found on this computer. Install it, or choose its program "
                "in the Slicer's Engine settings, then try again.")
        try:
            _open_in(program, path)
        except OSError as exc:
            raise ProjectError(f"{name} did not start: {exc.strerror or exc}")
        return {"ok": True, "how": how, "app": name, "words": f"Opening it in {name}."}
    try:
        if sys.platform.startswith("win"):
            if how == "open":
                # a path from the slicer's own list, suffix checked above
                os.startfile(str(path))
            else:
                subprocess.Popen(["explorer", "/select," + str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)] if how == "show" else ["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path.parent if how == "show" else path)],
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    except (OSError, AttributeError):
        raise ProjectError(
            "This computer has no program set up to do that. Open the file from your slicer's "
            "recent list, or find it in its folder.")
    return {"ok": True, "how": how,
            "words": ("Opening it with the program this computer uses for .3mf files."
                      if how == "open" else "Showing it in its folder.")}

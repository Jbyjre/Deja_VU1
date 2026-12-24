"""
Parts: the models the assistant makes, kept as versions you can go back to.

A part is a name and a list of versions. Every model the assistant saves (a shape, a joined build, a changed
copy, drilled holes) is the next version of a part, together with what was measured on it: its size, its volume,
what it weighs if solid, and whether it is a closed shell a slicer can print. A change to a library model that
is not yet a part starts one, with the model itself as version 1, so "take this STL and make it bigger" has
its starting point to go back to.

Versions are library files. Nothing here deletes or replaces one: the library keeps them, and "forget" only
removes the record. A version whose file has since been edited in Files or deleted says so instead of
showing figures that no longer fit.
"""

import os
import re
import threading
import time
import uuid

import file_library
import mesh_tools
import part_check
import storage

_PATH = os.path.join(storage.DATA_DIR, "parts.json")
MAX_PARTS = 60
MAX_VERSIONS = 100
MAX_CHECK_BYTES = 30 * 1024 * 1024
_lock = threading.RLock()

_KEEP = ("triangles", "size_mm", "volume_cm3", "area_cm2", "weight_g", "material", "watertight",
         "open_edges", "non_manifold_edges", "wrong_way_edges", "inside_out", "pieces",
         "degenerate_triangles", "verdict", "checked", "why")


def _load():
    data = storage.load_json(_PATH, {"parts": []})
    if not isinstance(data, dict) or not isinstance(data.get("parts"), list):
        return {"parts": []}
    return data


def _save(data):
    storage.save_json(_PATH, data)


def _compact(facts):
    return {k: facts[k] for k in _KEEP if k in facts}


def _words(text, limit):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def facts_of_file(name):
    """What part_check finds on a library model, as a compact record. A file that cannot be read says why instead of failing."""
    name = file_library.clean_name(name)
    if file_library.kind_of(name) not in ("stl", "3mf", "obj"):
        raise ValueError(f"{name} isn't a 3D model (STL, 3MF or OBJ)")
    data = file_library.read_bytes(name)
    if len(data) > MAX_CHECK_BYTES:
        return {
            "checked": False, "why": "The file is over 30 MB, which is more than this check reads"
        }
    try:
        triangles, _ = mesh_tools.parse_model(data, name)
    except ValueError as error:
        return {"checked": False, "why": str(error)}
    return _compact(part_check.check(triangles))


def _find_file(data, file):
    for part in data["parts"]:
        for version in part["versions"]:
            if version["file"] == file:
                return part, version
    return None, None


def _by_name(data, word):
    """The part someone means by a name. "Phone stand", "phone-stand" and "phone_stand" are one name: a part is called after its
    file, where a space becomes a hyphen, and people and assistants write the space."""
    def plain(text):
        return re.sub(r"[\s_-]+", " ", str(text or "")).strip().lower()

    word = plain(word)
    if not word:
        return None
    for part in data["parts"]:
        if plain(part["id"]) == word or plain(part["name"]) == word:
            return part
    return None


def _stem(file):
    return os.path.splitext(file)[0]


def _new_part(data, name):
    part = {
        "id": "p" + uuid.uuid4().hex[:8], "name": _words(name, 60) or "Part",
        "created": int(time.time()), "updated": int(time.time()), "current": 0, "versions": []
    }
    data["parts"].append(part)
    if len(data["parts"]) > MAX_PARTS:
        data["parts"].sort(key=lambda p: p.get("updated", 0))
        del data["parts"][: len(data["parts"]) - MAX_PARTS]
    return part


def _add(part, file, how, parent, origin, facts):
    n = max([v["n"] for v in part["versions"]] or [0]) + 1
    version = {
        "n": n, "file": file, "how": _words(how, 160), "parent": parent, "at": int(time.time()),
        "origin": origin, "check": _compact(facts), "stamp": file_library.stamp(file)
    }
    part["versions"].append(version)
    if len(part["versions"]) > MAX_VERSIONS:
        keep = {part.get("current"), parent}
        drop = [v for v in part["versions"][:-1]
                if v["n"] not in keep][:len(part["versions"]) - MAX_VERSIONS]
        part["versions"] = [v for v in part["versions"] if v not in drop]
    part["current"] = n
    part["updated"] = int(time.time())
    return version


def _brief(part, version):
    return {
        "part": part["id"], "part_name": part["name"], "version": version["n"],
        "versions": len(part["versions"])
    }


def record(file, how, parent=None, part=None, name=None, facts=None, origin="assistant"):
    """
    Keep a saved model as the next version of a part and return where it went (part id, name, version number).

    The part is the one named by `part`; else the one the `parent` file belongs to (a library model that is not a part
    yet becomes version 1 of a new one); else the part already called `name`; else a new part. `facts` are the measurements
    when the caller has the triangles in hand; otherwise the file is read.
    """
    file = file_library.clean_name(file)
    if facts is None:
        facts = facts_of_file(file)
    parent = file_library.clean_name(parent) if parent else None
    with _lock:
        data = _load()
        found = None
        parent_n = None
        if part:
            found = _by_name(data, part)
            if not found:
                raise ValueError(f"There is no part called {part}. See the parts tool for the list")
        if parent:
            owner, owner_version = _find_file(data, parent)
            if owner and (found is None or owner is found):
                found, parent_n = owner, owner_version["n"]
        if found is None and name:
            found = _by_name(data, name)
        if found is None:
            found = _new_part(data, name or _stem(parent or file))
        if parent and parent_n is None:
            if file_library.exists(parent):
                try:
                    parent_facts = facts_of_file(parent)
                except ValueError as error:
                    parent_facts = {"checked": False, "why": str(error)}
                parent_n = _add(found, parent, "The model as it was", None, "library",
                                parent_facts)["n"]
        version = _add(found, file, how, parent_n, origin, facts)
        _save(data)
        return _brief(found, version)


def start(file, name=None):
    """Make a library model the first version of a part (or find the part it already belongs to)."""
    file = file_library.clean_name(file)
    if not file_library.exists(file):
        raise ValueError(f"There is no file called {file} in the library")
    with _lock:
        data = _load()
        owner, version = _find_file(data, file)
        if owner:
            owner["current"] = version["n"]
            owner["updated"] = int(time.time())
            _save(data)
            return _public(owner)
        facts = facts_of_file(file)
        part = _new_part(data, name or _stem(file))
        _add(part, file, "The model as it was", None, "library", facts)
        _save(data)
        return _public(part)


def _state(version):
    now = file_library.stamp(version["file"])
    if now is None:
        return "missing"
    then = version.get("stamp") or {}
    if then and (then.get("size") != now["size"] or then.get("mtime") != now["mtime"]):
        return "changed"
    return "ok"


def _public(part):
    out = {k: part[k] for k in ("id", "name", "created", "updated", "current")}
    out["versions"] = [{**{k: x for k, x in v.items() if k != "stamp"}, "state": _state(v)
                        } for v in part["versions"]]
    return out


def listing():
    with _lock:
        data = _load()
    parts = [
        _public(p) for p in sorted(data["parts"], key=lambda p: p.get("updated", 0), reverse=True)
    ]
    return {
        "parts": parts, "materials": part_check.density_table(),
        "default_material": part_check.DEFAULT_MATERIAL
    }


def require(part_id):
    """The part called (or numbered) `part_id`, or a ValueError that says so."""
    with _lock:
        part = _by_name(_load(), part_id)
    if not part:
        raise ValueError(f"There is no part called {part_id}. See the parts tool for the list")
    return _public(part)


def _get(data, part_id):
    part = _by_name(data, part_id)
    if not part:
        raise ValueError("There is no such part")
    return part


def _version(part, n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise ValueError("Say which version, by its number")
    for version in part["versions"]:
        if version["n"] == n:
            return version
    raise ValueError(f"{part['name']} has no version {n}")


def use(part_id, n):
    """Make a version the one the next change builds on. Nothing is copied or lost: the later versions stay."""
    with _lock:
        data = _load()
        part = _get(data, part_id)
        version = _version(part, n)
        part["current"] = version["n"]
        part["updated"] = int(time.time())
        _save(data)
        return _public(part)


def recheck(part_id, n):
    """Measure a version's file again (it was edited in Files) and keep the new figures."""
    with _lock:
        data = _load()
        part = _get(data, part_id)
        version = _version(part, n)
        if not file_library.exists(version["file"]):
            raise ValueError(f"{version['file']} is no longer in the library")
        version["check"] = _compact(facts_of_file(version["file"]))
        version["stamp"] = file_library.stamp(version["file"])
        _save(data)
        return _public(part)


def rename(part_id, name):
    name = _words(name, 60)
    if not name:
        raise ValueError("A part needs a name")
    with _lock:
        data = _load()
        part = _get(data, part_id)
        other = _by_name(data, name)
        if other and other is not part:
            raise ValueError(f"There is already a part called {other['name']}")
        part["name"] = name
        _save(data)
        return _public(part)


def forget(part_id):
    """Remove the record of a part. Its files stay in the library: delete them in Files if they are not wanted."""
    with _lock:
        data = _load()
        part = _get(data, part_id)
        data["parts"].remove(part)
        _save(data)
        return {
            "forgot": part["name"],
            "files_kept": [v["file"] for v in part["versions"] if file_library.exists(v["file"])]
        }


def find(file):
    """(part id, version number) a library file belongs to, or None."""
    try:
        file = file_library.clean_name(file)
    except ValueError:
        return None
    with _lock:
        part, version = _find_file(_load(), file)
    return (part["id"], version["n"]) if part else None


def for_assistant(limit_parts=12, limit_versions=8):
    """A short list the assistant reads: each part, its current version and its newest versions with their figures."""
    rows = []
    for part in listing()["parts"][:limit_parts]:
        versions = []
        for v in part["versions"][-limit_versions:]:
            c = v.get("check") or {}
            versions.append({
                "version": v["n"], "file": v["file"], "how": v["how"],
                "from_version": v.get("parent"), "state": v["state"], "size_mm": c.get("size_mm"),
                "volume_cm3": c.get("volume_cm3"), "weight_g_if_solid_pla": c.get("weight_g")
                if c.get("material") == "PLA" else None, "closed": c.get("watertight"),
                "pieces": c.get("pieces"), "verdict": c.get("verdict")
            })
        rows.append({"part": part["id"], "name": part["name"], "current_version": part["current"],
                     "versions_in_total": len(part["versions"]), "versions": versions})
    return {"parts": rows}


def reset():
    """Forget every part. Useful for tests (the library files are not touched)."""
    with _lock:
        _save({"parts": []})

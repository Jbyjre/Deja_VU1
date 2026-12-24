"""
colour_split.py
===============

More colours than heads: two ways to print every colour of a project that uses more than the U1's four heads,
next to colour_map's third way (colours that look alike share a head).

* **Jobs.** When the colours sit on separate objects, the objects are grouped into the fewest prints that each use at most
  four colours. Each job is a copy of the project with the other objects switched off (the build item's printable="0", which
  the Orca family of slicers reads as an object that stays on the plate and is not printed; plate_project reads it the same
  way) and that job's colours on heads 1 to 4 (colour_map.apply).
* **Hand swaps.** When colours follow each other in height (one ends before another begins), the later colour reuses a head
  and the print pauses between them so the spool on that head can be swapped by hand. The heights come from the model: the
  triangles that carry each colour (an object's and a part's own filament, painted triangles, modifiers, height-range
  modifiers), with a margin above and below for the solid layers a painted face colours and one layer more. A colour the
  model gives no height to (support, the prime tower, a per-feature filament) counts as used at every height. The plan is
  written into the copy (Metadata/dejavu_hand_swaps.json); after a slice in Deja Vu1, add_pauses puts a PAUSE into the
  G-code before the first layer the slicing engine cuts above the colour that ends (it cuts each layer at its middle).

The pause command is PAUSE: the command a pause from Moonraker runs, which a real U1 obeyed from Deja Vu1 on 22 November 2026.
A U1 owner reported on Snapmaker's forum (thread "Can the U1 do more than 4 colors? Yes") printing six colours with one
pause and two spools swapped by hand. Pure: no printer, no files of its own.
"""

import io
import json
import re
import zipfile
from array import array
from xml.parsers import expat

import colour_map
import colour_runs
import converter_3mf
import mesh_tools
import safe_zip

HEADS = colour_map.HEADS
PLAN_PART = "Metadata/dejavu_hand_swaps.json"
MAIN_MODEL = "3D/3dmodel.model"
# above this many objects, jobs are grouped greedily instead of by a full search
MAX_EXACT_OBJECTS = 14
MAX_OBJECTS = 400
PAUSE_COMMAND = "PAUSE"
SWAP_MARK = "; " + colour_runs.SWAP_NOTE
EPS = 1e-6
_PART_LIMIT = 256 * 1024 * 1024
_LAYER_RE = re.compile(r"\s*;\s*(?:LAYER_CHANGE\b|LAYER\s*:\s*\d+|layer num/total_layer_count\s*:)",
                       re.I)
_Z_RE = re.compile(r"\s*;\s*(?:Z|Z_HEIGHT)\s*:\s*([-+0-9.eE]+)", re.I)
_HEIGHT_RE = re.compile(r"\s*;\s*HEIGHT\s*:\s*([-+0-9.eE]+)", re.I)
_SKIPPED_PARTS = {"negative_volume", "support_blocker", "support_enforcer"}
_CORE = mesh_tools.CORE_NS + "}"
_PROD_PATH = mesh_tools.PROD_NS + "}path"


class SplitError(ValueError):
    """The project can't be split; the message says why in plain words."""


# ---------------------------------------------------------------------------
# Reading where each colour is
# ---------------------------------------------------------------------------

def _number(value, default=None):
    if isinstance(value, list):
        value = value[0] if value else None
    try:
        out = float(str(value).strip().rstrip("%"))
    except (TypeError, ValueError):
        return default
    return out if out == out and abs(out) < 1e6 else default


def margins(config):
    """
    How far (mm) a colour can reach past its own triangles: a painted top face colours the solid layers under it and a
    bottom face the ones over it (the shell settings), and the interlocking depth both ways, plus one layer either way.
    """
    lh = _number((config or {}).get("layer_height"), 0.2) or 0.2
    top = max((_number(config.get("top_shell_layers"), 5) or 0) * lh,
              _number(config.get("top_shell_thickness"), 1.0) or 0)
    bottom = max((_number(config.get("bottom_shell_layers"), 3) or 0) * lh,
                 _number(config.get("bottom_shell_thickness"), 0) or 0)
    lock = _number(config.get("mmu_segmented_region_interlocking_depth"), 0) or 0
    return {"below": round(top + lock + lh, 3), "above": round(bottom + lock + lh, 3), "layer": lh}


def _read_part(stream, name):
    """One model part: its objects (vertices, triangles, the paint states of painted triangles, components), build items, unit."""
    objects, build = {}, []
    state = {"obj": None, "in_build": False, "unit": "millimeter", "tris": 0}

    def start(tag, attrs):
        if not tag.startswith(_CORE):
            return
        tag = tag[len(_CORE):]
        obj = state["obj"]
        try:
            if tag == "vertex" and obj is not None:
                obj["verts"].extend((float(attrs["x"]), float(attrs["y"]), float(attrs["z"])))
            elif tag == "triangle" and obj is not None:
                state["tris"] += 1
                if state["tris"] > mesh_tools.MAX_TRIANGLES:
                    raise SplitError(
                        f"The model has more than {mesh_tools.MAX_TRIANGLES:,} triangles")
                obj["tris"].extend((int(attrs["v1"]), int(attrs["v2"]), int(attrs["v3"])))
                paint = attrs.get("paint_color")
                if paint:
                    obj["paint"][len(obj["tris"]) // 3 - 1] = colour_map.paint_states(paint)
            elif tag == "object":
                state["obj"] = {
                    "verts": array("d"), "tris": array("l"), "paint": {}, "components": []
                }
                objects[attrs.get("id")] = state["obj"]
            elif tag == "component" and obj is not None:
                obj["components"].append((attrs.get(_PROD_PATH), attrs.get("objectid"),
                                          attrs.get("transform")))
            elif tag == "build":
                state["in_build"] = True
            elif tag == "item" and state["in_build"]:
                build.append((attrs.get("objectid"), attrs.get("transform"),
                              attrs.get("printable", "1")))
            elif tag == "model":
                state["unit"] = attrs.get("unit", "millimeter")
        except (KeyError, ValueError, OverflowError) as exc:
            if isinstance(exc, SplitError):
                raise
            raise SplitError(
                f"A 3MF {tag} in {name} is missing a value or has one that isn't a number")

    def end(tag):
        if tag == _CORE + "object":
            state["obj"] = None
        elif tag == _CORE + "build":
            state["in_build"] = False

    parser = expat.ParserCreate(namespace_separator="}")
    parser.StartElementHandler, parser.EndElementHandler = start, end
    try:
        parser.ParseFile(stream)
    except expat.ExpatError as exc:
        raise SplitError(f"The 3MF's {name} isn't valid XML ({exc})")
    return objects, build, state["unit"]


def _settings(xml):
    """model_settings.config -> {object id: {"name", "extruder", "keys": {key: n}, "parts": {part id: (extruder, subtype)}}}."""
    out = {}
    for m in re.finditer(rb'<object\s+id="([^"]+)"[^>]*>(.*?)</object>', xml or b"", re.S):
        body = m.group(2)
        parts = {}
        for pm in re.finditer(rb'<part\s+([^>]*?)(?:/>|>(.*?)</part>)', body, re.S):
            attrs = dict(colour_map._ATTR_RE.findall(pm.group(1)))
            meta = _meta(pm.group(2) or b"")
            parts[attrs.get(b"id", b"").decode("ascii", "replace")] = (
                colour_map._int(meta.get("extruder")) or 0,
                attrs.get(b"subtype", b"normal_part").decode("ascii", "replace"),
            )
        own = _meta(re.sub(rb'<part\b.*?(?:</part>|/>)', b"", body, flags=re.S))
        keys = {}
        for key in colour_map.FEATURE_KEYS + colour_map.LEGACY_KEYS:
            n = colour_map._int(own.get(key))
            if key != "extruder" and n and n > 0 and not (key in colour_map.LEGACY_KEYS and n == 1):
                keys[key] = n
        out[m.group(1).decode("ascii", "replace")] = {
            "name": (own.get("name") or "")[:120],
            "extruder": colour_map._int(own.get("extruder")) or 0,
            "keys": keys,
            "parts": parts,
        }
    return out


def _meta(xml):
    found = {}
    for m in colour_map._TAG_RE.finditer(xml):
        attrs = dict(colour_map._ATTR_RE.findall(m.group(0)))
        key = attrs.get(b"key", b"").decode("ascii", "replace")
        if key and key not in found:
            found[key] = attrs.get(b"value", b"").decode("utf-8", "replace")
    return found


def _ranges(xml):
    """layer_config_ranges.xml -> {object id: [(min_z, max_z, filament)]} for the ranges that set a filament."""
    out = {}
    for m in re.finditer(rb'<object\s+id="([^"]+)"[^>]*>(.*?)</object>', xml or b"", re.S):
        rows = []
        for rm in re.finditer(rb'<range\s+([^>]*)>(.*?)</range>', m.group(2), re.S):
            attrs = dict(colour_map._ATTR_RE.findall(rm.group(1)))
            lo, hi = (
                _number(attrs.get(b"min_z", b"").decode()),
                _number(attrs.get(b"max_z", b"").decode()),
            )
            for om in colour_map._RANGE_RE.finditer(rm.group(2)):
                n = colour_map._int(om.group(3).decode())
                if lo is not None and hi is not None and om.group(2) == b"extruder" and n and n > 0:
                    rows.append((lo, hi, n))
        out[m.group(1).decode("ascii", "replace")] = rows
    return out


def read_layout(data):
    """
    Where each colour of a project is, by height above the plate.

    Returns {"filaments" (colour_map.read's), "objects": [{"id", "name", "z": [lo, hi], "colours": {n: [lo, hi]}}],
    "everywhere": [n...] (colours with no height of their own), "top", "margin", "plates"}. Heights in mm, the margin
    already added and kept inside the object.
    """
    info = colour_map.read(data)
    if info["format"] != "orca":
        raise SplitError(
            "Splitting colours works on Bambu Studio, OrcaSlicer and Snapmaker Orca projects. Open "
            "this PrusaSlicer project in Snapmaker Orca, save it, and try again")
    try:
        archive = safe_zip.open_archive(data, "3MF project")
    except safe_zip.DamagedArchive as exc:
        raise SplitError(f"This isn't a readable 3MF file: {exc}")
    with archive:
        names = {n.lower(): n for n in archive.namelist()}
        config = colour_map._load_json(archive)
        settings_xml = safe_zip.read(archive, colour_map.MODEL_SETTINGS, limit=64 * 1024 * 1024) \
            if colour_map.MODEL_SETTINGS in archive.namelist() else b""
        ranges_xml = safe_zip.read(archive, colour_map.LAYER_RANGES, limit=16 * 1024 * 1024) \
            if colour_map.LAYER_RANGES in archive.namelist() else b""
        plates = len(re.findall(rb"<plate\b", settings_xml))
        if plates > 1:
            raise SplitError(
                f"This project has {plates} plates. Save the plate you want as its own project in "
                "the Slicer first, then split its colours")
        if MAIN_MODEL.lower() not in names:
            raise SplitError("The 3MF has no 3D/3dmodel.model part")
        parts = {}

        def load(path):
            key = (path or "").lstrip("/").lower()
            if key not in parts:
                if key not in names:
                    raise SplitError(f"The 3MF refers to a missing part: {path}")
                with safe_zip.open_part(archive, names[key], limit=_PART_LIMIT,
                                        what="3MF project") as stream:
                    parts[key] = _read_part(stream, names[key])
            return parts[key]

        try:
            objects, build, unit = load(MAIN_MODEL)
        except safe_zip.DamagedArchive as exc:
            raise SplitError(str(exc))
        scale = mesh_tools.UNIT_MM.get(unit)
        if not scale:
            raise SplitError("The 3MF uses an unknown measurement unit")
        meta = _settings(settings_xml)
        height_ranges = _ranges(ranges_xml)
        items = build or [(oid, None, "1") for oid in objects]
        margin = margins(config)
        per_object = {}
        for object_id, transform, printable in items:
            if printable == "0":
                continue
            if len(per_object) >= MAX_OBJECTS and object_id not in per_object:
                raise SplitError(f"This project has more than {MAX_OBJECTS} objects")
            settings = meta.get(object_id) or {"name": "", "extruder": 0, "keys": {}, "parts": {}}
            found = _item_colours(load, object_id, mesh_tools._matrix(transform), settings, scale)
            if found is None:
                continue
            lo, hi, colours = found
            row = per_object.setdefault(
                object_id, {
                    "id": object_id, "name": settings["name"] or f"Object {object_id}",
                    "z": [lo, hi], "colours": {}, "instances": 0
                })
            row["instances"] += 1
            row["z"] = [min(row["z"][0], lo), max(row["z"][1], hi)]
            for n, (a, b) in colours.items():
                a, b = max(lo, a - margin["below"]), min(hi, b + margin["above"])
                old = row["colours"].get(n)
                row["colours"][n] = [min(old[0], a), max(old[1], b)] if old else [a, b]
            for n in settings["keys"].values():
                old = row["colours"].get(n)
                row["colours"][n] = [min(old[0], lo), max(old[1], hi)] if old else [lo, hi]
            for a, b, n in height_ranges.get(object_id, ()):
                a, b = max(lo, a - margin["below"]), min(hi, b + margin["above"])
                if a <= b:
                    old = row["colours"].get(n)
                    row["colours"][n] = [min(old[0], a), max(old[1], b)] if old else [a, b]
    objects_out = []
    for row in per_object.values():
        row["z"] = [round(v, 3) for v in row["z"]]
        row["colours"] = {
            n: [round(a, 3), round(b, 3)] for n, (a, b) in sorted(row["colours"].items())
        }
        objects_out.append(row)
    if not objects_out:
        raise SplitError("The project has no printable object")
    top = max(o["z"][1] for o in objects_out)
    used = [f["n"] for f in info["filaments"] if f.get("used")]
    placed = {n for o in objects_out for n in o["colours"]}
    everywhere = sorted({n for n in colour_map._config_numbers(config) if n > 0}
                        | (set(used) - placed))
    return {
        "filaments": info["filaments"], "objects": objects_out, "everywhere": everywhere,
        "top": round(top, 3), "margin": margin, "plates": max(plates, 1)
    }


def _item_colours(load, object_id, transform, settings, scale):
    """One build item -> (lowest z, highest z, {filament: [lo, hi]}) on the plate, or None when it has nothing printable."""
    lo_hi = [None, None]
    colours = {}
    obj_own = settings["extruder"] if settings["extruder"] > 0 else 1

    def visit(path, oid, matrix, part_id, depth):
        if depth > 8:
            raise SplitError("The 3MF's components nest too deeply")
        objects, _, unit = load(path)
        obj = objects.get(oid)
        if obj is None:
            raise SplitError(f"The 3MF's object {oid} is missing")
        verts, tris, paint = obj["verts"], obj["tris"], obj["paint"]
        part = settings["parts"].get(part_id) or (0, "normal_part")
        if tris and part[1] not in _SKIPPED_PARTS:
            own = part[0] if part[0] > 0 else obj_own
            modifier = part[1] == "modifier_part"
            m = matrix or [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
            if mesh_tools.UNIT_MM.get(unit) != scale:
                raise SplitError(
                    "This project mixes measurement units between parts. Re-save it in millimetres "
                    "in its source program")
            n_verts = len(verts) // 3
            zs = array(
                "d",
                ((verts[3 * i] * m[2] + verts[3 * i + 1] * m[5] + verts[3 * i + 2] * m[8] + m[11])
                 * scale for i in range(n_verts)))
            for t in range(len(tris) // 3):
                a, b, c = tris[3 * t], tris[3 * t + 1], tris[3 * t + 2]
                if not (0 <= a < n_verts and 0 <= b < n_verts and 0 <= c < n_verts):
                    raise SplitError("A 3MF triangle refers to a vertex that doesn't exist")
                za, zb, zc = zs[a], zs[b], zs[c]
                tlo, thi = min(za, zb, zc), max(za, zb, zc)
                if not modifier:
                    lo_hi[0] = tlo if lo_hi[0] is None or tlo < lo_hi[0] else lo_hi[0]
                    lo_hi[1] = thi if lo_hi[1] is None or thi > lo_hi[1] else lo_hi[1]
                states = paint.get(t)
                for s in (states or (0,)):
                    n = own if s == 0 else s
                    old = colours.get(n)
                    if old is None:
                        colours[n] = [tlo, thi]
                    else:
                        if tlo < old[0]:
                            old[0] = tlo
                        if thi > old[1]:
                            old[1] = thi
        for child_path, child, child_transform in obj["components"]:
            visit(child_path or path, child,
                  mesh_tools._compose(mesh_tools._matrix(child_transform), matrix),
                  part_id if depth else child, depth + 1)

    visit(MAIN_MODEL, object_id, transform, object_id, 0)
    if lo_hi[0] is None:
        return None
    # The slicing engine sets an object down on the plate; one sunk below it keeps its place and is cut at the plate.
    drop = lo_hi[0] if lo_hi[0] > 0 else 0.0
    lo, hi = max(0.0, lo_hi[0] - drop), lo_hi[1] - drop
    out = {}
    for n, (a, b) in colours.items():
        a, b = max(lo, a - drop), min(hi, b - drop)
        if a <= b:
            out[n] = (a, b)
    return lo, hi, out


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------

def _filament(layout, n):
    return next((f for f in layout["filaments"] if f["n"] == n),
                {"n": n, "name": f"filament {n}", "type": "", "colour": None})


def _label(f):
    return f"{f.get('name') or 'filament ' + str(f['n'])}" + (
        f" {f['type']}" if f.get("type") else ""
    )


def colour_heights(layout):
    """{filament: [lo, hi]} over the whole plate; a colour with no height of its own spans the plate."""
    out = {}
    for o in layout["objects"]:
        for n, (a, b) in o["colours"].items():
            old = out.get(n)
            out[n] = [min(old[0], a), max(old[1], b)] if old else [a, b]
    for n in layout["everywhere"]:
        out[n] = [0.0, layout["top"]]
    used = {f["n"] for f in layout["filaments"] if f.get("used")}
    return {n: v for n, v in sorted(out.items()) if n in used}


def _busiest(heights):
    """(count, lo, hi): the most colours in use at one height, and the stretch where that many are."""
    events = sorted([(a, 1) for a, b in heights.values()] + [(b, -1) for a, b in heights.values()],
                    key=lambda e: (e[0], -e[1]))
    best, now, where = 0, 0, (0.0, 0.0)
    for i, (z, step) in enumerate(events):
        now += step
        if now > best:
            best = now
            nxt = events[i + 1][0] if i + 1 < len(events) else z
            where = (z, nxt)
    return best, round(where[0], 1), round(where[1], 1)


def plan_swaps(layout, heads=HEADS):
    """
    One print with hand swaps: which colours share each head, one after the other in height, and where the print pauses.

    Returns {"possible": True, "plan": [head or None per filament], "heads": [{"head", "filaments"}], "leads": {head: n},
    "handled": [n...], "pauses": [{"z", "swaps": [{"head", "out", "in", "out_name", "in_name"}]}], "sentences"} or
    {"possible": False, "reason"}.
    """
    heights = colour_heights(layout)
    if len(heights) <= heads:
        return {
            "possible": False,
            "reason": f"The model uses {len(heights)} colours, so each has a head of its own."
        }
    chains = []
    for n, (lo, hi) in sorted(heights.items(), key=lambda kv: (kv[1][0], kv[1][1], kv[0])):
        material = colour_map._material(_filament(layout, n))
        free = [c for c in chains if c["hi"] <= lo + EPS and c["material"] == material]
        if len(chains) < heads:
            chains.append({"members": [n], "hi": hi, "material": material})
        elif free:
            # The head that came free first: the widest window for its pause, so swaps more often share one stop.
            best = min(free, key=lambda c: c["hi"])
            best["members"].append(n)
            best["hi"] = hi
        else:
            count, a, b = _busiest(heights)
            if count > heads:
                reason = (
                    f"From {a:g} to {b:g} mm the model uses {count} colours at the same height, "
                    f"more than the {heads} heads, so a pause can't help there.")
            else:
                reason = (
                    "The colours that follow each other in height are different materials, which "
                    "print at different temperatures, so they can't share a head.")
            return {"possible": False, "reason": reason}
    plan = [None] * len(layout["filaments"])
    leads, handled, swaps = {}, [], []
    for h, chain in enumerate(chains):
        leads[h] = chain["members"][0]
        for i, n in enumerate(chain["members"]):
            plan[n - 1] = h
            if i:
                handled.append(n)
                prev = chain["members"][i - 1]
                swaps.append({
                    "head": h, "out": prev, "in": n, "a": heights[prev][1], "b": heights[n][0]
                })
    pauses = []
    for s in sorted(swaps, key=lambda s: (s["b"], s["a"])):
        group = pauses[-1] if pauses else None
        if group and s["a"] <= group["b"] + EPS:
            group["swaps"].append(s)
            group["z"] = max(group["z"], s["a"])
            group["b"] = min(group["b"], s["b"])
        else:
            pauses.append({"z": s["a"], "b": s["b"], "swaps": [s]})
    out_pauses = []
    for p in pauses:
        rows = []
        for s in sorted(p["swaps"], key=lambda s: s["head"]):
            rows.append({
                "head": s["head"], "out": s["out"], "in": s["in"],
                "out_name": _label(_filament(layout, s["out"])),
                "in_name": _label(_filament(layout, s["in"]))
            })
        out_pauses.append({"z": round(p["z"], 2), "swaps": rows})
    return {
        "possible": True, "plan": plan, "leads": leads, "handled": sorted(handled), "heads": [{
            "head": h, "filaments": c["members"],
            "first_name": _label(_filament(layout, c["members"][0]))
        } for h, c in enumerate(chains)], "pauses": out_pauses,
        "sentences": swap_sentences(out_pauses)
    }


def swap_sentences(pauses):
    """One whole sentence per swap, so a translation never joins pieces."""
    out = []
    for i, p in enumerate(pauses, 1):
        for s in p["swaps"]:
            out.append(
                f"Pause {i} at {p['z']:g} mm: take {s['out_name']} out of head {s['head'] + 1} and "
                f"load {s['in_name']}.")
    return out


def _min_jobs(sets, heads):
    """Group colour sets into the fewest bins of at most `heads` colours: [[index...]...]."""
    order = sorted(range(len(sets)), key=lambda i: (-len(sets[i]), i))
    if len(sets) > MAX_EXACT_OBJECTS:
        bins = []
        for i in order:
            fits = [b for b in bins if len(b["c"] | sets[i]) <= heads]
            if fits:
                best = min(fits, key=lambda b: (len(b["c"] | sets[i]) - len(b["c"]), len(b["m"])))
                best["m"].append(i)
                best["c"] |= sets[i]
            else:
                bins.append({"m": [i], "c": set(sets[i])})
        return [b["m"] for b in bins]
    best = [None]

    def search(k, bins):
        if best[0] is not None and len(bins) >= len(best[0]):
            return
        if k == len(order):
            best[0] = [list(b["m"]) for b in bins]
            return
        i = order[k]
        tried = set()
        for b in bins:
            union = frozenset(b["c"] | sets[i])
            if len(union) <= heads and (frozenset(b["c"]), union) not in tried:
                tried.add((frozenset(b["c"]), union))
                b["m"].append(i)
                old = b["c"]
                b["c"] = set(union)
                search(k + 1, bins)
                b["c"] = old
                b["m"].pop()
        bins.append({"m": [i], "c": set(sets[i])})
        search(k + 1, bins)
        bins.pop()

    search(0, [])
    return best[0]


def plan_jobs(layout, heads=HEADS):
    """
    The fewest jobs of at most `heads` colours, grouping whole objects: {"possible": True, "jobs": [{"objects": [ids],
    "names": [...], "colours": [n...]}], "sentences"} or {"possible": False, "reason"}.
    """
    objects = layout["objects"]
    everywhere = set(layout["everywhere"])
    sets = [set(o["colours"]) | everywhere for o in objects]
    too_many = [o["name"] for o, s in zip(objects, sets) if len(s) > heads]
    if too_many:
        return {
            "possible": False, "reason": (
                f"{too_many[0]} uses more than {heads} colours by itself, so splitting the plate "
                "into jobs can't give it every colour." if len(too_many) == 1 else
                f"{len(too_many)} objects use more than {heads} colours each, so splitting the "
                "plate into jobs can't give them every colour.")
        }
    if len(objects) < 2:
        return {
            "possible": False,
            "reason": "The plate holds one object, so there is nothing to split into jobs."
        }
    groups = _min_jobs(sets, heads)
    jobs = []
    for g in sorted(groups, key=lambda g: min(g)):
        members = sorted(g)
        colours = sorted(set().union(*(sets[i] for i in members)))
        jobs.append({
            "objects": [objects[i]["id"] for i in members],
            "names": [objects[i]["name"] for i in members], "colours": colours
        })
    sentences = []
    for i, job in enumerate(jobs, 1):
        shown, rest = job["names"][:6], len(job["names"]) - 6
        if rest > 0:
            names = ", ".join(shown) + f" and {rest} more"
        else:
            names = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
        k = len(job["colours"])
        sentences.append(f"Job {i} prints {names} in one colour." if k ==
                         1 else f"Job {i} prints {names} in {k} colours.")
    return {"possible": True, "jobs": jobs, "sentences": sentences}


def options(data, heads=HEADS):
    """Everything the Files panel shows for a project with more colours than heads (GET /api/colours/split)."""
    layout = read_layout(data)
    used = [f for f in layout["filaments"] if f.get("used")]
    over = colour_map.over_heads(layout["filaments"], heads)
    if not over:
        return {"over": None, "jobs": None, "swaps": None, "objects": len(layout["objects"])}
    swaps = plan_swaps(layout, heads)
    if swaps.get("possible"):
        swaps = {k: swaps[k] for k in ("possible", "heads", "pauses", "sentences")}
    return {
        "over": over, "used": len(used), "objects": len(layout["objects"]), "top": layout["top"],
        "jobs": plan_jobs(layout, heads), "swaps": swaps
    }


# ---------------------------------------------------------------------------
# Writing the copies
# ---------------------------------------------------------------------------

def _replace_parts(data, replaced, extra=None):
    archive = safe_zip.open_archive(data, "3MF project")
    out = io.BytesIO()
    with archive, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in archive.infolist():
            if item.filename in replaced:
                target.writestr(item, replaced[item.filename])
            elif item.filename == PLAN_PART:
                continue
            else:
                target.writestr(
                    item,
                    safe_zip.read(archive, item.filename, limit=_PART_LIMIT)
                    if not item.is_dir() else b"")
        for name, body in (extra or {}).items():
            target.writestr(name, body)
    return out.getvalue()


def _switch_off(model, keep):
    """The main model with every build item outside `keep` (object ids) marked printable="0"."""
    def one(m):
        tag = m.group(0)
        oid = re.search(rb'\sobjectid="([^"]+)"', tag)
        if not oid or oid.group(1).decode("ascii", "replace") in keep:
            return tag
        if re.search(rb'\sprintable="[^"]*"', tag):
            return re.sub(rb'\sprintable="[^"]*"', b' printable="0"', tag)
        return re.sub(rb'\s*(/?>)$', rb' printable="0"\1', tag)
    return re.sub(rb'<item\b[^>]*>', one, model)


def _main_name(data):
    with safe_zip.open_archive(data, "3MF project") as archive:
        for name in archive.namelist():
            if name.lower() == MAIN_MODEL.lower():
                return name, safe_zip.read(archive, name, limit=_PART_LIMIT)
    raise SplitError("The 3MF has no 3D/3dmodel.model part")


def _for_u1(data, report):
    """
    The copy set up for the U1 as Convert does it (the printer, print and filament settings of Snapmaker's U1 profiles), so
    it slices for the U1 straight away. A project already set up for a Snapmaker printer stays as it is; one the converter
    can't take stays too, and the report says why.
    """
    try:
        new, converted = converter_3mf.convert(data)
    except converter_3mf.ConversionError as exc:
        if exc.code != converter_3mf.ERRORS["snapmaker"][0]:
            report["warnings"].append(f"The copy keeps its original printer settings: {exc}")
        report["converted"] = False
        return data
    report["converted"] = True
    report["printer_profile"] = converted.get("printer_profile")
    return new


def make_jobs(data, heads=HEADS):
    """[(bytes, report)] one copy per job, each with its own objects printing and its colours on heads 1 to `heads`."""
    layout = read_layout(data)
    jobs = plan_jobs(layout, heads)
    if not jobs.get("possible"):
        raise SplitError(jobs["reason"])
    name, model = _main_name(data)
    used = [f for f in layout["filaments"] if f.get("used")]
    out = []
    for i, job in enumerate(jobs["jobs"], 1):
        mine = job["colours"]
        plan = [None] * len(layout["filaments"])
        for h, n in enumerate(mine):
            plan[n - 1] = h
        handled = []
        for f in used:
            if f["n"] in mine:
                continue
            # A colour only the switched-off objects use still needs a head in the file; it prints nothing.
            near = min(mine,
                       key=lambda n:
                       (colour_map._material(_filament(layout, n)) != colour_map._material(f),
                        colour_map.distance(f.get("colour"),
                                            _filament(layout, n).get("colour"))))
            plan[f["n"] - 1] = mine.index(near)
            handled.append(f["n"])
        copy = _replace_parts(data, {name: _switch_off(model, set(job["objects"]))})
        new, report = colour_map.apply(
            copy, plan, leads={h: n for h, n in enumerate(mine)}, handled=set(handled)
        )
        new = _for_u1(new, report)
        report["job"] = {
            "number": i, "of": len(jobs["jobs"]), "objects": job["names"], "colours": mine
        }
        report["sentence"] = jobs["sentences"][i - 1]
        out.append((new, report))
    return out


def make_swaps(data, heads=HEADS):
    """(bytes, report): one copy whose heads take their first colour, with the hand-swap plan written inside."""
    layout = read_layout(data)
    plan = plan_swaps(layout, heads)
    if not plan.get("possible"):
        raise SplitError(plan["reason"])
    new, report = colour_map.apply(
        data, plan["plan"], leads=plan["leads"], handled=set(plan["handled"])
    )
    new = _for_u1(new, report)
    stored = {
        "version": 1, "made_by": "Deja Vu1", "command": PAUSE_COMMAND,
        "pauses": [{
            "z": p["z"], "swaps": [{k: s[k]
                                    for k in ("head", "out", "in", "out_name", "in_name")}
                                   for s in p["swaps"]]
        }
                   for p in plan["pauses"]]
    }
    new = _replace_parts(new, {}, {PLAN_PART: json.dumps(stored, indent=1).encode()})
    report["swaps"] = {"pauses": plan["pauses"], "sentences": plan["sentences"],
                       "start": [{"head": h, "filament": n, "name": _label(_filament(layout, n))}
                                 for h, n in sorted(plan["leads"].items())]}
    return new, report


def split_name(filename, what):
    stem = re.sub(r"(?i)\.3mf$", "", filename)
    return f"{stem} ({what}).3mf"


# ---------------------------------------------------------------------------
# After slicing: the pauses go into the G-code
# ---------------------------------------------------------------------------

def stored_plan(data):
    """The hand-swap plan a copy carries, or None. A plan that can't be read raises SplitError (it must not be ignored)."""
    try:
        archive = safe_zip.open_archive(data, "3MF project")
    except safe_zip.DamagedArchive:
        return None
    with archive:
        if PLAN_PART not in archive.namelist():
            return None
        try:
            plan = json.loads(safe_zip.read(archive, PLAN_PART, limit=1024 * 1024))
        except (ValueError, UnicodeDecodeError, safe_zip.DamagedArchive):
            raise SplitError(
                "The hand-swap plan inside this project can't be read. Make the copy again in Files"
            )
    pauses = plan.get("pauses") if isinstance(plan, dict) else None
    if not isinstance(pauses, list) or not pauses or len(pauses) > 64:
        raise SplitError(
            "The hand-swap plan inside this project can't be read. Make the copy again in Files")
    clean = []
    for p in pauses:
        z = _number(p.get("z") if isinstance(p, dict) else None)
        swaps = p.get("swaps") if isinstance(p, dict) else None
        if z is None or z <= 0 or not isinstance(swaps, list) or not swaps:
            raise SplitError(
                "The hand-swap plan inside this project can't be read. Make the copy again in Files"
            )
        rows = []
        for s in swaps[:HEADS]:
            head = colour_map._int(s.get("head")) if isinstance(s, dict) else None
            if head is None or not 0 <= head < HEADS:
                raise SplitError(
                    "The hand-swap plan inside this project can't be read. Make the copy again in "
                    "Files"
                )
            rows.append({
                "head": head, "out_name": _plain(s.get("out_name")),
                "in_name": _plain(s.get("in_name"))
            })
        clean.append({"z": z, "swaps": rows})
    return {"pauses": sorted(clean, key=lambda p: p["z"])}


def _plain(text):
    return re.sub(r"[^\w #().+-]", "", str(text or ""))[:60] or "the next colour"


def layer_tops(text):
    """[(line index of the layer marker, top z, middle z)] for each layer the file marks, lowest first as they come."""
    layers = []
    lines = text.split("\n")
    prev_top = 0.0
    for i, raw in enumerate(lines):
        if _LAYER_RE.match(raw):
            layers.append([i, None, None])
            continue
        if not layers or layers[-1][1] is not None and layers[-1][2] is not None:
            continue
        m = _Z_RE.match(raw)
        if m and layers[-1][1] is None:
            layers[-1][1] = _number(m.group(1))
            continue
        m = _HEIGHT_RE.match(raw)
        if m and layers[-1][2] is None:
            layers[-1][2] = _number(m.group(1))
    out = []
    for i, top, height in layers:
        if top is None:
            continue
        h = height if height and height > 0 else max(top - prev_top, 0.0)
        out.append((i, top, top - h / 2))
        prev_top = top
    return out, lines


def add_pauses(text, plan):
    """
    The G-code with a PAUSE before the first layer cut above each pause height, and what was added:
    [{"z", "layer", "after_layer", "swaps"}]. Raises SplitError when a pause can't be placed (the file would print the
    wrong colours, so it must not be saved without them).
    """
    if SWAP_MARK in text:
        raise SplitError("This file already has Deja Vu1's hand-swap pauses")
    layers, lines = layer_tops(text)
    if not layers:
        raise SplitError("The sliced file marks no layers, so the hand-swap pauses can't be placed")
    inserts, added = [], []
    total = len(plan["pauses"])
    for k, p in enumerate(plan["pauses"], 1):
        j = next((n for n, (_, _, mid) in enumerate(layers) if mid > p["z"] + EPS), None)
        if j is None or j == 0:
            raise SplitError(
                f"The sliced file has no layer above {p['z']:g} mm to pause before, so the hand "
                "swaps can't be placed. Make the copy again from the original project")
        # %-templates: a G-code comment, never a screen sentence, so the translation scanner leaves it out.
        what = "; ".join("head %d: %s in place of %s" % (s["head"] + 1, s["in_name"], s["out_name"])
                         for s in p["swaps"])
        block = ["%s %d of %d at %g mm: %s" % (SWAP_MARK, k, total, p["z"], what), PAUSE_COMMAND]
        inserts.append((layers[j][0], block))
        added.append({"z": p["z"], "layer": j + 1, "after_layer": j, "swaps": p["swaps"]})
    for at, block in sorted(inserts, key=lambda x: -x[0]):
        lines[at:at] = block
    return "\n".join(lines), added

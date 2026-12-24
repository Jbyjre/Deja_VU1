"""Colours beyond one head per object:

- changes by height: every object switches to another head, or the print pauses
  for a spool swap;
- blends: two heads take turns layer by layer in a pattern (A A B, A B, ...),
  which looks like a new colour from a little way off;
- the prime tower's filament: a head whose material bonds well with the others
  on the plate.

Snapmaker Orca v2.4.1 does all three. What it reads, from its source (13
December 2026; names and formats only):

- `--load-custom-gcodes <json>` loads `{"mode", "gcodes": [{"type", "print_z",
  "extruder", "color", "extra"}]}` for the plate
  (`CustomGCode::Info::from_json`). In a project the list is
  `Metadata/custom_gcode_per_layer.xml`
  (`<custom_gcodes_per_layer><plate><plate_info id/><layer top_z type extruder
  color extra gcode/><mode value/>`). Type 1 is a pause, 2 a head change. A
  change applies to the first layer whose top is past the middle between it and
  the layer below (`ToolOrdering::assign_custom_gcodes`).
- A head change by height works only while every object prints with one head
  (`mode` MultiAsSingle, `object_extruders().size() == 1`). With several heads
  the engine drops head changes and keeps pauses. A pause writes the machine
  preset's `machine_pause_gcode` (M600 in the U1 0.4 mm preset).
- `mixed_filament_definitions` is a list of rows separated by `;`:
  `a,b,enabled,custom,mix,0,m<mode>,u<id>,<pattern>`. a and b are the physical
  filaments from 1; the pattern is `1` (a) and `2` (b), one per layer, and wins
  over any ratio (`MixedFilamentManager::resolve`). With automatic pairs off
  (the default) the rows are the only mixed filaments, starting at filament 5
  on a four-head printer.
- `wipe_tower_filament` (0 = the engine chooses) prints the prime tower's
  walls, and `interlocking_beam` is Beam Interlocking; both are in
  `process_settings.py`.

`plate_project` writes what `clean` returns into the plate, and `slicer_bridge`
hands it to the engine and reads the G-code back with `check`.
"""

import json
import math
import re

import material_bond
import safe_zip

PLAN_PART = "DejaVu/colours.json"
LAYER_PART = "Metadata/custom_gcode_per_layer.xml"
HEADS = 4
MAX_CHANGES = 32
MAX_BLENDS = 6
MAX_NOTE = 60
MIN_Z = 0.05
MAX_Z = 270.0                      # the U1's build height
PAUSE_COMMANDS = ("M600", "M601", "PAUSE")
# The patterns offered for a blend: the share of each head, and the engine's
# one-character-per-layer pattern.
PATTERNS = {"1:1": "12", "2:1": "112", "1:2": "122", "3:1": "1112", "1:3": "1222"}
# the engine's number for the first mixed filament on a four-head printer
FIRST_BLEND = HEADS + 1
_NOTE_BAD = re.compile(r"[\x00-\x1f\x7f;\\\"<>&]")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_LAYER_Z = re.compile(r"^;\s*Z:\s*([0-9.]+)")
_TOOL = re.compile(r"^T(\d+)\b")


def _number(value, what):
    if isinstance(value, bool):
        raise ValueError(f"{what} needs a number")
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} needs a number")
    if not math.isfinite(n):
        raise ValueError(f"{what} needs a number")
    return n


def _head(value, what):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= HEADS:
        raise ValueError(f"{what} must be one of the heads T0 to T3")
    return value


def _note(value):
    text = _NOTE_BAD.sub(" ", str(value or "")).strip()
    return " ".join(text.split())[:MAX_NOTE]


def blend_problem(material_a, material_b):
    """Why two heads should not be blended, or None. Snapmaker's U1 FAQ advises
    blending filaments of the same kind (PLA with PLA)."""
    a, b = str(material_a or "").strip().upper(), str(material_b or "").strip().upper()
    if not a or not b:
        return None
    if material_bond.level(a, b) == "same" or a == b:
        return None
    return (
        f"{a} and {b} are different materials. Snapmaker advises blending filaments of the same "
        "kind (PLA with PLA), because layers of two kinds bond and shrink differently")


def clean(plan, heads_used, materials=None):
    """The checked colour plan of one plate: {"changes": [...], "blends": [...]},
    or None when it is empty.

    heads_used: the heads (1 to 4) the plate's objects print with, without
    blends. materials: each head's material, T0 first, for the blend rule. A
    change is {"z", "kind": "head" | "pause", "head" (for a head change),
    "note"}; a blend is {"a", "b", "ratio"} with the heads from 1.
    """
    if plan is None:
        return None
    if not isinstance(plan, dict):
        raise ValueError("The plate's colours must be a list of changes and blends")
    changes, blends = plan.get("changes") or [], plan.get("blends") or []
    if not isinstance(changes, list) or not isinstance(blends, list):
        raise ValueError("The plate's colours must be a list of changes and blends")
    if len(changes) > MAX_CHANGES:
        raise ValueError(f"A plate can hold at most {MAX_CHANGES} colour changes by height")
    if len(blends) > MAX_BLENDS:
        raise ValueError(f"A plate can hold at most {MAX_BLENDS} blends")
    used = sorted({h for h in heads_used or [] if isinstance(h, int) and 1 <= h <= HEADS})
    mats = list(materials or [])
    out_blends = []
    for row in blends:
        if not isinstance(row, dict):
            raise ValueError("Each blend needs two heads and a pattern")
        a, b = (
            _head(row.get("a"), "A blend's first head"),
            _head(row.get("b"), "A blend's second head"),
        )
        if a == b:
            raise ValueError("A blend needs two different heads")
        ratio = row.get("ratio", "1:1")
        if ratio not in PATTERNS:
            raise ValueError(f"A blend's pattern must be one of {', '.join(PATTERNS)}")
        problem = blend_problem(mats[a - 1] if len(mats) >= a else "",
                                mats[b - 1] if len(mats) >= b else "")
        if problem:
            raise ValueError(problem)
        out_blends.append({"a": a, "b": b, "ratio": ratio})
    out_changes = []
    for row in changes:
        if not isinstance(row, dict):
            raise ValueError("Each colour change needs a height and what happens there")
        z = round(_number(row.get("z"), "A colour change's height"), 3)
        if not MIN_Z <= z <= MAX_Z:
            raise ValueError(f"A colour change's height must be between {MIN_Z:g} and {MAX_Z:g} mm")
        kind = row.get("kind")
        if kind not in ("head", "pause"):
            raise ValueError(
                "A colour change either switches to another head or pauses for a spool swap")
        item = {"z": z, "kind": kind, "note": _note(row.get("note"))}
        if kind == "head":
            item["head"] = _head(row.get("head"), "The head to switch to")
        out_changes.append(item)
    out_changes.sort(key=lambda c: c["z"])
    for first, second in zip(out_changes, out_changes[1:]):
        if abs(first["z"] - second["z"]) < 0.001:
            raise ValueError(
                f"Two colour changes are set at {first['z']:g} mm. Keep one change per height")
    if any(c["kind"] == "head" for c in out_changes):
        if out_blends:
            raise ValueError(
                "Switching heads by height and blends cannot share a plate: the engine switches "
                "heads by height only while every object prints with one head")
        if len(used) != 1:
            raise ValueError(
                "Switching heads by height works only while every object on the plate prints with "
                "one head (the engine's rule). Put every object on one head, or use pauses for a "
                "hand swap")
        current = used[0]
        for c in out_changes:
            if c["kind"] != "head":
                continue
            if c["head"] == current:
                raise ValueError(
                    f"At {c['z']:g} mm the plate already prints with T{current - 1}. Choose another "
                    "head")
            current = c["head"]
    if not out_changes and not out_blends:
        return None
    return {"version": 1, "changes": out_changes, "blends": out_blends}


def mode(plan, heads_used):
    """The engine's mode name for the plate: one head (with or without head changes) or several."""
    used = {h for h in heads_used or []}
    if any(c["kind"] == "head" for c in (plan or {}).get("changes", [])) or len(used) <= 1:
        return "MultiAsSingle"
    return "MultiExtruder"


def _running_heads(plan, heads_used):
    """The head printing just below each change: the plate's one head, then each
    switch. 1 when several heads print."""
    used = sorted(heads_used or [1])
    current = used[0] if len(used) == 1 else 1
    out = []
    for c in plan.get("changes", []):
        out.append(current)
        if c["kind"] == "head":
            current = c["head"]
    return out


def custom_gcodes(plan, heads_used, colours=None):
    """What `--load-custom-gcodes` reads, or None without changes by height."""
    if not plan or not plan.get("changes"):
        return None
    hexes = list(colours or [])
    below = _running_heads(plan, heads_used)
    gcodes = []
    for c, before in zip(plan["changes"], below):
        if c["kind"] == "head":
            colour = (hexes[c["head"] - 1]
                      if len(hexes) >= c["head"] and _HEX.match(str(hexes[c["head"] - 1])) else "")
            gcodes.append({
                "type": "ToolChange", "print_z": c["z"], "extruder": c["head"], "color": colour,
                "extra": ""
            })
        else:
            gcodes.append({
                "type": "PausePrint", "print_z": c["z"], "extruder": before, "color": c["note"],
                "extra": c["note"]
            })
    return {"mode": mode(plan, heads_used), "gcodes": gcodes}


def _attr(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def layer_xml(plan, heads_used, colours=None, pause_gcode="M600"):
    """The same changes as the project part `Metadata/custom_gcode_per_layer.xml`,
    so the engine's own window shows them."""
    data = custom_gcodes(plan, heads_used, colours)
    if not data:
        return None
    rows = []
    for g in data["gcodes"]:
        kind = 2 if g["type"] == "ToolChange" else 1
        gcode = "tool_change" if kind == 2 else pause_gcode
        rows.append(
            f'<layer top_z="{g["print_z"]:g}" type="{kind}" extruder="{g["extruder"]}" '
            f'color="{_attr(g["color"])}" extra="{_attr(g["extra"])}" gcode="{_attr(gcode)}"/>')
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_layer>\n<plate>\n'
        '<plate_info id="1"/>\n'
        + "\n".join(rows)
        + f'\n<mode value="{data["mode"]}"/>\n</plate>\n</custom_gcodes_per_layer>\n')


def share_b(ratio):
    pattern = PATTERNS[ratio]
    return pattern.count("2") / len(pattern)


def mixed_definitions(plan):
    """The engine's `mixed_filament_definitions` for the plate's blends ('' without any)."""
    rows = []
    for i, blend in enumerate((plan or {}).get("blends", [])):
        mix = int(round(share_b(blend["ratio"]) * 100))
        rows.append(
            f"{blend['a']},{blend['b']},1,1,{mix},0,m2,u{9001 + i},{PATTERNS[blend['ratio']]}")
    return ";".join(rows)


def blend_filament(index):
    """The engine's filament number for blend `index` (from 0)."""
    return FIRST_BLEND + index


def _linear(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gamma(c):
    c = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return max(0, min(255, int(round(c * 255))))


def predict(hex_a, hex_b, ratio="1:1"):
    """The colour a blend should look like from a little way off: the two colours
    mixed by their share of the layers in linear light, since the eye averages
    the light of thin layers. An estimate, and shown as one."""
    if (not _HEX.match(str(hex_a or "")) or not _HEX.match(str(hex_b or ""))
            or ratio not in PATTERNS):
        return None
    t = share_b(ratio)
    a = [_linear(int(hex_a[i:i + 2], 16)) for i in (1, 3, 5)]
    b = [_linear(int(hex_b[i:i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{_gamma(x * (1 - t) + y * t):02x}" for x, y in zip(a, b))


def tower_choice(materials, heads_used):
    """The head whose material bonds strongly with every other material on the
    plate, or is the same, for the prime tower's walls: {"head", "material",
    "why"}. None when every head would do or none bonds well with all. From
    Snapmaker's U1 bonding table (material_bond.py); a material it lacks rules
    a head out.
    """
    used = sorted({h for h in heads_used or [] if 1 <= h <= HEADS})
    mats = list(materials or [])
    names = {h: str(mats[h - 1] if len(mats) >= h else "").strip().upper() for h in used}
    families = {material_bond.family(n) or n for n in names.values() if n}
    if len(families) < 2:
        return None
    for h in used:
        mine = names[h]
        if not material_bond.family(mine):
            continue
        if all(
                material_bond.level(mine, names[o]) in ("strong", "same")
                for o in used
                if o != h and names[o]):
            weak = [
                p for p in material_bond.check(list(names.values()))["pairs"]
                if p["level"] != "strong"
            ]
            if not weak:
                return None             # every pair bonds strongly already: any head will do
            return {
                "head": h, "material": mine,
                "why": f"{mine} bonds strongly with every other material on this plate (Snapmaker's "
                       f"U1 bonding table), so a tower printed with T{h - 1} holds together where "
                       "the others meet it"
            }
    return None


def interlocking_advised(materials, heads_used):
    """True when two materials on the plate bond only weakly: Snapmaker says Beam
    Interlocking strengthens that joint."""
    used = sorted({h for h in heads_used or [] if 1 <= h <= HEADS})
    mats = list(materials or [])
    names = [str(mats[h - 1] if len(mats) >= h else "") for h in used]
    return any(p["level"] == "bondable" for p in material_bond.check(names)["pairs"])


def read(data):
    """The colour plan a plate 3MF carries, or None. Raises for a damaged one."""
    try:
        archive = safe_zip.open_archive(data)
    except Exception:
        return None
    try:
        if PLAN_PART not in archive.namelist():
            return None
        try:
            plan = json.loads(safe_zip.read(archive, PLAN_PART, limit=65536))
        except (ValueError, UnicodeError):
            raise ValueError(
                "This plate's colour changes are damaged. Open it in the Slicer and save it again")
    finally:
        archive.close()
    if not isinstance(plan, dict) or plan.get("version") != 1:
        raise ValueError(
            "This plate's colour changes are damaged. Open it in the Slicer and save it again")
    return plan


def scan(text):
    """Per layer of a G-code file: its top, the heads selected in it (from 0) and
    whether a pause command is in it."""
    layers = [{"z": 0.0, "tools": set(), "pause": False}]
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(";"):
            if line.startswith(";LAYER_CHANGE"):
                layers.append({"z": layers[-1]["z"], "tools": set(), "pause": False})
            else:
                m = _LAYER_Z.match(line)
                if m:
                    try:
                        layers[-1]["z"] = float(m.group(1))
                    except ValueError:
                        pass
            continue
        word = line.split(";", 1)[0].strip().split(" ", 1)[0].upper()
        m = _TOOL.match(word)
        if m:
            layers[-1]["tools"].add(int(m.group(1)))
        elif word in PAUSE_COMMANDS:
            layers[-1]["pause"] = True
    return layers


def check(text, plan, tolerance=0.65):
    """Read the sliced G-code and say for each change and blend whether the engine
    wrote it: [{"ok", "words"}]. The slice is kept either way."""
    if not plan:
        return []
    layers = scan(text)
    out = []
    for c in plan.get("changes", []):
        near = [layer for layer in layers if abs(layer["z"] - c["z"]) <= tolerance]
        if c["kind"] == "head":
            found = next((layer for layer in near if (c["head"] - 1) in layer["tools"]), None)
            if found:
                out.append({
                    "ok": True,
                    "words": f"At {found['z']:g} mm the file switches to T{c['head'] - 1}, as set."
                })
            else:
                out.append({
                    "ok": False,
                    "words": f"The engine did not switch to T{c['head'] - 1} at {c['z']:g} mm. "
                    "Check that every object prints with one head, then slice again."
                })
        else:
            found = next((layer for layer in near if layer["pause"]), None)
            if found:
                out.append({
                    "ok": True,
                    "words": f"At {found['z']:g} mm the file pauses for a spool swap, as set."
                })
            else:
                out.append({
                    "ok": False,
                    "words": f"The engine wrote no pause at {c['z']:g} mm. The plate may be lower "
                             "than that height, or the printer preset has no pause command."
                })
    for i, blend in enumerate(plan.get("blends", [])):
        a, b = blend["a"] - 1, blend["b"] - 1
        both = sum(1 for layer in layers if layer["tools"] & {a, b})
        switches = 0
        last = None
        for layer in layers:
            mine = layer["tools"] & {a, b}
            if len(mine) == 1:
                now = next(iter(mine))
                if last is not None and now != last:
                    switches += 1
                last = now
        if switches:
            out.append({
                "ok": True,
                "words": f"Blend {i + 1} (T{a} and T{b}, {blend['ratio']}) takes turns on {both} "
                         "layers."
            })
        else:
            out.append({
                "ok": False,
                "words": f"Blend {i + 1} (T{a} and T{b}) does not take turns in the file: the "
                         "engine printed it with one head."
            })
    return out


def summary(plan):
    """One sentence for the slice's input notes: what the plate asks the engine for."""
    changes = plan.get("changes", [])
    heads = sum(1 for c in changes if c["kind"] == "head")
    pauses = len(changes) - heads
    blends = len(plan.get("blends", []))
    parts = []
    if heads == 1:
        parts.append("one head change by height")
    elif heads:
        parts.append(f"{heads} head changes by height")
    if pauses == 1:
        parts.append("one pause for a spool swap")
    elif pauses:
        parts.append(f"{pauses} pauses for spool swaps")
    if blends == 1:
        parts.append("one blend of two heads")
    elif blends:
        parts.append(f"{blends} blends of two heads")
    return ("This plate asks the engine for " + ", ".join(parts)
            + "." if parts else "This plate asks the engine for no colour changes.")

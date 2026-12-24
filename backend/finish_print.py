"""
Finish a stopped print: a new file with only the layers that are missing.

A print that failed and came off the bed cannot be resumed. What it already made is still good up to some height, so
this writes the rest as its own print: the file's own start routine, then every layer from the one you choose, moved
down to the bed. You print that part and glue it on.

Moving the layers is the easy half. The other half is what the printer knew by then and a fresh start does not: which
head was in use, each head's temperature, how far each head's filament was pulled back when it was parked, the fans,
pressure advance and the speed limits. `_State` follows all of that through the skipped layers, and `_join` hands it
over. The first layer that touches the bed is slowed down and printed without the part fan.

What cannot be done safely is refused in words: files that print one object after another, spiral vases, files without
layer marks, and anything but the prime tower that prints below its own layer.

A prime tower can be shorter than the part: the slicer's "skip the tower on layers without a change" stacks its layers
without gaps. The rest of such a tower moves down by its own amount (`_tower_down`), so it starts on the bed as well.

Standard library only; files are read line by line, never whole.
"""

import math
import os
import re

import gcode_tools

NOZZLES = 4
FIRST_SPEED_MM_S = 50.0          # used when the file does not say its own first-layer speed
MIN_FOOTPRINT_CM2 = 3.0          # below this the new first layer has little to hold on to
SAFE_Z_MM = 5.0
FILAMENT_AREA_MM2 = math.pi * (1.75 / 2) ** 2

_WORD = re.compile(r"([A-Za-z])\s*(-?(?:\d+\.?\d*|\.\d+))")
_Z = re.compile(r"(?<![A-Za-z_])Z\s*(-?(?:\d+\.?\d*|\.\d+))")
_F = re.compile(r"(?<![A-Za-z_])F\s*(\d+\.?\d*|\.\d+)")
_TOOL = re.compile(r"^T(\d+)\s*$")
_LAYER_INFO = re.compile(r"(TOTAL_LAYER|CURRENT_LAYER)=(\d+)")
_LISTS = ("filament used [mm]", "filament used [cm3]", "filament used [g]", "filament cost")
_TOTALS = {"total filament used [g]": "filament used [g]", "total filament cost": "filament cost"}


def _num(value):
    """A coordinate as short as a slicer writes it."""
    return f"{value:.3f}".rstrip("0").rstrip(".") if value else "0"


class _State:
    """What the printer would know after the lines read so far."""

    def __init__(self):
        self.absolute = True
        self.absolute_e = True
        self.x = self.y = self.z = None
        self.e = 0.0
        self.tool = 0
        self.temps = {}                 # head -> last target set for it
        self.bed = None
        # head -> mm of filament pulled back and not pushed forward again
        self.pulled = {}
        self.fan = None                 # the part fan's last line
        self.fans = {}                  # other fans: their P number -> last line
        # the last pressure advance line (it belongs to the head in use)
        self.advance = None
        # speed and acceleration limits, by the first word of the line
        self.limits = {}
        self.pushed = {}                # head -> net mm of filament used

    def move(self, code):
        """A G0 to G3 line. Returns (mm of filament moved, whether X or Y moved)."""
        words = {k.upper(): float(v) for k, v in _WORD.findall(code[2:])}
        moved = "X" in words or "Y" in words
        for axis in "XYZ":
            if axis in words:
                now = getattr(self, axis.lower())
                setattr(self, axis.lower(), words[axis] if self.absolute else
                        (now or 0.0) + words[axis])
        if "E" not in words:
            return 0.0, moved
        step = words["E"] - self.e if self.absolute_e else words["E"]
        if self.absolute_e:
            self.e = words["E"]
        back = self.pulled.get(self.tool, 0.0)
        self.pulled[self.tool] = back - step if step < 0 else max(0.0, back - step)
        self.pushed[self.tool] = self.pushed.get(self.tool, 0.0) + step
        return step, moved

    def read(self, code):
        """Any other command line (comments already cut off)."""
        head = code.split(None, 1)[0].upper()
        if head == "G90":
            self.absolute = True
        elif head == "G91":
            self.absolute = False
        elif head == "M82":
            self.absolute_e = True
        elif head == "M83":
            self.absolute_e = False
        elif head == "G92":
            words = {k.upper(): float(v) for k, v in _WORD.findall(code[3:])}
            self.e = words.get("E", self.e)
        elif _TOOL.match(head) and int(head[1:]) < NOZZLES:
            self.tool = int(head[1:])
        elif head in ("M104", "M109"):
            words = {k.upper(): float(v) for k, v in _WORD.findall(code[4:])}
            if "S" in words:
                self.temps[int(words.get("T", self.tool))] = words["S"]
        elif head in ("M140", "M190"):
            words = {k.upper(): float(v) for k, v in _WORD.findall(code[4:])}
            self.bed = words.get("S", self.bed)
        elif head in ("M106", "M107"):
            words = {k.upper(): v for k, v in _WORD.findall(code[4:])}
            if words.get("P", "0") in ("0", "1"):
                self.fan = code
            else:
                self.fans[words["P"]] = code
        elif head == "SET_PRESSURE_ADVANCE":
            self.advance = code
        elif head in ("SET_VELOCITY_LIMIT", "M204"):
            self.limits[head] = code


def _code(line):
    """The command on a line, without its comment."""
    return line.split(";", 1)[0].strip()


def _is_move(code):
    return code[:2] in ("G0", "G1", "G2", "G3") and not code[2:3].isdigit()


# ---------------------------------------------------------------------------
# Reading: the layers a print could be finished from
# ---------------------------------------------------------------------------

def scan(lines):
    """
    What the file holds, layer by layer. `layers` rows: z and height in mm, `minutes` the slicer says are left when the
    layer starts (None if it does not say), `before` {head: mm of filament used up to there}, `low` the lowest height it
    prints at, `tower` and `part` the same for the prime tower and for everything else (`tower_top` its highest), `area` cm2 of plastic in it (prime
    tower left out).
    """
    state, layers, settings = _State(), [], {}
    minutes, kind, row, start_count = None, "", None, 0
    # the clock runs only for a file that does not say its own minutes
    speed, feed, clock = FIRST_SPEED_MM_S, 3000.0, 0.0
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith(";"):
            if line.startswith(";LAYER_CHANGE"):
                row = {
                    "z": None, "height": None, "minutes": minutes, "before": dict(state.pushed),
                    "low": None, "tower": None, "tower_top": None, "part": None, "area": 0.0,
                    "volume": 0.0, "clock": clock
                }
                layers.append(row)
                start_count = 0
            elif row and row["z"] is None and line.startswith(";Z:"):
                row["z"] = float(line[3:])
            elif row and row["height"] is None and line.startswith(";HEIGHT:"):
                row["height"] = float(line[8:])
            elif line.startswith(";TYPE:"):
                kind = line[6:]
            elif " = " in line and len(line) < 400:
                key, value = line[1:].split(" = ", 1)
                settings.setdefault(key.strip(), value.strip())
            continue
        code = _code(line)
        if not code:
            continue
        if _is_move(code):
            was = (state.x, state.y, state.z)
            step, moved = state.move(code)
            if minutes is None:
                said = _F.search(code)
                feed = float(said.group(1)) or feed if said else feed
                gone = sum((a - b)**2
                           for a, b in zip((state.x, state.y, state.z), was)
                           if a is not None and b is not None)**0.5
                clock += (gone or abs(step)) / feed
            if step > 0 and moved and row is not None:
                height = state.z or 0.0
                for key in ("low", "tower" if kind == "Prime tower" else "part"):
                    row[key] = height if row[key] is None else min(row[key], height)
                if kind == "Prime tower":
                    row["tower_top"] = max(height, row["tower_top"] or 0.0)
                else:
                    row["volume"] += step * FILAMENT_AREA_MM2
            continue
        if code.startswith("M73"):
            words = {k.upper(): float(v) for k, v in _WORD.findall(code[3:])}
            minutes = words.get("R", minutes)
            if row is not None and row["minutes"] is None:
                row["minutes"] = minutes
            continue
        start_count += code.startswith("G28") and row is not None
        state.read(code)
    try:
        speed = float(re.split(r"[,;%]", settings.get("initial_layer_speed", ""))[0])
    except ValueError:
        pass
    said = (gcode_tools._duration_to_hours(
        next((settings[k] for k in settings if k.startswith("estimated printing time")), "")) or 0)
    last = 0.0
    for row in layers:
        started = row.pop("clock")
        if row["minutes"] is None and minutes is None and said and clock:
            # the slicer's total, shared out by how long the moves take
            row["minutes"] = round(said * 60 * (1 - started / clock), 1)
        if row["z"] is None:
            continue
        if not row["height"]:
            row["height"] = round(row["z"] - last, 3)
        last = row["z"]
        row["area"] = round(row.pop("volume") / max(0.04, row["height"]) / 100, 1)
    return {
        "layers": layers,
        "used": dict(state.pushed),
        "reason": _why_not(layers, settings, start_count),
        "speed": speed if 5 <= speed <= 200 else FIRST_SPEED_MM_S,
        "objects": settings.get("print_sequence"),
        "lists": {k: settings[k] for k in _LISTS if k in settings},
    }


def _why_not(layers, settings, homes):
    if len(layers) < 2 or any(row["z"] is None for row in layers):
        return "This file does not mark its layers, so Deja Vu1 cannot tell where one starts. Files from Snapmaker Orca do."
    if (any(b["z"] < a["z"] for a, b in zip(layers, layers[1:]))
            or settings.get("print_sequence") == "by object"):
        return (
            "This file prints one object after another, so there is no single layer to go on from."
        )
    if settings.get("spiral_mode") == "1":
        return "This file is a spiral vase: it has no separate layers to go on from."
    if homes:
        return "This file homes the printer partway through, which is not safe to move."
    return None


def layer_at(info, height_mm):
    """The first layer to print again when the part is good up to `height_mm`: every layer that ends above it."""
    for n, row in enumerate(info["layers"], 1):
        if row["z"] > height_mm + 0.02:
            return n
    raise ValueError("The part is already as tall as the whole print")


def _slack(row):
    """How far below its layer's height something may print and still count as part of that layer."""
    return min(0.04, row["height"] / 2)


def _tower_down(layers, layer, down):
    """
    How far the prime tower moves down, and the height in the first print of its first layer that is kept (None when the
    tower keeps pace with the part and simply moves with it). A shorter tower stands on what it had reached before `layer`.
    """
    kept = layers[layer - 1:]
    behind = any(r["tower"] is not None and r["tower"] <= r["z"] - _slack(r) for r in kept)
    if not behind and all(r["low"] is None or r["low"] - down >= _slack(kept[0]) for r in kept):
        # a wall that dips a little to hide its seam is fine as long as it stays above the bed
        return down, None
    no = (
        "Something in this file prints below its own layer, so it would end up inside the bed. In "
        "the slicer, switch off the option that skips the tower's empty layers, or start again")
    if not behind or any(r["part"] is not None and r["part"] <= r["z"] - _slack(r) for r in kept):
        raise ValueError(no)
    towers = [r for r in kept if r["tower"] is not None]
    reached = max((r["tower_top"] for r in layers[:layer - 1] if r["tower"] is not None),
                  default=0.0)
    first = towers[0]["tower"]
    # The rest of the tower must start on the bed, one layer thick, and never stand above the rest of the part.
    if (first - reached < 0.04 or any(
            r["tower_top"] - r["tower"] > 0.001 or r["tower"] - reached > r["z"] - down + _slack(r)
            for r in towers)):
        raise ValueError(no)
    return round(reached, 4), first


def plan(info, layer):
    """What finishing from `layer` (counted from 1) means, or a ValueError that says why it cannot be done."""
    if info["reason"]:
        raise ValueError(info["reason"])
    layers = info["layers"]
    if not isinstance(layer, int) or isinstance(layer, bool) or not 2 <= layer <= len(layers):
        raise ValueError(
            f"Pick a layer from 2 to {len(layers)}. To print everything again, print the file "
            "itself"
        )
    row = layers[layer - 1]
    down = round(row["z"] - row["height"], 4)
    tower_down, tower_first = _tower_down(layers, layer, down)
    used, total = {}, {}
    for head, mm in info["used"].items():
        total[head] = max(0.0, mm)
        used[head] = max(0.0, mm - row["before"].get(head, 0.0))
    return {
        "layer": layer, "layers": len(layers) - layer + 1, "of": len(layers), "down": down,
        "first_height": row["height"], "tower_down": tower_down, "tower_first": tower_first,
        "height": round(layers[-1]["z"] - down, 3), "good_height": round(down, 3),
        "minutes": row["minutes"], "minutes_all": layers[0]["minutes"], "used": used,
        "total": total, "area": row["area"], "small": row["area"] < MIN_FOOTPRINT_CM2
    }


# ---------------------------------------------------------------------------
# Writing the rest
# ---------------------------------------------------------------------------

def _hms(minutes):
    minutes = int(round(minutes))
    hours, rest = divmod(minutes, 60)
    return (f"{hours}h " if hours else "") + f"{rest}m 0s"


def _share(plan_, n):
    total = plan_["total"].get(n, 0.0)
    return plan_["used"].get(n, 0.0) / total if total else 0.0


def _comment(line, plan_, totals):
    """The file's own summary lines, for the shorter print. None drops the line."""
    body = line[1:].strip()
    if body.startswith("total layer number:"):
        return f"; total layer number: {plan_['layers']}"
    if body.startswith("max_z_height:"):
        return f"; max_z_height: {_num(plan_['height'])}"
    if " = " not in body:
        return line
    key, value = (part.strip() for part in body.split(" = ", 1))
    if key in _LISTS:
        try:
            left = [float(v) * _share(plan_, n) for n, v in enumerate(value.split(","))]
        except ValueError:
            return line
        totals[key] = sum(left)
        return f"; {key} = " + ", ".join(f"{v:.2f}" for v in left)
    if key in _TOTALS and _TOTALS[key] in totals:
        return f"; {key} = {totals[_TOTALS[key]]:.2f}"
    if key == "total layers count":
        return f"; {key} = {plan_['layers']}"
    if key.startswith("estimated printing time"):
        return f"; {key} = {_hms(plan_['minutes'])}" if plan_["minutes"] else None
    if key.startswith("estimated first layer printing time") or key == "total filament change":
        return None
    return line


def _shift_z(line, state, plan_, row):
    """
    A move line with its height moved down with the part; a height below the first new layer becomes that layer's. In a file
    with a short prime tower, a height below the layer being printed (`row`) belongs to the tower and moves with that.
    """
    if not state.absolute:
        return line
    cut = line.find(";")
    code, note = (line, "") if cut < 0 else (line[:cut], line[cut:])

    def moved(match):
        z = float(match.group(1))
        if plan_["tower_first"] is not None and z <= row["z"] - _slack(row):
            return "Z" + _num(
                max(plan_["tower_first"] - plan_["tower_down"], z - plan_["tower_down"]))
        return "Z" + _num(max(plan_["first_height"], z - plan_["down"]))
    return _Z.sub(moved, code, count=1) + note


def _cap_speed(line, limit):
    """A printing move no faster than the first layer's speed (F is mm a minute)."""
    return _F.sub(lambda m: "F" + (_num(limit) if float(m.group(1)) > limit else m.group(1)),
                  line,
                  count=1)


def _pull(mm):
    """The line that leaves `mm` of filament pulled back (negative pushes it forward), or nothing."""
    return [f"G1 E{_num(-mm)} F1800"] if abs(mm) > 0.005 else []


def _join(before, now, plan_, preextrude, height):
    """From the end of the start routine (`before`) to what the printer knew when the chosen layer began (`now`)."""
    head = now.tool
    out = [
        f"; Deja Vu1: the start routine ends here. Next is layer {plan_['layer']} of the first "
        "print.",
        "G90", "M83", f"G1 Z{_num(SAFE_Z_MM)} F600"
    ]
    temp = now.temps.get(head)
    if head != before.tool:
        if temp:
            out.append(f"M109 S{_num(temp)} T{head}")
        out += ["M400", f"T{head}"]
        if preextrude:
            out.append(f"SM_PRINT_PREEXTRUDE_FILAMENT INDEX={head}")
        out.append("G90")
    out += _pull(now.pulled.get(head, 0.0) - before.pulled.get(head, 0.0))
    for other, target in sorted(now.temps.items()):
        if other != head and other < NOZZLES:
            out.append(f"M104 S{_num(target)} T{other}")
    if temp:
        out.append(f"M109 S{_num(temp)} T{head}")
    out.append("M106 S0")
    out += [line for _p, line in sorted(now.fans.items())]
    out += [now.advance] if now.advance else []
    out += [line for _name, line in sorted(now.limits.items())]
    if now.x is not None and now.y is not None:
        out.append(f"G1 X{_num(now.x)} Y{_num(now.y)} F18000")
    out.append(f"G1 Z{_num(height + 1)} F600")
    if now.absolute_e:
        out += ["M82", f"G92 E{now.e:.5f}"]
    if not now.absolute:
        out.append("G91")
    out.append(
        f"; Deja Vu1: the first layer is {_num(height)} mm thick, slowed down, with the part fan "
        "off."
    )
    return out


def _progress(code, minutes_all, minutes):
    """An M73 line with its percent counted from the new start."""
    words = {k.upper(): float(v) for k, v in _WORD.findall(code[3:])}
    if "R" not in words or not minutes:
        return None
    left = min(words["R"], minutes)
    return f"M73 P{int(100 - 100 * left / minutes)} R{int(left)}"


def _counters(line, plan_):
    def swap(match):
        value = (plan_["layers"] if match.group(1) == "TOTAL_LAYER" else max(
            0,
            int(match.group(2)) - plan_["layer"] + 1))
        return f"{match.group(1)}={value}"
    return _LAYER_INFO.sub(swap, line)


def rest(lines, info, layer, name="the first print"):
    """The new file, line by line (without line ends)."""
    plan_ = plan(info, layer)
    limit = info["speed"] * 60
    state, start, totals = _State(), None, {}
    # the totals can stand above the lists they add up
    for key, value in info["lists"].items():
        _comment(f"; {key} = {value}", plan_, totals)
    count, preextrude, open_object, last_bare = 0, False, False, None
    # heads whose pulled-back filament has not been matched to the first print yet
    waiting = set()
    # filament to pull back once the head just picked up has been primed
    owed = 0.0
    yield f"; The rest of {name}: layer {layer} to {plan_['of']}, moved down {_num(plan_['down'])} mm by Deja Vu1."
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith(";LAYER_CHANGE"):
            count += 1
            if count == 1:
                start = _copy(state)
            if count == layer:
                yield from _join(start, state, plan_, preextrude, plan_["first_height"])
                waiting = {n for n in range(NOZZLES) if n != state.tool}
                open_object = False
            if count == layer + 1:
                if state.fan:
                    yield state.fan
                if state.bed is not None:
                    yield f"M140 S{_num(state.bed)}"
        writing = count == 0 or count >= layer
        body = count >= layer
        if line.startswith(";") or not line.strip():
            if not writing and " = " not in line:
                continue
            if body and line.startswith(";Z:"):
                line = f";Z:{_num(float(line[3:]) - plan_['down'])}"
            elif body and last_bare and re.match(r"^;\d+(\.\d+)?$", line):
                line = f";{_num(max(0.0, float(line[1:]) - plan_['down']))}"
            last_bare = line.startswith((";BEFORE_LAYER_CHANGE", ";AFTER_LAYER_CHANGE"))
            kept = _comment(line, plan_, totals) if line.startswith(";") else line
            if kept is not None:
                yield kept
            continue
        last_bare = None
        code = _code(line)
        if _is_move(code):
            shifted = _shift_z(line, state, plan_, info["layers"][count - 1]) if body else line
            if owed and body:
                yield from ["M83"] + _pull(owed) + (["M82", f"G92 E{state.e:.5f}"]
                                                    if state.absolute_e else [])
                owed = 0.0
            step, moved = state.move(code)
            on_bed = (count == layer or body and plan_["tower_first"] is not None
                      and abs((state.z or 0.0) - plan_["tower_first"]) < 0.001)
            if on_bed and (step > 0 and moved or re.match(r"^G1\s+F[\d.]+$", code)):
                shifted = _cap_speed(shifted, limit)
            if writing:
                yield shifted
            continue
        if code.startswith("M73"):
            if plan_["minutes"]:
                changed = _progress(code, plan_["minutes_all"], plan_["minutes"])
                if writing and changed:
                    yield changed
            elif count == 0:
                yield line
            continue
        parked = dict(state.pulled)
        state.read(code)
        preextrude = preextrude or code.startswith("SM_PRINT_PREEXTRUDE_FILAMENT")
        if not writing:
            continue
        if code.startswith("SET_PRINT_STATS_INFO"):
            yield _counters(line, plan_)
            continue
        if body and code.startswith("EXCLUDE_OBJECT_START"):
            open_object = True
        if body and code.startswith("EXCLUDE_OBJECT_END"):
            if not open_object:
                continue                # it closes an object the skipped layers opened
            open_object = False
        if count == layer and code[:4] in ("M106", "M107") and state.fan == code:
            continue                    # the part fan waits for the next layer
        yield line
        if body and _TOOL.match(code) and state.tool in waiting:
            waiting.discard(state.tool)
            owed = parked.get(state.tool, 0.0) - start.pulled.get(state.tool, 0.0)


def _copy(state):
    other = _State()
    for key, value in vars(state).items():
        setattr(other, key, dict(value) if isinstance(value, dict) else value)
    return other


# ---------------------------------------------------------------------------
# Checking what was written
# ---------------------------------------------------------------------------

def make(text, layer, name):
    """The rest of the print as text, checked by the same reader Confirm Print uses. (text, plan, the reader's findings)"""
    lines = text.splitlines()
    info = scan(lines)
    plan_ = plan(info, layer)
    out = "\n".join(rest(lines, info, layer, name)) + "\n"
    found = gcode_tools.analyze(out, want_toolpath=False)
    return out, plan_, found


def new_name(name, layer):
    stem, ext = os.path.splitext(name)
    return f"{stem} from layer {layer}{ext or '.gcode'}"

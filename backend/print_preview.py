"""
print_preview.py
================

The part on the plate, for the 3D twin: the outside walls and top surfaces
of every layer of the file being printed, read from that file's own G-code
and grouped by the toolhead that lays each one down. The twin grows them up
to the height the nozzle has reached, each in the colour loaded in its head,
so a Benchy printed in two colours shows in those two colours, layer by layer.

Where the G-code comes from, in order:
  1. a real printer: the file itself, downloaded from the printer
     (Moonraker's GET /server/files/gcodes/<name>), so it is exactly what is
     being printed;
  2. this dashboard's file library, when it holds a file of that name (the
     usual case: it was sent from here);
  3. a simulated printer printing one of the sample files: that sample.
Nothing is drawn for a file none of these can supply; the reply says why.

Only extrusion is kept, and of that only what can be seen from outside:
walls tagged as the outer wall by the slicer (";TYPE:Outer wall" in Orca,
"External perimeter" in PrusaSlicer), top or solid surfaces, supports and the
prime or wipe tower. Inner walls and sparse infill sit inside the part and
are left out. A file with no such tags keeps every extruding move. Each kind
has its own point budget; a kind over its budget is thinned to a looser
tolerance, and when thinning is not enough the kind is left out and the
reply says the picture is simplified. Paths are thinned to a tolerance of a
few hundredths of a millimetre, so a large print still loads in the browser
in a moment.
"""

import math
import threading

import colour_runs
import gcode_tools
import preview_store
import print_eta

WALL_TOLERANCE_MM = 0.04         # a point closer than this to its neighbours' line is dropped
MAX_WALL_POINTS = 160000
MAX_FILL_POINTS = 60000
MAX_SUPPORT_POINTS = 60000
MAX_TOWER_POINTS = 50000
# a printer's file up to this size is read in one request; a bigger one by a background job
INLINE_FILE_BYTES = 32 * 1024 * 1024
MAX_STREAM_BYTES = 8 * 1024 ** 3         # past this a file is not read at all (the reason says so)
# a streamed read keeps at most this many times a kind's budget while it reads
WORK_FACTOR = 8
# the loosest tolerance a kind is thinned to, as a multiple of its first (three steps of 2.5)
LOOSEST = 2.5 ** 3
# a kind too big at the loosest tolerance keeps every 2nd, 4th ... up to every 64th layer
MAX_LAYER_STEP = 64
# ... and this many times MAX_EXTRUSION_RUNS stretches of extrusion
RUN_MERGE_FACTOR = 4
# nozzle keyframes kept for the twin's G-code sync (up to twice this)
MAX_TRACK_POINTS = 30000
MAX_EXTRUSION_RUNS = 40000        # stretches of extrusion kept for the twin's nozzle glow
# how soon the browser should ask again after a read that may work later
RETRY_SECONDS = 5
_UNIT = 100                      # coordinates are sent as hundredths of a millimetre

# Orca/Bambu/Snapmaker ("Outer wall"), PrusaSlicer ("External perimeter")
# and Cura (";TYPE:WALL-OUTER", ";TYPE:SKIN": CuraEngine gcodeExport.cpp).
_WALL_FEATURES = ("outer wall", "external perimeter", "overhang wall", "overhang perimeter",
                  "wall-outer")
_FILL_FEATURES = ("top surface", "top solid infill", "solid infill", "ironing", "skin")
# Orca ("Support", "Support interface", "Support transition"), PrusaSlicer ("Support material", "Support material interface"),
# Cura (";TYPE:SUPPORT", "SUPPORT-INTERFACE").
_SUPPORT_FEATURES = ("support",)
# Orca ("Prime tower"), PrusaSlicer ("Wipe tower"), Cura (";TYPE:PRIME-TOWER").
_TOWER_FEATURES = ("prime tower", "prime-tower", "wipe tower")

_KEYS = {"wall": "walls", "fill": "fill", "support": "support", "tower": "tower"}

_cache = {}
_cache_order = []
_cache_lock = threading.Lock()
_CACHE_KEEP = 4


def _feature_kind(name):
    n = (name or "").strip().lower()
    if any(n.startswith(f) for f in _WALL_FEATURES):
        return "wall"
    if any(n.startswith(f) for f in _FILL_FEATURES):
        return "fill"
    if any(n.startswith(f) for f in _SUPPORT_FEATURES):
        return "support"
    if any(n.startswith(f) for f in _TOWER_FEATURES):
        return "tower"
    return None


def _iter_lines(text):
    """The lines of text one at a time, as split("\\n") gives them, without building the whole list."""
    start = 0
    while True:
        end = text.find("\n", start)
        if end < 0:
            yield text[start:]
            return
        yield text[start:end]
        start = end + 1


def _merge_runs(runs, pause):
    """Join stretches of extrusion that are less than `pause` seconds apart."""
    merged = []
    for start, end in runs:
        if merged and start - merged[-1][1] < pause:
            merged[-1][1] = end
        else:
            merged.append([start, end])
    return merged


# a longer line than this is not G-code (a streamed read stops instead of growing without end)
MAX_LINE_BYTES = 4 * 1024 * 1024


def _lines_from_chunks(chunks):
    """The lines of a file that arrives as pieces of bytes, exactly as _iter_lines gives them (the last piece included, empty or not)."""
    tail = b""
    for chunk in chunks:
        parts = (tail + chunk).split(b"\n")
        tail = parts.pop()
        for part in parts:
            yield part.decode("utf-8", "surrogateescape")
        if len(tail) > MAX_LINE_BYTES:
            raise ValueError("That file has a line longer than 4 MB, so it is not text G-code")
    yield tail.decode("utf-8", "surrogateescape")


def _extrusion_runs(runs):
    """
    Stretches of extrusion as [gap, length, gap, length, ...] in milliseconds, the first gap counted from
    the start of the file. A very long print merges the short pauses between stretches until the list is
    small enough to send; the twin only uses it to know when the nozzle is laying plastic.
    """
    pause = 0.03
    while len(runs) > MAX_EXTRUSION_RUNS and pause < 60:
        pause *= 2
        runs = _merge_runs(runs, pause)
    out, last = [], 0
    for start, end in runs:
        s, e = int(round(start * 1000)), int(round(end * 1000))
        out += [max(0, s - last), max(0, e - s)]
        last = e
    return out


_thin = preview_store.thin


class _Track:
    """
    The nozzle's way through the file, as keyframes of (byte offset after
    the line, seconds into the print, x, y, z). Every move is kept until
    there are too many; then the spacing in time doubles and the list is
    thinned, so a long print keeps an even, bounded track. Layer and tool
    changes are always kept.
    """

    def __init__(self, cap):
        self.cap = cap
        self.step = 0.0
        self.rows = []
        self.last_t = -1e9

    def add(self, byte, t, x, y, z, keep=False):
        if not keep and t - self.last_t < self.step:
            if self.rows:
                self.rows[-1] = (byte, t, x, y, z, False) if not self.rows[-1][5] else self.rows[-1]
            return
        self.rows.append((byte, t, x, y, z, keep))
        self.last_t = t
        if len(self.rows) > 2 * self.cap:
            self.step = max(0.05, self.step * 2)
            kept, last = [], -1e9
            for row in self.rows:
                if row[5] or row[1] - last >= self.step:
                    kept.append(row)
                    last = row[1]
            self.rows = kept


def build(text):
    """The visible paths of a G-code file's text (see build_lines)."""
    return build_lines(_iter_lines(text))


def build_lines(lines, bounded=False, progress=None):
    """
    The visible paths of a G-code file, per toolhead, and when each is laid.

    `lines` is any iterable of the file's lines as split("\\n") gives them (a streamed read passes them as they arrive, so the
    file is never held whole). With `bounded` the read also keeps its own memory small however long the file is: each kind's
    paths are thinned as they come and thinned again whenever the kind holds more than WORK_FACTOR times its budget, the extrusion
    stretches are merged as they pile up, and the answer says `simplified`. `progress(offset)` is called every 20,000 lines
    with the bytes read so far; it may raise to stop the read.

    Returns {"layers": [{"z", "h"}], "tools": {"T0": {"walls": [...], "fill": [...],
    "walls_t": [...], "fill_t": [...]}}, "timeline": {...}, ...} where each path is
    [layer index, object index (-1: none), x0, y0, dx1, dy1, ...] in hundredths of a
    millimetre: the first point, then each next point as a step from the one before.
    Each path's times are [t0, dt1, ...] in milliseconds of nominal print time (the
    file's own feed rates, without acceleration, heating or macros).

    The timeline holds the track (see _Track) as [byte, ms, x, y, z] steps, x/y/z
    in hundredths of a millimetre, so the dashboard can find where the nozzle is
    from the byte the printer has read up to (Klipper's file_position).
    """
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0, "E": 0.0}
    absolute_xyz, absolute_e = True, True
    tool = 0
    feature = None
    any_tags = False
    feed = 1500.0 / 60.0          # mm/s; Klipper starts at 25 mm/s until a G1 F sets one
    t = 0.0                       # nominal seconds since the start of the file
    layer_z = []                  # distinct extrusion heights, in print order
    layer_of = {}                 # rounded z -> index
    base_tols = {
        "wall": WALL_TOLERANCE_MM, "fill": WALL_TOLERANCE_MM * 2, "support": WALL_TOLERANCE_MM * 2,
        "tower": WALL_TOLERANCE_MM * 2
    }
    # flat arrays, not a tuple a point
    kept = {kind: preview_store.Kept(base_tols[kind] if bounded else None) for kind in _KEYS}
    # [tool, kind, layer, object, [(x, y, t), ...]]: the path being drawn, stored when the next
    # begins
    open_path = None
    squeezed = False              # a bounded read had to thin or drop what it held
    # kinds a bounded read gave up on: they could only end over their budget
    dropped = set()
    run_pause = 0.03              # extrusion stretches closer than this (seconds) are one
    # object names, from EXCLUDE_OBJECT_START (upper-cased, as Klipper does)
    objects = []
    obj = -1
    current = None                # the path being extended
    track = _Track(MAX_TRACK_POINTS)
    tool_marks = []               # [byte, seconds, tool] at each tool change
    first_extrusion = None
    runs = []                     # [start s, end s] of each stretch of extruding moves, any feature
    # layer index -> {tool: mm of filament}, the prime tower left out (colour_runs)
    used = {}
    # [command, last layer index printed before it, line number, Deja Vu1's hand-swap note or None]
    pauses = []
    swap_note = None
    tool_changes = 0
    last_layer = -1
    line_no = 0
    offset = 0                    # bytes of the file before this line

    def squeeze(kind, limit):
        """Bring a kind down to `limit` points: first a looser tolerance (up to the loosest the whole-text read uses), then every
        second, fourth ... layer. Top surfaces are all or nothing. A kind that still cannot fit is dropped and no longer kept."""
        nonlocal squeezed
        k = kept[kind]
        while k.points > limit and kind != "fill":
            if k.tol < base_tols[kind] * LOOSEST * 0.99:
                k.rethin(k.tol * 2.5)
            elif k.step < MAX_LAYER_STEP:
                k.thin_layers(k.step * 2)
            else:
                break
            squeezed = True
        if k.points > limit:
            dropped.add(kind)
            k.clear()
            squeezed = True

    def store(path):
        tl, kind, li, oi, pts = path
        if kind in dropped:
            return
        kept[kind].add(tl, li, oi, pts)
        if bounded:
            # Applied as the file goes by: a kind may hold WORK_FACTOR times its budget while it reads (its top surfaces, which are
            # all or nothing, only their budget), then is squeezed.
            budget = {
                "wall": MAX_WALL_POINTS, "fill": MAX_FILL_POINTS, "support": MAX_SUPPORT_POINTS,
                "tower": MAX_TOWER_POINTS
            }[kind]
            limit = budget if kind == "fill" else budget * WORK_FACTOR
            if kept[kind].points > limit:
                squeeze(kind, limit)

    def layer_index(z):
        key = round(z, 2)
        idx = layer_of.get(key)
        if idx is None:
            idx = layer_of[key] = len(layer_z)
            layer_z.append(key)
        return idx

    for raw in lines:
        line_no += 1
        offset += (len(raw) if raw.isascii() else len(raw.encode("utf-8", "surrogateescape"))) + 1
        if progress is not None and line_no % 20000 == 0:
            progress(offset)
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith(";"):
            low = stripped[1:].strip()
            head = low[:8].upper()
            if head.startswith("TYPE:") or head.startswith("FEATURE:"):
                feature = low.split(":", 1)[1].strip()
                any_tags = True
                current = None
            elif low.startswith(colour_runs.SWAP_NOTE):
                # The line Deja Vu1 writes above a hand-swap pause says what to swap
                swap_note = low
            continue
        cmd, params, _line = gcode_tools.klipper_command(raw)
        if not cmd:
            continue
        if cmd in ("EXCLUDE_OBJECT_START", "EXCLUDE_OBJECT_END"):
            name = gcode_tools._extended(raw.split(";", 1)[0]).get("NAME", "").upper()[:120]
            if cmd == "EXCLUDE_OBJECT_END" or not name:
                obj = -1
            else:
                if name not in objects and len(objects) < gcode_tools.MAX_OBJECTS:
                    objects.append(name)
                obj = objects.index(name) if name in objects else -1
            current = None
            continue
        if cmd in ("G0", "G1", "G2", "G3"):
            f = gcode_tools._num(params.get("F"))
            if f is not None and f > 0:
                feed = f / 60.0
            end = dict(pos)
            for axis in ("X", "Y", "Z"):
                v = gcode_tools._num(params.get(axis))
                if v is not None:
                    end[axis] = v if absolute_xyz else pos[axis] + v
            e = gcode_tools._num(params.get("E"))
            extruding = False
            de = 0.0
            if e is not None:
                de = (e - pos["E"]) if absolute_e else e
                extruding = de > 1e-6
                end["E"] = e if absolute_e else pos["E"]
            moved = (end["X"] != pos["X"]) or (end["Y"] != pos["Y"])
            arc = None
            if cmd in ("G2", "G3") and moved:
                i = gcode_tools._num(params.get("I")) or 0.0
                j = gcode_tools._num(params.get("J")) or 0.0
                arc = gcode_tools._arc_points(pos, end, i, j, cmd == "G2")
                dist = gcode_tools._path_length(pos, arc)
            else:
                dist = math.sqrt((end["X"] - pos["X"])**2 + (end["Y"] - pos["Y"])**2
                                 + (end["Z"] - pos["Z"])**2)
            if dist < 1e-9:
                dist = abs(de)
            t0 = t
            t += dist / feed if feed > 0 else 0.0
            if extruding and moved:
                if first_extrusion is None:
                    first_extrusion = t0
                if runs and t0 - runs[-1][1] < run_pause:
                    runs[-1][1] = t
                else:
                    runs.append([t0, t])
                    if (bounded and len(runs) > RUN_MERGE_FACTOR * MAX_EXTRUSION_RUNS
                            and run_pause < 60):
                        run_pause *= 2
                        runs = _merge_runs(runs, run_pause)
                kind = _feature_kind(feature)
                keep = kind if any_tags else "wall"
                last_layer = layer_index(end["Z"])
                if kind != "tower":
                    tally = used.setdefault(last_layer, {})
                    tally[tool] = tally.get(tool, 0.0) + de
                if keep:
                    if arc:
                        n = len(arc)
                        pts = [(p[0], p[1], t0 + (t - t0) * (k + 1) / n) for k, p in enumerate(arc)]
                    else:
                        pts = [(end["X"], end["Y"], t)]
                    li = last_layer
                    if (current is None or current[0] != tool or current[1] != keep
                            or current[2] != li or current[3] != obj
                            or current[4][-1][:2] != (pos["X"], pos["Y"])):
                        if open_path is not None:
                            store(open_path)
                        current = open_path = [tool, keep, li, obj, [(pos["X"], pos["Y"], t0)]]
                    current[4].extend(pts)
                else:
                    current = None
            elif moved or end["Z"] != pos["Z"]:
                current = None
            if moved or end["Z"] != pos["Z"]:
                track.add(offset, t, end["X"], end["Y"], end["Z"], keep=end["Z"] != pos["Z"])
            pos = end
        elif cmd == "G4":
            p_ms = gcode_tools._num(params.get("P"))
            s_s = gcode_tools._num(params.get("S"))
            t += (p_ms or 0.0) / 1000.0 + (s_s or 0.0)
        elif cmd == "G90":
            absolute_xyz = True
        elif cmd == "G91":
            absolute_xyz = False
        elif cmd == "M82":
            absolute_e = True
        elif cmd == "M83":
            absolute_e = False
        elif cmd == "G92":
            v = gcode_tools._num(params.get("E"))
            if v is not None:
                pos["E"] = v
        elif cmd in colour_runs.PAUSE_COMMANDS:
            if len(pauses) < 100:
                pauses.append([cmd, last_layer, line_no, swap_note, offset, t])
            swap_note = None
        elif len(cmd) >= 2 and cmd[0] == "T" and cmd[1:].isdigit():
            n = int(cmd[1:])
            if n in gcode_tools.VALID_TOOLS:
                if n != tool:
                    tool_changes += 1
                tool = n
                current = None
                tool_marks.append([offset, round(t * 1000), n])
                track.add(offset, t, pos["X"], pos["Y"], pos["Z"], keep=True)

    if open_path is not None:
        store(open_path)

    # Heights, in the order the layers rise (a few files print a lower
    # height after a higher one, for example a second object; sort them).
    order = sorted(range(len(layer_z)), key=lambda i: layer_z[i])
    remap = {old: new for new, old in enumerate(order)}
    zs = [layer_z[i] for i in order]
    layers = [{"z": z, "h": round(z - (zs[k - 1] if k else 0.0), 3) or 0.2}
              for k, z in enumerate(zs)]

    result = {
        "layers": layers, "tools": {}, "objects": objects, "tagged": any_tags, "simplified": False
    }
    result["colour"] = colour_runs.summarise(
        zs, {remap[i]: tally for i, tally in used.items()},
        # byte: where in the file the printer reaches it (Klipper's file_position); at_s: the file's own seconds to it.
        [
            dict(
                {
                    "command": c, "after_layer": remap[i] + 1 if i >= 0 else 0, "line": n,
                    "byte": b, "at_s": round(ts, 1)
                }, **colour_runs.swap_fields(note)) for c, i, n, note, b, ts in pauses
        ], tool_changes)
    budgets = {
        "wall": MAX_WALL_POINTS, "fill": MAX_FILL_POINTS, "support": MAX_SUPPORT_POINTS,
        "tower": MAX_TOWER_POINTS
    }
    # A wall keeps its fine tolerance, every other kind is allowed twice as much. Over its budget a wall, a support and a tower are
    # thinned further (up to four times); top surfaces are all or nothing.
    tols = {kind: max(base_tols[kind], kept[kind].tol or 0.0) for kind in budgets}
    left_out = set(dropped)
    if bounded:
        # Squeeze each kind to its budget while it is still flat arrays. The loop below turns every point into Python numbers
        # (about a hundred bytes a point), and a kind that held eight times its budget would cost that briefly. The rules are
        # the loop's own: top surfaces are all or nothing, and a kind still over at the loosest tolerance is left out.
        for kind in kept:
            if kind not in dropped and kept[kind].points > budgets[kind]:
                squeeze(kind, budgets[kind])
        left_out = set(dropped)
        tols = {kind: max(base_tols[kind], kept[kind].tol or 0.0) for kind in budgets}
    for attempt in range(5):
        counts = {kind: 0 for kind in budgets}
        tools = {}
        for kind in budgets:
            if kind in left_out:
                continue
            store_k = kept[kind]
            key = _KEYS[kind]
            for tl, li, oi, pts in store_k.paths():
                # A path already thinned this far (a bounded read does it as the path arrives) is not thinned again.
                thin = (pts if store_k.tol is not None and tols[kind] <= store_k.tol else _thin(
                    pts, tols[kind]))
                if len(thin) < 2:
                    continue
                counts[kind] += len(thin)
                entry = tools.setdefault(f"T{tl}",
                                         {"walls": [], "fill": [], "walls_t": [], "fill_t": []})
                # [layer, object, x0, y0, then each next point as a step from the one before]
                flat = [remap[li], oi]
                times = []
                px = py = pt = 0
                for x, y, tt in thin:
                    ix, iy, it = int(round(x * _UNIT)), int(round(y * _UNIT)), int(round(tt * 1000))
                    flat.append(ix - px)
                    flat.append(iy - py)
                    times.append(it - pt)
                    px, py, pt = ix, iy, it
                entry.setdefault(key, []).append(flat)
                entry.setdefault(key + "_t", []).append(times)
        over = [kind for kind in budgets if counts[kind] > budgets[kind]]
        if not over:
            break
        result["simplified"] = True
        for kind in over:
            if kind == "fill" or attempt >= 3:
                # thinning would not save it: leave this kind out whole
                left_out.add(kind)
            else:
                tols[kind] *= 2.5
        if attempt == 4:                       # the last pass only counts what is left
            break
    for kind in left_out:
        counts[kind] = 0
    for entry in tools.values():
        for kind in left_out:
            if kind in ("wall", "fill"):
                entry[_KEYS[kind]] = []
                entry[_KEYS[kind] + "_t"] = []
            else:
                entry.pop(_KEYS[kind], None)
                entry.pop(_KEYS[kind] + "_t", None)
    if squeezed:
        result["simplified"] = True
    result["tools"] = dict(sorted(tools.items()))
    result["points"] = sum(counts.values())
    result["kinds"] = {kind: n for kind, n in counts.items() if n}
    result["unit_mm"] = 1.0 / _UNIT

    flat = []
    pb = pt = px = py = pz = 0
    for byte, tt, x, y, z, _keep in track.rows:
        ib, it = byte, int(round(tt * 1000))
        ix, iy, iz = int(round(x * _UNIT)), int(round(y * _UNIT)), int(round(z * _UNIT))
        flat += [ib - pb, it - pt, ix - px, iy - py, iz - pz]
        pb, pt, px, py, pz = ib, it, ix, iy, iz
    result["timeline"] = {
        "bytes": max(0, offset - 1), "seconds": round(t, 2), "track": flat,
        "keyframes": len(track.rows), "step_s": track.step, "tools": tool_marks,
        "first_extrusion_s": round(first_extrusion, 2) if first_extrusion is not None else None,
        "extrusion": _extrusion_runs(runs), "nominal": True
    }
    return result


def _cached(key, make):
    with _cache_lock:
        hit = _cache.get(key)
    if hit is not None:
        return hit
    value = make()
    with _cache_lock:
        _cache[key] = value
        _cache_order.append(key)
        while len(_cache_order) > _CACHE_KEEP:
            _cache.pop(_cache_order.pop(0), None)
    return value


def _colours(text):
    meta = gcode_tools.parse_metadata(text)
    out = []
    for c in meta.get("filament_colours") or []:
        c = str(c).strip()
        out.append(c[:7] if gcode_tools._HEX_COLOUR.fullmatch(c) else None)
    return out


def for_file(name, text, source, version):
    """The preview of one file's text, remembered per file version."""
    def make():
        data = build(text)
        data["file_colours"] = _colours(text)
        return data
    data = _cached((source, name, version), make)
    return {**data, "file": name, "source": source}


def for_stream(name, chunks, source, version, progress=None):
    """
    The preview of a file that arrives as pieces of bytes, read with bounded memory (build_lines with bounded=True): the file is
    never held whole. Remembered per file version like for_file. The only metadata kept is the colour lines.
    """
    def make():
        colour_lines = []

        def lines():
            for raw in _lines_from_chunks(chunks):
                if (raw[:1] == ";" and "=" in raw and len(colour_lines) < 40
                        and "colo" in raw[:40].lower()):
                    colour_lines.append(raw)
                yield raw

        data = build_lines(lines(), bounded=True, progress=progress)
        data["file_colours"] = _colours("\n".join(colour_lines))
        return data
    # A file whose version the printer did not give is never remembered: the same name may be a different file next time.
    data = make() if version == (None, None) else _cached((source, name, version), make)
    return {**data, "file": name, "source": source}


def cached(source, name, version):
    """The remembered preview of one file version, or None."""
    with _cache_lock:
        hit = _cache.get((source, name, version))
    return {**hit, "file": name, "source": source} if hit is not None else None


def _library_text(name):
    # surrogateescape keeps every byte, so line offsets match the printer's file_position exactly.
    import file_library
    if file_library.kind_of(name) != "gcode":
        raise ValueError("Only G-code files can be opened as text")
    return file_library.read_bytes(name).decode("utf-8", "surrogateescape")


def for_library(name, allow_sample=False):
    """The preview of a file in Files (or, when allowed, a built-in sample): a replay draws an ended print from it."""
    import os
    import file_library
    import sample_files
    try:
        path = file_library._path(name)
        st = os.stat(path)
        return {
            **for_file(name, _library_text(name), "library", (st.st_size, st.st_mtime_ns)),
            "file": name,
        }
    except (ValueError, OSError, LookupError):
        pass
    if (allow_sample and str(name).lower().endswith(".gcode")
            and (name in sample_files.SAMPLES or name in sample_files.LEGACY)):
        text = sample_files.build(name).decode("utf-8")
        return {**for_file(name, text, "sample", len(text)), "file": name}
    return {"file": name, "reason": f"{name} isn't in Files any more, so its layers can't be drawn"}


def colours(name):
    """The colours a library file (or a built-in sample) prints, by layer, and what to say about them (colour_runs).

    A separate, lighter answer for Confirm Print: it shares the preview's cache, so a file read once for the twin is not read again.
    """
    got = for_library(str(name or ""), allow_sample=True)
    if got.get("reason") or not got.get("colour"):
        return {
            "file": got.get("file", name), "reason": got.get("reason")
            or "No colours could be read from this file"
        }
    return {"file": got["file"], "colour": got["colour"], "words": colour_runs.words(got["colour"])}


def for_current(file=None):
    """
    The preview of whatever the selected printer is printing now.

    A simulated printer may be asked about one of the built-in sample files by name (file=): that is how the
    online demo's recorder keeps the layers of every sample, so a print a visitor starts there is drawn from
    its own G-code. A real printer ignores the name: its own file is always the one on its plate.
    """
    import file_library
    import mock_moonraker
    import sample_files

    printer_id = mock_moonraker.selected_printer_id()
    if file and not mock_moonraker.is_real(printer_id) and str(file).lower().endswith(".gcode") \
            and (file in sample_files.SAMPLES or file in sample_files.LEGACY):
        text = sample_files.build(file).decode("utf-8")
        return for_file(file, text, "sample", len(text))
    state = mock_moonraker.get_printer_state()
    name = state.get("current_file")
    if not name or state.get("state") not in ("printing", "paused", "complete"):
        return {"file": None, "reason": "Nothing is printing"}

    if mock_moonraker.is_real(printer_id):
        try:
            source = f"printer:{printer_id}"
            try:
                version = mock_moonraker.gcode_version(name)
            except (mock_moonraker.PrinterCommandError, ValueError):
                # The printer hasn't indexed the file (yet): a big file takes a while to read after it
                # arrives. Its bytes can still be downloaded, so the layers don't wait for the index.
                version = (None, None)
            with _cache_lock:
                hit = _cache.get((source, name, version))
            if hit is not None and version != (None, None):
                print_eta.remember(printer_id, name, hit)
                return {**hit, "file": name, "source": source}
            size = (version[0]
                    if isinstance(version[0], int) and not isinstance(version[0], bool) else None)
            if size is None or size > INLINE_FILE_BYTES:
                # A big file (or one whose size the printer did not say) is read in pieces by a background job, which reports
                # its progress until the layers are ready (preview_reader.py); the browser keeps asking.
                import preview_reader
                return preview_reader.answer(printer_id, name, version, size)
            data = mock_moonraker.fetch_gcode(name, INLINE_FILE_BYTES * 2)
            out = for_file(name, data.decode("utf-8", "surrogateescape"), source, version)
            # the time-left estimate follows the file's own time, not just its bytes
            print_eta.remember(printer_id, name, out)
            return out
        except (mock_moonraker.PrinterCommandError, OSError, ValueError) as exc:
            reason = str(exc)
        try:
            path = file_library._path(name)
            st = __import__("os").stat(path)
            out = for_file(name, _library_text(name), "library", (st.st_size, st.st_mtime_ns))
            if mock_moonraker.is_real(printer_id):
                print_eta.remember(printer_id, name, out)
            out["note"] = (
                "Drawn from this dashboard's copy of the file: the printer's own copy could "
                f"not be read ({reason})")
            return out
        except (ValueError, OSError, LookupError):
            # The printer may answer in a moment (it was busy, or still reading the file): say when to ask again.
            return {
                "file": name, "reason": f"The printer's copy of {name} could not be read: {reason}",
                "retry_s": RETRY_SECONDS
            }

    try:
        path = file_library._path(name)
        st = __import__("os").stat(path)
        return for_file(name, _library_text(name), "library", (st.st_size, st.st_mtime_ns))
    except (ValueError, OSError, LookupError):
        pass
    if name in sample_files.SAMPLES or name in sample_files.LEGACY:
        if name.lower().endswith(".gcode"):
            text = sample_files.build(name).decode("utf-8")
            return for_file(name, text, "sample", len(text))
    return {
        "file": name, "reason": f"{name} isn't in the file library, so its layers can't be drawn"
    }

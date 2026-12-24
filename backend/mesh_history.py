"""
mesh_history.py
===============

The printer's bed mesh, kept with dates, read in words and compared with the
last one.

A mesh is the printer's own measurement of how flat the bed is: a grid of
heights (Klipper's ``bed_mesh`` ``probed_matrix``). Higher number, higher bed.
Row 0 is the lowest Y (the front of a printer set up the usual Klipper way) and
each row's first value is the lowest X (the left), as Klipper builds it.

What this module does, and where the words come from:

* **Figures** are the ones Klipper's own mesh analysis lists (the lowest and
  highest height, the mean, the standard deviation) and, between two meshes of
  the same shape, the change at each point (smallest, largest, mean, standard
  deviation, largest absolute, mean absolute).
* **The shape in words** is arithmetic, not a judgement: the heights are fitted
  with five simple shapes (a slope left to right, a slope front to back, a bowl
  or dome across, a bowl or dome front to back, and a twist between opposite
  corners). On an even grid those five shapes do not overlap, so the share of the
  variation each one explains adds up exactly. What none of them explains is the
  rest (bumps and dips).
* **The one thing to do** uses a single published reference: Klipper's Bed Mesh
  guide says a printer that can probe its whole bed normally reaches a maximum
  variance of one layer height or less. It adds Snapmaker's wiki page on a
  severely tilted heated bed (the three guide blocks) when the spread is larger and
  mostly a tilt. No other limit is invented.

Stored per printer in <data>/mesh_history.<printer>.json. Entries from a
simulated printer carry ``demo`` and are listed only in demo mode, so they never
mix with a real printer's history. Nothing here deletes a file other than its
own record, and nothing sends anything anywhere.
"""

import math
import os
import threading
import time
import uuid

import mock_moonraker
import storage

_DATA_DIR = storage.DATA_DIR
_lock = threading.Lock()

MAX_KEPT = 30            # per printer, real and demo apart; the oldest go first
MAX_POINTS = 40          # one side of a mesh, as printer_extras._matrix allows
SAME = 0.00006           # two heights this close (a mesh is rounded to 0.0001) are the same point
PART_SHARE = 0.10        # a part under a tenth of the variation is left out of the sentence
LAYERS = (0.04, 0.6)     # the layer heights the advice accepts, in mm
DEFAULT_LAYER = 0.2

KLIPPER_GUIDE = "https://www.klipper3d.org/Bed_Mesh.html"
TILT_GUIDE = "https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/severely_tilted_heated_bed"
SOURCES = {
    "layer": {"label": "Klipper's Bed Mesh guide", "url": KLIPPER_GUIDE},
    "tilt": {"label": "Snapmaker's wiki: severely tilted heated bed", "url": TILT_GUIDE},
}

SOURCE_WORDS = {
    "measured": "Measured with Deja Vu1",
    "kept": "Kept by you",
    "seen": "First seen by Deja Vu1",
}


# ---------------------------------------------------------------------------
# Reading a mesh
# ---------------------------------------------------------------------------

def _grid(mesh):
    """The heights as a list of equal rows of numbers, or None."""
    probed = (mesh or {}).get("probed") if isinstance(mesh, dict) else None
    if not isinstance(probed, list) or not probed or len(probed) > MAX_POINTS:
        return None
    rows = []
    for row in probed:
        if not isinstance(row, (list, tuple)) or not row or len(row) > MAX_POINTS:
            return None
        try:
            values = [float(v) for v in row]
        except (TypeError, ValueError):
            return None
        if any(v != v or abs(v) == float("inf") for v in values):
            return None
        rows.append(values)
    return rows if len({len(r) for r in rows}) == 1 else None


def _area(mesh):
    """(min_x, min_y, max_x, max_y) in bed millimetres, or None when the printer did not say."""
    lo, hi = (mesh or {}).get("mesh_min"), (mesh or {}).get("mesh_max")
    try:
        if (isinstance(lo, (list, tuple)) and isinstance(hi, (list, tuple)) and len(lo) == 2
                and len(hi) == 2):
            return float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])
    except (TypeError, ValueError):
        pass
    return None


def _unit(i, count):
    """A position along one side of the grid, -1 at the first point and +1 at the last."""
    return (2.0 * i / (count - 1) - 1.0) if count > 1 else 0.0


_WHERE = {
    ("front", "left"): "at the front left", ("front", "right"): "at the front right",
    ("back", "left"): "at the back left", ("back", "right"): "at the back right",
    ("front", ""): "at the front", ("back", ""): "at the back",
    ("", "left"): "on the left", ("", "right"): "on the right", ("", ""): "in the middle",
}


def where(r, c, rows, cols):
    """In words, where on the bed a grid point sits (front is row 0, left is column 0). Each phrase is a whole text."""
    v, u = _unit(r, rows), _unit(c, cols)
    v_side = "front" if v < -1 / 3 else "back" if v > 1 / 3 else ""
    u_side = "left" if u < -1 / 3 else "right" if u > 1 / 3 else ""
    return _WHERE[(v_side, u_side)]


def _spot(r, c, rows, cols, area, z):
    out = {"row": r, "col": c, "z": round(z, 4), "where": where(r, c, rows, cols)}
    if area:
        min_x, min_y, max_x, max_y = area
        out["x"] = (
            round(min_x + (max_x - min_x) * c / (cols - 1), 1) if cols > 1 else round(min_x, 1)
        )
        out["y"] = (
            round(min_y + (max_y - min_y) * r / (rows - 1), 1) if rows > 1 else round(min_y, 1)
        )
    return out


def _coords(spot):
    """The point's place on the bed as a sentence of its own, or nothing when the mesh has no area."""
    if "x" in spot:
        return [f"That point is at X {spot['x']:g}, Y {spot['y']:g} mm."]
    return []


def _r(value, places=4):
    return round(value, places) + 0.0      # + 0.0 turns -0.0 into 0.0


def _mm(value):
    return f"{abs(value):.3f} mm"


def _regressors(rows, cols):
    """The five simple shapes over the grid, each with mean zero; on an even grid they are all at right angles."""
    us = [_unit(c, cols) for c in range(cols)]
    vs = [_unit(r, rows) for r in range(rows)]
    mean_uu = sum(u * u for u in us) / cols
    mean_vv = sum(v * v for v in vs) / rows
    return {
        "u": [[u for u in us] for _ in vs],
        "v": [[v for _ in us] for v in vs],
        "uu": [[u * u - mean_uu for u in us] for _ in vs],
        "vv": [[v * v - mean_vv for _ in us] for v in vs],
        "uv": [[u * v for u in us] for v in vs],
    }


def decompose(grid):
    """
    Split the heights into the five shapes. Returns the coefficients (millimetres, over the whole
    side of the mesh), the sum of squares each one explains and what is left over.
    """
    rows, cols = len(grid), len(grid[0])
    flat = [v for row in grid for v in row]
    mean = sum(flat) / len(flat)
    centred = [[v - mean for v in row] for row in grid]
    total = sum(v * v for row in centred for v in row)
    parts = {}
    for key, shape in _regressors(rows, cols).items():
        norm = sum(s * s for row in shape for s in row)
        if norm < 1e-9:
            # a side with one or two points has no bowl to fit
            continue
        coef = sum(centred[r][c] * shape[r][c] for r in range(rows) for c in range(cols)) / norm
        parts[key] = {"coef": coef, "ss": coef * coef * norm}
    shapes = _regressors(rows, cols)
    left = [[centred[r][c] - sum(p["coef"] * shapes[k][r][c] for k, p in parts.items())
             for c in range(cols)] for r in range(rows)]
    return {"mean": mean, "total": total, "parts": parts, "left": left}


def _share(parts, keys, total):
    return sum(parts[k]["ss"] for k in keys if k in parts) / total if total > 1e-12 else 0.0


def analyse(mesh):
    """The figures and the shape in words for one mesh, or None when it has no heights."""
    grid = _grid(mesh)
    if grid is None:
        return None
    rows, cols = len(grid), len(grid[0])
    area = _area(mesh)
    flat = [v for row in grid for v in row]
    n = len(flat)
    mean = sum(flat) / n
    std = math.sqrt(sum((v - mean) ** 2 for v in flat) / n)
    low = min(flat)
    high = max(flat)
    low_at = next((r, c) for r in range(rows) for c in range(cols) if grid[r][c] == low)
    high_at = next((r, c) for r in range(rows) for c in range(cols) if grid[r][c] == high)
    out = {
        "rows": rows,
        "cols": cols,
        "points": n,
        "lowest": round(low, 4),
        "highest": round(high, 4),
        "range": round(high - low, 4),
        "mean": round(mean, 4),
        "std": round(std, 4),
        "low_at": _spot(low_at[0], low_at[1], rows, cols, area, low),
        "high_at": _spot(high_at[0], high_at[1], rows, cols, area, high),
        "area": [round(v, 2) for v in area] if area else None,
    }
    dec = decompose(grid)
    parts, total = dec["parts"], dec["total"]
    shares = {
        "tilt": _share(parts, ("u", "v"), total),
        "curve": _share(parts, ("uu", "vv"), total),
        "twist": _share(parts, ("uv",), total),
    }
    shares["rest"] = (max(0.0, 1.0 - shares["tilt"] - shares["curve"]
                          - shares["twist"]) if total > 1e-12 else 0.0)
    out["shares"] = {k: round(v, 4) for k, v in shares.items()}
    shape = {}
    if "u" in parts or "v" in parts:
        shape["tilt"] = {"x_rise": _r(2 * parts["u"]["coef"]) if "u" in parts else 0.0,
                         "y_rise": _r(2 * parts["v"]["coef"]) if "v" in parts else 0.0}
    if "uu" in parts or "vv" in parts:
        sides = {k: _r(parts[k]["coef"]) for k in ("uu", "vv") if k in parts}
        signs = {1 if v > 0 else -1 for v in sides.values() if v != 0}
        kind = ("bowl" if signs == {1} else
                "dome" if signs == {-1} else "saddle" if len(signs) == 2 else "flat")
        shape["curve"] = {"x_edges": sides.get("uu"), "y_edges": sides.get("vv"), "kind": kind}
    if "uv" in parts:
        shape["twist"] = {"corners": _r(2 * parts["uv"]["coef"])}
    left = dec["left"]
    big = max(((abs(left[r][c]), r, c) for r in range(rows) for c in range(cols)),
              default=(0.0, 0, 0))
    if big[0] > 0:
        shape["rest"] = {"biggest": _spot(big[1], big[2], rows, cols, area, left[big[1]][big[2]])}
    out["shape"] = shape
    out["main"] = max(shares, key=lambda k: shares[k]) if total > 1e-12 else "flat"
    out["words"] = _shape_words(out, total <= 1e-12)
    return out


# Each sentence below is written out whole, so a translation can replace it as one text.
_LEAD = {
    ("most", "tilt"): "Most of the variation ({0} per cent) is a tilt.",
    ("most", "curve"): "Most of the variation ({0} per cent) is a curve across the bed.",
    ("most", "twist"): "Most of the variation ({0} per cent) is a twist between opposite corners.",
    ("most", "rest"): "Most of the variation ({0} per cent) is small bumps and dips that no simple "
                      "shape explains.",
    ("largest", "tilt"): "The largest part of the variation ({0} per cent) is a tilt.",
    ("largest", "curve"): "The largest part of the variation ({0} per cent) is a curve across the "
                          "bed.",
    ("largest", "twist"): "The largest part of the variation ({0} per cent) is a twist between "
                          "opposite corners.",
    ("largest", "rest"): "The largest part of the variation ({0} per cent) is small bumps and dips "
                         "that no simple shape explains.",
}
_SMALL = {
    "tilt": "Too small to name: tilt, {0} per cent.",
    "curve": "Too small to name: curve, {0} per cent.",
    "twist": "Too small to name: twist, {0} per cent.",
    "rest": "Too small to name: bumps and dips, {0} per cent.",
}
_CURVE_NAMES = {"bowl": "Bowl", "dome": "Dome", "saddle": "Saddle", "flat": "Curve"}


def _shape_words(a, flat):
    if flat:
        return ["Every point measured the same height."]
    shares, shape = a["shares"], a["shape"]
    order = [
        k for k in sorted(shares, key=lambda k: -shares[k])
        if shares[k] >= PART_SHARE and k in shape
    ]
    words = []
    if order:
        first = order[0]
        lead = "most" if shares[first] >= 0.5 else "largest"
        words.append(_LEAD[(lead, first)].format(f"{shares[first] * 100:.0f}"))
    for key in order:
        words.extend(_part_words(key, shape[key], a))
    left = [k for k in shares if shares[k] < PART_SHARE and shares[k] > 0 and k in shape]
    if left and order:
        words.extend(_SMALL[k].format(f"{shares[k] * 100:.0f}") for k in left)
    return words


def _part_words(key, part, a):
    """The sentences for one part of the shape, one fact to a sentence."""
    if key == "tilt":
        rise_x, rise_y = part["x_rise"], part["y_rise"]
        out = []
        if a["rows"] > 1:
            out.append("Tilt: the back is {0} higher than the front.".format(_mm(rise_y)) if rise_y
                       >= 0 else "Tilt: the back is {0} lower than the front.".format(_mm(rise_y)))
        if a["cols"] > 1:
            out.append("Tilt: the right is {0} higher than the left.".format(_mm(rise_x)) if rise_x
                       >= 0 else "Tilt: the right is {0} lower than the left.".format(_mm(rise_x)))
        return out
    if key == "curve":
        x_edges, y_edges, kind = part["x_edges"], part["y_edges"], part["kind"]
        label = _CURVE_NAMES[kind]
        out = []
        if x_edges is not None:
            out.append(
                "{0}: the left and right edges sit {1} above the middle.".format(
                    label, _mm(x_edges)
                )
                if x_edges >= 0
                else "{0}: the left and right edges sit {1} below the middle.".format(
                    label, _mm(x_edges)
                )
            )
        if y_edges is not None:
            out.append(
                "{0}: the front and back edges sit {1} above the middle.".format(
                    label, _mm(y_edges)
                )
                if y_edges >= 0
                else "{0}: the front and back edges sit {1} below the middle.".format(
                    label, _mm(y_edges)
                )
            )
        return out
    if key == "twist":
        c = part["corners"]
        pair = "front left and back right" if c >= 0 else "front right and back left"
        return ["Twist: the {0} corners sit {1} higher than the other two.".format(pair, _mm(c))]
    spot = part["biggest"]
    if spot["z"] >= 0:
        line = "Bumps and dips: the biggest is {0}, {1} above the smooth shape.".format(
            spot["where"], _mm(spot["z"]))
    else:
        line = "Bumps and dips: the biggest is {0}, {1} below the smooth shape.".format(
            spot["where"], _mm(spot["z"]))
    return [line] + _coords(spot)


# ---------------------------------------------------------------------------
# Comparing two meshes
# ---------------------------------------------------------------------------

def same_shape(older, newer):
    a, b = _grid(older), _grid(newer)
    if a is None or b is None or len(a) != len(b) or len(a[0]) != len(b[0]):
        return False
    area_a, area_b = _area(older), _area(newer)
    if area_a and area_b:
        return all(abs(x - y) <= 0.01 for x, y in zip(area_a, area_b))
    return True


def compare(older, newer):
    """How the newer mesh differs from the older one, in figures and words; None when either has no heights."""
    a, b = _grid(older), _grid(newer)
    if a is None or b is None:
        return None
    a_out, b_out = analyse(older), analyse(newer)
    out = {"range_before": a_out["range"], "range_after": b_out["range"], "comparable": False}
    if not same_shape(older, newer):
        out["words"] = [
            "These two cover a different area or have a different number of points, so they can't "
            f"be compared point by point. The spread went from {a_out['range']:.3f} mm to "
            f"{b_out['range']:.3f} mm."
        ]
        return out
    rows, cols = len(a), len(a[0])
    area = _area(newer)
    delta = [[b[r][c] - a[r][c] for c in range(cols)] for r in range(rows)]
    flat = [v for row in delta for v in row]
    n = len(flat)
    mean = sum(flat) / n
    var = sum((v - mean) ** 2 for v in flat) / n
    big = max(((abs(delta[r][c]), r, c) for r in range(rows) for c in range(cols)))
    out.update({
        "comparable": True, "smallest": round(min(flat), 4), "largest": round(max(flat), 4),
        "mean": round(mean, 4), "std": round(math.sqrt(var), 4), "abs_max": round(big[0], 4),
        "abs_mean": round(sum(abs(v) for v in flat) / n,
                          4), "biggest": _spot(big[1], big[2], rows, cols, area,
                                               delta[big[1]][big[2]])
    })
    out["shift_share"] = (round(mean * mean / (mean * mean + var), 4) if
                          (mean * mean + var) > 1e-12 else 0.0)
    out["words"] = _compare_words(out)
    return out


def _compare_words(c):
    if c["abs_max"] < SAME:
        return ["No point moved: these two meshes are the same."]
    spot = c["biggest"]
    # The unit stays outside the slot: a slot that holds a space ("0.073 mm") is split at that space when a translation is matched.
    where = ("The biggest change is {0} mm {1}, where the bed now reads higher." if spot["z"] >= 0
             else "The biggest change is {0} mm {1}, where the bed now reads lower.").format(
                 f"{abs(spot['z']):.3f}", spot["where"])
    words = [where] + _coords(spot)
    words.append(
        f"On average a point moved {c['mean']:+.3f} mm, and the points differ from that average by "
        f"{c['std']:.3f} mm (standard deviation).")
    if c["shift_share"] >= 0.5:
        share = f"{c['shift_share'] * 100:.0f}"
        if c["mean"] >= 0:
            words.append(
                f"Most of the difference ({share} per cent) is the whole mesh sitting higher, "
                "not a change of shape.")
        else:
            words.append(
                f"Most of the difference ({share} per cent) is the whole mesh sitting lower, "
                "not a change of shape.")
    words.append(f"The spread went from {c['range_before']:.3f} mm to {c['range_after']:.3f} mm.")
    return words


# ---------------------------------------------------------------------------
# The one thing to do
# ---------------------------------------------------------------------------

def layer_value(value):
    try:
        layer = float(value)
    except (TypeError, ValueError):
        return DEFAULT_LAYER
    return layer if LAYERS[0] <= layer <= LAYERS[1] else DEFAULT_LAYER


def advice(analysis, change=None, layer=DEFAULT_LAYER, kept=0):
    """One next step with where it comes from. `change` is the comparison with the mesh before it, if any."""
    layer = layer_value(layer)
    if analysis is None:
        return {
            "do": "Measure the bed once.",
            "why": "Deja Vu1 keeps each mesh with its date, so the next one has something to be "
                   "compared with.",
            "kind": "measure"
        }
    spread = analysis["range"]
    if spread <= layer:
        return {
            "do": "Nothing to adjust.",
            "why": f"The spread from the lowest to the highest point is {spread:.3f} mm, inside one "
                   f"layer of {layer:g} mm. Klipper's Bed Mesh guide gives a maximum variance of "
                   "one layer height or less as the normal result for a printer that can probe its "
                   "whole bed.",
            "kind": "fine",
            "source": SOURCES["layer"],
        }
    if change and change.get("comparable") and change["abs_max"] > layer:
        return {
            "do": "Measure once more, with the plate clean and seated, to see which of the two is "
                  "right.",
            "why": f"A point moved {change['abs_max']:.3f} mm since the last mesh, more than one "
                   f"{layer:g} mm layer, and the spread is over one layer too.",
            "kind": "again",
            "source": SOURCES["layer"],
        }
    tilt = analysis["shares"].get("tilt", 0.0)
    if tilt >= 0.5:
        return {
            "do": "Measure once more to confirm the tilt, then look at Snapmaker's guide.",
            "why": f"The spread is {spread:.3f} mm, over one {layer:g} mm layer, and most of it "
                   f"({tilt * 100:.0f} per cent) is a tilt. Snapmaker's wiki traces an uneven "
                   "heated bed to height differences between the three guide blocks it hangs from "
                   "and shows the repair, which takes the bed apart, so make sure of the result "
                   "first.",
            "kind": "tilt", "source": SOURCES["tilt"]
        }
    return {
        "do": "Measure once more with the plate clean and seated.",
        "why": f"The spread is {spread:.3f} mm, over one {layer:g} mm layer. If the next mesh "
               "agrees, the shape is the bed's own.",
        "kind": "again",
        "source": SOURCES["layer"],
    }


# ---------------------------------------------------------------------------
# Keeping meshes
# ---------------------------------------------------------------------------

def _path(printer_id):
    safe = "".join(c for c in str(printer_id) if c.isalnum() or c in "-_") or "default"
    return os.path.join(_DATA_DIR, f"mesh_history.{safe}.json")


def _load(printer_id):
    data = storage.load_json(_path(printer_id), [])
    return [e for e in data if isinstance(e, dict) and _grid(e)] if isinstance(data, list) else []


def _same_heights(a, b):
    ga, gb = _grid(a), _grid(b)
    return (ga is not None and gb is not None and len(ga) == len(gb) and len(ga[0]) == len(gb[0])
            and all(abs(x - y) <= SAME for ra, rb in zip(ga, gb) for x, y in zip(ra, rb)))


def keep(printer_id, mesh, source="kept", demo=False, bed_c=None, settle_min=None, now=None):
    """
    Keep a mesh with the date. A mesh already kept (same heights) is not kept twice: its `seen_at` moves up and
    nothing else changes. Returns {"entry": the record, "new": whether it was added}.
    """
    grid = _grid(mesh)
    if grid is None:
        raise ValueError("There is no bed mesh to keep: the printer has none loaded")
    if source not in SOURCE_WORDS:
        raise ValueError("Unknown source for a kept mesh")
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    now = int(now if now is not None else time.time())
    with _lock:
        rows = _load(printer_id)
        for entry in rows:
            if bool(entry.get("demo")) == bool(demo) and _same_heights(entry, mesh):
                entry["seen_at"] = now
                storage.save_json(_path(printer_id), rows)
                return {"entry": entry, "new": False}
        entry = {
            "id": uuid.uuid4().hex[:10], "at": now, "seen_at": now, "source": source,
            "demo": bool(demo), "profile": str(mesh.get("profile") or "")[:40] or None, "probed": [
                [round(v, 4) for v in row] for row in grid
            ], "mesh_min": mesh.get("mesh_min"), "mesh_max": mesh.get("mesh_max"), "bed_c": round(
                float(bed_c), 1) if isinstance(bed_c, (int, float)) and bed_c == bed_c else None,
            "settle_min": settle_min if isinstance(settle_min, (int, float)) else None
        }
        rows.append(entry)
        mine = [e for e in rows if bool(e.get("demo")) == bool(demo)]
        drop = {e["id"] for e in sorted(mine, key=lambda e: e.get("at", 0))[:-MAX_KEPT]}
        rows = [e for e in rows if e.get("id") not in drop]
        storage.save_json(_path(printer_id), rows)
    return {"entry": entry, "new": True}


def forget_printer(printer_id):
    """Delete a removed simulated printer's kept meshes."""
    path = _path(printer_id)
    if os.path.exists(path):
        os.remove(path)


def forget(printer_id, entry_id, demo=False):
    """Remove one kept record. Only the record: the printer's own meshes are never touched."""
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        rows = _load(printer_id)
        kept = [
            e for e in rows
            if not (e.get("id") == str(entry_id) and bool(e.get("demo")) == bool(demo))
        ]
        if len(kept) == len(rows):
            raise ValueError("That mesh is not in the list")
        storage.save_json(_path(printer_id), kept)
    return {"removed": str(entry_id)}


def _view(entry):
    keys = ("id", "at", "seen_at", "source", "profile", "probed", "mesh_min", "mesh_max", "bed_c",
            "settle_min")
    out = {k: entry.get(k) for k in keys}
    out["source_words"] = SOURCE_WORDS.get(entry.get("source"), "Kept")
    return out


def listing(printer_id=None, demo=False, layer=DEFAULT_LAYER, current=None):
    """
    The kept meshes, newest first, each with its figures and its change from the one before. `current` is the
    mesh the printer holds now (or None): the answer says whether it is already kept and what to do next.
    """
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    layer = layer_value(layer)
    rows = sorted((e for e in _load(printer_id) if bool(e.get("demo")) == bool(demo)),
                  key=lambda e: e.get("at", 0))
    entries = []
    for i, entry in enumerate(rows):
        view = _view(entry)
        view["analysis"] = analyse(entry)
        view["change"] = compare(rows[i - 1], entry) if i else None
        entries.append(view)
    entries.reverse()
    held = next((e["id"] for e in entries if current and _same_heights(e, current)), None)
    latest = entries[0] if entries else None
    have_current = bool(current) and _grid(current) is not None
    # What to do rests on the mesh the printer holds now, or on the newest one kept when it holds none.
    if have_current and held is None:
        basis, change = analyse(current), (compare(latest, current) if latest else None)
    elif have_current:
        basis, change = latest_for(entries, held)["analysis"], latest_for(entries, held)["change"]
    else:
        basis, change = (latest["analysis"], latest["change"]) if latest else (None, None)
    now = None
    if have_current:
        now = {
            "profile": str(current.get("profile") or "") or None, "analysis": analyse(current),
            "kept_id": held, "change": change
        }
    return {
        "printer": printer_id, "entries": entries, "kept": len(entries), "max": MAX_KEPT,
        "layer": layer, "current": now, "current_kept": held,
        "advice": advice(basis, change, layer, len(entries)), "demo": bool(demo)
    }


def latest_for(entries, entry_id):
    return next(e for e in entries if e["id"] == entry_id)


def reset():
    """Forget every kept mesh (tests, and a clean start)."""
    for name in os.listdir(_DATA_DIR) if os.path.isdir(_DATA_DIR) else []:
        if name.startswith("mesh_history.") or name.startswith(".mesh_history."):
            os.remove(os.path.join(_DATA_DIR, name))

"""The bench test's benchmark: which spool is this, and would Confirm Print have warned? Pure sums over a bench file.

The checker's job is telling loaded spools apart, so that is what gets scored, with the app's own rules and before and
after the changes the first bench test led to (docs/colour-checker-benchmark.md):

  before  the black reference as recorded, colours compared by straight-line RGB distance (release 0.23.4)
  after   the black reference lowered by the darkest OTHER strands, colours compared by bench_colour.strand_difference

No spool ever corrects or tunes its own reading, and nothing here is fitted to the readings it scores.
"""

import itertools
import math

import bench_colour
import bench_test
import color_check
import colour_prefs
import sensor_calibration

SIZES = (2, 3, 4)          # a U1 holds four spools
# above this many spools the sets of four are too many to walk while a page waits
MAX_TO_ENUMERATE = 30
GROUPS = (("label", "The label names the colour and its maker or a colour meter published it"),
          ("published",
           "Every solid spool with a published colour, named from its label or matched by eye"),
          ("all", "Every spool measured, with estimates and see-through ones"))


def _rgb_distance(measured, wanted):
    return color_check.color_distance(wanted, measured)


RULES = {"before": (False, _rgb_distance), "after": (True, bench_colour.strand_difference)}


def group_of(spool):
    """The strictest group a spool belongs to."""
    solid = spool["source"] in ("maker", "measured", "yours") and not spool.get("see_through")
    if not solid:
        return "all"
    return "label" if spool["name_from"] in ("label", "you") else "published"


def _belongs(spool, group):
    order = [name for name, _ in GROUPS]
    return order.index(group_of(spool)) <= order.index(group)


def runs(data):
    """
    The measurements in sets taken with the same sensor settings, biggest set first. A bench test that stopped to
    change the holder or the light is two runs, and one figure over both would describe neither.
    """
    out = []
    left_out = bench_test.strays(data)
    for entry in data["measurements"]:
        if entry.get("deleted") or not entry.get("readings") or entry["id"] in left_out:
            continue
        settings = entry["readings"][-1]["settings"]
        run = next((r for r in out if sensor_calibration.same_settings(r["settings"], settings)),
                   None)
        if run is None:
            run = {"settings": settings, "entries": []}
            out.append(run)
        run["entries"].append(entry)
    return sorted(out, key=lambda r: -len(r["entries"]))


def readings_of(data, run, rule):
    """[{spool, entry, hex}] for one run under the "before" or "after" rule."""
    corrected = RULES[rule][0]
    by_id = {s["id"]: s for s in bench_test.spools(data)}
    out = []
    for entry in run["entries"]:
        spool = by_id.get(entry["spool"])
        view = spool and bench_test.measurement_view(data, entry, spool, corrected)
        if view and view["hex"]:
            out.append({"spool": spool, "entry": entry, "hex": view["hex"]})
    return out


def told_apart(rows, size, distance):
    """
    Load `size` spools, read each one, and name it as the closest of the colours loaded. Over every possible load of
    the spools measured: how often one spool is named right, and how often the whole load is.
    """
    by_spool = {}
    for row in rows:
        by_spool.setdefault(row["spool"]["id"], []).append(row)
    ids = sorted(by_spool)
    if len(ids) < size:
        return None
    # (spool, measurement index) -> the other spools whose colour is closer to it than its own
    nearer = {}
    for spool_id, mine in by_spool.items():
        for index, row in enumerate(mine):
            own = distance(row["hex"], row["spool"]["hex"])
            nearer[(spool_id, index)] = {
                other for other in ids if other != spool_id
                and distance(row["hex"], by_spool[other][0]["spool"]["hex"]) < own
            }
    loads = math.comb(len(ids) - 1, size - 1)
    shares = []
    for spool_id, mine in by_spool.items():
        right = [
            math.comb(len(ids) - 1 - len(nearer[(spool_id, i)]), size - 1) / loads
            for i in range(len(mine))
        ]
        shares.append(sum(right) / len(right))
    whole = None
    if len(ids) <= MAX_TO_ENUMERATE:
        rivals = {i: set().union(*(nearer[(i, n)] for n in range(len(by_spool[i])))) for i in ids}
        good = sum(1 for load in itertools.combinations(ids, size)
                   if not any(rivals[i].intersection(load) for i in load))
        whole = round(100.0 * good / math.comb(len(ids), size), 1)
    return {
        "size": size, "spools": len(ids), "readings": len(rows), "loads": math.comb(len(ids), size),
        "one": round(100.0 * sum(shares) / len(shares), 1), "whole": whole,
        "chance": round(100.0 / size, 1), "chance_whole": round(100.0 / size**size, 1)
    }


def _verdict(rule, measured, wanted):
    match, close = (colour_prefs.NORMAL
                    if rule == "before" else colour_prefs.READING_TOLERANCES["normal"])
    distance = RULES[rule][1](measured, wanted)
    return "match" if distance <= match else "close" if distance <= close else "mismatch"


def warnings(rows, rule):
    """What Confirm Print would have said of every reading against its own colour and against every other spool's."""
    spools = {row["spool"]["id"]: row["spool"] for row in rows}
    out = {kind: {"match": 0, "close": 0, "mismatch": 0, "tried": 0} for kind in ("right", "wrong")}
    for row in rows:
        for other in spools.values():
            kind = "right" if other["id"] == row["spool"]["id"] else "wrong"
            out[kind][_verdict(rule, row["hex"], other["hex"])] += 1
            out[kind]["tried"] += 1
    return out


def held_out(rows):
    """
    The warning limit put to spools it never saw. For each spool in turn the limit is set from the others alone (the
    smallest whole number that lets every other right reading through), and the one left out is judged by it.
    """
    distance = RULES["after"][1]
    spools = {row["spool"]["id"]: row["spool"] for row in rows}
    own = [(row["spool"]["id"], distance(row["hex"], row["spool"]["hex"])) for row in rows]
    out = {"limits": [], "false_alarms": 0, "right": 0, "caught": 0, "wrong": 0}
    for left_out in sorted(spools):
        limit = math.ceil(max(d for spool_id, d in own if spool_id != left_out))
        out["limits"].append(limit)
        for row in rows:
            if row["spool"]["id"] != left_out:
                continue
            for other in spools.values():
                kind, hit = (("right", "false_alarms") if other["id"] == left_out else
                             ("wrong", "caught"))
                out[kind] += 1
                out[hit] += distance(row["hex"], other["hex"]) > limit
    return out


def lightness_weights(rows, weights=(1.0, 1.5, 2.0, 2.5, 3.0)):
    """[(weight, one spool named right in %)] with four loaded, for other weights than bench_colour.STRAND_LIGHTNESS."""
    def by(weight):
        return lambda seen, wanted: bench_colour.de2000(
            bench_colour.lab(wanted), bench_colour.lab(seen), weight
        )
    return [(weight, told_apart(rows, 4, by(weight))["one"]) for weight in weights]


def score(data):
    """
    The whole benchmark of a bench file: for each run, each group of spools and both rules, the told-apart scores, the
    warnings and the colour difference. {"runs": [...], "strays": [...]}, the main run first.
    """
    out = []
    for run in runs(data):
        groups = {}
        for group, about in GROUPS:
            entry = {"about": about}
            for rule in RULES:
                rows = [r for r in readings_of(data, run, rule) if _belongs(r["spool"], group)]
                per_spool = {}
                for row in rows:
                    per_spool.setdefault(row["spool"]["id"], []).append(
                        bench_colour.compare(row["hex"], row["spool"]["hex"])["de"])
                found = sorted(sum(v) / len(v) for v in per_spool.values())
                entry[rule] = {
                    "spools": len(found),
                    "readings": len(rows),
                    "told_apart": [
                        t for t in (told_apart(rows, n, RULES[rule][1]) for n in SIZES) if t
                    ],
                    "warnings": warnings(rows, rule),
                    "median_de": _middle(found),
                    "mean_de": round(sum(found) / len(found), 1) if found else None,
                    "worst_de": round(found[-1], 1) if found else None,
                }
            groups[group] = entry
        out.append({"settings": run["settings"], "measurements": len(run["entries"]),
                    "readings": sum(len(e["readings"]) for e in run["entries"]),
                    "spools": len({e["spool"] for e in run["entries"]}), "groups": groups})
    left = bench_test.strays(data)
    return {
        "runs": out, "strays": [{
            "id": m["id"], "spool": m["spool"], "shows": left[m["id"]],
            "readings": len(m["readings"])
        } for m in data["measurements"] if m["id"] in left]
    }


def _middle(values):
    if not values:
        return None
    half = len(values) // 2
    return round(values[half] if len(values) % 2 else (values[half - 1] + values[half]) / 2.0, 1)

"""What the bench test says: scores the way AI benchmarks give them, patterns, and the exports.

Accuracy is only scored against colours someone published (a maker's code or an independent meter), never against an
estimate and never for see-through spools, whose colour is whatever is behind them. Every number here comes from the
raw counts in the bench file, so recording a new reference recomputes all of it.
"""

import base64
import csv
import html
import io
import json
import os
import time

import bench_colour
import bench_score
import bench_test

FEATURES = ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "clear", "nir")
BANDS = (("f1", 415), ("f2", 445), ("f3", 480), ("f4", 515), ("f5", 555), ("f6", 590), ("f7", 630),
         ("f8", 680))
# spools with a trusted colour before a learned correction is worth testing: it has eleven
MIN_FOR_CORRECTION = 20
#                          numbers to learn, and on the nine spools of the first bench test it read worse than nothing
RIDGE = 0.01
GROUPS = (("Material", "material"), ("Maker", "brand"), ("Finish", "finish"),
          ("Brightness of the colour", "lightness"), ("Colour family", "hue"), ("See-through",
                                                                                "see_through_word"))


def median(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    half = len(values) // 2
    return round(values[half] if len(values) % 2 else (values[half - 1] + values[half]) / 2.0, 2)


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def _published(spool):
    return spool["source"] in ("maker", "measured", "yours") and not spool.get("see_through")


def _certain(spool):
    return spool["name_from"] in ("label", "you")


def _scored(spool):
    """The fair test: the label names the colour and someone published that colour."""
    return _published(spool) and _certain(spool)


def _vector(ratio):
    return [float(ratio.get(name, 0.0)) for name in FEATURES]


def collect(data):
    """
    Every usable measurement with its spool, colour and band ratios; and every spool. `run` is 0 for the main set of
    measurements, the ones the scores rest on, and 1 or more for those taken with other settings (bench_score.runs).
    A measurement that caught the strand before it is left out (bench_test.strays).
    """
    spools = bench_test.spools(data)
    run_of = {
        entry["id"]: n for n, run in enumerate(bench_score.runs(data)) for entry in run["entries"]
    }
    rows = []
    for spool in spools:
        for entry in data["measurements"]:
            if entry["spool"] != spool["id"] or entry["id"] not in run_of:
                continue
            view = bench_test.measurement_view(data, entry, spool)
            if view["hex"]:
                rows.append({
                    "spool": spool, "view": view, "lab": bench_colour.lab(view["hex"]),
                    "entry": entry, "vector": _vector(view["ratio"]
                                                      or {}), "run": run_of[entry["id"]]
                })
    return spools, rows


def _rank(lab, spools, true_id):
    """Where the true spool stands when every spool's reference colour is ranked by closeness to what was read."""
    order = sorted(spools, key=lambda s: bench_colour.de2000(bench_colour.lab(s["hex"]), lab,
                                                             bench_colour.STRAND_LIGHTNESS))
    ids = [s["id"] for s in order]
    return ids.index(true_id) + 1, order[0]


def _identification(rows, spools, predict=None):
    tried = top1 = top3 = 0
    confused = {}
    for row in rows:
        if not _published(row["spool"]):
            continue
        lab = predict(row) if predict else row["lab"]
        if lab is None:
            continue
        rank, first = _rank(lab, spools, row["spool"]["id"])
        tried += 1
        top1 += rank == 1
        top3 += rank <= 3
        if rank != 1:
            key = (row["spool"]["id"], first["id"])
            confused[key] = confused.get(key, 0) + 1
    return {"tried": tried, "top1": top1, "top3": top3}, confused


def _recognition(rows):
    """Taken out and put back: is the closest other measurement (by the eight bands and clear) the same spool?"""
    counts = {}
    for row in rows:
        counts[row["spool"]["id"]] = counts.get(row["spool"]["id"], 0) + 1
    tried = right = 0
    for row in rows:
        if counts[row["spool"]["id"]] < 2:
            continue
        others = [r for r in rows if r is not row]
        nearest = min(others,
                      key=lambda r: sum((a - b)**2 for a, b in zip(r["vector"], row["vector"])))
        tried += 1
        right += nearest["spool"]["id"] == row["spool"]["id"]
    return {"tried": tried, "right": right}


# -- the learned correction ------------------------------------------------------------------------------------------

def _solve(matrix, values):
    """Gaussian elimination with partial pivoting (small, positive definite systems only)."""
    n = len(values)
    grid = [row[:] + [v] for row, v in zip(matrix, values)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(grid[r][col]))
        grid[col], grid[pivot] = grid[pivot], grid[col]
        if abs(grid[col][col]) < 1e-12:
            raise ValueError("too few different colours")
        for r in range(col + 1, n):
            factor = grid[r][col] / grid[col][col]
            for c in range(col, n + 1):
                grid[r][c] -= factor * grid[col][c]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        out[r] = (grid[r][n] - sum(grid[r][c] * out[c] for c in range(r + 1, n))) / grid[r][r]
    return out


def fit(rows):
    """Ridge regression from the ten band ratios to the reference colour in CIELAB."""
    xs = [r["vector"] for r in rows]
    ys = [bench_colour.lab(r["spool"]["hex"]) for r in rows]
    size = len(xs[0])
    x_mean = [sum(x[i] for x in xs) / len(xs) for i in range(size)]
    y_mean = [sum(y[k] for y in ys) / len(ys) for k in range(3)]
    centred = [[x[i] - x_mean[i] for i in range(size)] for x in xs]
    gram = [[sum(c[i] * c[j]
                 for c in centred) + (RIDGE if i == j else 0.0)
             for j in range(size)]
            for i in range(size)]
    weights = [
        _solve(
            gram, [sum(c[i] * (y[k] - y_mean[k]) for c, y in zip(centred, ys)) for i in range(size)]
        )
        for k in range(3)
    ]
    return lambda vector: tuple(y_mean[k] + sum(w * (v - m)
                                                for w, v, m in zip(weights[k], vector, x_mean))
                                for k in range(3))


def learned(rows):
    """
    Each spool's colour predicted by a correction fitted on every OTHER scored spool, so no spool is ever judged by a
    correction that saw it. None with too few spools.
    """
    scored = [r for r in rows if _scored(r["spool"])]
    held = sorted({r["spool"]["id"] for r in scored})
    if len(held) < MIN_FOR_CORRECTION:
        return None
    out = {}
    for spool_id in held:
        try:
            model = fit([r for r in scored if r["spool"]["id"] != spool_id])
        except ValueError:
            return None
        for row in scored:
            if row["spool"]["id"] == spool_id:
                out[row["entry"]["id"]] = model(row["vector"])
    # The spools that are not scored (a best-match name) take no part in the fitting, so one fit on all the others is
    # still a fit that never saw them.
    model = fit(scored)
    for row in rows:
        if _published(row["spool"]) and not _scored(row["spool"]):
            out[row["entry"]["id"]] = model(row["vector"])
    return out


# -- the summary -----------------------------------------------------------------------------------------------------

def _without_black(data, rows):
    """The same readings coloured with the white reference only, to show what the black one adds."""
    trimmed = dict(data, references=[r for r in data["references"] if r["kind"] != "dark"])
    out = {}
    for row in rows:
        entry = row["entry"]
        colour = bench_test.compute(trimmed, row["view"]["raw"], row["view"]["settings"],
                                    entry["identity"])
        if colour and colour.get("hex"):
            out[entry["id"]] = bench_colour.lab(colour["hex"])
    return out


def _method(name, about, rows, spools, labs):
    """
    One line of the comparison. The colour difference is per spool over the scored spools; the two guesses are over
    the same readings as the headline figures (every spool with a published colour).
    """
    per_spool = {}
    for row in rows:
        if _scored(row["spool"]) and row["entry"]["id"] in labs:
            want = bench_colour.lab(row["spool"]["hex"])
            per_spool.setdefault(row["spool"]["id"],
                                 []).append(bench_colour.de2000(want, labs[row["entry"]["id"]]))
    found = [sum(v) / len(v) for v in per_spool.values()]
    ident, _ = _identification(rows, spools, lambda r: labs.get(r["entry"]["id"]))
    return {
        "name": name, "about": about, "spools": len(found), "median_de": median(found),
        "within6": sum(1 for v in found if v <= 6), "top1": ident["top1"], "top3": ident["top3"],
        "tried": ident["tried"]
    }


def _spool_summary(spool, rows):
    mine = [r for r in rows if r["spool"]["id"] == spool["id"]]
    run = min([r["run"] for r in mine] or [0])
    # a spool measured in the main run is judged by that run alone
    mine = [r for r in mine if r["run"] == run]
    out = {
        key: spool.get(key)
        for key in ("id", "stack", "level", "shot", "brand", "material", "name", "hex", "source",
                    "name_from", "finish", "td", "note", "my_note", "tags")
    }
    out.update(see_through=bool(spool.get("see_through")),
               lightness=bench_colour.lightness_band(spool["hex"]),
               hue=bench_colour.hue_family(spool["hex"]),
               scored=_scored(spool),
               published=_published(spool),
               measurements=len(mine),
               readings=sum(r["view"]["n"] for r in mine),
               measured_hex=None,
               compare=None,
               noise=None,
               repeat=None,
               ratio=None,
               flags={},
               run=run)
    out["see_through_word"] = "see-through" if out["see_through"] else "solid"
    if not mine:
        return out
    lab = tuple(sum(r["lab"][k] for r in mine) / len(mine) for k in range(3))
    out["measured_hex"] = bench_colour.lab_to_hex(lab)
    out["compare"] = bench_colour.compare(out["measured_hex"], spool["hex"])
    out["noise"] = mean([r["view"]["noise"] for r in mine])
    if len(mine) > 1:
        out["repeat"] = round(
            max(bench_colour.de2000(a["lab"], b["lab"]) for a in mine for b in mine if a is not b),
            2)
    out["ratio"] = {name: mean([r["view"]["ratio"].get(name) for r in mine]) for name in FEATURES
                    if any(name in (r["view"]["ratio"] or {}) for r in mine)}
    for row in mine:
        for flag, count in row["view"]["flags"].items():
            out["flags"][flag] = out["flags"].get(flag, 0) + count
    return out


def _accuracy(summaries):
    found = [s["compare"] for s in summaries if s["compare"]]
    return {
        "spools": len(found),
        "median_de": median([c["de"] for c in found]),
        "mean_de": mean([c["de"] for c in found]),
        "median_de_hue_only": median([c["de_hue_only"] for c in found]),
        "within3": sum(1 for c in found if c["de"] <= 3),
        "within6": sum(1 for c in found if c["de"] <= 6),
        "within12": sum(1 for c in found if c["de"] <= 12),
    }


def _groups(summaries):
    out = []
    for title, key in GROUPS:
        rows = {}
        for spool in summaries:
            if spool["compare"]:
                rows.setdefault(str(spool[key]), []).append(spool)
        lines = [{
            "group": name, "spools": len(items),
            "median_de": median([s["compare"]["de"] for s in items if s["source"] != "estimate"
                                 ]), "median_noise": median([s["noise"] for s in items])
        } for name, items in sorted(rows.items())]
        out.append({"title": title, "rows": lines})
    return out


def _name(summaries, spool_id):
    spool = next((s for s in summaries if s["id"] == spool_id), None)
    return "%s %s" % (spool["brand"], spool["name"]) if spool else spool_id


def _patterns(summaries, accuracy, groups, confused, rows, approx, named=None):
    """Plain sentences about what the numbers show, each with the count it rests on."""
    out = []
    scored = [s for s in summaries if s["scored"] and s["compare"]]
    if len(scored) >= 3:
        light = mean([s["compare"]["d_lightness"] for s in scored])
        chroma = mean([s["compare"]["d_chroma"] for s in scored])
        if abs(light) >= 3:
            out.append(
                "Readings come out %s than the published colours by %.1f lightness points on "
                "average (%d spools). The white target and the distance to the filament are the "
                "first things to check." %
                ("lighter" if light > 0 else "darker", abs(light), len(scored)))
        if abs(chroma) >= 4:
            out.append(
                "Colours come out %s than published by %.1f chroma points on average (%d spools)." %
                ("stronger" if chroma > 0 else "greyer (washed out)", abs(chroma), len(scored)))
        if accuracy["median_de"] - accuracy["median_de_hue_only"] >= 3:
            out.append(
                "Much of the difference is brightness, not colour: with brightness left out, the "
                "typical difference falls from %.1f to %.1f." %
                (accuracy["median_de"], accuracy["median_de_hue_only"]))
    for group in groups:
        rows_ = [r for r in group["rows"] if r["spools"] >= 2 and r["median_de"] is not None]
        if len(rows_) < 2:
            continue
        worst, best = (
            max(rows_, key=lambda r: r["median_de"]),
            min(rows_, key=lambda r: r["median_de"]),
        )
        if worst["median_de"] - best["median_de"] >= 4:
            out.append(
                "%s: %s read worst (typical difference %.1f, %d spools), %s best (%.1f, %d spools)."
                % (group["title"], worst["group"], worst["median_de"], worst["spools"],
                   best["group"], best["median_de"], best["spools"]))
    dark = [s["noise"] for s in summaries if s["lightness"] == "dark" and s["noise"] is not None]
    bright = [s["noise"] for s in summaries if s["lightness"] == "light" and s["noise"] is not None]
    if len(dark) >= 2 and len(bright) >= 2 and median(dark) > 1.5 * max(median(bright), 0.1):
        out.append(
            "Dark filaments are less steady: readings vary by %.1f against %.1f for light ones." %
            (median(dark), median(bright)))
    for (truth, read), count in sorted(confused.items(), key=lambda item: -item[1])[:4]:
        out.append("%s was taken for %s (%d time%s)." %
                   (_name(named or summaries, truth), _name(
                       named or summaries, read), count, "" if count == 1 else "s"))
    total = sum(r["view"]["n"] for r in rows)
    flagged = {}
    for row in rows:
        for flag, count in row["view"]["flags"].items():
            flagged[flag] = flagged.get(flag, 0) + count
    if flagged:
        words = ", ".join("%d %s" % (count, flag.replace("_", " "))
                          for flag, count in sorted(flagged.items()))
        out.append("The sensor flagged some of the %d readings (%s). They are all included." %
                   (total, words))
    if approx:
        out.append(
            "%d measurement%s taken at a different brightness from the white reference; those "
            "colours are approximate." % (approx, " was" if approx == 1 else "s were"))
    worst = sorted([s for s in scored if s["compare"]["de"] > 12],
                   key=lambda s: -s["compare"]["de"])[:3]
    for spool in worst:
        remark = " Your note: %s" % spool["my_note"] if spool["my_note"] else ""
        out.append("Furthest off: %s %s (%.1f, read %s instead of %s).%s" %
                   (spool["brand"], spool["name"], spool["compare"]["de"], spool["measured_hex"],
                    spool["hex"], remark))
    return out


def _as_recorded(data, rows):
    """The same readings against the black reference as it was recorded: how release 0.23.4 coloured them."""
    out = {}
    for row in rows:
        colour = bench_test.compute(data, row["view"]["raw"], row["view"]["settings"],
                                    row["entry"]["identity"])
        if colour and colour.get("hex"):
            out[row["entry"]["id"]] = bench_colour.lab(colour["hex"])
    return out


def analyse(data=None):
    data = data or bench_test.load()
    spools, every_row = collect(data)
    rows = [r for r in every_row if r["run"] == 0]
    summaries = [_spool_summary(spool, every_row) for spool in spools]
    main = [s for s in summaries if s["run"] == 0]
    scored = [s for s in main if s["scored"]]
    accuracy = _accuracy(scored)
    everything = _accuracy([s for s in main if s["published"]])
    ident, confused = _identification([r for r in rows if _published(r["spool"])], spools)
    groups = _groups(main)
    methods = []
    if rows:
        current = {r["entry"]["id"]: r["lab"] for r in rows}
        methods.append(
            _method("Deja Vu1 as it is",
                    "The sensor's eight colour bands against your white and black.", rows, spools,
                    current))
        if any(r["kind"] == "dark" and not r.get("deleted") for r in data["references"]):
            methods.append(
                _method("Black as recorded", "The black reference without the darkest strands.",
                        rows, spools, _as_recorded(data, rows)))
            methods.append(
                _method("White only", "The same readings without the black reference.", rows,
                        spools, _without_black(data, rows)))
        corrected = learned(rows)
        if corrected:
            methods.append(
                _method("With a learned correction",
                        "Fitted on the other spools, then tested on the one "
                        "it never saw.", rows, spools, corrected))
    repeats = [s["repeat"] for s in main if s["repeat"] is not None]
    approx = sum(1 for r in rows if r["view"]["approx"])
    return {
        "benchmark": bench_score.score(data),
        "spools": summaries,
        "accuracy": accuracy,
        "all_published": everything,
        "identification": ident,
        "recognition": _recognition(rows),
        "steadiness": median([r["view"]["noise"] for r in rows]),
        "repeatability": median(repeats),
        "methods": methods,
        "groups": groups,
        "patterns": _patterns(main, accuracy, groups, confused, rows, approx, summaries),
        "confusions": [
            {
                "was": a,
                "read_as": b,
                "was_name": _name(summaries, a),
                "read_name": _name(summaries, b),
                "times": n,
            }
            for (a, b), n in sorted(confused.items(), key=lambda item: -item[1])
        ],
        "counts": {
            "spools": len(summaries),
            "measured": sum(1 for s in summaries if s["measurements"]),
            "measurements": len(every_row),
            "readings": sum(r["view"]["n"] for r in every_row),
            "scored_spools": sum(1 for s in scored if s["compare"]),
            "approximate": approx,
        },
        "general_note": data["general_note"],
        "has_white": bool(bench_test.reference_for_latest(data, "white")),
        "has_dark": bool(bench_test.reference_for_latest(data, "dark")),
    }


def share(part, whole):
    return "%d%%" % round(100.0 * part / whole) if whole else "n/a"


CREDIT = (
    "Colour from: \"maker\" is the maker's published code, \"measured\" is a colour meter reading "
    "published by FilamentColors.xyz (CC BY 4.0), \"estimate\" means nobody publishes one. "
    "Transmission distances are Prusa's or FilamentColors.xyz's.")


def _told(result, group, size, rule="after"):
    """One told-apart score of the main run, or None with too few spools."""
    runs = result["benchmark"]["runs"]
    found = runs[0]["groups"][group][rule]["told_apart"] if runs else []
    return next((t for t in found if t["size"] == size), None)


def _benchmark_html(result):
    """The told-apart table, the warnings, and what was kept apart from the scores and why."""
    if not result["benchmark"]["runs"]:
        return ""
    main = result["benchmark"]["runs"][0]
    rows = []
    for group, entry in main["groups"].items():
        for size in bench_score.SIZES:
            now, before = _told(result, group, size), _told(result, group, size, "before")
            if now:
                rows.append([
                    _td(_e(entry["about"])),
                    _td(_e(size), "num"),
                    _td(_e("%s%%" % before["one"]), "num"),
                    _td(_e("%s%%" % now["one"]), "num"),
                    _td(_e(_num(now["whole"], "%")), "num"),
                    _td(_e("%s%%" % now["chance"]), "num"),
                    _td(_e(now["spools"]), "num"),
                    _td(_e(now["loads"]), "num")
                ])
    parts = []
    if rows:
        parts.append(
            "<h2>Which spool is this?</h2><p class=\"sub\">"
            "Load two, three or four spools and name each one by the closest colour among those "
            "loaded. Scored over every possible load of the spools measured.</p>"
            + _table(("Spools counted", "Loaded", "Before", "Now", "Whole load right", "Guessing",
                      "Spools", "Loads"), rows))
    said = main["groups"]["published"]["after"]["warnings"]
    if said["wrong"]["tried"]:
        parts.append(
            "<p>Confirm Print would have warned about %d of %d right spools, and about %d of %d "
            "wrong ones (it would have asked for a second look at %d more).</p>" %
            (said["right"]["mismatch"], said["right"]["tried"], said["wrong"]["mismatch"],
             said["wrong"]["tried"], said["wrong"]["close"]))
    names = {s["id"]: "%s %s" % (s["brand"], s["name"]) for s in result["spools"]}
    notes = [
        "%d measurements of %d spools were taken with other sensor settings. They are listed below "
        "and are not in the scores." % (run["measurements"], run["spools"])
        for run in result["benchmark"]["runs"][1:]
    ]
    notes += ["Measurement %s of %s repeats the strand measured before it (%s), so it is left out."
              % (s["id"], names.get(s["spool"], s["spool"]), names.get(s["shows"], s["shows"]))
              for s in result["benchmark"]["strays"]]
    if notes:
        parts.append("<h2>Kept apart from the scores</h2><ul>%s</ul>"
                     % "".join("<li>%s</li>" % _e(n) for n in notes))
    return "".join(parts)


def markdown(result):
    a, ident, again = result["accuracy"], result["identification"], result["recognition"]
    best = _told(result, "published", 4)
    lines = [
        "# Deja Vu1 colour checker: bench test", "",
        "%d spools, %d measurements, %d readings." %
        (result["counts"]["measured"], result["counts"]["measurements"],
         result["counts"]["readings"]), "", "| Benchmark | Result |", "|---|---|",
        "| Named the right spool out of four loaded | %s |" %
        ("n/a" if not best else "%s%% (%d spools, every "
         "possible load of four: %d)" % (best["one"], best["spools"], best["loads"])),
        "| Colour difference, typical (CIEDE2000, %d labelled spools) | %s |" %
        (a["spools"], "n/a" if a["median_de"] is None else a["median_de"]),
        "| Close or better (6 or less) | %s |" % share(a["within6"], a["spools"]),
        "| Named the right spool first try | %s (%d of %d) |" %
        (share(ident["top1"], ident["tried"]), ident["top1"], ident["tried"]),
        "| Right spool in the top three | %s |" % share(ident["top3"], ident["tried"]),
        "| Recognised again after being taken out | %s |" % share(again["right"], again["tried"]),
        "| Steadiness (difference between readings) | %s |" %
        (result["steadiness"] if result["steadiness"] is not None else "n/a"), ""
    ]
    if result["patterns"]:
        lines += ["## What it showed", ""] + ["- " + p for p in result["patterns"]] + [""]
    lines += [CREDIT]
    return "\n".join(lines) + "\n"


# -- exports ---------------------------------------------------------------------------------------------------------

_STRIPS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend",
                       "bench", "spools")
_STYLE = """
body{font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:#1c1d1f;background:#f4f4f2;margin:0}
main{max-width:1080px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:30px;margin:0 0 4px}h2{font-size:20px;margin:34px 0 10px}h3{font-size:16px;margin:0 0 2px}
.sub{color:#66686d;margin:0 0 18px}
.scores{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.score{background:#fff;border:1px solid #e3e3df;border-radius:14px;padding:14px}
.score b{display:block;font-size:28px;line-height:1.15}.score span{color:#66686d;font-size:13px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid #e3e3df;border-radius:12px;overflow:hidden}
th,td{text-align:left;padding:7px 9px;border-bottom:1px solid #ececea;vertical-align:top;font-size:13.5px}
th{background:#fafaf8;font-weight:600}
.num{text-align:right;font-variant-numeric:tabular-nums}
.sw{display:inline-block;width:38px;height:26px;border-radius:6px;border:1px solid #0002;vertical-align:middle}
.pair{display:flex;gap:4px;align-items:center}
.great{color:#14703a}.good{color:#2f7d1f}.fair{color:#9a6200}.poor{color:#b42318}
.card{background:#fff;border:1px solid #e3e3df;border-radius:14px;padding:14px;margin:0 0 12px;break-inside:avoid}
.card img{display:block;width:240px;max-width:100%;border-radius:8px;margin:8px 0}
.note{background:#fff8e1;border-radius:8px;padding:8px 10px;margin:8px 0;white-space:pre-wrap}
li{margin:4px 0}
.scroll{overflow-x:auto}
details summary{cursor:pointer;font-weight:600;margin:10px 0}
@media print{body{background:#fff}main{padding:0}details{display:block}}
"""


def _e(value):
    return html.escape("" if value is None else str(value), quote=True)


def _num(value, suffix=""):
    return "n/a" if value is None else "%s%s" % (value, suffix)


def _swatch(colour):
    if not colour:
        return '<span class="sw" title="not measured"></span>'
    return '<span class="sw" style="background:%s" title="%s"></span>' % (_e(colour), _e(colour))


def _specs(spool):
    """The spool's own facts in one line. TD is the maker's or a published transmission distance: how much light passes."""
    parts = [
        "Finish: %s" % (spool["finish"] or "standard"),
        "see-through" if spool["see_through"] else "solid",
        "published colour %s (%s)" % (spool["hex"], spool["source"])
    ]
    if spool.get("td"):
        parts.append("transmission distance %s" % spool["td"])
    return ", ".join(parts) + "."


def _strip(spool_id):
    path = os.path.join(_STRIPS, "%s.jpg" % spool_id)
    if not spool_id.isalnum() or not os.path.isfile(path):
        return ""
    with open(path, "rb") as fh:
        return "data:image/jpeg;base64," + base64.b64encode(fh.read()).decode("ascii")


def _spectrum(ratio):
    """The eight colour bands as bars, each in roughly its own colour: how much light came back, 100 % = the white."""
    if not ratio:
        return ""
    shades = ("#6a3dd9", "#3b5bdb", "#1c8fd6", "#17a583", "#57a81f", "#d99a00", "#e8590c",
              "#c92a2a")
    bars = []
    for index, (name, nm) in enumerate(BANDS):
        value = min(1.3, max(0.0, ratio.get(name) or 0.0))
        height = round(value / 1.3 * 80, 1)
        x = 4 + index * 34
        bars.append(
            '<rect x="%d" y="%s" width="26" height="%s" rx="3" fill="%s"/>'
            '<text x="%d" y="96" font-size="9" text-anchor="middle" fill="#66686d">%d</text>' %
            (x, round(84 - height, 1), height, shades[index], x + 13, nm))
    return (
        '<svg width="280" height="100" viewBox="0 0 280 100" role="img" aria-label="Light returned '
        'in each colour band"><line x1="0" x2="280" y1="%s" y2="%s" stroke="#bbb" '
        'stroke-dasharray="3 3"/>%s</svg>'
        % (round(84 - 80 / 1.3, 1), round(84 - 80 / 1.3, 1), "".join(bars)))


def _table(head, rows):
    return '<div class="scroll"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        "".join("<th>%s</th>" % _e(h) for h in head), "".join("<tr>%s</tr>" % "".join(cells)
                                                              for cells in rows))


def _td(text, cls=""):
    return '<td%s>%s</td>' % (' class="%s"' % cls if cls else "", text)


def report_html(data=None, now=None):
    data = data or bench_test.load()
    result = analyse(data)
    a, ident, again = result["accuracy"], result["identification"], result["recognition"]
    counts = result["counts"]
    when = time.strftime("%d %B %Y, %H:%M", time.localtime(now or time.time()))
    scores = [(_num(a["median_de"]),
               "Typical colour difference (CIEDE2000; 0 is identical, under 3 is very close), over "
               "the spools whose label names a published colour (%d)." % a["spools"]),
              (share(a["within6"],
                     a["spools"]), "Labelled spools read close or better (difference 6 or less)."),
              (share(ident["top1"], ident["tried"]),
               "Readings where the right spool was the closest colour on the list "
               "(%d of %d)." % (ident["top1"], ident["tried"])),
              (share(ident["top3"],
                     ident["tried"]), "Readings with the right spool among the closest three."),
              (share(again["right"], again["tried"]),
               "Readings recognised as the same spool after being taken out and put "
               "back (%d of %d)." % (again["right"], again["tried"])),
              (_num(result["steadiness"]),
               "Steadiness: how much single readings differ from each other while held still."), ]
    parts = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<title>Deja Vu1 colour checker bench test</title><style>%s</style></head><body><main>"
        % _STYLE,
        "<h1>Colour checker bench test</h1><p class=\"sub\">"
        "%s. %d spools measured, %d measurements, %d single readings. Sensor: AS7341 (eight colour "
        "bands plus clear and near-infrared) on a Raspberry Pi Pico W.</p>"
        % (_e(when), counts["measured"], counts["measurements"], counts["readings"]),
        "<h2>Scores</h2><div class=\"scores\">%s</div>"
        % "".join('<div class="score"><b>%s</b><span>%s</span></div>' % (_e(value), _e(text))
                  for value, text in scores)
    ]
    if data["general_note"]:
        parts.append("<h2>Notes about the session</h2><p class=\"note\">%s</p>"
                     % _e(data["general_note"]))
    parts.append(_benchmark_html(result))
    if result["methods"]:
        rows = [[
            _td("<b>%s</b><br><span class=\"sub\">%s</span>" % (_e(m["name"]), _e(m["about"]))),
            _td(_e(_num(m["median_de"])), "num"),
            _td(_e(share(m["within6"], m["spools"])), "num"),
            _td(_e(share(m["top1"], m["tried"])), "num"),
            _td(_e(share(m["top3"], m["tried"])), "num")
        ] for m in result["methods"]]
        parts.append(
            "<h2>Ways of reading, compared</h2><p class=\"sub\">"
            "Difference and close-or-better score the spools whose label names a published colour. "
            "The two right-spool columns use every reading of a spool with a published colour.</p>"
            + _table(("Method", "Typical difference", "Close or better", "Right first try",
                      "Right in top three"), rows))
    if result["patterns"]:
        parts.append(
            "<h2>What it showed</h2><ul>%s</ul>"
            % "".join("<li>%s</li>" % _e(p) for p in result["patterns"])
        )
    rows = []
    for spool in result["spools"]:
        compare = spool["compare"]
        verdict = (('<span class="%s">%s (%s)</span>' % (compare["key"], _e(compare["words"]), compare["de"])) \
            if compare else "not measured")
        rows.append([
            _td(_e(spool["id"])),
            _td("%s %s<br><span class=\"sub\">%s</span>" %
                (_e(spool["brand"]), _e(spool["name"]), _e(spool["material"]))),
            _td('<span class="pair">%s%s</span>' %
                (_swatch(spool["hex"]), _swatch(spool["measured_hex"]))),
            _td("%s<br><span class=\"sub\">%s / %s</span>" %
                (verdict, _e(spool["hex"]), _e(spool["measured_hex"] or "-"))),
            _td(_e(_num(spool["noise"])), "num"),
            _td(_e(_num(spool["repeat"])), "num"),
            _td(_e(spool["source"] + ("" if spool["scored"] else ", not scored"))),
            _td(
                _e(", ".join(spool["tags"] or []))
                + ("<br>" + _e(spool["my_note"]) if spool["my_note"] else ""))
        ])
    parts.append(
        "<h2>Every spool</h2><p class=\"sub\">"
        "Left swatch: the published or described colour. Right swatch: what the sensor read. "
        "Screens differ, so judge by the numbers.</p>"
        + _table(("Spool", "Filament", "Colours", "Difference", "Noise", "Repeat", "Colour from",
                  "My notes"), rows) + '<p class="sub">%s</p>' % _e(CREDIT))
    for group in result["groups"]:
        rows = [[
            _td(_e(r["group"])),
            _td(_e(r["spools"]), "num"),
            _td(_e(_num(r["median_de"])), "num"),
            _td(_e(_num(r["median_noise"])), "num")
        ] for r in group["rows"]]
        parts.append("<h2>By %s</h2>%s" %
                     (_e(group["title"].lower()),
                      _table(("Group", "Spools", "Typical difference", "Noise"), rows)))
    if result["confusions"]:
        rows = [[
            _td(_e("%s %s" % (c["was"], c["was_name"]))),
            _td(_e("%s %s" % (c["read_as"], c["read_name"]))),
            _td(_e(c["times"]), "num")
        ] for c in result["confusions"]]
        parts.append("<h2>Mix-ups</h2>"
                     + _table(("The spool", "Read as closest to", "Times"), rows))
    parts.append("<h2>Spool by spool</h2>")
    for spool in result["spools"]:
        if not spool["measurements"]:
            continue
        picture = _strip(spool["id"])
        parts.append(
            '<div class="card"><h3>%s. %s %s (%s)</h3><p class="sub">'
            '%d measurements, %d readings. %s</p>'
            % (_e(spool["id"]), _e(spool["brand"]), _e(spool["name"]), _e(
                spool["material"]), spool["measurements"], spool["readings"], _e(spool["note"])))
        parts.append('<p class="sub">%s</p>' % _e(_specs(spool)))
        if picture:
            parts.append('<img alt="Photo of this spool\'s filament" src="%s">' % picture)
        parts.append(_spectrum(spool["ratio"]))
        if spool["compare"]:
            c = spool["compare"]
            parts.append(
                "<p>Difference %s. Lightness %+.1f, chroma %+.1f, hue %s; with lightness left out: "
                "%s.</p>"
                % (c["de"], c["d_lightness"], c["d_chroma"],
                   "n/a" if c["d_hue"] is None else "%+.1f degrees" % c["d_hue"], c["de_hue_only"]))
        if spool["flags"]:
            parts.append("<p class=\"sub\">Sensor flags: %s</p>" % _e(", ".join(
                "%s x%d" % (k.replace("_", " "), v) for k, v in sorted(spool["flags"].items()))))
        if spool["tags"] or spool["my_note"]:
            parts.append('<p class="note">%s%s</p>' % (_e(", ".join(spool["tags"] or [])), _e(
                ("\n" if spool["tags"] else "") + spool["my_note"]) if spool["my_note"] else ""))
        parts.append("</div>")
    parts.append("<h2>White and black references</h2>" + _table(
        ("Id", "Kind", "When", "Readings", "Gain", "LED mA", "Raw counts (average)", "Remarks"), [[
            _td(_e(r["id"]) + (" (removed)" if r.get("deleted") else "")),
            _td(_e(r["kind"])),
            _td(_e(time.strftime("%H:%M:%S", time.localtime(r["at"])))),
            _td(_e(len(r["readings"])), "num"),
            _td(_e((r["settings"] or {}).get("gain")), "num"),
            _td(_e((r["settings"] or {}).get("led_ma")), "num"),
            _td(_e(", ".join("%s %s" % (k, v) for k, v in sorted(r["raw"].items())))),
            _td(_e(" ".join(r.get("warnings", []))))
        ] for r in data["references"]]))
    parts.append(
        "<h2>Every reading</h2><p class=\"sub\">Raw counts exactly as the chip reported them.</p>")
    rows = []
    for row in csv_rows(data):
        rows.append([
            _td(_e(row[k]), "num" if k not in ("spool", "name", "flags", "hex") else "")
            for k in ("spool", "measurement", "reading", "time", "gain", "led_ma") + FEATURES
            + ("flags", "hex", "difference")
        ])
    parts.append("<details><summary>Show all %d readings</summary>%s</details>" %
                 (len(rows),
                  _table(("Spool", "Measurement", "Reading", "Time", "Gain", "LED mA")
                         + tuple(n.upper()
                                 for n in FEATURES) + ("Flags", "Colour", "Difference"), rows)))
    parts.append(
        "<h2>How the numbers are worked out</h2><ul><li>"
        "Each reading is compared with your white reference (and black one) band by band, giving "
        "how much light came back in each colour. That spectrum is turned into a screen colour "
        "under standard daylight.</li><li>"
        "Difference is CIEDE2000, the standard measure for how different two colours look.</li>"
        "<li>Published colours come from the maker or from an independent colour meter. Spools with "
        "only an estimate, and see-through spools, are shown but not scored.</li><li>"
        "No strand is darker than black, so where a strand reads below the black reference its "
        "value is used instead. A spool's own readings never correct that spool.</li><li>"
        "Naming a spool uses the same difference with lightness counting half (CIEDE2000 2:1:1), "
        "because a strand reads brighter or darker with where it sits.</li><li>"
        "Flagged readings count.</li></ul>")
    parts.append("</main></body></html>")
    return "".join(parts)


def csv_rows(data):
    """One dict per single reading of every measurement that was not removed."""
    spools = {s["id"]: s for s in bench_test.spools(data)}
    out = []
    for entry in data["measurements"]:
        spool = spools.get(entry["spool"])
        if not spool or entry.get("deleted"):
            continue
        for number, reading in enumerate(entry.get("readings", []), 1):
            settings = reading.get("settings") or {}
            colour = (bench_test.compute(data, reading["raw"], reading.get("settings"),
                                         entry["identity"]) or {})
            row = {
                "spool": spool["id"],
                "name": "%s %s" % (spool["brand"], spool["name"]),
                "material": spool["material"],
                "reference_hex": spool["hex"],
                "reference_from": spool["source"],
                "measurement": entry["id"],
                "reading": number,
                "source": entry.get("source"),
                "time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(reading["captured_at"])),
                "gain": settings.get("gain"),
                "led_ma": settings.get("led_ma"),
                "led": settings.get("led"),
                "atime": settings.get("atime"),
                "astep": settings.get("astep"),
                "full_scale": settings.get("full_scale"),
                "flags": " ".join(reading.get("flags", [])),
                "hex": colour.get("hex"),
                "difference": None,
            }
            raw = {name.lower(): value for name, value in reading["raw"].items()}
            row.update({name: raw.get(name) for name in FEATURES})
            if colour.get("hex"):
                row["difference"] = bench_colour.compare(colour["hex"], spool["hex"])["de"]
            out.append(row)
    return out


CSV_COLUMNS = ("spool", "name", "material", "reference_hex", "reference_from", "measurement", "reading", "time",
               "source", "gain", "led_ma", "led", "atime", "astep", "full_scale") + FEATURES \
    + ("flags", "hex", "difference")


def report_csv(data=None):
    data = data or bench_test.load()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for row in csv_rows(data):
        # A note or name starting with =, +, - or @ would run as a formula in a spreadsheet.
        cells = [row.get(k) for k in CSV_COLUMNS]
        writer.writerow(["'" + c if isinstance(c, str) and c[:1] in "=+-@" else c for c in cells])
    return out.getvalue()


def everything(data=None):
    """The whole bench as one object: the spool list, everything saved and everything worked out from it."""
    data = data or bench_test.load()
    return {"what": "Deja Vu1 colour checker bench test", "exported_at": int(time.time()),
            "spools": bench_test.spools(data), "saved": data, "analysis": analyse(data)}


DOWNLOADS = ("report.html", "readings.csv", "everything.json", "summary.md")
_PAGE_POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"
)


def download(name, save=False):
    """(bytes, content type, file name to save as or None, page policy) for one of DOWNLOADS."""
    stamp = time.strftime("%Y-%m-%d")
    filename = "deja-vu1-bench-%s.%s" % (stamp, name.split(".")[1])
    if name == "report.html":
        return (report_html().encode("utf-8"), "text/html; charset=utf-8",
                filename if save else None, _PAGE_POLICY)
    if name == "readings.csv":
        # The mark at the start makes Excel read the file as UTF-8.
        return ("\ufeff" + report_csv()).encode("utf-8"), "text/csv; charset=utf-8", filename, None
    if name == "summary.md":
        return markdown(analyse()).encode("utf-8"), "text/markdown; charset=utf-8", filename, None
    body = json.dumps(everything(), indent=1, ensure_ascii=False)
    return body.encode("utf-8"), "application/json", filename, None

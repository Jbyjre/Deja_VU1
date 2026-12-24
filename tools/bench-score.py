#!/usr/bin/env python3
"""
Score a colour checker bench file with the app's own code, and build the public benchmark page's data from it.

  python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json     print the scores
  python3 tools/bench-score.py FILE.json --clean OUT.json                   a copy to publish: the chip's serial number out
  python3 tools/bench-score.py FILE.json --held-out                         each spool judged by limits set without it
  python3 tools/bench-score.py FILE.json --page frontend/benchmark/data.js  write what frontend/benchmark.html draws

FILE is the bench page's own "Save everything (.json)". Nothing is sent anywhere.
"""

import argparse
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
# never touch the app's own data
os.environ.setdefault("DEJAVU_DATA_DIR", tempfile.mkdtemp(prefix="bench-score-"))

import bench_colour  # noqa: E402
import bench_report  # noqa: E402
import bench_score  # noqa: E402
import bench_test  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as fh:
        whole = json.load(fh)
    saved = whole.get("saved") if isinstance(whole, dict) else None
    if not isinstance(saved, dict) or not saved.get("measurements"):
        sys.exit(
            "%s is not a bench file with readings (use the bench page's Save everything button)"
            % path)
    return whole, saved


def clean(whole):
    """The bench file without the chip's serial number, small enough to publish. Every raw count stays."""
    text = json.dumps(
        {"what": whole.get("what", "Deja Vu1 colour checker bench test"), "saved": whole["saved"]},
        separators=(",", ":"))
    ids = {
        row["identity"]["device_id"]
        for key in ("measurements", "references")
        for row in whole["saved"][key]
    }
    for number, name in enumerate(sorted(ids), 1):
        text = text.replace(name, "pico-bench-%d" % number)
    return text + "\n"


def page_data(saved):
    """What the benchmark page draws: every figure on it comes from here."""
    result = bench_score.score(saved)
    runs = bench_score.runs(saved)
    main = {rule: bench_score.readings_of(saved, runs[0], rule) for rule in bench_score.RULES}
    report = bench_report.analyse(saved)
    spools = {}
    for rule, rows in main.items():
        for row in rows:
            spool = row["spool"]
            item = spools.setdefault(
                spool["id"], {
                    "id": spool["id"], "brand": spool["brand"], "name": spool["name"],
                    "material": spool["material"], "hex": spool["hex"], "source": spool["source"],
                    "group": bench_score.group_of(spool), "reads": []
                })
            if rule == "before":
                item["reads"].append({
                    "n": len(row["entry"]["readings"]), "before": row["hex"],
                    "de_before": bench_colour.compare(row["hex"], spool["hex"])["de"]
                })
            else:
                read_ = item["reads"][[
                    r["entry"]["id"] for r in rows if r["spool"]["id"] == spool["id"]
                ].index(row["entry"]["id"])]
                view = bench_test.measurement_view(saved, row["entry"], spool)
                compare = bench_colour.compare(row["hex"], spool["hex"])
                read_.update(after=row["hex"],
                             de_after=compare["de"],
                             de_hue=compare["de_hue_only"],
                             bands=[
                                 round(view["ratio"].get(name, 0.0), 3)
                                 for name, _ in bench_report.BANDS
                             ])
    order = sorted(spools)
    for item in spools.values():
        for rule, key in (("before", "d_before"), ("after", "d_after")):
            for read_ in item["reads"]:
                read_[key] = [
                    round(bench_score.RULES[rule][1](read_[rule], spools[other]["hex"]), 1)
                    for other in order
                ]
    first = [{
        "id": row["spool"]["id"], "name": row["spool"]["name"], "brand": row["spool"]["brand"],
        "hex": row["spool"]["hex"], "read": row["hex"],
        "de": bench_colour.compare(row["hex"], row["spool"]["hex"])["de"]
    } for run in runs[1:] for row in bench_score.readings_of(saved, run, "before")]
    shelf = report["identification"]
    return {
        "date": time.strftime("%Y-%m-%d", time.gmtime(saved["measurements"][0]["at"])),
        "order": order, "spools": [spools[i] for i in order], "first_holder": first, "limits": {
            "before": list(bench_score.colour_prefs.NORMAL),
            "after": list(bench_score.colour_prefs.READING_TOLERANCES["normal"])
        }, "shelf": shelf, "steadiness": report["steadiness"],
        "hue_only": report["accuracy"]["median_de_hue_only"], "counts": {
            "spools": len({m["spool"] for m in saved["measurements"]}), "readings": sum(
                len(m["readings"]) for m in saved["measurements"] if not m.get("deleted"))
        }, "note": saved.get("general_note", ""), "scores": result
    }


def show(data):
    print("%d spools, %d readings, %s" %
          (data["counts"]["spools"], data["counts"]["readings"], data["date"]))
    for number, run in enumerate(data["scores"]["runs"]):
        print("\nRun %d: gain %s, %d spools, %d measurements" %
              (number + 1, (run["settings"] or {}).get("gain"), run["spools"], run["measurements"]))
        for name, group in run["groups"].items():
            for rule in bench_score.RULES:
                got = group[rule]
                told = (", ".join(
                    "%d loaded: %s%% (whole load %s%%)" % (t["size"], t["one"], t["whole"])
                    for t in got["told_apart"]) or "too few spools")
                said = got["warnings"]
                print(
                    "  %-9s %-6s %2d spools  %s\n"
                    "%20swarned about %d of %d right spools and %d of %d wrong ones; typical "
                    "difference %s" %
                    (name, rule, got["spools"], told, "", said["right"]["mismatch"],
                     said["right"]["tried"], said["wrong"]["mismatch"], said["wrong"]["tried"],
                     got["median_de"]))
    for stray in data["scores"]["strays"]:
        print("\nLeft out: %(id)s of %(spool)s repeats the strand measured before it (%(shows)s)"
              % stray)


def show_held_out(saved):
    rows = [r for r in bench_score.readings_of(saved, bench_score.runs(saved)[0], "after")
            if bench_score.group_of(r["spool"]) != "all"]
    if len({r["spool"]["id"] for r in rows}) < 4:
        sys.exit(
            "This needs four or more solid spools with a published colour, measured with the same "
            "sensor settings"
        )
    got = bench_score.held_out(rows)
    print("Each spool judged by a warning limit set from the other spools (limits %d to %d):"
          % (min(got["limits"]), max(got["limits"])))
    print(
        "  warned about %(false_alarms)d of %(right)d right spools and %(caught)d of %(wrong)d "
        "wrong ones"
        % got)
    print(
        "One spool named right with four loaded, by how much lightness counts (no limit is used "
        "here):"
    )
    for weight, one in bench_score.lightness_weights(rows):
        print("  1/%-4g %5s%%%s" %
              (weight, one, "   the app's own" if weight == bench_colour.STRAND_LIGHTNESS else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    parser.add_argument("--clean", metavar="OUT")
    parser.add_argument("--page", metavar="OUT")
    parser.add_argument("--held-out", action="store_true")
    args = parser.parse_args()
    whole, saved = read(args.file)
    if args.clean:
        with open(args.clean, "w", encoding="utf-8") as fh:
            fh.write(clean(whole))
        return
    if args.held_out:
        show_held_out(saved)
        return
    data = page_data(saved)
    if args.page:
        with open(args.page, "w", encoding="utf-8") as fh:
            fh.write(
                "/* Written by tools/bench-score.py from the bench file beside it: do not edit by "
                "hand. */\nwindow.BENCHMARK = "
                + json.dumps(data, separators=(",", ":"), sort_keys=True) + ";\n")
        return
    show(data)


if __name__ == "__main__":
    main()

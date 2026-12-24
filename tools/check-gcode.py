"""
Check G-code files for a Snapmaker U1 without opening Deja Vu1: the same checks as Confirm Print that need no printer.

    python3 tools/check-gcode.py my_print.gcode
    python3 tools/check-gcode.py exports/*.gcode plates.gcode.3mf --json

It reports moves outside the 270 mm build volume, commands the U1's firmware refuses, temperatures over the limits,
a head the U1 doesn't have and more, each with its line number, plus the time, grams, head changes and prime tower.
Exit code 0: nothing would block the print. 1: at least one file has a blocking problem (or, with --strict, any
warning). 2: a file could not be read, or nothing matched. Inside GitHub Actions every finding also becomes an
annotation on its file. Nothing is changed, and nothing leaves the computer.
"""

import argparse
import glob
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import gcode_tools  # noqa: E402

# a sliced file beyond this is not read (and no zip entry expands past it)
MAX_BYTES = 500 * 1024 * 1024
_PLATE = re.compile(r"Metadata/plate_(\d+)\.gcode$")


def texts(path):
    """[(name, G-code text)] for a .gcode file, or for every sliced plate inside a .3mf."""
    if os.path.getsize(path) > MAX_BYTES:
        raise ValueError("the file is larger than 500 MB")
    if not path.lower().endswith(".3mf"):
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return [(path, handle.read())]
    with zipfile.ZipFile(path) as archive:
        plates = sorted((int(m.group(1)), info)
                        for info in archive.infolist()
                        for m in [_PLATE.match(info.filename)]
                        if m)
        if not plates:
            raise ValueError("no sliced plate inside: export the plate as G-code from your slicer")
        if sum(info.file_size for _n, info in plates) > MAX_BYTES:
            raise ValueError("the plates inside are larger than 500 MB")
        return [(f"{path} plate {n}", archive.read(info).decode("utf-8", "replace"))
                for n, info in plates]


def check(name, text):
    """What Deja Vu1 knows about one sliced file."""
    found = gcode_tools.analyze(text, want_toolpath=False)
    pre = found["preflight"]
    return {
        "file": name, "verdict": pre["verdict"], "errors": pre["errors"],
        "warnings": pre["warnings"], "hours": found["estimated_hours"],
        "hours_source": found["estimated_hours_source"], "grams": found["filament_grams"],
        "grams_by_head": found["filament_grams_by_tool"], "layers": found["layers"],
        "colour_changes": found["colour_changes"]
    }


def _duration(hours):
    minutes = round(hours * 60)
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def lines_for(report):
    """The report as readable lines."""
    heads = ", ".join(f"{h} {g:g} g" for h, g in sorted(report["grams_by_head"].items()))
    out = [
        f"{report['file']}: {report['verdict']}",
        f"  {_duration(report['hours'])}, {report['grams']:g} g{f' ({heads})' if heads else ''}, "
        f"{report['layers']} layers"
    ]
    changes = report["colour_changes"]
    if changes:
        tower = (
            f"prime tower {changes['tower_grams']:g} g ({changes['tower_share']:g}% of the plastic)"
            if changes["tower_grams"] else "no prime tower")
        out.append(
            f"  {changes['head_changes']} head change{'' if changes['head_changes'] == 1 else 's'}, "
            f"{tower}")
    for level in ("errors", "warnings"):
        for finding in report[level]:
            where = f"line {finding['line']}" if finding.get("line") else "file"
            more = (f" (and {finding['more_like_this']} more like this)"
                    if finding.get("more_like_this") else "")
            out.append(f"  {level[:-1]:<8}{where:<12}{finding['message']}{more}")
    return out


def annotations(report):
    """GitHub Actions workflow commands: each finding shows on the file it is in."""
    path = report["file"].split(" plate ")[0]
    for level, key in (("error", "errors"), ("warning", "warnings")):
        for finding in report[key]:
            message = str(finding["message"]).replace("%",
                                                      "%25").replace("\r",
                                                                     "%0D").replace("\n", "%0A")
            line = f",line={finding['line']}" if finding.get("line") else ""
            yield f"::{level} file={path.replace(',', '%2C')}{line}::{message}"


def expand(names, patterns):
    """The files to check: names as given, and every match of each pattern (** reaches into folders)."""
    found = list(names)
    for pattern in (patterns or "").split():
        found += sorted(p for p in glob.glob(pattern, recursive=True) if os.path.isfile(p))
    return list(dict.fromkeys(found))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check G-code files for a Snapmaker U1.")
    parser.add_argument("files", nargs="*", help="sliced .gcode or .3mf files")
    parser.add_argument(
        "--patterns",
        help="file patterns separated by spaces or new lines, for example '**/*.gcode'")
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    parser.add_argument("--json", action="store_true", help="print the reports as JSON")
    args = parser.parse_args(argv)
    names = expand(args.files, args.patterns)
    if not names:
        print("No file to check.", file=sys.stderr)
        return 2
    reports, unreadable = [], False
    for path in names:
        try:
            for name, text in texts(path):
                reports.append(check(name, text))
        except (OSError, ValueError, zipfile.BadZipFile, KeyError) as exc:
            unreadable = True
            print(f"{path}: could not be read: {exc}", file=sys.stderr)
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for report in reports:
            print("\n".join(lines_for(report)))
    if os.environ.get("GITHUB_ACTIONS") == "true" and not args.json:
        for report in reports:
            for line in annotations(report):
                print(line)
    if unreadable:
        return 2
    bad = any(r["errors"] or (args.strict and r["warnings"]) for r in reports)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

"""Which slicing engines Deja Vu1 has been run with, and what to say about the
others.

A row exists only where real slices were made with that build on that system
and the result is written down in the repository. Any other engine shows as
"ready to slice" and isn't blocked; slice_diagnosis.py explains a slice that
fails. docs/engine-support.md carries the same table.

To add a row, run tools/engine-fixtures.py (or slice a sample in the app and
press Copy report) with that build on that system, then add it here and to the
document.
"""

import re

# What the program prints first in `--help` ("<app>-<version>:") and
# platform.system() (Linux, Windows, Darwin).
VERIFIED = (
    {
        "app": "Snapmaker_Orca",
        "version": "02.08.01.55",
        "system": "Linux",
        "per_head_heights": True,
        "evidence": "docs/engine-support.md: version and help read, exported option schema read, "
        "mixed-height slices for three nozzle pairs, three separated plates and heavy models, each "
        "checked by pre-flight (recorded 21 October 2026, merge 9efb807)",
    },
    {
        "app": "Snapmaker_Orca",
        "version": "01.10.01.50",
        "system": "Linux",
        "per_head_heights": False,
        "evidence": "docs/engine-support.md: the release the Slicer installs (v2.4.1, checksum "
        "matched the pin) run through the app's own plate project, 22 November 2026: "
        "the 3DBenchy, a gear, a vase and a bracket sliced (the Benchy 240 layers), the "
        "engine's arrange and orient exported; shared layer heights only, since this "
        "build has no per-head height options",
    },
    {
        "app": "Snapmaker_Orca",
        "version": "01.10.01.50",
        "system": "Windows",
        "per_head_heights": False,
        "evidence": "docs/testing.md: the same v2.4.1 release, installed by the Slicer's Install "
        "engine button on Windows 11 and run through the app's own plate project on 22 "
        "November 2026 beside a real U1: the 3DBenchy sliced in 12.7 s, and a 20 mm "
        "cube and two 16 mm cubes sliced and printed to the end; the engine's own "
        "arrange and orient steps crash there (exit 3221225477), so the app keeps its "
        "own arrange; shared layer heights only",
    },
    {
        "app": "Snapmaker_Orca",
        "version": "01.10.01.50",
        "system": "Darwin",
        "per_head_heights": False,
        "evidence": "docs/engine-support.md: the same v2.4.1 release, installed by Deja Vu1 on "
        "GitHub's Mac (macOS 26.7, Apple chip) and run through the app's own plate project on 25 "
        "December 2026: the 3DBenchy sliced in 9.6 s (240 layers), the engine's arrange and "
        "orient exported; shared layer heights only",
    },
    {
        "app": "OrcaSlicer",
        "version": "2.4.2",
        "system": "Linux",
        "per_head_heights": False,
        "evidence": "docs/engine-support.md: real bracket, tile, swatch and relief slices; "
        "a shared-height route only, since stock OrcaSlicer 2.4.2 has no per-head height options",
    },
)

_SYSTEM_WORDS = {"Darwin": "macOS", "Linux": "Linux", "Windows": "Windows"}

# One release, two names. `--help` says "Snapmaker_Orca-01.10.01.50:", and the
# settings file from `--export-settings` says "version": "2.4.1" (both read
# from the v2.4.1 Linux download, 22 November 2026). Windows builds don't print
# `--help` where the app can read it, so there only the release name is seen.
RELEASE_BUILDS = {("snapmakerorca", "2.4.1"): "01.10.01.50"}


def _key(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def system_name(system):
    return _SYSTEM_WORDS.get(system, system or "this system")


def _tested_words():
    return "; ".join(f"{row['app']} {row['version']} on {system_name(row['system'])}"
                     for row in VERIFIED)


def assess(app, version, system):
    """What is known about this build on this system: `level` is "tested" (an
    exact row exists) or "untested", with the words to show and the rows."""
    same_app = [row for row in VERIFIED if _key(row["app"]) == _key(app)]
    build = RELEASE_BUILDS.get((_key(app), str(version)), version)
    exact = next((row for row in same_app if row["version"] == build and row["system"] == system),
                 None)
    where = system_name(system)
    if exact:
        heights = ("Per-head layer heights are tested too." if exact["per_head_heights"]
                   else "Shared layer heights only: this build has no per-head height options.")
        return {
            "level": "tested", "title": f"Tested: this exact build has sliced on {where}.",
            "detail": heights, "evidence": exact["evidence"], "tested": _tested_words(),
            "per_head_heights": exact["per_head_heights"]
        }
    if any(row["version"] == build for row in same_app):
        seen = list(
            dict.fromkeys(
                system_name(row["system"]) for row in same_app if row["version"] == build))
        title = f"Ready to slice. This build's recorded runs are on {' and '.join(seen)}; {where} is next."
    elif same_app:
        title = f"Ready to slice with {app} {version}. Its recorded runs are at {same_app[0]['version']}."
    else:
        title = (
            f"Ready to slice with {app or 'this engine'}. Recorded runs so far use other engines."
        )
    return {"level": "untested", "title": title,
            "detail": f"Tested so far: {_tested_words()}. If a slice fails, the report says why.",
            "evidence": None, "tested": _tested_words(), "per_head_heights": None}

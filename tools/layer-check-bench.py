"""
How often the first-layer check is right, on drawn pictures under different lights, plates and filament colours.

    python3 tools/layer-check-bench.py            # every combination (576 cases, about two minutes)
    python3 tools/layer-check-bench.py --quick    # a slice of it (48 cases, a few seconds)

Each case draws what a camera would see of a two-colour first layer (backend/layer_picture.py), once as the file asks
and once with a planted fault (spools swapped, a patch missing, a whole head missing), and asks the check to judge it.
It fails (exit 1) on a false alarm (a good print called wrong) or a silent miss (a planted fault called right). "Cannot
tell" is counted separately: it is the honest answer when the picture cannot show the difference, such as black plastic
on a dark plate. Drawn pictures are not a camera: this checks the logic, not how a U1's camera and plate look.
"""

import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

import layer_check  # noqa: E402
import layer_picture  # noqa: E402
import sample_files  # noqa: E402

COLOURS = {"orange and black": ("#F26A1B", "#1C1C1E"), "white and black": ("#FFFFFF", "#101010"),
           "red and blue": ("#C81E1E", "#1E5AC8"), "green and yellow": ("#2F9E44", "#F5D000"),
           "white and grey": ("#FFFFFF", "#8E9089"), "silver and gold": ("#C0C0C0", "#C9A227")}
LIGHTS = {
    "neutral": (1.0, 1.0, 1.0), "warm": (1.12, 1.0, 0.82), "cool": (0.86, 0.96, 1.14),
    "dim": (0.55, 0.55, 0.55), "bright": (1.35, 1.35, 1.35), "very dim": (0.3, 0.3, 0.3)
}
PLATES = {
    "near black": (40, 38, 35), "dark textured": (86, 80, 70), "gold": (150, 120, 60),
    "mid grey": (128, 128, 128)
}
FAULTS = (None, "swap", "patchy", "missing")


def outcome(fault, verdict):
    if fault is None:
        return "false alarm" if verdict == "look" else "right" if verdict == "ok" else "cannot tell"
    return "right" if verdict == "look" else "silent miss" if verdict == "ok" else "cannot tell"


def run(colours=COLOURS, lights=LIGHTS, plates=PLATES, faults=FAULTS):
    """[(colours, light, plate, fault, outcome)] for every combination."""
    first = layer_check.read_first_layer(
        sample_files.build("two_benchies_two_colours.gcode").decode().splitlines())
    bed = layer_picture.camera()
    saved, rows = layer_picture.PLATE, []
    try:
        for plate_name, plate in plates.items():
            layer_picture.PLATE = plate
            for colour_name, (a, b) in colours.items():
                paint = {"T0": a, "T1": b}
                for light_name, light in lights.items():
                    for fault in faults:
                        frame = layer_picture.draw(first, paint, fault=fault, light=light)
                        verdict = layer_check.judge([frame], first, bed, paint)["verdict"]
                        rows.append((colour_name, light_name, plate_name, fault,
                                     outcome(fault, verdict)))
    finally:
        layer_picture.PLATE = saved
    return rows


def main(argv):
    quick = "--quick" in argv
    rows = run(colours={k: COLOURS[k]
                        for k in ("orange and black", "red and blue")} if quick else COLOURS,
               lights={k: LIGHTS[k] for k in ("neutral", "warm", "very dim")} if quick else LIGHTS,
               plates={k: PLATES[k] for k in ("dark textured", "mid grey")} if quick else PLATES)
    total = collections.Counter((fault or "good print", result) for *_, fault, result in rows)
    print(f"{len(rows)} cases")
    print(
        f"{'what was planted':<18}{'right':>7}{'cannot tell':>13}{'false alarm':>13}{'silent miss':>13}"
    )
    for fault in FAULTS:
        name = fault or "good print"
        print(f"{name:<18}" + "".join(f"{total[(name, r)]:>{w}}"
                                      for r, w in (("right", 7), ("cannot tell", 13),
                                                   ("false alarm", 13), ("silent miss", 13))))
    unsure = collections.Counter((colour, plate)
                                 for colour, _light, plate, _fault, result in rows
                                 if result == "cannot tell")
    if unsure:
        print("\ncannot tell, most often: "
              + ", ".join(f"{c} on {p} ({n})" for (c, p), n in unsure.most_common(4)))
    bad = [r for r in rows if r[4] in ("false alarm", "silent miss")]
    for row in bad[:20]:
        print("  wrong:", row)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

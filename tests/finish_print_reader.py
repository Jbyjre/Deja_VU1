"""
An independent reader for the finish-a-stopped-print tests: what the printer would lay down, move by move. It shares no
code with backend/finish_print.py, so the two cannot agree by making the same mistake.
"""
import re


def laid_down(text, from_layer=1):
    """
    Rows for every printing move from `from_layer` on: (head, x0, y0, x1, y1, z, mm of filament, mm still pulled back when
    it starts, the head's target temperature, layer, mm pushed out standing still since that head last printed, whether the slicer calls it the prime tower). Plus the lowest height any move after the first layer mark reaches.
    """
    x = y = z = 0.0
    rel = rel_e = False
    e = 0.0
    head, layer, lowest, tower = 0, 0, 1e9, False
    back, temp, rows = [0.0] * 4, [None] * 4, []
    blob = [0.0] * 4
    for raw in text.split("\n"):
        if raw.startswith(";LAYER_CHANGE"):
            layer += 1
        if raw.startswith(";TYPE:"):
            tower = raw.strip() == ";TYPE:Prime tower"
        line = raw.split(";")[0].split()
        if not line:
            continue
        word = line[0]
        args = {a[0]: a[1:] for a in line[1:] if re.fullmatch(r"[A-Z]-?[\d.]+", a)}
        if word in ("G0", "G1", "G2", "G3"):
            nx = float(args["X"]) + (x if rel else 0) if "X" in args else x
            ny = float(args["Y"]) + (y if rel else 0) if "Y" in args else y
            nz = float(args["Z"]) + (z if rel else 0) if "Z" in args else z
            step = 0.0
            if "E" in args:
                step = float(args["E"]) - (0 if rel_e else e)
                e = float(args["E"])
            printing = step > 0 and (nx, ny) != (x, y)
            if not printing and layer >= from_layer:
                blob[head] += max(0.0, step - back[head])
            if printing and layer >= from_layer:
                rows.append((head, round(x, 3), round(y, 3), round(nx, 3), round(ny,
                                                                                 3), round(nz, 3),
                             round(step, 4), round(back[head], 3), temp[head], layer - from_layer,
                             round(blob[head], 3), tower))
                blob[head] = 0.0
            back[head] = max(0.0, back[head] - step)
            x, y, z = nx, ny, nz
            if layer >= from_layer:
                lowest = min(lowest, z)
        elif word in ("G90", "G91"):
            rel = word == "G91"
        elif word in ("M82", "M83"):
            rel_e = word == "M83"
        elif word == "G92" and "E" in args:
            e = float(args["E"])
        elif re.fullmatch(r"T[0-3]", word):
            head = int(word[1])
        elif word in ("M104", "M109") and "S" in args:
            temp[int(args.get("T", head))] = float(args["S"])
    return rows, lowest


def compare(original, rest, layer, down, tower_down=None):
    """
    What differs between layers `layer` on of the original and the new file: a list of sentences, empty when nothing does.
    `tower_down` is how far the prime tower moved, for a tower shorter than the part.
    """
    old, _ = laid_down(original, layer)
    new, lowest = laid_down(rest, 1)
    problems = []
    if len(old) != len(new):
        problems.append(f"{len(old)} printing moves became {len(new)}")
    for n, (a, b) in enumerate(zip(old, new)):
        same_place = a[0] == b[0] and a[1:5] == b[1:5] if n else a[0] == b[0] and a[3:5] == b[3:5]
        if (not same_place
                or abs(a[5] - (tower_down if a[11] and tower_down is not None else down) - b[5])
                > 0.0015 or abs(a[6] - b[6]) > 0.0002):
            problems.append(f"move {n}: {a} became {b}")
        elif abs(a[7] - b[7]) > 0.02:
            problems.append(
                f"move {n}: head T{a[0]} has {b[7]} mm pulled back, {a[7]} in the first print")
        elif a[8] != b[8]:
            problems.append(f"move {n}: head T{a[0]} at {b[8]} C, {a[8]} in the first print")
        elif abs(a[10] - b[10]) > 0.02:
            problems.append(
                f"move {n}: head T{a[0]} pushed {b[10]} mm out standing still, {a[10]} in the first "
                "print")
        if len(problems) > 5:
            break
    if lowest < 0.04:
        problems.append(f"a move goes down to {lowest} mm")
    return problems

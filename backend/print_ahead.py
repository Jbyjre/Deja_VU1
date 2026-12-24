"""
Two things Confirm Print looks ahead for: the layer a short spool runs dry on, and colours that are hard to tell apart.

The colour check turns the file's colours into how they look with full colour vision and with the three kinds of colour
blindness (the matrices of Machado, Oliveira and Fernandes, 2009, doi:10.1109/TVCG.2009.113, at full strength) and
measures the distance between them in CIELAB. Real plastic, light and eyes differ, so it says "look much alike" and
never blocks anything.
"""

import threading

import colour_map
import file_library
import finish_print

_EYES = (("red-green colour blindness",
          ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216),
           (-0.003882, -0.048116, 1.051998))), ("red-green colour blindness",
                                                ((0.367322, 0.860646,
                                                  -0.227968), (0.280085, 0.672501, 0.047413),
                                                 (-0.011820, 0.042940, 0.968881))),
         ("blue-yellow colour blindness", ((1.255528, -0.076749, -0.178779),
                                           (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367,
                                                                             0.303900))),
         )
# CIELAB distance under which two colours are named; 2 is about the least a trained eye sees side by
# side
ALIKE = 11.0
# wider for colour blindness: strong red against strong green is 10 to 15 there and over 100 with
# full colour vision
ALIKE_BLIND = 16.0
_lock = threading.Lock()
_scans = {}


def _scan(name):
    """The file's layers and filament (finish_print.scan), kept for the last three files."""
    stamp = file_library.stamp(name)
    with _lock:
        hit = _scans.get(name)
    if hit and hit[0] == stamp:
        return hit[1]
    info = finish_print.scan(file_library.read_text(name).splitlines())
    with _lock:
        _scans.pop(name, None)
        _scans[name] = (stamp, info)
        while len(_scans) > 3:
            del _scans[next(iter(_scans))]
    return info


def runs_dry(filename, spools):
    """Where each short spool ends: {"T1": {"layer", "layers", "z", "minutes"}}. `minutes` from the start, None if the file does not say."""
    out = {}
    short = [s for s in spools or [] if s.get("status") == "short" and s.get("grams_needed")]
    if not short:
        return out
    info = _scan(filename)
    layers = info["layers"]
    if info["objects"] == "by object" or not layers or any(row["z"] is None for row in layers):
        return out
    whole = layers[0]["minutes"]
    for spool in short:
        head = int(spool["toolhead"][1:])
        total = info["used"].get(head) or 0
        limit = total * max(0.0,
                            spool["grams_after"] + spool["grams_needed"]) / spool["grams_needed"]
        if total <= 0:
            continue
        after = [row["before"].get(head, 0.0) for row in layers[1:]] + [total]
        n = next((i for i, used in enumerate(after) if used > limit), len(layers) - 1)
        left = layers[n]["minutes"]
        out[spool["toolhead"]] = {
            "layer": n + 1, "layers": len(layers), "z": layers[n]["z"],
            "minutes": round(whole - left) if whole is not None and left is not None else None
        }
    return out


def dry_words(at):
    """"around layer 87 of 240 (17.4 mm up), about 1 h 5 min in"."""
    words = f"around layer {at['layer']} of {at['layers']} ({at['z']:g} mm up)"
    if at["minutes"]:
        hours, minutes = divmod(at["minutes"], 60)
        words += ", about " + (f"{hours} h {minutes} min in" if hours else f"{minutes} min in")
    return words


def _linear(hex_colour):
    out = []
    for i in (1, 3, 5):
        c = int(hex_colour[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def _lab(rgb):
    r, g, b = (min(1.0, max(0.0, c)) for c in rgb)
    out = []
    for value in ((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047,
                  0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
                  (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883):
        out.append(value ** (1 / 3) if value > 216 / 24389 else (24389 / 27 * value + 16) / 116)
    x, y, z = out
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def _far(a, b):
    return sum((p - q) ** 2 for p, q in zip(_lab(a), _lab(b))) ** 0.5


def alike(colours):
    """
    Pairs that are hard to tell apart. `colours`: [(head, "#rrggbb")]. Each pair once: `eyes` None when they look alike to
    everyone, else the kinds of colour blindness they look alike with. Two heads with the very same colour are left out:
    that is a spare spool or one colour on purpose.
    """
    known = [(head, _linear(c), c)
             for head, c in colours
             if isinstance(c, str) and len(c) == 7 and c[0] == "#"]
    out = []
    for i, (head_a, a, hex_a) in enumerate(known):
        for head_b, b, hex_b in known[i + 1:]:
            if hex_a.lower() == hex_b.lower():
                continue
            if _far(a, b) < ALIKE:
                eyes = None
            else:
                eyes = []
                for name, matrix in _EYES:
                    seen = [[sum(m * c
                                 for m, c in zip(row, colour))
                             for row in matrix]
                            for colour in (a, b)]
                    if _far(*seen) < ALIKE_BLIND and name not in eyes:
                        eyes.append(name)
                if not eyes:
                    continue
            out.append({"heads": [head_a, head_b], "colours": [hex_a, hex_b], "eyes": eyes})
    return out


def alike_words(pair):
    names = [colour_map.colour_name(c) for c in pair["colours"]]
    if names[0] == names[1]:
        names = pair["colours"]
    a, b = (f"{head} ({name})" for head, name in zip(pair["heads"], names))
    if pair["eyes"] is None:
        return f"{a} and {b} look much alike in this file. Pick another colour if they should stand apart"
    return f"{a} and {b} look much alike to someone with {' or '.join(pair['eyes'])}"

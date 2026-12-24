"""
material_bond.py
================

Which pairs of materials bond when two heads print against each other in one part, from Snapmaker's own table. Advice only: it never blocks
a print and it says nothing about a material or a pair the table does not hold.

The table is Snapmaker's "Material Bonding Strength Classification" on its U1 FAQ page (`SOURCE`, read on 11 December 2026), an eight by eight
matrix over PLA, PETG, TPU, PET, ABS, ASA, PC and PA. "+" is Strong Bonding: the materials are naturally compatible, bond well and can be
printed as load-bearing parts without extra bonding settings. "-" is Bondable: a weaker bond that Snapmaker Orca's Beam Interlocking feature can
strengthen, and Snapmaker notes that weak bonding makes a dissimilar-material support easy to remove. The page names PA-CF and PA-GF as PA
materials, and says its list of combinations is still growing, so a material that is not in the matrix (PVA, PCTG, PLA-CF and the like) gets no
statement from here, never a guess.

A prime tower that comes apart between materials that do not bond is not handled here: Deja Vu1's list of the engine's settings holds one prime
tower per plate (one width, one position), so separate towers per material group cannot be asked of the engine.
"""
import re

SOURCE = {"title": "Snapmaker U1 FAQ, Material Bonding Strength Classification",
          "url": "https://wiki.snapmaker.com/en/FAQ/u1", "read": "11 December 2026"}

ORDER = ("PLA", "PETG", "TPU", "PET", "ABS", "ASA", "PC", "PA")
# One row per material in ORDER, one character per column in ORDER: "+" strong, "-" bondable, "/" the material against itself.
MATRIX = {
    "PLA": "/-----+-",
    "PETG": "-/+++++-",
    "TPU": "-+/+----",
    "PET": "-++/+++-",
    "ABS": "-+-+/+++",
    "ASA": "-+-++/++",
    "PC": "++-+++/+",
    "PA": "----+++/",
}

_PA_FIBRE = re.compile(r"PA[ -]?(CF|GF)")


def family(material):
    """The table's name for a material, or None when the table does not hold it."""
    name = str(material or "").strip().upper()
    if name in ORDER:
        return name
    if _PA_FIBRE.fullmatch(name):
        return "PA"
    return None


def level(a, b):
    """'strong', 'bondable', 'same' (a material against itself) or None when the table says nothing about the pair."""
    first, second = family(a), family(b)
    if not first or not second:
        return None
    if first == second:
        return "same"
    mark = MATRIX[first][ORDER.index(second)]
    return {"+": "strong", "-": "bondable"}.get(mark)


def check(materials):
    """The pairs among the materials of one plate: [{"a", "b", "level"}] for the pairs the table rates, plus the materials it does not hold."""
    seen, unknown = [], []
    for raw in materials or []:
        name = str(raw or "").strip().upper()
        if not name:
            continue
        key = family(name) or name
        if family(name):
            if key not in seen:
                seen.append(key)
        elif name not in unknown:
            unknown.append(name)
    pairs = []
    for i, a in enumerate(seen):
        for b in seen[i + 1:]:
            pairs.append({"a": a, "b": b, "level": level(a, b)})
    return {"pairs": pairs, "unknown": unknown, "source": SOURCE}


def notes(materials):
    """Sentences for Confirm Print: one for each bondable pair. A strong pair, a pair the table lacks and a single material say nothing."""
    out = []
    for pair in check(materials)["pairs"]:
        if pair["level"] == "bondable":
            out.append(
                f"{pair['a']} and {pair['b']} bond weakly (Snapmaker rates the pair Bondable). "
                "Where they touch in one part, Snapmaker says Beam Interlocking in Snapmaker Orca "
                "strengthens the joint")
    return out


def table():
    """The table as plain data for the Slicer's prime tower advice (slicer-colours.js): the order, each row's marks and the source."""
    return {
        "order": list(ORDER), "matrix": {k: "".join(v) for k, v in MATRIX.items()}, "source": SOURCE
    }

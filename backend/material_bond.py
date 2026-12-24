"""Which materials bond when two heads print against each other in one part.
Advice only.

The table is Snapmaker's "Material Bonding Strength Classification" from its U1
FAQ (`SOURCE`, read 11 December 2026), over PLA, PETG, TPU, PET, ABS, ASA, PC
and PA. "+" is Strong Bonding. "-" is Bondable: weaker, can be strengthened
with Beam Interlocking in Snapmaker Orca, and useful for supports that should
come off. PA-CF and PA-GF count as PA. A material that isn't in the table (PVA,
PCTG, PLA-CF) gets no answer.

The engine has one prime tower per plate, so separate towers for materials that
don't bond can't be asked for.
"""
import re

SOURCE = {"title": "Snapmaker U1 FAQ, Material Bonding Strength Classification",
          "url": "https://wiki.snapmaker.com/en/FAQ/u1", "read": "11 December 2026"}

ORDER = ("PLA", "PETG", "TPU", "PET", "ABS", "ASA", "PC", "PA")
# One row per material in ORDER, one character per column in ORDER: "+" strong,
# "-" bondable, "/" the material against itself.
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
    """'strong', 'bondable', 'same' (a material against itself) or None when the
    table says nothing about the pair."""
    first, second = family(a), family(b)
    if not first or not second:
        return None
    if first == second:
        return "same"
    mark = MATRIX[first][ORDER.index(second)]
    return {"+": "strong", "-": "bondable"}.get(mark)


def check(materials):
    """The pairs among one plate's materials that the table rates, as [{"a", "b",
    "level"}], and the materials it doesn't have."""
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
    """Sentences for Confirm Print: one for each bondable pair. A strong pair, a
    pair the table lacks and a single material say nothing."""
    out = []
    for pair in check(materials)["pairs"]:
        if pair["level"] == "bondable":
            out.append(
                f"{pair['a']} and {pair['b']} bond weakly (Snapmaker rates the pair Bondable). "
                "Where they touch in one part, Snapmaker says Beam Interlocking in Snapmaker Orca "
                "strengthens the joint")
    return out


def table():
    """The table as plain data for the Slicer's prime tower advice
    (slicer-colours.js): the order, each row's marks and the source."""
    return {
        "order": list(ORDER), "matrix": {k: "".join(v) for k, v in MATRIX.items()}, "source": SOURCE
    }

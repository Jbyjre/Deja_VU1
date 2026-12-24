"""
Which build plate suits which material on a Snapmaker U1, and when glue goes on it. Pure: no printer I/O.

Every row comes from a page Snapmaker publishes, named in `SOURCES` with the day it was read:

- The textured and smooth PEI steel plates for the U1: the "Filament Compatibility & Recommended Settings" table on each
  plate's page in Snapmaker's shop (bed temperature and whether glue stick or liquid glue goes on).
- The smooth PEI plate and the carbon-fiber textured ("graphic effect") plate: Snapmaker's Build Plate Guide for the U1
  (glue is strongly recommended on smooth PEI for every material but PLA; the graphic effect plate must never get glue,
  which fills its texture; smooth PEI stays under 105 °C, the graphic effect plate under 80 °C).

A material the tables do not list (PCTG, plain PET, a blend Snapmaker does not name) gets no advice at all: an unknown pair
is never warned about.
"""

TEXTURED, SMOOTH, GRAPHIC, OTHER = "textured_pei", "smooth_pei", "graphic_effect", "other"

PLATES = {
    TEXTURED: "Textured PEI plate (the one the U1 comes with)",
    SMOOTH: "Smooth PEI plate",
    GRAPHIC: "Graphic effect plate (carbon-fiber textured)",
    OTHER: "Another plate",
}

SOURCES = {
    TEXTURED: {
        "title": "Snapmaker shop, PEI Steel Plate Textured for U1: Filament Compatibility & "
                 "Recommended Settings",
        "url": "https://shop.snapmaker.com/products/pei-steel-plate-textured-for-u1",
        "read": "2026-12-14",
    },
    SMOOTH: {
        "title": "Snapmaker shop, PEI Steel Plate Smooth for U1: Filament Compatibility & "
                 "Recommended Settings",
        "url": "https://shop.snapmaker.com/products/pei-steel-plate-smooth-for-u1",
        "read": "2026-12-14",
    },
    "guide": {
        "title": "Snapmaker Wiki, U1 Build Plate Guide",
        "url": "https://wiki.snapmaker.com/en/snapmaker_u1/plates",
        "read": "2026-12-14",
    },
}

# (lowest bed °C, highest bed °C, glue): the shop tables' rows, word for word in their numbers.
TABLES = {
    TEXTURED: {
        "PLA": (25, 70, False),
        "PETG": (60, 85, True),
        "ABS": (90, 100, True),
        "ASA": (90, 100, True),
        "TPU": (25, 60, False),
        "PEBA": (90, 100, False),
        "PVA": (45, 65, False),
        "PC": (90, 100, True),
        "PA": (90, 100, True),
        "PET-CF": (80, 100, False),
    },
    SMOOTH: {
        "PLA": (25, 70, False),
        "PETG": (60, 85, True),
        "ABS": (90, 100, True),
        "ASA": (90, 100, True),
        "TPU": (25, 60, False),
        "PEBA": (90, 100, False),
        "PVA": (45, 65, True),
        "PC": (90, 100, True),
        "PA": (90, 100, True),
        "PET-CF": (80, 100, True),
    },
}
# The tables' rows group these names (for example "PA / PA-CF / PAHT-CF / PA-GF / Support for PA").
_ROWS = {
    "PLA": "PLA", "PLA-CF": "PLA", "PLA-GF": "PLA", "PLA+": "PLA", "PLA SILK": "PLA",
    "PLA MATTE": "PLA", "PETG": "PETG", "PETG-CF": "PETG", "PETG+": "PETG", "ABS": "ABS",
    "ABS-GF": "ABS", "ASA": "ASA", "ASA-CF": "ASA", "TPU": "TPU", "PEBA": "PEBA", "PVA": "PVA",
    "PC": "PC", "PC-CF": "PC", "PA": "PA", "PA-CF": "PA", "PAHT-CF": "PA", "PA-GF": "PA",
    "PA6": "PA", "PA6-CF": "PA", "PA12": "PA", "PA12-CF": "PA", "NYLON": "PA", "PA (NYLON)": "PA",
    "PET-CF": "PET-CF",
}
MAX_BED = {SMOOTH: 105, GRAPHIC: 80}


def row_for(material):
    """The tables' row for a material word ("PLA-CF", "pa6 cf", "Nylon"), or None when Snapmaker's tables do not list it."""
    if not isinstance(material, str):
        return None
    word = " ".join(material.strip().upper().replace("_", "-").split())
    word = word.replace(" CF", "-CF").replace(" GF", "-GF")
    return _ROWS.get(word)


def advice(plate, materials):
    """
    One entry per listed material on this plate: {material, row, glue, bed, say, level, source}. `glue` is True, False or None
    (the plate's table has no glue column for it); `level` is info for advice and warn when the plate's own limit is in the way.
    Unlisted materials and "another plate" give nothing.
    """
    out, seen = [], set()
    if plate not in PLATES or plate == OTHER:
        return out
    for material in materials or []:
        row = row_for(material)
        if not row or row in seen:
            continue
        seen.add(row)
        if plate == GRAPHIC:
            out.append(_graphic(material, row))
            continue
        low, high, glue = TABLES[plate][row]
        name = "the textured PEI plate" if plate == TEXTURED else "the smooth PEI plate"
        source = SOURCES[plate]
        if plate == SMOOTH and row != "PLA" and not glue:
            # The shop's table says no glue here, the Build Plate Guide asks for it on every material but PLA: the guide wins.
            glue, source = True, SOURCES["guide"]
            say = (
                "Snapmaker's Build Plate Guide strongly recommends glue stick or liquid glue on the "
                f"smooth PEI plate for every material but PLA, {row} included, so a print does not "
                f"tear the PEI film coming off ({low} to {high} °C).")
        elif glue:
            say = f"Snapmaker advises glue stick or liquid glue for {row} on {name} ({low} to {high} °C)."
        else:
            say = f"{row} needs no glue on {name} ({low} to {high} °C), as Snapmaker's table says."
        out.append({"material": material, "row": row, "glue": glue, "bed": [low, high], "say": say,
                    "level": "info", "source": source})
    return out


def _graphic(material, row):
    """The graphic effect plate: never glue (the guide); a material both PEI tables put above its 80 °C limit is a warning."""
    low = min(TABLES[TEXTURED][row][0], TABLES[SMOOTH][row][0])
    if low > MAX_BED[GRAPHIC]:
        return {
            "material": material, "row": row, "glue": False, "bed": None, "level": "warn",
            "source": SOURCES["guide"], "say": (
                f"Snapmaker's PEI plate tables give {row} a bed of at least {low} °C, and the "
                f"graphic effect plate must stay under {MAX_BED[GRAPHIC]} °C. Use a PEI plate for "
                f"{row}.")
        }
    return {
        "material": material, "row": row, "glue": False, "bed": None, "level": "info",
        "source": SOURCES["guide"],
        "say": "No glue on the graphic effect plate: it fills the texture. Keep the bed under "
               f"{MAX_BED[GRAPHIC]} °C for {row}."
    }


def plate_of_file(bed_type):
    """Which of our plates a sliced file names in its bed type ("Textured PEI Plate"), or None when it names none of them."""
    word = str(bed_type or "").lower()
    if "graphic" in word or "carbon" in word:
        return GRAPHIC
    if "smooth" in word:
        return SMOOTH
    if "textured" in word and "pei" in word:
        return TEXTURED
    return None


def gate_lines(plate, materials, bed_type=None):
    """Confirm Print's lines for the plate: (info, warnings). A file sliced for a different plate is said once, as a warning."""
    info, warnings = [], []
    for item in advice(plate, materials):
        (warnings if item["level"] == "warn" else info).append(item["say"])
    sliced_for = plate_of_file(bed_type)
    if plate in PLATES and plate != OTHER and sliced_for and sliced_for != plate:
        warnings.append(
            f"This file was sliced for the {PLATES[sliced_for].split(' (')[0].lower()}, and this "
            f"printer is set to the {PLATES[plate].split(' (')[0].lower()}. The printer sets its "
            "nozzle height from the file's plate."
        )
    return info, warnings

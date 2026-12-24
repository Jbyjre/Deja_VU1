"""The server half of the Photo-to-Print Studio. The studio runs in the browser
(frontend/studio.js), and the photo stays there.

palette() gives the colours to build with: your spools when the inventory is
on, each with a rough transmission distance (how thick a layer must be to hide
what is under it) that can be changed in the studio.

save() checks the model the browser built (a real STL or 3MF, on the U1's bed,
not absurdly large) and adds it to the file library. For a 3MF it reads back
the colour swaps from Metadata/custom_gcode_per_layer.xml for the library note.
That layout is the one OrcaSlicer reads (bbs_3mf.cpp,
_extract_custom_gcode_per_print_z_from_archive, v2.3.2), with type 2 being
CustomGCode::ToolChange. Opening a studio file in Orca itself hasn't been
tested.
"""

import re
import xml.etree.ElementTree as ET
from xml.parsers import expat

import safe_zip

import file_library
import filament_inventory
import mesh_tools
import mock_moonraker
import modules

BED_MM = 270.0
MAX_TRIANGLES = 1_500_000
CUSTOM_GCODE_PART = "Metadata/custom_gcode_per_layer.xml"
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _refuse_declarations(data):
    """Refuse a document type declaration or entity in any XML encoding, before
    the tree is built: one can make a small file unpack into gigabytes. A 3MF
    needs neither. plate_project._xml does the same."""
    def refuse(*_):
        raise ValueError(
            "The colour-swap plan inside the 3MF has document declarations, which Deja Vu1 does not "
            "read")

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    try:
        parser.Parse(data, True)
    except expat.ExpatError:
        # damaged XML is reported by the real parse that follows
        pass

def _luminance(hex_colour):
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def estimate_td(hex_colour):
    """A rough starting transmission distance in mm. Dark pigments stop light in a
    fraction of a millimetre and pale ones let it through for several; the
    curve encodes only that order."""
    return round(0.4 + 3.6 * _luminance(hex_colour) ** 0.5, 1)


def palette():
    """Colours to plan with: your spools when the inventory is on."""
    colours = []
    if modules.is_enabled("filament_inventory"):
        for spool in filament_inventory.get_inventory():
            hx = spool.get("color_hex") or ""
            if not _HEX.match(hx):
                continue
            colours.append({
                "id": spool["id"], "name": spool.get("color_name") or hx, "hex": hx.upper(),
                "material": spool.get("material") or "PLA",
                "grams_remaining": spool.get("grams_remaining"), "td_mm": estimate_td(hx),
                "td_source": "estimate", "source": "inventory"
            })
        source = "inventory"
    else:
        source = "free"
    return {
        "source": source,
        "colours": colours,
        # Suggestions for when the inventory is off or empty.
        "suggestions": [
            {
                "name": c["name"],
                "hex": c["hex"].upper(),
                "td_mm": estimate_td(c["hex"]),
                "td_source": "estimate",
            }
            for c in mock_moonraker.FILAMENT_COLORS
        ],
        "note": (
            "From your filament inventory."
            if source == "inventory" and colours
            else "Filament inventory is off (or empty) - pick colours yourself; nothing here claims "
                 "you own them."
        ),
        "bed_mm": BED_MM,
    }


def read_swap_plan(data):
    """The tool changes a 3MF asks for, from Metadata/custom_gcode_per_layer.xml."""
    try:
        archive = safe_zip.open_archive(data, "3MF file")
    except safe_zip.DamagedArchive:
        return []
    if CUSTOM_GCODE_PART not in archive.namelist():
        return []
    try:
        part = safe_zip.read(archive, CUSTOM_GCODE_PART, limit=4 * 1024 * 1024, what="3MF file")
        _refuse_declarations(part)
        root = ET.fromstring(part)  # nosec B314: declarations are refused just above
    except safe_zip.DamagedArchive as exc:
        raise ValueError(str(exc))
    except ET.ParseError:
        raise ValueError("The colour-swap plan inside the 3MF isn't valid XML")
    if root.tag != "custom_gcodes_per_layer":
        raise ValueError("The colour-swap plan inside the 3MF has the wrong root element")
    swaps = []
    for layer in root.iter("layer"):
        try:
            swaps.append({
                "top_z": float(layer.get("top_z")), "type": int(layer.get("type")),
                "extruder": int(layer.get("extruder")), "color": layer.get("color") or ""
            })
        except (TypeError, ValueError):
            raise ValueError("A colour swap inside the 3MF is missing its height, type or toolhead")
    return sorted(swaps, key=lambda s: s["top_z"])


def save(name, data, note=None):
    """Check a studio model and add it to the library."""
    name = file_library.clean_name(name)
    if file_library.kind_of(name) not in ("stl", "3mf"):
        raise ValueError("The studio saves STL or 3MF models")
    if not data:
        raise ValueError("The model is empty")
    try:
        model = mesh_tools.summarize(data, name, keep=1)
    except mesh_tools.MeshError as exc:
        raise ValueError(f"That isn't a readable model: {exc}")
    count = model["count"]
    if not count:
        raise ValueError("The model has no triangles")
    if count > MAX_TRIANGLES:
        raise ValueError(f"{count:,} triangles is too many - lower the resolution")
    size = model["bounds"]["size"]
    if any(v > BED_MM + 1e-6 for v in size):
        raise ValueError(
            f"At {size[0]:.0f} × {size[1]:.0f} × {size[2]:.1f} mm it doesn't fit the U1's "
            f"{BED_MM:.0f} mm build volume")
    swaps = read_swap_plan(data) if name.lower().endswith(".3mf") else []
    words = str(note or "").strip()[:300]
    if swaps:
        plan = ", ".join(f"T{s['extruder'] - 1} from {s['top_z']:.2f} mm" for s in swaps)
        words = (words + " · " if words else "") + f"Tool changes: {plan}"
    entry = file_library.save(name, data, origin="studio",
                              note=("Made in Photo-to-Print Studio. " + words).strip())
    return {"file": entry, "triangles": count, "size_mm": [round(v, 2) for v in size],
            "swaps": swaps}

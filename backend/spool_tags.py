"""
What a U1 reports about the spool on each head: its RFID tag where the printer read one. Pure: no printer I/O.

Two printer objects carry it, with the field names of the U1 firmware's documented RFID contract:

- `filament_detect.info[channel]`: the tag's record for that head (VENDOR, MAIN_TYPE, SUB_TYPE, RGB_1..RGB_5, ALPHA,
  HOTEND_MIN_TEMP, HOTEND_MAX_TEMP, BED_TEMP, DIAMETER, WEIGHT, MF_DATE, CARD_UID, OFFICIAL). Subscribed only where the
  printer lists the object.
- `print_task_config`: the per-head values the printer prints with (`filament_vendor`, `filament_type`, `filament_sub_type`,
  `filament_color_rgba`, `filament_official`), which mirror the tag after a read and what was set on the screen otherwise.

A field the printer does not send stays None; nothing is filled in. A head with no record says nothing, never "no tag".
"""

import re

_WORD = re.compile(r"^[\w .+\-/()]{1,40}$", re.UNICODE)
MAX_COLOURS = 5


def _word(value):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    if not value or value.upper() == "NONE" or not _WORD.match(value):
        return None
    return value


def _int(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value != value or not low <= value <= high:
        return None
    return int(round(value))


def _rgb(value):
    n = _int(value, 0, 0xFFFFFF)
    return None if n is None else f"#{n:06x}"


def _at(values, i):
    return values[i] if isinstance(values, list) and 0 <= i < len(values) else None


def from_tag(record):
    """One head's tag record (a dict from filament_detect.info), cleaned. None when there is no record."""
    if not isinstance(record, dict) or not record:
        return None
    count = _int(record.get("COLOR_NUMS"), 1, MAX_COLOURS) or 1
    colours = [c for c in (_rgb(record.get(f"RGB_{k}")) for k in range(1, count + 1)) if c]
    uid = record.get("CARD_UID")
    present = isinstance(uid, list) and any(isinstance(b, int) and b for b in uid)
    official = record.get("OFFICIAL") if isinstance(record.get("OFFICIAL"), bool) else None
    out = {
        "vendor": _word(record.get("VENDOR")),
        "type": _word(record.get("MAIN_TYPE")),
        "sub_type": _word(record.get("SUB_TYPE")),
        "colours": colours,
        "nozzle_min_c": _int(record.get("HOTEND_MIN_TEMP"), 100, 500),
        "nozzle_max_c": _int(record.get("HOTEND_MAX_TEMP"), 100, 500),
        "bed_c": _int(record.get("BED_TEMP"), 0, 150),
        "diameter_mm": round(
            float(record["DIAMETER"]) / (100.0 if record["DIAMETER"] > 10 else 1.0), 2
        )
        if _int(record.get("DIAMETER"), 1, 400)
        else None,
        "weight_g": _int(record.get("WEIGHT"), 1, 20000),
        "made": _word(str(record.get("MF_DATE")))
        if isinstance(record.get("MF_DATE"), (str, int))
        else None,
        "tag": "present" if present or official else None,
        "has_data": bool(official),
    }
    if not any(v for k, v in out.items() if k not in ("colours",)) and not colours:
        return None
    return out


def for_heads(status, heads=4):
    """{T0: {...}, ...} from the printer's objects: the tag where filament_detect has a record, else print_task_config's mirror."""
    status = status if isinstance(status, dict) else {}
    fd = status.get("filament_detect") if isinstance(status.get("filament_detect"), dict) else {}
    ptc = (status.get("print_task_config")
           if isinstance(status.get("print_task_config"), dict) else {})
    info = fd.get("info") if isinstance(fd.get("info"), list) else []
    out = {}
    for i in range(heads):
        tag = from_tag(_at(info, i))
        official = _at(ptc.get("filament_official"), i)
        sub = _word(_at(ptc.get("filament_sub_type"), i))
        if tag is None and not isinstance(official, bool) and not sub:
            continue
        tag = (tag or {
            "vendor": None, "type": None, "sub_type": None, "colours": [], "nozzle_min_c": None,
            "nozzle_max_c": None, "bed_c": None, "diameter_mm": None, "weight_g": None,
            "made": None, "tag": None, "has_data": False
        })
        if not tag["sub_type"] and sub:
            tag["sub_type"] = sub
        if isinstance(official, bool):
            # print_task_config marks a head whose values came from a tag; False means they were set by hand.
            tag["from_tag"] = official
            tag["has_data"] = tag["has_data"] or official
        else:
            tag["from_tag"] = tag["has_data"] or None
        out[f"T{i}"] = tag
    return out


def words(tag):
    """One line for a head's spool, from what its tag or the printer says."""
    if not tag:
        return ""
    name = " ".join(p for p in (tag.get("vendor"), tag.get("type"), tag.get("sub_type")) if p)
    bits = []
    if tag.get("weight_g"):
        bits.append(f"{tag['weight_g']} g spool")
    if tag.get("nozzle_min_c") and tag.get("nozzle_max_c"):
        bits.append(f"nozzle {tag['nozzle_min_c']} to {tag['nozzle_max_c']} °C")
    if tag.get("bed_c"):
        bits.append(f"bed {tag['bed_c']} °C")
    head = ("From the spool's tag: " if tag.get("from_tag") else "Set on the printer: "
            if tag.get("from_tag") is False else "The printer says: ") + (name or "a spool")
    return head + (" (" + ", ".join(bits) + ")" if bits else "") + "."

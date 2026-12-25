"""Compares the job about to print with past prints of the same file, from the
print history.

"What changed?" lists differences from the last clean run (toolhead, filament
colour). "Likely cause" looks for something this file's failures share, such as
a filament type, and flags it if the current setup matches; that is pattern
matching on past prints and not a prediction. "Repeat last settings" shows the
filament and toolheads of the last clean run.
"""

from collections import Counter

import color_check
import colour_map
import mock_moonraker


def _history_for_file(filename, statuses):
    jobs = [
        j for j in mock_moonraker.get_print_history()
        if j["filename"] == filename and j["status"] in statuses
    ]
    return sorted(jobs, key=lambda j: j["start_time"], reverse=True)


def _most_common(values):
    values = [v for v in values if v]
    if not values:
        return None
    return Counter(values).most_common(1)[0][0]


def _colour_words(thing):
    """A job's or a head's colour: its name, with the plain colour when the name
    (a slicer's preset) doesn't say one."""
    name = thing.get("filament_color_name") or "a colour the printer doesn't report"
    colour = colour_map.clean_hex(thing.get("filament_color_hex"))
    plain = colour_map.colour_name(colour) if colour and name != "Unknown" else ""
    if not plain or plain.split()[-1] in name.lower():
        return name
    return f"{name} ({plain})"


def _colour_changed(job, head):
    """Whether a head holds another colour than a print used. The colours decide
    when both are known: the file names its slicer's preset and the printer its
    spool, so the names of the same spool differ."""
    if not head.get("filament_color_name"):
        return False
    then = colour_map.clean_hex(job.get("filament_color_hex"))
    now = colour_map.clean_hex(head.get("filament_color_hex"))
    if then and now and job["filament_color_name"] != "Unknown":
        return color_check.compare(then, now)["verdict"] == "mismatch"
    return head["filament_color_name"] != job["filament_color_name"]


def compare_current_job(filename=None, limit=3):
    """"What changed?" and "likely cause" in one check: the current setup against
    this file's last few prints and past failures."""
    if filename is None:
        filename = mock_moonraker.get_printer_state()["current_file"]

    if not filename:
        return {"has_history": False, "filename": None}

    past_successful = _history_for_file(filename, {"completed"})[:limit]
    past_failed = _history_for_file(filename, {"error"})

    if not past_successful and not past_failed:
        return {"has_history": False, "filename": filename}

    state = mock_moonraker.get_printer_state()
    active = state["active_toolhead"]
    differences = []
    likely_causes = []

    # Between prints no toolhead is active, so only the file's history below
    # can be shown.
    if past_successful and active is not None:
        last_good = past_successful[0]
        if active not in last_good["toolheads_used"]:
            differences.append(
                f"Last successful run used {', '.join(last_good['toolheads_used'])}; "
                f"this run's active toolhead is {active}."
            )
        head = state["toolheads"][active]
        if _colour_changed(last_good, head):
            differences.append(
                f"Last successful run used {_colour_words(last_good)}; "
                f"the active toolhead now has {_colour_words(head)} loaded."
            )

    if past_failed:
        common_material = _most_common([j["filament_type"] for j in past_failed])
        if common_material and all(j["filament_type"] == common_material for j in past_failed):
            likely_causes.append(
                f"This file has failed once before, in {common_material}. "
                f"Check your {common_material} settings before this run."
                if len(past_failed) == 1 else
                f"This file has failed {len(past_failed)} times before, "
                f"always in {common_material}. "
                f"Check your {common_material} settings before this run."
            )

    return {
        "has_history": True,
        "filename": filename,
        "differences": differences,
        "likely_causes": likely_causes,
        "past_successful_count": len(past_successful),
        "past_failed_count": len(past_failed),
    }


def repeat_last_settings(filename=None):
    """The filament and toolheads of this file's last successful print. Print
    history doesn't hold the slicer settings, so there is nothing more to
    repeat."""
    if filename is None:
        filename = mock_moonraker.get_printer_state()["current_file"]

    past_successful = _history_for_file(filename, {"completed"})
    if not past_successful:
        raise ValueError(f"No completed print history for {filename}")

    last = past_successful[0]
    return {
        "filename": filename,
        "filament_type": last["filament_type"],
        "filament_color_name": last["filament_color_name"],
        "filament_color_hex": last["filament_color_hex"],
        "toolheads_used": last["toolheads_used"],
        "from_job_id": last["job_id"],
        "printed_at": last["start_time"],
    }


# Side-by-side views

def side_by_side(filename=None):
    """The job about to print next to the last clean run of the file: one row per
    recorded field, marked same or changed."""
    state = mock_moonraker.get_printer_state()
    if filename is None:
        filename = state["current_file"]
    if not filename:
        return {"has_history": False, "filename": None, "rows": []}
    past = _history_for_file(filename, {"completed"})
    if not past:
        return {"has_history": False, "filename": filename, "rows": []}
    last = past[0]
    active = state["active_toolhead"]
    dock = state["toolheads"].get(active) if active else None
    required = mock_moonraker.get_current_job_requirements()["required_filament"]
    now_material = required[0]["expected_material"] if required else None
    rows = [
        ("Toolheads", ", ".join(last["toolheads_used"]),
         ", ".join(sorted({r["toolhead"] for r in required})) or (active or "—")),
        ("Filament type", last["filament_type"], now_material or "—"),
    ]
    rows = [{"field": f, "last_clean": a, "now": b, "changed": a != b} for f, a, b in rows]
    rows.append({
        "field": "Filament colour (active toolhead)", "last_clean": _colour_words(last),
        "now": _colour_words(dock) if dock else "—",
        "changed": bool(dock) and _colour_changed(last, dock)
    })
    return {
        "has_history": True, "filename": filename, "from_job_id": last["job_id"],
        "printed_at": last["start_time"], "rows": rows,
    }


def _settings_of(name):
    import json
    import zipfile
    import io
    import file_library
    import gcode_tools
    kind = file_library.kind_of(name)
    if kind == "gcode":
        settings = gcode_tools.parse_metadata(file_library.read_text(name))["settings"]
        return {
            k: v
            for k, v in settings.items()
            if not k.startswith(("estimated", "total", "model printing"))
        }
    if kind == "3mf":
        z = zipfile.ZipFile(io.BytesIO(file_library.read_bytes(name)))
        if "Metadata/project_settings.config" not in z.namelist():
            raise ValueError(f"{name} has no print settings inside (it's a model-only 3MF)")
        raw = json.loads(z.read("Metadata/project_settings.config"))
        return {
            k: (";".join(map(str, v)) if isinstance(v, list) else str(v)) for k, v in raw.items()
        }
    raise ValueError("Profiles can be compared between G-code files or 3MF projects")


def diff_profiles(name_a, name_b, include_same=False):
    """
    A real diff of two files' slicer settings: every setting present in
    either, with both values, sorted so changes come first.
    """
    a, b = _settings_of(name_a), _settings_of(name_b)
    rows = []
    for key in sorted(set(a) | set(b)):
        if key in a and key in b:
            status = "same" if a[key] == b[key] else "changed"
        else:
            status = "only_a" if key in a else "only_b"
        if status == "same" and not include_same:
            continue
        rows.append({"setting": key, "a": a.get(key), "b": b.get(key), "status": status})
    order = {"changed": 0, "only_a": 1, "only_b": 2, "same": 3}
    rows.sort(key=lambda r: (order[r["status"]], r["setting"]))
    same = sum(1 for k in set(a) & set(b) if a[k] == b[k])
    return {"a": name_a, "b": name_b, "rows": rows,
            "counts": {"changed": sum(r["status"] == "changed" for r in rows),
                       "only_a": sum(r["status"] == "only_a" for r in rows),
                       "only_b": sum(r["status"] == "only_b" for r in rows), "same": same}}

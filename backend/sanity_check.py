"""Combines three things the dashboard already knows into one "is it safe to
print?": overdue maintenance, a dock error, and loaded filament that doesn't
match the file."""

import color_check
import led_status
import maintenance


def check():
    maintenance_status = maintenance.get_status()
    rings = led_status.get_all_ring_states()
    colors = color_check.check_current_job()

    # Blocking reasons stop a start (print_gate.py enforces that); warnings
    # have to be accepted.
    blocking, warnings = [], []

    overdue = [t for t in maintenance_status["tasks"] if t["status"] == "overdue"]
    if overdue:
        names = ", ".join(t["name"] for t in overdue)
        # One whole sentence per case, so a translation has the words for each.
        warnings.append(f"{len(overdue)} maintenance task overdue: {names}" if len(overdue) == 1
                        else f"{len(overdue)} maintenance tasks overdue: {names}")

    error_rings = [r for r in rings["rings"] if r["state"] == "error"]
    if error_rings:
        heads = ", ".join(r["toolhead"] for r in error_rings)
        blocking.append(f"Dock error on {heads}")

    if colors["overall"] == "mismatch":
        blocking.append("Filament colour mismatch detected before this print starts")
    elif colors["overall"] == "close":
        warnings.append("Filament colour is a close call - worth a glance")

    reasons = blocking + warnings
    return {
        # An observation is separate from a comparison with the print file.
        "colour_measured": colors["overall"] in ("match", "close", "mismatch") or
                           any(s["status"] == "reading" for s in colors.get("sensors", [])),
        "colour_compared": colors["overall"] in ("match", "close", "mismatch"),
        "safe_to_print": len(reasons) == 0,
        "can_start": len(blocking) == 0,
        "reasons": reasons,
        "blocking": blocking,
        "warnings": warnings,
    }

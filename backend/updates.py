"""Reads Moonraker's update status and lists the packages it tracks (Klipper,
Moonraker) that have a newer version."""

import mock_moonraker


def get_status():
    status = mock_moonraker.get_update_status()
    packages = status["packages"]
    result = {
        "packages": packages,
        "updates_available": sum(1 for p in packages if p["update_available"]),
    }
    # Without an update manager there are no packages and a note says so; "up
    # to date" would be wrong.
    if status.get("note"):
        result["note"] = status["note"]
    return result

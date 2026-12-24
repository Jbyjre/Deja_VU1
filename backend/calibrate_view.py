"""
calibrate_view.py
=================

What the calibration card shows: the printer's own reading (`mock_moonraker.printer_reading("calibration")`), the records Deja Vu1 kept
(`calibrate_records`), the run in progress (`calibrate_jobs`) and Snapmaker's own words on when each calibration is worth doing.

Nothing here is a limit of our own. A head's offset moving is reported in millimetres against the copy kept before; whether a move matters is
for a test print to show, which is what Snapmaker's guide suggests. Reading writes nothing.
"""
import calibrate_jobs
import calibrate_read
import calibrate_records
import mock_moonraker

GUIDE_URL = "https://forum.snapmaker.com/t/snapmaker-u1-official-video-guides/39977"
GUIDE_NAME = "Snapmaker's official U1 video guides (September 2025)"

# Each line below is Snapmaker's own text from those guides, shortened; nothing else is added.
GUIDANCE = {
    "offsets": {
        "title": "Head offsets",
        "when": [
            "Setting up the machine for the first time",
            "The hot end has been replaced",
            "The nozzle scrapes or collides with components such as the heated bed",
            "Layer shifting occurs during multi-toolhead printing",
        ],
        "how_long": "The process takes around 15 to 20 minutes. Once done, you won't need to repeat "
                    "it for every print.",
        "where": "It is run on the printer's own touchscreen, and Snapmaker's video guide shows "
        "each step. Deja Vu1 reads the offsets it ends with and keeps a copy to compare "
        "with.",
    },
    "shaper": {
        "title": "Vibration compensation",
        "what": "When the print head moves suddenly, inertia can cause vibrations that leave "
        "wave-like patterns (ringing or ghosting). The printer's input shaping reduces "
        "them.",
        "how_long": "The whole process takes about 5 minutes, and you don't need to repeat it for "
        "every print.",
        "where": "On the touchscreen: Settings, Maintenance, Device Calibration, Vibration "
        "Compensation, Start.",
    },
    "flow": {
        "title": "Flow and pressure advance",
        "what": "The U1 uses pressure advance to fine-tune extrusion as print speed changes, which "
        "reduces over- and under-extrusion.",
        "how_long": "Snapmaker says the dynamic flow calibration takes about 15 minutes and you "
        "don't need to repeat it before every print.",
        "where": "On the touchscreen: tap Start, then Next, tick Dynamic Flow Calibration under "
        "Print Preferences and tap Print. The printer starts the print when it is done.",
    },
}


def _guide():
    return {"name": GUIDE_NAME, "url": GUIDE_URL, "text": GUIDANCE}


def _current_offsets(reading):
    out = {}
    for row in (reading or {}).get("heads") or []:
        if row.get("offset"):
            out[row["head"]] = row["offset"]
    return out


def view(printer_id=None, demo=None):
    """The whole card for the selected printer. Never raises: a printer that does not answer is told in `problem`."""
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    demo = (not mock_moonraker.is_real(printer_id)) if demo is None else demo
    problem, reading = None, None
    try:
        reading = mock_moonraker.printer_reading("calibration")
    except Exception as exc:                # noqa: BLE001 - a printer that does not answer is said in words, not a 500
        problem = str(exc) or "The printer did not answer"
    records = calibrate_records.listing(printer_id, demo)
    newest = records["offsets"][0] if records["offsets"] else None
    current = _current_offsets(reading)
    since = (calibrate_read.compare_offsets(newest.get("heads"), current)
             if newest and current else None)
    return {"reading": reading, "problem": problem, "records": records, "offsets_since_kept": since,
            "job": calibrate_jobs.status(printer_id)["job"], "guide": _guide(), "demo": bool(demo)}


def keep_offsets():
    """Keep a copy of the head offsets the printer reports now. Records only: the printer is read, never written to."""
    printer_id = mock_moonraker.selected_printer_id()
    demo = not mock_moonraker.is_real(printer_id)
    reading = mock_moonraker.printer_reading("calibration")
    if not reading.get("u1"):
        raise ValueError("Head offsets are kept for a Snapmaker U1 only")
    current = _current_offsets(reading)
    if not current:
        raise ValueError("The printer reports no head offsets, so there is nothing to keep")
    made = calibrate_records.keep_offsets(printer_id, demo, current)
    return {"new": made["new"], "id": made["entry"]["id"]}


def forget(kind, entry_id):
    printer_id = mock_moonraker.selected_printer_id()
    return calibrate_records.forget(printer_id, kind, entry_id,
                                    not mock_moonraker.is_real(printer_id))

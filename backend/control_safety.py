"""
control_safety.py: controls that are safe by design.

One place for the rules behind the Printer screen's hands-on controls, so the buttons, the server and the assistant agree and every refusal
says why:

- `locks(state)` says, for each control, whether it works right now and why not. A running or paused print locks everything that moves the head
  or changes what is loaded (moving, homing, extruding, head changes, feeding, probing, macros); heating, fans, speed, flow, pressure advance and
  the nozzle height nudge stay open because tuning is what a running print is for. A lost link, a heater tuning, a vibration run and a bed
  measure lock everything but the emergency stop.
- `z_refusal` keeps a hand move or a nudge from driving the nozzle into the bed (the printer's own lowest Z plus `Z_MARGIN_MM`, corrected by the
  printer's Z offset when it reports one). When the printer does not say where the nozzle is, a move down is refused, never guessed.
- `heater_ceiling` caps a target at the limit the printer's own configuration gives that heater (`max_temp`), never above the app's own ceiling.
- `one_motion_at_a_time` refuses a second move, home, extrusion, head change, feed or macro while the first is still running on that printer.
- `bed_advice` suggests a bed temperature from the plate and the materials loaded. The figures are Snapmaker's own published ranges for the
  textured PEI plate (`BED_TABLE`); a material or a plate the table does not cover gets no figure. Nothing is ever sent from here: the page
  sends the number when the person presses the button.

Nothing in this file talks to a printer.
"""
import contextlib
import os
import threading
import time

import plate_advice
import storage

_DATA_DIR = storage.DATA_DIR
SETTINGS_FILE = "control_safety.json"

# The lowest a hand move or a nudge takes the nozzle above the printer's own lowest Z. This is Deja Vu1's own margin, not a printer figure.
Z_MARGIN_MM = 0.1

# Snapmaker's multi-colour printing guide, section "Print Temperature and Bed Temperature" (wiki.snapmaker.com, page updated 19 January 2026,
# read 11 December 2026): the bed range for the Textured PEI Plate, per material. The guide says the U1 is paired with a textured PEI plate.
SOURCE = {
    "title": "Snapmaker U1 multi-colour printing guide, Print Temperature and Bed Temperature",
    "url": "https://wiki.snapmaker.com/en/snapmaker_u1/printing_guides/multi-color_printing_guide",
    "read": "2026-12-11",
}
BED_TABLE = {
    "PLA": (55, 65), "PETG": (60, 80), "TPU": (30, 35), "PVA": (55, 65), "PCTG": (65, 85),
    "PET": (80, 100), "ABS": (90, 100), "ASA": (90, 100), "PA": (60, 100), "PC": (80, 100),
    "PLA CF": (55, 65), "PETG CF": (60, 80), "PET CF": (70, 100), "ABS GF": (90, 100),
    "ASA CF": (90, 100), "PA6 CF": (60, 100),
}
# What the printer or a spool may call a table row. "PA (Nylon)" is the guide's own name for PA.
ALIASES = {
    "NYLON": "PA", "PA NYLON": "PA", "PA (NYLON)": "PA", "PA6": "PA", "PLA+": "PLA", "PETG+": "PETG"
}

# The plates and their names live with Snapmaker's plate tables (plate_advice.py).
TEXTURED = plate_advice.TEXTURED
OTHER = plate_advice.OTHER
PLATES = plate_advice.PLATES

PRINTING = ("printing", "paused")
# Controls that work whatever the printer is doing (apart from a lost link): tuning is what a running print is for.
ALWAYS_OK = ("temperature", "bed_temperature", "fan", "speed", "flow", "pressure_advance",
             "z_nudge", "limits", "led", "runout")
# Controls that move the head, change what is loaded or run the printer's own macros.
LOCKED_IN_A_PRINT = {
    "home": "homing would drive the head through the print",
    "jog": "moving the head would drive it through the print",
    "move": "moving the head would drive it through the print",
    "extrude": "extruding would push filament into the print",
    "tool": "changing the head would park the one that is printing",
    "feed": "feeding moves the filament the print is using",
    "motors_off": "turning the motors off would drop the head in the middle of the print",
    "bed_mesh": "probing the bed would move the head through the print",
    "macro": "a macro's own text can move the head or change what is loaded, and the printer does "
             "not say which",
}
LABELS = {
    "home": "Homing", "jog": "Moving the head", "move": "Moving the head", "extrude": "Extruding",
    "tool": "Changing the head", "feed": "Feeding", "motors_off": "Turning the motors off",
    "bed_mesh": "Probing the bed", "macro": "The printer's own buttons",
}
MOTION_ACTIONS = ("home", "jog", "move", "extrude", "tool", "feed", "motors_off", "bed_mesh",
                  "macro")
# Routes taken whatever else runs: stopping things is never held back.
NEVER_HELD = ("/api/printer/control/estop", "/api/printer/control/pause",
              "/api/printer/control/cancel", "/api/printer/control/restart")
ROUTE_TO_ACTION = {
    "/api/printer/control/home": "home", "/api/printer/control/jog": "jog",
    "/api/printer/control/move": "move", "/api/printer/control/extrude": "extrude",
    "/api/printer/control/tool": "tool", "/api/printer/control/feed": "feed",
    "/api/printer/control/motors-off": "motors_off", "/api/printer/control/bed-mesh": "bed_mesh",
    "/api/printer/control/macro": "macro",
}


class ControlBusy(Exception):
    """A second motion while the first is still running (409, with the first one's name)."""


# -- what is locked ---------------------------------------------------------------------------------------------------------------------

def locks(state, job_words=None):
    """
    {control: {"ok": bool, "why": text or None}} for every control the Printer screen has. `state` is the printer's state (None: unknown);
    `job_words` is the sentence a running calibration or bed measure gives (calibrate_jobs.busy_words), or None.
    """
    out = {}
    names = tuple(LOCKED_IN_A_PRINT) + ALWAYS_OK
    if not state or not state.get("state"):
        return {n: {"ok": False, "why": "Waiting for the printer to answer"} for n in names}
    if state.get("link_lost"):
        return {
            n: {
                "ok": False,
                "why": "The printer is not answering, so nothing is sent to it. Halt still works"
            } for n in names
        }
    printing = state.get("state") in PRINTING
    for name in names:
        if job_words and name != "z_nudge":
            out[name] = {"ok": False, "why": job_words}
        elif name == "extrude" and state.get("state") == "printing":
            out[name] = {"ok": False, "why": f"Pause the print first: {LOCKED_IN_A_PRINT[name]}"}
        elif printing and name in LOCKED_IN_A_PRINT and name != "extrude":
            out[name] = {
                "ok": False,
                "why": f"Not while a print is running or paused: {LOCKED_IN_A_PRINT[name]}"
            }
        else:
            out[name] = {"ok": True, "why": None}
    homed = state.get("homed_axes")
    if not printing and not job_words:
        for name in ("jog", "move"):
            if homed is None:
                out[name] = {
                    "ok": False,
                    "why": "The printer has not said whether it is homed, so nothing is moved"
                }
            elif homed == "":
                out[name] = {
                    "ok": False,
                    "why": "Home the printer first: it does not know where the head is yet"
                }
        if state.get("active_toolhead") is None and "extrude" in out:
            out["extrude"] = {"ok": False, "why": "No head is on the toolhead. Pick one up first"}
    return out


def refuse_in_a_print(action, state):
    """Raise ValueError with the reason when `action` is locked while the printer prints or is paused; used by controls that had no check."""
    if action in LOCKED_IN_A_PRINT and (state or {}).get("state") in PRINTING:
        raise ValueError(
            f"Not while a print is running or paused: {LOCKED_IN_A_PRINT[action]}. Pause or cancel "
            "the print first, or use Halt to stop everything")


# -- the nozzle and the bed --------------------------------------------------------------------------------------------------------------

def z_floor(state):
    """The lowest Z (in the printer's own coordinates) a hand move may reach: its lowest Z, plus the margin, corrected for its Z offset."""
    machine = (state or {}).get("machine") or {}
    lows = machine.get("min_mm")
    low = (float(lows[2]) if isinstance(lows, list) and len(lows) == 3
           and isinstance(lows[2], (int, float)) else 0.0)
    offset = ((state or {}).get("tuning") or {}).get("z_offset")
    offset = float(offset) if isinstance(offset, (int, float)) else 0.0
    # A negative offset puts the nozzle lower for the same Z, so the same physical margin needs a higher Z.
    return round(max(low, 0.0) + Z_MARGIN_MM - min(offset, 0.0), 4)


def _z_now(state):
    pos = (state or {}).get("toolhead_position")
    if isinstance(pos, (list, tuple)) and len(pos) == 3 and isinstance(pos[2], (int, float)):
        return float(pos[2])
    return None


def z_refusal(state, new_z=None, delta=None, what="Moving the head"):
    """
    Why the nozzle may not go there, in words, or None. Give `new_z` (a target) or `delta` (a move down is negative). A move up is never refused.
    A move down with no known position is refused: the printer has not said where the nozzle is.
    """
    floor = z_floor(state)
    now = _z_now(state)
    if new_z is None:
        if delta is None or delta >= 0:
            return None
        if now is None:
            return (
                f"{what} down is refused: the printer has not said where the nozzle is, so Deja Vu1 "
                "cannot tell how close it is to the bed")
        new_z = now + delta
    elif now is not None and new_z >= now:
        return None
    if new_z < floor:
        room = ""
        if now is not None and now > floor:
            room = f" There is {now - floor:.2f} mm of room."
        elif now is not None:
            room = " The nozzle is already as low as a hand move goes."
        return (
            f"{what} to Z {new_z:g} mm is refused: it would put the nozzle closer than {floor:g} mm "
            f"to the bed (the lowest a hand move goes).{room}")
    return None


def nudge_refusal(state, delta):
    """
    The nozzle height nudge (SET_GCODE_OFFSET Z_ADJUST) moves the nozzle by `delta` at once. It is refused when the printer does not say its
    Z offset or position (a nudge down), or when the result would leave less than the margin between the nozzle and the bed.
    """
    if delta >= 0:
        return None
    offset = ((state or {}).get("tuning") or {}).get("z_offset")
    now = _z_now(state)
    if not isinstance(offset, (int, float)) or now is None:
        return (
            "Nudging the nozzle down is refused: the printer has not said where the nozzle is or "
            "how far its height is adjusted, so Deja Vu1 cannot tell how close it is to the bed")
    low = ((state or {}).get("machine") or {}).get("min_mm")
    floor = (float(low[2]) if isinstance(low, list) and len(low) == 3
             and isinstance(low[2], (int, float)) else 0.0)
    gap = now + float(offset) + delta - max(floor, 0.0)
    if gap < Z_MARGIN_MM:
        return (
            f"That nudge is refused: it would leave the nozzle {max(gap, 0):.2f} mm above the bed, "
            f"under the {Z_MARGIN_MM:g} mm Deja Vu1 keeps.")
    return None


def heater_ceiling(limits, heater, app_max):
    """The highest target this heater takes: the printer's own `max_temp` for it when known and lower than the app's own ceiling."""
    value = (limits or {}).get(heater)
    if isinstance(value, (int, float)) and value > 0:
        return min(float(value), float(app_max))
    return float(app_max)


# -- one motion at a time ---------------------------------------------------------------------------------------------------------------

_motion_lock = threading.Lock()
_motion = {}                 # printer id -> (action, started)


@contextlib.contextmanager
def one_motion_at_a_time(printer_id, route):
    """Hold the printer's motion slot while a move, home, extrusion, head change, feed or macro runs. Other controls pass."""
    action = ROUTE_TO_ACTION.get(route)
    if action is None or route in NEVER_HELD:
        yield
        return
    with _motion_lock:
        running = _motion.get(printer_id)
        if running and time.monotonic() - running[1] < 3600:
            seconds = int(time.monotonic() - running[1])
            raise ControlBusy(
                f"{LABELS[running[0]]} is still running on this printer ({seconds} s so far). Wait "
                "for it to finish, then press again")
        _motion[printer_id] = (action, time.monotonic())
    try:
        yield
    finally:
        with _motion_lock:
            if _motion.get(printer_id, (None,))[0] == action:
                _motion.pop(printer_id, None)


def motion_running(printer_id):
    """The name of the motion running on this printer now, or None."""
    with _motion_lock:
        running = _motion.get(printer_id)
    return LABELS[running[0]] if running else None


def reset():
    """Forget every held motion (tests)."""
    with _motion_lock:
        _motion.clear()


# -- the plate and the bed temperature ---------------------------------------------------------------------------------------------------

def _path():
    return os.path.join(_DATA_DIR, SETTINGS_FILE)


def get_plate(printer_id=None):
    """The plate a printer is set to (each printer keeps its own; the last one chosen is the default for a new printer)."""
    stored = storage.load_json(_path(), {})
    stored = stored if isinstance(stored, dict) else {}
    by = stored.get("by_printer") if isinstance(stored.get("by_printer"), dict) else {}
    plate = by.get(printer_id) if printer_id else None
    if plate not in PLATES:
        plate = stored.get("plate")
    return plate if plate in PLATES else TEXTURED


def set_plate(plate, printer_id=None):
    if plate not in PLATES:
        raise ValueError("Choose one of the plates in the list")
    stored = storage.load_json(_path(), {})
    stored = stored if isinstance(stored, dict) else {}
    by = stored.get("by_printer") if isinstance(stored.get("by_printer"), dict) else {}
    if printer_id:
        by = {k: v for k, v in by.items() if isinstance(k, str) and v in PLATES}
        by[str(printer_id)[:80]] = plate
        by = dict(list(by.items())[-50:])
    storage.save_json(_path(), {"plate": plate, "by_printer": by})
    return plate


def material_row(text):
    """The table row for a material word such as PLA, PETG-CF or PA, or None when the table has no such row."""
    if not isinstance(text, str):
        return None
    word = " ".join(text.upper().replace("-", " ").replace("_", " ").split())
    word = ALIASES.get(word, word)
    return word if word in BED_TABLE else None


def _mid(low, high):
    return int((low + high) / 2 + 0.5)


def bed_advice(state, plate=None, ceiling=None):
    """
    The bed temperature to suggest for the plate and the materials in the heads, with where each figure comes from. Never a figure without a
    row in Snapmaker's table. Only for the idle printer: while a print runs its file sets the bed.
    """
    plate = plate if plate in PLATES else get_plate((state or {}).get("printer_id"))
    out = {
        "plate": plate, "plate_label": PLATES[plate], "plates": PLATES, "source": SOURCE,
        "heads": [], "suggested_c": None, "range": None, "state": "none", "why": "", "glue": []
    }
    loaded = [
        info.get("filament_material")
        for _, info in sorted(((state or {}).get("toolheads") or {}).items())
        if isinstance(info, dict) and info.get("filament_loaded") is not False
        and info.get("filament_material")
    ]
    # Glue and plate limits from Snapmaker's plate tables, for every plate they cover.
    out["glue"] = plate_advice.advice(plate, loaded)
    if not state or not state.get("state"):
        out["why"] = "Waiting for the printer to answer"
        return out
    if state.get("state") in PRINTING:
        out.update(state="printing",
                   why="A print is running: its own file sets the bed temperature")
        return out
    if plate != TEXTURED:
        out.update(
            state="other_plate",
            why="Deja Vu1 suggests a bed figure for the textured PEI plate only, from Snapmaker's "
            "multi-colour guide. For this plate, use the range in the notes below or its maker's")
        return out
    ranges, unknown = [], []
    for head, info in sorted((state.get("toolheads") or {}).items()):
        if not isinstance(info, dict) or info.get("filament_loaded") is False:
            continue
        material = info.get("filament_material")
        if not material:
            continue
        row = material_row(material)
        item = {
            "head": head, "material": material, "row": row,
            "range": list(BED_TABLE[row]) if row else None
        }
        out["heads"].append(item)
        (ranges if row else unknown).append(item)
    if not ranges:
        out["why"] = (
            "Snapmaker's table has no row for "
            + ", ".join(sorted({i["material"] for i in unknown})) + "." if unknown else
            "The printer does not say which material is loaded, so there is nothing to suggest")
        return out
    low = max(i["range"][0] for i in ranges)
    high = min(i["range"][1] for i in ranges)
    names = ", ".join(sorted({i["row"] for i in ranges}))
    if low > high:
        out.update(state="conflict",
                   why=("These materials want different bed temperatures ("
                        + "; ".join(f"{i['row']} {i['range'][0]} to {i['range'][1]} °C"
                                    for i in sorted(ranges, key=lambda i: i["head"]))
                        + "). Pick the one the first layer needs and set it yourself"))
        return out
    pick = _mid(low, high)
    if ceiling is not None and pick > ceiling:
        out.update(
            state="above_limit",
            why=
            f"Snapmaker's range for {names} is above this printer's own bed limit of {ceiling:g} °C"
        )
        return out
    out.update(
        state="ok",
        suggested_c=pick,
        range=[low, high],
        why=f"Snapmaker's range for {names} on the textured PEI plate is {low} to {high} °C. {pick} "
            "°C is the middle of it",
    )
    if unknown:
        out["why"] += ". No row for " + ", ".join(sorted({i["material"] for i in unknown
                                                          })) + ", so it is left out"
    return out

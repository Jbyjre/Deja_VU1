"""
control_view.py: what the Printer screen's controls may do right now.

Reads the printer's state and the printer's own limits and answers `GET /api/printer/safety`: which controls are locked and why, the
highest target each heater takes, the lowest the nozzle goes by hand, and a bed temperature suggestion for the plate and the loaded
materials. It sends nothing to the printer.
"""
import calibrate_jobs
import control_safety
import mesh_measure
import mock_moonraker
import printer_control


def _job_words(printer_id):
    if calibrate_jobs.running(printer_id):
        return calibrate_jobs.busy_words(printer_id)
    if mesh_measure.running(printer_id):
        return "The bed is being measured. Wait for it to finish, or stop it while the bed is still heating"
    return None


def view():
    """The whole answer for the selected printer. Never raises: a printer that cannot be read gives the waiting answer."""
    printer_id = mock_moonraker.selected_printer_id()
    state = mock_moonraker.get_printer_state() or {}
    limits = mock_moonraker.heater_limits()
    ceilings = {}
    for head in mock_moonraker.TOOLHEADS:
        heater = "extruder" if head == "T0" else f"extruder{head[1:]}"
        ceilings[head] = control_safety.heater_ceiling(limits, heater, printer_control.MAX_TEMP)
    bed_ceiling = control_safety.heater_ceiling(limits, "heater_bed", printer_control.MAX_BED_TEMP)
    return {
        "locks": control_safety.locks(state, _job_words(printer_id)),
        "limits": {
            "heads": ceilings,
            "bed": bed_ceiling,
            "from_printer": bool(limits),
            "z_floor_mm": control_safety.z_floor(state),
            "z_margin_mm": control_safety.Z_MARGIN_MM,
        },
        "bed_advice": control_safety.bed_advice(state, ceiling=bed_ceiling),
        "motion": control_safety.motion_running(printer_id),
    }


def set_plate(plate):
    printer_id = mock_moonraker.selected_printer_id()
    control_safety.set_plate(plate, printer_id)
    return {"plate": control_safety.get_plate(printer_id)}

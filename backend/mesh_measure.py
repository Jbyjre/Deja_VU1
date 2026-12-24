"""
mesh_measure.py
===============

The guided bed measure: the bed is clear, heat it, let it settle, probe it, keep
the result. It runs here on the server, not in the page, so a phone that falls asleep
halfway cannot stall it.

Every printer command goes through the same checked functions as the Printer page's buttons
(`printer_control.set_bed_temperature`, `printer_control.bed_mesh`), so watch-only mode, the
update hold, the idle check and a refusal in words all behave the same. One measure per
printer at a time. A measure never starts a print and never writes a file but its own record
(`mesh_history`).

What Stop can and cannot do: until the probe begins, Stop ends the measure and turns the bed
heater off again if the measure had turned it on. Once the printer is probing, it runs that to
the end (Klipper's BED_MESH_CALIBRATE cannot be cancelled from here); only Halt stops it, and
the printer then needs a firmware restart. The page says so before the probe starts.

If Deja Vu1 itself stops while the bed is heating, the bed stays at its target until it is
turned off on the Printer screen: the heater is the printer's own, and the job lives in memory.
"""

import threading
import time
import uuid

import mesh_history
import mock_moonraker
import printer_control

POLL_SECONDS = 2.0               # how often the bed's temperature is read while heating
SECONDS_PER_MINUTE = 60.0        # tests shorten this
HEAT_TOLERANCE_C = 1.0           # "reached" means within this many degrees of the target
HEAT_LIMIT_S = 30 * 60           # a bed that has not got there by then is given up on
MAX_SETTLE_MIN = 30

STEPS = (
    ("clear", "The bed is clear"),
    ("heat", "Heat the bed"),
    ("settle", "Let it settle"),
    ("probe", "Probe the bed"),
    ("keep", "Keep the result"),
)

_lock = threading.Lock()
_jobs = {}                       # printer id -> the latest job (kept in memory only)


class Stopped(Exception):
    """The person pressed Stop before the probe began."""


def _printer_id():
    return mock_moonraker.selected_printer_id()


def _number(value, what, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a number")
    if value != value or not (low <= value <= high):
        raise ValueError(f"{what} must be between {low:g} and {high:g}")
    return value


def running(printer_id=None):
    job = _jobs.get(printer_id or _printer_id())
    return bool(job and job["state"] == "running")


def refuse_if_running(printer_id=None, what="starting a print"):
    """Used by the print start, and by the older Probe and Load buttons: nothing else may touch the bed or the mesh while the bed is being measured."""
    if running(printer_id):
        raise ValueError(
            f"The bed is being measured. Stop the measure or wait for it to finish before {what}")


def _view(job):
    out = {
        k: job[k]
        for k in ("id", "printer", "state", "step", "bed_c", "settle_min", "heat_off_after",
                  "started_at", "finished_at", "message", "can_stop", "stopping", "entry_id",
                  "bed_now", "demo", "settle_ends_at", "heat_limit_s")
    }
    out["steps"] = [dict(s) for s in job["steps"]]
    out["now"] = int(time.time())
    return out


def status(printer_id=None):
    """{"job": the latest measure on this printer, or None}."""
    with _lock:
        job = _jobs.get(printer_id or _printer_id())
        return {"job": _view(job) if job else None}


def _set(job, **fields):
    with _lock:
        job.update(fields)


def _step(job, key, state, detail=None):
    with _lock:
        for s in job["steps"]:
            if s["key"] == key:
                s["state"] = state
                if detail is not None:
                    s["detail"] = detail
        if state == "doing":
            job["step"] = key


def start(clear, bed_c=None, settle_min=0, heat_off_after=True):
    """Begin a measure on the selected printer. Everything is checked first; a refusal says why."""
    if clear is not True:
        raise ValueError(
            "Confirm the bed is clear first: the printer moves its head across the whole plate to "
            "probe it"
        )
    printer_id = _printer_id()
    state = printer_control._idle_for("Measuring the bed")
    tuning = state.get("tuning") or {}
    if tuning and not tuning.get("bed_mesh"):
        raise ValueError("This printer has no bed mesh set up in its configuration")
    heat = 0.0
    if bed_c not in (None, "", 0, 0.0, "0"):
        heat = _number(bed_c, "Bed temperature", 1, printer_control.MAX_BED_TEMP)
    settle = 0.0
    if heat:
        settle = _number(settle_min if settle_min not in (None, "") else 0, "Settle time", 0,
                         MAX_SETTLE_MIN)
    with _lock:
        if running(printer_id):
            raise ValueError("A bed measure is already running on this printer")
        steps = [{"key": k, "label": label, "state": "waiting", "detail": None}
                 for k, label in STEPS]
        job = {
            "id": uuid.uuid4().hex[:10], "printer": printer_id, "state": "running", "step": "clear",
            "steps": steps, "bed_c": heat or None, "settle_min": settle if heat else 0,
            "heat_off_after": bool(heat_off_after), "started_at": int(time.time()),
            "finished_at": None, "message": None, "can_stop": True, "stopping": False,
            "entry_id": None, "bed_now": None, "demo": not mock_moonraker.is_real(printer_id),
            "settle_ends_at": None, "heat_limit_s": HEAT_LIMIT_S, "_stop": threading.Event(),
            "_heated": False
        }
        _jobs[printer_id] = job
    _step(job, "clear", "done", "You said the bed is clear")
    # before the thread starts: a quick demo run could otherwise answer "done" to its own start
    view = _view(job)
    threading.Thread(target=_run, args=(job, ), name=f"mesh-measure-{printer_id}",
                     daemon=True).start()
    return {"job": view}


def stop():
    """Ask the running measure to stop. Not possible once the printer is probing."""
    printer_id = _printer_id()
    with _lock:
        job = _jobs.get(printer_id)
        if not job or job["state"] != "running":
            raise ValueError("No bed measure is running on this printer")
        if not job["can_stop"]:
            raise ValueError(
                "The printer is probing the bed and runs that to the end. Halt on the Printer "
                "screen stops it at once, and the printer then needs a firmware restart")
        job["stopping"] = True
        job["_stop"].set()
        return {"job": _view(job)}


def _check_stop(job):
    if job["_stop"].is_set():
        raise Stopped()


def _nap(job, seconds):
    if job["_stop"].wait(seconds):
        raise Stopped()


def _bed_now():
    state = mock_moonraker.get_printer_state() or {}
    value = state.get("bed_temperature")
    return float(value) if isinstance(value, (int, float)) else None


def _heat(job):
    target = job["bed_c"]
    if not target:
        _step(job, "heat", "skipped", "Measured as the bed is, with no heating")
        _step(job, "settle", "skipped", None)
        return
    _step(job, "heat", "doing", f"Heating to {target:g} °C")
    printer_control.set_bed_temperature(target)
    _set(job, _heated=True)
    began = time.monotonic()
    while True:
        _check_stop(job)
        now = _bed_now()
        _set(job, bed_now=round(now, 1) if now is not None else None)
        if now is not None:
            _step(job, "heat", "doing", f"{now:.0f} °C of {target:g} °C")
            if abs(now - target) <= HEAT_TOLERANCE_C:
                break
        if time.monotonic() - began > HEAT_LIMIT_S:
            raise RuntimeError(
                f"The bed did not reach {target:g} °C in {HEAT_LIMIT_S / 60:g} minutes, so the "
                "measure was given up")
        _nap(job, POLL_SECONDS)
    _step(job, "heat", "done", f"Reached {now:.0f} °C")


def _settle(job):
    minutes = job["settle_min"]
    if not job["bed_c"]:
        return
    if not minutes:
        _step(job, "settle", "skipped", "No waiting chosen")
        return
    seconds = minutes * SECONDS_PER_MINUTE
    ends = time.time() + seconds
    _set(job, settle_ends_at=int(ends))
    _step(job, "settle", "doing", f"Waiting {minutes:g} minutes with the bed at temperature")
    began = time.monotonic()
    while time.monotonic() - began < seconds:
        _check_stop(job)
        now = _bed_now()
        if now is not None:
            _set(job, bed_now=round(now, 1))
        _nap(job, min(POLL_SECONDS, max(0.0, seconds - (time.monotonic() - began))) or 0.001)
    _step(job, "settle", "done", f"Waited {minutes:g} minutes")


def _probe(job):
    # Stop and "from here the printer runs it to the end" are decided together
    with _lock:
        if job["_stop"].is_set():
            raise Stopped()
        job["can_stop"] = False
    _step(job, "probe", "doing",
          "The printer is probing the bed. This can take several minutes and cannot be cancelled")
    printer_control.bed_mesh()
    _step(job, "probe", "done", "Probing finished")


def _keep(job):
    _step(job, "keep", "doing")
    mesh = mock_moonraker.printer_reading("mesh")
    if not isinstance(mesh, dict) or not mesh.get("probed"):
        raise RuntimeError(
            "The printer finished probing but did not report a mesh, so there is nothing to keep")
    result = mesh_history.keep(job["printer"], mesh, "measured", demo=job["demo"], bed_c=_bed_now(),
                               settle_min=job["settle_min"] if job["bed_c"] else None)
    _set(job, entry_id=result["entry"]["id"])
    _step(
        job, "keep", "done", "Kept with today's date"
        if result["new"] else "The printer reported the same mesh as one already kept")


def _heater_off(job):
    """Turn the bed heater off if this measure turned it on and the person wanted that. Returns a note or None."""
    if not job["_heated"]:
        return None
    try:
        printer_control.set_bed_temperature(0)
        return None
    except Exception as exc:                # noqa: BLE001 - the reason is shown, whatever it is
        return f"The bed heater could not be turned off ({exc}). Turn it off on the Printer screen."


def _run(job):
    state, message = "done", None
    try:
        with mock_moonraker.use_printer(job["printer"]):
            try:
                _heat(job)
                _settle(job)
                _probe(job)
                _keep(job)
            except Stopped:
                state, message = "stopped", "Stopped before probing. Nothing was measured."
            except Exception as exc:        # noqa: BLE001 - a refusal or a failure is shown in the printer's own words
                state, message = "failed", str(exc) or exc.__class__.__name__
                _fail_step(job)
            finally:
                if job["_heated"] and (job["heat_off_after"] or state != "done"):
                    note = _heater_off(job)
                    if note:
                        message = f"{message} {note}" if message else note
    except Exception as exc:                # noqa: BLE001 - the printer vanished from the fleet mid-measure
        state, message = "failed", str(exc) or exc.__class__.__name__
    with _lock:
        for s in job["steps"]:
            if s["state"] == "waiting" and state != "done":
                s["state"] = "skipped"
        job.update(state=state,
                   message=message,
                   finished_at=int(time.time()),
                   can_stop=False,
                   stopping=False)


def _fail_step(job):
    with _lock:
        for s in job["steps"]:
            if s["state"] == "doing":
                s["state"] = "failed"


def reset():
    """Forget every job (tests). A running one is asked to stop first."""
    with _lock:
        jobs = list(_jobs.values())
        _jobs.clear()
    for job in jobs:
        job["_stop"].set()

"""
calibrate_jobs.py
=================

The guided calibration runs: tune one heater (`PID_CALIBRATE`) or calibrate the vibration compensation (`SHAPER_CALIBRATE`), then read
back what the printer found and keep a record. A run lives here on the server, not in the page, so a phone that falls asleep cannot stall it.

Every command is checked first by `printer_control` (the printer must be a U1 that lists the command, must not be printing, must not be in a
calibration of its own, and every value must fit what the printer reports about itself). One run per printer at a time. A run never starts a
print and never writes a file but its own record (`calibrate_records`); where the printer keeps the result is the printer's own business
(`calibrate_read` says how a U1 does it).

What Stop can do: nothing. The printer runs a heater tuning or a vibration run to its end (Klipper has no way to cancel either from here; its
own documentation names the emergency stop, M112, for the vibration run), so only Halt on the Printer screen stops one, and the printer then
needs a firmware restart. The page says so before a run starts. While a run lasts every other printer control is refused in words
(`refuse_control`), except Halt and the firmware restart.

If Deja Vu1 itself stops during a run, the printer finishes it by itself and keeps what it found; the record is not made.
"""
import threading
import time
import uuid

import calibrate_read
import calibrate_records
import mock_moonraker
import printer_control

KINDS = ("pid", "shaper")
STEPS = {
    "pid": (("check", "Check the printer"), ("tune", "Tune the heater"),
            ("read", "Read what it found"), ("keep", "Keep a record")),
    "shaper": (("check", "Check the printer"), ("shake", "Shake the head and measure"),
               ("read", "Ask what it uses now"), ("keep", "Keep a record")),
}
ALLOWED_WHILE_RUNNING = ("/api/printer/control/estop", "/api/printer/control/restart")

_lock = threading.Lock()
_jobs = {}                       # printer id -> the latest job (kept in memory only)


def _printer_id():
    return mock_moonraker.selected_printer_id()


def running(printer_id=None):
    job = _jobs.get(printer_id or _printer_id())
    return bool(job and job["state"] == "running")


def _doing(job):
    return "tuning a heater" if job["kind"] == "pid" else "calibrating the vibration compensation"


def busy_words(printer_id=None):
    job = _jobs.get(printer_id or _printer_id())
    what = _doing(job) if job else "calibrating"
    return (
        f"The printer is {what} for you. It runs that to the end, and Halt on the Printer screen is "
        "the only thing that stops it (the printer then needs a firmware restart). Wait for it to "
        "finish before sending anything else")


def refuse_if_running(printer_id=None, what="starting a print"):
    """Used by the print start: nothing may print while a calibration runs."""
    if running(printer_id):
        raise ValueError(f"{busy_words(printer_id)}, {what}")


def refuse_control(route, printer_id=None):
    """The Printer screen's control routes call this first: while a calibration runs every control but Halt and the firmware restart is refused."""
    if running(printer_id) and route not in ALLOWED_WHILE_RUNNING:
        raise ValueError(busy_words(printer_id))


def _view(job):
    keys = ("id", "kind", "printer", "state", "step", "started_at", "finished_at", "message",
            "demo", "heater", "label", "target_c", "result", "entry_id", "kept", "seconds")
    out = {k: job.get(k) for k in keys}
    out["steps"] = [dict(s) for s in job["steps"]]
    out["can_stop"] = False
    out["now"] = int(time.time())
    return out


def status(printer_id=None):
    """{"job": the latest run on this printer, or None}."""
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


def _begin(kind, **fields):
    printer_id = _printer_id()
    with _lock:
        if running(printer_id):
            raise ValueError(busy_words(printer_id))
        steps = [{"key": k, "label": label, "state": "waiting", "detail": None}
                 for k, label in STEPS[kind]]
        job = {
            "id": uuid.uuid4().hex[:10], "kind": kind, "printer": printer_id, "state": "running",
            "step": "check", "steps": steps, "started_at": int(time.time()), "finished_at": None,
            "message": None, "demo": not mock_moonraker.is_real(printer_id), "heater": None,
            "label": None, "target_c": None, "result": None, "entry_id": None, "kept": None,
            "seconds": None
        }
        job.update(fields)
        _jobs[printer_id] = job
    return job


def start_pid(heater, target_c):
    """Begin tuning one heater on the selected printer. Everything is checked first; a refusal says why and starts nothing."""
    plan = printer_control.pid_plan(heater, target_c)
    job = _begin("pid",
                 heater=plan["heater"],
                 label=plan["label"],
                 target_c=plan["target"],
                 kept=plan["kept"])
    _step(job, "check", "done", f"{plan['label']} can be tuned at {plan['target']:g} °C")
    threading.Thread(
        target=_run_pid, args=(job, plan), name=f"pid-tune-{job['printer']}", daemon=True
    ).start()
    return {"job": _view(job)}


def start_shaper(clear):
    """Begin the vibration compensation run on the selected printer."""
    plan = printer_control.shaper_plan(clear)
    job = _begin("shaper")
    _step(job, "check", "done", "You said the plate is clear")
    threading.Thread(
        target=_run_shaper, args=(job, plan), name=f"shaper-tune-{job['printer']}", daemon=True
    ).start()
    return {"job": _view(job)}


# seconds the live lines may stay unchanged before the job stops waiting for more
SETTLE_QUIET = 0.5
SETTLE_MAX = 4.0         # the longest the job waits for the live lines to hold what it needs


def _heard(heard, command, ready=None):
    """
    What the printer printed after `command`. The replies arrive on the live link and the command's own answer on another connection, so the
    answer can come first and leave only some of the lines heard (the release run of 11 December 2026 read just the first line of a vibration run).
    `ready(lines)` says whether the lines hold what the job needs. The live lines are waited for until they do, or until they stop growing for
    `SETTLE_QUIET` seconds, at most `SETTLE_MAX`; then the printer's own store, which holds every line before the command's answer is sent, is read.
    The fuller of the two is used. Without `ready` any heard line counts.
    """
    ready = ready or bool
    lines = heard.snapshot()
    deadline = time.monotonic() + SETTLE_MAX
    quiet_since = time.monotonic()
    while (not ready(lines) and time.monotonic() < deadline
           and time.monotonic() - quiet_since < SETTLE_QUIET):
        time.sleep(0.05)
        more = heard.snapshot()
        if len(more) != len(lines):
            quiet_since = time.monotonic()
        lines = more
    if ready(lines):
        return lines
    stored = mock_moonraker.responses_after(command)
    return stored if len(stored) >= len(lines) else lines


def _has_pid(lines):
    return calibrate_read.parse_pid(lines) is not None or bool(calibrate_read.errors_in(lines))


def _has_shaper_run(lines):
    """Both axes have their selected shaper, or the printer said it failed."""
    axes = calibrate_read.parse_shaper(lines)
    return (all(axes.get(letter, {}).get("selected") for letter in ("x", "y"))
            or bool(calibrate_read.errors_in(lines)))


def _has_shaper_state(lines):
    return (len(calibrate_read.parse_shaper_state(lines) or {}) >= 2
            or bool(calibrate_read.errors_in(lines)))


def _pid_from_reading(heater):
    """The values a heater holds waiting for SAVE_CONFIG, read back from the printer: a second source when the replies were missed."""
    try:
        reading = mock_moonraker.printer_reading("calibration")
    except Exception:                       # noqa: BLE001 - a second source only
        return None
    for row in (reading.get("heads") or []) + ([reading["bed"]] if reading.get("bed") else []):
        if row.get("heater") == heater:
            return row.get("pid_pending")
    return None


def _run_pid(job, plan):
    state, message = "done", None
    began = time.monotonic()
    try:
        with mock_moonraker.use_printer(job["printer"]):
            try:
                _step(
                    job, "tune", "doing",
                    f"The printer is heating {plan['label'].lower()} to {plan['target']:g} °C and "
                    "cycling it. This takes several minutes and only Halt stops it")
                with mock_moonraker.listen_responses() as heard:
                    printer_control.run_pid(plan)
                seconds = int(time.monotonic() - began)
                _set(job, seconds=seconds)
                _step(job, "tune", "done",
                      f"The printer finished in {seconds // 60} min {seconds % 60} s")
                _step(job, "read", "doing")
                lines = _heard(heard, plan["script"], _has_pid)
                values = calibrate_read.parse_pid(lines) or _pid_from_reading(plan["heater"])
                if values:
                    _step(job, "read", "done", "Kp %.3f, Ki %.3f, Kd %.3f" %
                          (values["kp"], values["ki"], values["kd"]))
                else:
                    errors = calibrate_read.errors_in(lines)
                    if errors:
                        raise RuntimeError(errors[-1])
                    _step(
                        job, "read", "done",
                        "The printer finished, but Deja Vu1 did not hear the numbers. The Console "
                        "shows them"
                    )
                _step(job, "keep", "doing")
                row = calibrate_records.add_pid(job["printer"], job["demo"], plan["heater"],
                                                plan["label"], plan["target"], values, plan["kept"],
                                                seconds)
                _set(job,
                     entry_id=row["id"],
                     result={
                         "values": row["values"], "kept": plan["kept"], "target_c": plan["target"]
                     })
                _step(job, "keep", "done", "Kept with today's date")
            except Exception as exc:        # noqa: BLE001 - a refusal or a failure is shown in the printer's own words
                state, message = "failed", str(exc) or exc.__class__.__name__
                _fail_step(job)
    except Exception as exc:                # noqa: BLE001 - the printer vanished from the fleet mid-run
        state, message = "failed", str(exc) or exc.__class__.__name__
    _finish(job, state, message)


def _run_shaper(job, plan):
    state, message = "done", None
    began = time.monotonic()
    try:
        with mock_moonraker.use_printer(job["printer"]):
            try:
                _step(
                    job, "shake", "doing",
                    "The printer is homing, picking up its first head (T0) and shaking it along X, "
                    "then Y. This takes a few minutes and only Halt stops it")
                with mock_moonraker.listen_responses() as heard:
                    printer_control.run_shaper(plan)
                seconds = int(time.monotonic() - began)
                _set(job, seconds=seconds)
                lines = _heard(heard, plan["script"], _has_shaper_run)
                axes = calibrate_read.parse_shaper(lines)
                _step(job, "shake", "done",
                      f"The printer finished in {seconds // 60} min {seconds % 60} s")
                if not axes:
                    errors = calibrate_read.errors_in(lines)
                    if errors:
                        raise RuntimeError(errors[-1])
                _step(job, "read", "doing")
                now = None
                with mock_moonraker.listen_responses() as said:
                    printer_control.shaper_read(after_run=True)
                now = calibrate_read.parse_shaper_state(
                    _heard(said, "SET_INPUT_SHAPER", _has_shaper_state))
                for letter, v in (now or {}).items():
                    axes.setdefault(letter, {
                        "fits": [], "recommended": None, "selected": None, "default_used": False
                    })["now"] = {"type": v["type"], "freq": v["freq"]}
                if not axes:
                    raise RuntimeError(
                        "The printer finished, but said nothing Deja Vu1 could read. The Console "
                        "shows what it printed"
                    )
                _step(
                    job, "read", "done",
                    ", ".join(f"{k.upper()}: {(v.get('now') or v.get('selected'))['type']} "
                              f"{(v.get('now') or v.get('selected'))['freq']:g} Hz"
                              for k, v in sorted(axes.items())
                              if v.get("now") or v.get("selected")))
                _step(job, "keep", "doing")
                made = calibrate_records.add_shaper(job["printer"], job["demo"], "calibrated", axes,
                                                    seconds)
                _set(job, entry_id=made["entry"]["id"], result={"axes": made["entry"]["axes"]})
                _step(job, "keep", "done", "Kept with today's date")
            except Exception as exc:        # noqa: BLE001 - a refusal or a failure is shown in the printer's own words
                state, message = "failed", str(exc) or exc.__class__.__name__
                _fail_step(job)
    except Exception as exc:                # noqa: BLE001
        state, message = "failed", str(exc) or exc.__class__.__name__
    _finish(job, state, message)


def read_shaper():
    """Ask the printer which input shaper it uses now and keep that as a record (a bare SET_INPUT_SHAPER changes nothing). Returns the record."""
    printer_id = _printer_id()
    if running(printer_id):
        raise ValueError(busy_words(printer_id))
    with mock_moonraker.listen_responses() as said:
        printer_control.shaper_read()
    now = calibrate_read.parse_shaper_state(_heard(said, "SET_INPUT_SHAPER", _has_shaper_state))
    if not now:
        raise ValueError(
            "The printer answered, but not with a vibration compensation Deja Vu1 could read")
    demo = not mock_moonraker.is_real(printer_id)
    made = calibrate_records.add_shaper(
        printer_id, demo, "read",
        {k: {"now": {"type": v["type"], "freq": v["freq"]}} for k, v in now.items()})
    return {"entry": made["entry"], "new": made["new"], "now": now}


def _fail_step(job):
    with _lock:
        for s in job["steps"]:
            if s["state"] == "doing":
                s["state"] = "failed"


def _finish(job, state, message):
    with _lock:
        for s in job["steps"]:
            if s["state"] == "waiting" and state != "done":
                s["state"] = "skipped"
        job.update(state=state, message=message, finished_at=int(time.time()))


def reset():
    """Forget every job (tests). A running one finishes by itself."""
    with _lock:
        _jobs.clear()

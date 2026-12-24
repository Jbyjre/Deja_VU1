"""
mock_calibrate.py: the practice printers' side of the calibration helpers.

A simulated printer answers the same readings and the same three commands as a real U1 (`PID_CALIBRATE`, `SHAPER_CALIBRATE` and a bare
`SET_INPUT_SHAPER`), in the same words, so the helpers run end to end on demo data. Everything it makes up is demo data: the figures follow no
physics (they come from the heater, the target and how many times the run was repeated) and the reading says `demo: true`. A real printer
never reaches this file: `mock_moonraker` only calls it for a simulated printer.

A run takes `SIM_SECONDS` of real time, so a page sees it working; tests set it to 0.
"""
import re
import threading
import time

import calibrate_read

SIM_SECONDS = 1.5
ACTIONS = ("pid_calibrate", "shaper_calibrate", "shaper_read")
_PID = re.compile(r"^PID_CALIBRATE HEATER=([a-z0-9_]+) TARGET=([0-9.]+)$", re.I)

# What the U1's own Klipper starts with when its config sets nothing (input_shaper.py: shaper_freq_x 54, shaper_freq_y 47.5, damping 0.1).
START_SHAPER = {
    "x": {"type": "mzv", "freq": 54.0, "damping": 0.1},
    "y": {"type": "mzv", "freq": 47.5, "damping": 0.1}
}
START_OFFSETS = {
    "T0": [0.0, 0.0, 0.0], "T1": [0.18, -0.07, 0.03], "T2": [-0.12, 0.21, -0.05],
    "T3": [0.05, -0.16, 0.08]
}
HEATERS = {"T0": "extruder", "T1": "extruder1", "T2": "extruder2", "T3": "extruder3"}


class SimListener:
    """The same interface as `moonraker_calibrate.ResponseListener`, for a simulated printer."""

    def __init__(self, printer):
        self._printer, self.lines, self._lock = printer, [], threading.Lock()

    def feed(self, line):
        with self._lock:
            self.lines.append(str(line))

    def snapshot(self):
        with self._lock:
            return list(self.lines)

    def close(self):
        with self._printer.lock:
            taps = getattr(self._printer, "_sim_taps", [])
            if self in taps:
                taps.remove(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def listen(printer):
    listener = SimListener(printer)
    with printer.lock:
        if not hasattr(printer, "_sim_taps"):
            printer._sim_taps = []
        printer._sim_taps.append(listener)
    return listener


def _say(printer, text):
    """Print a reply the way Klipper does ("// " in front of each line) to everything listening, and into the console."""
    with printer.lock:
        taps = list(getattr(printer, "_sim_taps", []))
        printer.log("response", text.replace("\n", " · ")[:300])
    for tap in taps:
        tap.feed("// " + text.replace("\n", "\n// "))


def reading(printer):
    """The calibration card's reading of a practice printer, in the shape `calibrate_read.build_reading` gives."""
    with printer.lock:
        live = printer.live
        tuning = live.setdefault("tuning", {})
        heads = {
            label: HEATERS[label]
            for label in sorted(live.get("toolheads") or {})
            if label in HEATERS
        }
        offsets = tuning.get("head_offsets") or START_OFFSETS
        status, settings = {}, {}
        for label, name in heads.items():
            h = live["toolheads"][label]
            status[name] = {
                "temperature": h.get("temperature"), "target": h.get("target_temperature"),
                "extruder_offset": list(offsets.get(label) or [0.0, 0.0, 0.0]),
                "pressure_advance": h.get("pressure_advance"), "smooth_time": h.get("smooth_time")
            }
            settings[name] = {
                "max_temp": 300.0, "min_temp": 0.0, "control": "pid", "ignore_pid_json": False,
                "allow_pid_calibrate": True
            }
        status["heater_bed"] = {
            "temperature": live.get("bed_temperature"), "target": live.get("bed_target")
        }
        settings["heater_bed"] = {
            "max_temp": 120.0, "min_temp": 0.0, "control": "pid", "ignore_pid_json": False,
            "allow_pid_calibrate": True
        }
        settings["resonance_tester"] = {"accel_chip": "demo accelerometer"}
        settings["input_shaper"] = {}
        pending = {}
        for heater, v in (tuning.get("pid_pending") or {}).items():
            pending[heater] = {
                "control": "pid", "pid_Kp": str(v["kp"]), "pid_Ki": str(v["ki"]),
                "pid_Kd": str(v["kd"])
            }
        status["configfile"] = {
            "save_config_pending": bool(pending), "save_config_pending_items": pending
        }
        status["machine_state_manager"] = {
            "main_state": 5 if tuning.get("sim_busy") == "shaper" else 0
        }
        status["extruder_offset_calibration"] = {"calibration_step": "idle"}
    out = calibrate_read.build_reading(heads, status, calibrate_read.settings_facts(settings),
                                       set(calibrate_read.COMMANDS), True)
    out["demo"] = True
    return out


def _pid_numbers(heater, target, runs):
    seed = sum(ord(c) for c in heater) + int(target) + 7 * runs
    return {
        "kp": round(18.0 + (seed % 90) / 7.0, 3), "ki": round(0.9 + (seed % 23) / 17.0, 3),
        "kd": round(80.0 + (seed % 131) / 1.3, 3)
    }


def _wait(seconds):
    if seconds > 0:
        time.sleep(seconds)


def simulate(printer, action, script):
    """Run one calibration command on a practice printer: say what the real printer says, change what it would change, return its state."""
    script = " ".join(str(script or "").split())
    with printer.lock:
        printer.check_link(action)
        printer.check_failure(action)
        live = printer.live
        tuning = live.setdefault("tuning", {})
    if action == "pid_calibrate":
        m = _PID.match(script)
        if not m:
            raise ValueError("The practice printer did not understand that tuning command")
        heater, target = m.group(1).lower(), float(m.group(2))
        known = set(HEATERS.values()) | {"heater_bed"}
        if heater not in known:
            raise ValueError(f"Unknown heater {heater}")
        _wait(SIM_SECONDS)
        with printer.lock:
            runs = int((tuning.setdefault("pid_runs", {})).get(heater, 0)) + 1
            tuning["pid_runs"][heater] = runs
            values = _pid_numbers(heater, target, runs)
            tuning.setdefault("pid_pending", {})[heater] = values
        _say(
            printer,
            "PID parameters: pid_Kp=%.3f pid_Ki=%.3f pid_Kd=%.3f\n"
            "The SAVE_CONFIG command will update the printer config file\n"
            "with these parameters and restart the printer." %
            (values["kp"], values["ki"], values["kd"]))
    elif action == "shaper_calibrate":
        with printer.lock:
            tuning["sim_busy"] = "shaper"
            live["homed_axes"] = "xyz"
            runs = int(tuning.get("shaper_runs") or 0) + 1
            tuning["shaper_runs"] = runs
        try:
            _wait(SIM_SECONDS)
            now = {}
            for letter, base in (("x", 51.0 + 0.4 * runs), ("y", 40.0 + 0.3 * runs)):
                fits = (("zv", base + 1.6, 4.0, 0.132), ("mzv", base, 0.0, 0.170),
                        ("ei", base + 6.2, 0.0, 0.188))
                for kind, freq, vib, smooth in fits:
                    _say(
                        printer,
                        f"Fitted shaper '{kind}' frequency = {freq:.1f} Hz (vibrations = "
                        f"{vib:.1f}%, smoothing ~= {smooth:.3f})"
                    )
                _say(
                    printer,
                    f"Recommended shaper_type_{letter} = mzv, shaper_freq_{letter} = {base:.1f} Hz")
                _say(printer,
                     f"Selected shaper_type_{letter} = mzv, shaper_freq_{letter} = {base:.1f} Hz")
                now[letter] = {"type": "mzv", "freq": round(base, 1), "damping": 0.1}
            with printer.lock:
                tuning["shaper"] = now
        finally:
            with printer.lock:
                tuning["sim_busy"] = None
    elif action == "shaper_read":
        with printer.lock:
            now = tuning.get("shaper") or START_SHAPER
        for letter in ("x", "y"):
            v = now[letter]
            _say(
                printer, "shaper_type_%s:%s shaper_freq_%s:%.3f damping_ratio_%s:%.6f" %
                (letter, v["type"], letter, v["freq"], letter, v["damping"]))
    else:
        raise ValueError(f"Unknown calibration action {action}")
    with printer.lock:
        printer.log(action, script)
        return printer.snapshot()


def drift_offsets(printer, head, axis, mm):
    """A test and demo hook: move one head's reported offset by `mm`, as a hot end change would."""
    with printer.lock:
        tuning = printer.live.setdefault("tuning", {})
        offsets = {k: list(v) for k, v in (tuning.get("head_offsets") or START_OFFSETS).items()}
        offsets[head]["XYZ".index(axis)] = round(offsets[head]["XYZ".index(axis)] + float(mm), 4)
        tuning["head_offsets"] = offsets

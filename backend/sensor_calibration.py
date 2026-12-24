"""
sensor_calibration.py
=====================

Turns a companion's raw channel counts into a colour, from references the owner records in the sensor's
own housing. The companion (a Pico W) only has to send raw counts; the calibration lives here, versioned
by what was recorded, so replacing or moving a sensor can never reuse an old one.

What a calibration is
---------------------
* A white reference: the counts the sensor reads from a white target in the housing, with its light on.
* An optional dark reference: the counts with nothing in front of the sensor (removes the sensor's offset).
* Each later sample is divided channel by channel by the white reference (after removing the dark one), which
  gives how much of the light that channel's band came back from the sample. A flat 100 % is the white target.

* The darkest values seen. No strand is darker than black, so a steady reading below the dark reference shows that
  the reference had light in it (a white holder does that: an empty one throws light back that a strand blocks). The
  lower value then takes the reference's place, band by band, until the dark reference is recorded again.

From reflectance to a colour
----------------------------
* TCS34725 (red, green, blue, clear): the three ratios are the colour's linear red, green and blue.
* AS7341 (eight visible bands, 415 to 680 nm): the eight ratios are joined into a spectrum, weighted by a
  daylight-like light and the eye's colour-matching curves, and converted to sRGB. The curves are the
  multi-lobe fit in Table 1 of Wyman, Sloan and Shirley, "Simple Analytic Approximations to the CIE XYZ Color
  Matching Functions", Journal of Computer Graphics Techniques 2(2), 2013. The white reference maps to white.

What this does not do
---------------------
It does not measure accuracy: that needs bench readings on known colours. The confidence values below are a
display policy (as in companion_sensor.py), not a measurement. A colour does not identify a material.
"""

import hashlib
import json
import math
import os
import threading
import time

import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "colour_calibrations.json")
_lock = threading.RLock()

IDENTITY = ("device_id", "channel_id", "sensor_id", "sensor_model")
# Settings that change how bright the counts are belong to a reference: a white reference taken at gain 16 says
# nothing about a sample read at gain 64. These change only how steady a reading is, so they do not count.
NEUTRAL_SETTINGS = ("average",)
STEPS = ("white", "dark", "clear")
HIGH_CONFIDENCE = 0.9
LOW_CONFIDENCE = 0.5          # below companion_sensor.MIN_CONFIDENCE: shown as "low confidence"
# a sample this much brighter than the white target means the set-up moved
ABOVE_WHITE = 1.3

# Centre wavelength in nm of the AS7341's eight visible channels (ams datasheet; clear and NIR are not used).
AS7341_BANDS = (("f1", 415), ("f2", 445), ("f3", 480), ("f4", 515),
                ("f5", 555), ("f6", 590), ("f7", 630), ("f8", 680))
RGB_CHANNELS = ("r", "g", "b")
MODELS = {"AS7341": "spectral", "TCS34725": "rgb"}

_D65_WHITE = (0.95047, 1.0, 1.08883)
_XYZ_TO_RGB = ((3.2404542, -1.5371385, -0.4985314),
               (-0.9692660, 1.8760108, 0.0415560),
               (0.0556434, -0.2040259, 1.0572252))


def _lobe(wave, centre, below, above):
    t = (wave - centre) * (below if wave < centre else above)
    return math.exp(-0.5 * t * t)


def _cmf(wave):
    """CIE 1931 x, y, z at one wavelength: the multi-lobe fit, Table 1 of the paper named above."""
    x = (0.362 * _lobe(wave, 442.0, 0.0624, 0.0374) + 1.056 * _lobe(wave, 599.8, 0.0264, 0.0323)
         - 0.065 * _lobe(wave, 501.1, 0.0490, 0.0382))
    y = 0.821 * _lobe(wave, 568.8, 0.0213, 0.0247) + 0.286 * _lobe(wave, 530.9, 0.0613, 0.0322)
    z = 1.217 * _lobe(wave, 437.0, 0.0845, 0.0278) + 0.681 * _lobe(wave, 459.0, 0.0385, 0.0725)
    return x, y, z


def _daylight(wave):
    """A 6504 K black body: close to daylight in shape. The white reference removes what is left."""
    metres = wave * 1e-9
    return metres ** -5 / (math.exp(1.4388e-2 / (metres * 6504.0)) - 1.0)


_WAVES = tuple(range(400, 705, 5))
_WEIGHTS = []
for _w in _WAVES:
    _x, _y, _z = _cmf(_w)
    _light = _daylight(_w)
    _WEIGHTS.append((_light * _x, _light * _y, _light * _z))
_SCALE = sum(w[1] for w in _WEIGHTS)
_WHITE_XYZ = tuple(sum(w[i] for w in _WEIGHTS) / _SCALE for i in range(3))


def _srgb_byte(linear):
    linear = min(1.0, max(0.0, linear))
    value = 12.92 * linear if linear <= 0.0031308 else 1.055 * linear ** (1 / 2.4) - 0.055
    return int(round(255 * min(1.0, max(0.0, value))))


def _hex(linear_rgb):
    return "#{:02x}{:02x}{:02x}".format(*(_srgb_byte(v) for v in linear_rgb))


def _spectrum_to_linear_rgb(reflectance):
    """Eight band ratios to linear sRGB. A flat ratio of 1 gives white; a flat 0.5 gives mid grey."""
    centres = [wave for _, wave in AS7341_BANDS]
    xyz = [0.0, 0.0, 0.0]
    for wave, weight in zip(_WAVES, _WEIGHTS):
        if wave <= centres[0]:
            ratio = reflectance[0]
        elif wave >= centres[-1]:
            ratio = reflectance[-1]
        else:
            i = max(k for k in range(len(centres) - 1) if centres[k] <= wave)
            span = (wave - centres[i]) / float(centres[i + 1] - centres[i])
            ratio = reflectance[i] + span * (reflectance[i + 1] - reflectance[i])
        for axis in range(3):
            xyz[axis] += ratio * weight[axis] / _SCALE
    # Scale so the white target lands exactly on the sRGB white point.
    xyz = [xyz[axis] * _D65_WHITE[axis] / _WHITE_XYZ[axis] for axis in range(3)]
    return [sum(_XYZ_TO_RGB[row][axis] * xyz[axis] for axis in range(3)) for row in range(3)]


def _norm(values):
    return {str(name).lower(): float(number) for name, number in (values or {}).items()}


def _kind(model):
    kind = MODELS.get(str(model).upper())
    if kind is None:
        raise ValueError("This calibration covers the AS7341 and the TCS34725. "
                         "Another sensor has to report its own colour")
    return kind


def _names(kind):
    return [name for name, _ in AS7341_BANDS] if kind == "spectral" else list(RGB_CHANNELS)


def colour_from(model, white, dark, raw):
    """
    The colour of one sample against its references: returns (hex, flags).
    Raises ValueError, in words, for a missing channel or a white reference that is not brighter than the dark one.
    """
    kind = _kind(model)
    names = _names(kind)
    white, dark, raw = _norm(white), _norm(dark), _norm(raw)
    missing = [name for name in names if name not in raw or name not in white]
    if missing:
        raise ValueError("The sensor's raw values are missing channels: " + ", ".join(missing))
    ratio = []
    for name in names:
        floor = dark.get(name, 0.0)
        span = white[name] - floor
        if span <= 0:
            raise ValueError(
                f"The white reference is not brighter than the dark one at {_nm(name)}. Record the "
                "white reference with the white target in place and the dark one with it taken "
                "away, and check that the sensor's light is on")
        ratio.append(max(0.0, (raw[name] - floor) / span))
    flags = []
    if max(ratio) > ABOVE_WHITE:
        flags.append("above_white")
        ratio = [min(value, ABOVE_WHITE) for value in ratio]
    ratio = [min(1.0, value) for value in ratio]
    linear = ratio if kind == "rgb" else _spectrum_to_linear_rgb(ratio)
    return _hex(linear), flags


def darkest(dark, samples):
    """The dark reference with every band lowered to the darkest of `samples` that read below it (see the top)."""
    if not dark:
        return dark
    lowest = _norm(dark)
    for sample in samples:
        for name, value in _norm(sample).items():
            if name in lowest and value < lowest[name]:
                lowest[name] = value
    return lowest


def _nm(name):
    """A band's wavelength for a sentence ("f1" is 415 nm); any other channel keeps its own name."""
    return next((f"{nm} nm" for band, nm in AS7341_BANDS if band == name), name)


BRIGHT_ENOUGH = 10.0   # a white reference under this share of the chip's range gives noisy colours
NEAR_THE_TOP = 85.0    # a white reference over this leaves little room before a bright strand clips
# a dark reference this share of the white one's brightest band means light gets in
LIGHT_LEAK = 15.0

# a value below the dark reference counts once this many readings in a row agree on it
STEADY_READINGS = 3
STEADY_WITHIN = 0.03   # ... within this share of each other
# below this share of the dark reference the light failed or a wire came off: not a strand
LIGHT_OUT = 0.25
_recent = {}           # (printer, head) -> the newest raw readings, for the steadiness check only


def reference_notes(model, step, raw, settings, white=None, dark_dropped=False):
    """
    What a person should know about a reference that was just recorded and kept: how bright it read and whether
    that is likely to give steady colours. Advice only; the reference stands. `white` is the white reference's
    counts when one exists (a dark reference is judged against it).
    """
    names = _names(_kind(model))
    full = float((settings or {}).get("full_scale") or 65535)
    top = max(_norm(raw).get(name, 0.0) for name in names)
    level = round(100.0 * top / full, 1)
    notes = []
    if step == "white":
        if level < BRIGHT_ENOUGH:
            notes.append(
                "The white reading is at %s %% of the chip's range. That works, but colours come "
                "out steadier with the white near 50 %%. Put the white target closer, press Find "
                "the right brightness and record the white reference again." % level)
        elif level > NEAR_THE_TOP:
            notes.append(
                "The white reading is at %s %% of the chip's range, close to the top, so a bright "
                "strand could clip. Press Find the right brightness and record the white reference "
                "again."
                % level)
        if dark_dropped:
            notes.append(
                "The brightness changed since the dark reference, so that one was cleared. Record "
                "the dark reference again.")
    elif step == "dark" and white:
        white_top = max(_norm(white).get(name, 0.0) for name in names)
        share = round(100.0 * top / white_top, 1) if white_top > 0 else 0.0
        if share > LIGHT_LEAK:
            notes.append(
                "The dark reading is %s %% as bright as the white one, so light is reaching the "
                "sensor. Put your blackest filament in the holder, close the lid and record it "
                "again. If you leave it, the first strand that reads darker takes its "
                "place." % share)
    return {"step": step, "level_percent": level, "notes": notes}


def _signature(settings):
    if not settings:
        return None
    return {key: value for key, value in settings.items() if key not in NEUTRAL_SETTINGS}


def same_settings(first, second):
    """Were two readings taken with the sensor set the same way? No settings at all counts as one way."""
    return _signature(first) == _signature(second)


def _say_settings(settings):
    settings = _signature(settings)
    if not settings:
        return "no settings reported"
    parts = []
    if "gain" in settings:
        parts.append("gain %s" % settings["gain"])
    if settings.get("led") is False:
        parts.append("light off")
    elif "led_ma" in settings:
        parts.append("light %s mA" % settings["led_ma"])
    if not parts:
        parts = ["%s %s" % (key, settings[key]) for key in sorted(settings)]
    return ", ".join(parts)


def _calibration_id(entry):
    body = json.dumps({key: entry.get(key) for key in ("identity", "white", "dark")},
                      sort_keys=True)
    return "dv1-" + hashlib.sha1(body.encode("utf-8")).hexdigest()[:8]  # nosec B324: a short label for a calibration, not a security check


def _load():
    return storage.load_json(_PATH, {})


def _entry_for(data, printer_id, toolhead, identity):
    entry = (data.get(printer_id) or {}).get(toolhead)
    if entry and all(entry["identity"].get(key) == identity.get(key) for key in IDENTITY):
        return entry
    return None


def head_status(printer_id, binding, latest_settings=False):
    """
    Where this head's calibration stands, in words a person can act on. `latest_settings` is the settings of the
    head's newest reading (None when it reported none); leave it False when there is no reading to compare.
    """
    identity = {key: binding[key] for key in IDENTITY}
    if str(identity["sensor_model"]).upper() not in MODELS:
        return {
            "state": "unsupported", "supported": False, "has_white": False, "has_dark": False,
            "id": None,
            "message": "Deja Vu1 calibrates the AS7341 and the TCS34725. This sensor has to report "
                       "its own colour."
        }
    with _lock:
        entry = _entry_for(_load(), printer_id, binding["toolhead"], identity)
    if not entry or not entry.get("white"):
        had_dark = bool(entry and entry.get("dark"))
        return {
            "state": "needs_white" if had_dark else "none", "supported": True, "id": None,
            "has_white": False, "has_dark": had_dark, "updated_at": entry
            and entry.get("updated_at"),
            "message": "Put the white target in the housing, wait for a reading, then record the "
                       "white reference. For the optional dark reference, empty the housing and "
                       "record that."
        }
    if (latest_settings is not False
            and not same_settings(entry["white"].get("settings"), latest_settings)):
        return {
            "state": "settings_changed", "supported": True, "id": None, "has_white": True,
            "has_dark": bool(entry.get("dark")), "updated_at": entry.get("updated_at"),
            "message": "The sensor's settings changed since the white reference was recorded (then "
                       "%s, now %s). Record the white reference again." %
            (_say_settings(entry["white"].get("settings")), _say_settings(latest_settings))
        }
    return {
        "state": "ready", "supported": True, "id": _calibration_id(entry), "has_white": True,
        "has_dark": bool(entry.get("dark")), "updated_at": entry.get("updated_at"),
        "message": "Calibrated against a white reference." +
        ("" if entry.get("dark") else " A dark reference is optional; it improves dark colours.")
    }


def record_reference(printer_id, toolhead, identity, step, raw, captured_at, settings=None):
    """Keep one reference for a head's sensor, or clear them all (step "clear"). Returns the head's status."""
    if step not in STEPS:
        raise ValueError("Choose white, dark or clear")
    binding = dict(identity, toolhead=toolhead)
    kind = _kind(identity["sensor_model"])
    with _lock:
        data = _load()
        if step == "clear":
            (data.get(printer_id) or {}).pop(toolhead, None)
            if printer_id in data and not data[printer_id]:
                del data[printer_id]
            storage.save_json(_PATH, data)
            return head_status(printer_id, binding)
        values = _norm(raw)
        missing = [name for name in _names(kind) if name not in values]
        if missing:
            raise ValueError("The sensor's raw values are missing channels: " + ", ".join(missing))
        entry = _entry_for(data, printer_id, toolhead, identity) or {
            "identity": {key: identity[key] for key in IDENTITY}, "white": None, "dark": None}
        if (step == "dark" and entry["white"]
                and not same_settings(entry["white"].get("settings"), settings)):
            raise ValueError(
                "The white reference was recorded with %s and this reading used %s. Record the dark "
                "reference with the same settings." %
                (_say_settings(entry["white"].get("settings")), _say_settings(settings)))
        if (step == "white" and entry["dark"]
                and not same_settings(entry["dark"].get("settings"), settings)):
            # a dark reference from other settings would be wrong for this white one
            entry["dark"] = None
        if step == "dark" or not entry["dark"]:
            # what was learnt belonged to the dark reference that is being replaced
            entry.pop("darkest", None)
            _recent.pop((printer_id, toolhead), None)
        entry[step] = {"raw": values, "captured_at": captured_at, "settings": settings}
        entry["updated_at"] = time.time()
        if entry["white"]:
            colour_from(identity["sensor_model"], entry["white"]["raw"],
                        (entry["dark"] or {}).get("raw"), entry["white"]["raw"])
        data.setdefault(printer_id, {})[toolhead] = entry
        storage.save_json(_PATH, data)
    return head_status(printer_id, binding)


def _floor(entry):
    """The dark values in force: the dark reference, lowered by the darkest strands seen since it was recorded."""
    dark = (entry.get("dark") or {}).get("raw")
    return darkest(dark, [entry["darkest"]]) if dark and entry.get("darkest") else dark


def _notice_darker(printer_id, toolhead, entry, raw):
    """Keep the bands of a steady reading that are darker than the dark values in force. Returns True when it did."""
    values = _norm(raw)
    key = (printer_id, toolhead)
    recent = _recent[key] = (_recent.get(key, []) + [values])[-STEADY_READINGS:]
    floor = _norm(_floor(entry))
    if not floor or len(recent) < STEADY_READINGS:
        return False
    lower = {}
    for name in _names(_kind(entry["identity"]["sensor_model"])):
        seen = [row.get(name) for row in recent]
        if name not in floor or None in seen:
            return False
        mean = sum(seen) / len(seen)
        if (max(seen) - min(seen) > STEADY_WITHIN * max(mean, 1.0)
                or mean < LIGHT_OUT * entry["dark"]["raw"][name]):
            return False
        if mean < floor[name] * (1 - STEADY_WITHIN):
            lower[name] = round(mean, 2)
    if lower:
        entry["darkest"] = {**(entry.get("darkest") or {}), **lower}
    return bool(lower)


def apply(printer_id, toolhead, identity, raw, settings=None, steady=False):
    """
    A calibrated colour for a sample, or None when this exact sensor has no white reference at these settings.
    `steady` says the sensor raised no flag on this reading, so it may show that the dark reference was too bright.
    """
    with _lock:
        data = _load()
        entry = _entry_for(data, printer_id, toolhead, identity)
        if (not entry or not entry.get("white")
                or not same_settings(entry["white"].get("settings"), settings)):
            return None
        if steady and entry.get("dark") and _notice_darker(printer_id, toolhead, entry, raw):
            storage.save_json(_PATH, data)
    try:
        colour, flags = colour_from(identity["sensor_model"], entry["white"]["raw"], _floor(entry),
                                    raw)
    except ValueError:
        return None
    return {
        "hex": colour, "calibration_id": _calibration_id(entry),
        "confidence": LOW_CONFIDENCE if flags else HIGH_CONFIDENCE, "source": "deja-vu1",
        "flags": flags
    }


def references(printer_id, toolhead, identity):
    """The white and dark references in force for a head's sensor (their raw counts and the settings they were taken at), or None."""
    with _lock:
        entry = _entry_for(_load(), printer_id, toolhead, identity)
    if not entry or not entry.get("white"):
        return None
    return {"id": _calibration_id(entry), "white": entry["white"]["raw"], "dark": _floor(entry),
            "settings": entry["white"].get("settings")}


def reconcile(assigned):
    """
    Drop every calibration whose sensor is no longer assigned to that head exactly as it was: a replaced chip,
    a moved channel, a removed assignment or a deleted printer. `assigned` is {printer_id: [bindings]}.
    """
    with _lock:
        data = _load()
        changed = False
        for printer_id in list(data):
            heads = {row["toolhead"]: row for row in assigned.get(printer_id, [])}
            for toolhead in list(data[printer_id]):
                row = heads.get(toolhead)
                saved = data[printer_id][toolhead]["identity"]
                if row is None or any(row.get(key) != saved.get(key) for key in IDENTITY):
                    del data[printer_id][toolhead]
                    changed = True
            if not data[printer_id]:
                del data[printer_id]
                changed = True
        if changed:
            storage.save_json(_PATH, data)

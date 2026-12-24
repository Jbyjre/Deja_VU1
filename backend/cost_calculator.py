"""Estimates what a print costs: filament priced per material plus electricity.

cost_history() covers finished prints, estimate_current_job() the one running,
and current_job() is the same for the API ({"printing": false} when idle). The
grams of a running job come from its progress and the power draw is a flat
wattage the user sets, so these are estimates and the API says so.
"""

import json
import math
import os

import mock_moonraker
import storage

_DATA_DIR = storage.DATA_DIR
_SETTINGS_PATH = os.path.join(_DATA_DIR, "cost_settings.json")

_DEFAULT_SETTINGS = {
    # $ per kilogram of filament, by material. A material not listed here
    # falls back to _FALLBACK_PRICE.
    "filament_price_per_kg": {
        "PLA": 20.0,
        "PETG": 25.0,
        "ABS": 22.0,
    },
    "electricity_rate_per_kwh": 0.15,
    "printer_watts": 250,
}

_FALLBACK_PRICE_PER_KG = 20.0

# Average grams per hour for a job still in progress. mock_moonraker makes its
# history with the same rate.
_ESTIMATED_GRAMS_PER_HOUR = 12.0


def _load_settings():
    if not os.path.exists(_SETTINGS_PATH):
        _save_settings(_DEFAULT_SETTINGS)
        return json.loads(json.dumps(_DEFAULT_SETTINGS))
    settings = storage.load_json(_SETTINGS_PATH, {})
    merged = json.loads(json.dumps(_DEFAULT_SETTINGS))
    merged.update({k: v for k, v in settings.items() if k != "filament_price_per_kg"})
    if "filament_price_per_kg" in settings:
        merged["filament_price_per_kg"].update(settings["filament_price_per_kg"])
    return merged


def _save_settings(settings):
    storage.save_json(_SETTINGS_PATH, settings)


def get_settings():
    return _load_settings()


def _amount(value, what):
    """A price or rate as a number of zero or more. Raises with the reason
    otherwise."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = math.nan
    if not math.isfinite(number):
        raise ValueError(f"{what} must be a number")
    if number < 0:
        raise ValueError(f"{what} can't be negative")
    return number


def _price_key(prices, material):
    """The table's own spelling of a material, matched ignoring case and spaces."""
    want = str(material or "").strip().lower()
    return next((k for k in prices if k.strip().lower() == want), None)


def save_settings(updates):
    """Apply the known keys. `filament_price_per_kg` merges by material, so
    setting one price keeps the others."""
    settings = _load_settings()
    if "electricity_rate_per_kwh" in updates:
        settings["electricity_rate_per_kwh"] = _amount(
            updates["electricity_rate_per_kwh"], "The electricity rate"
        )
    if "printer_watts" in updates:
        settings["printer_watts"] = _amount(updates["printer_watts"], "The printer's wattage")
    if "filament_price_per_kg" in updates and isinstance(updates["filament_price_per_kg"], dict):
        for material, price in updates["filament_price_per_kg"].items():
            material = str(material).strip()
            if not material:
                continue
            # "pla" updates PLA and doesn't add a second entry
            key = _price_key(settings["filament_price_per_kg"], material) or material.upper()
            settings["filament_price_per_kg"][key] = _amount(price, f"The price of {key}")
    _save_settings(settings)
    return settings


def compute_job_cost(filament_type, filament_grams, duration_hours, settings=None):
    settings = settings or get_settings()
    prices = settings["filament_price_per_kg"]
    key = _price_key(prices, filament_type)
    price_per_kg = prices[key] if key else _FALLBACK_PRICE_PER_KG
    material_cost = (filament_grams / 1000.0) * price_per_kg
    energy_kwh = (settings["printer_watts"] / 1000.0) * duration_hours
    energy_cost = energy_kwh * settings["electricity_rate_per_kwh"]
    return {
        "filament_type": filament_type,
        "filament_grams": round(filament_grams, 1),
        "duration_hours": round(duration_hours, 2),
        "material_cost": round(material_cost, 2),
        "energy_cost": round(energy_cost, 2),
        "total_cost": round(material_cost + energy_cost, 2),
    }


def cost_history(filename=None, limit=10):
    """Cost for each of the most recent print jobs, newest first."""
    jobs = mock_moonraker.get_print_history()
    if filename:
        jobs = [j for j in jobs if j["filename"] == filename]
    jobs = list(reversed(jobs))[:limit]
    settings = get_settings()
    return [
        {
            "job_id": job["job_id"],
            "filename": job["filename"],
            "status": job["status"],
            "end_time": job["end_time"],
            **compute_job_cost(
                job["filament_type"], job["filament_used_grams"],
                job["print_duration_hours"], settings=settings),
        }
        for job in jobs
    ]


def estimate_current_job():
    """Estimated cost so far of the running print, with filament worked out from
    progress. Raises ValueError when nothing is printing."""
    state = mock_moonraker.get_printer_state()
    if state["state"] not in ("printing", "paused"):
        raise ValueError("Nothing is printing right now")

    duration_hours = state.get("print_duration_hours") or 0.0
    progress = state.get("progress") or 0.0
    job = mock_moonraker.get_current_job() or {}
    planned = job.get("filament_grams")
    if planned and planned > 0:
        # The file's own figure beats a flat grams-per-hour rate.
        total_estimated_grams = float(planned)
        elapsed_grams = total_estimated_grams * progress
        grams_source = "file"
    else:
        elapsed_grams = duration_hours * _ESTIMATED_GRAMS_PER_HOUR
        total_estimated_grams = elapsed_grams / progress if progress > 0 else elapsed_grams
        grams_source = "rate"

    requirements = mock_moonraker.get_current_job_requirements()
    materials = [r.get("expected_material") for r in requirements.get("required_filament", [])]
    filament_type = next((m for m in materials if m), None) or job.get("material") or "PLA"

    total_estimated_hours = duration_hours / progress if progress > 0 else duration_hours

    result = compute_job_cost(filament_type, total_estimated_grams, total_estimated_hours)
    result["filename"] = state["current_file"]
    result["progress"] = round(progress, 3)
    result["is_estimate"] = True
    result["grams_source"] = grams_source
    result["cost_so_far"] = compute_job_cost(
        filament_type, elapsed_grams, duration_hours)["total_cost"]
    return result


def current_job():
    """GET /api/cost/current. An idle printer is a normal answer without figures."""
    if mock_moonraker.get_printer_state()["state"] not in ("printing", "paused"):
        return {
            "printing": False,
            "message": "Nothing is printing right now, so there is no cost to estimate"
        }
    return {"printing": True, **estimate_current_job()}


def reset():
    """Restore default pricing. Useful for tests."""
    _save_settings(_DEFAULT_SETTINGS)
    return get_settings()

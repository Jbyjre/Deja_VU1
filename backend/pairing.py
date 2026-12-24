"""Pairs a phone or a second browser with this dashboard, without an account.

The desktop shows a short code; typing it on the phone adds the phone to the
paired devices and gives it a secret key in a cookie, of which only a hash is
stored here. `mode` (access.json) says who may use the dashboard: "anyone" on
the network (the default), "paired" (this computer and paired devices), or
"this_computer", where the network port also closes at the next start
(app._listen).

This computer at localhost is always let in, so nobody can lock themselves out.
A request through a tunnel's domain or a network address counts as another
device, even from this machine. Unpairing withdraws a key at once.
"""

import hashlib
import os
import secrets
import threading
import time
from datetime import datetime, timedelta
import storage

_DATA_DIR = storage.DATA_DIR
_DEVICES_PATH = os.path.join(_DATA_DIR, "paired_devices.json")
_ACCESS_PATH = os.path.join(_DATA_DIR, "access.json")
COOKIE = "dv_device"
COOKIE_DAYS = 365

CODE_TTL_MINUTES = 10
# Wrong guesses allowed per code, so nobody can try all million of them.
MAX_ATTEMPTS = 5
MAX_DEVICES = 50
MODES = ("anyone", "paired", "this_computer")
SEEN_SAVE_SECONDS = 300      # "last seen" is kept in memory and written to disk at most this often

_current_code = None
_code_expires_at = None
_failed_attempts = 0
_lock = threading.Lock()
# device id -> last request, seconds since 1970 (memory only between saves)
_seen = {}
_seen_saved = 0.0


def generate_code():
    global _current_code, _code_expires_at, _failed_attempts
    with _lock:
        _current_code = f"{secrets.randbelow(1_000_000):06d}"
        _code_expires_at = datetime.now() + timedelta(minutes=CODE_TTL_MINUTES)
        _failed_attempts = 0
    return {"code": _current_code, "expires_at": _code_expires_at.isoformat(timespec="seconds")}


def _load_devices():
    if not os.path.exists(_DEVICES_PATH):
        return []
    return storage.load_json(_DEVICES_PATH, [])


def _save_devices(devices):
    storage.save_json(_DEVICES_PATH, devices)


def redeem_code(code, device_name, replaces=None, address=None, agent=None):
    """Use the waiting code. `replaces` is the id this browser is already paired
    as, so pairing again swaps its key and doesn't list the phone twice.
    `address` and `agent` are kept so a device can be recognised in the list."""
    global _current_code, _code_expires_at, _failed_attempts
    with _lock:
        if _current_code is None or _code_expires_at is None:
            raise ValueError(
                "There's no pairing code waiting - it was already used, or none was made. "
                "Show a new one on the device that's already set up")
        if datetime.now() > _code_expires_at:
            raise ValueError("Pairing code has expired")
        if not secrets.compare_digest(str(code or "").strip(), _current_code):
            _failed_attempts += 1
            if _failed_attempts >= MAX_ATTEMPTS:
                _current_code = _code_expires_at = None
                raise ValueError("Too many wrong codes - show a new pairing code and try again")
            raise ValueError("Incorrect pairing code")
        devices = _load_devices()
        if replaces:
            devices = [d for d in devices if d.get("id") != replaces]
        if len(devices) >= MAX_DEVICES:
            # Checked before the code is used up, so the same code still works
            # after unpairing a device.
            raise ValueError(f"At most {MAX_DEVICES} paired devices - unpair one first")
        # Each code pairs one device, then it is used up.
        _current_code = _code_expires_at = None

        device_name = str(device_name or "").strip()[:40] or "New device"
        token = secrets.token_urlsafe(32)
        device = {
            "id": f"device-{secrets.token_hex(4)}",
            "name": device_name,
            "paired_at": datetime.now().isoformat(timespec="seconds"),
            "key_hash": _hash(token),
            "address": _short(address, 64),
            "agent": browser_name(agent),
        }
        device["last_seen"] = device["paired_at"]
        devices.append(device)
        _save_devices(devices)
        return {**_public(device), "token": token}


def _hash(token):
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def _public(device):
    return {k: v for k, v in device.items() if k != "key_hash"}


def device_for(token):
    """The paired device holding this key, or None."""
    if not token or len(str(token)) > 200:
        return None
    wanted = _hash(token)
    for d in _load_devices():
        if secrets.compare_digest(str(d.get("key_hash", "")), wanted):
            return _public(d)
    return None


def mode():
    """Who may use the dashboard: one of MODES. A file from before the choices
    existed reads by its old switch."""
    data = storage.load_json(_ACCESS_PATH, {})
    if data.get("mode") in MODES:
        return data["mode"]
    return "paired" if data.get("require_pairing") else "anyone"


def set_mode(new):
    if new not in MODES:
        raise ValueError(
            "Choose who may use Deja Vu1: any device, this computer and paired devices, or only "
            "this computer"
        )
    storage.save_json(_ACCESS_PATH, {"mode": new, "require_pairing": new != "anyone"})
    return mode()


def lock_enabled():
    """True when any device other than this computer is held back (the paired or
    the this-computer choice)."""
    return mode() != "anyone"


def set_lock(on):
    """The old on/off switch: on means paired devices (a stricter choice already
    made stays), off means anyone."""
    if not isinstance(on, bool):
        raise ValueError("Choose whether the device lock is on or off")
    set_mode(("paired" if mode() == "anyone" else mode()) if on else "anyone")
    return lock_enabled()


def _short(value, limit):
    return str(value or "").strip()[:limit] or None


def browser_name(agent):
    """A short description of a browser from its User-Agent text, such as "Chrome
    on Android". Nothing else is kept."""
    text = str(agent or "")
    if not text:
        return None
    system = next(
        (name for key, name in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"),
                                ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux"),
                                ("CrOS", "ChromeOS")) if key in text), None)
    # Order matters: Edge, Opera and Chrome all say "Chrome"; Chrome and Edge
    # both say "Safari".
    browser = next(
        (name for key, name in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"),
                                ("Chrome/", "Chrome"), ("CriOS/", "Chrome"), ("Safari/", "Safari"),
                                ("DejaVu1-sensor/", "Colour checker"),
                                ("Python-urllib", "A script")) if key in text), None)
    if browser and system and browser != "Colour checker":
        return f"{browser} on {system}"
    return browser or system or "Unknown browser"


def touch(device_id):
    """Note that a paired device just made a request. Kept in memory; the file is
    written at most every few minutes."""
    global _seen_saved
    now = time.time()
    with _lock:
        _seen[device_id] = now
        if now - _seen_saved < SEEN_SAVE_SECONDS:
            return
        _seen_saved = now
        stamps = dict(_seen)
    devices = _load_devices()
    for d in devices:
        if d.get("id") in stamps:
            d["last_seen"] = datetime.fromtimestamp(stamps[d["id"]]).isoformat(timespec="seconds")
    _save_devices(devices)


def list_devices():
    out = []
    for d in _load_devices():
        row = _public(d)
        stamp = _seen.get(d.get("id"))
        if stamp:
            row["last_seen"] = datetime.fromtimestamp(stamp).isoformat(timespec="seconds")
        out.append(row)
    return out


def unpair(device_id):
    devices = _load_devices()
    filtered = [d for d in devices if d["id"] != device_id]
    if len(filtered) == len(devices):
        raise ValueError(f"Unknown device: {device_id}")
    _save_devices(filtered)
    return filtered


def unpair_all():
    """Revoke every paired device at once. Returns how many there were."""
    count = len(_load_devices())
    _save_devices([])
    with _lock:
        _seen.clear()
    return count


def reset():
    """Useful for tests."""
    global _current_code, _code_expires_at, _failed_attempts
    _current_code = None
    _code_expires_at = None
    _failed_attempts = 0
    _seen.clear()
    _save_devices([])
    storage.save_json(_ACCESS_PATH, {"mode": "anyone", "require_pairing": False})

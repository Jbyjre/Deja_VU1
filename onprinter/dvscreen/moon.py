"""
Talks to the printer's own Moonraker (127.0.0.1:7125) for the printer screen, standard library only.

One small request a second while something is happening, one every few seconds when idle, and less while the screen
sleeps: the screen never adds load that could touch a print. Every command goes through Moonraker's published API,
so the printer's firmware stays in charge of what is allowed; this screen adds no checks of its own that block.
"""

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import errors

OBJECTS = {
    "webhooks": ["state", "state_message"],
    "print_stats": ["state", "filename", "print_duration", "total_duration", "filament_used", "message", "info",
                    "exception"],
    "exception_manager": ["exceptions"],
    "virtual_sdcard": ["progress", "is_active", "file_position", "file_size"],
    "display_status": ["progress", "message"],
    "toolhead": ["extruder", "homed_axes"],
    "gcode_move": ["speed_factor"],
    "heater_bed": ["temperature", "target"],
    "extruder": ["temperature", "target"],
    "extruder1": ["temperature", "target"],
    "extruder2": ["temperature", "target"],
    "extruder3": ["temperature", "target"],
    "print_task_config": ["filament_exist", "filament_type", "filament_color_rgba", "filament_vendor"],
    "led cavity_led": ["color_data"],
    "idle_timeout": ["state"],
}
HEADS = ("extruder", "extruder1", "extruder2", "extruder3")
PRINTABLE = (".gcode", ".3mf")       # a sliced plate file (.gcode.3mf) is unpacked on the printer before it prints
SENSOR_KINDS = ("filament_switch_sensor ", "filament_motion_sensor ")


class Moonraker:
    def __init__(self, base="http://127.0.0.1:7125", timeout=4.0, api_key=None):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.api_key = api_key
        self.lock = threading.Lock()
        self.needs_key = False         # Moonraker answered 401: it was set to ask for a login or key

    def _req(self, method, path, query=None, body=None, timeout=None):
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.api_key:
            req.add_header("X-Api-Key", self.api_key)
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
            got = json.loads(resp.read().decode("utf-8") or "{}")
        return got.get("result", got)

    def query(self):
        """The printer's live status, or {} when Moonraker doesn't answer."""
        try:
            got = self._req("POST", "/printer/objects/query", body={"objects": OBJECTS})
            self.needs_key = False
            return got.get("status", {}) if isinstance(got, dict) else {}
        except urllib.error.HTTPError as exc:
            self.needs_key = exc.code in (401, 403)
            return {}
        except (OSError, ValueError, urllib.error.URLError):
            return {}

    def files(self):
        try:
            got = self._req("GET", "/server/files/list", {"root": "gcodes"})
        except (OSError, ValueError, urllib.error.URLError):
            return []
        rows = [f for f in (got if isinstance(got, list) else []) if str(f.get("path", "")).lower().endswith(PRINTABLE)]
        rows.sort(key=lambda f: -float(f.get("modified") or 0))
        return rows[:200]

    def metadata(self, filename):
        try:
            return self._req("GET", "/server/files/metadata", {"filename": filename}) or {}
        except (OSError, ValueError, urllib.error.URLError):
            return {}

    def info(self):
        """Klipper's and Moonraker's versions, and whether Moonraker asks for a key. {} when it doesn't answer."""
        out = {}
        try:
            out["klipper"] = (self._req("GET", "/printer/info") or {}).get("software_version")
            out["moonraker"] = (self._req("GET", "/server/info") or {}).get("moonraker_version")
        except urllib.error.HTTPError as exc:
            out["needs_key"] = exc.code in (401, 403)
        except (OSError, ValueError, urllib.error.URLError):
            pass
        return out

    def sensors(self):
        """The filament sensors this printer reports, by name: {name: True (filament there) / False / None}.
        Names differ between firmware versions, so they are read from the printer, never assumed."""
        try:
            names = (self._req("GET", "/printer/objects/list") or {}).get("objects", [])
            names = [n for n in names if str(n).startswith(SENSOR_KINDS)]
            if not names:
                return {}
            got = self._req("POST", "/printer/objects/query", body={"objects": {n: None for n in names}})
        except (OSError, ValueError, urllib.error.URLError):
            return None
        status = got.get("status", {}) if isinstance(got, dict) else {}
        out = {}
        for n in names:
            v = (status.get(n) or {}).get("filament_detected")
            out[n.split(" ", 1)[1]] = None if v is None else bool(v)
        return out

    def command(self, what, wait=None, **params):
        """Send one command. Returns (ok, words): a refusal is shown in the printer's own words, never hidden.
        wait: seconds to wait for an answer, for a script that runs for minutes (Moonraker answers when it ends)."""
        paths = {"pause": "/printer/print/pause", "resume": "/printer/print/resume",
                 "cancel": "/printer/print/cancel", "start": "/printer/print/start",
                 "gcode": "/printer/gcode/script", "firmware_restart": "/printer/firmware_restart"}
        try:
            self._req("POST", paths[what], params or None, timeout=wait)
            return True, ""
        except urllib.error.HTTPError as exc:
            try:
                said = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
            except (ValueError, OSError):
                said = ""
            return False, said or ("The printer refused (HTTP %s)" % exc.code)
        except (OSError, ValueError, urllib.error.URLError) as exc:
            return False, "The printer didn't answer: %s" % exc

    def gcode(self, script, wait=None):
        return self.command("gcode", wait=wait, script=script)


def _num(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _hex(v):
    s = str(v or "").strip().lstrip("#")
    if len(s) >= 6 and all(c in "0123456789abcdefABCDEF" for c in s[:6]):
        return "#" + s[:6].upper()
    return None


def _at(lst, i):
    return lst[i] if isinstance(lst, list) and i < len(lst) else None


def normalise(status):
    """Moonraker's objects -> the plain dict the screen draws from."""
    if not status:
        return {"connected": False}
    ps = status.get("print_stats") or {}
    wh = status.get("webhooks") or {}
    vs = status.get("virtual_sdcard") or {}
    ds = status.get("display_status") or {}
    ptc = status.get("print_task_config") or {}
    active = (status.get("toolhead") or {}).get("extruder")
    state = ps.get("state") or "standby"
    if wh.get("state") in ("shutdown", "error"):
        state = "error"
    heads = []
    for i, name in enumerate(HEADS):
        ex = status.get(name)
        if not isinstance(ex, dict):
            continue
        heads.append({
            "index": i, "name": "T%d" % i, "label": "Head %d" % (i + 1),
            "temp": _num(ex.get("temperature")), "target": _num(ex.get("target"), 0.0),
            "active": name == active,
            "loaded": bool(_at(ptc.get("filament_exist"), i)) if ptc.get("filament_exist") is not None else None,
            "material": _at(ptc.get("filament_type"), i) or "",
            "color": _hex(_at(ptc.get("filament_color_rgba"), i)),
        })
    problems = []
    seen = set()
    raw_rows = list((status.get("exception_manager") or {}).get("exceptions") or [])
    if isinstance(ps.get("exception"), dict):
        raw_rows.append(ps["exception"])
    for row in raw_rows:
        if not isinstance(row, dict):
            continue
        code = errors.from_numbers(row.get("level"), row.get("id"), row.get("index"), row.get("code")) \
            or errors.find(row.get("message"))
        if code and code not in seen:
            seen.add(code)
            problems.append({"code": code, "message": str(row.get("message") or "")[:300]})
    texts = [wh.get("state_message") if state == "error" else None, ps.get("message")]
    for text in texts:
        code = errors.find(text)
        if code and code not in seen:
            seen.add(code)
            problems.append({"code": code, "message": str(text)[:300]})
    if not problems:
        # A message with no code ("Timer too close", "Move out of range") still gets its plain words.
        for text in texts + [r.get("message") for r in raw_rows if isinstance(r, dict)]:
            key = errors.match_message(text)
            if key and key not in seen:
                seen.add(key)
                problems.append({"code": key, "message": str(text)[:300]})
                break
    progress = _num(ds.get("progress"))
    if not progress:
        progress = _num(vs.get("progress"), 0.0)
    duration = _num(ps.get("print_duration"), 0.0)
    left = None
    if progress and progress > 0.01 and duration > 60:
        left = duration / progress - duration
    info = ps.get("info") or {}
    led = (status.get("led cavity_led") or {}).get("color_data")
    light_on = None
    if isinstance(led, list) and led and isinstance(led[0], list):
        light_on = any((_num(v, 0) or 0) > 0.01 for v in led[0][:4])
    return {
        "connected": True, "state": state, "klippy": wh.get("state"), "state_message": wh.get("state_message") or "",
        "filename": ps.get("filename") or "", "progress": max(0.0, min(1.0, progress or 0.0)),
        "duration": duration, "left": left, "message": ps.get("message") or ds.get("message") or "",
        "layer": info.get("current_layer"), "layers": info.get("total_layer"),
        "file_position": _num(vs.get("file_position"), 0), "file_size": _num(vs.get("file_size"), 0),
        "speed": _num((status.get("gcode_move") or {}).get("speed_factor"), 1.0),
        "bed": {"temp": _num((status.get("heater_bed") or {}).get("temperature")),
                "target": _num((status.get("heater_bed") or {}).get("target"), 0.0)},
        "heads": heads, "problems": problems, "light": light_on,
        "homed": (status.get("toolhead") or {}).get("homed_axes") or "",
    }


class Poller(threading.Thread):
    """Keeps the latest normalised state fresh in the background, slower when idle or asleep."""

    def __init__(self, client, on_change=None):
        super().__init__(daemon=True)
        self.client = client
        self.on_change = on_change
        self.state = {"connected": False}
        self.asleep = False
        self.stop_flag = threading.Event()
        self.kick = threading.Event()

    def interval(self):
        busy = self.state.get("state") in ("printing", "paused")
        if self.asleep:
            return 5.0 if busy else 10.0
        return 1.0 if busy else 2.5

    def run(self):
        while not self.stop_flag.is_set():
            new = normalise(self.client.query())
            changed = new != self.state
            self.state = new
            if changed and self.on_change:
                self.on_change(new)
            self.kick.wait(self.interval())
            self.kick.clear()


def scan_pauses(path, max_bytes=None):
    """
    Where a print file asks to stop and wait (PAUSE, M600, M0/M1) and how much print time the slicer said was left
    at each point (its M73 R lines), and where each head is picked up (T0 to T3). Returns {"pauses": [(byte,
    minutes_left_or_None, note)], "samples": [(byte, minutes_left)], "tools": [(byte, head)]}.
    Reads the file once, line by line, low priority; a file without M73 still lists its pauses.
    """
    out = {"pauses": [], "samples": [], "tools": []}
    try:
        os.nice(10)
    except (AttributeError, OSError):
        pass
    last_r = None
    note = ""
    pos = 0
    try:
        with open(path, "rb") as fh:
            for raw in fh:
                at = pos
                pos += len(raw)
                if max_bytes and pos > max_bytes:
                    break
                line = raw.strip()
                if not line:
                    continue
                if line[:1] == b";":
                    low = line.lower()
                    if b"pause" in low or b"filament change" in low or b"change filament" in low:
                        note = line[1:].strip().decode("utf-8", "replace")[:80]
                    continue
                word = line.split(None, 1)[0].upper()
                if word == b"M73":
                    for part in line.split()[1:]:
                        if part[:1] in (b"R", b"r"):
                            try:
                                last_r = float(part[1:].split(b";")[0])
                                if not out["samples"] or at - out["samples"][-1][0] > 65536:
                                    out["samples"].append((at, last_r))
                            except ValueError:
                                pass
                elif len(word) == 2 and word[:1] == b"T" and word[1:].isdigit():
                    out["tools"].append((at, int(word[1:])))
                elif word in (b"PAUSE", b"M600", b"M0", b"M1", b"M601"):
                    out["pauses"].append((at, last_r, note))
                    note = ""
                elif word == b"M117":
                    note = line[4:].strip().decode("utf-8", "replace")[:80]
    except OSError:
        return out
    return out


def heads_done(scan, file_position):
    """Heads the file used and won't pick up again after this point. Needs at least one tool change in the file."""
    tools = scan.get("tools") or []
    if not tools:
        return []
    last = {}
    for at, t in tools:
        last[t] = at
    current = None
    for at, t in tools:
        if at <= file_position:
            current = t
    return sorted(t for t, at in last.items() if at <= file_position and t != current)


def next_pause(scan, file_position, now_minutes_left=None):
    """The next pause after where the printer is in the file: (minutes from now or None, note) or None."""
    for at, r_at, note in scan.get("pauses", []):
        if at <= file_position:
            continue
        mins = None
        if r_at is not None:
            here = now_minutes_left
            if here is None:
                prior = [r for (b, r) in scan.get("samples", []) if b <= file_position]
                here = prior[-1] if prior else None
            if here is not None:
                mins = max(0.0, here - r_at)
        return mins, note
    return None

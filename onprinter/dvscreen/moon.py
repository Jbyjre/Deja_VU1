"""
Talks to the printer's own Moonraker (127.0.0.1:7125) for the printer screen, standard library only.

One small request a second while something is happening, one every few seconds when idle, and less while the screen
sleeps: the screen never adds load that could touch a print. Every command goes through Moonraker's published API,
so the printer's firmware stays in charge of what is allowed; this screen adds no checks of its own that block.
"""

import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import errors

FAST_POLL_S = 0.25                  # one small query; Moonraker's own web pages ask far more often
# Everything a conversation with Moonraker can throw. http.client's own errors (a reply cut off half way, a garbled
# status line) are not OSErrors: left out, one of them ended the reading thread and froze the screen on old numbers.
NET_ERRORS = (OSError, ValueError, urllib.error.URLError, http.client.HTTPException)

OBJECTS = {
    "webhooks": ["state", "state_message"],
    "print_stats": [
        "state",
        "filename",
        "print_duration",
        "total_duration",
        "filament_used",
        "message",
        "info",
        "exception",
    ],
    "exception_manager": ["exceptions"],
    "virtual_sdcard": ["progress", "is_active", "file_position", "file_size"],
    "display_status": ["progress", "message"],
    "toolhead": ["extruder", "homed_axes", "position"],
    # where the head is now; toolhead.position runs ahead by the queued moves
    "motion_report": ["live_position"],
    "fan": ["speed"],
    "gcode_move": ["speed_factor"],
    "heater_bed": ["temperature", "target"],
    "extruder": ["temperature", "target", "nozzle_diameter"],
    "extruder1": ["temperature", "target", "nozzle_diameter"],
    "extruder2": ["temperature", "target", "nozzle_diameter"],
    "extruder3": ["temperature", "target", "nozzle_diameter"],
    "print_task_config": [
        "filament_exist",
        "filament_type",
        "filament_color_rgba",
        "filament_vendor",
    ],
    "led cavity_led": ["color_data"],
    "idle_timeout": ["state"],
}
HEADS = ("extruder", "extruder1", "extruder2", "extruder3")
# The enclosure's sensor, found by its name the same way the app finds it: the name differs between firmware versions.
CHAMBER_RE = re.compile(
    r"^(temperature_sensor|temperature_fan|heater_generic) .*(chamber|cavity|enclosure)",
    re.IGNORECASE)
# a sliced plate file (.gcode.3mf) is unpacked on the printer before it prints
PRINTABLE = (".gcode", ".3mf")
SENSOR_KINDS = ("filament_switch_sensor ", "filament_motion_sensor ")


def _short(exc):
    """A few words for what went wrong, kept under 80 characters."""
    text = " ".join(str(getattr(exc, "reason", None) or exc).split())
    return ("%s: %s" % (type(exc).__name__, text))[:80] if text else type(exc).__name__


class Moonraker:
    def __init__(self, base="http://127.0.0.1:7125", timeout=4.0, api_key=None):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.api_key = api_key
        self.lock = threading.Lock()
        # Moonraker answered 401: it was set to ask for a login or key
        self.needs_key = False
        # why the last reading failed: "", unreachable, klipper, key, http or reply
        self.problem = ""
        # the short technical words behind it, for the person who goes looking
        self.detail = ""
        # the enclosure sensor's object name, once the printer has listed it
        self.chamber = None
        self._listed = False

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

    def db_get(self, namespace, key):
        """(True, value) from Moonraker's database, (False, None) when nothing is kept under that key, (None, None) when
        Moonraker didn't answer."""
        try:
            got = self._req("GET",
                            "/server/database/item", {"namespace": namespace, "key": key},
                            timeout=3.0)
        except urllib.error.HTTPError as exc:
            return (False, None) if exc.code == 404 else (None, None)
        except NET_ERRORS:
            return None, None
        return True, got.get("value") if isinstance(got, dict) else None

    def settings_query(self, objects):
        """The printer's own settings objects (a dict), or None when Moonraker didn't answer. Asked only while a Settings
        page that shows them is open."""
        try:
            got = self._req(
                "POST", "/printer/objects/query", body={"objects": objects}, timeout=4.0
            )
        except NET_ERRORS:
            return None
        status = got.get("status") if isinstance(got, dict) else None
        return status if isinstance(status, dict) else None

    def roots(self):
        """Moonraker's folders ([{name, path}]), or [] when it doesn't say; the screen's live picture goes in the logs one."""
        try:
            rows = self._req("GET", "/server/files/roots")
        except NET_ERRORS:
            return []
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    def find_chamber(self):
        """Read the printer's object list once and remember its chamber sensor, if it has one."""
        if self._listed:
            return
        try:
            names = (self._req("GET", "/printer/objects/list") or {}).get("objects", [])
        except NET_ERRORS:
            return
        self._listed = True
        self.chamber = next((n for n in names if isinstance(n, str) and CHAMBER_RE.match(n)), None)

    def webcams(self):
        """The cameras the printer has set up: a list of {name, enabled}, or None when it can't say."""
        try:
            rows = (self._req("GET", "/server/webcams/list") or {}).get("webcams")
        except NET_ERRORS:
            return None
        if not isinstance(rows, list):
            return None
        return [{"name": str(r.get("name") or "camera"), "enabled": r.get("enabled") is not False}
                for r in rows if isinstance(r, dict)]

    def macros(self):
        """The printer's own macros: {NAME: the macro's G-code text}. {} when the printer doesn't say. The text lets the
        screen see which setting a macro reads (which head to unload), the way the app does."""
        try:
            names = (self._req("GET", "/printer/objects/list") or {}).get("objects", [])
            names = [n for n in names if isinstance(n, str) and n.startswith("gcode_macro ") and
                     not n.split(" ", 1)[1].startswith("_")]
            conf = (self._req("POST",
                              "/printer/objects/query",
                              body={"objects": {"configfile": ["config"]}
                                    }).get("status", {}).get("configfile", {}).get("config", {}))
        except NET_ERRORS + (AttributeError,):
            return {}
        out = {}
        for n in names:
            name = n.split(" ", 1)[1]
            section = conf.get(n.lower()) or conf.get("gcode_macro " + name.lower()) or {}
            out[name.upper()] = str(section.get("gcode") or "")
        return out

    def query(self):
        """The printer's live status, or {} when Moonraker doesn't answer. `problem` says which kind of silence it was:
        unreachable (nothing listens, or it took too long), klipper (Moonraker answers but Klipper isn't connected to it,
        which is Moonraker's 503), key (it wants a login), http (some other refusal) or reply (an answer that isn't one)."""
        self.find_chamber()
        objects = dict(OBJECTS)
        if self.chamber:
            objects[self.chamber] = ["temperature", "target"]
        try:
            got = self._req("POST", "/printer/objects/query", body={"objects": objects})
            self.needs_key = False
            status = got.get("status", {}) if isinstance(got, dict) else {}
            if not isinstance(status, dict) or not status:
                self.problem, self.detail = "reply", "no readings in the answer"
                return {}
            self.problem, self.detail = "", ""
            return status
        except urllib.error.HTTPError as exc:
            self.needs_key = exc.code in (401, 403)
            self.problem = "key" if self.needs_key else ("klipper" if exc.code == 503 else "http")
            self.detail = "HTTP %s" % exc.code
            return {}
        except (ValueError, AttributeError, TypeError) as exc:
            self.problem, self.detail = "reply", _short(exc)
            return {}
        except NET_ERRORS as exc:
            self.problem, self.detail = "unreachable", _short(exc)
            return {}

    def files(self):
        try:
            got = self._req("GET", "/server/files/list", {"root": "gcodes"})
        except NET_ERRORS:
            return []
        rows = [
            f for f in (got if isinstance(got, list) else [])
            if str(f.get("path", "")).lower().endswith(PRINTABLE)
        ]
        rows.sort(key=lambda f: -float(f.get("modified") or 0))
        return rows[:200]

    def metadata(self, filename):
        try:
            return self._req("GET", "/server/files/metadata", {"filename": filename}) or {}
        except NET_ERRORS:
            return {}

    def info(self):
        """Klipper's and Moonraker's versions, and whether Moonraker asks for a key. {} when it doesn't answer."""
        out = {}
        try:
            out["klipper"] = (self._req("GET", "/printer/info") or {}).get("software_version")
            out["moonraker"] = (self._req("GET", "/server/info") or {}).get("moonraker_version")
        except urllib.error.HTTPError as exc:
            out["needs_key"] = exc.code in (401, 403)
        except NET_ERRORS:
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
            got = self._req("POST",
                            "/printer/objects/query",
                            body={"objects": {n: None for n in names}})
        except NET_ERRORS:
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
        except NET_ERRORS as exc:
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
            "active": name == active, "loaded": bool(_at(ptc.get("filament_exist"), i))
            if ptc.get("filament_exist") is not None else None,
            "material": _at(ptc.get("filament_type"), i) or "", "color": _hex(
                _at(ptc.get("filament_color_rgba"), i)), "nozzle": _num(ex.get("nozzle_diameter")),
        })
    problems = []
    seen = set()
    raw_rows = list((status.get("exception_manager") or {}).get("exceptions") or [])
    if isinstance(ps.get("exception"), dict):
        raw_rows.append(ps["exception"])
    for row in raw_rows:
        if not isinstance(row, dict):
            continue
        code = errors.from_numbers(
            row.get("level"), row.get("id"), row.get("index"), row.get("code")
        ) or errors.find(row.get("message"))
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
    chamber = next(
        (v for k, v in status.items() if CHAMBER_RE.match(str(k)) and isinstance(v, dict)), None)
    pos = None
    for source, key in (("motion_report", "live_position"), ("toolhead", "position")):
        got = (status.get(source) or {}).get(key)
        got = [_num(v) for v in got[:3]] if isinstance(got, list) and len(got) >= 3 else None
        if got is not None and None not in got:
            pos = got
            break
    return {
        "chamber": {
            "temp": _num(chamber.get("temperature")),
            "target": _num(chamber.get("target"), 0.0),
        }
        if chamber
        else None,
        "fan": _num((status.get("fan") or {}).get("speed")),
        "pos": pos,
        "connected": True,
        "state": state,
        "klippy": wh.get("state"),
        "state_message": wh.get("state_message") or "",
        "filename": ps.get("filename") or "",
        "progress": max(0.0, min(1.0, progress or 0.0)),
        "duration": duration,
        "left": left,
        "message": ps.get("message") or ds.get("message") or "",
        "layer": info.get("current_layer"),
        "layers": info.get("total_layer"),
        "file_position": _num(vs.get("file_position"), 0),
        "file_size": _num(vs.get("file_size"), 0),
        "speed": _num((status.get("gcode_move") or {}).get("speed_factor"), 1.0),
        "bed": {
            "temp": _num((status.get("heater_bed") or {}).get("temperature")),
            "target": _num((status.get("heater_bed") or {}).get("target"), 0.0),
        },
        "heads": heads,
        "problems": problems,
        "light": light_on,
        "homed": (status.get("toolhead") or {}).get("homed_axes") or "",
    }


class Poller(threading.Thread):
    """Keeps the latest normalised state fresh in the background, slower when idle or asleep."""

    # a printer that misses answers for this long is shown as not answering; until then the last
    GRACE_S = 8.0
                           # reading stays, marked stale, so the screen never shows old numbers as if they were new

    def __init__(self, client, on_change=None, clock=time.time, trouble=None):
        super().__init__(daemon=True)
        self.client = client
        self.on_change = on_change
        self.clock = clock
        self.trouble = trouble       # where a surprise is written down (safety.Trouble), or None
        self.state = {"connected": False}
        self.good = None             # (reading, when) of the last answer
        self.asleep = False
        # set while the screen draws the live twin: four readings a second
        self.fast = False
        self.misses = 0              # readings in a row the printer didn't answer
        # when the last pass finished: the screen replaces a reader that has gone quiet
        self.beat = clock()
        self.stop_flag = threading.Event()
        self.kick = threading.Event()

    def note(self, where, exc):
        if self.trouble is not None:
            self.trouble.note(where, exc)

    @staticmethod
    def moving(state):
        """True while a heater is climbing, or a hot head or bed is cooling: the numbers change every second."""
        bed = state.get("bed") or {}
        readings = [bed] + list(state.get("heads") or [])
        for r in readings:
            t, target = r.get("temp"), r.get("target") or 0
            if t is not None and ((target and abs(t - target) > 1.5) or (not target and t >= 50)):
                return True
        return False

    def interval(self):
        if self.misses:
            # A printer that doesn't answer is asked less and less often (2.5, 5, then every 10 seconds), so a busy or
            # restarting Moonraker isn't kept busier by the screen; the first answer brings the usual pace back.
            return min(10.0, 2.5 * 2 ** min(self.misses - 1, 2))
        busy = self.state.get("state") in ("printing", "paused")
        if self.asleep:
            return 5.0 if busy else 10.0
        if self.fast:
            return FAST_POLL_S
        return 1.0 if busy or self.moving(self.state) else 2.5

    def step(self):
        """One reading: the printer's answer, or (for up to GRACE_S after the last good one) the last answer marked stale.
        A reading that isn't one has a `why` (moonraker.py's problem codes, or "reading" for an answer the screen could
        not make sense of), so the screen can say what is wrong instead of only "waiting"."""
        raw = self.client.query()
        now = self.clock()
        why = ("key" if getattr(self.client, "needs_key", False) else
               (getattr(self.client, "problem", "") or ""))
        detail = getattr(self.client, "detail", "") or ""
        try:
            new = normalise(raw)
        # an answer with something unexpected in it must not end the reader
        except Exception as exc:
            self.note("reading the printer's answer", exc)
            new = {"connected": False}
            why, detail = "reading", "the printer's answer had something unexpected in it"
        if new.get("connected"):
            self.good = (new, now)
            self.misses = 0
        else:
            self.misses += 1
            if (self.good and now - self.good[1] < self.GRACE_S
                    and not getattr(self.client, "needs_key", False)):
                new = dict(self.good[0], stale=round(now - self.good[1], 1))
            else:
                new = {"connected": False, "why": why or "unreachable", "detail": detail}
        changed = new != self.state
        self.state = new
        if changed and self.on_change:
            try:
                self.on_change(new)
            # the screen failed to take the reading in: the next one is tried as usual
            except Exception as exc:
                self.note("taking in a new reading", exc)
        return new

    def run(self):
        while not self.stop_flag.is_set():
            try:
                self.step()
            # one bad pass must never end the reader: the screen would show old numbers forever
            except Exception as exc:
                self.note("reading the printer", exc)
                self.misses += 1
            self.beat = self.clock()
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

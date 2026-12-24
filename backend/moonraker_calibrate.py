"""
moonraker_calibrate.py: what a real printer says about its calibration, seen from Deja Vu1.

A mixin for `MoonrakerPrinter` (moonraker_client.py), like `moonraker_files.py`. Written from Moonraker's documentation (read 11 December 2026):

- `GET /printer/objects/query?<object>=<field>,<field>` asks for chosen fields of the printer objects Klipper lists. A field an object does
  not have is left out of the answer.
- `GET /printer/gcode/help` lists every G-code command the printer knows, with its help text.
- `GET /server/gcode_store?count=N` returns the printer's cached G-code traffic, oldest first, each `{message, time, type}` with type
  `command` or `response` (the store holds 1000 lines by default).
- Every line Klipper prints in answer to a command also arrives on the WebSocket as `notify_gcode_response`; `listen_responses` hears those.

The configuration is read once per connection (`configfile` `settings`, which can be large) and only the few facts `calibrate_read` needs are
kept; the readings of the heads, the bed and the printer's own calibration state are asked for each time.
`tests/fake_moonraker.py` is built from the same documents.
"""
import threading
import time

import calibrate_read
import firmware_commands
import printer_extras
from moonraker_client_part1 import _obj

# the whole parsed configuration, asked for once per connection
SETTINGS_MAX_BYTES = 8 * 1024 * 1024
STORE_COUNT = 400
# the table of every command the printer has a handler for, with its help text
COMMANDS_MAX_BYTES = 2 * 1024 * 1024
# Confirm Print can open several times a minute: one read serves them
COMMANDS_KEEP_S = 20


class ResponseListener:
    """Collects the lines a printer prints while it is open. Close it when done."""

    def __init__(self, owner):
        self._owner = owner
        self.lines = []
        self._lock = threading.Lock()

    def feed(self, line):
        with self._lock:
            if len(self.lines) < 5000:
                self.lines.append(str(line))

    def snapshot(self):
        with self._lock:
            return list(self.lines)

    def close(self):
        self._owner._drop_tap(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class PrinterCalibrate:
    """Methods added to MoonrakerPrinter; they use `self.http`, `self.lock` and the objects the connection found."""

    def _tap_list(self):
        taps = getattr(self, "_taps", None)
        if taps is None:
            taps = self._taps = []
        return taps

    def listen_responses(self):
        """Start collecting every line the printer prints (the replies to a long command). Use as `with printer.listen_responses() as heard:`."""
        listener = ResponseListener(self)
        with self.lock:
            self._tap_list().append(listener)
        return listener

    def _drop_tap(self, listener):
        with self.lock:
            taps = self._tap_list()
            if listener in taps:
                taps.remove(listener)

    def _feed_taps(self, line):
        """Called by the notification handler for each `notify_gcode_response` line. Never raises."""
        with self.lock:
            taps = list(self._tap_list())
        for tap in taps:
            try:
                tap.feed(line)
            except Exception:                  # noqa: BLE001 - a listener must never break the live link
                pass

    def responses_after(self, command):
        """
        The replies the printer's own store holds after the last time it was sent `command` (its first words are enough): the way to read a
        result when the live link missed the lines. [] when the store has none or cannot be read. The store's times are the printer's clock,
        so the place is found by the command's echo, never by a time.
        """
        want = str(command or "").strip().upper()
        if not want:
            return []
        try:
            got = self.http.request("GET", "/server/gcode_store", query={"count": str(STORE_COUNT)})
        except Exception:                      # noqa: BLE001 - an older Moonraker, or a refusal: there is just no fallback
            return []
        rows = got.get("gcode_store") if isinstance(got, dict) else None
        rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        start = None
        for i, row in enumerate(rows):
            if (row.get("type") == "command"
                    and str(row.get("message") or "").strip().upper().startswith(want)):
                start = i
        if start is None:
            return []
        return [
            str(r.get("message") or "") for r in rows[start + 1:] if r.get("type") == "response"
        ]

    def _calibration_facts(self):
        """The few facts about the printer's configuration the helpers use, read once per connection."""
        with self.lock:
            facts, has_config = (
                getattr(self, "_calib_facts", None),
                "configfile" in (self._objects or []),
            )
        if facts is not None or not has_config:
            return facts
        reply = self.http.request("GET",
                                  "/printer/objects/query",
                                  query={"configfile": "settings"},
                                  max_bytes=SETTINGS_MAX_BYTES)
        facts = calibrate_read.settings_facts(
            _obj(_obj(reply, "status"), "configfile").get("settings"))
        with self.lock:
            self._calib_facts = facts
        return facts

    def heater_limits(self):
        """{heater: max_temp} from the printer's own configuration (read once per connection), {} when it cannot be read. Never raises."""
        try:
            facts = self._calibration_facts()
        except Exception:                      # noqa: BLE001 - a limit that cannot be read means the app's own ceiling applies
            return {}
        return {name: row["max_temp"] for name, row in ((facts or {}).get("heaters") or {}).items()
                if isinstance(row, dict) and isinstance(row.get("max_temp"), (int, float))}

    def command_names(self):
        """The commands the printer's own `gcode` object lists (upper case), or None when it cannot say: no link, no answer, no list.
        Never raises: a check that needs the list says "cannot tell" instead. Read at most every COMMANDS_KEEP_S seconds."""
        now = time.monotonic()
        with self.lock:
            stamp, kept = getattr(self, "_command_names", (0.0, None))
        if kept is not None and now - stamp < COMMANDS_KEEP_S:
            return set(kept)
        try:
            self._require_link()
            reply = self.http.request("GET",
                                      "/printer/objects/query",
                                      query={"gcode": "commands"},
                                      max_bytes=COMMANDS_MAX_BYTES)
            names = firmware_commands.listed_names(_obj(_obj(reply, "status"), "gcode"))
        except Exception:                      # noqa: BLE001 - no list means "cannot tell", never a guess
            return None
        with self.lock:
            self._command_names = (now, frozenset(names) if names else None)
        return set(names) if names else None

    def calibration_reading(self):
        """The calibration card's reading: the heaters, each head's offset and pressure advance, the printer's own calibration state."""
        self._require_link()
        with self.lock:
            extruders, objects, is_u1 = (
                dict(self._extruders),
                list(self._objects or []),
                bool(self._is_u1),
            )
        query = {
            name: "temperature,target,extruder_offset,pressure_advance,smooth_time"
            for name in extruders.values()
        }
        if calibrate_read.BED_HEATER in objects:
            query[calibrate_read.BED_HEATER] = "temperature,target"
        if "extruder_offset_calibration" in objects:
            query["extruder_offset_calibration"] = "calibration_step"
        if "machine_state_manager" in objects:
            query["machine_state_manager"] = "main_state"
        if "configfile" in objects:
            query["configfile"] = "save_config_pending,save_config_pending_items"
        status = (_obj(self.http.request("GET", "/printer/objects/query", query=query), "status")
                  if query else {})
        facts = self._calibration_facts()
        commands = None
        try:
            commands = {
                n.upper()
                for n in printer_extras.help_names(self.http.request("GET", "/printer/gcode/help"))
            }
        except Exception:                      # noqa: BLE001 - the list is a convenience: without it nothing is claimed about commands
            commands = None
        return calibrate_read.build_reading(extruders, status, facts, commands, is_u1)

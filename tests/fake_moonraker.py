"""
fake_moonraker.py
=================

A stand-in Moonraker for tests, over real sockets: HTTP on one port and
the JSON-RPC WebSocket at /websocket on the same port.

This is not backend/mock_moonraker.py again. That file hands the dashboard
ready-made dictionaries; this one speaks Moonraker's wire format, and each
behaviour is modelled on a specific piece of the real source so the tests
check backend/moonraker_client.py against *that*, not against assumptions:

  Moonraker (Arksine/moonraker 1cfb0c4, Snapmaker/u1-moonraker a308cfa)
    - replies wrapped in {"result": ...}; errors {"error": {"code",
      "message"}} (components/application.py _process_http_request,
      write_error)
    - a Klipper refusal is a 400 with Klipper's message; no Klipper is 503
      "Klippy Host not connected" (components/klippy_connection.py)
    - /server/history/list: limit 50 by default, order desc by default,
      "in_progress" for the running job (components/history.py)
    - /server/files/upload: multipart, optional sha256 "checksum" checked
      after the upload (422 on mismatch), reply NOT wrapped, status 201
      (components/application.py FileUploadHandler)
    - POST /server/files/move and DELETE /server/files/gcodes/<path>: the file a print is running or has
      paused is refused with 403 "File currently in use"; a move REPLACES a file already at the destination
      (components/file_manager.py _handle_file_move_copy, delete_file, _handle_operation_check)
    - the U1's /printer/print/start: a busy or not-ready printer gets a 200
      whose result is {"state": "error", "message": ...}
      (u1-moonraker components/klippy_apis.py _gcode_start_print)
    - notify_status_update sends only the fields that changed
      (klippy/webhooks.py _do_query: `if rd != lres.get(ri)`)
  Klipper (Klipper3d/klipper ce7002b, Snapmaker/u1-klipper 10f2f69)
    - PAUSE changes print_stats to "paused" before it returns; PAUSE on an
      idle printer answers ok and does nothing useful
      (extras/pause_resume.py, extras/virtual_sdcard.py do_pause)
    - RESUME and SDCARD_PRINT_FILE only schedule the print: "printing"
      arrives a moment after "ok" (virtual_sdcard do_resume / work_handler)
    - CANCEL_PRINT sets "cancelled" (print_stats.note_cancel)
    - heaters are named extruder, extruder1..3, heater_bed; U1 extruders
      carry a park-sensor "state" (PARKED / ACTIVATE); print_task_config
      carries what each head has loaded (extras/print_task_config.py)
"""

import copy
import email.parser
import email.policy
import hashlib
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import websocket as ws


def history_job(
    n, status="completed", start=1_700_000_000.0, duration=3600.0, filament_mm=1000.0, meta=None
):
    """One raw /server/history/list entry, shaped like history.md's example."""
    return {
        "job_id": f"{n:06X}", "exists": True, "user": None,
        "end_time": None if status in ("in_progress", "interrupted") else start + duration,
        "filament_used": filament_mm, "filename": f"part_{n}.gcode",
        "metadata": meta if meta is not None else {"filament_type": "PLA", "filament_total": 2000.0,
                                                   "filament_weight_total": 6.0},
        "print_duration": duration * 0.9, "status": status, "start_time": start,
        "total_duration": duration, "auxiliary_data": [],
    }


class FakeMoonraker:
    def __init__(self, u1=True, extruders=4, chamber="temperature_sensor chamber", api_key=None,
                 layer_info=True, update_manager=False, axis_maximum=(270.0, 270.0, 270.0),
                 axis_minimum=(0.0, 0.0, 0.0), kinematics="corexy", nozzle_diameter=0.4):
        self.lock = threading.RLock()
        self.api_key = api_key
        self.klippy_state = "ready"
        self.update_manager = update_manager
        self.resume_delay = 0.3            # RESUME / SDCARD_PRINT_FILE: "printing" arrives later
        self.start_delay = 0.3
        self.refuse_start_busy = u1        # the U1's 200-with-error start refusal
        self.corrupt_uploads = False
        self.http_faults = {}              # path -> {"status", "body", "delay", "truncate", "html"}
        # (root, path) -> bytes of a recorded video, served at /server/files/<root>/<path> for
        # "camera" and "timelapse"
        self.videos = {}
        # seconds to wait after each 64 KB of a video, to mimic a slow link
        self.video_chunk_delay = 0.0
        # what /server/webcams/list answers (Moonraker's webcam.py)
        self.webcams = []
        # "dejavu1/looks/x.json" -> bytes uploaded to the "config" root
        self.config_files = {}
        # the owner made the config root read-only: uploads there answer 403
        self.config_read_only = False
        # Snapmaker's Moonraker makes the config root a full-access root only in factory mode or when the data folder holds
        # a ".fluidd" flag (u1-moonraker server.py, "config_writable"); otherwise an upload there is refused with
        # 400 "Invalid root request: config" (file_manager.py finalize_upload). A stock U1 is like that, so this is too.
        self.config_writable = False
        # Moonraker's database: namespace -> {key: value} (/server/database/item)
        self.database = {}
        # "dejavu1-screen.png" -> bytes in the read-only "logs" root
        self.logs_files = {}
        # bytes served at /webcam/snapshot.jpg and as /webcam/stream.mjpg
        self.webcam_picture = None
        self.webrtc_messages = []          # every POST to /webcam/webrtc
        # every camera.* params received (u1-moonraker wants req_id)
        self.camera_params = []
        self.camera_failed = None          # repeater.py's {"state": "failed", "message": ...} reply
        self.users = {}                    # username -> password; /access/login hands out a token
        self._tokens = set()
        self.answer_pings = True
        # product_info.device_name (u1-moonraker machine.py); None: no endpoint
        self.device_name = None
        self.gcode_errors = {}             # script prefix -> Klipper error message
        self.scripts = []                  # every gcode script received
        # BED_MESH_CALIBRATE commands run (each gives a slightly different mesh)
        self.mesh_runs = 0
        self.mesh_delay = 0.0              # seconds a BED_MESH_CALIBRATE takes before it answers
        # Moonraker's gcode store: {"message", "time", "type": "command" | "response"}, oldest first
        self.gcode_store = []
        # seconds PID_CALIBRATE and SHAPER_CALIBRATE take before they answer
        self.tune_delay = 0.0
        # True: replies reach the store but not the WebSocket (a link that missed them)
        self.mute_responses = False
        # seconds the WebSocket trails the store: the first line of a command arrives at once, the
        # rest late
        self.response_lag = 0.0
        self._said = 0                     # lines said since the last command began
        self.pid_runs = []                 # (heater, target) of each PID_CALIBRATE
        self.shaper_runs = 0
        # what a bare SET_INPUT_SHAPER reports
        self.input_shaper = {"x": ("mzv", 54.0, 0.1), "y": ("mzv", 47.5, 0.1)}
        self.requests = []                 # (method, path)
        self.sent_notifications = []       # every notify_status_update params[0] sent
        self.files = {}
        self.metadata = {}
        self.deleted = []                  # every file path deleted over HTTP
        self.moved = []                    # every (source, dest) moved over HTTP
        self.history = []
        self.is_paused = False
        # problems Moonraker itself holds (raised by another client), which only
        # server.exception.query lists
        self.system_exceptions = []
        self._clients = []
        self._timers = []
        self._conn_seq = 0

        names = ["extruder"] + [f"extruder{i}" for i in range(1, extruders)]
        self.status = {
            "webhooks": {"state": "ready", "state_message": "Printer is ready"},
            "print_stats": {
                "filename": "",
                "total_duration": 0.0,
                "print_duration": 0.0,
                "filament_used": 0.0,
                "state": "standby",
                "message": "",
                "info": {"total_layer": None, "current_layer": None},
            },
            "virtual_sdcard": {
                "file_path": None,
                "progress": 0.0,
                "is_active": False,
                "file_position": 0,
                # pl_env_valid: u1-klipper virtual_sdcard.get_status
                "file_size": 0,
                "pl_env_valid": False,
            },
            # kinematics get_status adds the axis limits (klippy/kinematics/cartesian.py, corexy.py)
            "toolhead": {
                "extruder": "extruder",
                "position": [135.0, 135.0, 10.0, 0.0],
                "homed_axes": "xyz",
                "axis_minimum": list(axis_minimum) + [0.0],
                "axis_maximum": list(axis_maximum) + [0.0],
            },
            "gcode_move": {"gcode_position": [135.0, 135.0, 10.0, 0.0]},
            # Always loaded (u1-klipper klippy/stepper.py); the nozzle's position now
            # (extras/motion_report.py get_status)
            "motion_report": {
                "live_position": [135.0, 135.0, 10.0, 0.0],
                "live_velocity": 0.0,
                "live_extruder_velocity": 0.0,
            },
            "heater_bed": {"temperature": 24.0, "target": 0.0, "power": 0.0},
            # extras/exclude_object.py get_status (Snapmaker's u1-klipper fork)
            "exclude_object": {
                "objects": [],
                "excluded_objects": [],
                "current_object": None,
                "in_excluded_region": False,
            },
        }
        for i, name in enumerate(names):
            e = {"temperature": 25.0, "target": 0.0, "power": 0.0, "can_extrude": False}
            if u1:
                e["state"] = "ACTIVATE" if i == 0 else "PARKED"
                # u1-klipper extruder.get_status: nozzle and swap counters
                e.update({"nozzle_diameter": 0.4, "switch_count": 120 + i, "retry_count": i % 2,
                          "error_count": 0})
            self.status[name] = e
        if u1:
            # The U1's firmware reports why a print paused or stopped (print_stats.exception: id, index, code, level,
            # message) and keeps the problems that stay until cleared in exception_manager.
            self.status["print_stats"]["exception"] = {}
            self.status["exception_manager"] = {"exceptions": []}
            self.status["print_task_config"] = {
                "filament_exist": [True, True, False, True],
                "filament_type": ["PLA", "PETG", "NONE", "PLA"],
                "filament_vendor": ["Snapmaker", "Generic", "NONE", "NONE"],
                "filament_sub_type": ["SnapSpeed", "Basic", "NONE", "NONE"],
                "filament_official": [True, False, False, False],
                "filament_color_rgba": ["F26A1BFF", "1C1C1EFF", "FFFFFFFF", "3B82F6FF"],
                "extruder_map_table": list(range(4)) + [0] * 28,
            }
            # The RFID reader's record per head, in the U1 firmware's documented field names (filament_detect.info).
            self.status["filament_detect"] = {
                "info": [{
                    "VENDOR": "Snapmaker", "MAIN_TYPE": "PLA", "SUB_TYPE": "SnapSpeed",
                    "RGB_1": 0xF26A1B, "ALPHA": 255, "HOTEND_MIN_TEMP": 190, "HOTEND_MAX_TEMP": 230,
                    "BED_TEMP": 60, "WEIGHT": 1000, "DIAMETER": 175, "CARD_UID": [4, 161, 178, 195],
                    "OFFICIAL": True
                }, {}, {}, {}]
            }
        if chamber:
            self.status[chamber] = {"temperature": 31.5}
        if not u1:
            # configfile get_status: {"settings": {section: {option: value}}} (klippy/configfile.py)
            self.status["configfile"] = {
                "settings": {
                    "printer": {"kinematics": kinematics},
                    "extruder": {"nozzle_diameter": nozzle_diameter}
                }
            }
        self.layer_info = layer_info
        # Moonraker's temperature_store (components/data_store.py): one reading a second per
        # sensor, "temperatures"/"targets"/"powers"; None means the endpoint isn't there.
        self.temperature_store = None
        # extras/query_endstops.py _handle_web_request: {name: "open" | "TRIGGERED"}
        self.endstops = {"x": "open", "y": "open", "z": "TRIGGERED"}
        # klippy/webhooks.py _handle_help: {COMMAND: description}
        self.gcode_help = {"HELP": "Report the list of available extended G-Code commands",
                           "QUERY_ENDSTOPS": "Report on the status of each endstop"}
        self.objects = sorted(set(self.status) | {"gcode", "configfile", "heaters", "mcu"})

        handler = self._handler_class()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    # -- test controls ------------------------------------------------------

    def close(self):
        for t in self._timers:
            t.cancel()
        self.drop_websockets()
        self.server.shutdown()
        self.server.server_close()

    def drop_websockets(self):
        with self.lock:
            clients, self._clients = list(self._clients), []
        for c in clients:
            try:
                c["sock"].shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def system_info(self):
        """u1-moonraker components/machine.py: product_info names the model, the serial and the name set."""
        return {
            "system_info": {
                "product_info": {
                    "machine_type": "Snapmaker U1", "serial_number": getattr(self, "serial", ""),
                    "nozzle_diameter": [0.4] * 4, "device_name": self.device_name
                }
            }
        }

    def set(self, obj, **fields):
        """Change Klipper's state and push the difference, as Klipper would."""
        with self.lock:
            self.status.setdefault(obj, {}).update(copy.deepcopy(fields))
            if obj == "print_stats" and fields.get("state") in ("complete", "cancelled", "error"):
                # The firmware gives the head map back to the identity when a print ends, fails or is cancelled.
                ptc = self.status.get("print_task_config")
                if ptc and "extruder_map_table" in ptc:
                    ptc["extruder_map_table"] = list(range(4)) + [0] * 28
        self._push()

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        for c in list(self._clients):
            self._send(c, msg)

    def later(self, seconds, fn):
        t = threading.Timer(seconds, fn)
        t.daemon = True
        self._timers.append(t)
        t.start()

    def define_objects(self, *names):
        """What a file's EXCLUDE_OBJECT_DEFINE lines leave in Klipper's status."""
        objects = sorted(({
            "name": n.upper(), "center": [100.0 + 30 * i, 120.0],
            "polygon": [[90.0 + 30 * i, 110.0], [110.0 + 30 * i, 110.0], [110.0 + 30 * i, 130.0]]
        } for i, n in enumerate(names)),
                         key=lambda o: o["name"])
        self.set("exclude_object",
                 objects=objects,
                 excluded_objects=[],
                 current_object=objects[0]["name"])

    def raise_exception(self, level, ident, index, number, message, oneshot=True):
        """
        A problem the way the U1's firmware raises it: a level 2 pauses the print, a level 3 stops it, the details
        become print_stats.exception, and its Moonraker tells every client (with the time). A problem that is not
        one-shot also stays in exception_manager until clear_exception.
        """
        exc = {"id": ident, "index": index, "code": number, "level": level, "message": message}
        stats = {"exception": dict(exc)}
        if self.status["print_stats"].get("state") == "printing" and level >= 2:
            stats["state"] = "paused" if level == 2 else "error"
        self.set("print_stats", **stats)
        self.notify("notify_exception_notification", [dict(exc, timestamp=time.time())])
        if not oneshot:
            with self.lock:
                standing = [
                    e for e in self.status["exception_manager"]["exceptions"]
                    if (e["id"], e["index"], e["code"]) != (ident, index, number)
                ] + [dict(exc)]
            self.set("exception_manager", exceptions=standing)
            self.notify("notify_exception_status", [{"exceptions": standing}])

    def clear_exception(self, ident, index, number):
        with self.lock:
            standing = [e for e in self.status["exception_manager"]["exceptions"]
                        if (e["id"], e["index"], e["code"]) != (ident, index, number)]
        self.set("exception_manager", exceptions=standing)
        self.notify("notify_exception_status", [{"exceptions": standing}])

    def begin_print(self, filename, **stats):
        self.set("print_stats", state="printing", filename=filename, **stats)
        # a print start forgets a saved one
        self.set("virtual_sdcard", is_active=True, progress=0.1, pl_env_valid=False)

    def klippy_disconnect(self):
        with self.lock:
            self.klippy_state = "disconnected"
            for c in self._clients:
                c["sub"] = None
        self.notify("notify_klippy_disconnected")

    def klippy_ready(self):
        with self.lock:
            self.klippy_state = "ready"
        self.notify("notify_klippy_ready")

    # -- Klipper behaviour ----------------------------------------------------

    def _query(self, objects):
        out = {}
        with self.lock:
            for name, fields in (objects or {}).items():
                if name not in self.status:
                    continue                     # missing objects are simply left out
                src = self.status[name]
                keys = list(src) if fields is None else fields
                out[name] = {k: copy.deepcopy(src[k]) for k in keys if k in src}
        return out

    def _push(self):
        if getattr(self, "mute_pushes", False):
            return                       # a status stream gone quiet while the socket stays open
        for c in list(self._clients):
            sub = c.get("sub")
            if not sub:
                continue
            diff = {}
            with self.lock:
                now = self._query(sub)
                for name, fields in now.items():
                    last = c["last"].get(name, {})
                    changed = {k: v for k, v in fields.items() if last.get(k) != v}
                    if changed:
                        diff[name] = changed
                        c["last"].setdefault(name, {}).update(copy.deepcopy(changed))
            if diff:
                self.sent_notifications.append(copy.deepcopy(diff))
                self._send(c, {"jsonrpc": "2.0", "method": "notify_status_update",
                               "params": [diff, time.monotonic()]})

    def say(self, line):
        """What Klipper's respond_info prints: every line marked "// " (gcode.py), kept in the gcode store and sent to every client as
        notify_gcode_response."""
        line = "// " + "\n// ".join(part.strip() for part in line.strip().split("\n"))
        with self.lock:
            self.gcode_store.append({"message": line, "time": time.time(), "type": "response"})
        if self.mute_responses:
            return
        self._said += 1
        if self.response_lag and self._said > 1:
            self.later(self.response_lag, lambda: self.notify("notify_gcode_response", [line]))
        else:
            self.notify("notify_gcode_response", [line])

    def _run_gcode(self, script):
        self.scripts.append(script)
        self._said = 0
        with self.lock:
            self.gcode_store.append({"message": script, "time": time.time(), "type": "command"})
        for prefix, message in self.gcode_errors.items():
            if script.startswith(prefix):
                return 400, message
        word = script.split(" ")[0].upper()
        if word == "SET_HEATER_TEMPERATURE":
            args = dict(p.split("=", 1) for p in script.split(" ")[1:] if "=" in p)
            heater = args.get("HEATER")
            if (heater not in self.status
                    or not (heater == "heater_bed" or heater.startswith("extruder"))):
                return 400, f"The value '{heater}' is not valid for HEATER"
            self.set(heater, target=float(args.get("TARGET", 0)))
        elif word == "SET_PRINT_FILAMENT_CONFIG":
            args = dict(p.split("=", 1) for p in script.split()[1:] if "=" in p)
            n = int(args["CONFIG_EXTRUDER"])
            ptc = copy.deepcopy(self.status["print_task_config"])
            ptc["filament_color_rgba"][n] = args["FILAMENT_COLOR_RGBA"]
            ptc["filament_type"][n] = args["FILAMENT_TYPE"]
            self.set("print_task_config", **ptc)
        elif word == "SET_PRINT_EXTRUDER_MAP":
            # The firmware's own rules: refused while a print runs or is paused, one slot per command, both ends checked.
            if self.status["print_stats"]["state"] in ("printing", "paused"):
                return 400, "not allowed to set extruder map during printing!"
            args = dict(p.split("=", 1) for p in script.split()[1:] if "=" in p)
            if "CONFIG_EXTRUDER" not in args or "MAP_EXTRUDER" not in args:
                return 400, "incomplete parameters"
            try:
                slot, head = int(args["CONFIG_EXTRUDER"]), int(args["MAP_EXTRUDER"])
            except ValueError:
                return 400, "invalid extruder index"
            if not (0 <= slot < 32 and 0 <= head < 4):
                return 400, "invalid extruder index"
            ptc = copy.deepcopy(self.status["print_task_config"])
            ptc["extruder_map_table"][slot] = head
            self.set("print_task_config", **ptc)
        elif word == "EXCLUDE_OBJECT":
            # Klipper upper-cases the name and adds it whatever it is - it
            # never checks the object exists (extras/exclude_object.py).
            args = dict(p.split("=", 1) for p in script.split(" ")[1:] if "=" in p)
            name = args.get("NAME", "").upper()
            if name:
                excluded = sorted(set(self.status["exclude_object"]["excluded_objects"]) | {name})
                self.set("exclude_object", excluded_objects=excluded)
        elif word == "SDCARD_PRINT_PL_CLEAR_ENV":
            if self.status["print_stats"]["state"] == "printing":
                # u1-klipper cmd_SDCARD_PRINT_PL_CLEAR_ENV
                return 400, "Do not delete power-loss info during printing"
            self.set("virtual_sdcard", pl_env_valid=False)
        elif word == "SDCARD_PRINT_FILE":
            name = script.split('FILENAME="', 1)[1].rsplit('"', 1)[0]
            if name not in self.files:
                return 400, "Unable to open file"
            self.set("print_stats", filename=name)
            self.later(self.start_delay, lambda: self.begin_print(name))
        elif word == "PID_CALIBRATE":
            # Klipper's PID_CALIBRATE: the heater must exist; the result is printed once the tuning ends.
            args = dict(p.split("=", 1) for p in script.split(" ")[1:] if "=" in p)
            heater = args.get("HEATER")
            if (heater not in self.status
                    or not (heater == "heater_bed" or heater.startswith("extruder"))):
                return 400, f"Unknown heater '{heater}'"
            if self.tune_delay:
                time.sleep(self.tune_delay)
            target = float(args.get("TARGET", 0))
            self.pid_runs.append((heater, target))
            self.say("PID parameters: pid_Kp=22.865 pid_Ki=1.292 pid_Kd=101.178\n"
                     "The SAVE_CONFIG command will update the printer config file")
            self.set(heater, target=0.0)                      # the tuning ends with the heater off
        elif word == "SHAPER_CALIBRATE":
            if self.tune_delay:
                time.sleep(self.tune_delay)
            self.shaper_runs += 1
            for letter, base in (("x", 53.4), ("y", 40.8)):
                self.say(
                    f"Fitted shaper 'mzv' frequency = {base} Hz (vibrations = 1.7%, smoothing ~= "
                    "0.121)"
                )
                self.say(
                    f"Recommended shaper_type_{letter} = mzv, shaper_freq_{letter} = {base} Hz")
                self.say(f"Selected shaper_type_{letter} = mzv, shaper_freq_{letter} = {base} Hz")
                self.input_shaper[letter] = ("mzv", base, 0.1)
        elif word == "SET_INPUT_SHAPER":
            for letter in ("x", "y"):
                kind, freq, damping = self.input_shaper[letter]
                self.say("shaper_type_%s:%s shaper_freq_%s:%.3f damping_ratio_%s:%.6f" %
                         (letter, kind, letter, freq, letter, damping))
        for line in script.split("\n"):
            if line.strip().upper().split(" ")[0] == "BED_MESH_CALIBRATE":
                self._calibrate_mesh()
        return 200, "ok"

    def _calibrate_mesh(self):
        """Klipper's BED_MESH_CALIBRATE (docs/Bed_Mesh.md): the new mesh is ready at once and saved as the `default` profile.
        Rows run from the lowest Y, each row from the lowest X (klippy/extras/bed_mesh.py probe_finalize)."""
        if self.mesh_delay:
            time.sleep(self.mesh_delay)
        self.mesh_runs += 1
        run, size = self.mesh_runs, 5
        matrix = [[
            round(
                0.02 * (x - 2) - 0.01 * (y - 2) + 0.005 * run * (x - 2) * (y - 2) / 4 + 0.03 *
                ((x - 2)**2 + (y - 2)**2) / 8, 4) for x in range(size)
        ] for y in range(size)]
        self.set("bed_mesh",
                 profile_name="default",
                 probed_matrix=matrix,
                 mesh_min=[20.0, 20.0],
                 mesh_max=[250.0, 250.0],
                 profiles={"default": {}})

    # -- HTTP + WebSocket -----------------------------------------------------

    def _handler_class(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _reply(self, status, payload, raw=None, ctype="application/json; charset=UTF-8"):
                body = raw if raw is not None else json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _error(self, status, message):
                self._reply(status, {"error": {"code": status, "message": message}})

            def _authorised(self):
                bearer = (self.headers.get("Authorization") or "")[7:]
                return (not fake.api_key or self.headers.get("X-Api-Key") == fake.api_key
                        or bearer in fake._tokens)

            def _fault(self, path):
                f = fake.http_faults.get(path)
                if not f:
                    return False
                if f.get("delay"):
                    time.sleep(f["delay"])
                if f.get("truncate"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", "5000")
                    self.end_headers()
                    self.wfile.write(b'{"result": {"eventt')
                    self.wfile.flush()
                    self.close_connection = True
                    return True
                if f.get("html"):
                    self._reply(200,
                                None,
                                raw=b"<!DOCTYPE html><html><body>Router login</body></html>",
                                ctype="text/html")
                    return True
                if f.get("status"):
                    self._error(f["status"], f.get("message", "Internal Server Error"))
                    return True
                return False

            def do_GET(self):
                parsed = urlparse(self.path)
                fake.requests.append(("GET", parsed.path))
                if parsed.path == "/websocket":
                    return self._websocket()
                if self._fault(parsed.path):
                    return None
                if not self._authorised():
                    return self._error(401, "Unauthorized")
                q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                if parsed.path == "/server/database/item":
                    return self._db("GET", q)
                if parsed.path == "/server/webcams/list":
                    return self._reply(200, {"result": {"webcams": fake.webcams}})
                if parsed.path == "/access/api_key":
                    if (self.headers.get("Authorization") or "")[7:] not in fake._tokens:
                        return self._error(401, "Unauthorized")
                    return self._reply(200, {"result": fake.api_key})
                if parsed.path in ("/webcam/snapshot.jpg", "/webcam/stream.mjpg"):
                    if fake.webcam_picture is None:
                        return self._error(404, "Not Found")
                    if parsed.path.endswith(".jpg"):
                        # stream-http.py streams the JPEG without a length and closes.
                        self.send_response(200)
                        self.send_header("Content-Type", "image/jpeg")
                        self.end_headers()
                        self.wfile.write(fake.webcam_picture)
                        self.close_connection = True
                        return None
                    self.send_response(200)
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.end_headers()
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                                     + fake.webcam_picture + b"\r\n")
                    self.close_connection = True
                    return None
                # Moonraker serves its JSON-RPC methods over HTTP as well
                # (server.info -> GET /server/info), with the same result.
                if parsed.path == "/server/files/camera/monitor.jpg":
                    if not getattr(fake, "camera_monitoring", False):
                        return self._error(404, "Camera not monitoring")
                    picture = b"\xff\xd8fake-camera-fixture\xff\xd9"
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(picture)))
                    self.end_headers()
                    self.wfile.write(picture)
                    return
                if parsed.path == "/server/info":
                    return self._reply(
                        200, {
                            "result": {
                                "klippy_connected": fake.klippy_state != "disconnected",
                                "klippy_state": fake.klippy_state, "components": [],
                                "failed_components": [], "registered_directories": ["gcodes"],
                                "warnings": [], "websocket_count": len(
                                    fake._clients), "moonraker_version": "fake",
                                "api_version": [1, 5, 0], "api_version_string": "1.5.0"
                            }
                        })
                if parsed.path == "/printer/objects/list":
                    if fake.klippy_state != "ready":
                        return self._error(503, "Klippy Host not connected")
                    return self._reply(200, {"result": {"objects": list(fake.objects)}})
                if parsed.path == "/server/history/list":
                    limit, start = int(q.get("limit", 50)), int(q.get("start", 0))
                    jobs = list(fake.history)
                    if q.get("order", "desc").upper() == "DESC":
                        jobs.reverse()
                    if limit > 0:
                        jobs = jobs[start:start + limit]
                    return self._reply(200, {"result": {"count": len(jobs), "jobs": jobs}})
                for video_root in ("camera", "timelapse"):
                    if parsed.path.startswith("/server/files/%s/" % video_root):
                        # A recorded video, sent slowly when fake.video_chunk_delay is set (the U1's own video files are large
                        # and its Wi-Fi is slow: the reported times were 78 to 219 s).
                        from urllib.parse import unquote
                        data = fake.videos.get(
                            (video_root,
                             unquote(parsed.path[len("/server/files/%s/" % video_root):])))
                        if data is None:
                            return self._error(404, "File does not exist")
                        # Moonraker's file server answers a single "Range: bytes=a-b" with 206, as a browser's scrub needs.
                        import re as _re
                        wanted = _re.fullmatch(
                            r"bytes=(\d*)-(\d*)", (self.headers.get("Range") or "").strip()
                        )
                        first, last = (wanted.groups() if wanted else ("", ""))
                        start, end = 0, len(data) - 1
                        if wanted and (first or last):
                            start, end = ((max(0,
                                               len(data) - int(last)),
                                           len(data) - 1) if first == "" else
                                          (int(first),
                                           min(len(data) - 1,
                                               int(last) if last else len(data) - 1)))
                        self.send_response(206 if (wanted and (first or last)) else 200)
                        self.send_header("Content-Type", "video/mp4")
                        self.send_header("Accept-Ranges", "bytes")
                        if wanted and (first or last):
                            self.send_header("Content-Range", "bytes %d-%d/%d" %
                                             (start, end, len(data)))
                        self.send_header("Content-Length", str(end - start + 1))
                        self.end_headers()
                        step = 65536
                        body = data[start:end + 1]
                        for at in range(0, len(body), step):
                            self.wfile.write(body[at:at + step])
                            if fake.video_chunk_delay:
                                time.sleep(fake.video_chunk_delay)
                        return
                if parsed.path.startswith("/server/files/logs/"):
                    # The logs root, read-only to clients: Deja Vu1's screen writes its live picture and note there.
                    from urllib.parse import unquote
                    data = fake.logs_files.get(unquote(parsed.path[len("/server/files/logs/"):]))
                    if data is None:
                        return self._error(404, "File does not exist")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if parsed.path.startswith("/server/files/gcodes/"):
                    # File download (Moonraker docs/external_api/file_manager.md,
                    # "File download": GET /server/files/{root}/{filename}).
                    from urllib.parse import unquote
                    data = fake.files.get(unquote(parsed.path[len("/server/files/gcodes/"):]))
                    if data is None:
                        return self._error(404, "File does not exist")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if parsed.path == "/server/files/directory":
                    # file_manager.py get_directory: one folder, no recursion; a folder that isn't there is a 400.
                    want = q.get("path", "gcodes").strip("/")
                    if not want.startswith("config/"):
                        return self._error(400, "Only config folders are kept by this stand-in")
                    sub = want[len("config/"):] + "/"
                    found = [{
                        "filename": k[len(sub):], "modified": 0, "size": len(v), "permissions": "rw"
                    }
                             for k, v in fake.config_files.items()
                             if k.startswith(sub) and "/" not in k[len(sub):]]
                    if not found:
                        return self._error(400, f"Directory does not exist ({want})")
                    return self._reply(
                        200, {
                            "result": {
                                "dirs": [], "files": found,
                                "root_info": {"name": "config", "permissions": "rw"}
                            }
                        })
                if parsed.path == "/server/files/metadata":
                    meta = fake.metadata.get(q.get("filename"))
                    if meta is None:
                        return self._error(404, f"Metadata not available for <{q.get('filename')}>")
                    return self._reply(200, {"result": meta})
                if parsed.path == "/server/files/list":
                    # file_manager.py get_file_list(list_format=True): newest first, path/modified/size.
                    items = [{
                        "path": n, "modified": 1_700_000_000.0 + i, "size": len(d),
                        "permissions": "rw"
                    } for i, (n, d) in enumerate(fake.files.items())]
                    return self._reply(200, {"result": sorted(items, key=lambda f: -f["modified"])})
                if parsed.path == "/server/job_queue/status":
                    # job_queue.py _handle_queue_status
                    return self._reply(
                        200, {
                            "result": {
                                "queued_jobs": list(getattr(fake, "job_queue", [])),
                                "queue_state": "ready"
                            }
                        })
                if parsed.path == "/machine/system_info":
                    if fake.device_name is None:
                        return self._error(404, "Not Found")
                    return self._reply(200, {"result": fake.system_info()})
                if parsed.path == "/printer/objects/query":
                    # HTTP form of printer.objects.query: ?name=field1,field2 (an empty value: every field).
                    raw = parse_qs(parsed.query, keep_blank_values=True)
                    wanted = {k: (v[0].split(",") if v[0] else None) for k, v in raw.items()}
                    return self._reply(200, {"result": {"eventtime": time.monotonic(),
                                                        "status": fake._query(wanted)}})
                if parsed.path == "/server/temperature_store":
                    if fake.temperature_store is None:
                        return self._error(404, "Not Found")
                    return self._reply(200, {"result": fake.temperature_store})
                if parsed.path == "/printer/query_endstops/status":
                    return self._reply(200, {"result": dict(fake.endstops)})
                if parsed.path == "/server/gcode_store":
                    # Moonraker's gcode store (documentation: server.gcode_store): the last `count` lines, oldest first.
                    count = int((parse_qs(parsed.query).get("count") or ["100"])[0])
                    with fake.lock:
                        rows = list(fake.gcode_store)[-count:]
                    return self._reply(200, {"result": {"gcode_store": rows}})
                if parsed.path == "/printer/gcode/help":
                    return self._reply(200, {"result": dict(fake.gcode_help)})
                if parsed.path == "/machine/update/status":
                    if not fake.update_manager:
                        return self._error(404, "Not Found")
                    return self._reply(200, {"result": fake.update_manager})
                return self._error(404, "Not Found")

            def do_POST(self):
                parsed = urlparse(self.path)
                fake.requests.append(("POST", parsed.path))
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                if self._fault(parsed.path):
                    return None
                if parsed.path == "/webcam/webrtc":
                    # The Extended Firmware's camera signalling (paxx12/v4l2-mpp stream-http):
                    # "request" -> an offer with an id; "answer" and "remote_candidate" -> {}.
                    msg = json.loads(raw or b"{}")
                    fake.webrtc_messages.append(msg)
                    if msg.get("type") == "request":
                        return self._reply(200, {},
                                           raw=json.dumps({
                                               "type": "offer", "id": "pc-1", "sdp": "v=0\r\n",
                                               "iceServers": []
                                           }).encode())
                    return self._reply(200, {}, raw=b"{}")
                if parsed.path == "/access/login":
                    # authorization.py: no sign-in needed to sign in; a wrong
                    # password is "Invalid Password", an unknown user "Unregistered User".
                    creds = json.loads(raw or b"{}")
                    user = creds.get("username")
                    if user not in fake.users:
                        return self._error(400, f"Unregistered User: {user}")
                    if fake.users[user] != creds.get("password"):
                        return self._error(400, "Invalid Password")
                    token = f"token-{len(fake._tokens) + 1}"
                    fake._tokens.add(token)
                    return self._reply(
                        200, {
                            "result": {
                                "username": user, "token": token, "source": "moonraker",
                                "refresh_token": "r-" + token, "action": "user_logged_in"
                            }
                        })
                if not self._authorised():
                    return self._error(401, "Unauthorized")
                if parsed.path == "/server/files/upload":
                    return self._upload(raw)
                if parsed.path == "/server/files/move":
                    return self._move(json.loads(raw or b"{}"))
                if parsed.path == "/server/database/item":
                    return self._db("POST", json.loads(raw or b"{}"))
                body = (json.loads(raw)
                        if raw and "json" in (self.headers.get("Content-Type") or "") else {})
                q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                args = {**q, **body}
                path = parsed.path
                if path.startswith("/printer/") and fake.klippy_state != "ready":
                    return self._error(503, "Klippy Host not connected")
                with fake.lock:
                    ps = fake.status["print_stats"]
                    state = ps["state"]
                if path == "/printer/objects/query":
                    return self._reply(
                        200, {
                            "result": {
                                "eventtime": time.monotonic(), "status": fake._query(
                                    args.get("objects"))
                            }
                        })
                if path == "/printer/print/pause":
                    # u1-klipper pause_resume.py cmd_PAUSE: over an excluded object it
                    # answers ok and doesn't pause.
                    if fake.status["exclude_object"].get("in_excluded_region"):
                        return self._reply(200, {"result": "ok"})
                    if not fake.is_paused:
                        fake.is_paused = True
                        if state == "printing":
                            fake.set("print_stats", state="paused")
                    return self._reply(200, {"result": "ok"})
                if path == "/printer/print/resume":
                    if fake.is_paused:
                        fake.is_paused = False
                        if state == "paused":
                            fake.later(fake.resume_delay,
                                       lambda: fake.set("print_stats", state="printing"))
                    return self._reply(200, {"result": "ok"})
                if path == "/printer/print/cancel":
                    fake.is_paused = False
                    if state in ("printing", "paused"):
                        fake.set("print_stats", state="cancelled")
                        fake.set("virtual_sdcard", is_active=False)
                    return self._reply(200, {"result": "ok"})
                if path == "/printer/print/start":
                    if fake.refuse_start_busy and state in ("printing", "paused"):
                        return self._reply(
                            200, {
                                "result": {
                                    "state": "error",
                                    "message": "Printer is not ready to start a new print job."
                                }
                            })
                    status, message = fake._run_gcode(
                        f'SDCARD_PRINT_FILE FILENAME="{args.get("filename")}"')
                    if status != 200:
                        return self._error(status, message)
                    return self._reply(200, {"result": "ok"})
                if path == "/printer/gcode/script":
                    status, message = fake._run_gcode(args.get("script", ""))
                    if status != 200:
                        return self._error(status, message)
                    return self._reply(200, {"result": "ok"})
                if path == "/printer/firmware_restart":
                    return self._reply(200, {"result": "ok"})
                return self._error(404, "Not Found")

            def _db(self, method, args):
                # Moonraker's database.py: an unknown namespace or key is 404; "moonraker" is protected from writes.
                ns, key = str(args.get("namespace") or ""), str(args.get("key") or "")
                if not ns:
                    return self._error(400, "No namespace given")
                with fake.lock:
                    if method == "POST":
                        if ns in ("moonraker", "database"):
                            return self._error(403,
                                               f"Write access to namespace '{ns}' is forbidden")
                        fake.database.setdefault(ns, {})[key] = args.get("value")
                        return self._reply(
                            200,
                            {"result": {"namespace": ns, "key": key, "value": args.get("value")}})
                    if ns not in fake.database:
                        return self._error(404, f"Namespace '{ns}' not found")
                    if key not in fake.database[ns]:
                        return self._error(404, f"Key '{key}' in namespace '{ns}' not found")
                    value = fake.database[ns][key]
                    if method == "DELETE":
                        del fake.database[ns][key]
                    return self._reply(200,
                                       {"result": {"namespace": ns, "key": key, "value": value}})

            def do_DELETE(self):
                from urllib.parse import unquote
                parsed = urlparse(self.path)
                fake.requests.append(("DELETE", parsed.path))
                if self._fault(parsed.path):
                    return None
                if not self._authorised():
                    return self._error(401, "Unauthorized")
                if parsed.path == "/server/database/item":
                    return self._db("DELETE", {k: v[0] for k, v in parse_qs(parsed.query).items()})
                prefix = "/server/files/gcodes/"
                if parsed.path.startswith(prefix):
                    return self._delete(unquote(parsed.path[len(prefix):]))
                if parsed.path.startswith("/server/files/config/"):
                    key = unquote(parsed.path[len("/server/files/config/"):])
                    if fake.config_files.pop(key, None) is None:
                        return self._error(400, f"Invalid file path: config/{key}")
                    return self._reply(200, {
                        "result": {
                            "item": {"path": key, "root": "config"}, "action": "delete_file"
                        }
                    })
                return self._error(404, "Not Found")

            def _in_use(self, path):
                # file_manager.py _handle_operation_check: the file a print is running or has paused.
                ps = fake.status["print_stats"]
                return ps["state"] in ("printing", "paused") and ps["filename"] == path

            def _delete(self, path):
                with fake.lock:
                    if path not in fake.files:
                        return self._error(400, f"Invalid file path: gcodes/{path}")
                    if self._in_use(path):
                        return self._error(403, "File currently in use")
                    fake.files.pop(path)
                    fake.metadata.pop(path, None)
                fake.deleted.append(path)
                return self._reply(
                    200,
                    {"result": {"item": {"path": path, "root": "gcodes"}, "action": "delete_file"}})

            def _move(self, body):
                # file_manager.py _handle_file_move_copy: both paths start with the root; the source and an existing
                # destination must not be in use; shutil.move REPLACES a file already at the destination.
                source, dest = str(body.get("source") or ""), str(body.get("dest") or "")
                if not source.startswith("gcodes/") or not dest.startswith("gcodes/"):
                    return self._error(400, "Invalid root path")
                source, dest = source[len("gcodes/"):], dest[len("gcodes/"):]
                with fake.lock:
                    if source not in fake.files:
                        return self._error(400, f"File gcodes/{source} does not exist")
                    if dest in fake.files and self._in_use(dest):
                        return self._error(403, "File currently in use")
                    if self._in_use(source):
                        return self._error(403, "File currently in use")
                    fake.files[dest] = fake.files.pop(source)
                    if source in fake.metadata:
                        fake.metadata[dest] = fake.metadata.pop(source)
                fake.moved.append((source, dest))
                return self._reply(
                    200,
                    {
                        "result": {
                            "item": {"path": dest, "root": "gcodes", "permissions": "rw"},
                            "source_item": {"path": source, "root": "gcodes"},
                            "action": "move_file",
                        }
                    },
                )

            def _upload(self, raw):
                ctype = self.headers.get("Content-Type", "")
                msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                    b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
                fields, file_name, data = {}, None, None
                for part in msg.iter_parts():
                    name = part.get_param("name", header="content-disposition")
                    if name == "file":
                        file_name = part.get_filename()
                        data = part.get_payload(decode=True)
                    else:
                        fields[name] = part.get_content().strip()
                if data is None:
                    return self._error(400, "No file received")
                if fake.corrupt_uploads:
                    data = data[:-1]
                calc = hashlib.sha256(data).hexdigest()
                if fields.get("checksum") and fields["checksum"].lower() != calc:
                    return self._error(
                        422, f"File checksum mismatch: expected {fields['checksum']}, "
                        f"calculated {calc}")
                if fields.get("root") == "config":
                    if not fake.config_writable:
                        return self._error(400, "Invalid root request: config")
                    if fake.config_read_only:
                        return self._error(403, "File update not permitted")
                    folder = fields.get("path", "").strip("/")
                    fake.config_files[(folder + "/" if folder else "") + file_name] = data
                else:
                    fake.files[file_name] = data
                return self._reply(
                    201, {
                        "item": {
                            "path": file_name, "root": fields.get("root", "gcodes"),
                            "modified": time.time(), "size": len(data), "permissions": "rw"
                        }, "print_started": False, "print_queued": False, "action": "create_file"
                    })

            def _websocket(self):
                try:
                    response = ws.handshake_response(self.headers)
                except ws.ProtocolError as exc:
                    return self._error(400, str(exc))
                self.wfile.write(response)
                self.wfile.flush()
                self.close_connection = True
                conn = ws.WebSocketConnection(self.rfile, self.wfile, threading.Lock())
                with fake.lock:
                    fake._conn_seq += 1
                    client = {"conn": conn, "sock": self.connection, "sub": None, "last": {},
                              "id": fake._conn_seq, "identified": False}
                    fake._clients.append(client)
                try:
                    while True:
                        # Server side: websocket.py insists client frames
                        # are masked - so this also proves the client masks.
                        fin, opcode, payload = ws.read_frame(self.rfile.read, require_mask=True)
                        if opcode == ws.OP_PING:
                            if fake.answer_pings:
                                conn._write(ws.encode_frame(payload, ws.OP_PONG))
                            continue
                        if opcode == ws.OP_CLOSE:
                            conn.close()
                            break
                        if opcode != ws.OP_TEXT:
                            continue
                        fake._rpc(client, json.loads(payload.decode("utf-8")))
                except (ws.ConnectionClosed, ws.ProtocolError, OSError, ValueError):
                    pass
                finally:
                    with fake.lock:
                        if client in fake._clients:
                            fake._clients.remove(client)
                return None

        return Handler

    def _send(self, client, message):
        try:
            client["conn"].send_text(json.dumps(message))
        except (ws.ConnectionClosed, OSError):
            pass

    def _rpc(self, client, msg):
        method, params, rid = msg.get("method"), msg.get("params") or {}, msg.get("id")

        def ok(result):
            self._send(client, {"jsonrpc": "2.0", "result": result, "id": rid})

        def err(code, message):
            self._send(client,
                       {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": rid})

        if method == "server.connection.identify":
            if client["identified"]:
                return err(400, "Connection already identified")
            if self.api_key and params.get("api_key") != self.api_key:
                return err(401, "Unauthorized")
            client["identified"] = True
            return ok({"connection_id": client["id"]})
        if self.api_key and not client["identified"]:
            return err(401, "Unauthorized")
        if method in ("camera.start_monitor", "camera.stop_monitor"):
            self.camera_params.append(params)
            if getattr(self, "camera_refused", False):
                return err(404, "Camera method not available")
            if self.camera_failed and method == "camera.start_monitor":
                return ok({"state": "failed", "message": self.camera_failed})
            if method == "camera.start_monitor" and getattr(self, "camera_reply_delay", 0):
                # The camera starts at once; only its answer is slow (the repeater can wait 10 s).
                self.camera_monitoring = True
                time.sleep(self.camera_reply_delay)
            self.camera_monitoring = method == "camera.start_monitor"
            self.camera_client = client["id"]
            reply = {"monitoring": self.camera_monitoring}
            if method == "camera.start_monitor":
                # Snapmaker's camera service: {"state": "success", "url": <where the pictures are>}.
                reply.update(state="success",
                             url=getattr(self, "camera_url", None)
                             or "/server/files/camera/monitor.jpg")
            return ok(reply)
        if method == "machine.system_info" and self.device_name is not None:
            # u1-moonraker components/machine.py: product_info holds the name set on the printer.
            return ok(self.system_info())
        if method == "server.exception.query":
            # u1-moonraker components/exception_manager.py: the problems it holds, as {"state": "success", "exceptions": [...]}
            if "exception_manager" not in self.status:
                return err(-32601, "Method not found")
            return ok({
                "state": "success",
                "exceptions": copy.deepcopy(self.status["exception_manager"]["exceptions"])
                + copy.deepcopy(self.system_exceptions)
            })
        if method == "server.info":
            return ok({
                "klippy_connected": self.klippy_state != "disconnected",
                "klippy_state": self.klippy_state, "components": [], "failed_components": [],
                "registered_directories": ["gcodes"
                                           ], "warnings": [], "websocket_count": len(self._clients),
                "moonraker_version": "fake", "api_version": [1, 5, 0], "api_version_string": "1.5.0"
            })
        if method == "printer.objects.list":
            if self.klippy_state != "ready":
                return err(503, "Klippy Host not connected")
            return ok({"objects": list(self.objects)})
        if method == "printer.objects.subscribe":
            objects = params.get("objects") or {}
            with self.lock:
                client["sub"] = objects
                full = self._query(objects)
                client["last"] = copy.deepcopy(full)
            return ok({"eventtime": time.monotonic(), "status": full})
        if method == "printer.objects.query":
            if self.klippy_state != "ready":
                return err(503, "Klippy Host not connected")
            with self.lock:
                full = self._query(params.get("objects") or {})
            return ok({"eventtime": time.monotonic(), "status": full})
        if method == "printer.emergency_stop":
            self.set("webhooks", state="shutdown", state_message="Shutdown due to M112 command")
            return ok("ok")
        return err(404, f"Method not found: {method}")

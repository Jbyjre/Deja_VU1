"""
Draws the printer screen without a printer: every page and overlay in every look, into PNG files. Used by the tests
and for the pictures in the docs. The printer below is made up and is labelled as such on nothing it could reach:
it never talks to a real printer.
"""

import atexit
import os
import shutil
import tempfile
import time

from . import canvas, errors, looks, settings, ui

DEMO = {
    "connected": True, "state": "printing", "klippy": "ready", "state_message": "",
    "filename": "Gridfinity bins 4 colour.gcode", "progress": 0.42, "duration": 5400.0,
    "left": 7400.0, "message": "", "layer": 118, "layers": 280, "file_position": 1000,
    "file_size": 9000000, "speed": 1.0, "bed": {"temp": 60.2,
                                                "target": 60.0}, "light": True, "homed": "xyz",
    "chamber": {"temp": 38.4, "target": 0.0}, "fan": 0.35, "pos": [118.2, 142.6, 23.4], "heads": [{
        "index": 0, "name": "T0", "label": "Head 1", "temp": 219.6, "target": 220.0, "active": True,
        "loaded": True, "material": "PLA", "color": "#1F6FEB", "nozzle": 0.4
    }, {
        "index": 1, "name": "T1", "label": "Head 2", "temp": 150.1, "target": 150.0,
        "active": False, "loaded": True, "material": "PLA", "color": "#F2F2F2", "nozzle": 0.4
    }, {
        "index": 2, "name": "T2", "label": "Head 3", "temp": 31.0, "target": 0.0, "active": False,
        "loaded": True, "material": "PETG", "color": "#E5382C", "nozzle": 0.4
    }, {
        "index": 3, "name": "T3", "label": "Head 4", "temp": 30.5, "target": 0.0, "active": False,
        "loaded": False, "material": "", "color": None, "nozzle": 0.4
    }, ], "problems": [],
}
FILES = [{"path": "Gridfinity bins 4 colour.gcode", "modified": 1797300000, "size": 9100000},
         {"path": "Phone stand PETG.gcode", "modified": 1797200000, "size": 4100000},
         {"path": "Calibration cube.gcode", "modified": 1797100000, "size": 600000},
         {"path": "Desk organiser.gcode", "modified": 1797000000, "size": 15800000},
         {"path": "Cable clips x20.gcode", "modified": 1796900000, "size": 2300000}]
META = {
    "slicer": "SnapmakerOrca",
    "slicer_version": "2.2.1",
    "estimated_time": 9240,
    "filament_weight_total": 86.4,
    "layer_height": 0.2,
    "filament_colors": ["#1F6FEB", "#F2F2F2", "#2255FF", "#FFD400"],
    "filament_type": "PLA;PLA;PLA;PLA",
}


class FakeClient:
    def __init__(self):
        self.sent = []

    def files(self):
        return list(FILES)

    def metadata(self, name):
        return dict(META)

    def command(self, what, wait=None, **params):
        self.sent.append((what, params))
        return True, ""

    def gcode(self, script, wait=None):
        return self.command("gcode", script=script)

    def sensors(self):
        return {"e0_filament": True, "e1_filament": True, "e2_filament": True, "e3_filament": False}

    def info(self):
        return {"klipper": "v0.12.0-simulated", "moonraker": "v0.9.3-simulated"}

    def webcams(self):
        return [{"name": "u1cam", "enabled": True}]

    def settings_query(self, objects):
        import copy
        return copy.deepcopy(SETTINGS_STATUS)

    def macros(self):
        return {
            "AUTO_FEEDING": "", "UNLOAD_FILAMENT": "{% set e = params.EXTRUDER|default(0)|int %}"
        }


class FakeWifi:
    """A made-up Wi-Fi: three networks in reach, one joined. Joining checks the password against WIFI_PASSWORD."""
    PASSWORD = "printer-garden"

    def __init__(self):
        self.current = "Workshop"
        self.known = ["Workshop", "Garage 5G"]

    def status(self):
        return {"available": True, "state": "COMPLETED", "ssid": self.current, "ip": "192.168.1.50",
                "mac": "a0:b1:c2:d3:e4:f5", "signal": -58, "connected": True}

    def saved(self):
        return [{"id": str(i), "ssid": s, "current": s == self.current}
                for i, s in enumerate(self.known)]

    def scan(self, wait_s=3.0):
        rows = [("Workshop", -58, True), ("Garage 5G", -71, True), ("Neighbours", -83, True),
                ("Cafe guest", -88, False)]
        return [{
            "ssid": n, "signal": lvl, "secure": sec, "sae_only": False, "saved": n in self.known,
            "current": n == self.current
        } for n, lvl, sec in rows]

    def join(self, ssid, password="", sae_only=False):
        if ssid not in self.known and password != self.PASSWORD:
            return False, "The printer couldn't join. The password may be wrong or the signal too weak; it went back " \
                          "to the network it had."
        if ssid not in self.known:
            self.known.append(ssid)
        self.current = ssid
        return True, "Joined %s." % ssid

    def forget(self, ssid):
        if ssid not in self.known:
            return False, "That network isn't saved."
        self.known.remove(ssid)
        return True, "Forgot %s." % ssid


SETTINGS_STATUS = {
    "print_task_config": {
        "auto_bed_leveling": True,
        "flow_calibrate": False,
        "shaper_calibrate": False,
        "time_lapse_camera": True,
        "auto_replenish_filament": True,
        "replenish_ignore_color": False,
        "filament_entangle_detect": True,
        "filament_entangle_sen": "medium",
        "end_led_turn_off": False,
    },
    "defect_detection": {
        "main_enable": True,
        "clean_bed": {"enable": True, "sensitivity": "medium"},
        "noodle": {"enable": True, "sensitivity": "medium"},
        "wraphead": {"enable": False},
    },
    "extruder": {
        "nozzle_diameter": 0.4,
        "nozzle_volume_type": "standard",
        "switch_count": 1284,
        "retry_count": 3,
        "error_count": 0,
    },
    "extruder1": {
        "nozzle_diameter": 0.4,
        "nozzle_volume_type": "standard",
        "switch_count": 1190,
        "retry_count": 1,
        "error_count": 0,
    },
    "extruder2": {
        "nozzle_diameter": 0.4,
        "nozzle_volume_type": "high_flow",
        "switch_count": 640,
        "retry_count": 0,
        "error_count": 0,
    },
    "extruder3": {
        "nozzle_diameter": 0.6,
        "nozzle_volume_type": "standard",
        "switch_count": 212,
        "retry_count": 2,
        "error_count": 1,
    },
}


def _picture(colours):
    """A made-up preview: a few coloured bins on a plate, so the file pictures can be seen in the simulator."""
    from .ui_more import rgba_from_canvas
    cv = canvas.Canvas(48, 48)
    cv.fill(0, 0, 48, 48, (52, 56, 64))
    cv.rrect(4, 30, 40, 12, 3, (90, 96, 108))
    for i, col in enumerate(colours):
        cv.rrect(6 + i * 10, 16 - (i % 2) * 6, 9, 16 + (i % 2) * 6, 2, canvas.rgb(col))
    return rgba_from_canvas(cv)


def fake_gcode(path, layers=60, height=0.2, size=40.0, centre=(135.0, 135.0), objects=2):
    """Write a small sliced file the way Snapmaker's slicer writes one: layer changes, `;TYPE:` comments, absolute extrusion
    and a tool change halfway. Two square parts side by side, each a ring of outer walls with infill inside. Returns the
    list of (byte offset, x, y, z) of every outer-wall line, so a test can ask where the head is at a given byte."""
    marks, out, offset = [], [], 0

    def put(line):
        nonlocal offset
        out.append(line)
        offset += len(line) + 1
    put("; generated for the simulator")
    put("M82")
    put("G90")
    put("T0")
    e = 0.0
    half = size / 2.0
    for layer in range(1, layers + 1):
        z = round(layer * height, 3)
        put(";LAYER_CHANGE")
        put(";Z:%g" % z)
        put("G1 Z%g F600" % z)
        if layer == layers // 2:
            put("T1")
        for k in range(objects):
            cx = centre[0] + (k - (objects - 1) / 2.0) * (size + 20.0)
            cy = centre[1]
            corners = [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half),
                       (cx - half, cy + half), (cx - half, cy - half)]
            put(";TYPE:Outer wall")
            put("G1 X%.3f Y%.3f F6000" % corners[0])
            for (ax, ay), (bx, by) in zip(corners, corners[1:]):
                marks.append((offset, ax, ay, z))
                steps = 8
                for j in range(1, steps + 1):
                    x, y = ax + (bx - ax) * j / steps, ay + (by - ay) * j / steps
                    e += 0.4
                    marks.append((offset, x, y, z))
                    put("G1 X%.3f Y%.3f E%.4f F3000" % (x, y, e))
            put(";TYPE:Sparse infill")
            for j in range(1, 5):
                y = cy - half + j * size / 5.0
                put("G1 X%.3f Y%.3f F6000" % (cx - half + 2, y))
                e += 0.8
                put("G1 X%.3f Y%.3f E%.4f F3000" % (cx + half - 2, y, e))
    put("M104 S0")
    with open(path, "w") as fh:
        fh.write("\n".join(out) + "\n")
    return marks


_LIVE = {}


def live_state(app, fraction):
    """Put a sliced file in a temporary folder (once per run), point the screen at it and give it a reading with the head
    `fraction` of the way through the file; the toolpath is read before this returns."""
    if not _LIVE:
        folder = tempfile.mkdtemp(prefix="dvlive")
        atexit.register(shutil.rmtree, folder, True)
        _LIVE.update(folder=folder,
                     marks=fake_gcode(os.path.join(folder, DEMO["filename"]),
                                      layers=300,
                                      size=60,
                                      objects=2))
    marks = _LIVE["marks"]
    offset, x, y, z = marks[min(len(marks) - 1, int(len(marks) * fraction))]
    app.gcode_dir = _LIVE["folder"]
    reading = dict(app.state, pos=[x, y, z], file_position=offset + 3000)
    app.update(reading)
    track = app.track_for()
    while track is not None and not track.done:
        time.sleep(0.005)
    app.update(dict(reading))


def make(state=None, look="glass"):
    st = settings.Settings(None)
    st.set("look", look)
    st.set("welcomed", True)          # the welcome has scenes of its own
    app = ui.App(FakeClient(),
                 st,
                 phone_url="http://192.168.1.50:8000/",
                 clock=lambda: 1797350000.0,
                 run_async=False,
                 version="0.21.0 (simulator)")
    app.anim_clock = lambda: 1.3          # every picture shows the same moment of each animation
    # a good Wi-Fi signal (the computer making pictures has none to read)
    app.read_wifi = lambda: 0.8
    app.read_route = lambda: True         # and a way out of the network
    app.camera = True
    app.transitions = False               # and no picture catches a page halfway through its slide
    app.update(dict(state or DEMO))
    pics = [["#1F6FEB", "#F2F2F2", "#E5382C", "#FFD400"], ["#2E8B57"], ["#B0B0B0"],
            ["#8B5A2B", "#F2F2F2"], ["#222222"]]
    for f, cols in zip(FILES, pics):
        app.pictures[f["path"]] = _picture(cols)
    app.printer_info = {
        "kind": "stock", "klipper": "v0.12.0-simulated", "moonraker": "v0.9.3-simulated"
    }
    app.colours = {0: "#2070F0", 1: "#F0F0F0", 2: "#E04030"}
    app.wifi_link = FakeWifi()
    return app


def scenes():
    idle = dict(DEMO, state="standby", progress=0.0, left=None, layer=None)
    idle["heads"] = [dict(h, target=0.0, active=(h["index"] == 0)) for h in DEMO["heads"]]
    idle.update(bed={"temp": 24.0, "target": 0.0},
                chamber={"temp": 24.6, "target": 0.0},
                fan=0.0,
                light=False)
    for h in idle["heads"]:
        h["temp"] = 24.5
    paused = dict(DEMO, state="paused", message="Change to the yellow spool on head 4")
    problem = dict(DEMO, state="paused", problems=[{"code": "0002-0523-0000-0026", "message": ""}])
    feeder = dict(DEMO, state="paused", problems=[{"code": "0002-0525-0001-0002", "message": ""}])
    warming = dict(idle, bed={"temp": 41.0, "target": 60.0})
    warming["heads"] = [
        dict(h,
             target=210.0 if h["index"] == 0 else 0.0,
             temp=148.0 if h["index"] == 0 else h["temp"]) for h in idle["heads"]
    ]
    shutdown = dict(
        DEMO,
        state="error",
        problems=[
            {"code": "msg:timer-too-close", "message": "MCU 'mcu' shutdown: Timer too close"}
        ],
    )
    return [
        ("home-printing", DEMO, None, None), ("home-idle", idle, None, None),
        ("pause-card", paused, None, None), ("error", problem, None, None),
        ("error-message", shutdown, None, None), ("files", idle, ("nav", "files"), None),
        ("print-file", idle, ("nav", "files"), ("file", "Gridfinity bins 4 colour.gcode")),
        ("controls", DEMO, ("nav", "controls"), None),
        ("help", problem, ("nav", "help"), ("close", None)),
        ("settings", idle, ("nav", "settings"), None),
        ("settings-screen", idle, ("nav", "settings"), ("settings_tab", "screen")),
        ("settings-printer", idle, ("nav", "settings"), ("settings_tab", "printer")),
        ("settings-wifi", idle, ("nav", "settings"), [("settings_tab", "wifi"), ("wifi_scan", None),
                                                      ("toast_gone", None)]),
        ("settings-wifi-net", idle, ("nav", "settings"), [("settings_tab", "wifi"),
                                                          ("wifi_scan", None), ("toast_gone", None),
                                                          ("wifi_pick", "Garage 5G")]),
        ("keyboard", idle, ("nav", "settings"), [("settings_tab", "wifi"), ("wifi_scan", None),
                                                 ("toast_gone", None),
                                                 ("wifi_connect", "Neighbours"), ("kb_key", "g"),
                                                 ("kb_key", "a")]),
        ("settings-calibrate", idle, ("nav", "settings"), [("settings_tab", "calibrate"),
                                                           ("stock_sim", None)]),
        ("settings-maintenance", idle, ("nav", "settings"), [("settings_tab", "maint"),
                                                             ("stock_sim", None)]),
        ("settings-prefs", idle, ("nav", "settings"), [("settings_tab", "prefs"),
                                                       ("stock_sim", None)]),
        ("settings-detection", idle, ("nav", "settings"), [("settings_tab", "detect"),
                                                           ("stock_sim", None)]),
        ("settings-log", idle, ("nav", "settings"), [("settings_tab", "log"), ("log_sim", None)]),
        ("phone", idle, ("phone", None), None),
        ("help-video", problem, ("phone", errors.help_links(errors.explain("0001-0523-0000-0037"))),
         None),
        ("help-search", feeder, ("phone",
                                 errors.help_links(errors.explain(feeder["problems"][0]["code"]))),
         ("phone_pick", 1)),
        ("help-play", problem, ("offer_sim", None),
         ("phone", errors.help_links(errors.explain("0001-0523-0000-0037")))),
        ("video", problem, ("tube_sim", "playing"), None),
        ("video-failed", problem, ("tube_sim", "failed"), None),
        ("new-file", idle, ("new_file_sim", None), None),
        ("sensor-test", idle, ("sensors_sim", None), None),
        ("swap-test", feeder, ("swap", feeder["problems"][0]["code"]), None),
        ("settings-sound", idle, ("nav", "settings"), ("settings_tab", "sound")),
        ("mix", idle, ("nav", "settings"), ("mix_sim", None)),
        ("waiting", {"connected": False}, None, None),
        ("waiting-firmware", {"connected": False, "why": "klipper",
                              "detail": "HTTP 503"}, None, None),
        ("waiting-key", {"connected": False, "why": "key", "detail": "HTTP 401"}, None, None),
        ("waiting-long", {
            "connected": False, "why": "unreachable",
            "detail": "ConnectionRefusedError: Connection refused"
        }, ("offline_sim", 400), None),
        ("waiting-reply",
         {"connected": False, "why": "reply",
          "detail": "JSONDecodeError: Expecting value"}, None, None),
        ("start-up", {"connected": False}, ("boot_sim", None), None),
        ("clock-face", DEMO, ("glance_sim", None), None),
        ("welcome", idle, ("welcome_sim", None), None),
        ("customise", idle, ("nav", "settings"), ("customise", None)),
        ("your-ai", idle, ("your_ai", None), None),
        ("sound-setup", idle, ("nav", "settings"), ("sound_setup", None)),
        ("up-next", dict(idle, state="complete"), ("queue_sim", None), None),
        ("queue", DEMO, ("queue_sim", None), ("queue_open", None)),
        ("note", DEMO, ("note_sim", None), ("nav", "controls")),
        ("controls-idle", idle, ("nav", "controls"), None),
        ("filament", idle, ("nav", "controls"), ("filament_open", 0)),
        ("temperatures", warming, ("nav", "controls"), ("temps_open", None)),
        ("home-warming", warming, None, None),
        ("calibrate", idle, ("nav", "controls"), ("calibrate_open", None)),
        ("calibrate-start", idle, ("nav", "controls"), ("calib_ask", "mesh")),
        ("calibrating", idle, ("nav", "controls"), ("job_sim", None)),
        ("control-heads", idle, ("nav", "controls"), ("tab", "heads")),
        ("control-move", idle, ("nav", "controls"), ("tab", "move")),
        ("control-more", idle, ("nav", "controls"), ("tab", "more")),
        ("adjust-bed", warming, ("nav", "controls"), ("adjust_open", "bed")),
        ("filament-load", idle, ("nav", "controls"), [("filament_open", None), ("fil_mode", "load"),
                                                      ("fil_pick", 0), ("fil_pick", 2)]),
        ("head-detail", idle, ("nav", "controls"), [("filament_open", None), ("head_open", 0)]),
        ("connections", idle, ("links_open", None), None),
        ("live", dict(DEMO), ("live_sim", 0.55), None),
        ("home-live", dict(DEMO), ("live_home_sim", 0.55), None),
        ("live-scrub", dict(DEMO), ("live_scrub_sim", 0.55), None),
    ]


SIM_OFFER = {
    "v": 1, "ready": True, "url": "http://192.168.1.20:8000/api/screen-video/stream",
    "key": "k" * 32
}


class SimStream:
    """A stream that never reads: the player page with a picture, captions and a place, for pictures and tests."""

    def __init__(self, failed=False):
        self.fps, self.done, self.stopped = 12, 400, False
        self.state = "failed" if failed else "playing"
        self.why = ((
            "YouTube asked this computer to sign in before it hands over the video. Scan the code "
            "to watch it on your phone.") if failed else "")
        self.head = (None if failed else {
            "w": 480, "h": 270, "fps": 12, "duration": 214.0, "captions": [[
                30.0, 40.0, "Undo the four screws on the side panel, then lift it off its clips."
            ]], "starts": [30.0]
        })

    def waiting(self):
        return False

    def take(self, _index):
        return None

    def stop(self):
        self.stopped = True


def sim_picture(w=480, h=270):
    """A calm made-up picture for the player page: a grey workshop wall, a darker bench, a blue panel."""
    rows = []
    for y in range(h):
        if y < 170:
            c = (70 + y // 6, 76 + y // 6, 84 + y // 6)
        else:
            c = (52, 44, 38)
        row = bytearray(bytes(c) * w)
        if 60 <= y < 200:
            row[150 * 3:330 * 3] = bytes((40, 92, 170)) * 180
        rows.append(bytes(row))
    return (w, h, b"".join(rows))


def _step(app, step):
    if step[0] == "offer_sim":
        app.video_offer = dict(SIM_OFFER)
    elif step[0] == "tube_sim":
        from . import tube
        app.video_offer = dict(SIM_OFFER)
        failed = step[1] == "failed"
        p = tube.Player(tube.offer_from(SIM_OFFER),
                        "GgDL4Bqjk_Y",
                        "U1 Video Guide: How to Remove the Side Panels",
                        clock=app.clock,
                        make=lambda *a, **k: SimStream(failed))
        if not failed:
            p.picture, p.began, p.shown, p.position = sim_picture(), app.clock() - 37.0, 444, 37.0
        app.tube, app.overlay = p, "tube"
    elif step[0] == "new_file_sim":
        app.new_file = ("Phone stand PETG.gcode", "Snapmaker Orca 2.2.1")
    elif step[0] == "mix_sim":
        app.act("mix")
        app.mix_picks().update({
            "layout": "halo", "colours": "daylight", "wall": "glass", "extras": "enhanced"
        })
    elif step[0] == "offline_sim":
        # the printer has been silent for step[1] seconds
        app.offline_since = app.clock() - step[1]
    elif step[0] == "toast_gone":
        # the simulator scans at once; on the printer the words fade after 3 s
        app.toast = None
    elif step[0] == "stock_sim":
        app.read_stock_settings()
        app.root_state = (True, True)
    elif step[0] == "log_sim":
        app.log_rows = [
            "2026-12-19 09:02:11 Deja Vu1's screen is on, so Deja Vu1 now looks after the printer's "
            "Wi-Fi and SSH.",
            "2026-12-19 09:02:12 Wi-Fi power saving was on and is now off, so the printer answers "
            "the computer without delay.",
            "2026-12-19 09:02:12 On Wi-Fi at 192.168.1.50.",
            "2026-12-19 11:40:03 Wi-Fi dropped (the service says DISCONNECTED).",
            "2026-12-19 11:40:41 Wi-Fi has been down for 38 s, so it was asked to reconnect.",
            "2026-12-19 11:40:52 Wi-Fi is back after 49 s.",
        ]
    elif step[0] == "welcome_sim":
        app.overlay = "welcome"
    elif step[0] == "queue_sim":
        app.settings.set("queue",
                         ["Phone stand PETG.gcode", "Cable clips.gcode", "Desk hook.gcode"])
        app.overlay = "up_next"
    elif step[0] == "note_sim":
        app.settings.set("note", {"text": "The plate needs a clean", "when": app.clock()})
    elif step[0] == "job_sim":
        app.job = {
            "key": "mesh", "started": app.clock() - 134, "done": None, "said": "", "heated": False,
            "head": 0
        }
        app.overlay = "job"
    elif step[0] == "live_sim":
        live_state(app, step[1])
        app.overlay = "live"
    elif step[0] == "live_scrub_sim":
        live_state(app, step[1])
        app.overlay = "live"
        # looking back at layer 90, a finger has just let go
        app.scrub, app.scrub_at = 90, app.anim_clock()
    elif step[0] == "live_home_sim":
        live_state(app, step[1])
    elif step[0] == "glance_sim":
        app.glance = True
    elif step[0] == "boot_sim":
        # The printer answers half a second in, its heads are read at 0.8 s and its firmware is ready at 1.6 s.
        idle = dict(DEMO, state="standby", progress=0.0, filename="", left=None)
        app.sim_timeline = [(0.0, {"connected": False}),
                            (0.5, dict(idle, heads=[], bed={"temp": None}, klippy="startup")),
                            (0.8, dict(idle, klippy="startup")), (1.6, dict(idle, klippy="ready"))]
        app.start_boot(0.0)
        frozen = app.anim_clock()
        for tenth in range(int(frozen * 10) + 1):
            sim_moment(app, tenth / 10.0)
            app.booting()
        sim_moment(app, frozen)
    elif step[0] == "sensors_sim":
        app.act("sensors")
        app.sensor_states = app.client.sensors()
    else:
        app.act(*step)


def _run(app, first, second):
    """A scene's steps: a first one, then a second, which may be a list of several."""
    for step in [first] + (second if isinstance(second, list) else [second]):
        if step:
            _step(app, step)


def render_all(out, which_looks=None):
    os.makedirs(out, exist_ok=True)
    paths = []
    for look in which_looks or looks.ORDER:
        for name, state, first, second in scenes():
            app = make(state, look)
            _run(app, first, second)
            cv = canvas.Canvas(480, 320)
            app.render(cv)
            path = os.path.join(out, "%s-%s.png" % (look, name))
            cv.to_png(path)
            paths.append(path)
    return paths


def sim_moment(app, t):
    """Set the simulator's clock to `t` seconds, and the printer's state to what a timeline says it was then."""
    app.anim_clock = (lambda t=t: t)
    for at, state in getattr(app, "sim_timeline", ()):
        if at <= t:
            app.state = dict(state)


def frames(look, scene, count=16, seconds=4.0):
    """The same scene at `count` moments across `seconds`, for an animated picture of the motion."""
    name, state, first, second = next(sc for sc in scenes() if sc[0] == scene)
    app = make(state, look)
    _run(app, first, second)
    out = []
    for i in range(count):
        t = seconds * i / count
        sim_moment(app, t)
        cv = canvas.Canvas(480, 320)
        app.render(cv)
        out.append(cv)
    return out


def apng(canvases, path, delay_ms=250):
    """Write frames as an animated PNG (plays in any browser). Standard library only."""
    import struct
    import zlib

    def chunk(tag, data):
        body = tag + data
        return (
            struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    def idat(cv):
        png = cv.png_bytes()
        i, data = 8, b""
        while i < len(png):
            n = struct.unpack(">I", png[i:i + 4])[0]
            if png[i + 4:i + 8] == b"IDAT":
                data += png[i + 8:i + 8 + n]
            i += 12 + n
        return data
    w, h = canvases[0].w, canvases[0].h
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    out += chunk(b"acTL", struct.pack(">II", len(canvases), 0))
    seq = 0
    for i, cv in enumerate(canvases):
        out += chunk(b"fcTL", struct.pack(">IIIIIHHBB", seq, w, h, 0, 0, delay_ms, 1000, 0, 0))
        seq += 1
        data = idat(cv)
        if i == 0:
            out += chunk(b"IDAT", data)
        else:
            out += chunk(b"fdAT", struct.pack(">I", seq) + data)
            seq += 1
    out += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(out)
    return path


PREVIEW_SCENES = ("home-printing", "home-idle", "pause-card", "error", "files", "controls",
                  "settings")


def preview_png(look, scene="home-printing"):
    """One frame of the real screen drawn with a look that is not saved anywhere yet (Deja Vu1's look maker)."""
    checked = looks.clean(look)
    pick = scene if scene in PREVIEW_SCENES else "home-printing"
    _name, state, first, second = next(s for s in scenes() if s[0] == pick)
    app = make(state, "glass")
    app.looks["custom-preview"] = checked
    app.settings.set("look", "custom-preview")
    for step in (first, second):
        if step:
            app.act(*step)
    if pick == "settings":
        # opening Settings re-reads the looks folder, which this look is not in
        app.looks["custom-preview"] = checked
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv.png_bytes()

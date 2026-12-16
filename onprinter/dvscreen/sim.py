"""
Draws the printer screen without a printer: every page and overlay in every look, into PNG files. Used by the tests
and for the pictures in the docs. The printer below is made up and is labelled as such on nothing it could reach:
it never talks to a real printer.
"""

import os

from . import canvas, looks, settings, ui

DEMO = {
    "connected": True, "state": "printing", "klippy": "ready", "state_message": "",
    "filename": "Gridfinity bins 4 colour.gcode", "progress": 0.42, "duration": 5400.0, "left": 7400.0,
    "message": "", "layer": 118, "layers": 280, "file_position": 1000, "file_size": 9000000, "speed": 1.0,
    "bed": {"temp": 60.2, "target": 60.0}, "light": True, "homed": "xyz",
    "heads": [
        {"index": 0, "name": "T0", "label": "Head 1", "temp": 219.6, "target": 220.0, "active": True, "loaded": True,
         "material": "PLA", "color": "#1F6FEB"},
        {"index": 1, "name": "T1", "label": "Head 2", "temp": 150.1, "target": 150.0, "active": False, "loaded": True,
         "material": "PLA", "color": "#F2F2F2"},
        {"index": 2, "name": "T2", "label": "Head 3", "temp": 31.0, "target": 0.0, "active": False, "loaded": True,
         "material": "PETG", "color": "#E5382C"},
        {"index": 3, "name": "T3", "label": "Head 4", "temp": 30.5, "target": 0.0, "active": False, "loaded": False,
         "material": "", "color": None},
    ],
    "problems": [],
}
FILES = [{"path": "Gridfinity bins 4 colour.gcode", "modified": 1797300000, "size": 9100000},
         {"path": "Phone stand PETG.gcode", "modified": 1797200000, "size": 4100000},
         {"path": "Calibration cube.gcode", "modified": 1797100000, "size": 600000},
         {"path": "Desk organiser.gcode", "modified": 1797000000, "size": 15800000},
         {"path": "Cable clips x20.gcode", "modified": 1796900000, "size": 2300000}]
META = {"estimated_time": 9240, "filament_weight_total": 86.4, "layer_height": 0.2,
        "filament_colors": ["#1F6FEB", "#F2F2F2", "#2255FF", "#FFD400"], "filament_type": "PLA;PLA;PLA;PLA"}


class FakeClient:
    def __init__(self):
        self.sent = []

    def files(self):
        return list(FILES)

    def metadata(self, name):
        return dict(META)

    def command(self, what, **params):
        self.sent.append((what, params))
        return True, ""

    def gcode(self, script):
        return self.command("gcode", script=script)


def make(state=None, look="glass"):
    st = settings.Settings(None)
    st.set("look", look)
    app = ui.App(FakeClient(), st, phone_url="http://192.168.1.50:8000/", clock=lambda: 1797350000.0,
                 run_async=False, version="0.21.0 (simulator)")
    app.update(dict(state or DEMO))
    return app


def scenes():
    idle = dict(DEMO, state="standby", progress=0.0, left=None, layer=None)
    idle["heads"] = [dict(h, target=0.0, active=(h["index"] == 0)) for h in DEMO["heads"]]
    paused = dict(DEMO, state="paused", message="Change to the yellow spool on head 4")
    problem = dict(DEMO, state="paused", problems=[{"code": "0002-0523-0000-0026", "message": ""}])
    shutdown = dict(DEMO, state="error", problems=[{"code": "msg:timer-too-close",
                                                    "message": "MCU 'mcu' shutdown: Timer too close"}])
    return [
        ("home-printing", DEMO, None, None),
        ("home-idle", idle, None, None),
        ("pause-card", paused, None, None),
        ("error", problem, None, None),
        ("error-message", shutdown, None, None),
        ("files", idle, ("nav", "files"), None),
        ("print-file", idle, ("nav", "files"), ("file", "Gridfinity bins 4 colour.gcode")),
        ("controls", DEMO, ("nav", "controls"), None),
        ("help", problem, ("nav", "help"), ("close", None)),
        ("settings", idle, ("nav", "settings"), None),
        ("phone", idle, ("phone", None), None),
    ]


def render_all(out, which_looks=None):
    os.makedirs(out, exist_ok=True)
    paths = []
    for look in which_looks or looks.ORDER:
        for name, state, first, second in scenes():
            app = make(state, look)
            for step in (first, second):
                if step:
                    app.act(*step)
            cv = canvas.Canvas(480, 320)
            app.render(cv)
            path = os.path.join(out, "%s-%s.png" % (look, name))
            cv.to_png(path)
            paths.append(path)
    return paths


PREVIEW_SCENES = ("home-printing", "home-idle", "pause-card", "error", "files", "controls", "settings")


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
        app.looks["custom-preview"] = checked    # opening Settings re-reads the looks folder, which this look is not in
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv.png_bytes()

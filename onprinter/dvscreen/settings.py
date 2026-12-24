"""The screen's own settings: one small JSON file in the printer's persistent config folder."""

import json
import os
import threading

DEFAULTS = {
    "look": "enhanced", "sleep_minutes": 5, "brightness": 0.8, "moonraker": "http://127.0.0.1:7125",
    "phone_port": 8000, "fb": "/dev/fb0", "touch": "/dev/input/event0", "swap_xy": False,
    "invert_x": False, "invert_y": False, "gcode_dir": "/home/lava/printer_data/gcodes",
    "history": [], "looks_shown": None, "night_look": None, "night_from": 22, "night_to": 7,
    "swap": None, "fixes": {}, "moonraker_key": "", "animations": "on", "sound": "on",
    "volume": 0.6, "quiet_at_night": True, "tap_sound": False, "glance": True, "tweaks": {},
    "muted_events": [], "flash_light": False, "queue": [], "note": None, "welcomed": False,
    "phrases": True, "live_minutes": 2, "live_view": "corner", "live_style": "case",
    "live_spin": False,
}


class Settings:
    def __init__(self, path=None):
        self.path = path
        self.lock = threading.Lock()
        self.data = dict(DEFAULTS)
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    got = json.load(fh)
                if isinstance(got, dict):
                    self.data.update({k: v for k, v in got.items() if k in DEFAULTS})
            except (OSError, ValueError):
                pass

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        with self.lock:
            self.data[key] = value
            if not self.path:
                return
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(self.data, fh, indent=1)
                os.replace(tmp, self.path)
            except OSError:
                pass

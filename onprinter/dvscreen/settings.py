"""The screen's own settings: one small JSON file in the printer's persistent config folder."""

import json
import os
import threading

DEFAULTS = {
    "look": "glass", "sleep_minutes": 5, "brightness": 0.8, "moonraker": "http://127.0.0.1:7125",
    "phone_port": 8000, "fb": "/dev/fb0", "touch": "/dev/input/event0", "swap_xy": False, "invert_x": False,
    "invert_y": False, "gcode_dir": "/home/lava/printer_data/gcodes", "history": [],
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

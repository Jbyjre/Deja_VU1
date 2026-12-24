#!/usr/bin/env python3
"""Records the printer's screen for the online demo, so a visitor can press it.

    python3 tools/online-demo/record_screen.py [look ...]        (every look when none is named; about a minute)

It runs the same drawing code the U1 runs (onprinter/dvscreen) on a made-up printer, presses every button it finds, and keeps the page
each press leads to: pictures of the pages (frontend/demo/screen/<look>-<n>.webp, 24 to a picture) and one list of which button goes where
(<look>.json). Nothing here talks to a printer. Pillow writes the pictures.
"""

import concurrent.futures
import copy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from PIL import Image  # noqa: E402

from dvscreen import canvas, looks, sim  # noqa: E402

OUT = os.path.join(ROOT, "frontend", "demo", "screen")
# a picture holds 24 pages, so a phone never has to unpack them all at once
W, H, ACROSS, SHEET = 480, 320, 4, 24
# the look the demo opens on gets every page; the others get the places the tabs lead to
MAIN = "enhanced"
DEEP, SHALLOW = 288, 60
# Presses that end in a room of their own (typing, another screen, a video, sound): the demo says they need the printer.
SKIP = {
    "kb_key", "snapmaker_yes", "wifi_join", "wifi_connect", "tube", "play_video", "reboot",
    "shutdown", "sound_test", "factory", "mix", "customise", "wifi_forget"
}

# Presses that change one value on a page. Two of them in a row would need a page for every combination, so each starts from the page as it was.
ONE_AT_A_TIME = {
    "temp_set", "temp_preset", "cool", "pref_set", "detect_set", "detect_sen", "tangle_set",
    "sound_set", "volume", "night_sound", "animations", "sleep", "bright", "night_look",
    "night_hours", "phrases", "live_after", "glance", "note_set", "speed", "jog", "extrude", "step",
    "tone_next", "queue_add"
}
STEPS = 3                              # how many times plus or minus can be pressed on one dial


# What a screen reader says for a button; the rest is the press's own name.
NAMES = {
    "nav": "Go to {}", "file": "Open {}", "close": "Close", "back": "Back", "tab": "{} tab",
    "settings_tab": "Settings: {}", "look": "Use the {} look", "pause": "Pause", "resume": "Resume",
    "cancel_ask": "Stop the print", "cancel_yes": "Yes, stop it", "print": "Print {}",
    "phone": "Open it on a phone", "light": "Light", "filament_open": "Filament of a head",
    "error": "See the problem"
}


def name_of(action, arg):
    words = NAMES.get(action, action.replace("_", " "))
    return words.format(arg) if "{}" in words else words


class Printer(sim.FakeClient):
    """The made-up printer, which does what it is told: a pause pauses, a heater reaches its target."""

    def __init__(self, state):
        super().__init__()
        self.state = state

    def command(self, what, wait=None, **params):
        s = self.state
        if what == "gcode":
            self.run(params.get("script", ""))
        elif what == "pause":
            s.update(state="paused", message="Paused from the screen")
        elif what == "resume":
            s.update(state="printing", message="")
        elif what == "cancel":
            s.clear()
            s.update(copy.deepcopy(IDLE))
        elif what == "start":
            s.clear()
            s.update(copy.deepcopy(sim.DEMO),
                     filename=params.get("filename", ""),
                     progress=0.01,
                     layer=2,
                     duration=130.0,
                     left=9100.0)
        return True, ""

    def run(self, script):
        s = self.state
        for line in script.splitlines():
            line = line.strip()
            heat = re.match(r"SET_HEATER_TEMPERATURE HEATER=(\w+) TARGET=([\d.]+)", line)
            if heat:
                name, target = heat.group(1), float(heat.group(2))
                if name == "heater_bed":
                    s["bed"] = {"temp": target or 28.0, "target": target}
                else:
                    n = int(name.replace("extruder", "") or 0)
                    s["heads"][n].update(target=target, temp=target or 31.0)
            elif line == "TURN_OFF_HEATERS":
                s["bed"] = dict(s["bed"], target=0.0)
                for h in s["heads"]:
                    h["target"] = 0.0
            elif line.startswith("SET_LED"):
                s["light"] = "WHITE=0" not in line
            elif line.startswith("M220 S"):
                s["speed"] = float(line[6:]) / 100
            elif line.startswith("M106 S"):
                s["fan"] = float(line[6:].split()[0]) / 255


IDLE = next(scene[1] for scene in sim.scenes() if scene[0] == "home-idle")
WRONG = next(scene[1] for scene in sim.scenes() if scene[0] == "error")
STARTS = {"printing": sim.DEMO, "ready": IDLE, "trouble": WRONG}


def settle(state):
    """Going to another page puts temperatures, speed and fan back, so one page is not recorded once for every value a visitor might set."""
    base = IDLE if state.get("state") == "standby" else sim.DEMO
    for key in ("bed", "heads", "speed", "fan"):
        state[key] = copy.deepcopy(base[key])


def at(look, start, path):
    """The screen after those presses, with the words it pops up still showing."""
    state = copy.deepcopy(STARTS[start])
    app = sim.make(state, look)
    app.client = Printer(state)
    for action, arg in path:
        app.toast = None
        where = (app.page, app.overlay)
        sim._step(app, (action, arg))
        if (app.page, app.overlay) != where:
            settle(state)
        app.update(copy.deepcopy(state))
    return app


def picture(cv):
    path = os.path.join("/tmp", "dvscreen-%d.png" % os.getpid())
    cv.to_png(path)
    with Image.open(path) as im:
        return im.convert("RGB")


def crawl(look):
    limit = DEEP if look == MAIN else SHALLOW
    # values wait until every place has its page
    pages, index, queue, later, roads = [], {}, [], [], {}

    def add(app, start, path, only_known=False):
        """The page's number, and the words the screen pops up over it for a moment (the demo shows those itself)."""
        said = [str(app.toast[0]), bool(app.toast[2])] if app.toast else []
        app.toast = None
        cv = canvas.Canvas(W, H)
        app.render(cv)
        im = picture(cv)
        key = (im.tobytes(), app.state.get("state"))
        if only_known and key not in index:
            return None
        if key not in index:
            index[key] = len(pages)
            pages.append({"im": im, "hits": list(app.hits), "go": [None] * len(app.hits)})
            queue.append((index[key], start, path, False))
        return [index[key]] + said

    starts = {name: add(at(look, name, []), name, [])[0] for name in STARTS}
    while queue or later:
        n, start, path, values = (queue or later).pop(0)
        if not values:
            later.append((n, start, path, True))
        page = pages[n]
        for i, (_x, _y, _w, _h, action, arg) in enumerate(page["hits"]):
            if action in SKIP or (action in ONE_AT_A_TIME | {"adj"}) != values:
                continue
            if action == "look":
                page["go"][i] = {"look": arg}
                continue
            # The tabs lead to the same place from anywhere as long as the printer is doing the same.
            road = ((json.dumps(at_state(look, start, path), sort_keys=True), action,
                     json.dumps(arg)) if action == "nav" else None)
            if road in roads:
                page["go"][i] = roads[road]
                continue
            begin = path
            if action in ONE_AT_A_TIME:
                while begin and begin[-1][0] in ONE_AT_A_TIME:
                    begin = begin[:-1]
            elif action == "adj" and sum(1 for step in path if step[0] == "adj") >= STEPS:
                page["go"][i] = [n]
                continue
            path_to = begin + [(action, arg)]
            full = len(pages) >= limit or len(path_to) - 1 >= (6 if look == MAIN else 4)
            if full and action not in ("close", "back", "nav", "tab", "settings_tab"):
                continue
            try:
                to = add(at(look, start, path_to), start, path_to, full)
            # a page that needs something the made-up printer lacks stays unlinked
            except Exception as err:
                print("  left out:", look, action, arg, type(err).__name__, err)
                continue
            page["go"][i] = to
            if road and to:
                roads[road] = to
    # Pages that repeat one press in many ways are linked where they were seen; nothing is linked by guess.
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if re.match(re.escape(look) + r"-\d+\.webp$", old):
            os.remove(os.path.join(OUT, old))
    for part in range(0, len(pages), SHEET):
        some = pages[part:part + SHEET]
        sheet = Image.new("RGB", (W * ACROSS, H * -(-len(some) // ACROSS)))
        for n, page in enumerate(some):
            sheet.paste(page["im"], (n % ACROSS * W, n // ACROSS * H))
        sheet.save(os.path.join(OUT, f"{look}-{part // SHEET}.webp"), quality=74, method=5)
    out = {
        "look": look, "label": looks.BUILTIN[look].get("label", look), "across": ACROSS,
        "sheet": SHEET, "starts": starts, "pages": [{
            "hits": [[int(v)
                      for v in hit[:4]] + [name_of(hit[4], hit[5]), go]
                     for hit, go in zip(p["hits"], p["go"])]
        }
                                                    for p in pages]
    }
    with open(os.path.join(OUT, look + ".json"), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    if os.environ.get("SHOW"):
        left = {}
        for p in pages:
            for hit, go in zip(p["hits"], p["go"]):
                if go is None:
                    left[hit[4]] = left.get(hit[4], 0) + 1
        print(look, sorted(left.items(), key=lambda kv: -kv[1])[:60])
    linked = sum(1 for p in pages for g in p["go"] if g is not None)
    return look, len(pages), linked, sum(len(p["hits"]) for p in pages)


_STATES = {}


def at_state(look, start, path):
    key = (look, start, json.dumps(path))
    if key not in _STATES:
        _STATES[key] = at(look, start, path).client.state
    return _STATES[key]


def main():
    wanted = sys.argv[1:] or list(looks.ORDER)
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        for look, pages, linked, hits in pool.map(crawl, wanted):
            size = sum(
                os.path.getsize(os.path.join(OUT, f))
                for f in os.listdir(OUT)
                if re.match(re.escape(look) + r"[-.]", f)) // 1024
            print(f"{look}: {pages} pages, {linked} of {hits} buttons lead somewhere, {size} KB")


if __name__ == "__main__":
    main()

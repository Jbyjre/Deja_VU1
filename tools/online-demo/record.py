"""
Record the simulated farm for the online demo.

The public Cloudflare link publishes frontend/ with no Python server behind
it. There the dashboard plays this recording instead (frontend/app.js,
"the online demo"): every reading the dashboard asks for, for each of the
three built-in simulated printers, and a stretch of the live feed that
loops. Nothing in it comes from a real printer.

    python3 tools/online-demo/record.py            # about 4 minutes
    python3 tools/online-demo/record.py --trouble  # only what the visitor can make happen, into the recording there is (1 minute)

It starts the real server in a temporary data folder (your own settings and
files are never read), turns on the sample files, asks every GET route the
way the dashboard does, then reads the live feed once a second. Nothing goes
wrong in that stretch: a visitor meets three printers having a good day. After
it, each kind of trouble is made on each printer and what the server answers is
kept apart ("trouble"), so the demo's "You run the printers" panel can cause it when the
visitor asks. It also runs the 3MF converter on each sample
project and keeps the real reports and converted files, so the demo's
"Convert for Snapmaker U1" works. Output: frontend/demo/ (recording.json,
plus the sample files and their thumbnails, which the dashboard loads
directly).

Re-run it when the screens or the routes change; the tests check that every
GET route the server has is in the recording.
"""

import datetime
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "frontend", "demo")
SECONDS = 150          # length of the loop
# What the visitor can make happen (frontend/demo-controls.js), as the sandbox's own events, and the answers that change with it.
TROUBLE = ("jam", "runout", "network_drop")
# The real spools a visitor can load: bench ids from frontend/benchmark/data.js, with the colour the sensor read from each.
SPOOLS = ("R4", "R5", "R7", "R8", "M5", "M7", "M8", "R1", "M4", "M2", "L1")
TROUBLE_ANSWERS = ("/api/printer/problems", "/api/colorcheck", "/api/health")
# seconds; the server keeps the farm's cards a little while, so ask after they are fresh
CARD_AGE = 2.5
LARGE = 150_000        # answers bigger than this (bytes of JSON) get their own file

# Routes the recording doesn't hold as fixed answers: the live feed is
# recorded as a timeline, files and thumbnails as files, and the rest are
# streams, downloads or images the demo can't use.
TIMELINE = {"/api/live/snapshot", "/api/live/events", "/api/fleet"}
NOT_RECORDED = {
    "/api/files/raw", "/api/files/thumb", "/api/projects/thumb", "/api/printer/files/thumb",
    "/api/printer/files/download", "/api/files/lines", "/api/camera/stream", "/api/camera/live",
    "/api/backup", "/api/timelapse/frame", "/api/live", "/api/share", "/api/camera/snapshot",
    "/api/app/info", "/api/remote", "/api/timelapse/video", "/api/timelapse/printer-video",
    "/api/assistant/watch/picture",
    # A recording needs its id (recorded below); its pictures travel inside a drawn one, and the shared page is a download.
    # Names this computer's folders; the demo shows the card switched off (ai-apps.js).
    "/api/ai-bridge", "/api/ai-bridge/tools",
    # The bench test needs a real sensor on this computer; its page says so on a static host (bench.js).
    "/api/benchtest", "/api/benchtest/results", "/api/blackbox/record", "/api/blackbox/frame",
    "/api/blackbox/share",
    # Progress of a copy of a real printer's video; demo printers record no videos, so there is never one to report.
    "/api/timelapse/jobs",
    # Snapmaker's guides are their text, read from their wiki when asked; the demo points to the wiki instead (app.js tourGet).
    "/api/errors/guide",
    # Tester mode is off in the demo: its card shows labelled sample figures and a sample report page instead.
    "/api/tester/status", "/api/tester/report.html", "/api/tester/report.zip", "/api/tester/study",
    # A plugin's pane: the demo holds only the built-in Print cost plugin, which has no pane.
    "/api/plugins/pane",
    # This computer's network addresses, for setting up a Wi-Fi colour checker: never published.
    "/api/colorcheck/connection",
    # Who can reach this computer, its network addresses and what other devices did: never published. The card says the demo has no computer behind it.
    "/api/security",
    # A plugin pane's own page: the demo holds only the built-in Print cost plugin, which has no pane.
    "/api/plugins/pane-frame",
    # The picture Deja Vu1's screen on a printer copied: the demo keeps one, frontend/demo/screen-now.png.
    "/api/screen-remote/picture",
    # Bench readings of a real sensor's spools: the demo has no sensor.
    "/api/colorcheck/bench",
    # Your changes live in a folder on the computer that runs Deja Vu1; the card says the demo has none.
    "/api/your-changes",
    # A day plan is clock times from the moment it is asked, in the visitor's time zone: a recording would be stale.
    "/api/day-plan",
    # The first layer check's pictures are written to demo/ as two files (record_layer_check).
    "/api/layercheck/picture"
}
# Routes that need a file name, and the parameter it goes in.
PER_FILE = {
    "/api/files/analysis": "name", "/api/files/plates": "name", "/api/print/confirm": "file",
    "/api/colours/plan": "name", "/api/colours/split": "name", "/api/print/preview": "file",
    "/api/print/colours": "file", "/api/prints/recall": "file", "/api/prints/repeat": "file",
    "/api/files/finish": "name"
}
# models and G-code alike
EVERY_FILE = ("/api/files/plates", "/api/colours/plan", "/api/colours/split", "/api/prints/recall",
              "/api/prints/repeat")
# Routes that need a print from the record: one answer for each ended G-code print in the demo history.
PER_PRINT = ("/api/prints/replay", "/api/prints/replay/layers")
# Parameters that don't change the answer, so they aren't part of the key.
IGNORED = {"demo", "since", "v", "t", "_", "device"}
# Routes the dashboard asks with set parameters, and each set it uses.
VARIANTS = {
    "/api/fleet/history": [{"days": 7, "bucket": "day"}, {"days": 30, "bucket": "day"},
                           {"days": 90, "bucket": "week"}],
    # Files > On the printer asks for the whole list; the Printer page asks without a limit.
    "/api/printer/files": [{}, {"limit": 500}],
    # The Bed mesh card asks for its advice for the layer height chosen on it.
    "/api/printer/mesh/history": [{"layer": layer}
                                  for layer in ("0.08", "0.12", "0.16", "0.2", "0.24", "0.28")]
}


# The error code lookups the public demo can answer: a few searches and each code they list. The guides themselves are not
# recorded (they are Snapmaker's text, read from their wiki when the app is asked); the demo points to the wiki instead.
DEMO_ERROR_SEARCHES = ("filament runout", "tangled", "heated bed")


def error_variants():
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    import error_codes                              # noqa: E402
    codes = []
    for words in DEMO_ERROR_SEARCHES:
        for row in error_codes.search(words)["results"]:
            if row["code"] not in codes:
                codes.append(row["code"])
    return {"/api/errors/search": [{"q": words} for words in DEMO_ERROR_SEARCHES],
            "/api/errors/code": [{"code": code} for code in codes]}


def key_for(path, params):
    """The lookup key, the same as frontend/app.js tourKey()."""
    kept = sorted((k, v) for k, v in params.items() if k not in IGNORED)
    return path + ("?" + "&".join(f"{k}={v}" for k, v in kept) if kept else "")


def get_routes():
    """Every GET route the server answers, read from backend/app.py."""
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    import app                                     # noqa: E402  (data dir is already temporary)
    source = ""
    # the GET routes live in app_get.py since 19 November 2026
    for name in ("app.py", "app_get.py"):
        with open(os.path.join(ROOT, "backend", name), encoding="utf-8") as f:
            source += f.read() + "\n"
    start = source.index("def _handle_api_get")
    end = source.find("\n    def ", start + 10)
    body = source[start:end if end > 0 else len(source)]
    named = {line.split('"')[1] for line in body.splitlines() if 'if route == "/api/' in line}
    return sorted(set(app._DATA_ROUTES) | set(app._APP_ROUTES) | named)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, data_dir):
        self.port = free_port()
        # The list of projects reads the slicers on this computer: point it at a folder that does not exist, so no
        # real project name of the person recording ever reaches the public demo.
        env = dict(os.environ, PORT=str(self.port), DEJAVU_DATA_DIR=data_dir,
                   DEJAVU_ORCA_DIR=os.path.join(data_dir, "no-slicers-here"))
        self.proc = subprocess.Popen([sys.executable,
                                      os.path.join(ROOT, "backend", "app.py")],
                                     env=env,
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                self.get("/api/modules")
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("The server didn't start")

    def _open(self, path, data=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        req = urllib.request.Request(url,
                                     data=data,
                                     headers={"Content-Type": "application/json"} if data else {})
        try:
            # Adding the twelve sample files builds and summarises each one: well over 20 s on a slow machine.
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read()

    def get(self, path, **params):
        query = urllib.parse.urlencode(params)
        status, kind, raw = self._open(path + ("?" + query if query else ""))
        return status, (json.loads(raw) if "json" in kind else raw)

    def post(self, path, body):
        status, _, raw = self._open(path, json.dumps(body).encode())
        return status, json.loads(raw)

    def stop(self):
        self.proc.terminate()
        self.proc.wait(10)


def record_layer_check(srv, printers, posts, pictures):
    """The first layer check on each printing practice printer: a good print and one with two spools swapped, with the drawn picture of each.
    The good one goes last, so the demo opens on a print that is fine; "Try a swapped spool" still shows the catch."""
    for pid in printers:
        _, now = srv.get("/api/printer", demo=1, printer=pid)
        if (now or {}).get("state") != "printing":
            continue
        where = f"?demo=1&printer={pid}"
        # the last one is what the recorded status shows
        for kind, body in (("swap", {"fault": "swap"}), ("ok", {})):
            status, answer = srv.post("/api/layercheck/run" + where, body)
            if status != 200:
                raise RuntimeError(f"The layer check did not run on {pid}: {answer}")
            if kind == "swap":
                posts["/api/layercheck/run?fault=swap&printer="
                      + pid] = {"status": status, "body": answer}
            else:
                posts["/api/layercheck/run?printer=" + pid] = {"status": status, "body": answer}
            status, _, raw = srv._open(f"/api/layercheck/picture{where}&kind=last")
            if status == 200 and raw.startswith(b"\x89PNG"):
                pictures[kind if pid == printers[0] else f"{kind}-{pid}"] = raw


# The sample conversation the demo's AI screen opens with. The words are written here; everything they ask for is done by the real assistant on
# the real server, so the part, its measurements, its 3D view and its two versions are what the app makes for anyone.
def _hook(arm):
    """A headphone hook: a plate with two screw holes, an arm and a lip at its end."""
    hole = {"shape": "cylinder", "diameter": 4.5, "height": 8, "rotate": [-90, 0, 0], "op": "cut"}
    return [{"shape": "box", "width": 30, "depth": 6, "height": 80},
            {"shape": "box", "width": 30, "depth": arm, "height": 8, "at": [0, 5, 8]},
            {"shape": "box", "width": 30, "depth": 6, "height": 18, "at": [0, arm - 1, 8]},
            {**hole, "at": [15, -1, 68]}, {**hole, "at": [15, -1, 30]}]


def _action(tool, **args):
    return "```action\n" + json.dumps({"tool": tool, "args": args}) + "\n```"


SAMPLE_TURNS = [
    ("I need a wall hook for my headphones, with two screw holes.", [
        "Building it now.\n"
        + _action("build_model", detail="draft", parts=_hook(46), name="Headphone hook"),
        "Here is your headphone hook: a 30 by 80 mm back plate with two 4.5 mm screw holes, an arm, "
        "and a lip so the band can't slide off. The 3D view and its measurements are on this "
        "screen. Tell me what to change."
    ]),
    ("Make the arm longer, I want room for two headsets.", [
        _action("build_model",
                detail="draft",
                parts=_hook(72),
                name="Headphone hook",
                part="Headphone hook"),
        "Done. The arm is 26 mm longer, so two headsets hang side by side. The first one is kept as "
        "version 1. Press Open in Slicer when it looks right."
    ]),
]


def record_ai_sample(srv):
    """Have the sample conversation with a stand-in AI on this computer, so the demo's AI screen shows the assistant designing a part."""
    replies = []

    class StandInAI(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            text = replies.pop(0) if replies else "That is everything in this sample."
            body = json.dumps({"model": "sample",
                               "choices": [{"message": {"content": text}}]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    stand_in = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StandInAI)
    threading.Thread(target=stand_in.serve_forever, daemon=True).start()
    try:
        address = f"http://127.0.0.1:{stand_in.server_address[1]}/v1"
        srv.post("/api/assistant/key", {"provider": "ollama", "base_url": address})
        srv.post("/api/assistant/select", {"provider": "ollama", "model": "sample"})
        # the connection test asks once; without a passed test the chat answers "Connect an AI
        # first"
        replies.append("OK")
        status, said = srv.post("/api/assistant/test", {"provider": "ollama", "model": "sample"})
        if status != 200 or not said.get("ok", True):
            raise RuntimeError(f"The stand-in AI did not pass the connection test: {said}")
        replies.clear()
        for text, answers in SAMPLE_TURNS:
            replies.extend(answers)
            status, said = srv.post("/api/assistant/chat?demo=1",
                                    {"thread": "online-demo", "text": text})
            if status != 200:
                raise RuntimeError(f"The sample chat was refused: {said}")
            for _ in range(200):
                _, now = srv.get("/api/assistant/thread", id="online-demo")
                if not now.get("busy"):
                    break
                time.sleep(0.1)
            if replies or now.get("busy") or now.get("pending"):
                raise RuntimeError(f"The sample chat did not finish: {json.dumps(now)[-800:]}")
        _, made = srv.get("/api/parts")
        versions = [v for part in made.get("parts", []) for v in part.get("versions", [])]
        if len(versions) != len(SAMPLE_TURNS):
            raise RuntimeError(f"The sample chat did not make its part: {json.dumps(made)[:800]}")
    finally:
        # the demo shows no connected AI of anyone's
        srv.post("/api/assistant/forget", {"provider": "ollama"})
        stand_in.shutdown()
        stand_in.server_close()


def bench_spools():
    """Real spools from the bench test, and what the app says when each one stands where the file asks for one of the demo's colours."""
    import bench_colour  # noqa: E402  (backend/ is on the path since error_variants)
    import color_check                              # noqa: E402
    import mock_moonraker                           # noqa: E402
    with open(os.path.join(ROOT, "frontend", "benchmark", "data.js"), encoding="utf-8") as f:
        text = f.read()
    bench = {s["id"]: s for s in json.loads(text[text.index("{"):text.rindex("}") + 1])["spools"]}
    out = []
    for ident in SPOOLS:
        spool = bench[ident]
        read = spool["reads"][-1]["after"]
        out.append({
            "id": ident, "name": spool["name"].split(" (")[0].replace("Hyper PLA ",
                                                                      "").replace("Prusa ", ""),
            "brand": spool["brand"], "material": spool["material"], "hex": spool["hex"],
            "read": read, "against": {
                c["hex"]: [
                    round(bench_colour.strand_difference(read, c["hex"]), 1),
                    color_check.compare_reading(c["hex"], read)["verdict"]
                ] for c in mock_moonraker.FILAMENT_COLORS
            }
        })
    return out


def look_after(srv, printers):
    """Whatever the practice printers' history makes overdue is done first, so the demo opens on machines that are looked after. Tasks that
    are only "due soon" stay, which shows the count without a warning."""
    for pid in printers:
        for task in srv.get("/api/maintenance", demo=1, printer=pid)[1].get("tasks", []):
            if task.get("status") == "overdue":
                srv.post(f"/api/maintenance/done?demo=1&printer={pid}", {"task_id": task["id"]})


def record_trouble(srv, printers, seen, keep):
    """Each kind of trouble on each practice printer, one at a time: the state, the fleet card, the events and the few answers that change.
    The words a visitor reads when they tangle a spool are the server's own."""
    out = {}
    for event in TROUBLE:
        out[event] = {}
        for pid in printers:
            srv.post("/api/demo/reset?demo=1", {})
            time.sleep(CARD_AGE)
            if (event != "network_drop"
                    and srv.get("/api/printer", demo=1, printer=pid)[1].get("state") != "printing"):
                # a printer with nothing on the plate has nothing to tangle
                continue
            status, fired = srv.post("/api/sandbox/fire?demo=1", {"event": event, "printer": pid})
            if status != 200 or not all(o.get("ok") for o in fired.get("outcomes", [])):
                raise RuntimeError(f"{event} didn't fire on {pid}: {fired}")
            # long enough for the change to become an event and reach the farm's cards
            time.sleep(CARD_AGE)
            made = [e for e in srv.get("/api/live/events", demo=1, since=seen)[1].get("events", [])]
            seen = max([seen] + [e["id"] for e in made])
            answers = {}
            for path in TROUBLE_ANSWERS:
                key = key_for(path, {"demo": 1, "printer": pid})
                keep(f"trouble/{event}/{key}", *srv.get(path, demo=1, printer=pid))
                answers[key] = f"trouble/{event}/{key}"
            out[event][pid] = {
                "state": srv.get("/api/live/snapshot", demo=1, printer=pid)[1]["state"],
                "card": next(
                    p for p in srv.get("/api/fleet", demo=1)[1]["printers"] if p["id"] == pid
                ),
                "events": [
                    e
                    for e in made
                    if e.get("printer") == pid and e.get("type") not in ("sandbox", "layer_check")
                ],
                "answers": answers,
            }
    srv.post("/api/demo/reset?demo=1", {})
    return out


def record():
    data_dir = tempfile.mkdtemp(prefix="dejavu-demo-")
    os.environ["DEJAVU_DATA_DIR"] = data_dir
    routes = get_routes()
    srv = Server(data_dir)
    try:
        srv.post("/api/files/samples", {})
        # Every module on, so the demo shows everything (a fresh install
        # starts with the optional ones off).
        for m in srv.get("/api/modules")[1]["modules"]:
            if not m["enabled"]:
                srv.post(f"/api/modules/{m['id']}/toggle", {"enabled": True})
        _, fleet = srv.get("/api/fleet", demo=1)
        printers = [p["id"] for p in fleet["printers"]]
        # before the list of files is read, so the part it makes is one of the demo's files
        record_ai_sample(srv)
        _, files = srv.get("/api/files")
        names = [f["name"] for f in files["files"]]
        gcode = [n for n in names if n.endswith(".gcode")]

        # Bed mesh: three meshes kept on each printer that is not printing, so the Bed mesh card has a history to read. Each probe of a practice
        # printer leans a little more than the one before (printer_extras.demo_mesh), so the three differ and the card has something to compare.
        for pid in printers:
            _, now = srv.get("/api/printer", demo=1, printer=pid)
            if (now or {}).get("state") in ("printing", "paused"):
                continue
            where = f"?demo=1&printer={pid}"
            srv.post("/api/printer/control/mesh-profile" + where,
                     {"action": "load", "profile": "default"})
            srv.post("/api/printer/mesh/keep" + where, {})
            for _ in range(2):
                srv.post("/api/printer/control/bed-mesh" + where, {})
                srv.post("/api/printer/mesh/keep" + where, {})

        look_after(srv, printers)

        # Head care: done lately on two printers, nothing recorded on the third, so the Head care sheet and the Farm desk's heads card have
        # something to read. The dates are the recording day's, and the demo replays them as recorded.
        today = datetime.date.today()
        plans = {
            "u1-workshop": [("T0", "pogo", 12), ("T0", "steel", 12), ("T1", "pogo", 12),
                            ("T1", "steel", 12), ("T2", "pogo", 5), ("T2", "steel", 5),
                            ("T3", "pogo", 5), ("T3", "steel", 5)],
            "u1-studio": [("T0", "pogo", 20), ("T0", "steel", 40), ("T1", "pogo", 31)]
        }
        for pid, plan in plans.items():
            if pid not in printers:
                continue
            for head, task, days in plan:
                day = (today - datetime.timedelta(days=days)).isoformat()
                srv.post(f"/api/printer/heads/done?demo=1&printer={pid}",
                         {"head": head, "task": task, "on": day})

        # Calibrate: every idle practice printer keeps a copy of its head offsets and reads its vibration compensation; the first one also runs a
        # heater tuning and a vibration calibration (the practice printer answers in a second or two with made-up numbers), so the card has records
        # and a finished run to show.
        first = True
        for pid in printers:
            _, now = srv.get("/api/printer", demo=1, printer=pid)
            if (now or {}).get("state") in ("printing", "paused"):
                continue
            where = f"?demo=1&printer={pid}"
            srv.post("/api/printer/calibrate/keep-offsets" + where, {})
            if first:
                for path, body in (("/api/printer/control/pid-tune",
                                    {"heater": "extruder", "target": 200}),
                                   ("/api/printer/control/shaper-tune", {"clear": True})):
                    status, _ = srv.post(path + where, body)
                    for _ in range(120):
                        if (status != 200
                                or ((srv.get("/api/printer/calibrate/job", demo=1, printer=pid)[1]
                                     or {}).get("job") or {}).get("state") != "running"):
                            break
                        time.sleep(0.5)
                first = False
            else:
                srv.post("/api/printer/control/shaper-read" + where, {})

        # Safe controls: the idle practice printer holds a PLA and a PETG spool, so the bed advice has two materials to read. Without a
        # material on any head the card says it has nothing to suggest, which is true and shows nothing of the feature.
        if "u1-garage" in printers:
            # the colours the sample files ask for
            for head, colour, material in (("T0", "#f26a1b", "PLA"), ("T1", "#1c1c1e", "PETG")):
                srv.post("/api/printer/control/filament?demo=1&printer=u1-garage",
                         {"toolhead": head, "color_hex": colour, "material": material})

        posts, converted = {}, {}
        layer_pictures = {}
        record_layer_check(srv, printers, posts, layer_pictures)

        bodies, index, get = [], {}, {}
        VARIANTS.update(error_variants())

        def keep(key, status, body):
            text = json.dumps({"status": status, "body": body},
                              sort_keys=True,
                              separators=(",", ":"))
            if text not in index:
                index[text] = len(bodies)
                bodies.append(json.loads(text))
            get[key] = index[text]

        # The black box: one drawn example on each practice printer, opened by its id.
        for pid in printers:
            status, answer = srv.post(f"/api/blackbox/example?demo=1&printer={pid}", {})
            if status != 200:
                raise RuntimeError(f"The black box made no example on {pid}: {answer}")
            params = {"demo": 1, "printer": pid, "id": answer["made"]}
            keep(
                key_for("/api/blackbox/record", params), *srv.get("/api/blackbox/record", **params)
            )

        for pid in printers:
            for path in routes:
                if path in TIMELINE or path in NOT_RECORDED:
                    continue
                if path == "/api/profiles/diff":
                    for a in gcode:
                        for b in gcode:
                            if a != b:
                                params = {"demo": 1, "printer": pid, "a": a, "b": b}
                                keep(key_for(path, params), *srv.get(path, **params))
                    continue
                if path in PER_PRINT:
                    _, listing = srv.get("/api/prints", demo=1, printer=pid)
                    for row in listing.get("prints", []) if isinstance(listing, dict) else []:
                        if (row.get("status") != "running"
                                and str(row.get("file") or "").endswith(".gcode")):
                            params = {"demo": 1, "printer": pid, "id": row["id"]}
                            keep(key_for(path, params), *srv.get(path, **params))
                    continue
                if path in PER_FILE:
                    for name in (names if path in EVERY_FILE else gcode):
                        params = {"demo": 1, "printer": pid, PER_FILE[path]: name}
                        keep(key_for(path, params), *srv.get(path, **params))
                    continue
                for extra in VARIANTS.get(path, [{}]):
                    params = {"demo": 1, "printer": pid, **extra}
                    status, body = srv.get(path, **params)
                    if isinstance(body, bytes):
                        continue
                    keep(key_for(path, params), status, body)

        # The converter, run for real on each sample project, so the online
        # demo can show its actual reports and open the converted files.
        for name in [n for n in names if n.endswith(".3mf")]:
            status, body = srv.post("/api/convert", {"name": name})
            posts["/api/convert?name=" + name] = {"status": status, "body": body}
            out_name = (body.get("file") or {}).get("name") if status == 200 else None
            if not out_name:
                continue
            _, listing = srv.get("/api/files")
            entry = next((f for f in listing["files"] if f["name"] == out_name), None)
            if entry:
                converted[out_name] = entry
            for pid in printers:
                params = {"demo": 1, "printer": pid, "name": out_name}
                keep(key_for("/api/files/plates", params), *srv.get("/api/files/plates", **params))

        shutil.rmtree(OUT, ignore_errors=True)
        os.makedirs(os.path.join(OUT, "files"))
        os.makedirs(os.path.join(OUT, "thumbs"))
        for kind, raw in layer_pictures.items():
            with open(os.path.join(OUT, f"layer-check-{kind}.png"), "wb") as f:
                f.write(raw)
        thumbs = []
        for name in names + list(converted):
            status, raw = srv.get("/api/files/raw", name=name)
            if status == 200:
                with open(os.path.join(OUT, "files", name), "wb") as f:
                    f.write(raw if isinstance(raw, bytes) else json.dumps(raw).encode())
            status, raw = srv.get("/api/files/thumb", name=name)
            if status == 200 and isinstance(raw, bytes):
                with open(os.path.join(OUT, "thumbs", name + ".png"), "wb") as f:
                    f.write(raw)
                thumbs.append(name)

        # The printer's screen as the Printer screen place shows it while watched: the screen's own drawing of a demo
        # printer (screen_remote.demo_picture), kept as one picture the online demo shows (screen-remote.js).
        status, kind, raw = srv._open("/api/screen-remote/picture?demo=1")
        if status == 200 and isinstance(raw, bytes) and raw.startswith(b"\x89PNG"):
            with open(os.path.join(OUT, "screen-now.png"), "wb") as f:
                f.write(raw)

        # The live feed, once a second.
        frames, events, seen = [], [], 0
        start = time.monotonic()
        for i in range(SECONDS):
            frame = {"fleet": srv.get("/api/fleet", demo=1)[1]["printers"], "state": {}}
            for pid in printers:
                snap = srv.get("/api/live/snapshot", demo=1, printer=pid)[1]
                frame["state"][pid] = snap["state"]
            for e in srv.get("/api/live/events", demo=1, since=seen)[1].get("events", []):
                seen = max(seen, e["id"])
                # the swap was run to record its answer: no visitor should be met by its warning
                if e.get("type") != "layer_check":
                    events.append({"frame": i, "event": e})
            frames.append(frame)
            time.sleep(max(0.0, start + i + 1 - time.monotonic()))
        trouble = record_trouble(srv, printers, seen, keep)
    finally:
        srv.stop()
        shutil.rmtree(data_dir, ignore_errors=True)

    wrong = [
        e["event"].get("type")
        for e in events
        if e["event"].get("type") in ("printer_problem", "sandbox")
    ]
    if (wrong or any(f["state"][p]["state"] in ("paused", "error")
                     for f in frames
                     for p in printers)):
        raise RuntimeError(
            f"Something went wrong on a practice printer during the calm stretch: {wrong}")
    # Large answers (the analyses of the big sample G-code files) live in
    # their own files, fetched only when that file is opened, so the demo's
    # first download stays small. The page reads {"__file__": ...} bodies.
    os.makedirs(os.path.join(OUT, "answers"), exist_ok=True)
    for i, entry in enumerate(bodies):
        text = json.dumps(entry["body"], separators=(",", ":"))
        if len(text) > LARGE:
            name = f"answers/{i}.json"
            with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
                f.write(text)
            entry["body"] = {"__file__": name}
    recording = {
        "about": "A recording of Deja Vu1's simulated farm for the online demo. Not a real printer. "
                 "Made by tools/online-demo/record.py.",
        "recorded": time.strftime("%Y-%m-%d"),
        "default_printer": printers[0],
        "printers": printers,
        "step": 1,
        "routes": routes,
        "get": get,
        "bodies": bodies,
        "files": names,
        "thumbs": thumbs,
        "posts": posts,
        "converted": converted,
        "frames": frames,
        "events": events,
        "trouble": trouble,
        "spools": bench_spools(),
    }
    with open(os.path.join(OUT, "recording.json"), "w", encoding="utf-8") as f:
        json.dump(recording, f, separators=(",", ":"))
    size = os.path.getsize(os.path.join(OUT, "recording.json"))
    print(f"{len(get)} answers ({len(bodies)} different), {len(frames)} s of live feed, "
          f"{len(events)} events, {len(names)} files: {size // 1024} KB")


def refresh_trouble():
    """Make the troubles again and put them in the recording there is."""
    path = os.path.join(OUT, "recording.json")
    with open(path, encoding="utf-8") as f:
        recording = json.load(f)
    data_dir = tempfile.mkdtemp(prefix="dejavu-demo-")
    os.environ["DEJAVU_DATA_DIR"] = data_dir
    srv = Server(data_dir)
    try:
        srv.post("/api/files/samples", {})
        for m in srv.get("/api/modules")[1]["modules"]:
            if not m["enabled"]:
                srv.post(f"/api/modules/{m['id']}/toggle", {"enabled": True})

        look_after(srv, recording["printers"])

        def keep(key, status, body):
            entry = json.loads(json.dumps({"status": status, "body": body}))
            if key in recording["get"]:
                recording["bodies"][recording["get"][key]] = entry
            else:
                recording["get"][key] = len(recording["bodies"])
                recording["bodies"].append(entry)

        recording["trouble"] = record_trouble(srv, recording["printers"], 0, keep)
    finally:
        srv.stop()
        shutil.rmtree(data_dir, ignore_errors=True)
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    recording["spools"] = bench_spools()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(recording, f, separators=(",", ":"))
    print("Recorded again: "
          + ", ".join(f"{event} on {len(where)}" for event, where in recording["trouble"].items()))


if __name__ == "__main__":
    if "--trouble" in sys.argv[1:]:
        refresh_trouble()
    else:
        record()

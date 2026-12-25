"""Starts Deja Vu1 and opens it in your browser.

Double-click start-windows.bat (Windows), start-mac.command (macOS) or
start-linux.sh (Linux), or run python3 start.py. Deja Vu1 runs apart from that
window, so closing the window doesn't stop it. It stops 5 minutes after its
last page closes, once no print, slice or download is under way
(backend/idle_stop.py), or with Settings, Updates, Stop. It
doesn't start with the computer.

    python3 start.py --background   the same (the install line uses this)
    python3 start.py --foreground   run in this window; Ctrl+C stops it
    python3 start.py --check        only check a running copy
    python3 start.py --stop         stop a running copy, as Settings, Updates, Stop does
    python3 start.py --terminal     the dashboard in this window (docs/terminal.md)
    python3 start.py --mcp          the connection for other AI apps (docs/ai-apps.md)
    python3 start.py --from-link    what the offline page's "Start Deja Vu1" button runs (the deja-vu1:// link)
    python3 start.py --icon         what the icon in the Start menu or app menu runs
    python3 start.py --app          what the Mac app runs, for as long as it is open
    python3 start.py --open         open the page of a running copy
    python3 start.py --ensure       what old start-with-the-computer entries run; now removes that entry

Once the dashboard answers, the window shows whether Deja Vu1 is ready, or what
is wrong and which block to paste next. If it already runs, it checks and opens
that copy.

Settings -> Desktop app picks a browser tab or an app window (Microsoft Edge or
Google Chrome); DEJAVU_WINDOW=browser|window|none overrides it for one start.
"""
import os
import shlex
import signal
import subprocess
import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import socket
import textwrap
import sys
import threading
import time
import uuid

if sys.version_info < (3, 8):
    sys.exit("Deja Vu1 needs Python 3.8 or newer. Get it from https://www.python.org/downloads/")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DEJAVU_DATA_DIR") or os.path.join(HERE, "backend", "data")


def saved_port():
    """The port this copy moved to because another program keeps 8000, or 8000."""
    try:
        with open(os.path.join(DATA_DIR, "port.txt"), encoding="ascii") as f:
            port = int(f.read())
        return port if 1024 <= port <= 65535 else 8000
    except (OSError, ValueError):
        return 8000


def chosen_port():
    """The port in the PORT setting, or None. One that can't be a port is left out,
    so the server started from here doesn't trip over it either."""
    asked = os.environ.get("PORT")
    if not asked:
        return None
    if asked.strip().isdigit() and 1 <= int(asked) <= 65535:
        return int(asked)
    del os.environ["PORT"]
    print(f"PORT is set to {asked!r}, which isn't a port number, so it is left out.", flush=True)
    return None


PORT_CHOSEN = chosen_port() is not None         # picked by whoever started it, so it stays
PORT = int(os.environ["PORT"]) if PORT_CHOSEN else saved_port()
if PORT != 8000:
    os.environ["PORT"] = str(PORT)
PORT_IN_USE = 3                # backend/app.py exits with this when the port is taken
CRASH_LIMIT = 5                # restarts after a crash allowed within CRASH_WINDOW seconds
CRASH_WINDOW = 600
START_WAIT = 90                # seconds a new version gets to answer before the old one is put back
# seconds the window still waits after the helper that starts the server has quit
HELPER_QUIT_GRACE = 10
# Said after an update that didn't start: what to do next.
UPDATE_NEXT = (
    ". Press Check for updates and Install to try again. If it stops again, press Stop Deja Vu1 on "
    "the same page, open Deja Vu1 again and install once more. The page also has a block to paste "
    "that puts fresh app files in place"
)
HEALTH_EVERY = 20              # seconds between the launcher's checks that the server still answers
# unanswered checks in a row (about 2 minutes) before a stuck server is restarted
HEALTH_MISSES = 5
HEARTBEAT_EVERY = 5            # seconds between the launcher's "I am here" notes
HEARTBEAT_STALE = 30           # a note older than this means that launcher is gone
WIDTH = 68
LOG_LIMIT = 256 * 1024
# Requests to this computer's own address must skip a proxy set for the
# internet.
_LOCAL = build_opener(ProxyHandler({}))
sys.path.insert(0, os.path.join(HERE, "backend"))


def quiet_console(name):
    """Without a window, messages go to a log file, and in a paused window they
    don't hold anything up."""
    try:
        import console
        console.ensure_streams(DATA_DIR, name)
        console.buffered()
        console.disable_quick_edit()
    except Exception as exc:          # an older backend/ without console.py still starts
        log(f"Console set-up skipped: {exc!r}")


def register_starters():
    """Point the deja-vu1:// link (the offline page's Start button) at this copy,
    and remove a start-with-this-computer entry from an older version. Runs at
    every start, so a moved folder or a new Python is picked up. A failure is
    only logged."""
    if os.environ.get("DEJAVU_NO_REGISTER") == "1":
        return
    try:
        import launch_link
        log(f"Start link deja-vu1:// registered at {launch_link.register()}")
    except Exception as exc:
        log(f"The deja-vu1:// start link couldn't be registered: {exc!r}")
    try:
        import start_icon
        made = start_icon.make(DATA_DIR)
        if made:
            log(f"Icon made at {made}")
    except Exception as exc:
        log(f"The icon couldn't be made: {exc!r}")
    try:
        import autostart
        if autostart.retire():
            log("Removed the start-with-this-computer entry an older version made")
    except Exception as exc:
        log(f"Start with this computer couldn't be checked: {exc!r}")


def say(message, width=None):
    print(textwrap.fill(message, width) if width else message, flush=True)
    log(message)


def log_since(path, offset, lines=25):
    """The last few lines written to a log file after `offset` bytes ('' when it can't be read)."""
    try:
        with open(path, "rb") as fh:
            fh.seek(offset)
            text = fh.read().decode("utf-8", "replace")
    except OSError:
        return ""
    return "\n".join(text.strip("\n").splitlines()[-lines:]).rstrip()


def log(message):
    """A dated line in <data>/logs/launcher.log, so what happened during an update
    can be read later."""
    try:
        folder = os.path.join(DATA_DIR, "logs")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "launcher.log")
        if os.path.exists(path) and os.path.getsize(path) > LOG_LIMIT:
            with open(path, "rb") as f:
                f.seek(-LOG_LIMIT // 2, os.SEEK_END)
                tail = f.read()
            with open(path, "wb") as f:
                f.write(tail)
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message.strip() + "\n")
    except OSError:
        pass  # start without the log


def local(path, body=None, timeout=2.0):
    """One request to this computer's Deja Vu1: (status, bytes, milliseconds)."""
    started = time.monotonic()
    data = None if body is None else json.dumps(body).encode()
    request = Request(f"http://127.0.0.1:{PORT}{path}", data=data,
                      headers={"Content-Type": "application/json"} if data is not None else {})
    with _LOCAL.open(request, timeout=timeout) as response:
        return response.status, response.read(), round((time.monotonic() - started) * 1000)


def info(timeout=1.0):
    """Who answers on this port: version, launch id, process number. Asks
    /api/app/alive, which is always quick. /api/app/info (for older servers)
    can wait for the Windows Task Scheduler or a busy lock, which made a
    healthy server look stuck."""
    for route in ("/api/app/alive", "/api/app/info"):
        try:
            return json.loads(local(route, timeout=timeout)[1])
        except HTTPError:
            continue                     # no such route here: an older server, ask the other one
        except (OSError, ValueError, AttributeError):
            return None
    return None


# One launcher at a time. During an update restart nothing answers on the port
# for a few seconds, and a check or double-click right then used to start a
# second launcher, which applied the staged update too. Now a launcher writes a
# note every few seconds, and another one that sees a fresh note waits for the
# first one's server.

def heartbeat_path():
    return os.path.join(DATA_DIR, "supervisor.json")


def write_heartbeat():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        temp = heartbeat_path() + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "port": PORT, "at": time.time()}, f)
        os.replace(temp, heartbeat_path())
    except OSError:
        pass  # start without the note


def other_launcher_alive():
    """Another launcher for this port wrote its note in the last HEARTBEAT_STALE seconds."""
    try:
        with open(heartbeat_path(), encoding="utf-8") as f:
            note = json.load(f)
        return (note.get("pid") != os.getpid() and note.get("port") == PORT
                and 0 <= time.time() - float(note.get("at", 0)) < HEARTBEAT_STALE)
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def wait_for_other_launcher():
    """The version that answers once the other launcher's server is up, or None if
    it doesn't come."""
    deadline = time.monotonic() + START_WAIT
    while time.monotonic() < deadline and other_launcher_alive():
        found = already_running()
        if found:
            return found
        time.sleep(0.5)
    return already_running()


def keep_heartbeat(stop):
    write_heartbeat()
    while not stop.wait(HEARTBEAT_EVERY):
        write_heartbeat()


def open_when_ready():
    """Open the dashboard once it answers, in a tab or its own app window."""
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.2):
                pass
        except OSError:
            time.sleep(0.1)
            continue
        # Something answers on the port; open it only if it is Deja Vu1.
        if already_running():
            break
        time.sleep(0.1)
    else:
        return
    import desktop
    opened = desktop.open_dashboard(f"http://localhost:{PORT}")
    if opened == "window":
        print("Deja Vu1 opened in its own app window." +
              ("" if os.environ.get("DEJAVU_BACKGROUND_PARENT") else
               " This copy runs in this window (--foreground); closing it stops the dashboard."),
              flush=True)


def already_running(timeout=3.0):
    """The version of a Deja Vu1 that already answers on this port, or None."""
    found = info(timeout=timeout)
    return (found.get("version") or "unknown") if isinstance(found, dict) else None


# "ready and fully working"

def port_holder():
    """Whether something other than Deja Vu1 holds the port (it accepts
    connections but isn't Deja Vu1)."""
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return True
    except OSError:
        return False


def port_free(port):
    """Nothing answers on it and Windows or another account doesn't keep it."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return False
    except OSError:
        pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("0.0.0.0", port))  # nosec B104: closed again at once
            return True
        except OSError:
            return False


def held_by_another():
    """Another program has the port. A Deja Vu1 that is closing or stuck isn't
    one: the first lets go within seconds, and the second needs a repair."""
    for _ in range(6):
        if port_free(PORT):
            return False
        try:
            page = local("/", timeout=2)[1]
            return b"Deja Vu1" not in page
        except HTTPError:
            return True
        except OSError:
            time.sleep(0.5)
        except Exception:                # an answer that isn't a web page
            return True
    return not os.path.exists(heartbeat_path())


def move_port():
    """Use the next free port from now on, so another program on 8000 doesn't
    keep Deja Vu1 from starting. A port somebody chose with PORT stays."""
    global PORT
    if PORT_CHOSEN or not held_by_another():
        return False
    taken = PORT
    free = next((p for p in range(8001, 8021) if p != taken and port_free(p)), None)
    if free is None:
        return False
    PORT = free
    os.environ["PORT"] = str(free)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, "port.txt"), "w", encoding="ascii") as f:
            f.write(f"{free}\n")
    except OSError as exc:
        log(f"The new port couldn't be saved: {exc!r}")
    say(f"Another program on this computer uses port {taken}, so Deja Vu1 is at "
        f"http://localhost:{free} from now on.")
    return True


def find_certificates(env=os.environ):
    """Point Python at the system's list of trusted websites when it has none of
    its own. python.org's Python for Mac comes without one, and then every
    update check and download fails."""
    if os.name == "nt" or env.get("SSL_CERT_FILE"):
        return None
    try:
        import ssl
        if ssl.get_default_verify_paths().cafile:
            return None
    except (ImportError, AttributeError):
        return None
    for path in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt",
                 "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem"):
        if os.path.isfile(path):
            env["SSL_CERT_FILE"] = path
            return path
    return None


def ready_report():
    """The server's own report (POST /api/app/ready), plus what only shows from
    outside: the address answers, the page and its main script load, and demo
    data comes back over HTTP. Without a server it says why there is none."""
    import readiness
    url = f"http://localhost:{PORT}"
    try:
        status, _, ms = local("/api/app/info", timeout=5)
        outside = [readiness._check("address", "Address", "ok", f"Answering at {url} ({ms} ms)")]
    except (OSError, ValueError) as exc:
        if port_holder():
            detail = (
                f"Something holds port {PORT} but doesn't answer like Deja Vu1. It may be an older "
                "Deja Vu1 that is stuck, or another program")
            fix = "Paste the line below: it stops a stuck Deja Vu1 and starts a fresh one"
            rep = readiness.summarise([readiness._check("address", "Address", "bad", detail, fix)],
                                      PORT)
            rep["next"] = "repair"
            return rep
        detail = f"Nothing answers at {url}: Deja Vu1 isn't running"
        return readiness.summarise([
            readiness._check("address", "Address", "bad", detail,
                             "Open it from its icon or its double-click launcher")
        ], PORT)
    try:
        status, page, _ = local("/", timeout=10)
        status2, script, _ = local("/app.js", timeout=10)
        if status != 200 or b"Deja Vu1" not in page or status2 != 200 or len(script) < 1000:
            raise ValueError("the page or its main script came back incomplete")
        outside.append(
            readiness._check("page", "Page", "ok",
                             f"The dashboard page loads ({(len(page) + len(script)) // 1024} KB)"))
    except (OSError, ValueError) as exc:
        outside.append(
            readiness._check("page", "Page", "bad", f"The dashboard page doesn't load: {exc}",
                             "Paste the line below. It puts the app files back"))
    try:
        rep = json.loads(local("/api/app/ready", body={}, timeout=20)[1])
        checks = rep.get("checks") or []
    except HTTPError as exc:
        # 404: a version from before this check (an older copy, or one put back
        # after a failed update).
        found = info() or {}
        checks = ([
            readiness._check(
                "program", "Program", "note", f"Version {found.get('version', '?')} answers. It is "
                "older than the full check, so only the address, page and demo data were checked",
                "Update it from Settings > Updates")
        ] if exc.code == 404 else [
            readiness._check("program", "Program", "bad", f"The ready check answered {exc.code}",
                             "Paste the line below, which also restarts it")
        ])
    except (OSError, ValueError) as exc:
        checks = [
            readiness._check("program", "Program", "bad", f"The ready check didn't answer: {exc}",
                             "Paste the line below, which also restarts it")
        ]
    try:
        demo = json.loads(local("/api/printer?demo=1&printer=u1-workshop", timeout=10)[1])
        if not demo.get("state"):
            raise ValueError("no reading came back")
        checks = [
            readiness._check("demo", "Demo data", "ok",
                             f"Practice printer Lenny answers ({demo['state']})")
            if c["id"] == "demo" and c["state"] == "ok" else c for c in checks
        ]
    except (OSError, ValueError, AttributeError) as exc:
        checks = [c for c in checks if c["id"] != "demo"]
        checks.append(
            readiness._check("demo", "Demo data", "bad", f"Demo data doesn't come back: {exc}",
                             "Paste the line below"))
    return readiness.summarise(outside + checks, PORT)


def show_ready(report=None, everything=False, here=False):
    import readiness
    try:
        report = report or ready_report()
    except Exception as exc:  # a failed check doesn't end the launcher
        report = readiness.summarise([
            readiness._check("program", "Check", "bad", f"The check stopped: {exc!r}",
                             "Paste the line below")
        ], PORT)
    print(readiness.render(report, everything=everything, here=here), flush=True)
    log(report["headline"] + "".join(f" | {c['label']}: {c['detail']}" for c in report["checks"]
                                     if c["state"] != "ok"))
    return report


def check_only():
    sys.path.insert(0, os.path.join(HERE, "backend"))
    return 0 if show_ready(everything=True)["ready"] else 1


def stop_running():
    if not info():
        say(f"Deja Vu1 isn't running at http://localhost:{PORT}.")
        return 0
    try:
        local("/api/app/stop", {})
    except OSError as exc:
        log(f"The running copy didn't take the stop: {exc!r}")
    for _ in range(40):
        time.sleep(0.25)
        if not info():
            say("Deja Vu1 has stopped. A print on the printer carries on.")
            return 0
    say("Deja Vu1 is still answering. Close its window, or restart this computer.")
    return 1


def supervise(ensure=False):
    """Keep one server process running, and install updates only after it has
    stopped. ensure=True (--ensure) starts it only when nothing answers and
    Deja Vu1 wasn't stopped by hand, and is silent otherwise."""
    quiet_console("launcher-output")
    if ensure:
        # Only an older version's start-up entry runs --ensure. Deja Vu1
        # doesn't start with the computer any more, so remove the entry and
        # start nothing.
        try:
            import autostart
            if autostart.retire():
                log("Removed the start-with-this-computer entry an older version made; nothing was "
                    "started"
                    )
        except Exception as exc:
            log(f"Couldn't remove the start-with-this-computer entry: {exc!r}")
        return 0
    try:
        import autostart
        autostart.clear_stopped(DATA_DIR)
    except Exception as exc:
        log(f"Couldn't read whether Deja Vu1 was stopped on purpose: {exc!r}")
    running = already_running()
    if not running and other_launcher_alive():
        running = wait_for_other_launcher()
        if not running and ensure:
            return 0
    if running and ensure:
        return 0
    if running:
        # A second launcher can't take the port; check and open the one that is
        # running instead.
        print(f"Deja Vu1 {running} is already running at http://localhost:{PORT}.", flush=True)
        print("To start this copy instead, close the other Deja Vu1 window first.", flush=True)
        show_ready()
        open_when_ready()
        return 0
    import importlib
    import app_updates
    import readiness
    version_now = app_updates.version()
    env = dict(os.environ, DEJAVU_LAUNCHER="1", DEJAVU_LAUNCHER_VERSION=version_now)
    if ensure:
        # started by the sign-in or 5-minute check: no window
        env["DEJAVU_BACKGROUND"] = "1"
    env.setdefault("DEJAVU_DATA_DIR", DATA_DIR)
    child = None
    opened = False
    crashes = []
    log(f"Launcher {version_now} started (Python {sys.version.split()[0]}, port {PORT}"
        + (", by the start-up check" if ensure else "") + ")")
    beating = threading.Event()
    threading.Thread(target=keep_heartbeat, args=(beating,), daemon=True).start()
    threading.Thread(target=register_starters, daemon=True).start()
    health = {"restart": False, "why": ""}

    def launch():
        env["DEJAVU_LAUNCH_ID"] = uuid.uuid4().hex
        proc = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "backend", "app.py")], cwd=HERE, env=env
        )
        proc.launch_id = env["DEJAVU_LAUNCH_ID"]
        return proc

    def answering(proc, expected=None):
        found = info(timeout=2)
        if not isinstance(found, dict):
            return False
        # The launch id shows that this is the process just started, also where
        # Python starts through a redirector with another process number.
        ours = found.get("launch_id") == proc.launch_id or found.get("server_pid") == proc.pid
        return ours and (expected is None or found.get("version") == expected)

    def healthy(expected):
        nonlocal child
        say(f"Starting version {expected}...")
        # A new app.py leaves the last line of a start-up error here.
        note = os.path.join(DATA_DIR, "start-error.txt")
        try:
            os.remove(note)
        except OSError:
            pass
        env["DEJAVU_START_ERROR"] = note
        try:
            child = launch()
        finally:
            env.pop("DEJAVU_START_ERROR", None)
        started = time.monotonic()
        told = 0
        health["why"] = ""
        while time.monotonic() - started < START_WAIT:
            if child.poll() is not None:
                try:
                    with open(note, encoding="utf-8") as found:
                        reason = readiness.start_error_words(found.read())
                except OSError:
                    reason = ""
                health["why"] = reason or f"it stopped as it started (exit code {child.returncode})"
                say(f"Version {expected} stopped as it started (exit code {child.returncode}). "
                    "The reason is printed above.")
                return False
            if answering(child, expected):
                return True
            waited = int(time.monotonic() - started)
            if waited >= told + 15:
                told = waited
                print(
                    f"  Still starting ({waited} s). The first start after an update can take a "
                    "moment.",
                    flush=True)
            time.sleep(0.3)
        say(f"Version {expected} didn't answer within {START_WAIT} s.")
        found = info(timeout=2)
        other = found.get("version") if isinstance(found, dict) else None
        health["why"] = (f"version {other} answered instead, so this copy's files are mixed"
                         if other and other != expected else
                         f"it didn't answer within {START_WAIT} seconds")
        stop(child)
        return False

    def stop(proc):
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    def report_when_answering(proc):
        for _ in range(int(START_WAIT / 0.3)):
            if proc.poll() is not None:
                return
            if answering(proc):
                show_ready(here=not os.environ.get("DEJAVU_BACKGROUND"))
                watch_health(proc)
                return
            time.sleep(0.3)

    def watch_health(proc):
        """Restart a server that runs but hasn't answered for about 2 minutes.
        Each check waits up to 10 seconds, so a busy server isn't taken for a
        stuck one."""
        misses, last_ok = 0, time.monotonic()
        while proc.poll() is None:
            time.sleep(HEALTH_EVERY)
            if proc.poll() is not None:
                return
            found = info(timeout=10)
            if isinstance(found, dict) and (found.get("launch_id") == proc.launch_id
                                            or found.get("server_pid") == proc.pid):
                misses, last_ok = 0, time.monotonic()
                continue
            misses += 1
            if misses >= HEALTH_MISSES:
                minutes = max(1, round((time.monotonic() - last_ok) / 60))
                say(f"Deja Vu1 stopped answering for about {minutes} "
                    f"minute{'s' if minutes != 1 else ''} although it is still running. Restarting "
                    "it...")
                health["restart"] = True
                stop(proc)
                return

    def apply_update():
        """Install a staged update. Whatever goes wrong, the dashboard still starts afterwards."""
        nonlocal child
        try:
            # the newest installed rules for applying it (it loads storage again too)
            importlib.reload(app_updates)
            importlib.reload(readiness)
        except Exception as exc:
            log(f"Couldn't reload the updater, using the one already loaded: {exc!r}")
        before = app_updates.version()
        pending = os.path.isdir(os.path.join(HERE, ".dejavu-update"))
        if pending:
            say("Installing the update. The dashboard is back in a moment" +
                ("." if os.environ.get("DEJAVU_BACKGROUND")
                 else "; keep this window open (--foreground)."))
        try:
            result = app_updates.apply_pending(HERE, healthy)
        except Exception as exc:
            words = str(exc) if isinstance(exc, ValueError) else f"{type(exc).__name__}: {exc}"
            say(f"The update could not be finished: {words}")
            say("Deja Vu1 starts with the files it has. If something looks wrong, paste the update "
                "block (Settings > Updates, or the README) to put fresh app files in "
                "place.")
            readiness.record_update(DATA_DIR, False, "the new version", before, words)
            if child is not None and child.poll() is None:
                stop(child)
            child = None
            return
        if result is True:
            now = app_updates.version()
            note = getattr(app_updates, "last_note", "")
            say(f"Updated from {before} to {now}." + (f" {note}." if note else ""))
            readiness.record_update(DATA_DIR, True, now, before, note)
        elif result is False:
            reason = getattr(app_updates, "last_error", "") or "it did not start"
            if health["why"]:
                reason = f"{reason}: {health['why']}"
            health["why"] = ""
            say(f"The update could not start ({reason}). Your previous version {before} has been "
                "put back."
                )
            readiness.record_update(DATA_DIR, False, "the new version", before,
                                    reason + UPDATE_NEXT)

    try:
        while True:
            apply_update()
            if child is None or child.poll() is not None:
                child = launch()
            threading.Thread(target=report_when_answering, args=(child,), daemon=True).start()
            if not opened:
                # Once per launch: after an update restart the open page reloads itself.
                opened = True
                threading.Thread(target=open_when_ready, daemon=True).start()
            code = child.wait()
            child = None
            if health["restart"]:
                health["restart"] = False
                continue
            if code == PORT_IN_USE:
                # The server has already said why. Exit quietly, so the Windows
                # launcher doesn't add its "needs Python" note to a port
                # problem.
                log(f"Port {PORT} is in use by another program")
                show_port_in_use()
                return 0
            if code in (0, 75, -2, -15):
                # 0: stopped by hand (Settings > Updates > Stop, Ctrl+C); 75: an update
                # restart; -2 / -15: interrupted, or ended by the system.
                if code != 75:
                    log(f"Stopped (exit code {code})")
                    return code
                log("Restarting for an update")
                continue
            # Anything else is a crash. Start it again, unless it keeps
            # failing.
            now = time.monotonic()
            crashes = [t for t in crashes if now - t < CRASH_WINDOW] + [now]
            if len(crashes) > CRASH_LIMIT:
                say(f"Deja Vu1 stopped unexpectedly {len(crashes)} times in a few minutes, so it "
                    "was left stopped. The reason is printed above.")
                show_ready(
                    dict(readiness.summarise([
                        readiness._check(
                            "program", "Program", "bad",
                            f"It keeps stopping (last exit code {code})",
                            "Paste the line below. It puts fresh app files in place and "
                            "starts again"
                        )
                    ], PORT),
                         next="repair"))
                return code
            say(f"Deja Vu1 stopped unexpectedly (exit code {code}). Starting it again...")
            time.sleep(2)
    finally:
        beating.set()
        try:
            os.remove(heartbeat_path())
        except OSError:
            pass
        if child and child.poll() is None:
            stop(child)


# running apart from this window

def start_in_background():
    """Start Deja Vu1 so it keeps running after this window closes, wait until it
    answers, show the ready check and open it.

    On Windows it runs without a console window (pythonw.exe if there is one,
    and detached either way), on macOS and Linux in a session of its own. It is
    the same launcher: it restarts the server after a crash and installs
    updates. Its output goes to <data>/logs/background.log.
    """
    quiet_console("background-start")
    os.environ["DEJAVU_BACKGROUND_PARENT"] = "1"
    try:
        import autostart
        # started by hand, so an old "stopped" note no longer applies
        autostart.clear_stopped(DATA_DIR)
    except Exception as exc:
        log(f"Couldn't clear the stopped note: {exc!r}")
    running = already_running()
    if not running and not other_launcher_alive() and move_port():
        running = already_running()
    by_app = False
    if running:
        print(f"Deja Vu1 {running} is already running at http://localhost:{PORT}.", flush=True)
    else:
        say("Starting Deja Vu1…")
        by_app = start_mac_app()
        running = by_app
    if not running:
        out_path = background_log()
        env = dict(os.environ, DEJAVU_NO_BROWSER="1", DEJAVU_BACKGROUND="1",
                   DEJAVU_STARTED_BY="window")
        env.pop("DEJAVU_BACKGROUND_PARENT", None)
        python = sys.executable
        child = None
        log_from = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        with open(out_path, "ab") as out:
            kwargs = {"cwd": HERE, "env": env, "stdin": subprocess.DEVNULL, "stdout": out,
                      "stderr": subprocess.STDOUT, "close_fds": True}
            if os.name == "nt":
                quiet = os.path.join(os.path.dirname(python), "pythonw.exe")
                python = quiet if os.path.exists(quiet) else python
                # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP |
                # CREATE_NO_WINDOW: no console to close.
                kwargs["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000
            else:
                kwargs["start_new_session"] = True
            command = [python, os.path.join(HERE, "start.py"), "--foreground"]
            if os.name == "nt":
                try:
                    # Out of the window's job too, if it has one, so nothing
                    # that ends the window's processes takes Deja Vu1 with it
                    # (CREATE_BREAKAWAY_FROM_JOB).
                    child = subprocess.Popen(
                        command, **dict(kwargs, creationflags=kwargs["creationflags"] | 0x01000000))
                except OSError:
                    # a job that forbids leaving it: start inside it
                    child = subprocess.Popen(command, **kwargs)
            else:
                child = subprocess.Popen(command, **kwargs)
        deadline = time.monotonic() + START_WAIT
        ended = None
        while time.monotonic() < deadline and not already_running():
            # The helper that starts the server quits when it can't (the port
            # is taken, say) and logs why. Waiting the whole START_WAIT for
            # that would leave the window silent.
            if ended is None and child is not None and isinstance(child.poll(), int):
                ended = time.monotonic()
            if ended is not None and time.monotonic() - ended > HELPER_QUIT_GRACE:
                break
            time.sleep(0.5)
        running = already_running()
        if not running:
            if ended is not None:
                say("Deja Vu1 couldn't start. This is what it reported:")
                say(
                    log_since(out_path, log_from)
                    or f"Nothing was written. Its notes are in {out_path}")
            else:
                say(f"Deja Vu1 didn't answer within {START_WAIT} s. What it printed is in "
                    f"{out_path}"
                    )
            return 1
    # Older versions could start with the computer. Remove their entry, whoever
    # chose it.
    if os.environ.get("DEJAVU_NO_REGISTER") != "1":
        try:
            import autostart
            if autostart.status()["on"]:
                autostart.set_on(False)
                say("Deja Vu1 no longer starts with this computer or keeps running in the "
                    "background: the entry an older version made is removed.")
        except (OSError, ValueError, KeyError) as exc:
            log(f"Starting with this computer couldn't be checked: {exc!r}")
    report = show_ready()
    if os.environ.get("DEJAVU_NO_BROWSER") != "1":
        open_when_ready()
    if not report["ready"]:
        return 0        # what to do next is the last thing on the screen
    n = idle_minutes()
    stops = (f"You can close this window{' and quit Terminal' if by_app else ''}. "
             f"{'Its icon is in the Dock while it runs. ' if by_app else ''}Deja Vu1 stops by itself {n} minute"
             f"{'' if n == '1' else 's'} after its last page closes, unless a print, a slice or a "
             "download is still under way.")
    if no_screen():
        if any(c.get("urls") for c in report["checks"]):
            say("This computer has no screen, so open the phone address above on your phone or "
                "another computer.", WIDTH)
        if n != "0":
            say(f"{stops} To keep it running, stop it in Settings, Updates, and start it with:",
                WIDTH)
            say(f"  DEJAVU_IDLE_MINUTES=0 sh {shlex.quote(os.path.join(HERE, 'start-linux.sh'))}")
    elif n == "0":
        say("You can close this window. Deja Vu1 keeps running until you stop it in Settings, "
            "Updates.", WIDTH)
    else:
        say(f"{stops} To start it again, {how_to_start_again()}.", WIDTH)
    return 0


def background_log():
    """The file for what a start without a window prints."""
    folder = os.path.join(DATA_DIR, "logs")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "background.log")
    if os.path.exists(path) and os.path.getsize(path) > LOG_LIMIT:
        os.remove(path)
    return path


def start_mac_app():
    """Start Deja Vu1 through its Mac app, the only way that keeps its access to
    the home network when Terminal quits. The version that answers, or None
    where the app can't start it (over SSH with nobody signed in, say)."""
    if sys.platform != "darwin" or os.environ.get("DEJAVU_NO_REGISTER") == "1":
        return None
    try:
        import mac_app
        import start_icon
        if not mac_app.usable():
            return None
        try:
            start_icon.make(DATA_DIR)
        except OSError as exc:        # macOS can refuse changes to an app, and the one there works
            log(f"The Deja Vu1 app couldn't be brought up to date: {exc!r}")
        app = mac_app.current()
        for _ in range(40):           # an app that is closing can't be opened yet
            if not mac_app.running():
                break
            time.sleep(0.25)
        settings = [f"--set={k}={v}" for k, v in os.environ.items()
                    if (k.startswith("DEJAVU_") or k == "PORT") and k != "DEJAVU_BACKGROUND_PARENT"]
        if not app or not mac_app.launch(app, ["--no-open"] + settings):
            log("macOS didn't open the Deja Vu1 app")
            return None
    except Exception as exc:
        log(f"The Deja Vu1 app couldn't be made: {exc!r}")
        return None
    started = time.monotonic()
    while time.monotonic() - started < START_WAIT:
        running = already_running()
        if running:
            return running
        if time.monotonic() - started > 25 and not other_launcher_alive():
            break
        time.sleep(0.5)
    log("The Deja Vu1 app opened but didn't start Deja Vu1")
    return None


def leave_with(parent):
    """macOS closes the network to what is left when the app was forced to quit."""
    while os.getppid() == parent:
        time.sleep(2)
    os.kill(os.getpid(), signal.SIGTERM)


def start_from_app(args):
    """What the Mac app runs. The app ends when this does."""
    settings = [a[len("--set="):] for a in args if a.startswith("--set=")]
    if settings:
        os.environ.update(s.split("=", 1) for s in settings if "=" in s)
        rest = [a for a in args if not a.startswith("--set=")]
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + rest)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    threading.Thread(target=leave_with, args=(os.getppid(),), daemon=True).start()
    with open(background_log(), "ab") as out:
        os.dup2(out.fileno(), 1)
        os.dup2(out.fileno(), 2)
    os.environ.update(DEJAVU_BACKGROUND="1", DEJAVU_STARTED_BY="mac-app")
    if "--no-open" in args or "--from-link" in args:
        os.environ["DEJAVU_NO_BROWSER"] = "1"
    found = info(timeout=3.0)
    if found and found.get("started_by") == "window":
        # It lost the network when Terminal quit, or will.
        log("Taking over from the copy that a Terminal window started")
        stop_running()
        for _ in range(20):
            if not other_launcher_alive():
                break
            time.sleep(0.25)
        found = None
    if not found and not other_launcher_alive():
        move_port()
    code = supervise()
    if code:
        say_in_a_window()
    return 0


def how_to_start_again():
    try:
        import start_icon
        icon = start_icon.status()
    except Exception:  # an older backend/ without start_icon.py
        icon = {}
    if not icon.get("on"):
        return f"open http://localhost:{PORT} and press Start, or use the launcher file"
    return f"open Deja Vu1 from {icon['where']}"


def no_screen():
    try:
        import desktop
        return desktop.no_screen()
    except (ImportError, AttributeError):  # an older backend/
        return False


def start_from_icon():
    """What the icon runs. It has no console, so a failure is shown in a window."""
    code = start_in_background()
    if code:
        say_in_a_window()
    return code


def say_in_a_window():
    try:
        import start_icon
        import paste_blocks
        start_icon.tell("Deja Vu1 couldn't start. To repair it, paste this line into "
                        f"{'PowerShell' if os.name == 'nt' else 'Terminal'}:\n\n"
                        f"{paste_blocks.for_this_computer('update')}\n\n"
                        "What went wrong is written in "
                        f"{os.path.join(DATA_DIR, 'logs', 'background.log')}")
    except Exception as exc:
        log(f"The message couldn't be shown: {exc!r}")


def idle_minutes():
    try:
        import idle_stop
        return f"{idle_stop.minutes():g}"
    except Exception:  # an older backend/ without idle_stop.py
        return "5"


def show_port_in_use():
    import readiness
    start = os.path.join(HERE, "start.py")
    free = next((p for p in range(PORT + 1, PORT + 20) if port_free(p)), PORT + 1)
    if os.name == "nt":
        other = f'$env:PORT={free}; & "{sys.executable}" "{start}"'
    else:
        other = f"PORT={free} {shlex.quote(sys.executable)} {shlex.quote(start)}"
    show_ready(dict(readiness.summarise([readiness._check(
        "address", "Address", "bad", f"Port {PORT} is already used by another program",
        f"Close that program and start Deja Vu1 again, or use another port: {other}, "
        f"then open http://localhost:{free}")], PORT), next=None))


def main(args):
    if args[:1] in (["--help"], ["-h"]):
        print(__doc__.strip())
        return 0
    find_certificates()
    if "--terminal" in args:
        import terminal
        os.environ["DEJAVU_NO_BROWSER"] = "1"
        return terminal.main(args[args.index("--terminal") + 1:], ensure=start_in_background)
    if "--mcp" in args:
        import mcp_server
        os.environ["DEJAVU_NO_BROWSER"] = "1"
        return mcp_server.main(args, ensure=start_in_background)
    if "--check" in args:
        return check_only()
    if "--stop" in args:
        return stop_running()
    if "--app" in args:
        return start_from_app(args)
    if "--open" in args:
        if already_running():
            open_when_ready()
        return 0
    if "--from-link" in args:
        # the offline page that asked goes back to the dashboard itself
        os.environ["DEJAVU_NO_BROWSER"] = "1"
        log("Started from the deja-vu1:// link on the offline page")
        return start_in_background()
    if "--icon" in args:
        return start_from_icon()
    if "--ensure" in args:
        return supervise(ensure=True)
    if "--foreground" in args:
        return supervise()
    # Every other way in (the double-click launchers, the install line,
    # --background) starts it apart from this window.
    return start_in_background()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        try:
            import autostart
            autostart.mark_stopped(DATA_DIR)  # Ctrl+C counts as Stop Deja Vu1
        except Exception:
            pass
        print("Stopped.")

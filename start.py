"""
Start Deja Vu1 and open it in your browser.

Double-click start-windows.bat (Windows), start-mac.command (macOS) or
start-linux.sh (Linux), or run:  python3 start.py
Deja Vu1 then runs apart from that window: closing the window doesn't stop it.
It stops by itself 5 minutes after its last page closes, once no print, slice
or download is under way (backend/idle_stop.py), and it never starts with the
computer. Opening the dashboard again shows a Start button.
To stop it at once: Settings -> Version & updates -> Stop.

  python3 start.py --background   the same (the paste blocks name it)
  python3 start.py --foreground   runs in this window instead (for developers;
                                  Ctrl+C stops it)

Once the dashboard answers, this window shows whether Deja Vu1 is ready and
fully working, or what is wrong and which block to paste next. If Deja Vu1 is
already running, it shows that check for the running copy and opens it.
  python3 start.py --check   only checks a running copy (starts nothing)
  python3 start.py --ensure  what older versions' start-with-the-computer entries
                             run: it now removes that entry and starts nothing
  python3 start.py --from-link   what the offline page's "Start Deja Vu1" button
                             runs (the deja-vu1:// link): a background start

Settings -> Desktop app chooses whether it opens in a browser tab or in its
own app window (Microsoft Edge or Google Chrome, no tabs or address bar).
DEJAVU_WINDOW=browser|window|none overrides that for one start.
"""
import os
import subprocess
import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import socket
import sys
import threading
import time
import uuid

if sys.version_info < (3, 8):
    sys.exit("Deja Vu1 needs Python 3.8 or newer - get it from https://www.python.org/downloads/")

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", 8000))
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
LOG_LIMIT = 256 * 1024
# Checks of this computer's own address never go through a proxy set for the internet.
_LOCAL = build_opener(ProxyHandler({}))
DATA_DIR = os.environ.get("DEJAVU_DATA_DIR") or os.path.join(HERE, "backend", "data")
sys.path.insert(0, os.path.join(HERE, "backend"))


def quiet_console(name):
    """No window: messages go to a log file. A paused window: messages never hold anything up."""
    try:
        import console
        console.ensure_streams(DATA_DIR, name)
        console.buffered()
        console.disable_quick_edit()
    except Exception as exc:          # an older backend/ without console.py still starts
        log(f"Console set-up skipped: {exc!r}")


def register_starters():
    """
    Point the deja-vu1:// link (the offline page's Start button) at this copy, and
    remove a start-with-this-computer entry an older version made. Runs at every
    start, so a moved folder or a new Python is picked up; a failure is only noted.
    """
    if os.environ.get("DEJAVU_NO_REGISTER") == "1":
        return
    try:
        import launch_link
        log(f"Start link deja-vu1:// registered at {launch_link.register()}")
    except Exception as exc:
        log(f"The deja-vu1:// start link couldn't be registered: {exc!r}")
    try:
        import autostart
        if autostart.retire():
            log("Removed the start-with-this-computer entry an older version made")
    except Exception as exc:
        log(f"Start with this computer couldn't be checked: {exc!r}")


def say(message):
    print(message, flush=True)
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
    """A dated line in <data>/logs/launcher.log, so what happened during an update can be read later."""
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
        pass                     # the log is a courtesy; it never stops the dashboard starting


def local(path, body=None, timeout=2.0):
    """One request to this computer's Deja Vu1: (status, bytes, milliseconds)."""
    started = time.monotonic()
    data = None if body is None else json.dumps(body).encode()
    request = Request(f"http://127.0.0.1:{PORT}{path}", data=data,
                      headers={"Content-Type": "application/json"} if data is not None else {})
    with _LOCAL.open(request, timeout=timeout) as response:
        return response.status, response.read(), round((time.monotonic() - started) * 1000)


def info(timeout=1.0):
    """
    Who answers on this port: version, launch id, process number. Asked of /api/app/alive, which does
    no work that can be slow; /api/app/info (older servers have no alive route) can wait for the
    Windows Task Scheduler or a busy lock, which made a healthy server look stuck.
    """
    for route in ("/api/app/alive", "/api/app/info"):
        try:
            return json.loads(local(route, timeout=timeout)[1])
        except HTTPError:
            continue                     # no such route here: an older server, ask the other one
        except (OSError, ValueError, AttributeError):
            return None
    return None


# ---- one launcher at a time ---------------------------------------------------
# Between two servers (an update restart takes a few seconds) nothing answers on the port. The
# 5-minute check, the wake check or a double-click arriving just then used to start a second launcher,
# which found the staged update and applied it too. A launcher now writes a note every few seconds;
# another one that sees a fresh note waits for the first one's server instead.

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
        pass                         # a note that can't be written never stops the dashboard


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
    """The version answering once the other launcher's server is up, or None if it never comes."""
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
    """Open the dashboard once it answers, not before: a tab or its own app window."""
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.2):
                pass
        except OSError:
            time.sleep(0.1)
            continue
        # Something answers on the port: open it only if it is Deja Vu1, never another program.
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


# ---- "ready and fully working" ----------------------------------------------

def port_holder():
    """Whether something other than Deja Vu1 holds the port (it accepts connections but isn't Deja Vu1)."""
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return True
    except OSError:
        return False


def ready_report():
    """
    The server's own report (POST /api/app/ready) plus what only an outside view
    can see: the address answers, the page and its main script load, and demo
    data comes back over HTTP. Works without the server too: then it says why.
    """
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
            fix = "Paste the update block below: it stops a stuck Deja Vu1 and starts a fresh one"
            rep = readiness.summarise([readiness._check("address", "Address", "bad", detail, fix)],
                                      PORT)
            rep["next"] = "repair"
            return rep
        detail = f"Nothing answers at {url}: Deja Vu1 isn't running ({getattr(exc, 'reason', exc)})"
        return readiness.summarise([
            readiness._check("address", "Address", "bad", detail,
                             "Start it with the block below or its double-click launcher")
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
                             "Paste the Repair block. It puts the app files back"))
    try:
        rep = json.loads(local("/api/app/ready", body={}, timeout=20)[1])
        checks = rep.get("checks") or []
    except HTTPError as exc:
        # 404: a version from before this check (an older copy, or one put back after a failed update).
        found = info() or {}
        checks = ([
            readiness._check(
                "program", "Program", "note", f"Version {found.get('version', '?')} answers. It is "
                "older than the full check, so only the address, page and demo data were checked",
                "Update it from Settings > Version & updates")
        ] if exc.code == 404 else [
            readiness._check("program", "Program", "bad", f"The ready check answered {exc.code}",
                             "Paste the Repair block, which also restarts it")
        ])
    except (OSError, ValueError) as exc:
        checks = [
            readiness._check("program", "Program", "bad", f"The ready check didn't answer: {exc}",
                             "Paste the Repair block, which also restarts it")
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
                             "Paste the Repair block"))
    return readiness.summarise(outside + checks, PORT)


def show_ready(report=None):
    import readiness
    try:
        report = report or ready_report()
    except Exception as exc:            # the check itself must never take the launcher down
        report = readiness.summarise([
            readiness._check("program", "Check", "bad", f"The check stopped: {exc!r}",
                             "Paste the Repair block")
        ], PORT)
    print(readiness.render(report), flush=True)
    log(report["headline"] + "".join(f" | {c['label']}: {c['detail']}" for c in report["checks"]
                                     if c["state"] != "ok"))
    return report


def check_only():
    sys.path.insert(0, os.path.join(HERE, "backend"))
    return 0 if show_ready()["ready"] else 1


# ---- the supervisor ------------------------------------------------------

def supervise(ensure=False):
    """
    Keep one server process; install only after that process has stopped.
    ensure=True (--ensure, the 5-minute check): start only when nothing answers
    and Deja Vu1 wasn't stopped on purpose, and say nothing otherwise.
    """
    quiet_console("launcher-output")
    if ensure:
        # Only an older version's start-up entry runs --ensure. Deja Vu1 no longer starts with the computer, so the
        # entry is removed and nothing starts.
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
        # A second launcher can't take the port; check and open the one that is running instead.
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
        # The launch id proves it is the process just started, also where Python
        # starts through a redirector and the process number differs.
        ours = found.get("launch_id") == proc.launch_id or found.get("server_pid") == proc.pid
        return ours and (expected is None or found.get("version") == expected)

    def healthy(expected):
        nonlocal child
        say(f"Starting version {expected}...")
        # A new app.py leaves the last line of a start-up error here, so the failure can be told in words.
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
                show_ready()
                watch_health(proc)
                return
            time.sleep(0.3)

    def watch_health(proc):
        """
        A server that is running but has stopped answering (stuck, or held up by
        something outside it) is restarted after about 2 minutes of silence.
        Each check waits up to 10 seconds, so a busy server isn't mistaken for a stuck one.
        """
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
            say("Installing the update. The dashboard is back in a moment"
                + ("." if os.environ.get("DEJAVU_BACKGROUND"
                                         ) else "; keep this window open (--foreground)."))
        try:
            result = app_updates.apply_pending(HERE, healthy)
        except Exception as exc:
            words = str(exc) if isinstance(exc, ValueError) else f"{type(exc).__name__}: {exc}"
            say(f"The update could not be finished: {words}")
            say("Deja Vu1 starts with the files it has. If something looks wrong, paste the update "
                "block (Settings > Version & updates, or the README) to put fresh app files in "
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
                # The server has said why in words. Exit quietly, so the Windows
                # launcher doesn't add its "needs Python" note to a port problem.
                log(f"Port {PORT} is in use by another program")
                show_port_in_use()
                return 0
            if code in (0, 75, -2, -15):
                # 0: stopped on purpose (Settings > Stop, Ctrl+C); 75: an update restart;
                # -2 / -15: interrupted or told to end by the system.
                if code != 75:
                    log(f"Stopped (exit code {code})")
                    return code
                log("Restarting for an update")
                continue
            # Anything else is a crash. Start it again, so the dashboard stays reachable,
            # unless it keeps failing (then the reason above is what to read).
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
                            "Paste the update block below. It puts fresh app files in place and "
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


# ---- running apart from this window -----------------------------------------

def start_in_background():
    """
    Start Deja Vu1 so it keeps running after this window closes, wait until it
    answers, show the ready check and open it. On Windows it runs without a console
    window (pythonw.exe when there is one, and a detached process either way); on
    macOS and Linux in a session of its own, so closing Terminal doesn't end it.
    The launcher it starts is the same one as always: it restarts the server after
    a crash and installs updates. Its output goes to <data>/logs/background.log.
    """
    quiet_console("background-start")
    os.environ["DEJAVU_BACKGROUND_PARENT"] = "1"
    try:
        import autostart
        # started by hand: an old "stopped on purpose" note no longer applies
        autostart.clear_stopped(DATA_DIR)
    except Exception as exc:
        log(f"Couldn't clear the stopped note: {exc!r}")
    running = already_running()
    if not running:
        folder = os.path.join(DATA_DIR, "logs")
        os.makedirs(folder, exist_ok=True)
        out_path = os.path.join(folder, "background.log")
        if os.path.exists(out_path) and os.path.getsize(out_path) > LOG_LIMIT:
            os.remove(out_path)
        env = dict(os.environ, DEJAVU_NO_BROWSER="1", DEJAVU_BACKGROUND="1")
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
                # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW: no console to close.
                kwargs["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000
            else:
                kwargs["start_new_session"] = True
            command = [python, os.path.join(HERE, "start.py"), "--foreground"]
            if os.name == "nt":
                try:
                    # Out of the window's job too, where it has one, so nothing that ends the
                    # window's processes together can end Deja Vu1 (CREATE_BREAKAWAY_FROM_JOB).
                    child = subprocess.Popen(
                        command, **dict(kwargs, creationflags=kwargs["creationflags"] | 0x01000000))
                except OSError:
                    # a job that forbids leaving it: start inside it
                    child = subprocess.Popen(command, **kwargs)
            else:
                child = subprocess.Popen(command, **kwargs)
        say("Starting Deja Vu1 in the background…")
        deadline = time.monotonic() + START_WAIT
        ended = None
        while time.monotonic() < deadline and not already_running():
            # The helper that starts the server quits by itself when it can't (the port is taken, say) and
            # writes why to the log. Waiting the whole START_WAIT for that would leave the window silent.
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
    else:
        print(f"Deja Vu1 {running} is already running at http://localhost:{PORT}.", flush=True)
    # Deja Vu1 never starts with the computer: nothing of it runs while nobody uses it. Older versions could, and
    # their entry is taken away here, once, whoever chose it.
    if os.environ.get("DEJAVU_NO_REGISTER") != "1":
        try:
            import autostart
            if autostart.status()["on"]:
                autostart.set_on(False)
                say("Deja Vu1 no longer starts with this computer or keeps running in the "
                    "background: the entry an older version made is removed.")
        except (OSError, ValueError, KeyError) as exc:
            log(f"Starting with this computer couldn't be checked: {exc!r}")
    show_ready()
    if os.environ.get("DEJAVU_NO_BROWSER") != "1":
        open_when_ready()
    n = idle_minutes()
    say(f"You can close this window. Deja Vu1 stops by itself {n} minute{'' if n == '1' else 's'} "
        "after its last page closes, unless a print, a slice or a download is still under way. To "
        f"start it again, open http://localhost:{PORT} or the installed app and press Start, or "
        "double-click the launcher."
        )
    return 0


def idle_minutes():
    try:
        import idle_stop
        return f"{idle_stop.minutes():g}"
    except Exception:              # noqa: BLE001 - an older backend/ without idle_stop.py
        return "5"


def show_port_in_use():
    import readiness
    windows = os.name == "nt"
    other = "$env:PORT=8001; py -3 start.py" if windows else "PORT=8001 python3 start.py"
    show_ready(dict(readiness.summarise([readiness._check(
        "address", "Address", "bad", f"Port {PORT} is already used by another program",
        f"Close that program and start Deja Vu1 again, or use another port: {other}, "
        "then open http://localhost:8001")], PORT), next=None))


def main(args):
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
    if "--from-link" in args:
        # the offline page that asked goes back to the dashboard itself
        os.environ["DEJAVU_NO_BROWSER"] = "1"
        log("Started from the deja-vu1:// link on the offline page")
        return start_in_background()
    if "--ensure" in args:
        return supervise(ensure=True)
    if "--foreground" in args:
        return supervise()
    # Every other way in (the double-click launchers, the paste blocks, --background):
    # Deja Vu1 runs apart from this window, so closing the window never stops it.
    return start_in_background()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        try:
            import autostart
            autostart.mark_stopped(DATA_DIR)    # Ctrl+C is a stop on purpose, like Settings > Stop
        except Exception:
            pass
        print("Stopped.")

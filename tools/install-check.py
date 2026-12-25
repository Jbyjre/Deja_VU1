"""Installs Deja Vu1 the way a new person does, with this checkout as the
download, and checks that it works. GitHub runs it on Windows, macOS and Linux.

    python3 tools/install-check.py            in a temporary home folder (Mac, Linux)
    python tools/install-check.py --really    in this account's own folders (Windows)

Each step prints one line. On Windows the installer finds Documents and the
Start menu through the account itself, so a check there leaves a real copy
behind: use it on a throwaway computer.
"""
import argparse
import functools
import http.server
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
READY = "ready and fully working"
failed = []
last = time.monotonic()


def check(ok, words, detail=""):
    global last
    took, last = time.monotonic() - last, time.monotonic()
    print(("ok    " if ok else "FAIL  ") + words + (f" ({took:.0f} s)" if took > 1 else ""),
          flush=True)
    if not ok:
        failed.append(words)
        print("      " + str(detail)[-3500:].replace("\n", "\n      "), flush=True)
    return ok


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    server_bind = socketserver.TCPServer.server_bind    # without the slow name lookup


def serve(folder, port=0):
    server = Server(
        ("127.0.0.1", port), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def ask(path, port=8000, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data,
                                     headers={"Content-Type": "application/json"})
    with LOCAL.open(request, timeout=10) as reply:
        return json.loads(reply.read())


def info(port=8000):
    try:
        return ask("/api/app/info", port)
    except (OSError, ValueError):
        return {}


def stop(port=8000):
    try:
        ask("/api/app/stop", port, {})
    except (OSError, ValueError):
        return
    for _ in range(40):
        try:
            socket.create_connection(("127.0.0.1", port), 0.5).close()
        except OSError:
            return
        time.sleep(0.25)


class Person:
    """Somebody with a new computer: pastes the line, double-clicks files."""

    def __init__(self, work, really):
        self.really = really
        self.home = Path.home() if really else work / "home"
        (self.home / "Documents").mkdir(parents=True, exist_ok=True)
        self.site = serve(ROOT / "frontend").server_address[1]
        self.zip = work / "app.zip"
        subprocess.run([sys.executable, str(ROOT / "tools" / "package-update.py"), str(self.zip)],
                       check=True, stdout=subprocess.DEVNULL)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("DEJAVU_", "PYTHON")) and k != "PORT"}
        self.env.update(HOME=str(self.home), DEJAVU_ZIP=str(self.zip), DEJAVU_NO_BROWSER="1",
                        PYTHONIOENCODING="utf-8")

    def run(self, command, **env):
        """(exit code, what the window showed). The text goes through a file:
        with a pipe, the wait would last until the started app stops."""
        with tempfile.TemporaryFile() as out:
            code = subprocess.run(command, env={**self.env, **env}, stdin=subprocess.DEVNULL,
                                  stdout=out, stderr=subprocess.STDOUT, timeout=420).returncode
            out.seek(0)
            return code, out.read().decode("utf-8", "replace")

    def paste(self, shell="powershell", **env):
        if WINDOWS:
            line = f"irm http://127.0.0.1:{self.site}/install.ps1 | iex; exit $LASTEXITCODE"
            return self.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", line],
                            **env)
        line = f"curl -fsSL http://127.0.0.1:{self.site}/install.sh | sh"
        return self.run(["/bin/sh", "-c", line], NO_PROXY="127.0.0.1", **env)

    def folder(self):
        places = [self.home / "Documents" / "Deja_VU1", self.home / "Deja_VU1"]
        return next((p for p in places if (p / "start.py").is_file()), places[0])

    def double_click(self, **env):
        folder = self.folder()
        if WINDOWS:
            return self.run(["cmd", "/c", str(folder / "start-windows.bat")], **env)
        name = "start-mac.command" if MAC else "start-linux.sh"
        return self.run([str(folder / name)], **env)


def without_python(work):
    """Settings under which start-windows.bat finds no Python."""
    empty = work / "empty"
    empty.mkdir(exist_ok=True)
    system = os.environ["SystemRoot"]
    return {"PATH": f"{system}\\System32;{system}\\System32\\WindowsPowerShell\\v1.0",
            "ProgramFiles": str(empty)}


def icon(person):
    if WINDOWS:
        place = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Deja Vu1.lnk"
        script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut('" + str(place) + "');"
                  "$s.TargetPath + ' ' + $s.Arguments")
        shown = person.run(["powershell", "-NoProfile", "-Command", script])[1]
        return place, "start.py" in shown and "pythonw.exe" in shown, shown
    if MAC:
        place = next((p for p in (person.home / "Applications/Deja Vu1.app",
                                  Path("/Applications/Deja Vu1.app")) if p.exists()),
                     person.home / "Applications/Deja Vu1.app")
        code, shown = person.run(["plutil", "-lint", str(place / "Contents/Info.plist")])
        return place, code == 0, shown
    place = person.home / ".local/share/applications/deja-vu1.desktop"
    return place, place.is_file() and "--icon" in place.read_text(), ""


def open_icon(person, place):
    if WINDOWS:
        return person.run(["cmd", "/c", "start", "", "/wait", str(place)])
    if MAC and person.really:
        # Right after quitting, macOS opens nothing for a second (error -600).
        for _ in range(3):
            code, said = person.run(["open", str(place)])
            if code == 0:
                break
            time.sleep(1)
        return code, said
    if MAC:
        start = person.home / "Library/Application Support/Deja Vu1/start.sh"
        return person.run(["/bin/sh", str(start), "--icon"])
    line = next(x for x in place.read_text().splitlines() if x.startswith("Exec="))
    return person.run(["/bin/sh", "-c", line[5:]])


def wait_for(answer, seconds=30):
    for _ in range(seconds * 2):
        if answer():
            return True
        time.sleep(0.5)
    return False


def picture(name):
    """The whole screen, where DEJAVU_SHOTS names a folder for it."""
    if os.environ.get("DEJAVU_SHOTS"):
        subprocess.run(["screencapture", "-x", f"{os.environ['DEJAVU_SHOTS']}/{name}.png"])


def press(button, process="UserNotificationCenter"):
    """Press a button in a window of macOS. Works where this program may
    control the Mac, as on GitHub's."""
    script = (f'tell application "System Events" to tell process "{process}" to click button '
              f'"{button}" of window 1')
    return subprocess.run(["osascript", "-e", script], capture_output=True).returncode == 0


def mac_app(person, place, version):
    """What only a Mac does: the app in the Dock, macOS's question about the
    network, quitting. Deja Vu1 runs when this begins."""
    def alive():
        try:
            return ask("/api/app/alive")
        except (OSError, ValueError):
            return {}

    def blocked():
        return ask("/api/printers/network")["blocked"]

    def printer():
        return ask("/api/printers/test", body={"moonraker_url": f"{network}.77:7125"})["error"]

    check(alive().get("started_by") == "mac-app", "The pasted line starts it as an app of its own",
          alive())
    picture("running")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        network = s.getsockname()[0].rsplit(".", 1)[0]
    if int(platform.mac_ver()[0].split(".")[0]) >= 15:
        check(blocked(), "macOS keeps it off the network until somebody presses Allow")
        time.sleep(2)
        picture("question")
        said = printer()
        check("switch on Deja Vu1" in said, "A printer's address then says which switch it is", said)
        check(wait_for(lambda: press("Allow"), 10) and wait_for(lambda: not blocked(), 10),
              "Pressing Allow lets it onto the network at once")
        said = printer()
        check("No answer" in said, "Then an address without a printer says that", said)
    check(ask("/api/printers/discover", body={}).get("printers") == [], "The search runs")

    subprocess.run(["osascript", "-e", 'tell application "Deja Vu1" to quit'], timeout=60)
    check(wait_for(lambda: not alive(), 20), "Quitting the app stops Deja Vu1")
    subprocess.run(["open", str(place)])
    check(wait_for(alive) and not blocked(), "The icon starts it again and macOS doesn't ask again")
    program = str(place / "Contents/MacOS/deja-vu1")
    subprocess.run(["pkill", "-9", "-f", program])
    check(wait_for(lambda: not alive(), 20), "Forcing the app to quit leaves nothing running")
    subprocess.run(["open", "deja-vu1://start"])
    check(wait_for(alive) and not blocked(), "The offline page's Start link starts it")

    folder = person.folder()
    moved = folder.with_name("Deja moved")
    stop()
    time.sleep(3)
    folder.rename(moved)
    subprocess.run(["open", str(place)])
    time.sleep(4)
    picture("folder-gone")
    check(press("Close", "deja-vu1") or press("Close", "Deja Vu1"),
          "Without its folder the app says so and how to repair it")
    moved.rename(folder)
    time.sleep(2)
    person.paste()
    check(alive().get("version") == version, "The pasted line starts it once more")


def other_letters(person, work, version):
    """An account whose name has other letters and a space, with no Python."""
    home = work / "J\u00fcrgen \u5c71\u7530"
    (home / "Temp").mkdir(parents=True)
    env = {"DEJAVU_HOME": str(home / "Deja_VU1"), "DEJAVU_OWN_PYTHON": "1"}
    if WINDOWS:
        env.update(LOCALAPPDATA=str(home), TEMP=str(home / "Temp"), TMP=str(home / "Temp"))
    else:
        env.update(HOME=str(home), TMPDIR=str(home / "Temp"))
    code, said = person.paste(**env)
    check(code == 0 and "just for Deja Vu1" in said and READY in said and info(),
          "It installs for an account name with other letters", said)
    stop()
    starter = "start-windows.bat" if WINDOWS else "start-mac.command" if MAC else "start-linux.sh"
    command = [str(home / "Deja_VU1" / starter)]
    if WINDOWS:
        command = ["cmd", "/c"] + command
        env.update(without_python(work))
    code, said = person.run(command, **env)
    check(info().get("version") == version, "Its double-click file starts it too", said)
    stop()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--really", action="store_true", help="use this account's own folders")
    args = ap.parse_args()
    if WINDOWS and not args.really:
        ap.error("on Windows this installs into the account itself: add --really")
    if info():
        ap.error("a Deja Vu1 already runs on port 8000; stop it first")
    work = Path(tempfile.mkdtemp(prefix="dejavu1-install-"))
    version = (ROOT / "VERSION").read_text().strip()
    person = Person(work, args.really)
    try:
        code, said = person.paste()
        folder = person.folder()
        check(code == 0 and READY in said, "The pasted line installs it", said)
        check(info().get("version") == version, f"Version {version} answers", said)

        place, good, shown = icon(person)
        for _ in range(40):                       # made on a thread while it starts
            if good:
                break
            time.sleep(0.5)
            place, good, shown = icon(person)
        check(good, f"There is an icon to open it again: {place}", shown)
        if MAC and args.really:
            mac_app(person, place, version)

        (folder / "backend/data/mine.json").write_text("{}")
        (folder / "frontend/app.js").write_text("broken")
        code, said = person.paste()
        check(code == 0 and "Updating" in said and READY in said and info().get("version") == version,
              "The same line repairs a running copy", said)
        check((folder / "frontend/app.js").read_text(encoding="utf-8") != "broken",
              "A broken app file is replaced")
        check((folder / "backend/data/mine.json").is_file(), "Saved data stays")
        stop()

        code, said = person.double_click()
        check(READY in said and info().get("version") == version,
              "The double-click file starts it", said)
        stop()
        code, said = open_icon(person, place)
        for _ in range(60):
            if info():
                break
            time.sleep(0.5)
        check(info().get("version") == version, "The icon starts it", said)
        stop()

        other = serve(work, 8000)
        code, said = person.paste()
        check(code == 0 and READY in said and info(8001).get("version") == version,
              "With another program on port 8000 it uses 8001", said)
        stop(8001)
        other.shutdown()
        other.server_close()
        (folder / "backend/data/port.txt").unlink()

        code, said = person.paste(DEJAVU_ZIP="http://127.0.0.1:9/none.zip")
        check(code == 0 and info().get("version") == version,
              "Without a connection the copy that is there starts", said)
        stop()
        bad = work / "bad.zip"
        bad.write_text("not a zip")
        code, said = person.paste(DEJAVU_ZIP=str(bad))
        check(code != 0 and (folder / "start.py").is_file() and not info(),
              "A damaged download changes nothing and says so", said)

        code, said = person.paste(DEJAVU_OWN_PYTHON="1")
        check(code == 0 and "just for Deja Vu1" in said and READY in said and info(),
              "Without Python it gets its own", said)
        own = json.loads((folder / "backend/data/start-icon.json").read_text())["python"]
        check(own != sys.executable and "deja" in own.lower(), f"It runs on {own}")
        code, said = person.run([own, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import "
                                 "start; start.find_certificates(); import urllib.request as u; "
                                 "print(u.urlopen('https://www.python.org/', timeout=30).status)",
                                 str(folder)])
        check("200" in said, "That Python opens a website over https", said)
        stop()
        if WINDOWS:
            code, said = person.double_click(**without_python(work))
            check(info().get("version") == version, "start-windows.bat works without Python", said)
            stop()
            shutil.rmtree(Path(own).parent)
            code, said = person.double_click(**without_python(work))
            check(info().get("version") == version, "start-windows.bat gets Python by itself", said)
            stop()
            code, said = person.paste(shell="pwsh")
            check(code == 0 and info().get("version") == version, "PowerShell 7 works too", said)
            stop()
        else:
            code, said = person.double_click(DEJAVU_OWN_PYTHON="1")
            check(info().get("version") == version, "The double-click file works without Python",
                  said)
            stop()

        code, said = person.paste(DEJAVU_ZIP="", DEJAVU_NO_START="1")
        check(code == 0 and "couldn't" not in said, "The newest release downloads and its "
              "checksum matches", said)
        other_letters(person, work, version)
    finally:
        for port in (8000, 8001):
            stop(port)
        notes = person.folder() / "backend/data/logs/background.log"
        if notes.is_file():
            for line in notes.read_text(encoding="utf-8", errors="replace").splitlines():
                if "check took" in line:
                    print("      " + line)
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(failed)} failed" if failed else "Everything works")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

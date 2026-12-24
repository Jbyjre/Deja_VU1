#!/usr/bin/env python3
"""
The "reading changes nothing" audit.

A web page you visit can make your browser ask this dashboard for an address (an image tag is enough). The Origin check only
covers POST, so the promise is that no GET route changes anything you set. This tool proves it: it starts the real server in a
clean process with its own empty data folder, asks every GET route once to warm up (a first read may create a file holding the
defaults) and then asks all of them again. The second round must change no file.

    python3 tools/security-audit.py            a short report, exit 1 when the second round changed anything
    python3 tools/security-audit.py --json     the same as JSON (tests/test_security.py reads this)

The first round's writes are listed too: each is a file created with its defaults the first time it is read, or Tester mode's own
record. None of them takes a value from the caller.
"""
import json
import os
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp(prefix="dejavu-audit-")
os.environ["DEJAVU_DATA_DIR"] = DATA
os.environ["DEJAVU_NO_BROWSER"] = "1"
os.environ["DEJAVU_TESTER"] = "0"          # the tester's own record is not what is being audited
sys.path.insert(0, os.path.join(ROOT, "backend"))

import app as dv  # noqa: E402

# Direct routes in app_get.py that are not in the two tables.
DIRECT = [
    "/api/connection", "/api/modules", "/api/pairing/devices", "/api/pairing/status",
    "/api/security", "/api/files/thumb?name=none.stl", "/api/camera/snapshot", "/api/models/inbox",
    "/api/sandbox", "/api/demo/status", "/api/app/alive", "/api/backup", "/api/health",
    "/api/files/raw?name=none.gcode", "/api/share", "/s/" + "a" * 32
]


def snapshot():
    out = {}
    for folder, _, names in os.walk(DATA):
        for name in names:
            path = os.path.join(folder, name)
            try:
                info = os.stat(path)
                out[os.path.relpath(path, DATA).replace(os.sep,
                                                        "/")] = (info.st_size, info.st_mtime_ns)
            except OSError:
                pass
    return out


def sweep(port, paths, pause):
    changed = {}
    for path in paths:
        before = snapshot()
        request = Request(f"http://127.0.0.1:{port}{path}", headers={"Host": f"localhost:{port}"})
        try:
            with urlopen(request, timeout=20) as reply:
                reply.read(2_000_000)
        except (HTTPError, OSError):
            pass
        time.sleep(pause)
        after = snapshot()
        names = sorted(k for k in after
                       if before.get(k) != after[k] and not k.startswith("tester/"))
        if names:
            changed[path] = names
    return changed


def main():
    as_json = "--json" in sys.argv
    server = dv.DejaVuServer(("127.0.0.1", 0), dv.DejaVuHandler)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    paths = [r + "?demo=1"
             for r in sorted(set(list(dv._APP_ROUTES) + list(dv._DATA_ROUTES)))] + DIRECT
    time.sleep(1.5)                        # let start-up writes settle
    first = sweep(port, paths, 0.1)
    second = sweep(port, paths, 0.1)
    server.shutdown()
    result = {"routes": len(paths), "first_round": first, "second_round": second}
    if as_json:
        print(json.dumps(result))
    else:
        print(f"{len(paths)} GET routes asked twice, in a clean data folder")
        print(
            f"First round created or changed files on {len(first)} routes (defaults written on "
            "first read):"
        )
        for path, names in first.items():
            print(f"  {path}: {', '.join(names)}")
        print(f"Second round changed files on {len(second)} routes"
              + (":" if second else ". Reading changes nothing."))
        for path, names in second.items():
            print(f"  {path}: {', '.join(names)}")
    # os._exit skips the flush a normal exit does: the result line was lost when output went to a
    # pipe
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1 if second else 0)


if __name__ == "__main__":
    main()

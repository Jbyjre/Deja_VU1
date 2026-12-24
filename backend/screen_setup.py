"""
The Printer screen place: puts Deja Vu1's screen on a Snapmaker U1 from this computer, one plain step at a time.

What the page asks for, and what answers it:
  status(address)        live checks that need no password: the printer answers (Moonraker, port 7125), Root Access is on
                         (the printer's SSH, port 22, answers), this copy has the screen files, this computer has ssh,
                         and what the last run found on that printer. Changes nothing.
  start(address, mode, password)
                         runs one step on the printer in the background: check (changes nothing), try (until the next
                         restart), keep (after every restart), off (Snapmaker's screen for good) or remove.
  job()                  where that step is: a stage, a percentage from real figures (bytes sent, steps the printer
                         reported), the printer's own lines and, at the end, what happened in words.
  forget_key(address)    after a firmware update the printer's key changes; this forgets the old one from our own list.

The password is typed on the page, kept only in this process's memory for the one run and handed to the computer's own
ssh program through SSH_ASKPASS: a small helper that ssh starts prints it. It is never written to a file, a log, the job
or a reply. When this computer's ssh never asks the helper (an old or unusual ssh), the job says so and the page offers
the terminal window from on_printer.open_installer instead.
"""

import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import on_printer
import storage

MODES = ("check", "try", "keep", "off", "remove")
MOONRAKER_PORT = 7125
SSH_PORT = 22
# Deja Vu1's own page on the printer (phone-page.sh), when it was put there
PHONE_PORT = 8000
PORTS = (MOONRAKER_PORT, SSH_PORT, PHONE_PORT)
CHUNK = 64 * 1024
SLACK = 256 * 1024                     # what a pipe and ssh can hold before the printer lets it in
RUN_TIMEOUT_S = 600
KEYS_PATH = os.path.join(storage.DATA_DIR, "printer-screen-keys")
STATE_PATH = os.path.join(storage.DATA_DIR, "printer-screen.json")
NO_SSH = (
    "This computer has no ssh program. On Windows open Settings > System > "
    "Optional features, press View features or Add a feature, and add OpenSSH Client. macOS and "
    "Linux have it already.")

_lock = threading.Lock()
_job = None
_count = 0

HELPER = r'''import os, sys
mark = os.environ.get("DEJAVU_ASK_MARK")
words = " ".join(sys.argv[1:]).replace("\n", " ")
if mark:
    with open(mark, "a") as fh:
        fh.write(words[:200] + "\n")
if "yes/no" in words or "fingerprint" in words.lower():
    sys.stdout.write("no\n")          # a printer key is never confirmed this way
else:
    sys.stdout.write(os.environ.get("DEJAVU_SSH_PW", "") + "\n")
'''


def _ssh_program():
    return os.environ.get("DEJAVU_SSH_PROGRAM") or shutil.which("ssh")


def ssh_version(program=None, run=subprocess.run):
    """The ssh program's version as (major, minor), or None when it can't be read."""
    program = program or _ssh_program()
    if not program:
        return None
    try:
        done = run([program, "-V"], capture_output=True, timeout=10, universal_newlines=True)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"OpenSSH[_A-Za-z]*_(\d+)\.(\d+)", (done.stderr or "") + (done.stdout or ""))
    return (int(found.group(1)), int(found.group(2))) if found else None


def probe(address, port, timeout=1.5):
    """Does something on the printer answer on this port? Opens a connection and closes it; sends nothing."""
    try:
        conn = socket.create_connection((address, port), timeout)
        conn.close()
        return True
    except (OSError, ValueError):
        return False


PROBE_FRESH_S = 5.0     # a port check this recent is answered from memory
PROBE_KEEP_S = 60.0     # an older one is still shown while a new check runs in the background
_probes = {}            # (address, port) -> [checked_at, answered, checking]
_probes_lock = threading.Lock()


def _probed(address, port):
    """The port check for the page, without holding up its answer. The page asks every few seconds; a printer port
    that drops the connection instead of refusing it took the whole 1.5 s timeout each time (a tester's report showed
    every answer of this route at about 1.5 s), so a recent answer is reused and an older one is checked again in the
    background. Only the first check for an address waits."""
    key = (address, port)
    now = time.monotonic()
    with _probes_lock:
        seen = _probes.get(key)
        if seen and now - seen[0] < PROBE_FRESH_S:
            return seen[1]
        if seen and now - seen[0] < PROBE_KEEP_S:
            if not seen[2]:
                seen[2] = True
                threading.Thread(target=_probe_again, args=(address, port), daemon=True).start()
            return seen[1]
    answered = probe(address, port)
    with _probes_lock:
        _probes[key] = [time.monotonic(), answered, False]
    return answered


def _probe_again(address, port):
    answered = probe(address, port)
    with _probes_lock:
        _probes[(address, port)] = [time.monotonic(), answered, False]


def forget_probes():
    """After the screen was put on or taken off, the next status checks the ports afresh."""
    with _probes_lock:
        _probes.clear()


def _valid(address):
    try:
        return on_printer.load_installer().valid_address(address)
    except ValueError:
        return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9.:-]{0,250}$", address or ""))


def _load_state():
    data = storage.load_json(STATE_PATH, {})
    return data if isinstance(data, dict) else {}


def _remember(address, facts):
    with _lock:
        data = _load_state()
        entry = dict(data.get(address) or {})
        entry.update(facts)
        entry["at"] = int(time.time())
        data[address] = entry
        storage.save_json(STATE_PATH, data)


def status(address="", ports=PORTS):
    """Everything the page shows before a password is typed. Never changes anything on the printer or here.
    `phone_page` says whether Deja Vu1's own page answers on the printer: it starts with the screen after a restart, so
    it is the live sign that Deja Vu1 is running there now (None when the third port was not asked)."""
    info = on_printer.install_info()
    address = str(address or "").strip() or info.get("address") or ""
    answer = {"on_printer": info.get("on_printer", False), "files": on_printer.files_present(),
              "ssh": bool(_ssh_program()), "address": address, "known": bool(info.get("address")),
              "job": job()}
    if address and _valid(address):
        found = {}
        probes = [
            threading.Thread(target=lambda p=p: found.__setitem__(p, _probed(address, p)))
            for p in ports
        ]
        for t in probes:
            t.start()
        for t in probes:
            t.join(3)
        answer["printer"] = bool(found.get(ports[0]))
        answer["root_access"] = bool(found.get(ports[1]))
        answer["phone_page"] = bool(found.get(ports[2])) if len(ports) > 2 else None
        answer["last"] = _load_state().get(address)
    elif address:
        answer["bad_address"] = True
    return answer


def job():
    """The running or last step, without anything secret. None before the first one."""
    with _lock:
        if _job is None:
            return None
        return {
            k: (list(v) if isinstance(v, list) else v)
            for k, v in _job.items()
            if not k.startswith("_")
        }


def forget_key(address):
    """Drop the printer's old key from Deja Vu1's own list (not the person's), so its new one is taken next time."""
    address = str(address or "").strip()
    if not _valid(address):
        raise ValueError("Type the printer's IP address, such as 192.168.1.60")
    try:
        with open(KEYS_PATH, encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return {"forgotten": 0}
    names = {address, "[%s]:22" % address}
    keep = [line for line in lines if not (line.split(" ", 1)[0].split(",") and
                                           names & set(line.split(" ", 1)[0].split(",")))]
    with open(KEYS_PATH, "w", encoding="utf-8") as fh:
        fh.writelines(keep)
    return {"forgotten": len(lines) - len(keep)}


def _helper(folder):
    """The askpass helper, ready for ssh to start: its command and the file it marks when ssh asked it."""
    script = os.path.join(folder, "ask.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(HELPER)
    python = on_printer._python()
    if sys.platform.startswith("win"):
        return '"%s" "%s"' % (python, script)
    wrapper = os.path.join(folder, "ask")
    with open(wrapper, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\nexec %s %s \"$@\"\n" % (shlex.quote(python), shlex.quote(script)))
    os.chmod(wrapper, 0o700)
    return wrapper


_VERSIONS = {}


def ssh_name(program, run=subprocess.run):
    """This computer's ssh program in its own words ("OpenSSH_for_Windows_9.5p1, LibreSSL 3.8.2"), or "" if it doesn't
    say. Shown when a step fails, so a report says which ssh refused the password."""
    if not program:
        return ""
    if program not in _VERSIONS:
        words = ""
        try:
            options = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} \
                if sys.platform.startswith("win") else {}
            done = run([program, "-V"],
                       stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE,
                       timeout=5,
                       **options)
            text = (done.stderr or b"") + (done.stdout or b"")
            first = text.decode("utf-8", "replace").strip().splitlines()[:1]
            if first and re.match(r"^(OpenSSH|Dropbear|PuTTY|plink)", first[0], re.I):
                words = first[0][:120]
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        _VERSIONS[program] = words
    return _VERSIONS[program]


def ssh_args(program, address):
    return [
        program, "-T", "-o", "StrictHostKeyChecking=accept-new", "-o",
        "UserKnownHostsFile=%s" % KEYS_PATH, "-o", "ConnectTimeout=10", "-o",
        "ServerAliveInterval=15", "-o", "PubkeyAuthentication=no", "-o",
        "PreferredAuthentications=password,keyboard-interactive", "-o", "NumberOfPasswordPrompts=1",
        "root@%s" % address
    ]


def start(address, mode, password, phone=True, popen=subprocess.Popen):
    """Start one step on the printer in the background. Returns the job as the page sees it."""
    global _job, _count
    address = str(address or "").strip()
    if on_printer.active():
        raise ValueError("Deja Vu1 is already running on this printer.")
    if mode not in MODES:
        raise ValueError("Pick check, try, keep, off or remove")
    installer = on_printer.load_installer()
    if not installer.valid_address(address):
        raise ValueError("Type the printer's IP address, such as 192.168.1.60")
    if not isinstance(password, str) or not password or len(password) > 200 or "\n" in password:
        raise ValueError("Type the printer's root password. Snapmaker's standard one is snapmaker.")
    program = _ssh_program()
    if not program:
        raise ValueError(NO_SSH)
    with _lock:
        if _job is not None and _job["state"] == "running":
            raise ValueError("A step is already running on the printer. Wait for it to finish.")
        _count += 1
        _job = {
            "id": _count, "mode": mode, "address": address, "state": "running",
            "stage": "connecting", "percent": 0, "sent": 0, "total": 0, "ok": [], "problems": [],
            "notes": [], "lines": [], "now": "", "after": "", "running": False, "result": "",
            "reason": "", "message": "", "phone": bool(phone), "started": int(time.time())
        }
        current = _job
    threading.Thread(target=_run,
                     args=(current, installer, program, password, phone, popen),
                     daemon=True).start()
    return job()


def _set(current, **facts):
    with _lock:
        current.update(facts)


def _line(current, text):
    text = text.rstrip()
    if not text:
        return
    with _lock:
        # the printer is talking, so it let ssh in and has the bytes
        if current["percent"] < 72:
            current["percent"], current["stage"] = 72, "printer"
        if len(current["lines"]) < 120:
            current["lines"].append(text[:300])
        word, _, rest = text.strip().partition(" ")
        rest = rest.strip()
        if text.startswith("  ok "):
            current["ok"].append(rest)
        elif text.startswith("  NO "):
            current["problems"].append(rest)
        elif text.startswith("  note "):
            current["notes"].append(rest)
        elif text.startswith("  step "):
            current["stage"] = rest
            current["percent"] = max(current["percent"],
                                     {"checks": 74, "starting": 80, "waiting": 84}.get(rest, 0))
        elif text.startswith("Right now:"):
            current["now"] = text[len("Right now:"):].strip()
        elif text.startswith("After a restart:"):
            current["after"] = text[len("After a restart:"):].strip()
        elif text.startswith("Checked: Deja Vu1's screen is drawing"):
            current["running"] = True


def _reason(err, asked, code):
    if "REMOTE HOST IDENTIFICATION HAS CHANGED" in err or "Host key verification failed" in err:
        return "printer_key"
    if "Permission denied" in err or "Too many authentication failures" in err:
        return "wrong_password" if asked else "no_askpass"
    if "Connection refused" in err:
        return "root_access_off"
    if re.search(
            r"timed out|No route to host|Network is unreachable|Could not resolve|Name or service not known",
            err):
        return "unreachable"
    return "ssh_failed" if code == 255 else "printer_said"


MESSAGES = {
    "printer_key": "The printer's key changed, which happens after a firmware update. Press Trust "
    "the printer's new key and try again.",
    "wrong_password": "The printer didn't take that password. Snapmaker's standard one is "
    "snapmaker, unless you changed it.",
    "no_askpass": "This computer's ssh program didn't take the password from Deja Vu1. Press Use a "
    "terminal window: when it asks for the password, type snapmaker (Snapmaker's "
    "standard one) and press Enter.",
    "root_access_off": "The printer refused the connection, so Root Access is off. Switch it on on "
    "the printer and try again.",
    "unreachable": "The printer didn't answer. Check that it is on, on the same Wi-Fi, and that the "
                   "address is right.",
    "ssh_failed": "ssh couldn't finish the connection. The printer's own words are below.",
    "screen_failed": "Deja Vu1's screen didn't start, so Snapmaker's screen is back on the printer. "
                     "The printer's words are below.",
    "not_ready": "The printer isn't ready for Deja Vu1's screen yet. Each line marked as a problem "
    "below says why. Nothing was changed.",
    "printer_said": "That step didn't finish. The printer's own words are below.",
    "timeout": "The printer didn't finish within ten minutes, so Deja Vu1 stopped waiting.",
}
DONE = {
    "check": "The printer is ready for Deja Vu1's screen. Nothing was changed.",
    "try": "Deja Vu1's screen is on the printer now. A restart brings Snapmaker's screen back.",
    "keep": "Deja Vu1's screen is on the printer and starts again after every restart, until a "
            "firmware update.",
    "off": "Snapmaker's screen is back, after restarts too. Deja Vu1's files stay on the printer "
           "for next time.",
    "remove": "Deja Vu1 is off the printer and Snapmaker's screen is back.",
}


def _run(current, installer, program, password, phone, popen):
    folder = tempfile.mkdtemp(prefix="dejavu1-ask-")
    mark = os.path.join(folder, "asked")
    code, err = None, ""
    try:
        mode = current["mode"]
        if mode == "check":
            with open(installer.INSTALL_SCRIPT, "rb") as fh:
                payload = fh.read()
        elif mode in ("try", "keep"):
            payload, _count_files = installer.build_archive()
        else:
            payload = b""
        _set(current, total=len(payload), percent=2)
        env = dict(os.environ,
                   SSH_ASKPASS=_helper(folder),
                   SSH_ASKPASS_REQUIRE="force",
                   DISPLAY=os.environ.get("DISPLAY") or ":0",
                   DEJAVU_SSH_PW=password,
                   DEJAVU_ASK_MARK=mark)
        options = {"cwd": installer.ROOT}
        if sys.platform.startswith("win"):
            options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        else:
            # no terminal to ask on, so ssh asks the helper
            options["start_new_session"] = True
        proc = popen(ssh_args(program, current["address"])
                     + [installer.remote_command(mode, phone)],
                     stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE,
                     env=env,
                     **options)
        del env
        errors = []

        def read_out():
            for raw in iter(proc.stdout.readline, b""):
                _line(current, raw.decode("utf-8", "replace"))

        def read_err():
            for raw in iter(proc.stderr.readline, b""):
                errors.append(raw.decode("utf-8", "replace")[:300])

        readers = [
            threading.Thread(target=read_out, daemon=True),
            threading.Thread(target=read_err, daemon=True)
        ]
        for t in readers:
            t.start()
        try:
            # ssh reads what it sends only once the printer let it in. The first SLACK bytes fit in the pipe before
            # that, so the bar moves only for bytes past them, and the printer's first line moves it on (_line).
            total = len(payload)
            for at in range(0, total, CHUNK):
                proc.stdin.write(payload[at:at + CHUNK])
                sent = min(total, at + CHUNK)
                if sent > SLACK:
                    _set(current,
                         stage="sending",
                         sent=sent,
                         percent=5 + int(65 * (sent - SLACK) / (total - SLACK)))
                else:
                    _set(current, sent=sent, percent=5)
            proc.stdin.close()
        except (OSError, ValueError):
            pass                                          # ssh stopped early; its own words say why
        try:
            code = proc.wait(timeout=RUN_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            code = "timeout"
        for t in readers:
            t.join(5)
        for pipe in (proc.stdout, proc.stderr):
            try:
                pipe.close()
            except (OSError, AttributeError):
                pass
        err = "".join(errors)
    except (OSError, ValueError) as exc:
        err, code = str(exc), "error"
    finally:
        password = None
        asked = os.path.exists(mark) and os.path.getsize(mark) > 0
        shutil.rmtree(folder, ignore_errors=True)
    _finish(current, code, err, asked)


def _finish(current, code, err, asked):
    mode = current["mode"]
    if code == 0:
        result, reason, message = "ok", "", DONE[mode]
    elif code == "timeout":
        result, reason, message = "failed", "timeout", MESSAGES["timeout"]
    elif code == "error":
        result, reason, message = (
            "failed",
            "ssh_failed",
            "ssh couldn't start: %s" % err.strip()[:200],
        )
    else:
        reason = _reason(err, asked, code)
        if reason == "printer_said":
            if current["problems"]:
                reason = "not_ready"
            elif any("didn't start" in line for line in current["lines"]):
                reason = "screen_failed"
        result, message = "failed", MESSAGES[reason]
    tail = [
        line.strip()
        for line in err.splitlines()
        if line.strip() and "Permanently added" not in line
    ][-4:]
    asks = result != "ok" and reason in ("no_askpass", "wrong_password", "ssh_failed")
    version = ssh_name(_ssh_program()) if asks else ""
    _set(current,
         state="done",
         result=result,
         reason=reason,
         message=message,
         percent=100 if result == "ok" else current["percent"],
         ssh_words=tail,
         stage="done",
         ssh_version=version)
    forget_probes()
    if result == "ok" or mode == "check" or current["now"]:
        facts = {"mode": mode, "result": result, "phone": bool(current.get("phone"))}
        if current["now"]:
            facts["now"] = current["now"]
        if current["after"]:
            facts["after"] = current["after"]
        if result == "ok" and mode in ("try", "keep"):
            facts["now"] = "Deja Vu1's screen."
            if mode == "keep":
                facts["after"] = "Deja Vu1's screen."
        if result == "ok" and mode in ("off", "remove"):
            facts["now"] = facts["after"] = "Snapmaker's screen."
        try:
            _remember(current["address"], facts)
        except OSError:
            pass

#!/usr/bin/env python3
"""
Puts Deja Vu1 on a Snapmaker U1 from a computer, in one step, over the network.

    python3 onprinter/install-from-computer.py 192.168.1.60 check      check the printer first; changes nothing
    python3 onprinter/install-from-computer.py 192.168.1.60            try it until the next restart
    python3 onprinter/install-from-computer.py 192.168.1.60 keep       also after every restart
    python3 onprinter/install-from-computer.py 192.168.1.60 off        Snapmaker's screen back for good, files kept
    python3 onprinter/install-from-computer.py 192.168.1.60 remove     Snapmaker's screen back, files removed
    add  nophone                                                       to leave the phone page out
    add  pause                                                         to wait for Enter before the window closes
                                                                       (Deja Vu1's Install button opens it this way)

Needs Root Access switched on on the printer (Settings > Maintenance > Root Access) and the ssh program, which comes
with Windows 10 and later, macOS and Linux. ssh asks for the printer's root password once (Snapmaker's standard one is
snapmaker, for the user root). Nothing else is installed on the computer, and nothing keeps running on it.
"""

import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = "/userdata/dejavu1"
PARTS = ("onprinter", "backend", "frontend")
LEAVE_OUT = {"__pycache__", "data", ".git", "node_modules", os.path.join("frontend", "demo"),
             os.path.join("frontend", "media")}
MODES = ("check", "try", "keep", "off", "remove")
INSTALL_SCRIPT = os.path.join(ROOT, "onprinter", "scripts", "install.sh")
RECOVERY = (
    "If the printer's screen looks wrong, hold any corner of it for 8 seconds or restart the "
    "printer: either brings Snapmaker's screen back. Running this again with 'off' keeps it that "
    "way.")
PASSWORD_HINT = (
    "ssh asks for the printer's root password next. Type snapmaker (Snapmaker's standard password, "
    "unless you changed it) and press Enter. Nothing shows while you type, which is normal.")
ADDRESS = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$|^\[?[0-9A-Fa-f:]{2,39}\]?$")


def valid_address(address):
    """A host name or an IP address, nothing a shell or ssh could read as an option."""
    return bool(ADDRESS.match(address or "")) and not address.startswith("-")


def _skip(rel):
    parts = rel.split(os.sep)
    if any(p in LEAVE_OUT for p in parts[1:]) or os.path.join(*parts[:2]) in LEAVE_OUT:
        return True
    return rel.endswith((".pyc", ".pyo"))


def build_archive(root=ROOT):
    """The files the printer needs, as a tar archive in memory (about 15 MB). Returns (bytes, file count)."""
    buf = io.BytesIO()
    count = 0
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for part in PARTS:
            for here, dirs, files in os.walk(os.path.join(root, part)):
                rel_dir = os.path.relpath(here, root)
                dirs[:] = sorted(d for d in dirs if not _skip(os.path.join(rel_dir, d)))
                for name in sorted(files):
                    rel = os.path.join(rel_dir, name)
                    if _skip(rel):
                        continue
                    info = tar.gettarinfo(os.path.join(root, rel), arcname=rel.replace(os.sep, "/"))
                    info.uid = info.gid = 0
                    info.uname = info.gname = "root"
                    with open(os.path.join(root, rel), "rb") as fh:
                        tar.addfile(info, fh)
                    count += 1
    return buf.getvalue(), count


# Unpacks on the printer. Each file is written beside its old copy and then put in its place in one step, so a script
# or screen that is running at that moment keeps its own copy to the end instead of reading a half-written new one.
# Only plain files and folders inside the target folder are unpacked. (No double quotes: it travels inside them.)
UNPACK = ("import os,sys,tarfile\n"
          "root=sys.argv[1]\n"
          "t=tarfile.open(fileobj=sys.stdin.buffer,mode='r|gz')\n"
          "for m in t:\n"
          "    n=os.path.normpath(m.name)\n"
          "    if os.path.isabs(n) or n.split(os.sep)[0]=='..':\n"
          "        continue\n"
          "    d=os.path.join(root,n)\n"
          "    if m.isdir():\n"
          "        os.makedirs(d,exist_ok=True)\n"
          "        continue\n"
          "    if not m.isfile():\n"
          "        continue\n"
          "    os.makedirs(os.path.dirname(d),exist_ok=True)\n"
          "    tmp=d+'.dvnew'\n"
          "    with open(tmp,'wb') as f:\n"
          "        f.write(t.extractfile(m).read())\n"
          "    os.chmod(tmp,m.mode&0o777)\n"
          "    os.replace(tmp,d)\n")


def remote_command(mode, phone=True):
    """What runs on the printer. The printer's own python3 unpacks the files, so nothing else is needed there."""
    unpack = 'python3 -c "%s" %s' % (UNPACK, TARGET)
    run = "sh %s/onprinter/scripts/install.sh %s%s" % (TARGET, mode, "" if phone else " nophone")
    if mode == "check":
        # install.sh arrives on stdin, so nothing is written
        return "DEJAVU_DIR=%s sh -s check" % TARGET
    if mode in ("off", "remove"):
        return "[ -f %s/onprinter/scripts/install.sh ] && %s || echo 'Deja Vu1 is not on this printer.'" % (
            TARGET, run)
    return "mkdir -p %s && %s && %s" % (TARGET, unpack, run)


def ssh_args(address):
    # Password first: the person's own key is not on the printer, and trying it first can use up the printer's tries.
    return ["ssh", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
            "-o", "PreferredAuthentications=password,keyboard-interactive", "root@%s" % address]


def main(argv):
    code = run(argv)
    if "pause" in argv:
        try:
            input("\nPress Enter to close this window.")
        except (EOFError, KeyboardInterrupt):
            pass
    return code


def run(argv):
    args = [a for a in argv if a not in ("nophone", "pause")]
    phone = "nophone" not in argv
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    address = args[0]
    mode = args[1] if len(args) > 1 else "try"
    if mode not in MODES:
        print("The second word is check, try, keep, off or remove.")
        return 2
    if not valid_address(address):
        print("%r isn't a printer address. Use the printer's IP address, such as 192.168.1.60."
              % address)
        return 2
    if not shutil.which("ssh"):
        print(
            "This computer has no ssh program. On Windows, add it in Settings > System > "
            "Optional features > OpenSSH Client; macOS and Linux have it already.")
        return 1
    payload = b""
    if mode == "check":
        with open(INSTALL_SCRIPT, "rb") as fh:
            payload = fh.read()
        print("Checking %s. Nothing is copied or changed." % address + " " + PASSWORD_HINT)
    elif mode in ("try", "keep"):
        payload, count = build_archive()
        print("Sending %d files (%.1f MB) to %s." % (
            count, len(payload) / 1e6, address) + " " + PASSWORD_HINT)
    elif mode == "off":
        print("Giving %s Snapmaker's screen back for good." % address + " " + PASSWORD_HINT)
    else:
        print("Removing Deja Vu1 from %s." % address + " " + PASSWORD_HINT)
    try:
        done = subprocess.run(ssh_args(address) + [remote_command(mode, phone)],
                              input=payload,
                              timeout=600)
    except subprocess.TimeoutExpired:
        print("The printer didn't answer within ten minutes. Nothing more was sent.")
        return 1
    if done.returncode == 255:
        print(
            "Couldn't reach the printer over ssh. Check Root Access is on and the address is right."
        )
        return done.returncode
    if done.returncode != 0:
        if mode in ("try", "keep"):
            print("The printer said why above; Snapmaker's screen is on it. " + RECOVERY)
        elif mode != "check":
            print("That didn't finish (the printer said %d)." % done.returncode)
        return done.returncode
    if mode == "try":
        print(
            "Done. The printer shows Deja Vu1's screen now; a restart brings Snapmaker's screen "
            "back."
        )
        print(
            "Like it? Run this again with 'keep' on the end (or press Keep it after restarts in "
            "Deja Vu1) and it starts after every restart.")
    elif mode == "keep":
        print(
            "Done. Deja Vu1's screen starts after every restart, until a firmware update, 'off' or "
            "'remove'."
        )
    if mode in ("try", "keep"):
        print(RECOVERY)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

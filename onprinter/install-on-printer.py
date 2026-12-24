#!/usr/bin/env python3
"""
Puts Deja Vu1's screen on a Snapmaker U1 from the printer itself, for anyone without a computer: log in to the printer
with an ssh app on a phone and paste the one line from docs/on-printer.md ("With only a phone"). That line downloads
the latest release once and runs this file from it.

    python3 install-on-printer.py --from /userdata/dv.zip [check|try|keep|off|remove] [nophone]

It unpacks only what the printer needs (onprinter/, backend/, frontend/ without the films and the online demo) into
/userdata/dejavu1, keeps the phone page's on or off choice, removes the downloaded file and runs
onprinter/scripts/install.sh with the same words. Standard library only, Python 3.7 or later.
"""

import os
import shutil
import subprocess
import sys
import zipfile

TARGET = os.environ.get("DEJAVU_DIR", "/userdata/dejavu1")
PARTS = ("onprinter", "backend", "frontend")
LEAVE_OUT = ("frontend/media/", "frontend/demo/", "backend/data/")
MODES = ("check", "try", "keep", "off", "remove")
NEEDED = "onprinter/scripts/install.sh"


def wanted(name):
    """A file from the release the printer needs, with a name that can only land inside the target folder."""
    parts = name.split("/")
    if name.endswith("/") or name.startswith("/") or "\\" in name or ":" in name:
        return False
    if any(p in ("", ".", "..") for p in parts) or parts[0] not in PARTS:
        return False
    return not name.startswith(LEAVE_OUT) and "__pycache__" not in parts


def unpack(zip_path, target=TARGET):
    """Unpack into a new folder next to the target, then swap it in, so a failed unpack leaves the old files alone.
    Returns the number of files written."""
    with zipfile.ZipFile(zip_path) as archive:
        names = [n for n in archive.namelist() if wanted(n)]
        if NEEDED not in names:
            raise ValueError(
                "This download isn't a Deja Vu1 release with the printer screen in it.")
        fresh = target + ".new"
        shutil.rmtree(fresh, ignore_errors=True)
        try:
            for name in names:
                dest = os.path.join(fresh, *name.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with archive.open(name) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                if name.endswith(".sh"):
                    os.chmod(dest, 0o755)
        except BaseException:
            shutil.rmtree(fresh, ignore_errors=True)
            raise
    if os.path.exists(os.path.join(target, "phone-page.on")):
        open(os.path.join(fresh, "phone-page.on"), "w").close()
    old = target + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(target):
        os.rename(target, old)
    os.rename(fresh, target)
    shutil.rmtree(old, ignore_errors=True)
    return len(names)


def check(source):
    """Run the release's install.sh check from a temporary folder: nothing is unpacked into the printer's folders."""
    import tempfile
    temp = tempfile.mkdtemp(prefix="dejavu1-check-")
    try:
        with zipfile.ZipFile(source) as archive:
            if NEEDED not in archive.namelist():
                print("This download isn't a Deja Vu1 release with the printer screen in it.")
                return 1
            path = archive.extract(NEEDED, temp)
        return subprocess.call(["sh", path, "check"], env=dict(os.environ, DEJAVU_DIR=TARGET))
    except (zipfile.BadZipFile, OSError) as exc:
        print("Couldn't read the download: %s" % exc)
        return 1
    finally:
        shutil.rmtree(temp, ignore_errors=True)
        os.remove(source)


def main(argv):
    args = list(argv)
    source = None
    if "--from" in args:
        i = args.index("--from")
        source = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    phone = "nophone" not in args
    args = [a for a in args if a != "nophone"]
    mode = args[0] if args else "try"
    if mode not in MODES:
        print("The last word is check, try, keep, off or remove.")
        return 2
    if mode in ("check", "try", "keep") and (not source or not os.path.isfile(source)):
        print("Give the downloaded release with --from, as the line in the guide does.")
        return 2
    if mode == "check":
        return check(source)
    if mode in ("try", "keep"):
        try:
            count = unpack(source, TARGET)
        except (zipfile.BadZipFile, ValueError, OSError) as exc:
            print("Couldn't unpack the download: %s Nothing changed." % exc)
            if os.path.isfile(source):
                os.remove(source)
            return 1
        print("Unpacked %d files into %s." % (count, TARGET))
    if source and os.path.isfile(source):
        os.remove(source)
    script = os.path.join(TARGET, *NEEDED.split("/"))
    if not os.path.isfile(script):
        print("Deja Vu1 is not on this printer.")
        return 0 if mode in ("off", "remove") else 1
    env = dict(os.environ, DEJAVU_DIR=TARGET)
    return subprocess.call(["sh", script, mode] + ([] if phone else ["nophone"]), env=env)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

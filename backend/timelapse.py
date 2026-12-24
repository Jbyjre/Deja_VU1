"""
timelapse.py
============

Keeps a still frame from the camera at every few layers of a print, so the
whole print can be played back afterwards as a fast flipbook in the
browser. The frames are kept as the images they arrived as; nothing is
encoded into a video file (that would need a video encoder, which is
outside this project's no-dependencies rule).

Where frames come from:
  a real camera  - camera.py's MJPEG bridge hands over its latest JPEG
  demo printers  - a drawn SVG of the simulated print at that layer,
                   clearly marked "simulated" on the frame itself

Frames live in backend/data/timelapse/<printer>/<session>/, at most
MAX_FRAMES per print and the last KEEP_SESSIONS prints per printer.
"""

import json
import os
import re
import shutil
import threading
import time
import hashlib
import uuid
from datetime import datetime
import storage

_DATA_DIR = storage.DATA_DIR
_ROOT = os.path.join(_DATA_DIR, "timelapse")
MAX_FRAMES = 400
KEEP_SESSIONS = 5
EVERY_N_LAYERS = 2
# A frame is also taken when this many seconds of printing have passed without one, whatever the layer says. A two-colour print of
# 34 minutes kept one frame (22 November 2026, live run): the layer is counted from the nozzle's height when the printer does not
# report it, and the lift at each of its 80 tool changes read as layers that never came, so no later layer counted as new.
GAP_SECONDS = 90
# This many identical pictures in a row from the camera (it should never repeat byte for byte) are said in the session, not skipped silently.
SAME_PICTURE_WARNING = 4
_lock = threading.RLock()
_active = {}          # printer_id -> {"session": id, "last_layer": n}
_capturing = set()
_SAFE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def _dir(*parts):
    for p in parts:
        if not _SAFE.fullmatch(p) or p in (".", ".."):
            raise ValueError("Bad time-lapse name")
    return os.path.join(_ROOT, *parts)


def _meta_path(printer_id, session):
    return os.path.join(_dir(printer_id, session), "session.json")


def begin(printer_id, filename, source):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    session = (
        f"{stamp}-{re.sub(r'[^A-Za-z0-9_-]', '_', filename or 'print')[:32]}-{uuid.uuid4().hex[:6]}"
    )
    with _lock:
        os.makedirs(_dir(printer_id, session), exist_ok=True)
        storage.save_json(_meta_path(printer_id, session),
                          {"session": session, "filename": filename, "source": source,
                           "started_at": datetime.now().isoformat(timespec="seconds"),
                           "frames": 0, "finished": False}, indent=None)
        _active[printer_id] = {
            "session": session, "last_layer": -99, "last_at": time.monotonic(), "frames": 0
        }
        _prune(printer_id)
    return session


RESUME_HOURS = 24


def resume(printer_id, filename):
    """
    Deja Vu1 restarted (an update, a crash) while this printer was printing: carry on with the
    time-lapse that print already has, instead of leaving it without one. True when one was taken up.
    """
    with _lock:
        if printer_id in _active or not filename or not os.path.isdir(_dir(printer_id)):
            return False
        # Only the newest session can be this print's: an older one that never finished is from a print
        # that ended some other way, and picking it up would put this print's frames in the wrong place.
        for session in sorted(os.listdir(_dir(printer_id)), reverse=True)[:1]:
            try:
                meta = storage.load_json(_meta_path(printer_id, session), None)
                age = (datetime.now() - datetime.fromisoformat(meta["started_at"])).total_seconds()
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if (isinstance(meta, dict) and not meta.get("finished")
                    and meta.get("filename") == filename and 0 <= age < RESUME_HOURS * 3600):
                last = meta.get("last_layer")
                _active[printer_id] = {
                    "session": session, "last_layer": last if isinstance(last, int) else -99,
                    "last_at": time.monotonic(), "frames": meta.get("frames") or 0
                }
                return True
        return False


def _prune(printer_id):
    sessions = (sorted(n for n in os.listdir(_dir(printer_id))
                       if n[:1].isdigit()) if os.path.isdir(_dir(printer_id)) else [])
    for old in sessions[:-KEEP_SESSIONS]:
        shutil.rmtree(_dir(printer_id, old), ignore_errors=True)


def maybe_capture(printer_id, layer, frame_bytes, extension, force=False):
    """Store a frame if this layer is due for one (or `force`, when time rather than the layer made it due). Returns True if stored."""
    with _lock:
        info = _active.get(printer_id)
        if not info or (not force and layer - info["last_layer"] < EVERY_N_LAYERS):
            return False
        meta_path = _meta_path(printer_id, info["session"])
        meta = storage.load_json(meta_path, None)
        if not isinstance(meta, dict):
            return False
        if meta["frames"] >= MAX_FRAMES:
            return False
        meta["frames"] += 1
        name = f"{meta['frames']:05d}.{extension}"
        with open(os.path.join(_dir(printer_id, info["session"]), name), "wb") as fh:
            fh.write(frame_bytes)
        if isinstance(layer, int):
            # kept, so a restart in the middle of a print can carry on
            meta["last_layer"] = layer
            info["last_layer"] = layer
        storage.save_json(meta_path, meta, indent=None)
        info["last_at"] = time.monotonic()
        info["frames"] = meta["frames"]
        return True


def finish(printer_id):
    with _lock:
        info = _active.pop(printer_id, None)
        if not info:
            return
        path = _meta_path(printer_id, info["session"])
        meta = storage.load_json(path, None)
        if not isinstance(meta, dict):
            return
        meta.update(finished=True, finished_at=datetime.now().isoformat(timespec="seconds"))
        storage.save_json(path, meta, indent=None)


def current_session(printer_id):
    """The session the running print is recorded in, or None."""
    with _lock:
        info = _active.get(printer_id)
        return info["session"] if info else None


def frames_taken(printer_id):
    """How many frames the running time-lapse holds so far, or None when none is recording (print_track.py keeps it per point)."""
    info = _active.get(printer_id)
    return info.get("frames") if info else None


def is_recording(printer_id):
    return printer_id in _active


def request_camera(printer_id, layer):
    """
    One on-demand worker per printer; slow cameras never stall live status. `layer` is None when the printer does not say which layer it is on:
    a frame is then due by time alone (GAP_SECONDS), as it is whenever the layers stop counting.
    """
    with _lock:
        info = _active.get(printer_id)
        now = time.monotonic()
        if not info or printer_id in _capturing or now < info.get("retry_at", 0):
            return False
        by_layer = isinstance(layer, int) and layer - info["last_layer"] >= EVERY_N_LAYERS
        by_time = now - info.get("last_at", now) >= GAP_SECONDS
        if not (by_layer or by_time):
            return False
        _capturing.add(printer_id)
        session = info["session"]
    threading.Thread(target=_capture_camera, args=(printer_id, layer, session, not by_layer),
                     name="timelapse-camera", daemon=True).start()
    return True


def _capture_camera(printer_id, layer, session, by_time=False):
    import modules
    import mock_moonraker
    try:
        if not modules.is_enabled("camera") or not modules.is_enabled("timelapse"):
            return
        with mock_moonraker.use_printer(printer_id):
            data, kind = mock_moonraker.camera_snapshot()
        if kind != "image/jpeg":
            raise ValueError("The real printer camera did not return a JPEG picture")
        fingerprint = hashlib.sha256(data).hexdigest()
        with _lock:
            info = _active.get(printer_id)
            if not info or info["session"] != session:
                return
            if not modules.is_enabled("camera") or not modules.is_enabled("timelapse"):
                return
            if info.get("last_picture") == fingerprint:
                info["retry_at"] = time.monotonic() + 2
                info["same"] = info.get("same", 0) + 1
                if info["same"] == SAME_PICTURE_WARNING:
                    path = _meta_path(printer_id, session)
                    meta = storage.load_json(path, {})
                    meta["last_error"] = (
                        "The camera keeps sending the same picture, so frames are not being kept"
                    )
                    storage.save_json(path, meta)
                return
            if maybe_capture(printer_id, layer, data, "jpg", force=by_time):
                info["last_picture"] = fingerprint
                info["same"] = 0
                path = _meta_path(printer_id, session)
                meta = storage.load_json(path, {})
                meta.update(source="printer camera", last_error=None)
                if isinstance(layer, int):
                    meta["last_layer"] = layer
                storage.save_json(path, meta)
    except Exception as exc:
        with _lock:
            info = _active.get(printer_id)
            if info and info["session"] == session:
                info["retry_at"] = time.monotonic() + 15
                path = _meta_path(printer_id, session)
                meta = storage.load_json(path, {})
                meta["last_error"] = "Camera capture failed: " + str(exc)[:300]
                storage.save_json(path, meta)
    finally:
        with _lock:
            _capturing.discard(printer_id)


def sessions(printer_id):
    folder = _dir(printer_id)
    if not os.path.isdir(folder):
        return []
    out = []
    for session in sorted(os.listdir(folder), reverse=True):
        try:
            with open(_meta_path(printer_id, session), "r", encoding="utf-8") as fh:
                out.append(json.load(fh))
        except (OSError, ValueError):
            continue
    return out


def frames(printer_id, session):
    folder = _dir(printer_id, session)
    if not os.path.isdir(folder):
        raise ValueError("No such time-lapse")
    # Hidden files (storage.py's last-good copy of session.json) are not frames.
    return sorted(n for n in os.listdir(folder) if n != "session.json" and not n.startswith("."))


def frame(printer_id, session, name):
    path = os.path.join(_dir(printer_id, session, name))
    if not os.path.isfile(path):
        raise ValueError("No such frame")
    with open(path, "rb") as fh:
        data = fh.read()
    kind = "image/svg+xml" if name.endswith(".svg") else "image/jpeg"
    return data, kind


def simulated_frame(state, job):
    """
    An SVG still of a simulated print: the bed, the part built up to the
    current layer, and the toolhead - drawn from the simulated state, and
    labelled as simulated on the image.
    """
    layer = (state.get("layer") or {}).get("current") or 0
    total = max(1, (state.get("layer") or {}).get("total") or 1)
    w_mm, d_mm = (job.get("footprint_mm") or [60, 40])[:2]
    frac = min(1.0, layer / total)
    part_w = 40 + min(160, w_mm * 2.2)
    part_h = 8 + 150 * frac
    x0 = 200 - part_w / 2
    colour = "#f26a1b"
    active = state.get("active_toolhead")
    if active and active in state.get("toolheads", {}):
        colour = state["toolheads"][active]["filament_color_hex"]
    head_x = 200 + ((state.get("toolhead_position") or [135, 135, 0])[0] - 135) * 2.2
    head_y = 262 - part_h - 34
    stripes = "".join(
        f'<rect x="{x0:.1f}" y="{262 - (i + 1) * part_h / 6:.1f}" width="{part_w:.1f}" '
        f'height="{part_h / 12:.1f}" fill="#000" opacity="0.06"/>' for i in range(6))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><defs><linearGradient '
        'id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2230"/>'
        '<stop offset="1" stop-color="#0c1018"/></linearGradient></defs>'
        '<rect width="400" height="300" fill="url(#bg)"/>'
        '<rect x="40" y="262" width="320" height="10" rx="2" fill="#3a4454"/>'
        # The outline keeps a black part visible on the dark background.
        f'<rect x="{x0:.1f}" y="{262 - part_h:.1f}" width="{part_w:.1f}" height="{part_h:.1f}" '
        f'rx="3" fill="{colour}" stroke="#aab4c8" stroke-width="1.5"/>{stripes}<rect x="20" '
        f'y="{head_y - 18:.1f}" width="360" height="6" rx="3" fill="#56627a"/><rect '
        f'x="{head_x - 16:.1f}" y="{head_y - 26:.1f}" width="32" height="30" rx="5" '
        f'fill="#d9dee8"/><polygon points="{head_x - 5:.1f},{head_y + 4:.1f} '
        f'{head_x + 5:.1f},{head_y + 4:.1f} {head_x:.1f},{head_y + 12:.1f}" fill="#d9dee8"/>'
        # A line down from the top edge: the page lays its own labels (the picture's kind, a button) along the top corners.
        '<text x="14" y="46" font-family="monospace" font-size="13" fill="#ffb37a">SIMULATED '
        'FRAME</text><text x="386" y="46" font-family="monospace" font-size="13" fill="#9aa6bb" '
        f'text-anchor="end">layer {layer}/{total}</text></svg>').encode("utf-8")


# -- the printer's own recordings ------------------------------------------------------------
# The printer keeps only so many of its own videos, and the stock firmware's folder is read-only, so Deja Vu1
# can keep a copy here: <data>/timelapse/<printer>/saved/<name>.

MAX_VIDEO_BYTES = 400 * 1024 * 1024
_VIDEO = re.compile(r"^[A-Za-z0-9 _().,+-]{1,140}\.(mp4|mkv|webm|mov|avi)$", re.I)
VIDEO_TYPES = {
    "mp4": "video/mp4", "mkv": "video/x-matroska", "webm": "video/webm", "mov": "video/quicktime",
    "avi": "video/x-msvideo"
}


def _saved_dir(printer_id):
    return os.path.join(_dir(printer_id), "saved")


def saved_videos(printer_id):
    folder = _saved_dir(printer_id)
    try:
        names = [n for n in os.listdir(folder) if _VIDEO.fullmatch(n) and not n.startswith(".")]
    except OSError:
        return []
    rows = [{
        "name": n,
        "size": os.path.getsize(os.path.join(folder, n)), "saved_at": datetime.fromtimestamp(
            os.path.getmtime(os.path.join(folder, n))).isoformat(timespec="seconds")
    } for n in names]
    return sorted(rows, key=lambda r: r["saved_at"], reverse=True)


# -- keeping a copy: a background job, so a slow copy never holds a connection or the rest of the app ----------------
# The U1's video files are large and its Wi-Fi is slow: copying one took 28 s to 187 s. The press returns at once with a job,
# the copy streams to disk (never held in memory) and the page watches its progress with GET /api/timelapse/jobs.

MAX_KEEP_JOBS = 20
_keeps = {}                    # (printer id, root, path) -> the job
_keep_order = []


def _saved_name(path):
    name = re.sub(r"[^A-Za-z0-9 _().,+-]", "_", os.path.basename(str(path or "")))[:140]
    if not _VIDEO.fullmatch(name):
        raise ValueError("That isn't a video Deja Vu1 can keep")
    return name


def start_keep(printer_id, root, path, copy):
    """
    Start copying one of the printer's videos here and return its job at once. `copy(out, on_progress)` writes the video to
    the open file `out` and calls on_progress(bytes, total_or_None). Pressing Keep again on a video that is still copying
    returns the same job instead of starting a second copy.
    """
    name = _saved_name(path)
    key = (printer_id, str(root or ""), str(path or ""))
    with _lock:
        job = _keeps.get(key)
        if job and job["state"] == "running":
            return dict(job)
        job = {
            "id": uuid.uuid4().hex[:8], "printer": printer_id, "root": key[1], "path": key[2],
            "name": name, "state": "running", "bytes": 0, "total": None, "error": None,
            "started_at": datetime.now().isoformat(timespec="seconds"), "finished_at": None
        }
        _keeps[key] = job
        if key in _keep_order:
            _keep_order.remove(key)
        _keep_order.append(key)
        while len(_keep_order) > MAX_KEEP_JOBS:
            _keeps.pop(_keep_order.pop(0), None)
    threading.Thread(target=_run_keep, args=(key, job, copy), name="timelapse-keep",
                     daemon=True).start()
    return dict(job)


def _finish_keep(job, **fields):
    with _lock:
        job.update(fields, finished_at=datetime.now().isoformat(timespec="seconds"))


def _run_keep(key, job, copy):
    import modules
    folder = _saved_dir(key[0])
    target = os.path.join(folder, job["name"])
    tmp = target + ".part"

    def progress(done, total):
        with _lock:
            job["bytes"], job["total"] = done, total

    try:
        os.makedirs(folder, exist_ok=True)
        with open(tmp, "wb") as out:
            copy(out, progress)
        if not modules.is_enabled("timelapse"):
            raise ValueError("Time-lapses were switched off while the copy ran, so it was not kept")
        os.replace(tmp, target)
        with _lock:
            job["bytes"] = os.path.getsize(target)
        _finish_keep(job, state="done")
    except Exception as exc:            # noqa: BLE001 - a copy always ends in a worded state
        try:
            os.remove(tmp)
        except OSError:
            pass
        _finish_keep(job, state="failed", error=str(exc) or "The copy failed")


def keep_jobs(printer_id):
    """The copies for one printer, newest first: running ones with their progress, and how the finished ones ended."""
    with _lock:
        rows = [
            dict(_keeps[k]) for k in reversed(_keep_order) if k in _keeps and k[0] == printer_id
        ]
    return {"jobs": rows, "saved": saved_videos(printer_id)}


def saved_video_path(printer_id, name):
    """(path, content type) of a kept copy, so it can be sent from disk in pieces."""
    name = str(name or "")
    if not _VIDEO.fullmatch(name):
        raise ValueError("Bad video name")
    path = os.path.join(_saved_dir(printer_id), name)
    if not os.path.isfile(path):
        raise FileNotFoundError("No such video")
    return path, VIDEO_TYPES[name.rsplit(".", 1)[1].lower()]


def keep_printer_video(printer_id, root, path, data):
    """Keep a copy of one of the printer's own videos. Returns the saved name."""
    name = re.sub(r"[^A-Za-z0-9 _().,+-]", "_", os.path.basename(str(path or "")))[:140]
    if not _VIDEO.fullmatch(name):
        raise ValueError("That isn't a video Deja Vu1 can keep")
    folder = _saved_dir(printer_id)
    with _lock:
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, name)
        tmp = target + ".part"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)
    return {"saved": name, "from": f"{root}/{path}", "videos": saved_videos(printer_id)}


def saved_video(printer_id, name):
    name = str(name or "")
    if not _VIDEO.fullmatch(name):
        raise ValueError("Bad video name")
    path = os.path.join(_saved_dir(printer_id), name)
    if not os.path.isfile(path):
        raise FileNotFoundError("No such video")
    with open(path, "rb") as fh:
        return fh.read(), VIDEO_TYPES[name.rsplit(".", 1)[1].lower()]


def remove_saved_video(printer_id, name):
    name = str(name or "")
    if not _VIDEO.fullmatch(name):
        raise ValueError("Bad video name")
    try:
        os.remove(os.path.join(_saved_dir(printer_id), name))
    except OSError:
        pass
    return {"videos": saved_videos(printer_id)}


def reset():
    with _lock:
        _keeps.clear()
        del _keep_order[:]
        _active.clear()
        shutil.rmtree(_ROOT, ignore_errors=True)

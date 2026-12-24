"""
preview_reader.py
=================

Reads a real printer's big print file for the 3D twin, in the background and in pieces.

A print of a few hundred megabytes (or a gigabyte or more: a long multi-colour print with arcs turned into
tiny segments) cannot be downloaded into memory and read inside one request. It takes minutes, a browser
should not wait that long on one answer, and the file should never be held whole. So the first request starts
one job per file, which downloads the file as it arrives (print_preview.for_stream, memory bounded), and every
request after it gets the progress in words until the preview is ready, then the preview itself.

  answer(printer_id, name, version, total)  ->  the preview, or {"file", "reason", "retry_s", "reading"}

At most one job runs per file; a new file on the same printer stops the old one. A failed job is reported with
its reason and tried again by a request that comes 20 seconds or more later.
"""

import threading
import time

import mock_moonraker
import print_eta
import print_preview

WAIT_SECONDS = 3.0              # a small file finishes inside the request that started it
# how soon the browser should ask again while a file is being read
RETRY_SECONDS = print_preview.RETRY_SECONDS
# a failed read is tried again by a request this long after it failed
FAILURE_RETRY_SECONDS = 20
# a file whose version the printer did not give is read again after this long
UNKNOWN_VERSION_KEEP = 60
_KEEP = 6

_jobs = {}
_lock = threading.Lock()


class _Stopped(Exception):
    """A newer file replaced this one on the printer."""


class _Job:
    def __init__(self, printer_id, name, version, total):
        self.printer_id = printer_id
        self.name = name
        self.version = version
        self.source = f"printer:{printer_id}"
        self.total = total
        self.received = 0
        self.state = "reading"          # reading | done | failed
        self.error = ""
        self.result = None
        self.stop = False
        self.at = time.monotonic()
        self.finished = threading.Event()


def _size(n):
    n = float(n)
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return (f"{n:.0f} {unit}" if unit in ("bytes",
                                                  "KB") else f"{n:.1f} {unit}".replace(".0 ", " "))
        n /= 1024


def _reading(job):
    """The progress of a job as the preview route answers it."""
    out = {"bytes": job.received, "total": job.total}
    if job.total:
        out["percent"] = min(99, int(job.received * 100 / job.total))
        words = (
            f"the printer’s copy is {_size(job.total)} and is still being read ({out['percent']} %)"
        )
    else:
        words = f"the printer’s copy is still being read ({_size(job.received)} so far)"
    return {"file": job.name, "reason": words, "retry_s": RETRY_SECONDS, "reading": out}


def _work(job):
    try:
        with mock_moonraker.use_printer(job.printer_id):
            def pieces():
                with mock_moonraker.stream_gcode(job.name) as (_status, headers, chunks):
                    try:
                        promised = int(headers.get("content-length") or 0) or None
                    except ValueError:
                        promised = None
                    for chunk in chunks:
                        if job.stop:
                            raise _Stopped()
                        job.received += len(chunk)
                        if job.received > print_preview.MAX_STREAM_BYTES:
                            raise ValueError(
                                "That file is larger than the "
                                f"{print_preview.MAX_STREAM_BYTES // 1024**3} GB Deja Vu1 reads"
                            )
                        yield chunk
                    if promised and job.received < promised:
                        raise OSError(
                            "The printer stopped sending the file part-way (the connection dropped)"
                        )
            gen = pieces()
            try:
                out = print_preview.for_stream(job.name, gen, job.source, job.version)
            finally:
                gen.close()
            print_eta.remember(job.printer_id, job.name, out)
            job.result = out
            job.state = "done"
    except _Stopped:
        job.state = "failed"
        job.error = "A newer file is on the printer"
    except Exception as exc:        # noqa: BLE001 - whatever stopped the read is told in words, never raised into a thread
        job.state = "failed"
        job.error = str(exc) or exc.__class__.__name__
    finally:
        job.at = time.monotonic()
        job.finished.set()


def _forget_old():
    done = [k for k, j in _jobs.items() if j.state != "reading"]
    while len(_jobs) > _KEEP and done:
        _jobs.pop(done.pop(0), None)


def answer(printer_id, name, version, total, wait=WAIT_SECONDS):
    """The preview of this printer's file when it is ready; otherwise what is happening to it, in words."""
    source = f"printer:{printer_id}"
    key = (source, name, version)
    hit = print_preview.cached(source, name, version) if version != (None, None) else None
    if hit is not None:
        return hit
    if total is not None and total > print_preview.MAX_STREAM_BYTES:
        return {
            "file": name,
            "reason": f"The printer’s copy of {name} is {_size(total)}, more than the "
            f"{print_preview.MAX_STREAM_BYTES // 1024 ** 3} GB Deja Vu1 reads for the twin"
        }
    with _lock:
        job = _jobs.get(key)
        unknown = version == (None, None)
        if (job is not None and job.state == "done" and unknown
                and time.monotonic() - job.at > UNKNOWN_VERSION_KEEP):
            job = None
        if (job is not None and job.state == "failed"
                and time.monotonic() - job.at >= FAILURE_RETRY_SECONDS):
            job = None
        if job is None:
            for other in _jobs.values():
                if other.printer_id == printer_id and other.state == "reading":
                    other.stop = True
            job = _jobs[key] = _Job(printer_id, name, version, total)
            threading.Thread(target=_work, args=(job,), name="twin-file-read", daemon=True).start()
            _forget_old()
    if job.state == "reading" and wait:
        job.finished.wait(wait)
    if job.state == "done":
        return {**job.result, "file": name, "source": source}
    if job.state == "failed":
        return {
            "file": name, "reason": f"The printer’s copy of {name} could not be read: {job.error}",
            "retry_s": print_preview.RETRY_SECONDS
        }
    return _reading(job)


def reset():
    """For tests: stop and forget every job."""
    with _lock:
        for job in _jobs.values():
            job.stop = True
        _jobs.clear()

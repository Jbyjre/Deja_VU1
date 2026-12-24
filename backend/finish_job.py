"""
Finishing a stopped print: where the file comes from, what each layer would mean, and saving the rest as a new file.

`finish_print.py` does the work on the text. This module finds the text (the library's file, or the copy the printer
holds), keeps the last reading so moving a slider costs nothing, and puts the new file in the library beside the old one.
The first file is never changed and nothing is started: the new file is printed through Confirm Print like any other.
"""

import threading

import file_library
import finish_print
import mock_moonraker
import sample_files

# read from a printer into memory; the library itself takes 64 MB a file
MAX_TEXT = 256 * 1024 * 1024
_lock = threading.Lock()
_last = {}                          # {"key": ..., "info": scan}: the file someone is looking at


def _from_printer(printer_id, name):
    with mock_moonraker.use_printer(printer_id), mock_moonraker.stream_gcode(name) as (
        status,
        headers,
        chunks,
    ):
        if status >= 400:
            raise ValueError(f"The printer does not have {name} any more")
        parts, size = [], 0
        for chunk in chunks:
            parts.append(chunk)
            size += len(chunk)
            if size > MAX_TEXT:
                raise ValueError("That file is too large to cut here")
        promised = headers.get("content-length")
        if promised and str(promised).isdigit() and size < int(promised):
            raise ValueError("The printer stopped sending the file part-way. Try again")
    return b"".join(parts).decode("utf-8", "replace")


def text_of(name, printer_id, prefer_printer=False):
    """(text, "library" or "printer" or "sample") of a sliced file."""
    if not isinstance(name, str) or not name:
        raise ValueError("Pick a sliced file")
    if name.lower().endswith(".3mf"):
        raise ValueError(
            "This is a project file. Slice it first: only a sliced file (.gcode) can be cut at a "
            "layer"
        )
    in_library = file_library.kind_of(name) == "gcode" and file_library.exists(name)
    if mock_moonraker.is_real(printer_id) and (prefer_printer or not in_library):
        try:
            return _from_printer(printer_id, name), "printer"
        except (mock_moonraker.PrinterCommandError, OSError, ValueError) as exc:
            if not in_library:
                raise ValueError(f"The file could not be read: {exc}") from exc
    if in_library:
        return file_library.read_text(name), "library"
    if (name.lower().endswith(".gcode")
            and (name in sample_files.SAMPLES or name in sample_files.LEGACY)):
        return sample_files.build(name).decode("utf-8"), "sample"
    raise ValueError(f"{name} is not in Files or on this printer any more")


def offer(name, printer_id, prefer_printer=False):
    """Everything the page needs to pick a layer: one short row per layer, [top, thickness, minutes left, metres so far by head]."""
    text, source = text_of(name, printer_id, prefer_printer)
    key = (name, source, len(text), hash(text))
    with _lock:
        info = _last.get("info") if _last.get("key") == key else None
    if info is None:
        info = finish_print.scan(text.splitlines())
        with _lock:
            _last.clear()
            _last.update(key=key, info=info)
    heads = sorted(info["used"])
    can_from = None
    # a layer that cannot be moved rules out itself and the ones below
    for n in range(2, len(info["layers"]) + 1):
        try:
            finish_print.plan(info, n)
        except ValueError:
            continue
        can_from = n
        break
    reason = info["reason"]
    if not reason and can_from is None:
        try:
            finish_print.plan(info, max(2, len(info["layers"])))
        except ValueError as exc:
            reason = str(exc)
    rows = [[
        row["z"], row["height"], row["minutes"],
        [round(row["before"].get(h, 0.0) / 1000, 2) for h in heads], row["area"]
    ] for row in info["layers"]]
    return {
        "name": name, "source": source, "reason": reason, "heads": [f"T{h}" for h in heads],
        "layers": rows, "metres": [round(max(0.0, info["used"][h]) / 1000, 2) for h in heads
                                   ], "from": can_from, "small_cm2": finish_print.MIN_FOOTPRINT_CM2
    }


def make(name, printer_id, layer=None, height=None, prefer_printer=False):
    """Save the rest of the print as a new library file. Returns what it holds and what the file check said."""
    text, _source = text_of(name, printer_id, prefer_printer)
    if layer is None:
        if isinstance(height, bool) or not isinstance(height, (int, float)) or height <= 0:
            raise ValueError("Say how tall the good part is, or pick the layer to start again from")
        info = finish_print.scan(text.splitlines())
        if info["reason"]:
            raise ValueError(info["reason"])
        layer = finish_print.layer_at(info, height)
    out, plan, found = finish_print.make(text, layer, name)
    base = name.rsplit("/", 1)[-1]
    new = file_library.free_name(finish_print.new_name(base, layer))
    file_library.save(
        new,
        out.encode("utf-8"),
        origin="finish",
        note=f"The rest of {base[:80]}, from layer {layer}. Glue it to the part you have.")
    return {
        "name": new, "layer": layer, "layers": plan["layers"], "good_height": plan["good_height"],
        "height": plan["height"], "minutes": plan["minutes"], "minutes_all": plan["minutes_all"],
        "small": plan["small"], "check": found["preflight"]["verdict"]
    }

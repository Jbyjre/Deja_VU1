"""
moonraker_files.py: the files a real printer keeps (its gcodes folder), seen from Deja Vu1.

A mixin for `MoonrakerPrinter` (moonraker_client.py): the class keeps its other methods, this file keeps the ones about files. Written from
Moonraker's own file API (docs/external_api/file_manager.md and file_manager.py, read 10 December 2026):

- `GET /server/files/list?root=gcodes` lists files; `GET /server/files/metadata?filename=` lists the pictures a slicer put in a file, each with a
  path relative to the G-code file's own folder.
- `POST /server/files/move` with `source` and `dest`, both beginning with the root's name (`gcodes/...`), renames a file. **It replaces a file
  already at the destination without asking**, so `rename_file` looks first.
- `DELETE /server/files/gcodes/<path>` deletes a file.
- Moving or deleting the file that is printing or paused is refused with HTTP 403 "File currently in use". Deja Vu1's generic wording for a 403
  blames the API key, so this file words that refusal itself.

`tests/fake_moonraker.py` is built from the same source.
"""
import json
import threading
import time
import uuid
from urllib.parse import quote

import printer_extras
from moonraker_client_part1 import PrinterRefused

ROOT = "gcodes"
SCREEN_LOOKS = "config/dejavu1/looks"
DB_NAMESPACE = "dejavu1"          # Moonraker database namespace for the screen's looks and asks
MAX_DB_LOOKS = 40
MAX_PICTURE = 2 * 1024 * 1024
# a picture is asked for again after this long (a replaced file shows its new picture)
PICTURE_KEPT_S = 300
NO_PICTURE_KEPT_S = 90         # a file with none is asked about again sooner
PICTURES_KEPT = 150


def _in_use_words(verb):
    return (
        f"The printer is running that file right now, so it can't be {verb} until the print ends. "
        "Deja Vu1 leaves it alone")


class PrinterFiles:
    """Methods added to MoonrakerPrinter; they use `self.http`, the printer's HTTP transport."""

    def file_listing(self):
        """Moonraker's own list of the gcodes folder (a list of {path, modified, size, permissions})."""
        return self.http.request("GET", "/server/files/list", query={"root": ROOT})

    def _refusal(self, exc, verb):
        """The printer answered no. A 403 about a file in use is said in words; anything else keeps the printer's own text."""
        detail = str(getattr(exc, "detail", "") or "")
        if getattr(exc, "status", None) == 403 and "in use" in detail.lower():
            refused = PrinterRefused(_in_use_words(verb))
            refused.status = 403
            return refused
        return exc

    def rename_file(self, path, new_name):
        """Rename one G-code file in the folder it is in; returns the new path. Refuses a name that is already taken (Moonraker would replace it)."""
        old, new = printer_extras.rename_pair(path, new_name)
        have = {row.get("path") for row in (self.file_listing() or []) if isinstance(row, dict)}
        if old not in have:
            raise ValueError("The printer no longer has that file. Refresh the list")
        if new in have:
            raise ValueError(
                f"The printer already has a file called {new.rpartition('/')[2]}. Pick another name"
            )
        try:
            self.http.request("POST",
                              "/server/files/move",
                              body={"source": f"{ROOT}/{old}", "dest": f"{ROOT}/{new}"})
        except PrinterRefused as exc:
            raise self._refusal(exc, "renamed") from None
        return new

    # -- looks for Deja Vu1's own screen on the printer (config/dejavu1/looks, read by onprinter/dvscreen) ------------------
    # Moonraker's "config" root is writable unless the printer's owner made it read-only; `path` makes the folder when missing.

    # -- Deja Vu1's screen on the printer: its looks and the computer's asks travel in Moonraker's database -------------
    # A stock U1's Moonraker refuses uploads to its config root ("Invalid root request: config", 400) unless the printer is
    # in factory mode or holds Fluidd's ".fluidd" flag (u1-moonraker server.py and file_manager.py). Its database accepts
    # any namespace but "moonraker" and "database", so the looks and asks go there, in the namespace "dejavu1"; the screen
    # reads them from 127.0.0.1 and keeps a copy in its own folder. Older copies of the screen read config/dejavu1 only.

    def _db_get(self, key):
        """A value Deja Vu1 keeps in the printer's database, or None when there is none yet."""
        try:
            reply = self.http.request("GET", "/server/database/item",
                                      {"namespace": DB_NAMESPACE, "key": key})
        except PrinterRefused as exc:
            if getattr(exc, "status", None) == 404:
                return None
            raise
        return reply.get("value") if isinstance(reply, dict) else None

    def _db_put(self, key, value, what):
        try:
            self.http.request("POST",
                              "/server/database/item",
                              body={"namespace": DB_NAMESPACE, "key": key, "value": value})
        except PrinterRefused as exc:
            raise PrinterRefused(f"{self.name} didn't keep the {what}: {exc}") from None

    def _db_looks(self):
        looks = self._db_get("looks")
        return ({str(k): v
                 for k, v in looks.items()
                 if isinstance(v, str)} if isinstance(looks, dict) else {})

    def screen_look_names(self):
        """The look files the printer holds for Deja Vu1's screen, or [] when it holds none."""
        names = set(self._db_looks())
        try:
            reply = self.http.request(
                "GET", "/server/files/directory?path=" + quote(SCREEN_LOOKS) + "&extended=false")
        except PrinterRefused:
            reply = None
        files = reply.get("files") if isinstance(reply, dict) else None
        names.update(str(f.get("filename")) for f in files or [] if isinstance(f, dict)
                     and str(f.get("filename", "")).endswith(".json"))
        return sorted(names)

    def put_screen_look(self, filename, data):
        """Keep one look where the printer's screen picks it up (the database; the screen copies it to its folder)."""
        text = bytes(data).decode("utf-8")
        looks = self._db_looks()
        looks[filename] = text
        if len(looks) > MAX_DB_LOOKS:
            raise PrinterRefused(
                f"{self.name} already holds {MAX_DB_LOOKS} looks: remove one first")
        self._log_command("upload", f"screen look {filename}")
        self._db_put("looks", looks, "look")
        return filename

    def delete_screen_look(self, filename):
        looks = self._db_looks()
        if filename in looks:
            del looks[filename]
            self._db_put("looks", looks, "change")
            return filename
        try:
            self.http.request("DELETE", f"/server/files/{SCREEN_LOOKS}/" + quote(filename))
        except PrinterRefused as exc:
            raise self._refusal(exc, "deleted") from None
        return filename

    def put_screen_ask(self, data):
        """Leave the computer's ask (a look to use, how long to send the picture) where the printer's screen reads it."""
        ask = json.loads(bytes(data).decode("utf-8"))
        self._log_command("ask", "screen ask")
        self._db_put("remote", ask, "ask")
        return True

    def put_screen_back(self):
        """Ask the watcher that runs while Snapmaker's screen is up to bring Deja Vu1's screen back (a fresh id)."""
        self._log_command("back", "screen back")
        self._db_put("back", {"id": uuid.uuid4().hex[:16]}, "ask")
        return True

    def screen_live_file(self, name, max_bytes):
        """One of the two files the screen writes while watched (logs root), as bytes, or None when it isn't there."""
        if name not in ("dejavu1-screen.png", "dejavu1-screen.json", "dejavu1-network.log"):
            raise ValueError("Not one of the screen's files")
        try:
            return self.http.request(
                "GET", "/server/files/logs/" + name, raw=True, timeout=8.0, max_bytes=max_bytes
            )
        except PrinterRefused:
            return None

    def delete_file(self, path):
        """Delete one G-code file from the printer."""
        path = printer_extras.clean_path(path)
        try:
            self.http.request("DELETE", f"/server/files/{ROOT}/" + quote(path))
        except PrinterRefused as exc:
            raise self._refusal(exc, "deleted") from None
        return path

    def file_picture(self, path):
        """The small picture a slicer put in a G-code file, as bytes, or None when the file carries none (or the printer won't say).
        Kept in memory for a few minutes, so a screen that redraws asks the printer once, not on every draw."""
        path = printer_extras.clean_path(path)
        lock = self.__dict__.setdefault("_picture_lock", threading.Lock())
        kept = self.__dict__.setdefault("_pictures", {})
        with lock:
            hit = kept.get(path)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        data = self._fetch_picture(path)
        with lock:
            kept[path] = (time.monotonic() + (PICTURE_KEPT_S if data else NO_PICTURE_KEPT_S), data)
            if len(kept) > PICTURES_KEPT:
                for stale in sorted(kept, key=lambda k: kept[k][0])[:PICTURES_KEPT // 3]:
                    del kept[stale]
        return data

    def _fetch_picture(self, path):
        try:
            meta = self.http.request("GET", "/server/files/metadata", {"filename": path})
        except PrinterRefused:
            return None
        where = printer_extras.thumbnail_path(path, meta)
        if not where:
            return None
        try:
            return self.http.request("GET",
                                     f"/server/files/{ROOT}/" + quote(where),
                                     raw=True,
                                     timeout=20.0,
                                     max_bytes=MAX_PICTURE)
        except PrinterRefused:
            return None

    def stream_file(self, path, byte_range=None):
        """A context manager for one G-code file, passed on as it arrives (HttpTransport.stream): a download never holds the file in memory."""
        return self.http.stream(f"/server/files/{ROOT}/" + quote(printer_extras.clean_path(path)),
                                byte_range=byte_range)

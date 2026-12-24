"""
Deja Vu1 on a computer asks the printer's screen for two things, and this file answers them:

- **Use a look:** the computer leaves an ask with a new "id" and a "look" in Moonraker's database (namespace "dejavu1",
  key "remote"; a stock U1 refuses uploads to its config root, so the database is the way in). Older copies of Deja Vu1
  uploaded `remote.json` to the screen's settings folder, which is still read where the folder is writable. The screen switches to that look and says so. A file that was
  already there when the screen started is not a new ask, so a restart never switches the look by itself.
- **Show me the screen:** the same file carries "live_for", in seconds (at most LIVE_MAX_S). For that long after the file
  was written, counted on the printer's own clock from the file's modified time (so a computer whose clock is off still
  works), the screen copies what it shows into Moonraker's logs folder: `dejavu1-screen.png`, the picture, and
  `dejavu1-screen.json`, a small note with a beat that goes up every few seconds while the screen is running. The computer
  reads both through Moonraker. The logs folder is read-only to Moonraker's clients, so nothing on the network can write
  there through it; nothing is written at all unless someone asked in the last few minutes.

Standard library only. Nothing here changes the printer: no G-code, no settings beyond the look the person picked.
"""
import json
import os
import re
import threading
import time

ASK_FILE = "remote.json"
PICTURE = "dejavu1-screen.png"
NOTE = "dejavu1-screen.json"
POLL_S = 2.0            # how often the ask file is looked at
FRAME_GAP_S = 1.5       # the picture is copied at most this often
BEAT_S = 3.0            # the note is rewritten at least this often while someone is watching
LIVE_MAX_S = 600        # no ask keeps the picture going longer than ten minutes
ASK_MAX_BYTES = 4096
DB_NAMESPACE = "dejavu1"
LOOKS_EVERY_S = 10.0    # the looks the computer keeps for the screen are read this often
LOOK_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json$")
LOOK_MAX_BYTES = 64 * 1024
# which files in looks/ came from the database, so a removed one goes
FROM_DB = ".from-printer-database.json"


def logs_folder(config_dir, roots=None):
    """Where Moonraker's logs root is. Moonraker's own list of roots wins; otherwise the folder next to the config one."""
    for row in roots or []:
        if (isinstance(row, dict) and row.get("name") == "logs"
                and isinstance(row.get("path"), str) and row["path"]):
            return row["path"]
    return os.path.join(os.path.dirname(os.path.abspath(config_dir)), "logs")


def _write(path, data):
    """Write a whole file at once: a reader sees the old one or the new one, never half of one."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


class Remote:
    def __init__(self, config_dir, logs_dir, clock=time.time):
        self.ask_path = os.path.join(config_dir, ASK_FILE)
        self.logs_dir = logs_dir
        self.clock = clock
        self.poll_at = 0.0
        self.stamp = None           # (modified time, size) of the ask file last read
        self.seen_id = None         # the last ask that was acted on, or was there at start-up
        self.started = False
        self.live_until = 0.0
        self.last_frame = 0.0
        self.last_note = 0.0
        self.beat = 0
        self.frames = 0
        self.player = None          # the computer's video offer (tube.offer_from checks it)
        self.video = None           # a video sent from the computer, until the screen takes it
        self.video_seen = None      # the last one that was there at start-up or was taken
        # where a surprise is written down (safety.Trouble), set by the program
        self.trouble = None

    # -- the database: read on a thread of its own, so a slow Moonraker never holds up drawing --------------------------
    def attach(self, client, looks_dir=None, start=True):
        """Read the computer's asks (and the looks it keeps for this screen) from Moonraker's database."""
        self.client = client
        self.looks_dir = looks_dir
        self.db_ask = None          # the latest ask read from the database
        self.db_read = False        # at least one answer (an ask or "none yet") has come back
        self.looks_at = 0.0
        self.db_stop = threading.Event()
        if start:
            threading.Thread(target=self._db_loop, daemon=True).start()

    def _db_loop(self):
        while not self.db_stop.is_set():
            try:
                self.db_step(self.clock())
            # a bad answer must never end the thread that reads the computer's asks
            except Exception as exc:
                if self.trouble is not None:
                    self.trouble.note("reading the computer's asks", exc)
            self.db_stop.wait(POLL_S)

    def db_step(self, now):
        client = getattr(self, "client", None)
        if client is None or not hasattr(client, "db_get"):
            return
        found, ask = client.db_get(DB_NAMESPACE, "remote")
        # None means Moonraker didn't answer: keep what we had
        if found is not None:
            self.db_ask = ask if isinstance(ask, dict) else None
            self.db_read = True
        if self.looks_dir and now - self.looks_at >= LOOKS_EVERY_S:
            self.looks_at = now
            got, looks = client.db_get(DB_NAMESPACE, "looks")
            if got is not None:
                self.sync_looks(looks if isinstance(looks, dict) else {})
        got, sent = client.db_get(DB_NAMESPACE, "video")
        new = None
        if got is not None:
            sent = sent if isinstance(sent, dict) else {}
            sent_id = str(sent.get("id") or "")[:64]
            if self.video_seen is not None and sent_id and sent_id != self.video_seen:
                new = {
                    "v": str(sent.get("v") or "")[:20], "title": str(sent.get("title") or "")[:120]
                }
                # read where to get it before saying it is here
                self.player_at = now - LOOKS_EVERY_S
            # whatever was waiting at start-up is not a new one
            self.video_seen = sent_id
        if now - getattr(self, "player_at", -LOOKS_EVERY_S) >= LOOKS_EVERY_S:
            # Where Deja Vu1 on the computer sends error-code videos to this screen (tube.py), every 10 s.
            self.player_at = now
            got, player = client.db_get(DB_NAMESPACE, "player")
            if got is not None:
                self.player = player if isinstance(player, dict) else None
        if new:
            self.video = new

    def take_video(self):
        """The video the computer just sent ({"v", "title"}), once."""
        sent, self.video = self.video, None
        return sent

    def sync_looks(self, looks):
        """Copy the looks the computer keeps in the database into the screen's looks folder; drop ones it removed."""
        try:
            os.makedirs(self.looks_dir, exist_ok=True)
            with open(os.path.join(self.looks_dir, FROM_DB), encoding="utf-8") as fh:
                before = set(json.load(fh))
        except (OSError, ValueError, TypeError):
            before = set()
        now_names = set()
        for name, text in looks.items():
            if not (isinstance(name, str) and LOOK_NAME.match(name) and isinstance(text, str)):
                continue
            data = text.encode("utf-8")
            if len(data) > LOOK_MAX_BYTES:
                continue
            try:
                json.loads(text)
            except ValueError:
                continue
            now_names.add(name)
            path = os.path.join(self.looks_dir, name)
            try:
                with open(path, "rb") as fh:
                    if fh.read() == data:
                        continue
            except OSError:
                pass
            try:
                _write(path, data)
            except OSError:
                pass
        for gone in before - now_names:
            if LOOK_NAME.match(str(gone)):
                try:
                    os.remove(os.path.join(self.looks_dir, gone))
                except OSError:
                    pass
        try:
            _write(os.path.join(self.looks_dir, FROM_DB),
                   json.dumps(sorted(now_names)).encode("utf-8"))
        except OSError:
            pass
        return sorted(now_names)

    def _read_db_ask(self, now):
        """(new look or None, acted) for the database's ask; the live time counts from when this screen first saw it."""
        if not getattr(self, "db_read", False):
            return None, False
        ask = self.db_ask or {}
        ask_id = str(ask.get("id") or "")[:64]
        if getattr(self, "db_seen", None) is None:
            # whatever was waiting at start-up is not a new ask
            self.db_seen = ask_id
            return None, True
        if not ask_id or ask_id == self.db_seen:
            return None, True
        self.db_seen = ask_id
        try:
            live_for = max(0.0, min(float(ask.get("live_for") or 0), LIVE_MAX_S))
        except (TypeError, ValueError):
            live_for = 0.0
        self.live_until = now + live_for
        look = ask.get("look")
        return (look if isinstance(look, str) and 0 < len(look) <= 80 else None), True

    def _read_ask(self):
        try:
            st = os.stat(self.ask_path)
        except OSError:
            return None, None
        stamp = (int(st.st_mtime), st.st_size)
        if stamp == self.stamp:
            return stamp, False
        self.stamp = stamp
        if st.st_size > ASK_MAX_BYTES:
            return stamp, {}
        try:
            with open(self.ask_path, encoding="utf-8") as fh:
                ask = json.load(fh)
        except (OSError, ValueError):
            return stamp, {}
        ask = ask if isinstance(ask, dict) else {}
        ask["_written"] = st.st_mtime
        return stamp, ask

    def poll(self, now):
        """A new look to use (its key), or None. Also starts or ends the live picture as the ask file says."""
        if now - self.poll_at < POLL_S and self.started:
            return None
        self.poll_at = now
        wanted, _acted = self._read_db_ask(now)
        if wanted:
            self.started = True
            return wanted
        stamp, ask = self._read_ask()
        first = not self.started
        self.started = True
        if not ask:
            return None
        try:
            live_for = max(0.0, min(float(ask.get("live_for") or 0), LIVE_MAX_S))
        except (TypeError, ValueError):
            live_for = 0.0
        self.live_until = ask["_written"] + live_for
        ask_id = str(ask.get("id") or "")[:64]
        if first or not ask_id or ask_id == self.seen_id:
            self.seen_id = ask_id or self.seen_id
            return None
        self.seen_id = ask_id
        look = ask.get("look")
        return look if isinstance(look, str) and 0 < len(look) <= 80 else None

    def live(self, now):
        return now < self.live_until

    def wants_frame(self, now):
        return self.live(now) and now - self.last_frame >= FRAME_GAP_S

    def write_frame(self, cv, now):
        """Copy the picture the screen shows now. Errors are swallowed: the screen matters more than its copy."""
        try:
            os.makedirs(self.logs_dir, exist_ok=True)
            _write(os.path.join(self.logs_dir, PICTURE), cv.png_bytes())
        except OSError:
            return False
        self.last_frame = now
        self.frames += 1
        return True

    def write_note(self, now, info, force=False):
        """The note the computer reads: what is on the screen and a beat that shows the screen is still running."""
        if not self.live(now) or (not force and now - self.last_note < BEAT_S):
            return False
        self.beat += 1
        note = dict(info or {})
        note.update({
            "beat": self.beat, "frames": self.frames,
            "live_left_s": int(max(0, self.live_until - now)),
            "picture_age_s": round(now - self.last_frame, 1) if self.frames else None
        })
        try:
            os.makedirs(self.logs_dir, exist_ok=True)
            _write(os.path.join(self.logs_dir, NOTE),
                   json.dumps(note, separators=(",", ":")).encode("utf-8"))
        except OSError:
            return False
        self.last_note = now
        return True


def choices(app):
    """The looks a person can pick from the computer, in the screen's own order, then their own ones."""
    from dvscreen import looks as looks_mod
    have = getattr(app, "looks", {}) or {}
    keys = [k for k in looks_mod.ORDER if k in have] + sorted(
        k for k in have if k.startswith("custom-"))
    return [{"key": k, "label": str(have[k].get("label") or k)[:40]} for k in keys]


def use_look(app, key):
    """Switch to the look the computer asked for; a look file that arrived a moment ago is read first."""
    from dvscreen import looks as looks_mod
    if key not in [c["key"] for c in choices(app)]:
        app.looks = looks_mod.all_looks(app.custom_looks)
    if key not in [c["key"] for c in choices(app)]:
        app.say("Deja Vu1 asked for a look this screen doesn't have yet", 4.0, bad=True)
        app.dirty = True
        return False
    inbox = getattr(app, "look_inbox", None)
    if isinstance(inbox, list) and key in inbox:
        # asked for by name from the computer: no need to ask again on the screen
        inbox.remove(key)
    if getattr(app, "overlay", None) == "new_look" and getattr(app, "overlay_arg", None) == key:
        app.overlay = None
    app.settings.set("look", key)
    app.say("Deja Vu1 switched to %s" % app.looks[key]["label"], 4.0)
    app.dirty = True
    return True


def info(app, asleep):
    """What the note tells the computer about the screen right now."""
    showing = app.look_key() if hasattr(app, "look_key") else app.settings.get("look")
    return {
        "look": app.settings.get("look"), "showing": showing, "page": getattr(app, "page", None),
        "overlay": getattr(app, "overlay", None), "asleep": bool(asleep), "w": app.w, "h": app.h,
        "looks": choices(app), "version": getattr(app, "version", None)
    }

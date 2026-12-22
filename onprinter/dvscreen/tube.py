"""
Play a Snapmaker error-code video on this screen ("Play here"), with the pictures made on the computer.

The screen has no video decoder and no browser, so Deja Vu1 on the computer (backend/screen_video.py) fetches the video
and sends small pictures over the home network; this file reads them, keeps a short queue and hands the right one to the
screen for the time. Where to ask comes from the computer's offer in Moonraker's database (namespace "dejavu1", key
"player"), read with the computer's other asks (remote.py).

The stream: b"DVS1", a u32 length and a JSON head (w, h, fps, title, duration, start, captions), then records of a kind
byte, a u32 length and the bytes: 0 a whole picture, 1 the change from the picture before (byte-wise XOR), both zlib of
RGB; 2 the end, with a JSON note ({"done": true} or {"why": words}).

Standard library only. Nothing here touches the printer: it only reads from the computer.
"""
import bisect
import collections
import json
import re
import struct
import threading
import time
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

CONNECT_S = 75.0               # the computer asks YouTube first, which can take a while
READ_S = 30.0
QUEUE_S = 2.0                  # pictures kept ready, in seconds of video
SKIP_S = 10                    # one press of back or forward
STALL_LIMIT = 3                # this many waits in STALL_WINDOW_S lower the picture rate
STALL_WINDOW_S = 20.0
RATES = (12, 8, 6)
_URL = re.compile(r"^http://[A-Za-z0-9.:\[\]-]{1,80}/api/screen-video/stream$")
_KEY = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
WATCH = "https://www.youtube.com/watch?v="


def offer_from(value):
    """The computer's offer, checked: {"url", "key"} when it can play videos, else None."""
    if not isinstance(value, dict) or value.get("v") != 1 or value.get("ready") is not True:
        return None
    url, key = str(value.get("url") or ""), str(value.get("key") or "")
    if not _URL.match(url) or not _KEY.match(key):
        return None
    return {"url": url, "key": key}


def video_id(address):
    """The YouTube id in a watch address (the links errors.py gives), or None."""
    if not isinstance(address, str) or not address.startswith(WATCH):
        return None
    vid = address[len(WATCH):len(WATCH) + 11]
    return vid if _ID.match(vid) else None


def _xor(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def _exact(reply, n):
    chunks, got = [], 0
    while got < n:
        part = reply.read(n - got)
        if not part:
            break
        chunks.append(part)
        got += len(part)
    return b"".join(chunks)


class Stream:
    """One open stream from the computer, read on a thread of its own. `take(i)` gives picture i when it is ready."""

    def __init__(self, offer, vid, start=0.0, fps=RATES[0], opener=urlopen, run=True):
        self.offer, self.vid, self.start, self.fps = offer, vid, max(0.0, float(start)), int(fps)
        self.opener = opener
        self.state = "connecting"          # connecting, playing, ended, failed
        self.why = ""
        self.head = None
        self.done = 0                      # pictures decoded so far
        self.frames = collections.deque()
        self.cond = threading.Condition()
        self.stopped = False
        self.reply = None
        if run:
            threading.Thread(target=self.run, daemon=True).start()

    def address(self):
        return self.offer["url"] + "?" + urlencode({"v": self.vid, "t": "%.1f" % self.start, "fps": self.fps,
                                                    "key": self.offer["key"]})

    def _fail(self, why):
        with self.cond:
            if self.state != "ended":
                self.state, self.why = "failed", why
            self.cond.notify_all()

    def run(self):
        try:
            self._run()
        except Exception:                # noqa: BLE001 - whatever went wrong, the player hears about it and stops waiting
            self._fail("The video could not be read.")

    def _run(self):
        try:
            self.reply = self.opener(self.address(), timeout=CONNECT_S)
        except HTTPError as exc:
            try:
                why = json.loads(exc.read(4096).decode("utf-8", "replace")).get("error")
            except (OSError, ValueError, AttributeError):
                why = None
            return self._fail(str(why or "Deja Vu1 refused this video (%s)." % exc.code)[:240])
        except (URLError, OSError, ValueError):
            # Videos are the one thing that needs Deja Vu1 running on a computer (it fetches them and makes the
            # pictures), so say that plainly, and say the rest of the screen does not.
            return self._fail("Videos are made by Deja Vu1 on a computer, and it isn't answering. Start it there and "
                              "let Python through its firewall, or scan the code to watch on your phone. The rest of "
                              "this screen works without it.")
        try:
            self._read()
        except (OSError, ValueError, struct.error, zlib.error):
            if not self.stopped:
                self._fail("The video stopped arriving before it finished.")
        finally:
            try:
                self.reply.close()
            except (OSError, AttributeError):
                pass

    def _read(self):
        r = self.reply
        if _exact(r, 4) != b"DVS1":
            raise ValueError("not a video stream")
        n = struct.unpack("<I", _exact(r, 4))[0]
        if n > 2 * 1024 * 1024:
            raise ValueError("head too long")
        head = json.loads(_exact(r, n).decode("utf-8"))
        w, h, fps = int(head["w"]), int(head["h"]), int(head["fps"])
        if not (0 < w <= 480 and 0 < h <= 320 and 1 <= fps <= 30):
            raise ValueError("bad size")
        cues = [c for c in head.get("captions") or [] if isinstance(c, list) and len(c) == 3]
        head["captions"], head["starts"] = cues, [float(c[0]) for c in cues]
        size, cur = w * h * 3, None
        with self.cond:
            self.head, self.fps, self.state = head, fps, "playing"
            self.cond.notify_all()
        keep = max(4, int(QUEUE_S * fps))
        while not self.stopped:
            top = _exact(r, 5)
            if len(top) < 5:
                break
            kind, n = struct.unpack("<BI", top)
            if n > size + 1024:
                raise ValueError("record too long")
            data = _exact(r, n)
            if len(data) < n:
                break
            if kind == 2:
                note = json.loads(data.decode("utf-8", "replace") or "{}")
                if note.get("why"):
                    return self._fail(str(note["why"])[:240])
                break
            raw = zlib.decompress(data)
            if len(raw) != size or (kind == 1 and cur is None):
                raise ValueError("bad picture")
            cur = raw if kind == 0 else _xor(cur, raw)
            with self.cond:
                while len(self.frames) >= keep and not self.stopped:
                    self.cond.wait(0.5)          # the screen is behind or paused: wait, and the computer waits too
                self.frames.append((self.done, (w, h, cur)))
                self.done += 1
                self.cond.notify_all()
        with self.cond:
            if self.state == "playing":
                self.state = "ended"
            self.cond.notify_all()

    def take(self, index):
        """The newest picture at or before `index`, or None when none is ready yet; older ones are dropped."""
        pick = None
        with self.cond:
            while self.frames and self.frames[0][0] <= index:
                pick = self.frames.popleft()
            if pick is not None:
                self.cond.notify_all()
        return pick

    def waiting(self):
        with self.cond:
            return not self.frames

    def stop(self):
        with self.cond:
            self.stopped = True
            self.cond.notify_all()
        try:
            if self.reply is not None:
                self.reply.close()
        except (OSError, AttributeError):
            pass


class Player:
    """What the screen shows for a video: the picture for the time, pause, back and forward, captions, honest waits."""

    def __init__(self, offer, vid, title="", clock=time.monotonic, make=None):
        self.offer, self.vid, self.title = offer, vid, title or "Snapmaker's video"
        self.clock, self.make = clock, make or Stream
        self.rate = 0
        self.picture = None
        self.position = 0.0
        self.paused_at = None
        self.note = ""
        self.stalls = []
        self.open(0.0)

    def open(self, start):
        if getattr(self, "stream", None) is not None:
            self.stream.stop()
        self.stream = self.make(self.offer, self.vid, start, RATES[self.rate])
        self.base, self.began, self.shown = float(start), None, -1
        self.position = float(start)
        self.waited_from = None

    @property
    def head(self):
        return self.stream.head

    @property
    def state(self):
        s = self.stream.state
        if s == "ended" and not self.stream.waiting():
            s = "playing"                  # every picture has come, but the last ones are still to be shown
        if s == "playing" and self.paused_at is not None:
            return "paused"
        if s == "playing" and (self.began is None or self.waited_from is not None):
            return "waiting"
        return s

    def duration(self):
        return float((self.head or {}).get("duration") or 0)

    def tick(self, now=None):
        """Move to the picture for now. Returns True when the picture changed."""
        now = self.clock() if now is None else now
        s = self.stream
        if s.head is None or self.paused_at is not None:
            return False
        fps = s.fps
        if self.began is None:
            if s.waiting():
                return False
            self.began = now
        if self.waited_from is not None:
            if s.waiting():
                return False
            self.began += now - self.waited_from        # the clock stood still while the pictures were late
            self.waited_from = None
        index = int((now - self.began) * fps)
        got = s.take(index)
        if got is None:
            if s.waiting() and s.state == "playing" and s.done <= index:
                self.waited_from = now
                self.stall(now)
            return False
        i, pic = got
        if i == self.shown:
            return False
        self.shown, self.picture = i, pic
        self.position = self.base + i / float(fps)
        return True

    def stall(self, now):
        self.stalls = [t for t in self.stalls if now - t < STALL_WINDOW_S] + [now]
        if len(self.stalls) >= STALL_LIMIT and self.rate < len(RATES) - 1:
            self.rate += 1
            self.stalls = []
            self.note = "Fewer pictures a second, so it plays without stopping"
            self.open(self.position)

    def toggle(self, now=None):
        now = self.clock() if now is None else now
        if self.paused_at is None:
            self.paused_at = now
        else:
            if self.began is not None:
                self.began += now - self.paused_at
            self.paused_at = None

    def skip(self, seconds):
        end = self.duration()
        to = self.position + seconds
        to = max(0.0, min(to, end - 1)) if end else max(0.0, to)
        self.paused_at = None
        self.open(to)

    def caption(self):
        head = self.head or {}
        starts = head.get("starts") or []
        if not starts:
            return ""
        i = bisect.bisect_right(starts, self.position) - 1
        if i < 0:
            return ""
        s, e, words = head["captions"][i]
        return str(words) if float(s) <= self.position <= float(e) + 0.4 else ""

    def close(self):
        self.stream.stop()


def clock_words(seconds):
    seconds = max(0, int(seconds))
    return "%d:%02d" % (seconds // 60, seconds % 60)

"""Keeps the screen running when something in it fails: a number missing from an
answer, a file with an odd name, an unplugged sound adapter.

An error is logged and the page or button that caused it drops back to Home
with a short note. Only a screen that can't draw at all, pass after pass, stops
itself (CRASH_EXIT) so that scripts/screen-keeper.sh can start a new copy.

The log is one small file in the screen's config folder (TROUBLE_FILE, at most
LOG_MAX bytes). It is still there after a restart, and Deja Vu1 on a computer
reads it to say why the screen stopped.
"""

import os
import threading
import time
import traceback

TROUBLE_FILE = "screen-trouble.log"
LOG_MAX = 40 * 1024          # bytes: past this the file is cut back to its newest half
KEEP = 40                    # surprises kept in memory
# the same surprise is written once a minute at most, however often it happens
SAME_QUIET_S = 60.0
CRASH_EXIT = 5               # exit code: the screen could not draw at all, start a fresh copy of it
PASSES_BEFORE_STOP = 40      # passes in a row that drew nothing before the screen stops itself


def words_for(exc):
    """One plain line for a surprise: its kind, what it said, and the file and
    line inside the screen that met it."""
    kind = type(exc).__name__
    said = " ".join(str(exc).split())[:160]
    spot = ""
    tb = getattr(exc, "__traceback__", None)
    if tb is not None:
        frames = traceback.extract_tb(tb)
        ours = [f for f in frames if "dvscreen" in f.filename.replace("\\", "/")]
        pick = (ours or frames)[-1] if (ours or frames) else None
        if pick is not None:
            spot = " (%s:%s)" % (os.path.basename(pick.filename), pick.lineno)
    return ("%s: %s%s" % (kind, said, spot)) if said else ("%s%s" % (kind, spot))


class Trouble:
    """What went wrong inside the screen: kept in memory (for the screen's own
    pages) and in a small file."""

    def __init__(self, path=None, clock=time.time):
        self.path = path
        self.clock = clock
        self.lock = threading.Lock()
        self.recent = []           # [(when, where, words)], newest last
        self.count = 0             # surprises since this copy started
        # surprises that were the same as the last one and not written again
        self.repeats = 0
        self._last = None          # (where, words, when it was written)

    def note(self, where, exc=None, words=None):
        """Write one error down. Returns the words used."""
        said = words if words is not None else words_for(exc)
        now = self.clock()
        with self.lock:
            self.count += 1
            if (self._last and self._last[:2] == (where, said)
                    and now - self._last[2] < SAME_QUIET_S):
                self.repeats += 1
                return said
            self._last = (where, said, now)
            self.recent.append((now, where, said))
            del self.recent[:-KEEP]
            self._write(now, where, said)
        return said

    def last(self):
        """(where, words) of the newest surprise, or None."""
        with self.lock:
            return self.recent[-1][1:] if self.recent else None

    def _write(self, now, where, said):
        if not self.path:
            return
        line = "%s  %s: %s\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
            where,
            said,
        )
        try:
            if os.path.exists(self.path) and os.path.getsize(self.path) > LOG_MAX:
                with open(self.path, "rb") as fh:
                    fh.seek(-(LOG_MAX // 2), os.SEEK_END)
                    # the first line is cut in half: drop it
                    tail = fh.read().split(b"\n", 1)[-1]
                tmp = self.path + ".tmp"
                with open(tmp, "wb") as fh:
                    fh.write(tail)
                os.replace(tmp, self.path)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(line)
        except OSError:
            # full disk or read-only folder: go on without the log
            pass


def attempt(trouble, where, fn, *args, **kwargs):
    """Run fn. Returns (True, its answer), or (False, None) after writing the surprise down."""
    try:
        return True, fn(*args, **kwargs)
    except Exception as exc:  # any surprise: the screen has to stay up
        trouble.note(where, exc)
        return False, None


def shielded(trouble, where, fn):
    """fn, safe to hand to a thread: errors go to the log."""
    def run():
        attempt(trouble, where, fn)
    return run


class Streak:
    """Counts passes in a row that drew nothing. One good pass sets it back to zero."""

    def __init__(self, limit=PASSES_BEFORE_STOP):
        self.limit = limit
        self.n = 0

    def bad(self):
        """Count a bad pass. True once there have been `limit` in a row."""
        self.n += 1
        return self.n >= self.limit

    def good(self):
        self.n = 0

    @property
    def tripped(self):
        return self.n >= self.limit

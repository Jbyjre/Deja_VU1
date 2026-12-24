"""Where Deja Vu1's messages go, for every way it can be started.

- No window: under pythonw.exe on Windows sys.stdout and sys.stderr are None,
  and the web server's one line per command raised an error in the middle of
  the reply. `ensure_streams` opens a log file instead
  (<data>/logs/<name>.log).
- A paused window: a click inside a Windows console starts "Quick Edit"
  selection, and the program stops at its next line until a key is pressed.
  `buffered` writes from a background thread, and `disable_quick_edit` switches
  the mode off.
- A broken stream: a closed pipe or full disk drops the line.
"""

import atexit
import os
import queue
import sys
import threading
import time

LOG_LIMIT = 1024 * 1024          # a log over this size keeps only its newest half at the next start


def _trim(path, limit=LOG_LIMIT):
    try:
        if os.path.getsize(path) <= limit:
            return
        with open(path, "rb") as f:
            f.seek(-limit // 2, os.SEEK_END)
            tail = f.read()
        with open(path, "wb") as f:
            f.write(tail)
    except OSError:
        pass


def log_path(data_dir, name):
    return os.path.join(data_dir, "logs", name + ".log")


def ensure_streams(data_dir, name):
    """Open a log file for a program started without output streams. Returns its
    path, or None when the streams already work."""
    missing = [s for s in ("stdout", "stderr") if not _usable(getattr(sys, s, None))]
    if not missing:
        return None
    path = log_path(data_dir, name)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _trim(path)
        out = open(path, "a", encoding="utf-8", errors="replace", buffering=1)
    except OSError:
        out = _Nowhere()
        path = None
    for s in missing:
        setattr(sys, s, out)
    if path:
        out.write(
            time.strftime("\n%Y-%m-%d %H:%M:%S ")
            + f"Started without a window; messages go here (pid {os.getpid()})\n")
    return path


def _usable(stream):
    if stream is None:
        return False
    try:
        stream.fileno()
    except (AttributeError, OSError, ValueError):
        # No file descriptor (a test's StringIO, an IDE's console) still writes fine.
        return hasattr(stream, "write")
    return True


class _Nowhere:
    encoding = "utf-8"

    def write(self, text):
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


class _Buffered:
    """A stream that writes from its own thread, so the caller doesn't wait."""

    def __init__(self, stream):
        self._stream = stream
        self._lines = queue.SimpleQueue()
        self._idle = threading.Event()
        self._idle.set()
        self.encoding = getattr(stream, "encoding", None) or "utf-8"
        threading.Thread(target=self._run, name="console-writer", daemon=True).start()

    def write(self, text):
        if text:
            self._idle.clear()
            self._lines.put(text)
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        try:
            return self._stream.isatty()
        except (AttributeError, OSError, ValueError):
            return False

    def fileno(self):
        return self._stream.fileno()

    def drain(self, timeout=1.0):
        """Wait a moment for queued lines to be written (at exit)."""
        self._idle.wait(timeout)

    def _run(self):
        while True:
            text = self._lines.get()
            try:
                self._stream.write(text)
                self._stream.flush()
            except Exception:
                # drop the line
                pass
            if self._lines.empty():
                self._idle.set()


def buffered():
    """Stop sys.stdout and sys.stderr from blocking the caller. Safe to call
    twice."""
    for s in ("stdout", "stderr"):
        current = getattr(sys, s, None)
        if current is None or isinstance(current, _Buffered):
            continue
        wrapped = _Buffered(current)
        setattr(sys, s, wrapped)
        atexit.register(wrapped.drain)


def write(text, stream=None):
    """One line to stderr (or the stream given), ignoring write errors."""
    try:
        target = stream or sys.stderr
        if target is not None:
            target.write(text)
    except Exception:
        pass


def disable_quick_edit():
    """Switch off Quick Edit in this program's Windows console, so a click inside
    it doesn't pause Deja Vu1. Selecting text then needs the window menu's Edit
    > Mark. Returns True when it was switched off."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)          # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # no console (background start): nothing to pause
            return False
        quick_edit, extended = 0x0040, 0x0080        # ENABLE_QUICK_EDIT_MODE, ENABLE_EXTENDED_FLAGS
        return bool(kernel32.SetConsoleMode(handle, (mode.value & ~quick_edit) | extended))
    except Exception:
        return False

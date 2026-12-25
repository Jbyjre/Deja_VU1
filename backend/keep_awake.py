"""Keeps a Mac awake while a print runs or a slice or download is under way.

A Mac nobody touches goes to sleep, and then the camera check, the time-lapse
and the page on a phone stop although the printer goes on. macOS brings
caffeinate for this. With -s it only counts on mains power, so a print doesn't
empty a MacBook's battery; closing the lid still puts a MacBook to sleep.
"""

import os
import subprocess
import sys

CAFFEINATE = "/usr/bin/caffeinate"
_holding = None


def hold(reasons):
    """Called every half minute with what is under way (idle_stop.busy)."""
    global _holding
    if sys.platform != "darwin":
        return
    if _holding is not None and _holding.poll() is not None:
        _holding = None
    if reasons and _holding is None:
        try:
            _holding = subprocess.Popen([CAFFEINATE, "-s", "-w", str(os.getpid())],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
        except OSError:
            pass  # the Mac sleeps as it is set to
    elif not reasons and _holding is not None:
        _holding.terminate()
        _holding = None

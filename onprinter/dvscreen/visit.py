"""
The way back from Snapmaker's screen.

"Snapmaker's screen" in Deja Vu1's settings hands the printer's screen to Snapmaker's own program, for what only it can do
(Local Update, the account, its wizards, the Root Access switch). Before this file, the way back was a printer restart or
"Put it on my printer" from a computer. Now the keeper starts this watcher as it hands over, and the watcher brings Deja
Vu1's screen back when either of these happens:

- **The computer asks:** Deja Vu1's Printer screen page leaves a new id in Moonraker's database (namespace "dejavu1", key
  "back"). An id that was already there when the watcher started is not an ask.
- **A hold on the screen:** a finger held in the bottom left corner (CORNER pixels square) for HOLD_S seconds. The watcher
  only reads the touch panel; Snapmaker's program still gets every touch. If that program keeps the panel to itself, the
  hold is not seen, and the computer or a restart still bring the screen back.

Coming back runs start.sh, the same steps that put the screen on in the first place, so nothing new is done to the
printer. The watcher stops by itself when the flag file is gone (something else already brought a screen back).
Standard library only.
"""
import argparse
import os
import subprocess
import sys
import time

from dvscreen import moon
from dvscreen import settings as settings_mod

FLAG = os.environ.get("DEJAVU_FLAG", "/tmp/dejavu1-use-stock")
DB_NAMESPACE = "dejavu1"
CORNER = 80          # pixels from the bottom left corner that count as the corner
HOLD_S = 5.0         # how long a finger stays there
ASK_EVERY_S = 2.0    # how often Moonraker's database is read
QUIET_S = 8.0        # touches in the first seconds after the hand-over are not a hold


class Watcher:
    def __init__(self, client, touch=None, height=320, flag=FLAG, clock=time.monotonic):
        self.client, self.touch, self.height, self.flag, self.clock = client, touch, height, flag, clock
        # the id waiting when the watcher started; None until Moonraker has answered once
        self.first_id = None
        self.seen_db = False
        self.asked_at = -1e9
        self.held_since = None
        self.started = clock()

    def asked(self, now):
        """True once the computer has left a new id under "back"."""
        if now - self.asked_at < ASK_EVERY_S:
            return False
        self.asked_at = now
        found, value = self.client.db_get(DB_NAMESPACE, "back")
        if found is None:
            return False
        ask_id = str(value.get("id") or "")[:64] if found and isinstance(value, dict) else ""
        if not self.seen_db:
            self.seen_db, self.first_id = True, ask_id
            return False
        return bool(ask_id) and ask_id != self.first_id

    def held(self, events, now):
        """Feed touch events; True once a finger has stayed in the bottom left corner for HOLD_S seconds."""
        for kind, x, y in events:
            inside = x < CORNER and y >= self.height - CORNER
            if kind == "up" or not inside:
                self.held_since = None
            elif kind == "down" and now - self.started >= QUIET_S:
                # only a fresh press counts: a finger still down from the corner hold
                self.held_since = now
                #                             that opened Snapmaker's screen must not bring Deja Vu1's straight back
        return self.held_since is not None and now - self.held_since >= HOLD_S

    def step(self, now):
        """'gone' when the flag is gone, 'back' when someone asked to come back, else None."""
        if not os.path.exists(self.flag):
            return "gone"
        events = []
        if self.touch is not None:
            if self.touch.wait(0.2):
                events = self.touch.events()
        if self.held(events, now):
            return "back"
        if self.asked(now):
            return "back"
        return None


def come_back(start_script, log=None):
    """Run start.sh on its own, so it outlives this watcher (start.sh stops every Deja Vu1 copy it finds first)."""
    out = open(log, "ab") if log else subprocess.DEVNULL
    try:
        subprocess.Popen(["sh", start_script], stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                         start_new_session=True, close_fds=True)
    finally:
        if log:
            out.close()


def run(config_dir, start_script, log=None):
    st = settings_mod.Settings(os.path.join(config_dir, "screen.json"))
    client = moon.Moonraker(st.get("moonraker"), api_key=st.get("moonraker_key") or None)
    touch, height = None, 320
    try:
        from dvscreen import device
        height = int(st.get("height") or 320)
        touch = device.Touch(st.get("touch"), 480, height, bool(st.get("swap_xy")),
                             bool(st.get("invert_x")), bool(st.get("invert_y")))
    except (OSError, ValueError, TypeError):
        touch = None
    w = Watcher(client, touch, height)
    print(time.strftime("%c"),
          "waiting to bring Deja Vu1's screen back (the app, or a 5 second hold in the bottom left "
          "corner%s)" % ("" if touch else "; the touch panel couldn't be read, so only the app"),
          flush=True)
    while True:
        what = w.step(time.monotonic())
        if what == "gone":
            print(time.strftime("%c"),
                  "a screen was brought back another way; the watcher stops",
                  flush=True)
            return 0
        if what == "back":
            print(time.strftime("%c"), "bringing Deja Vu1's screen back", flush=True)
            come_back(start_script, log)
            return 0
        if touch is None:
            time.sleep(0.5)


def main(argv=None):
    p = argparse.ArgumentParser(prog="dvscreen.visit")
    p.add_argument("--config", default="/home/lava/printer_data/config/dejavu1")
    p.add_argument("--start", required=True, help="start.sh, run to bring Deja Vu1's screen back")
    p.add_argument("--log", default=None)
    a = p.parse_args(argv)
    return run(a.config, a.start, a.log)


if __name__ == "__main__":
    sys.exit(main())

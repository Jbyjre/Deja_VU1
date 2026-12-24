"""
The screen's main loop, in pieces that can each fail without ending the screen.

Each pass listens for a touch, acts on it, keeps the clocks and the computer's asks, then draws if anything changed.
Before this file one surprise in any of those ended the program, and three of them in ten minutes gave the printer
back to Snapmaker's screen. Now every piece runs inside safety.attempt: a surprise is written down (safety.py), a
page or button that met one is dropped back to Home with a note on the screen, and the loop goes on. Only a screen
that cannot read its touch panel or cannot draw anything at all, pass after pass, stops itself with CRASH_EXIT, and
the keeper starts a fresh copy.

The reader thread (moon.Poller) is watched here too: one that ended or went quiet is replaced.
"""

import os
import time

from . import moon, remote, safety

# a reader that has not finished a pass for this long is replaced (each pass is bounded by timeouts)
POLLER_STALL_S = 30.0
URL_EVERY_S = 30.0          # how often the phone page's address is looked up again


class Loop:
    def __init__(self,
                 app,
                 st,
                 fb,
                 cv,
                 touch,
                 light,
                 client,
                 asks,
                 heart,
                 corner,
                 trouble,
                 stock_flag,
                 gone=lambda: False,
                 url_for=None,
                 ask_stock=None,
                 clock=None,
                 nap=None):
        # The clock and the nap are looked up in `time` each time they are used (not fixed here), so a test that swaps
        # them, as the old loop allowed, still steers this one.
        clock = clock or (lambda: time.time())
        nap = nap or (lambda seconds: time.sleep(seconds))
        self.app, self.st, self.fb, self.cv, self.touch, self.light = app, st, fb, cv, touch, light
        self.client, self.asks, self.heart, self.corner, self.trouble = client, asks, heart, corner, trouble
        self.stock_flag = stock_flag
        self.gone = gone                    # True once the keeper that started this copy has ended
        self.url_for = url_for              # () -> the phone page's address, or ""
        self.ask_stock = ask_stock or (lambda _why: None)
        self.clock, self.nap = clock, nap
        self.stop_code = None               # set by the signal handlers
        # set by the reader thread when something on the printer needs a look
        self.wake = False
        self.last_touch = clock()
        self.asleep = False
        self.swallow = False                # the touch that woke the screen does nothing else
        self.last_frame = 0.0
        self.last_url = clock()
        self.drag_y = 0
        self.hinted = False
        self.streaks = {"touch": safety.Streak(), "draw": safety.Streak()}
        self.poller = None
        self.start_poller()
        app.poll_now = self.ask_again       # the offline page's Try now

    # -- the reader thread ------------------------------------------------------------------------------------------
    def changed(self, new):
        if self.app.update(new):
            self.wake = True

    def start_poller(self, old=None):
        poller = moon.Poller(self.client, self.changed, trouble=self.trouble)
        if old is not None:
            old.stop_flag.set()
            old.kick.set()
            poller.asleep, poller.fast, poller.good = old.asleep, old.fast, old.good
        poller.start()
        self.poller = poller

    def ask_again(self):
        self.poller.kick.set()

    def keep_reader_alive(self):
        p = self.poller
        if not p.is_alive() or p.clock() - p.beat > POLLER_STALL_S:
            self.trouble.note("the printer reader", words="had stopped, so a new one was started")
            self.start_poller(p)

    # -- one pass ---------------------------------------------------------------------------------------------------
    def attempt(self, where, fn, *args):
        return safety.attempt(self.trouble, where, fn, *args)

    def step(self):
        """One pass. Returns the code to end with, or None to go on. Never raises."""
        app = self.app
        if self.stop_code is not None:
            return self.stop_code
        if app.exit_code is not None:
            return app.exit_code
        if self.gone():
            # the keeper is gone: a copy on its own would fight the next one for the screen
            return 0
        self.attempt("keeping the printer reader going", self.keep_reader_alive)
        events = self.listen()
        if self.streaks["touch"].tripped:
            return safety.CRASH_EXIT
        now = self.clock()
        self.attempt("waking the screen", self.wake_for, events, now)
        for kind, x, y in events:
            ok, _ = self.attempt("handling a touch", self.one_touch, kind, x, y, now)
            if not ok and kind == "up":
                self.attempt("saying a button failed", app.say,
                             "That button hit a problem, so it was skipped.", 4.0, True)
        self.attempt("sleeping and waking", self.settle, now, bool(events))
        self.attempt("the screen's clock", app.tick, now)
        self.attempt("the computer's asks", self.asks_and_look, now)
        self.attempt("the reader's pace", self.reader_pace)
        self.attempt("the phone page's address", self.phone_address, now)
        self.attempt("the heartbeat", self.heart.beat, now)
        code = self.attempt("the corner hold", self.corner_hold, now)[1]
        if code is not None:
            return code
        if os.path.exists(self.stock_flag):
            app.exit_code = 3       # Deja Vu1 on a phone or computer asked for Snapmaker's screen
            return 3
        self.draw(now)
        if self.streaks["draw"].tripped:
            return safety.CRASH_EXIT
        return app.exit_code

    def run(self):
        while True:
            code = self.step()
            if code is not None:
                self.poller.stop_flag.set()
                return code

    # -- the pieces ---------------------------------------------------------------------------------------------------
    def pace(self):
        ok, wait = self.attempt("working out how long to wait", self.app.wait_time)
        wait = wait if ok and isinstance(wait, (int, float)) else 0.2
        if self.app.tube_moving():
            # A video: wait only for what is left of this picture's time, or the drawing itself slows the film down.
            wait = max(0.005, wait - max(0.0, self.clock() - self.last_frame))
        return wait

    def listen(self):
        """The touches since the last pass, waiting for them for as long as the screen can afford to."""
        wait = self.pace()
        if not self.touch:
            self.nap(wait)
            return []
        ok, events = self.attempt("reading the touch panel", lambda: self.touch.events()
                                  if self.touch.wait(wait) else [])
        if ok:
            self.streaks["touch"].good()
            return events
        self.streaks["touch"].bad()
        self.nap(0.2)               # a broken panel must not turn the loop into a busy one
        return []

    def wake_for(self, events, now):
        if events:
            self.last_touch = now
            if self.asleep:
                self.asleep, self.swallow = False, True
                self.light.power(True)
                self.poller.asleep = False
                self.poller.kick.set()
                self.app.dirty = True

    def one_touch(self, kind, x, y, now):
        app = self.app
        self.corner.feed(kind, x, y, now)
        app.touch_event(kind, x, y)
        if self.swallow:
            if kind == "up":
                self.swallow = False
            return
        if kind == "down":
            app.press(x, y)
            self.drag_y = y
        elif kind == "move" and (app.pressed is None or abs(y - app.pressed[3]) > 12):
            app.drag(y - self.drag_y)
            self.drag_y = y
        elif kind == "up":
            app.release(x, y)

    def settle(self, now, touched):
        """The reader's wake-up, then the dim clock face or the dark screen after a while without a touch."""
        app, st = self.app, self.st
        if self.wake:
            self.wake = False
            self.last_touch = now
            if self.asleep:
                self.asleep = False
                self.light.power(True)
                self.poller.asleep = False
        minutes = st.get("sleep_minutes") or 0
        busy = app.state.get("state") in ("printing", "paused")
        if not self.asleep and not app.glance and minutes and now - self.last_touch > minutes * 60 \
                and app.overlay not in ("error", "clip", "tube"):
            if busy and st.get("glance"):
                # a dim clock face instead of a dark screen while a print runs
                app.glance = True
                self.light.level(0.25)
                app.dirty = True
            else:
                self.asleep = True
                self.light.power(False)
                self.poller.asleep = True
        if (app.glance
                and (touched or not busy or app.state.get("state") == "paused" or app.overlay)):
            # a tap, a pause or a problem brings the full screen back
            app.glance = False
            self.light.level(st.get("brightness"))
            app.dirty = True

    def asks_and_look(self, now):
        wanted = self.asks.poll(now)
        # where the computer sends videos (tube.py)
        self.app.video_offer = getattr(self.asks, "player", None)
        if wanted:
            remote.use_look(self.app, wanted)
        take = getattr(self.asks, "take_video", None)
        sent = take() if take else None
        if sent:
            # someone at the computer wants to see it, so a dark screen lights up
            self.wake = True
            self.app.tube_sent(sent)

    def reader_pace(self):
        fast = self.app.wants_fast()
        if fast != self.poller.fast:
            self.poller.fast = fast
            self.poller.kick.set()

    def phone_address(self, now):
        if self.url_for and now - self.last_url > URL_EVERY_S:
            self.last_url = now
            self.app.phone_url = self.url_for() or self.app.phone_url

    def corner_hold(self, now):
        held = self.corner.state(now)
        if held == "go":
            self.ask_stock("a corner of Deja Vu1's screen was held")
            self.app.exit_code = 3
            return 3
        if held == "hint" and not self.hinted:
            self.app.say("Keep holding for Snapmaker's screen", 5.0)
            self.app.dirty = True
        self.hinted = held == "hint"
        return None

    # -- drawing --------------------------------------------------------------------------------------------------
    def due(self, now):
        """True when a frame is worth drawing. A frame costs tens of milliseconds of Python on the printer, so it is drawn
        only when something on it changed; the clock in the corner needs one frame a minute. Small animations add a few
        frames a second while something moves (one a second with motion set to light, none with it off)."""
        app = self.app
        toast_over = app.toast and app.clock() > app.toast[1]
        moving = app.animating() and now - self.last_frame > app.frame_gap()
        return (not self.asleep
                and bool(app.dirty or toast_over or moving or now - self.last_frame > 20.0))

    def paint(self):
        """Draw the screen and send it to the panel. A page that can't be drawn is replaced by Home, and if Home can't
        be drawn either, by a plain page that says so. True when something reached the panel."""
        app, cv = self.app, self.cv
        ok, _ = self.attempt("drawing the screen", app.render, cv)
        if not ok:
            app.recover()
            ok, _ = self.attempt("drawing Home", app.render, cv)
        if not ok:
            seen = self.trouble.last()
            ok, _ = self.attempt("drawing the problem page", app.render_trouble, cv,
                                 seen[1] if seen else "")
            if ok:
                # drawn again when a reading or a touch changes something, or within 20 seconds
                app.dirty = False
        if not ok:
            return False
        ok, _ = self.attempt("sending the picture to the screen", self.fb.show, cv)
        if not ok:
            app.dirty = True        # nothing reached the panel: try again on the next pass
        return ok

    def draw(self, now):
        app, asks = self.app, self.asks
        shown = None
        ok, due = self.attempt("working out whether to draw", self.due, now)
        if ok and due:
            shown = self.paint()
            self.last_frame = now
            if shown:
                self.attempt("copying the screen for the computer", self.share_frame, now)
        elif ok:
            self.attempt("copying an idle screen for the computer", self.share_idle, now)
        if shown is None:
            pass
        elif shown:
            self.streaks["draw"].good()
        else:
            self.streaks["draw"].bad()
            self.nap(0.1)
        self.attempt("the screen's note for the computer", self.share_note, now)

    def share_frame(self, now):
        asks = self.asks
        if asks.wants_frame(now):
            asks.write_frame(self.cv, now)
            asks.write_note(now, remote.info(self.app, self.asleep), force=True)

    def share_idle(self, now):
        asks = self.asks
        if (asks.live(now) and (not asks.frames or now - asks.last_frame > 10.0)
                and asks.wants_frame(now)):
            # an idle screen: copy what it shows, so a new watcher sees it at once
            asks.write_frame(self.cv, now)
            asks.write_note(now, remote.info(self.app, self.asleep), force=True)

    def share_note(self, now):
        asks = self.asks
        if asks.live(now) and now - asks.last_note >= remote.BEAT_S:
            asks.write_note(now, remote.info(self.app, self.asleep))

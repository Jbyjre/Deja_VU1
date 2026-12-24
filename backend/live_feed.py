"""The dashboard's live data. One background thread keeps every printer's state in
memory and wakes connected browsers when something changes.

It ticks every 250 ms because Klipper sends subscribed objects to Moonraker on
a fixed 0.25 s timer (SUBSCRIPTION_REFRESH_TIME in klippy/webhooks.py).
moonraker_client holds the real printers' WebSockets and merges their updates;
a simulated printer moves on through mock_moonraker.advance().

Each tick also looks for changes: a print that started, paused, finished,
failed or was cancelled runs the automation rules, records time-lapse frames,
and advances the queue. Events are numbered, so a browser that reconnects can
tell what it missed. Simulated printers trigger these only while someone uses
demo data, and don't touch the real filament inventory.
"""

import os
import threading
import time
from collections import deque
from datetime import datetime

import automations
import modules
import storage
import tester
import cost_calculator
import filament_inventory
import fleet
import logbook
import black_box
import layer_watch
import mock_moonraker
import print_queue
import print_record
import print_track
import recall
import timelapse

TICK_SECONDS = 0.25
# with no page open: one look every two seconds
QUIET_TICK_SECONDS = 2.0
DEMO_ACTIVE_SECONDS = 120
CHAMBER_SAMPLE_SECONDS = 5
CHAMBER_SAMPLES = 360          # 30 minutes at one sample per 5 s

_cond = threading.Condition()
_cache = {}                    # printer_id -> {"seq", "t", "state"}
_events = deque(maxlen=200)
_event_seq = 0
_seq = 0
_fleet = {"seq": 0, "t": 0.0, "printers": []}
_climate = {}                  # printer_id -> deque of samples
_prev_state = {}
# printer_id -> the codes being shown now, so each is announced and recorded once
_problems_seen = {}
_detect_lock = threading.RLock()   # the feed thread and request threads both detect changes
_demo_seen_at = 0.0
_DATA_DIR = storage.DATA_DIR
_STATE_PATH = os.path.join(_DATA_DIR, "live_state.json")
REMEMBER_HOURS = 6             # a print state older than this is not carried over a restart
_remembered = {}               # printer_id -> {"state", "file", "at"}: real printers, kept on disk
_checked_restart = set()       # printers whose state from before this start has been looked at
_thread = None
_running = False
_tick_listeners = []           # told about every tick (the sandbox's scenario clock)


def mark_demo_seen():
    """Someone just asked for demo data; simulated side effects may run."""
    global _demo_seen_at
    _demo_seen_at = time.time()


def demo_active():
    return time.time() - _demo_seen_at <= DEMO_ACTIVE_SECONDS


# Reading the cache (what the WebSocket and the polling fallback serve)

def snapshot(printer_id):
    with _cond:
        entry = _cache.get(printer_id)
    if entry is None:
        refresh(printer_id)
        with _cond:
            entry = _cache[printer_id]
    return dict(entry)


def fleet_snapshot():
    with _cond:
        if not _fleet["printers"]:
            pass
        else:
            return dict(_fleet)
    _refresh_fleet()
    with _cond:
        return dict(_fleet)


def climate(printer_id):
    with _cond:
        return list(_climate.get(printer_id, []))


def events_since(event_id):
    with _cond:
        return [e for e in _events if e["id"] > event_id]


def last_event_id():
    with _cond:
        return _event_seq


def wait_for_change(last_seq, last_event, timeout):
    """Block until the state sequence or event id moves on, or timeout."""
    with _cond:
        _cond.wait_for(lambda: _seq != last_seq or _event_seq != last_event or not _running,
                       timeout=timeout)
        return _seq, _event_seq


# Writing the cache

def _publish(printer_id, state):
    global _seq
    with _cond:
        _seq += 1
        _cache[printer_id] = {"seq": _seq, "t": time.time(), "state": state}
        _cond.notify_all()


def publish_event(event):
    global _event_seq
    with _cond:
        _event_seq += 1
        event = {"id": _event_seq, "time": datetime.now().isoformat(timespec="seconds"), **event}
        _events.append(event)
        _cond.notify_all()
    tester.note_print_event(event)          # nothing happens unless Tester mode is on
    return event


def refresh(printer_id):
    """Re-read one printer right now - used straight after a control action."""
    with mock_moonraker.use_printer(printer_id):
        state = mock_moonraker.get_printer_state()
    _publish(printer_id, state)
    try:
        _detect(printer_id, state)
    except Exception as exc:  # the reading is already out
        _side_failure(printer_id, "noticing print events", exc)
    return state


def _refresh_fleet():
    try:
        printers = fleet.overview()["printers"]
    except Exception as exc:  # keep the feed going without the overview
        # Print it: a list that stopped updating looks like a missing printer.
        import sys
        sys.stderr.write(f"  live feed: the printer list couldn't be refreshed: {exc!r}\n")
        return
    with _cond:
        _fleet.update(seq=_fleet["seq"] + 1, t=time.time(), printers=printers)
        _cond.notify_all()


# Noticing what changed

_TRANSITIONS = {
    ("printing", "paused"): "paused",
    ("paused", "printing"): "resumed",
    ("printing", "complete"): "finished",
    ("paused", "complete"): "finished",
    ("printing", "error"): "failed",
    ("paused", "error"): "failed",
    ("printing", "ready"): "cancelled",
    ("paused", "ready"): "cancelled",
}


def _print_events(before, after):
    if before is None or before == after:
        return []
    if after == "printing" and before in ("ready", "complete", "error"):
        return ["started"]
    event = _TRANSITIONS.get((before, after))
    return [event] if event else []


def _detect(printer_id, state, finish_event=None):
    """Compare with the previous state and run what the change calls for."""
    with _detect_lock:
        return _detect_locked(printer_id, state, finish_event)


def _load_remembered():
    saved = storage.load_json(_STATE_PATH, {})
    if isinstance(saved, dict):
        _remembered.update({k: v for k, v in saved.items() if isinstance(v, dict)})


def _remember(printer_id, state):
    """Keep a real printer's print state on disk when it changes, so a restart can
    tell what happened meanwhile."""
    mine = {"state": state["state"], "file": state.get("current_file"), "at": time.time()}
    old = _remembered.get(printer_id) or {}
    if old.get("state") == mine["state"] and old.get("file") == mine["file"]:
        return
    _remembered[printer_id] = mine
    try:
        storage.save_json(_STATE_PATH, _remembered)
    except OSError:
        pass  # go on without the note


def _state_before_this_start(printer_id):
    """What this printer was doing when Deja Vu1 last saw it, if it was printing
    or paused a little while ago. A print that ended during a restart or update
    then still gets its notification, time-lapse and queue step, and one that
    carried on keeps its time-lapse."""
    if not _remembered:
        _load_remembered()
    old = _remembered.get(printer_id) or {}
    fresh = time.time() - float(old.get("at") or 0) < REMEMBER_HOURS * 3600
    return old["state"] if fresh and old.get("state") in ("printing", "paused") else None


def _detect_locked(printer_id, state, finish_event):
    before = _prev_state.get(printer_id)
    simulated = not mock_moonraker.is_connected(printer_id)
    resumed = False
    # Until a real printer has answered, its state is a placeholder ("error",
    # never_connected). Its first report is the baseline, so a print already
    # running isn't announced as "started".
    if (before is None and not state.get("never_connected") and not simulated
            and printer_id not in _checked_restart):
        _checked_restart.add(printer_id)
        # ...unless the last run saw it printing: then that is where this run
        # carries on from.
        before = _state_before_this_start(printer_id)
        resumed = before in ("printing", "paused") and state["state"] in ("printing", "paused")
    _prev_state[printer_id] = None if state.get("never_connected") else state["state"]
    tester.note_link(printer_id, state, simulated)
    if not simulated and not state.get("never_connected"):
        _remember(printer_id, state)
    events = _print_events(before, state["state"])
    if resumed and modules.is_enabled("timelapse"):
        timelapse.resume(printer_id, state.get("current_file"))
    if resumed:
        print_track.resume(printer_id, state.get("current_file"))
    side_effects = (not simulated) or demo_active()

    for name in events:
        payload = {"type": "print_event", "event": name, "printer": printer_id,
                   "printer_name": mock_moonraker.printer_name(printer_id),
                   "file": state.get("current_file"), "demo": simulated}
        if name == "finished" and not finish_event and state.get("finished_job"):
            finish_event = {"type": "print_finished", "job": state["finished_job"]}
        if name == "finished" and finish_event:
            job = finish_event["job"]
            cost = cost_calculator.compute_job_cost(
                job["filament_type"], job["filament_used_grams"], job["print_duration_hours"]
            )
            payload["summary"] = {
                "file": job["filename"], "hours": job["print_duration_hours"],
                "grams": job["filament_used_grams"], "material": job["filament_type"],
                "color": job["filament_color_hex"], "cost": cost
            }
            if not simulated and modules.is_enabled("filament_inventory"):
                payload["filament"] = filament_inventory.deduct_after_print(
                    job, printer_id=printer_id
                )
        if side_effects and name in ("started",) + print_record.ENDED:
            payload["record"] = _record_print(printer_id, name, state, finish_event, payload,
                                              simulated)
        if not simulated and modules.is_enabled("filament_inventory"):
            # Fix which roll each head has now, so the end of the print charges
            # these rolls.
            if name == "started":
                filament_inventory.record_print_start(printer_id, state)
            elif name in ("failed", "cancelled"):
                filament_inventory.forget_print_start(printer_id)
        publish_event(payload)
        if side_effects:
            if name == "started" and modules.is_enabled("timelapse"):
                timelapse.begin(printer_id, state.get("current_file"),
                                "simulated" if simulated else "camera")
            elif name in ("finished", "failed", "cancelled"):
                timelapse.finish(printer_id)
            if name in ("paused", "failed") and modules.is_enabled("maintenance"):
                logbook.record_event(printer_id, name, state, simulated)
            if modules.is_enabled("print_queue"):
                # The bed: in use once a print starts, waiting to be cleared
                # once one ends.
                ended_file = ((finish_event or {}).get("job", {}).get("filename")
                              or state.get("current_file"))
                if name == "started":
                    print_queue.print_started(printer_id, state.get("current_file"))
                elif name in ("failed", "cancelled"):
                    print_queue.print_ended(printer_id, ended_file, name)
                    publish_event({
                        "type": "queue", "printer": printer_id,
                        "bed": print_queue.bed_state(printer_id)
                    })
                elif name == "finished":
                    threading.Thread(target=_advance_queue,
                                     args=(printer_id, ended_file),
                                     daemon=True).start()
    if side_effects:
        _note_problems(printer_id, state, simulated)
    if events and side_effects and modules.is_enabled("automations"):
        # Check print events against the rules here, where they are found,
        # whether that is the loop or right after a button press.
        automations.evaluate(
            printer_id, state, set(events), demo_printer=simulated, slow_checks=False
        )
    return events, side_effects, simulated


def _record_print(printer_id, name, state, finish_event, payload, simulated):
    """Open a print record entry when a print starts and fill it in when it ends,
    with its time-lapse and, in the background, a camera picture of how it
    ended (print_record.py). Returns the entry's id, or None."""
    try:
        if name == "started":
            with mock_moonraker.use_printer(printer_id):
                job = mock_moonraker.get_current_job() or {}
            entry = print_record.started(printer_id, mock_moonraker.printer_name(printer_id), state,
                                         job, simulated)
            if entry.get("file"):
                # the file's fingerprint, off the 250 ms tick
                recall.start_in_background(entry["id"], entry["file"])
            # the trace a replay plays back
            print_track.begin(printer_id, entry["id"], time.time())
            return entry["id"]
        print_track.end(printer_id, state, time.time(), timelapse.frames_taken(printer_id))
        job = (finish_event or {}).get("job") if name == "finished" else None
        cost = (payload.get("summary") or {}).get("cost")
        entry = print_record.ended(
            printer_id, name, {**state, "printer_name": mock_moonraker.printer_name(printer_id)},
            job, cost, timelapse.current_session(printer_id), simulated)
    except Exception:
        return None
    if modules.is_enabled("camera"):
        threading.Thread(target=_record_picture,
                         args=(printer_id, entry["id"]),
                         name="print-record-picture",
                         daemon=True).start()
    return entry["id"]


def _record_picture(printer_id, entry_id):
    """The camera's picture of the bed as the print ended, kept with the print's entry."""
    try:
        with mock_moonraker.use_printer(printer_id):
            data, kind = mock_moonraker.camera_snapshot()
        print_record.keep_picture(entry_id, data, kind)
    except Exception:
        # no camera, or it did not answer: the entry says it has no picture
        pass


def _note_problems(printer_id, state, simulated):
    """A problem the printer reports is announced, recorded in the logbook and
    noted for Tester mode once, and marked cleared when the printer stops
    reporting it. Judged by the code and not by the state change, because the
    code can arrive a moment after the pause."""
    logbook.remember_readings(printer_id, state)
    if state.get("never_connected") or state.get("link_lost"):
        return
    now = {
        p["code"]: p for p in (state.get("problems") or []) if isinstance(p, dict) and p.get("code")
    }
    seen = _problems_seen.setdefault(printer_id, set())
    for code, problem in now.items():
        if code in seen:
            continue
        seen.add(code)
        entry, new = None, True
        if modules.is_enabled("maintenance"):
            entry, new = logbook.record_problem(printer_id, state, problem, simulated)
        if not new:
            continue
        keep = {
            k: problem.get(k) for k in ("code", "level", "level_name", "effect", "title", "details",
                                        "module_name", "known", "guide", "video", "raised_at")
        }
        publish_event({
            "type": "printer_problem", "printer": printer_id,
            "printer_name": mock_moonraker.printer_name(printer_id),
            "file": state.get("current_file"), "demo": simulated, "problem": keep,
            "logbook": (entry or {}).get("id")
        })
        tester.note_problem(printer_id, problem, simulated)
    for code in sorted(seen - set(now)):
        seen.discard(code)
        if modules.is_enabled("maintenance"):
            logbook.clear_problem(printer_id, code)


def _note_notices(printer_id):
    """An update waiting or a throttled processor, said once to the browser. The
    printer's list keeps the rest (moonraker_announce.py)."""
    notices = mock_moonraker.take_printer_notices(printer_id)
    if not notices or not modules.is_enabled("error_help"):
        return
    for notice in notices:
        publish_event({
            "type": "printer_notice", "printer": printer_id,
            "printer_name": mock_moonraker.printer_name(printer_id), "kind": notice["kind"],
            "text": notice["text"]
        })


def _advance_queue(printer_id, filename=None):
    if not modules.is_enabled("print_queue"):
        return
    result = print_queue.on_print_finished(printer_id, filename)
    publish_event({"type": "queue", "printer": printer_id, "bed": print_queue.bed_state(printer_id),
                   "started": (result or {}).get("started"), "held": (result or {}).get("held")})
    if result and (result.get("started") or result.get("held")):
        refresh(printer_id)


def _on_automation(entry):
    publish_event({"type": "automation", **entry})


# The loop

def tick(seconds=TICK_SECONDS, count=0, scaled=True):
    """One step for every printer; tests call it directly. scaled=False means
    `seconds` is already simulated time (the sandbox's "step forward"), so a
    printer's demo speed isn't applied again."""
    now = time.time()
    if not modules.is_enabled("camera"):
        import stock_camera
        stock_camera.stop_all()
    for printer_id in mock_moonraker.printer_ids():
        if not mock_moonraker.has_printer(printer_id):
            continue                  # removed by the sandbox mid-tick
        try:
            _tick_one(printer_id, seconds, count, scaled, now)
        except Exception as exc:  # one printer must not stop the others' updates
            import sys
            sys.stderr.write(f"  live feed: {printer_id} failed this tick: {exc!r}\n")
    if count % 4 == 0:
        _refresh_fleet()
    if count % 240 == 120:
        # About once a minute, send notifications held back by quiet hours. On
        # a worker thread, so a slow network doesn't stall the feed.
        threading.Thread(target=_flush_notifications, daemon=True).start()
    for listener in list(_tick_listeners):
        try:
            listener(seconds, scaled)
        except Exception as exc:  # a listener must not stop the feed
            import sys
            sys.stderr.write(f"  tick listener failed: {exc}\n")


_side_failed = {}


def _side_failure(printer_id, what, exc):
    """Print a failing rule or recording at most once a minute per printer."""
    now = time.time()
    if now - _side_failed.get((printer_id, what), 0) >= 60:
        _side_failed[(printer_id, what)] = now
        import console
        console.write(
            f"  live feed: {printer_id}: {what} failed, the live readings carry on: {exc!r}\n")


def _tick_one(printer_id, seconds, count, scaled, now):
    finish = mock_moonraker.advance(seconds, printer_id, scaled=scaled)
    with mock_moonraker.use_printer(printer_id):
        state = mock_moonraker.get_printer_state()
    # Send the reading before the checks below. An error in one of them used to
    # stop that printer's updates, so its page froze while it kept printing.
    _publish(printer_id, state)
    try:
        _note_notices(printer_id)
    except Exception as exc:  # go on without the announcement
        _side_failure(printer_id, "the printer's announcements", exc)
    try:
        events, side_effects, simulated = _detect(printer_id, state, finish)
    except Exception as exc:  # the readings above are already out
        _side_failure(printer_id, "noticing print events", exc)
        return

    try:
        _side_effects(printer_id, state, count, simulated, side_effects, now)
    except Exception as exc:  # see above
        _side_failure(printer_id, "rules, time-lapse or chamber history", exc)


def _side_effects(printer_id, state, count, simulated, side_effects, now):
    if side_effects:
        # Continuous triggers (temperatures, mismatch, maintenance);
        # print events were already handled in _detect.
        if modules.is_enabled("automations"):
            automations.evaluate(printer_id, state, set(), demo_printer=simulated,
                                 slow_checks=(count % 4 == 0))
        if not modules.is_enabled("timelapse") and timelapse.is_recording(printer_id):
            timelapse.finish(printer_id)
        if (modules.is_enabled("timelapse") and timelapse.is_recording(printer_id)
                and state["state"] == "printing"):
            with mock_moonraker.use_printer(printer_id):
                job = mock_moonraker.get_current_job()
            layer = (state.get("layer") or {}).get("current")
            if simulated:
                if isinstance(layer, int):
                    timelapse.maybe_capture(printer_id, layer,
                                            timelapse.simulated_frame(state, job), "svg")
            elif modules.is_enabled("camera"):
                # A printer that does not say its layer still gets frames, by
                # time (timelapse.GAP_SECONDS).
                timelapse.request_camera(printer_id, layer if isinstance(layer, int) else None)

    if not simulated:
        layer_watch.watch(printer_id, state, publish_event)
        black_box.watch(printer_id, state, publish_event)
    print_track.sample(printer_id, state, now, timelapse.frames_taken(printer_id))
    samples = _climate.setdefault(printer_id, deque(maxlen=CHAMBER_SAMPLES))
    if not samples or now - samples[-1]["t"] >= CHAMBER_SAMPLE_SECONDS:
        samples.append({"t": round(now, 1), "chamber": state.get("chamber_temperature"),
                        "bed": state.get("bed_temperature")})


_flushing = threading.Lock()


def _flush_notifications():
    import notifications
    import modules
    if not _flushing.acquire(blocking=False):
        return
    try:
        if modules.is_enabled("notifications"):
            notifications.flush_if_due()
    except Exception as exc:  # keep it out of the feed
        import sys
        sys.stderr.write(f"  sending held notifications failed: {exc}\n")
    finally:
        _flushing.release()


def add_tick_listener(fn):
    _tick_listeners.append(fn)


def forget(printer_id):
    """Drop everything cached about a printer that was removed."""
    with _cond:
        _cache.pop(printer_id, None)
        _climate.pop(printer_id, None)
    with _detect_lock:
        _prev_state.pop(printer_id, None)
    _refresh_fleet()


def _pace():
    """Four looks a second while a page is open (idle_stop.pages_open), one every
    two seconds otherwise."""
    try:
        import idle_stop
        return TICK_SECONDS if idle_stop.pages_open() else QUIET_TICK_SECONDS
    except Exception:  # an unknown answer keeps the usual pace
        return TICK_SECONDS


def _loop():
    count = 0
    last = time.monotonic()
    while _running:
        now = time.monotonic()
        # Use the time that really passed, so a slow tick doesn't slow the
        # simulated printer.
        try:
            tick(min(2.0, now - last), count)
        except Exception as exc:  # keep the feed alive
            import sys
            sys.stderr.write(f"  live feed tick failed: {exc}\n")
        last = now
        pace = _pace()
        # The count stays in quarter seconds so the checks below keep their
        # timing; a quiet step lands on a multiple of itself.
        step = max(1, round(pace / TICK_SECONDS))
        count = (count // step + 1) * step
        time.sleep(max(0.0, pace - (time.monotonic() - now)))


# Connected on import, so automations become live events even before the
# background loop starts.
automations.add_listener(_on_automation)


def start():
    global _thread, _running
    if _thread and _thread.is_alive():
        return
    _running = True
    fleet.set_change_listener(refresh)
    fleet.sync_real_printers()        # connect every printer added by address
    for printer_id in mock_moonraker.printer_ids():
        refresh(printer_id)
    _thread = threading.Thread(target=_loop, name="live-feed", daemon=True)
    _thread.start()


def stop():
    global _running
    _running = False
    fleet.set_change_listener(None)
    with _cond:
        _cond.notify_all()
    if _thread:
        _thread.join(timeout=2)


def reset():
    """Forget cached state and events. Useful for tests."""
    global _seq, _event_seq, _demo_seen_at
    _remembered.clear()
    _checked_restart.clear()
    try:
        storage.save_json(_STATE_PATH, {})
    except OSError:
        pass
    with _cond:
        _cache.clear()
        _events.clear()
        _climate.clear()
        _prev_state.clear()
        _problems_seen.clear()
        _seq = 0
        _event_seq = 0
        _demo_seen_at = 0.0
        _fleet.update(seq=0, t=0.0, printers=[])

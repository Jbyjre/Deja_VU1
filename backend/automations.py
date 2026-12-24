"""
automations.py
==============

"When this happens, do that" rules that run on this machine, with no cloud
service in the loop. Each rule is one trigger, an optional condition and
one action, stored as plain JSON in backend/data/automations.json.

Triggers
  temperature          chamber, bed, a toolhead, or "whichever nozzle is
                       active" goes above / below a value
  state                a print started, finished, failed, paused, resumed
                       or was cancelled
  filament_mismatch    a toolhead the current job uses has the wrong colour
                       loaded (as the printer reports it)
  maintenance_overdue  any (or one named) maintenance task becomes overdue

Conditions
  always, while_printing, outside_quiet_hours

Actions
  notify          notifications.py - same channels and quiet-hours rules
  light           wled_bridge.py - set the strip to a colour
  home_assistant  home_assistant_bridge.py - set a sensor's state
  pause           pause the print on the printer that triggered the rule
  ai_look         the owner's AI looks through the camera (print watch's check), and may
                  pause the print if it clearly failed and a second picture agrees

Rules fire on the *edge*: when a trigger goes from false to true, not on
every 250 ms tick while it stays true, and never more often than the
rule's cooldown. Every firing is logged with what each action really did -
a notification with no channel set up is logged as "not sent", never as
sent.

Demo rules (made with demo data switched on) only ever watch the
simulated printers, and any message they send is prefixed "[Demo data]",
so a simulated printer can never produce a real-looking alert.
"""

import os
import queue
import threading
import uuid
from datetime import datetime

import home_assistant_bridge
import maintenance
import mock_moonraker
import notifications
import wled_bridge
import storage

_DATA_DIR = storage.DATA_DIR
_RULES_PATH = os.path.join(_DATA_DIR, "automations.json")
_LOG_PATH = os.path.join(_DATA_DIR, "automation_log.json")
_EDGE_PATH = os.path.join(_DATA_DIR, "automation_edges.json")

TRIGGERS = {
    "temperature", "state", "filament_mismatch", "maintenance_overdue", "progress", "time_left",
    "layer", "error", "link_lost"
}
SENSORS = {"chamber", "bed", "active_nozzle", "T0", "T1", "T2", "T3"}
STATE_EVENTS = {"started", "finished", "failed", "paused", "resumed", "cancelled"}
CONDITIONS = {"always", "while_printing", "outside_quiet_hours"}
ACTIONS = {"notify", "light", "home_assistant", "pause", "cool_down", "macro", "ai_look", "plugin"}
MAX_RULES = 50

_lock = threading.RLock()
_edge = {}              # (rule_id, printer_id) -> was the trigger true last tick?
# the true ones are kept on disk, so a restart doesn't make a rule fire again
_edge_loaded = False
_listeners = []         # callables told about every firing (the live feed)
_work = queue.Queue()
_worker = None


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def _load(path, default):
    if not os.path.exists(path):
        return default
    return storage.load_json(path, default)


def _save(path, data):
    storage.save_json(path, data)


def list_rules():
    with _lock:
        return _load(_RULES_PATH, [])


def _load_edges():
    """
    Which rules were already true before this start. Without it an update or a restart in the middle
    of a print made every rule whose trigger was already true fire a second time (a "50% done" message
    again, a macro again), because "was it true a moment ago?" lived only in memory.
    """
    global _edge_loaded
    if _edge_loaded:
        return
    _edge_loaded = True
    saved = _load(_EDGE_PATH, {})
    for pair in saved.get("true", []) if isinstance(saved, dict) else []:
        if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
            _edge.setdefault((pair[0], pair[1]), True)


def _save_edges(rules):
    """The rules of real printers that are true right now (a demo rule starts fresh with its simulation)."""
    demo = {r["id"] for r in rules if r.get("demo")}
    _save(_EDGE_PATH,
          {"true": sorted([k[0], k[1]] for k, v in _edge.items() if v and k[0] not in demo)})


def get_log(limit=40):
    with _lock:
        return list(reversed(_load(_LOG_PATH, [])))[:limit]


# ---------------------------------------------------------------------------
# Validation - a rule is checked completely before it is saved
# ---------------------------------------------------------------------------

def _number(value, name):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")


def validate(rule):
    """Return a cleaned copy of `rule`, or raise ValueError saying what's wrong."""
    if not isinstance(rule, dict):
        raise ValueError("A rule must be an object")
    name = str(rule.get("name") or "").strip()[:80]
    trigger = rule.get("trigger") or {}
    action = rule.get("action") or {}
    ttype = trigger.get("type")
    if ttype not in TRIGGERS:
        raise ValueError("Pick a trigger: " + ", ".join(sorted(TRIGGERS)))
    clean_trigger = {"type": ttype}
    if ttype == "temperature":
        if trigger.get("sensor") not in SENSORS:
            raise ValueError("Pick what to measure: chamber, bed, active_nozzle or T0-T3")
        if trigger.get("op") not in ("above", "below"):
            raise ValueError("Pick above or below")
        value = _number(trigger.get("value"), "The temperature")
        if not -20 <= value <= 350:
            raise ValueError("Temperature must be between -20 and 350 °C")
        clean_trigger.update(sensor=trigger["sensor"], op=trigger["op"], value=value)
    elif ttype == "state":
        if trigger.get("event") not in STATE_EVENTS:
            raise ValueError("Pick a print event: " + ", ".join(sorted(STATE_EVENTS)))
        clean_trigger["event"] = trigger["event"]
    elif ttype == "progress":
        value = _number(trigger.get("value"), "The percentage")
        if not 1 <= value <= 100:
            raise ValueError("The percentage must be between 1 and 100")
        clean_trigger["value"] = round(value)
    elif ttype == "time_left":
        value = _number(trigger.get("value"), "The minutes")
        if not 1 <= value <= 1440:
            raise ValueError("Minutes left must be between 1 and 1440")
        clean_trigger["value"] = round(value)
    elif ttype == "layer":
        value = _number(trigger.get("value"), "The layer")
        if not 1 <= value <= 100000 or value != int(value):
            raise ValueError("The layer must be a whole number from 1")
        clean_trigger["value"] = int(value)
    elif ttype == "maintenance_overdue":
        task = trigger.get("task") or "any"
        if task != "any" and task not in {t["id"] for t in maintenance.TASKS}:
            raise ValueError("Unknown maintenance task")
        clean_trigger["task"] = task

    condition = rule.get("condition") or "always"
    if condition not in CONDITIONS:
        raise ValueError("Condition must be always, while_printing or outside_quiet_hours")

    atype = action.get("type")
    if atype not in ACTIONS:
        raise ValueError("Pick an action: " + ", ".join(sorted(ACTIONS)))
    clean_action = {"type": atype}
    if atype == "notify":
        message = str(action.get("message") or "").strip()
        if not message:
            raise ValueError("Write the notification message")
        priority = action.get("priority") or "normal"
        if priority not in ("high", "normal"):
            raise ValueError("Priority must be high or normal")
        clean_action.update(message=message[:200], priority=priority)
    elif atype == "light":
        color = str(action.get("color") or "")
        if not (len(color) == 7 and color.startswith("#") and
                all(c in "0123456789abcdefABCDEF" for c in color[1:])):
            raise ValueError("Pick a light colour like #ffaa00")
        clean_action["color"] = color.lower()
    elif atype == "home_assistant":
        entity = str(action.get("entity_id") or "").strip()
        if not entity.startswith("sensor.") or not entity[7:].replace("_", "").isalnum() \
                or entity[7:].lower() != entity[7:]:
            raise ValueError("Entity must look like sensor.printer_alert")
        clean_action.update(entity_id=entity, state=str(action.get("state") or "on")[:60])
    elif atype == "macro":
        macro = str(action.get("name") or "").strip().upper()
        if not macro or len(macro) > 64 or not macro.replace("_", "").isalnum():
            raise ValueError("Type the macro's name as the printer lists it, like LIGHT_OFF")
        clean_action["name"] = macro
    elif atype == "ai_look":
        clean_action["pause"] = action.get("pause") in (True, "true", 1, "1")
    elif atype == "plugin":
        import plugins
        found = {p["id"]: p for p in plugins.listing()["plugins"]}
        pid, aid = str(action.get("plugin") or ""), str(action.get("action") or "")
        if pid not in found:
            raise ValueError("Pick one of your plugins")
        named = next((a for a in found[pid]["actions"] if a["id"] == aid), None)
        if named is None:
            raise ValueError("Pick one of that plugin's actions")
        clean_action.update(plugin=pid,
                            action=aid,
                            label=f"{found[pid]['name']}: {named['name']}"[:120])

    printer = rule.get("printer") or "any"
    if printer != "any" and not mock_moonraker.has_printer(printer):
        raise ValueError("Unknown printer")
    cooldown = _number(rule.get("cooldown_s", 60), "Cooldown")
    if not 0 <= cooldown <= 86400:
        raise ValueError("Cooldown must be between 0 and 86400 seconds")
    return {
        "name": name or _describe(clean_trigger, clean_action),
        "enabled": bool(rule.get("enabled", True)),
        "printer": printer,
        "trigger": clean_trigger,
        "condition": condition,
        "action": clean_action,
        "cooldown_s": cooldown,
    }


def _describe(trigger, action):
    t = trigger["type"]
    if t == "temperature":
        what = f"{trigger['sensor'].replace('_', ' ')} {trigger['op']} {trigger['value']:g}°C"
    elif t == "state":
        what = f"print {trigger['event']}"
    elif t == "filament_mismatch":
        what = "filament mismatch"
    elif t == "progress":
        what = f"print reaches {trigger['value']}%"
    elif t == "time_left":
        what = f"{trigger['value']} min left"
    elif t == "layer":
        what = f"layer {trigger['value']} starts"
    elif t == "error":
        what = "the printer reports an error"
    elif t == "link_lost":
        what = "the printer stops answering"
    else:
        what = "maintenance overdue"
    doing = {
        "cool_down": "cool down",
        "macro": f"run {action.get('name', 'macro')}",
        "ai_look": "AI checks the camera"
        + (" (pauses a failed print)" if action.get("pause") else ""),
        "plugin": action.get("label"),
    }.get(action["type"])
    return f"When {what} → {doing or action['type'].replace('_', ' ')}"


def add_rule(rule, demo):
    clean = validate(rule)
    with _lock:
        rules = list_rules()
        if len(rules) >= MAX_RULES:
            raise ValueError(f"At most {MAX_RULES} rules")
        clean.update(id=f"rule-{uuid.uuid4().hex[:8]}", demo=bool(demo),
                     created_at=datetime.now().isoformat(timespec="seconds"),
                     fire_count=0, last_fired_at=None)
        rules.append(clean)
        _save(_RULES_PATH, rules)
    return clean


def update_rule(rule_id, changes):
    with _lock:
        rules = list_rules()
        for i, rule in enumerate(rules):
            if rule["id"] == rule_id:
                if set(changes) == {"enabled"}:
                    rule["enabled"] = bool(changes["enabled"])
                else:
                    merged = validate({**rule, **changes})
                    rule.update(merged)
                rules[i] = rule
                _save(_RULES_PATH, rules)
                return rule
    raise ValueError(f"Unknown rule: {rule_id}")


def delete_rule(rule_id):
    with _lock:
        rules = list_rules()
        kept = [r for r in rules if r["id"] != rule_id]
        if len(kept) == len(rules):
            raise ValueError(f"Unknown rule: {rule_id}")
        _save(_RULES_PATH, kept)
        for key in [k for k in _edge if k[0] == rule_id]:
            _edge.pop(key)
    return kept


# ---------------------------------------------------------------------------
# Evaluation - called by the live feed on every tick, per printer
# ---------------------------------------------------------------------------

def _temperature(state, sensor):
    if sensor == "chamber":
        return state.get("chamber_temperature")
    if sensor == "bed":
        return state.get("bed_temperature")
    if sensor == "active_nozzle":
        active = state.get("active_toolhead")
        return (state["toolheads"].get(active) or {}).get("temperature") if active else None
    return state["toolheads"].get(sensor, {}).get("temperature")


def _mismatch(printer_id, state):
    import color_check
    with mock_moonraker.use_printer(printer_id):
        required = mock_moonraker.get_current_job_requirements()["required_filament"]
    if not state.get("current_file"):
        return False, None
    mapping = state.get("extruder_map") or {}
    for req in required:
        head = mapping.get(req["toolhead"], req["toolhead"])
        dock = state["toolheads"].get(head)
        # Only a colour the printer actually reports can be a mismatch; an
        # unknown one is never guessed at.
        if (dock and req.get("expected_color_hex") and dock.get("filament_color_hex") and \
                color_check.compare(req["expected_color_hex"], dock["filament_color_hex"])["verdict"] == "mismatch"):
            return True, f"{head} has {dock.get('filament_color_name') or dock['filament_color_hex']} loaded"
    return False, None


def _overdue(printer_id, task):
    with mock_moonraker.use_printer(printer_id):
        tasks = maintenance.get_status()["tasks"]
    hits = [
        t["name"]
        for t in tasks
        if t["status"] == "overdue" and not t.get("snoozed_until") and task in ("any", t["id"])
    ]
    return bool(hits), ", ".join(hits)


def _trigger_now(rule, printer_id, state, events, cache):
    """Is this rule's trigger true right now? Returns (bool, detail)."""
    trigger = rule["trigger"]
    t = trigger["type"]
    if t == "temperature":
        value = _temperature(state, trigger["sensor"])
        if value is None:
            return False, None
        hit = value > trigger["value"] if trigger["op"] == "above" else value < trigger["value"]
        return hit, f"{trigger['sensor'].replace('_', ' ')} at {value:.1f}°C"
    if t == "state":
        hit = trigger["event"] in events
        return hit, f"print {trigger['event']}: {state.get('current_file') or ''}".strip()
    printing = state.get("state") in ("printing", "paused")
    if t == "progress":
        pct = (state.get("progress") or 0) * 100
        return printing and pct >= trigger[
            "value"], f"{pct:.0f}% done: {state.get('current_file') or ''}".strip()
    if t == "time_left":
        left = _hours_left(state)
        hit = printing and left is not None and 0 < left * 60 <= trigger["value"]
        return (
            hit,
            f"about {round(left * 60) if left is not None else '?'} min left: "
            f"{state.get('current_file') or ''}".strip(),
        )
    if t == "layer":
        layer = (state.get("layer") or {}).get("current")
        return printing and isinstance(layer, int) and layer >= trigger["value"], f"layer {layer}"
    if t == "error":
        problem = state.get("problem") or {}
        # A stopped print, or a problem the printer itself rates a warning or an error (a pause it raised, which
        # the state alone shows only as "paused"): the detail names the printer's own words and code.
        hit = ((state.get("state") == "error" or (problem.get("level") or 0) >= 2)
               and not state.get("link_lost"))
        return hit, state.get("state_message") or "error"
    if t == "link_lost":
        return bool(state.get("link_lost")), "no answer from the printer"
    if t == "filament_mismatch":
        if "mismatch" not in cache:
            cache["mismatch"] = _mismatch(printer_id, state)
        return cache["mismatch"]
    if t == "maintenance_overdue":
        key = ("overdue", trigger["task"])
        if key not in cache:
            cache[key] = _overdue(printer_id, trigger["task"])
        return cache[key]
    return False, None


def _hours_left(state):
    """The printer's own remaining time, else one estimated from the time so far and the progress."""
    eta = state.get("eta") if isinstance(state.get("eta"), dict) else {}
    left = eta.get("remaining_hours")
    if not isinstance(left, (int, float)):
        left = state.get("remaining_hours")
    if isinstance(left, (int, float)):
        return float(left)
    p, spent = state.get("progress") or 0, state.get("print_duration_hours") or 0
    return spent * (1 - p) / p if p > 0.02 and spent else None


def _condition_ok(rule, state):
    condition = rule.get("condition", "always")
    if condition == "while_printing":
        return state.get("state") == "printing"
    if condition == "outside_quiet_hours":
        return not notifications.is_quiet_hours()
    return True


def evaluate(printer_id, state, events, demo_printer, slow_checks=True):
    """
    Check every enabled rule against one printer's latest state and the
    print events this tick produced. Queues the actions of any rule whose
    trigger just became true. Returns the rule ids that fired.
    """
    fired = []
    cache = {}
    now = datetime.now()
    with _lock:
        _load_edges()
        rules = list_rules()
        changed = False
        edges_changed = False
        for rule in rules:
            if not rule.get("enabled", True):
                continue
            if rule.get("demo") != demo_printer:
                continue
            if rule["printer"] not in ("any", printer_id):
                continue
            if (rule["trigger"]["type"] in ("filament_mismatch", "maintenance_overdue")
                    and not slow_checks):
                continue
            hit, detail = _trigger_now(rule, printer_id, state, events, cache)
            key = (rule["id"], printer_id)
            was = _edge.get(key, False)
            _edge[key] = hit
            if bool(hit) != bool(was) and not rule.get("demo"):
                edges_changed = True
            if not hit or (was and rule["trigger"]["type"] != "state"):
                continue
            if not _condition_ok(rule, state):
                continue
            last = rule.get("last_fired_at")
            if last and (now - datetime.fromisoformat(last)).total_seconds() < rule["cooldown_s"]:
                continue
            rule["last_fired_at"] = now.isoformat(timespec="seconds")
            rule["fire_count"] = rule.get("fire_count", 0) + 1
            changed = True
            fired.append(rule["id"])
            _enqueue(rule, printer_id, detail)
        if changed:
            _save(_RULES_PATH, rules)
        if edges_changed:
            _save_edges(rules)
    return fired


# ---------------------------------------------------------------------------
# Running actions - off the live-feed thread, since they may wait on a network
# ---------------------------------------------------------------------------

def _enqueue(rule, printer_id, detail):
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_work_loop, name="automations", daemon=True)
        _worker.start()
    _work.put((dict(rule), printer_id, detail))


def _work_loop():
    while True:
        rule, printer_id, detail = _work.get()
        try:
            run_action(rule, printer_id, detail)
        except Exception as exc:          # noqa: BLE001 - a bad action must not kill the worker
            _record(rule, printer_id, detail, {"ok": False, "error": str(exc)})
        finally:
            _work.task_done()


def wait_idle(timeout=5.0):
    """Block until queued actions are done (tests use this)."""
    import time
    end = time.time() + timeout
    while time.time() < end:
        if _work.unfinished_tasks == 0:
            return True
        time.sleep(0.02)
    return False


def run_action(rule, printer_id, detail, manual=False):
    """Carry out one rule's action and log exactly what happened."""
    import modules
    action = rule["action"]
    owner = {
        "notify": "notifications", "light": "wled_bridge",
        "home_assistant": "home_assistant_bridge", "pause": "printer_control",
        "cool_down": "printer_control", "macro": "printer_control", "ai_look": "ai_assistant"
    }.get(action["type"])
    if not modules.is_enabled("automations") or (owner and not modules.is_enabled(owner)):
        return _record(
            rule,
            printer_id,
            detail,
            {"ok": False, "error": "Action stopped: its feature is switched off in Settings"},
            manual=manual)
    demo = rule.get("demo", False)
    printer_name = (mock_moonraker.printer_name(printer_id)
                    if mock_moonraker.has_printer(printer_id) else printer_id)
    prefix = "[Demo data] " if demo else ""
    kind = action["type"]
    if kind == "notify":
        message = f"{prefix}{action['message']} - {printer_name}" + (
            f" ({detail})" if detail else ""
        )
        settings = notifications.get_settings()
        has_channel = settings.get("ntfy_topic") or settings.get("discord_webhook_url") or (
            settings.get("telegram_bot_token") and settings.get("telegram_chat_id"))
        if not has_channel:
            # Checked first: a message "queued for later" with nowhere to go
            # would never arrive, so it must not be reported as queued.
            return _record(
                rule,
                printer_id,
                detail, {
                    "ok": False,
                    "error": "Not sent: no notification channel is set up (ntfy, Discord or "
                             "Telegram)"
                },
                manual=manual)
        sent = notifications.notify(message,
                                    priority=action.get("priority", "normal"),
                                    settings=settings)
        if sent["queued"]:
            result = {"ok": True, "detail": "Queued until quiet hours end"}
        elif not sent["results"]:
            result = {
                "ok": False,
                "error": "Not sent: no notification channel is set up (ntfy, Discord or Telegram)"
            }
        else:
            failures = {k: v.get("error") for k, v in sent["results"].items() if not v.get("ok")}
            result = ({"ok": True, "detail": "Sent via "
                       + ", ".join(sent["results"])} if not failures else
                      {"ok": False, "error": "; ".join(f"{k}: {v}" for k, v in failures.items())})
    elif kind == "light":
        r = wled_bridge.push_color(action["color"])
        result = {"ok": True, "detail": f"Light set to {action['color']}"} if r.get("ok") \
            else {"ok": False, "error": r.get("error", "WLED didn't accept the colour")}
    elif kind == "home_assistant":
        state = f"{prefix}{action['state']}".strip()
        r = home_assistant_bridge.publish_entity(
            action["entity_id"], state, {"friendly_name": rule["name"], "printer": printer_name})
        result = {"ok": True, "detail": f"{action['entity_id']} set to {state}"} if r.get("ok") \
            else {"ok": False, "error": r.get("error", "Home Assistant didn't accept it")}
    elif kind == "pause":
        try:
            with mock_moonraker.use_printer(printer_id):
                mock_moonraker.pause_print()
            result = {"ok": True, "detail": f"Paused the print on {printer_name}"}
        except (ValueError, mock_moonraker.PrinterCommandError) as exc:
            result = {"ok": False, "error": f"Pause failed: {exc}"}
    elif kind == "cool_down":
        try:
            with mock_moonraker.use_printer(printer_id):
                if (mock_moonraker.get_printer_state() or {}).get("state") == "printing":
                    raise ValueError("not while it prints")
                for head in mock_moonraker.TOOLHEADS:
                    mock_moonraker.set_target_temperature(head, 0.0)
                mock_moonraker.set_bed_temperature(0.0)
            result = {"ok": True, "detail": f"Heaters off on {printer_name}"}
        except (ValueError, mock_moonraker.PrinterCommandError) as exc:
            result = {"ok": False, "error": f"Cool down failed: {exc}"}
    elif kind == "macro":
        import printer_control
        try:
            with mock_moonraker.use_printer(printer_id):
                printer_control.run_macro(action["name"])
            result = {"ok": True, "detail": f"Ran {action['name']} on {printer_name}"}
        except (ValueError, mock_moonraker.PrinterCommandError) as exc:
            result = {"ok": False, "error": f"{action['name']} failed: {exc}"}
    elif kind == "ai_look":
        import ai_assistant
        try:
            if demo or not mock_moonraker.is_real(printer_id):
                raise ValueError("demo printers have no camera for the AI to look through")
            seen = ai_assistant.watch_once_for_rule(printer_id, rule["name"],
                                                    bool(action.get("pause")))
            if seen["verdict"] == "skipped":
                result = {"ok": False, "error": f"The AI didn't look: {seen.get('why')}"}
            else:
                result = {"ok": True, "detail": f"AI: {seen['verdict']}. {seen.get('why', '')}"
                          + (" Paused." if seen.get("paused") else "")}
        except ValueError as exc:
            result = {"ok": False, "error": f"AI check failed: {exc}"}
    elif kind == "plugin":
        import plugins
        try:
            if demo and mock_moonraker.is_real(printer_id):
                raise ValueError("a demo rule never acts on a real printer")
            done = plugins.run_action(action["plugin"], action["action"], printer_id)
            result = {
                "ok": True,
                "detail": f"{action.get('label') or done['action']}: sent to {done['printer']}" +
                (" (practice printer: the plugin isn't allowed the real one yet)"
                 if done["practice"] else "")
            }
        except (ValueError, PermissionError, mock_moonraker.PrinterCommandError) as exc:
            result = {"ok": False, "error": f"Plugin action failed: {exc}"}
    else:
        result = {"ok": False, "error": f"Unknown action {kind}"}
    return _record(rule, printer_id, detail, result, manual=manual)


def _record(rule, printer_id, detail, result, manual=False):
    entry = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "rule_id": rule["id"], "rule_name": rule["name"], "printer": printer_id,
        "trigger": detail, "action": rule["action"]["type"], "manual": manual,
        "demo": rule.get("demo", False), **result,
    }
    with _lock:
        log = _load(_LOG_PATH, [])
        log.append(entry)
        _save(_LOG_PATH, log[-100:])
    for listener in list(_listeners):
        try:
            listener(entry)
        except Exception:                 # noqa: BLE001
            pass
    return entry


def test_fire(rule_id, printer_id):
    """Run a rule's action right now, as if it had triggered (logged as manual)."""
    rule = next((r for r in list_rules() if r["id"] == rule_id), None)
    if rule is None:
        raise ValueError(f"Unknown rule: {rule_id}")
    return run_action(rule, printer_id, "Test run from the dashboard", manual=True)


def add_listener(fn):
    _listeners.append(fn)


def reset():
    with _lock:
        _save(_RULES_PATH, [])
        _save(_LOG_PATH, [])
        _save(_EDGE_PATH, {"true": []})
        _edge.clear()

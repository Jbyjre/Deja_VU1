"""More than one printer: the list, the overview and the farm's group actions.

- The registry holds printers added by address (a Moonraker URL). It is a
  setting, so it works without a connection; one that can't be reached shows as
  "not connected".
- overview(): one row per printer. With demo data on, the simulated fleet from
  mock_moonraker.py.
- broadcast(): one action (preheat, pause, resume, cancel, home) to several
  printers in parallel, each outcome read back from the printer and reported on
  its own.
- route_file(): put a library file on another printer's queue, or move a
  waiting item across. Starting it still goes through Confirm Print.
- history(): prints, material and hours over time, per printer and in total.

Any request can carry ?printer=<id>, and every module then answers for that
printer.
"""

import os
import re
import threading
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import maintenance
import mock_moonraker
import print_gate
import print_queue
import printer_control
import storage
from moonraker_transport import shown_name

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "fleet.json")
_URL = re.compile(r"^https?://[A-Za-z0-9.-]{1,253}(:\d{1,5})?/?$")
_lock = threading.RLock()


def registered():
    with _lock:
        items = storage.load_json(_PATH, [])
        return items if isinstance(items, list) else []


def _save(items):
    storage.save_json(_PATH, items)


# Set by the live feed: called when a real printer's state changes, so browsers
# are woken before the next tick.
_on_change = None


def set_change_listener(fn):
    global _on_change
    _on_change = fn


def _changed(printer_id):
    if _on_change:
        try:
            _on_change(printer_id)
        except Exception:  # a listener must not break the connection
            pass


def sync_real_printers():
    """Connect every registered printer (when the printer_link module is on) and
    disconnect any that were removed or switched off. Called at start-up and
    when the registry or the module changes."""
    import modules
    wanted = {p["id"]: p for p in registered()} if modules.is_enabled("printer_link") else {}
    for pid in mock_moonraker.real_printer_ids():
        entry = wanted.get(pid)
        current = mock_moonraker.real_printer(pid)
        if (entry is None or current.url != entry["moonraker_url"]
                or current.api_key != (entry.get("api_key") or None)):
            mock_moonraker.detach_real_printer(pid)
    for pid, entry in wanted.items():
        printer = mock_moonraker.real_printer(pid)
        if printer is None:
            try:
                printer = mock_moonraker.attach_real_printer(
                    pid, entry["name"], entry["moonraker_url"],
                    api_key=entry.get("api_key") or None, on_change=_changed, start=False)
            except ValueError:
                continue                  # an address saved before validation was this strict
            # what it called itself last time, until it answers
            printer.device_name = entry.get("own_name")
            printer.start()
        printer.typed_name = entry["name"]
        printer.chosen_over = entry.get("chosen_over")
    mock_moonraker.order_real_printers(list(wanted))


def normalise_url(url):
    """What people type, as a Moonraker address: "192.168.1.50" or "u1.local"
    become http://...:7125. Only the scheme, host and port count, so one copied
    from the browser ("http://192.168.1.50/#/", "192.168.1.50/fluidd") works
    too."""
    url = str(url or "").strip()
    if not url:
        return ""
    typed_scheme = "://" in url
    if not typed_scheme:
        url = "http://" + url
    scheme, _, rest = url.partition("://")
    host = re.split(r"[/?#]", rest, maxsplit=1)[0]
    if not typed_scheme and host and not re.search(r":\d+$", host):
        host += ":7125"
    return f"{scheme.lower()}://{host}"


def moonraker_port_variant(url):
    """The same address on Moonraker's own port, when no port was given (None otherwise)."""
    url = str(url or "").rstrip("/")
    if not url or re.search(r":\d+$", url.split("://", 1)[-1]):
        return None
    return url + ":7125"


def web_port_variant(url):
    """The same printer through its web server on port 80, for an address on
    Moonraker's port 7125 (else None)."""
    url = str(url or "").rstrip("/")
    m = re.match(r"^(http://[^/]+?):7125$", url)
    return m.group(1) if m else None


def check_url(url):
    """A Moonraker address the dashboard can connect to, or the reason it can't."""
    if not _URL.match(str(url or "").strip()):
        raise ValueError("That isn't an address. Type the numbers the printer's screen shows under "
                         "Settings, Wi-Fi, like 192.168.1.50")
    m = re.search(r":(\d+)/?$", str(url).strip())
    port = int(m.group(1)) if m else None
    if port is not None and not 1 <= port <= 65535:
        raise ValueError(
            f"{port} isn't a port number. Ports run from 1 to 65535 (Moonraker usually uses 7125)")
    # Numbers and dots are meant as an IP address. The system would read a
    # short one such as 192.168.1 as 192.168.0.1, so refuse it here with the
    # fix.
    host = re.sub(r"^https?://", "", str(url).strip()).split("/")[0].split(":")[0]
    if re.fullmatch(r"[0-9.]+", host):
        parts = host.split(".")
        if len(parts) != 4 or not all(p.isdigit() and int(p) <= 255 for p in parts):
            raise ValueError(
                f"{host} isn't a full address. An address is four numbers from 0 to 255 with dots "
                "between them, like 192.168.1.50; the printer's screen or your router's list of "
                "devices shows it")


def _clean_name(name):
    return " ".join(str(name or "").split())[:40]


def _clean_key(api_key):
    api_key = str(api_key or "").strip()
    if api_key and not re.fullmatch(r"[A-Za-z0-9_\-]{8,128}", api_key):
        raise ValueError(
            "That doesn't look like a Moonraker API key (letters and digits, 32 of them usually)")
    return api_key


def _clean_serial(serial):
    return str(serial or "").strip().upper()[:40]


def _shown_name(entry):
    return shown_name(entry["name"], entry.get("own_name"), entry.get("chosen_over"))


def _free_name(items):
    taken = {_shown_name(p).casefold() for p in items} | {p["name"].casefold() for p in items}
    names = ["My U1"] + [f"My U1 {n}" for n in range(2, len(items) + 3)]
    return next(n for n in names if n.casefold() not in taken)


def _is_connected(entry):
    printer = mock_moonraker.real_printer(entry["id"])
    return printer is not None and printer.is_connected()


def add(name, moonraker_url, api_key=None, serial=None, own_name=None):
    """Put a printer in the list. serial and own_name are what a test of the
    address read from the printer. Without a name it goes by its own, or by the
    next free "My U1". A printer whose serial number is in the list under an
    address that no longer answers keeps its place, its history and its name,
    and only gets the new address."""
    name, own_name = _clean_name(name), _clean_name(own_name)
    url = normalise_url(moonraker_url).rstrip("/")
    api_key, serial = _clean_key(api_key), _clean_serial(serial)
    check_url(url)
    with _lock:
        items = registered()
        if any(p["moonraker_url"] == url for p in items):
            raise ValueError("That printer is already in the list")
        same = next((p for p in items if serial and p.get("serial") == serial), None)
        if same and _is_connected(same):
            raise ValueError(f"That is {_shown_name(same)}, which is already in the list at "
                             f"{same['moonraker_url']}")
        if not same and len(items) >= 12:
            raise ValueError("The list holds 12 printers at most. Remove one to add another")
        if same:
            entry = same
            entry.update(moved_from=entry["moonraker_url"], moonraker_url=url,
                         moved_at=datetime.now().isoformat(timespec="seconds"))
        else:
            entry = {"id": f"printer-{uuid.uuid4().hex[:6]}",
                     "name": name or own_name or _free_name(items), "moonraker_url": url,
                     "added_at": datetime.now().isoformat(timespec="seconds")}
            if own_name:
                entry["own_name"] = own_name
            if name and name != own_name:
                entry["chosen_over"] = own_name
            if serial:
                entry["serial"] = serial
            items.append(entry)
        if api_key:
            entry["api_key"] = api_key
        _save(items)
    sync_real_printers()
    return {**_public(entry), "was_listed": bool(same)}


def update(printer_id, name=None, moonraker_url=None, api_key=None):
    """Change a printer's name, address or API key; None leaves one as it is. The
    printer keeps its id, and with it its history, queue and upkeep. An empty
    name goes back to the one set on the printer. A saved key isn't sent to
    another address, so a new address needs the key again."""
    with _lock:
        items = registered()
        entry = next((p for p in items if p["id"] == printer_id), None)
        if entry is None:
            raise ValueError("Unknown printer")
        if name is not None:
            name = _clean_name(name)
            own = _live_own_name(entry)
            if name and name != own:
                entry.update(name=name, chosen_over=own)
            elif own:
                entry.pop("chosen_over", None)
            else:
                raise ValueError("Give the printer a name")
            if own:
                entry["own_name"] = own
        if moonraker_url is not None:
            url = normalise_url(moonraker_url).rstrip("/")
            check_url(url)
            if any(p["moonraker_url"] == url and p is not entry for p in items):
                raise ValueError("Another printer in the list already uses that address")
            if _host(url) != _host(entry["moonraker_url"]):
                entry.pop("api_key", None)
            if url != entry["moonraker_url"]:
                # Another address can be another printer: what it says about
                # itself is read again.
                entry.pop("serial", None)
                entry["moonraker_url"] = url
        if api_key is not None:
            api_key = _clean_key(api_key)
            entry.pop("api_key", None)
            if api_key:
                entry["api_key"] = api_key
        _save(items)
    sync_real_printers()
    return _public(entry)


def _host(url):
    return re.sub(r"^https?://", "", url).split("/")[0].split(":")[0].lower()


def _live_own_name(entry):
    printer = mock_moonraker.real_printer(entry["id"])
    return (printer.device_name if printer else entry.get("own_name")) or ""


def remember(printer_id, serial=None, own_name=None):
    """Keep what a connected printer says about itself: the serial number finds it
    again at a new address, and the name shows while it is switched off."""
    serial, own_name = _clean_serial(serial), _clean_name(own_name)
    with _lock:
        items = registered()
        entry = next((p for p in items if p["id"] == printer_id), None)
        if entry is None:
            return False
        before = (entry.get("serial"), entry.get("own_name"))
        if serial:
            entry["serial"] = serial
        if own_name:
            entry["own_name"] = own_name
        else:
            entry.pop("own_name", None)
        if before == (entry.get("serial"), entry.get("own_name")):
            return False
        _save(items)
    return True


def move(printer_id, new_url):
    """The same printer (same serial number) answered at another address: use that
    one from now on."""
    url = normalise_url(new_url)
    check_url(url)
    with _lock:
        items = registered()
        entry = next((p for p in items if p["id"] == printer_id), None)
        if entry is None:
            raise ValueError("Unknown printer")
        if any(p["moonraker_url"] == url.rstrip("/") and p["id"] != printer_id for p in items):
            raise ValueError("Another printer in the list already uses that address")
        old = entry["moonraker_url"]
        entry.update(moonraker_url=url.rstrip("/"), moved_from=old,
                     moved_at=datetime.now().isoformat(timespec="seconds"))
        _save(items)
    sync_real_printers()
    return _public(entry)


def remove(printer_id):
    with _lock:
        items = registered()
        kept = [p for p in items if p["id"] != printer_id]
        if len(kept) == len(items):
            raise ValueError("Unknown printer")
        _save(kept)
    sync_real_printers()
    return [_public(p) for p in kept]


def _public(entry):
    """A registry entry for the browser: the API key masked, the link described,
    and the name every other screen shows."""
    out = {k: v for k, v in entry.items() if k not in ("api_key", "chosen_over")}
    live = mock_moonraker.real_printer(entry["id"])
    out["name"] = live.name if live else _shown_name(entry)
    out["api_key"] = storage.mask_secret(entry.get("api_key"))
    # a login in an address counts as a key, and the page doesn't need it
    for field in ("moonraker_url", "camera_url"):
        if out.get(field):
            out[field] = storage.mask_address(out[field])
    diag = mock_moonraker.diagnostics(entry["id"])
    out["connected"] = bool(diag and diag["connected"])
    out["needs_key"] = bool(live and live.needs_key and not out["connected"])
    if diag is None:
        out["link_off"] = not _link_module_on()
        out["link"] = _LINK_OFF if out["link_off"] else "Connecting..."
    elif diag["connected"]:
        out["link"] = "Connected" + (f" - Klipper is {diag['klippy_state']}"
                                     if diag["klippy_state"] not in (None, "ready") else "")
    else:
        out["link"] = f"Not connected: {diag['last_error']}" if diag["last_error"] else "Connecting..."
        try:
            import discovery
            hint = discovery.network_hint(entry.get("moonraker_url"))
        except Exception:                 # a hint that can't be worked out is simply left out
            hint = None
        if hint:
            out["network_hint"] = hint
    return out


def _link_module_on():
    import modules
    return modules.is_enabled("printer_link")


def web_page(printer_id):
    """The printer's own web page: the same host on the ordinary web port, where
    Klipper printers usually serve Fluidd or Mainsail. The browser opens it;
    nothing is fetched here."""
    entry = next((p for p in registered() if p["id"] == printer_id), None)
    match = re.match(r"(https?)://(\[[^\]]+\]|[^/:]+)", entry["moonraker_url"]) if entry else None
    return f"{match.group(1)}://{match.group(2)}/" if match else None


def registry():
    return {"printers": [_public(p) for p in registered()],
            "note": ("Printers you add here are connected through their Moonraker address. "
                     "Their live figures show once the connection is open. Until then they "
                     "show as not connected.")}


_LINK_OFF = "Not connected: connecting to printers is switched off"


def diagnostics(printer_id):
    """Everything about one real printer's connection, including the last exchanges."""
    diag = mock_moonraker.diagnostics(printer_id)
    if diag is None:
        if any(p["id"] == printer_id for p in registered()):
            return {"id": printer_id, "connected": False,
                    "last_error": "Connecting..." if _link_module_on() else _LINK_OFF, "log": []}
        raise ValueError("Unknown printer")
    return diag


def _alerts(state, maint):
    alerts = []
    for th, dock in (state.get("toolheads") or {}).items():
        if dock.get("status") == "error":
            alerts.append({"level": "error", "text": f"Dock {th} error"})
    if state["state"] == "error" and not state.get("never_connected"):
        alerts.append({"level": "error", "text": state.get("state_message") or "Printer error"})
    if state["state"] == "paused":
        # A pause the printer raised itself says why (its code with the wiki's
        # title); one pressed by hand stays "Paused".
        alerts.append({
            "level": "warning",
            "text": state.get("state_message") if state.get("problem") else "Paused"
        })
    if state.get("never_connected"):
        alerts.append({"level": "error", "text": state.get("state_message") or "Not connected yet"})
    elif state.get("link_lost"):
        since = (state.get("link_lost_at") or "")[11:19]
        alerts.append({
            "level": "error",
            "text": f"No answer since {since or 'a moment ago'}, showing its last report"
        })
    overdue = maint["summary"]["overdue"]
    if overdue:
        alerts.append({"level": "warning", "text": f"{overdue} maintenance overdue"})
    return alerts


def summary_for(printer_id, state=None):
    """One printer's overview row. It selects the printer itself."""
    with mock_moonraker.use_printer(printer_id):
        state = state or mock_moonraker.get_printer_state()
        maint = maintenance.get_status()
        health = print_gate.printer_health()
    progress = state.get("progress") or 0.0
    elapsed = state.get("print_duration_hours") or 0.0
    remaining = (elapsed / progress - elapsed
                 if 0 < progress < 1 and state["state"] == "printing" else None)
    eta = state.get("eta") if isinstance(state.get("eta"), dict) else None
    if state["state"] == "printing" and eta and eta.get("remaining_hours") is not None:
        # print_eta.py: the file's estimate and the print's own pace together
        remaining = eta["remaining_hours"]
    active = state.get("active_toolhead")
    head = (state.get("toolheads") or {}).get(active) or {}
    return {
        "id": printer_id,
        "name": mock_moonraker.printer_name(printer_id),
        "state": state["state"],
        "state_message": state.get("state_message"),
        "advice": (state.get("help") or {}).get("headline"),
        "current_file": state.get("current_file"),
        "progress": round(progress, 4),
        "remaining_hours": round(remaining, 3) if remaining is not None else None,
        "eta": eta if state["state"] == "printing" else None,
        "active_toolhead": active,
        "active_color": head.get("filament_color_hex"),
        "nozzle_temperature": head.get("temperature"),
        "bed_temperature": state.get("bed_temperature"),
        "chamber_temperature": state.get("chamber_temperature"),
        "docks": {
            th: {
                "status": d.get("status"),
                "color": d.get("filament_color_hex"),
                "loaded": d.get("filament_loaded"),
                "name": d.get("filament_color_name"),
                "material": d.get("filament_material"),
            }
            for th, d in (state.get("toolheads") or {}).items()
        },
        "alerts": _alerts(state, maint),
        "problem": (
            {k: state["problem"].get(k) for k in ("code", "level", "level_name", "title", "effect")}
            if state.get("problem")
            else None
        ),
        # a U1 that holds a halted print and could restart it
        "resume_saved": bool(state.get("resume_saved")),
        "health": health["score"],
        # "blocked" while Confirm Print would refuse the loaded job
        "health_band": health["band"],
        "link_lost": bool(state.get("link_lost")),
        "never_connected": bool(state.get("never_connected")),
        "sandbox": mock_moonraker.is_sandbox_printer(printer_id),
        "machine": state.get("machine"),  # machines.public(); None while never connected
    }


def overview():
    """One row per printer, real and simulated, each saying which. One that fails
    to report doesn't stop the others."""
    rows = []
    for pid in mock_moonraker.printer_ids():
        try:
            row = summary_for(pid)
        except ValueError:
            continue                          # removed while the overview was being made
        except Exception as exc:  # one printer can't sink the overview
            import sys
            sys.stderr.write(f"  fleet overview: {pid} couldn't be summarised: {exc!r}\n")
            try:
                name = mock_moonraker.printer_name(pid)
            except Exception:  # the id still names it
                name = pid
            row = {
                "id": pid, "name": name, "state": "error",
                "state_message": f"Couldn't read it: {exc}",
                "alerts": [{"level": "error", "text": "Couldn't read this printer"}
                           ], "docks": {}, "progress": 0.0, "health": None, "link_lost": True
            }
        row["demo"] = not mock_moonraker.is_real(pid)
        if not row["demo"]:
            row["web_url"] = web_page(pid)
        rows.append(row)
    return {"printers": rows}


def visible_ids(include_demo):
    """The printers a request may see: real ones always, simulated ones only with demo data on."""
    return [pid for pid in mock_moonraker.printer_ids()
            if mock_moonraker.is_real(pid) or include_demo]


# The command center: one action, many printers

BROADCAST_ACTIONS = ("preheat", "pause", "resume", "cancel", "home")
# What each action should leave the printer reporting. A command it accepted
# but didn't act on counts as a failure, as on the single-printer buttons.
# Temperatures are sent to 0.1 °C, so a target within this is the one asked
# for.
TARGET_TOLERANCE = 0.051

_EXPECT = {
    "pause": lambda s: s["state"] == "paused",
    "resume": lambda s: s["state"] == "printing",
    "cancel": lambda s: s["state"] not in ("printing", "paused"),
}


def _targets(printer_ids, include_demo=True):
    """Check the chosen printers. None or [] means all of them: the real ones, or
    with demo data on only the simulated ones, so a demo "pause all" can't
    reach a real printer. A simulated printer without demo data is refused."""
    known = mock_moonraker.printer_ids()
    registered_ids = {p["id"] for p in registered()}
    if not printer_ids:
        if include_demo:
            return mock_moonraker.simulated_printer_ids()
        return mock_moonraker.real_printer_ids() + [p for p in registered_ids
                                                    if not mock_moonraker.has_printer(p)]
    if not isinstance(printer_ids, list) or len(printer_ids) > 64:
        raise ValueError("printers must be a list of printer ids")
    out = []
    for pid in printer_ids:
        pid = str(pid)
        if pid not in known and pid not in registered_ids:
            raise ValueError(f"Unknown printer: {pid}")
        if not include_demo and pid in known and not mock_moonraker.is_real(pid):
            raise ValueError(f"{pid} is a simulated printer. Switch demo data on to use it")
        if pid not in out:
            out.append(pid)
    return out


def _preheat_params(params):
    params = params or {}
    nozzle = params.get("nozzle")
    bed = params.get("bed")
    if nozzle in (None, "") and bed in (None, ""):
        raise ValueError("Give a nozzle or bed temperature to preheat to")
    toolheads = params.get("toolheads") or ["T0"]
    if toolheads == "all":
        toolheads = list(mock_moonraker.TOOLHEADS)
    if not isinstance(toolheads, list) or any(t not in mock_moonraker.TOOLHEADS for t in toolheads):
        raise ValueError("toolheads must be a list like [\"T0\"] or \"all\"")
    # Check once here, so a bad number is one message and not one per printer.
    for value, top, what in ((nozzle, printer_control.MAX_TEMP, "Nozzle"),
                             (bed, printer_control.MAX_BED_TEMP, "Bed")):
        if value in (None, ""):
            continue
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{what} temperature must be a number")
        if not printer_control.MIN_TEMP <= v <= top:
            raise ValueError(
                f"{what} temperature must be between {printer_control.MIN_TEMP} and {top}")
    return {"nozzle": None if nozzle in (None, "") else float(nozzle),
            "bed": None if bed in (None, "") else float(bed), "toolheads": toolheads}


def _run_one(printer_id, action, params):
    """One printer's part of a broadcast. Every outcome is a row, errors included."""
    row = {"printer": printer_id, "action": action}
    if not mock_moonraker.has_printer(printer_id):
        name = next((p["name"] for p in registered() if p["id"] == printer_id), printer_id)
        return {**row, "name": name, "ok": False, "kind": "not_connected",
                "error": "Not connected: there is no live link to this printer yet"}
    row["name"] = mock_moonraker.printer_name(printer_id)
    if mock_moonraker.is_real(printer_id) and not mock_moonraker.is_connected(printer_id):
        reason = (mock_moonraker.diagnostics(printer_id) or {}).get("last_error") or "connecting..."
        return {**row, "ok": False, "kind": "not_connected", "error": f"Not connected: {reason}"}
    try:
        with mock_moonraker.use_printer(printer_id):
            if action == "preheat":
                busy = mock_moonraker.get_printer_state()
                if busy["state"] in ("printing", "paused") and not busy.get("link_lost"):
                    # Farm-wide preheat is for idle printers. Mid-print it
                    # would replace the running print's temperatures.
                    raise ValueError(
                        f"It's {busy['state']}. Preheat is for idle printers. Change a running "
                        "print's temperatures on the Printer page")
                for th in params["toolheads"]:
                    if params["nozzle"] is not None:
                        printer_control.set_temperature(th, params["nozzle"])
                if params["bed"] is not None:
                    printer_control.set_bed_temperature(params["bed"])
            elif action == "pause":
                printer_control.pause_print()
            elif action == "resume":
                printer_control.resume_print()
            elif action == "cancel":
                printer_control.cancel_print()
            elif action == "home":
                printer_control.home(params.get("axes") or ["X", "Y", "Z"])
            state = mock_moonraker.get_printer_state()
    except mock_moonraker.PrinterCommandError as exc:
        return {
            **row, "ok": False, "kind": "printer_failed",
            "error": f"The printer reported a failure: {exc}"
        }
    except ValueError as exc:
        return {**row, "ok": False, "kind": "refused", "error": str(exc)}
    except Exception as exc:  # one printer can't sink the rest
        return {**row, "ok": False, "kind": "error", "error": f"Unexpected error: {exc}"}
    row["confirmed_state"] = state
    expect = _EXPECT.get(action)
    if expect and not expect(state):
        return {**row, "ok": False, "kind": "not_confirmed",
                "error": f"Sent, but the printer now reports \"{state['state']}\""}
    if action == "preheat":
        # Read the target back: it must be the one asked for, to the 0.1 °C
        # that moonraker_client sends.
        wrong = [
            th for th in params["toolheads"]
            if params["nozzle"] is not None and abs(state["toolheads"][th]["target_temperature"]
                                                    - params["nozzle"]) > TARGET_TOLERANCE
        ]
        if (params["bed"] is not None
                and abs((state.get("bed_target") or 0) - params["bed"]) > TARGET_TOLERANCE):
            wrong.append("bed")
        if wrong:
            return {
                **row, "ok": False, "kind": "not_confirmed",
                "error": "Sent, but the printer doesn't report the new target for "
                         f"{', '.join(wrong)}"
            }
        targets = [
            f"{th} {state['toolheads'][th]['target_temperature']:.0f}°C"
            for th in params["toolheads"]
            if params["nozzle"] is not None
        ]
        if params["bed"] is not None:
            targets.append(f"bed {state.get('bed_target', 0):.0f}°C")
        row["detail"] = "Targets now " + ", ".join(targets)
    return {**row, "ok": True, "kind": "done"}


def broadcast(action, printer_ids=None, params=None, include_demo=True):
    """Send one action to several printers in parallel and report each outcome."""
    if action not in BROADCAST_ACTIONS:
        raise ValueError(f"Unknown action: {action}. Choose one of {', '.join(BROADCAST_ACTIONS)}")
    targets = _targets(printer_ids, include_demo)
    if not targets:
        raise ValueError("No printers to send it to")
    params = _preheat_params(params) if action == "preheat" else (params or {})
    started = datetime.now()
    with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
        results = list(pool.map(lambda pid: _run_one(pid, action, params), targets))
    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    if len(results) == 1:
        name = results[0]["name"]
        headline = (f"{action.capitalize()}: {name} confirmed" if ok
                    else f"{action.capitalize()}: {name} couldn't do it")
    elif not failed:
        headline = f"{action.capitalize()}: all {len(ok)} printers confirmed"
    elif not ok:
        headline = f"{action.capitalize()}: none of the {len(failed)} printers could do it"
    else:
        headline = (f"{action.capitalize()}: {len(ok)} of {len(results)} confirmed; "
                    f"failed on {', '.join(r['name'] for r in failed)}")
    return {"action": action, "results": results, "ok_count": len(ok), "failed_count": len(failed),
            "all_ok": not failed, "headline": headline,
            "ms": round((datetime.now() - started).total_seconds() * 1000, 1)}


def route_file(filename, target, from_printer=None, item_id=None, include_demo=True):
    """Put a file on another printer's queue. With from_printer + item_id it is a
    move, and the item leaves the first queue only once it is on the second."""
    target = str(target or "")
    if not mock_moonraker.has_printer(target):
        if any(p["id"] == target for p in registered()):
            raise ValueError("That printer isn't connected yet, so it has no queue to add to")
        raise ValueError(f"Unknown printer: {target}")
    for pid in (target, from_printer if item_id else None):
        if (pid and not include_demo and mock_moonraker.has_printer(pid)
                and not mock_moonraker.is_real(pid)):
            raise ValueError(f"{pid} is a simulated printer. Switch demo data on to use it")
    if item_id:
        if not mock_moonraker.has_printer(str(from_printer or "")):
            raise ValueError("Say which printer's queue the item comes from")
        if from_printer == target:
            raise ValueError("It's already on that printer's queue")
        # One step under the queue's lock, so the item can't start on the first
        # printer in between.
        filename, result = print_queue.transfer(item_id, from_printer, target)
    else:
        result = print_queue.add(filename, printer_id=target)
    return {"routed": filename, "to": target, "to_name": mock_moonraker.printer_name(target),
            "moved_from": from_printer if item_id else None, "queue": result}


def queues(include_demo=True):
    """Every visible printer's queue, for the command center's drop targets."""
    return {"queues": {pid: print_queue.get(pid) for pid in visible_ids(include_demo)}}


def _rates(counts):
    finished = counts["completed"] + counts["error"] + counts["cancelled"]
    if not finished:
        return {"completion_rate": None, "failure_rate": None, "cancel_rate": None}
    return {"completion_rate": round(counts["completed"] / finished, 4),
            "failure_rate": round(counts["error"] / finished, 4),
            "cancel_rate": round(counts["cancelled"] / finished, 4)}


def history(days=30, bucket="day", include_demo=True):
    """The farm's output over time, per printer and in total, with prints and
    grams per day or week, summed from the printers' own print history.

    A print counts on the day it ended (its start if it has no end), so an
    overnight print that fails at 2 am is one of today's failures.
    """
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ValueError("days must be a whole number")
    if not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")
    if bucket not in ("day", "week"):
        raise ValueError("bucket must be day or week")
    now = datetime.now()
    since = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    def key_for(when):
        d = when.date()
        if bucket == "week":
            d = d - timedelta(days=d.weekday())
        return d.isoformat()

    keys, cursor = [], since
    while cursor <= now:
        k = key_for(cursor)
        if k not in keys:
            keys.append(k)
        cursor += timedelta(days=1)

    # grams_<outcome> splits material by how the print ended: what failures cost.
    empty = lambda: {
        "completed": 0, "error": 0, "cancelled": 0, "grams": 0.0, "hours": 0.0,
        "grams_completed": 0.0, "grams_error": 0.0, "grams_cancelled": 0.0
    }
    farm_series = {k: empty() for k in keys}
    printers, total = [], {**empty(), "materials": defaultdict(float)}
    for pid in visible_ids(include_demo):
        with mock_moonraker.use_printer(pid):
            jobs = mock_moonraker.get_print_history()
        series = {k: empty() for k in keys}
        counts, materials = empty(), defaultdict(float)
        for job in jobs:
            try:
                when = datetime.fromisoformat(job.get("end_time") or job["start_time"])
            except (KeyError, TypeError, ValueError):
                continue
            if when < since:
                continue
            status = job.get("status")
            if status in ("in_progress", None):
                continue                  # still running: not an outcome yet
            if status not in ("completed", "error", "cancelled"):
                status = "error"          # klippy_shutdown, interrupted, ... - it didn't finish
            grams, hours = (
                float(job.get("filament_used_grams") or 0),
                float(job.get("print_duration_hours") or 0),
            )
            k = key_for(when)
            for bag in (series.get(k), farm_series.get(k), counts, total):
                if bag is None:
                    continue
                bag[status] += 1
                bag["grams"] += grams
                bag[f"grams_{status}"] += grams
                bag["hours"] += hours
            materials[job.get("filament_type") or "Unknown"] += grams
            total["materials"][job.get("filament_type") or "Unknown"] += grams
        printers.append(
            {
                "id": pid,
                "name": mock_moonraker.printer_name(pid),
                "prints": counts["completed"] + counts["error"] + counts["cancelled"],
                **{k: counts[k] for k in ("completed", "error", "cancelled")},
                "grams": round(counts["grams"], 1),
                "hours": round(counts["hours"], 2),
                **_rates(counts),
                "grams_failed": round(counts["grams_error"] + counts["grams_cancelled"], 1),
                "materials": {m: round(g, 1) for m, g in sorted(materials.items())},
                "series": [
                    {"bucket": k, **{f: round(v, 2) for f, v in series[k].items()}} for k in keys
                ],
            }
        )
    return {
        "days": days,
        "bucket": bucket,
        "since": since.isoformat(timespec="seconds"),
        "printers": printers,
        "farm": {
            "prints": total["completed"] + total["error"] + total["cancelled"],
            **{k: total[k] for k in ("completed", "error", "cancelled")},
            "grams": round(total["grams"], 1),
            "hours": round(total["hours"], 2),
            **_rates(total),
            "grams_failed": round(total["grams_error"] + total["grams_cancelled"], 1),
            "materials": {m: round(g, 1) for m, g in sorted(total["materials"].items())},
            "series": [
                {"bucket": k, **{f: round(v, 2) for f, v in farm_series[k].items()}} for k in keys
            ],
        },
    }


def reset():
    with _lock:
        _save([])
    sync_real_printers()          # and disconnect whatever was registered

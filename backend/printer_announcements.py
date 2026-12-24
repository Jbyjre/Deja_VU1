"""
printer_announcements.py: what a printer's Moonraker announces, in words.

Moonraker pushes more than a printer's status. Read from its documentation on 11 December 2026 (the JSON-RPC notifications page, the update
manager page, the devices page) and, for the one notification the pages do not list, from its source (`components/power.py`, which sends
`power:power_changed`; the web socket names a notification `notify_` plus the part after the colon):

- `notify_update_refreshed`: the update manager's whole status after it checked for new versions, `{busy, version_info: {<name>: {...}}}`.
  The same object comes back from `GET /machine/update/status`.
- `notify_update_response`: progress of an update that is running, `{application, proc_id, message, complete}`.
- `notify_cpu_throttled`: the host processor's throttled state, `{bits, flags: [string]}`, sent only where Moonraker can read it (the
  documentation says it needs `vcgencmd`, which is a Raspberry Pi tool, so a printer on other hardware may never send it).
- `notify_announcement_update` and `notify_announcement_dismissed`: entries from Moonraker's announcement feeds,
  `{entry_id, title, description, priority ("normal" or "high"), url, dismissed}`.
- `notify_power_changed`: a power device's new state, `{device, status ("on", "off", "init", "error"), locked_while_printing, type}`.

Deliberately not kept: a changed file list (the On the printer part reads the list live), process statistics, the job queue and the webcam
list (nothing an owner acts on here), and the sudo alert (it asks for a password on the printer's own computer, which Deja Vu1 never handles).

Everything here is pure: it turns what a printer sent into short plain sentences and says "nothing" when the printer sent something it does
not understand. A line from a printer is text from outside, so it is cleaned (control characters, links) and cut before it is kept.
"""
import re

MAX_TEXT = 300
MAX_ITEMS = 30
# the printer's list holds 80 lines in all: a long feed must not push its problems out
MAX_ANNOUNCEMENTS = 10
_LINK = re.compile(r"\[([^\]]{1,200})\]\([^)]{1,400}\)")
_HTTPS = re.compile(r"^https://[^\s<>\"'\\]{1,400}$")
_UNKNOWN = ("", "?", "unknown", "none", "null")
THROTTLE_WORDS = ("Under-Voltage Detected", "Frequency Capped", "Currently Throttled",
                  "Temperature Limit Active")
POWER_STATES = ("on", "off", "init", "error")


def plain(value, limit=MAX_TEXT):
    """Text from a printer, made safe to keep: markdown links become their words, control characters and runs of space go, long text is cut."""
    text = _LINK.sub(r"\1", str(value if value is not None else ""))
    text = "".join(c if (c >= " " and c != "\x7f") else " " for c in text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def https_link(value):
    """A web address worth offering: https only, no spaces, no quotes. Anything else is None."""
    value = str(value or "").strip()
    return value if _HTTPS.match(value) else None


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _known(value):
    return isinstance(value, str) and value.strip().lower() not in _UNKNOWN


def updates_available(status):
    """
    What the update manager says is waiting, from `version_info`. A list of `{name, how}` (empty when nothing is waiting), or None when the
    printer did not give a `version_info` at all (it has no update manager, or it sent something else).

    The rule, from the fields the documentation shows:
    - the system entry counts when `package_count` is above 0;
    - an entry that carries `commits_behind` (a git repository) counts only when that list is not empty, whatever its version strings say;
    - any other entry counts when its `version` and `remote_version` are both known and differ;
    - an entry the manager marks invalid or corrupt is left out: it cannot be updated until it is repaired.
    """
    info = status.get("version_info") if isinstance(status, dict) else None
    if not isinstance(info, dict):
        return None
    found = []
    for key in sorted(info, key=str)[:MAX_ITEMS]:
        item = info[key]
        if not isinstance(item, dict):
            continue
        name = plain(item.get("name") or key, 60)
        if key == "system" or item.get("configured_type") == "system":
            count = _count(item.get("package_count"))
            if count:
                found.append({"name": "system packages", "how": f"{count} waiting"})
            continue
        if item.get("is_valid") is False or item.get("corrupt") is True:
            continue
        behind = item.get("commits_behind")
        if isinstance(behind, list):
            if behind:
                found.append({
                    "name": name,
                    "how": f"{len(behind)} new change{'' if len(behind) == 1 else 's'}"
                })
            continue
        have, want = item.get("version"), item.get("remote_version")
        if _known(have) and _known(want) and have != want:
            found.append({"name": name, "how": f"{plain(have, 40)} to {plain(want, 40)}"})
    return found


def update_words(found):
    """One sentence for `updates_available`'s list (never for an empty one)."""
    parts = [f"{f['name']} ({f['how']})" for f in found]
    return ("The printer's own update manager says updates are waiting: " + ", ".join(parts)
            + ". Deja Vu1 does not install them; the printer does, when you ask it to.")


def update_progress(params):
    """`notify_update_response` -> `{key, text, complete}`, or None."""
    row = params[0] if isinstance(params, list) and params else params
    if not isinstance(row, dict):
        return None
    app = plain(row.get("application"), 60)
    message = plain(row.get("message"), 200)
    if not app or not message:
        return None
    done = row.get("complete") is True
    return {
        "key": f"{app}:{plain(row.get('proc_id'), 20)}", "complete": done,
        "text": f"Update of {app} ended. Its last line: {message}"
        if done else f"Updating {app}: {message}"
    }


def throttle(params):
    """
    `notify_cpu_throttled` -> `{now, before, text, cleared}`. `now` are the flags describing the processor at this moment, `before` the
    "Previously ..." flags the processor keeps since it started. Nothing is reported for a state with no flags (`cleared` is True), and
    `None` is returned for anything that is not a throttled state.
    """
    row = params[0] if isinstance(params, list) and params else params
    if not isinstance(row, dict):
        return None
    flags = row.get("flags")
    bits = row.get("bits")
    if not isinstance(flags, list):
        return None
    words = [plain(f, 60) for f in flags[:8] if isinstance(f, str) and f.strip()]
    now = [w for w in words if not w.lower().startswith("previously")]
    before = [w for w in words if w.lower().startswith("previously")]
    if not words:
        return {"now": [], "before": [], "text": "", "cleared": _count(bits) in (0, None)}
    if now:
        text = f"The printer's own computer reports: {', '.join(now)}."
    else:
        text = f"The printer's own computer reported earlier since it started: {', '.join(before)}."
    return {"now": now, "before": before, "text": text, "cleared": False}


def announcements(params):
    """`notify_announcement_update` -> a list of `{key, text, priority, link}` for the entries that are not dismissed."""
    first = params[0] if isinstance(params, list) and params else params
    entries = first.get("entries") if isinstance(first, dict) else None
    if not isinstance(entries, list):
        return []
    rows = []
    for entry in entries[:MAX_ITEMS]:
        if len(rows) >= MAX_ANNOUNCEMENTS:
            break
        if not isinstance(entry, dict) or entry.get("dismissed") is True:
            continue
        key = plain(entry.get("entry_id"), 120)
        title = plain(entry.get("title"), 120)
        if not key or not title:
            continue
        note = plain(entry.get("description"), 220)
        priority = "high" if entry.get("priority") == "high" else "normal"
        rows.append({
            "key": key, "text": f"{title}: {note}" if note else title, "priority": priority,
            "link": https_link(entry.get("url"))
        })
    return rows


def dismissed(params):
    """`notify_announcement_dismissed` -> the entry id, or None."""
    first = params[0] if isinstance(params, list) and params else params
    key = plain(first.get("entry_id"), 120) if isinstance(first, dict) else ""
    return key or None


def power(params):
    """`notify_power_changed` -> `{key, text, state}`, or None. A state the documentation does not list is not reported."""
    row = params[0] if isinstance(params, list) and params else params
    if not isinstance(row, dict):
        return None
    device = plain(row.get("device"), 60)
    state = str(row.get("status") or "").lower()
    if not device or state not in POWER_STATES:
        return None
    words = {
        "on": "is on", "off": "is off", "init": "is starting up", "error": "reported an error"
    }[state]
    return {"key": device, "state": state, "text": f"Power device {device} {words}."}

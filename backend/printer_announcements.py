"""Turns what a printer's Moonraker announces into sentences.

The notifications, from Moonraker's documentation (read 11 December 2026) and,
for the last one, components/power.py:

- `notify_update_refreshed`: the update manager's status after a check, `{busy,
  version_info: {<name>: {...}}}`. `GET /machine/update/status` returns the
  same.
- `notify_update_response`: progress of a running update, `{application,
  proc_id, message, complete}`.
- `notify_cpu_throttled`: `{bits, flags: [string]}`. Needs `vcgencmd`, a
  Raspberry Pi tool, so other hardware may not send it.
- `notify_announcement_update`, `notify_announcement_dismissed`: `{entry_id,
  title, description, priority ("normal" or "high"), url, dismissed}`.
- `notify_power_changed`: `{device, status ("on", "off", "init", "error"),
  locked_while_printing, type}`.

File list changes, process statistics, the job queue and the webcam list are
ignored, and so is the sudo alert, which asks for a password on the printer's
computer. Text from a printer is cleaned and cut before it is kept.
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
    """Printer text made safe to keep: markdown links become their words, control
    characters and runs of space go, long text is cut."""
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
    """What the update manager says is waiting, as a list of `{name, how}`, or
    None without a `version_info`.

    - The system entry counts when `package_count` is above 0.
    - An entry with `commits_behind` (a git repository) counts when that list
      isn't empty.
    - Any other entry counts when `version` and `remote_version` are both known
      and differ.
    - An invalid or corrupt entry is left out, since it can't be updated until
      it is repaired.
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
    """One sentence for a non-empty list from `updates_available`."""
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
    """`notify_cpu_throttled` -> `{now, before, text, cleared}`. `now` are the
    flags at this moment, `before` the "Previously ..." flags kept since
    start-up. `cleared` is True for a state without flags; None for anything
    that isn't a throttled state."""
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
    """`notify_announcement_update` -> a list of `{key, text, priority, link}` for
    the entries that are not dismissed."""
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
    """`notify_power_changed` -> `{key, text, state}`, or None. A state the
    documentation does not list is not reported."""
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

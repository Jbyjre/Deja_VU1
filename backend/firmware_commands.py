"""
firmware_commands.py: does the printer know the commands a file calls? (pure, no printer I/O.)

A sliced file calls the printer's own commands (PRINT_START, a pause for a colour change, a timelapse hook and so on). Klipper answers a command
it has no handler for with an "Unknown command" note and carries on with the next line: nothing stops, and whatever the command should have done
(heating, a purge, a pause) does not happen. Read from the printer's published firmware source on 11 December 2026 (`gcode.py`: the dispatcher
falls back to a default handler that responds with `Unknown command:"..."`).

The list to compare with is the printer's own: Klipper's `gcode` object reports `commands`, a table of every command it has a handler for (the
printer's own macros included), asked for with `GET /printer/objects/query?gcode=commands`. A printer in an error state lists only the few
commands it keeps for starting up, so the check waits for it to recover. Nothing here ever blocks a print: it is advice, with the commands named,
and "cannot tell" when the printer gives no list. No list of commands is written here from memory.
"""

MAX_SHOWN = 8                        # command names written out in a sentence
# a file asks the printer to stop with these (colour_runs.PAUSE_COMMANDS)
PAUSE_COMMANDS = ("M600", "M601", "PAUSE")
# Klipper reads the number that starts a message's text as part of the word; the handler is the
# first four letters
TEXT_COMMANDS = ("M117 ", "M118 ")


def normalise(word):
    """One command word as the printer's table would name it."""
    word = str(word or "").upper()
    return word[:4] if word.startswith(TEXT_COMMANDS) else word


def listed_names(status):
    """The `gcode` object's status -> the set of upper-case command names it lists, or None when it lists none (the printer cannot say)."""
    commands = status.get("commands") if isinstance(status, dict) else None
    if not isinstance(commands, dict) or not commands:
        return None
    names = {str(key).upper() for key in commands if isinstance(key, str) and 0 < len(key) <= 80}
    return names or None


def used_words(commands):
    """The file's analysis `commands` ({word: {count, line}}) -> {normalised word: {count, line}}, the first line kept."""
    out = {}
    for word, row in (commands if isinstance(commands, dict) else {}).items():
        if not isinstance(row, dict):
            continue
        key = normalise(word)
        if not key:
            continue
        count = row.get("count") if isinstance(row.get("count"), int) else 1
        line = row.get("line") if isinstance(row.get("line"), int) else None
        have = out.get(key)
        if have is None:
            out[key] = {"count": count, "line": line}
        else:
            have["count"] += count
            if line is not None and (have["line"] is None or line < have["line"]):
                have["line"] = line
    return out


def _where(row):
    count, line = row["count"], row["line"]
    if count > 1 and line:
        return f"{count} times, first at line {line}"
    if count > 1:
        return f"{count} times"
    return f"line {line}" if line else "once"


def _named(rows):
    shown = [f"{row['command']} ({_where(row)})" for row in rows[:MAX_SHOWN]]
    more = len(rows) - len(shown)
    text = ", ".join(shown)
    if more == 1:
        return text + " and 1 more"
    if more > 1:
        return text + f" and {more} more"
    return text


def _sentences(missing, partial):
    pauses = [row for row in missing if row["command"] in PAUSE_COMMANDS]
    others = [row for row in missing if row["command"] not in PAUSE_COMMANDS]
    words = []
    if len(others) == 1:
        words.append(
            f"The printer does not list {_named(others)}. It skips a command it does not know, with "
            "an \"Unknown command\" note, and carries on with the next line, so whatever this one "
            "should have done does not happen.")
    elif others:
        words.append(
            f"The printer does not list these commands: {_named(others)}. It skips a command it "
            "does not know, with an \"Unknown command\" note, and carries on with the next line, so "
            "whatever they should have done does not happen.")
    if len(pauses) == 1:
        words.append(
            f"The file asks the print to stop with {_named(pauses)}, and the printer does not list "
            "that command, so it skips it and the print does not stop there.")
    elif pauses:
        words.append(
            f"The file asks the print to stop with {_named(pauses)}, and the printer does not list "
            "those commands, so it skips them and the print does not stop there.")
    if partial:
        words.append(
            "The file uses more different commands than were compared, so this list may be short.")
    return words


def check(commands, listed, *, real=True, error=False, capped=False):
    """Compare the commands a file calls with the printer's own list.

    `commands`: the analysis' `commands`; `listed`: set of upper-case names, or None when the printer gave none; `real`: False for a practice
    printer (it has no firmware to ask: nothing is said); `error`: the printer is in an error state (its list is short then).
    Returns {state: checked | cannot_tell | practice | none, missing: [{command, count, line}], missing_total, used, listed, words, why}.
    """
    used = used_words(commands)
    out = {
        "state": "none", "missing": [], "missing_total": 0, "used": len(used), "listed": None,
        "words": [], "why": None
    }
    if not real:
        out["state"] = "practice"
        return out
    if not used:
        return out
    if error:
        out["state"] = "cannot_tell"
        out["why"] = (
            "The printer is reporting an error, and a printer in that state lists only the commands "
            "it keeps for starting up, so the file's commands were not compared with it.")
    elif not listed:
        out["state"] = "cannot_tell"
        out["why"] = (
            "The printer did not give a list of the commands it knows, so the file's commands were "
            "not compared with it."
        )
    if out["state"] == "cannot_tell":
        out["words"] = [out["why"]]
        return out
    missing = sorted(({"command": word, "count": row["count"], "line": row["line"]}
                      for word, row in used.items() if word not in listed),
                     key=lambda row: (row["line"] is None, row["line"] or 0, row["command"]))
    out.update(state="checked", missing=missing, missing_total=len(missing), listed=len(listed),
               words=_sentences(missing, capped))
    return out

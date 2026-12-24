"""
head_map.py
===========

Which head prints which of the file's colours, for one print.

A sliced file names its colours as tools: T0 is the first colour, T1 the
second. On a U1 each tool is sent to a head through the printer's head map, a
table with one slot per file tool. The slicer's own order is the identity (T0
to head 0, T1 to head 1), and a person can change it on the printer's screen
when they start a print from there. Deja Vu1 does the same from Confirm Print:
a spool that sits in the wrong head can print a colour without slicing the
file again.

What the printer does with the table (from its published firmware):

  * It takes the table one slot at a time, while it is idle. While a print
    is running or paused it refuses a change, in its own words.
  * It clears the table to the identity itself when a print ends, fails or
    is cancelled, so a swap holds for one print.

This module is the pure part: it checks a request, works out which slots to
change and words the answer. It never talks to a printer. The table Deja Vu1
writes is always a permutation (each head used once), so two colours never end
up on one head; the printer would take a table that does not, and the print
would then draw two colours from one spool.
"""

HEADS = ("T0", "T1", "T2", "T3")


def identity(count=len(HEADS)):
    return list(range(count))


def table_from(raw, count=len(HEADS)):
    """The first `count` slots of the printer's table as ints, or None when the printer gave nothing usable.

    A table whose slots point outside the heads is not trusted: the app then says it cannot see the map
    rather than building a change on top of it.
    """
    if not isinstance(raw, list) or len(raw) < count:
        return None
    first = raw[:count]
    if not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v < count for v in first):
        return None
    return list(first)


def is_identity(table):
    return table is not None and list(table) == identity(len(table))


def state_fields(table):
    """What a printer's state carries for this table: the whole table, and the entries that differ.

    `extruder_map` keeps its old shape (file tool to head, changed entries only, absent when nothing changed)
    because the print gate, rules and filament inventory already read it.
    """
    out = {}
    if table is None:
        return out
    out["head_map_table"] = list(table)
    changed = {f"T{i}": f"T{head}" for i, head in enumerate(table) if head != i}
    if changed:
        out["extruder_map"] = changed
    return out


def reset_in(live):
    """Give a practice printer's table back to the identity (the printer does this itself when a print ends)."""
    live["head_map_table"] = identity()
    live.pop("extruder_map", None)


def current(state):
    """The head map a printer's state reports, or None when it does not say."""
    return table_from((state or {}).get("head_map_table"), len(HEADS))


def refusal(state):
    """Why the map cannot be changed right now, in words, or None when it can."""
    if not state or state.get("link_lost"):
        return "The printer is not answering, so its head map cannot be changed"
    if state.get("state") in ("printing", "paused"):
        return ("The printer is busy with a print. It takes a head change only while it is idle, "
                "so set the heads before starting")
    if state.get("state") == "error":
        return "The printer is reporting an error. Clear it before changing which head prints which colour"
    if current(state) is None:
        return ("This printer did not report its head map, so Deja Vu1 cannot change it. "
                "Change it on the printer's own screen when you start the print")
    return None


def _head(value, name):
    if isinstance(value, str) and value in HEADS:
        return int(value[1])
    raise ValueError(f"{name} must be one of {', '.join(HEADS)}")


def target(body, now):
    """The table a request asks for, built on the printer's current table `now`.

    `{"reset": true}` gives every colour back its own head, `{"table": [2, 1, 0, 3]}` sets a whole table that uses
    each head once (how a screen puts back what it found). `{"colour": "T0", "head": "T2"}` sends that
    colour to that head and moves whichever colour had the head to the head the first one left (a swap),
    so each head stays used once.
    """
    if not isinstance(body, dict):
        raise ValueError("Say which colour goes to which head")
    if body.get("reset"):
        return identity(len(now))
    if "table" in body:                    # put back exactly what a person's screen held before
        asked = body["table"]
        if (not isinstance(asked, list) or len(asked) != len(now)
                or table_from(asked, len(now)) is None or not is_valid(asked)):
            raise ValueError("The head map must send each colour to a different head, T0 to T3")
        return list(asked)
    colour = _head(body.get("colour"), "colour")
    head = _head(body.get("head"), "head")
    out = list(now)
    holder = out.index(head)               # the colour that sits on the wanted head now
    out[holder], out[colour] = out[colour], out[holder]
    return out


def changes(now, wanted):
    """(file tool, head) for every slot that differs, in slot order."""
    return [(i, head) for i, head in enumerate(wanted) if now[i] != head]


def is_valid(table):
    return table is not None and sorted(table) == identity(len(table))


def words(table):
    """One line for the screen: what prints where, or that nothing is swapped."""
    if is_identity(table):
        return "Every colour prints on its own head"
    parts = [
        f"{HEADS[i]}'s colour prints on {HEADS[head]}" for i, head in enumerate(table) if head != i
    ]
    return "; ".join(parts)


def result(table, was, printer_said=None):
    """The answer to a change: the map now, what it was and a line in words."""
    out = {
        "head_map_table": list(table),
        "was": list(was),
        "changed": list(table) != list(was),
        "extruder_map": state_fields(table).get("extruder_map", {}),
        "words": words(table),
        "verified": True,
    }
    if printer_said:
        out["printer_said"] = printer_said
    return out

"""
What the screen says when the printer's software does not answer, and why.

moon.py sorts every silence into a kind (unreachable, klipper, key, http, reply, reading). One plain sentence for each
means "waiting" never hides a key that is missing or a firmware that is not running, and the page can say how long it
has been and what to do. Nothing here mentions a computer: this screen runs on the printer and needs nothing else.
"""

# after this the words stop saying "that's normal" and say how long it has been
LONG_S = 90.0


def waited(seconds):
    """'under a minute', '3 minutes', '1 hour 5 minutes'."""
    if seconds is None or seconds < 60:
        return "under a minute"
    m = int(seconds // 60)
    if m < 60:
        return "%d minute%s" % (m, "" if m == 1 else "s")
    h, m = divmod(m, 60)
    return "%d hour%s%s" % (h, "" if h == 1 else "s", (" %d minute%s" %
                                                       (m, "" if m == 1 else "s")) if m else "")


def words(why=None, seconds=None, detail=""):
    """(short, title, text): the top bar's few words, the page's heading and the page's sentences."""
    long = seconds is not None and seconds >= LONG_S
    if why == "klipper":
        if long:
            return (
                "Firmware not connected", "The printer's firmware isn't connected",
                "Klipper, the firmware that runs the motors and heaters, has not connected to "
                "Moonraker for %s. Restarting the printer usually clears it. This screen keeps "
                "asking."
                % waited(seconds))
        return (
            "Firmware not connected", "The printer's firmware isn't connected",
            "Moonraker is up, but Klipper, the firmware that runs the motors and heaters, isn't "
            "connected to it yet. After a start this clears within about a minute. This screen "
            "keeps asking.")
    if why == "key":
        return (
            "Needs a key", "The printer asks for a key",
            "Moonraker is set to ask for a login key and this screen has none. Add it to "
            "screen.json as moonraker_key; the printer screen guide shows how. Snapmaker's screen "
            "works without it."
        )
    if why == "http":
        return ("Unexpected answer", "The printer sent an error",
                "Moonraker answered, but not with printer readings%s. This screen keeps asking."
                % ((" (%s)" % detail) if detail else ""))
    if why in ("reply", "reading"):
        return (
            "Answer not readable", "The printer's answer can't be read",
            "The printer answered, but this screen couldn't make sense of it. It keeps asking, and "
            "writes what it saw to its problem log.")
    if long:
        return (
            "Waiting for the printer", "The printer isn't answering",
            "Moonraker has not answered for %s. This screen keeps trying. If it stays silent, "
            "restarting the printer clears most causes." % waited(seconds))
    return (
        "Waiting for the printer", "Waiting for the printer",
        "The printer's software, Moonraker, isn't answering yet. That's normal for a minute or two "
        "after the printer starts. This screen keeps trying by itself.")

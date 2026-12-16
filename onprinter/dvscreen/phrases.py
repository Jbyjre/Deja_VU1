"""Short lines for the home page, so a printer that is waiting or working has a bit of character.

Every line here was written for Deja Vu1. They rotate slowly, never cover a warning (a hint always wins) and can be
switched off in Settings, Screen ("Fun lines").
"""

IDLE = (
    "Four heads. Zero arguments.",
    "The bed is level. Emotionally, too.",
    "Nozzles parked. Thoughts empty.",
    "The plate is clean. Probably.",
    "Spools loaded. Snacks not included.",
    "Ready when you are. No rush.",
    "All four heads parked and behaving.",
    "Waiting for a file. Patiently.",
    "A clean plate beats a lucky one.",
)

PRINTING = (
    "Layer by layer, like slow lasagna.",
    "Head swap choreography in progress.",
    "Spaghetti is not on the menu today.",
    "Making plastic look intentional.",
    "Turning a file into a thing.",
    "Four heads, one plan.",
    "Still printing. Still proud of it.",
    "Good things take layers.",
    "Doing the slow part for you.",
)

DONE = (
    "Fresh off the plate.",
    "Done. Let it cool before you pry.",
    "Another one for the shelf.",
)

PERIOD = 9.0


def pick(kind, now):
    """The line to show at time `now` for "idle", "printing" or "done", stepping every PERIOD seconds."""
    lines = {"idle": IDLE, "printing": PRINTING, "done": DONE}.get(kind) or IDLE
    return lines[int(now // PERIOD) % len(lines)]

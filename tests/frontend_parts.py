"""Puts the big frontend files back together for tests that search their code. The
parts load in order (index.html for scripts and styles, GAME_PARTS in
app-extras.js for the arcade) and share one scope, so a test finds a piece of
code whichever file it is in."""

import os
import re

FRONTEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

PARTS = {
    "app.js": [
        "app.js",
        "app-demo.js",
        "app-shell.js",
        "app-modules.js",
        "app-print.js",
        "app-extras.js",
        "app-start.js",
    ],
    "games.js": [
        "games.js",
        "games-classic.js",
        "games-arcade.js",
        "games-shell.js",
        "games-puzzle.js",
        "games-v2.js",
        "games-world.js",
    ],
    "theme.css": ["theme.css", "theme-screens.css", "theme-shell.css"],
    "workshop.css": ["workshop.css", "workshop-files.css", "workshop-panels.css"],
    "workshop.js": [
        "workshop-status.js",
        "workshop-twin.js",
        "workshop-camera.js",
        "workshop-files.js",
        "workshop-live.js",
        "workshop.js",
    ],
    "twin3d.js": ["twin3d-shapes.js", "twin3d-motion.js", "twin3d-labels.js", "twin3d.js"],
    "assistant.js": ["assistant-view.js", "assistant-chat.js", "assistant.js"],
    "farm.js": ["farm-fleet.js", "farm-autoprint.js", "farm.js"],
    "style.css": ["style.css", "style-games.css", "style-layout.css"],
}


def parts_of(name):
    """The files that make up `name`, in load order (just `name` for a file that was not split)."""
    return PARTS.get(name, [name])


def read_frontend(name):
    """The text of frontend/<name>, with every part of a split file joined in load order."""
    texts = []
    for part in parts_of(name):
        with open(os.path.join(FRONTEND, part), encoding="utf-8") as f:
            texts.append(f.read())
    return "\n".join(texts)


def flat(code):
    """The code with each run of spaces and line breaks as one space and none just
    inside round or square brackets. A test that looks for a piece of code in
    it finds the piece however the lines are wrapped."""
    return re.sub(r"(?<=[(\[]) | (?=[)\]])", "", re.sub(r"\s+", " ", code))

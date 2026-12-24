"""
The assistant's tools for parts and for the Slicer.

parts / part_check / part_use: what has been made, how each version measures, and which version the next change
builds on. All of it lives in `part_versions` and `part_check`; these functions only put it in the assistant's words.

slicer_plan: a list of steps for the Slicer's plate (add a model, arrange, turn, change a setting, slice, send) that the
owner runs with one press. The assistant never reaches into the Slicer: the plate lives in the owner's browser, so a plan
is a proposal, checked here against the same tables the Slicer uses (the library, the settings list and their limits) and
carried out there, step by step, through the Slicer's own buttons. A step that needs the printer to start something goes
no further than Confirm Print, where only the owner's tap starts a print.
"""

import file_library
import part_versions
import plugins
import process_settings
from ai_assistant_part1 import Refused, _lib_name

MAX_STEPS = 24
MAX_COPIES = 20
MODEL_KINDS = ("stl", "3mf", "obj")


def parts():
    return part_versions.for_assistant()


def part_check(name):
    """Measure any library model: size, volume, weight if solid, whether it is a closed shell, how many pieces."""
    name = _lib_name(name)
    facts = part_versions.facts_of_file(name)
    out = {
        "name": name, **{
            k: facts[k] for k in ("triangles", "size_mm", "volume_cm3", "weight_g", "material", "watertight", "open_edges", "non_manifold_edges", "pieces", "verdict") if k in facts
        }
    }
    if "weight_g" in out:
        out["weight_note"] = (
            "if solid all the way through; a print uses less. Slice it for the real figure."
        )
    found = part_versions.find(name)
    if found:
        out["part"], out["version"] = found
    return out


def part_use(part, version):
    """Make an earlier version the one the next change builds on. Later versions stay."""
    shown = part_versions.use(part, version)
    current = next(v for v in shown["versions"] if v["n"] == shown["current"])
    return {
        "part": shown["name"],
        "now_building_on": {"version": current["n"], "file": current["file"]},
        "note": "Nothing was deleted: every version is still there. Use edit_model on this file to "
                "change it."
    }


def _model_file(step):
    """The library file a plan's add step means: a file name, or a part (its current version)."""
    if step.get("part") and not step.get("file"):
        shown = part_versions.require(step["part"])
        version = next((v for v in shown["versions"] if v["n"] == shown["current"]), None)
        if not version:
            raise ValueError(f"{shown['name']} has no versions yet")
        return version["file"]
    if not step.get("file"):
        raise ValueError("An add step needs a file (or a part)")
    name = _lib_name(step["file"])
    if not file_library.exists(name):
        raise ValueError(f"There is no file called {step['file']} in the library")
    return name


def _ui_value(option, stored):
    """A setting's value as the Slicer's settings sheet holds it: switches true/false, numbers as numbers."""
    kind = option["type"]
    if kind == "bool":
        return stored == "1"
    if kind == "percent":
        return float(str(stored).rstrip("%"))
    if kind in ("int", "float"):
        number = float(stored)
        return int(number) if kind == "int" else number
    return stored


def _shown(value):
    if isinstance(value, bool):
        return "on" if value else "off"
    return f"{value:g}" if isinstance(value, float) else str(value)


def _words_for_settings(rows):
    bits = []
    for row in rows[:4]:
        unit = row["unit"]
        bits.append(
            f"{row['label']} {_shown(row['value'])}{(' ' + unit) if unit and unit != '%' else unit}"
        )
    more = len(rows) - 4
    return "Set " + ", ".join(bits) + (f" and {more} more" if more > 0 else "")


def _step(raw, index, seen):
    if not isinstance(raw, dict):
        raise ValueError(f"Step {index}: each step is an object with a do")
    do = str(raw.get("do") or "").strip().lower()
    if do == "add":
        file = _model_file(raw)
        if file_library.kind_of(file) not in MODEL_KINDS:
            raise ValueError(
                f"Step {index}: {file} isn't a model the Slicer can put on a plate (STL, 3MF or "
                "OBJ)"
            )
        copies = raw.get("copies", 1)
        try:
            copies = int(copies)
        except (TypeError, ValueError):
            raise ValueError(f"Step {index}: copies is a whole number")
        if not 1 <= copies <= MAX_COPIES:
            raise ValueError(f"Step {index}: copies is from 1 to {MAX_COPIES}")
        return {"do": "add", "file": file, "copies": copies,
                "words": f"Put {file} on the plate" + (f" {copies} times" if copies > 1 else "")}
    if do == "clear":
        return {"do": "clear", "words": "Start with an empty plate"}
    if do == "arrange":
        return {"do": "arrange", "words": "Arrange everything on the plate"}
    if do == "orient":
        return {"do": "orient", "words": "Turn the models so they need the least support"}
    if do == "set":
        changes = raw.get("settings")
        if not isinstance(changes, dict) or not changes:
            raise ValueError(
                f"Step {index}: set needs settings, an object of setting names and values")
        rows = []
        for key, value in list(changes.items())[:24]:
            stored = process_settings.validate(str(key), value)
            option = process_settings.OPTIONS[str(key)]
            ui = _ui_value(option, stored)
            rows.append({
                "key": str(key), "label": option["label"], "value": ui,
                "unit": option.get("unit", ""), "group": option["tab"] + " › " + option["section"]
            })
        return {"do": "set", "changes": rows, "words": _words_for_settings(rows)}
    if do == "slice":
        seen["sliced"] = True
        return {"do": "slice", "words": "Slice the plate"}
    if do == "send":
        to = str(raw.get("to") or "confirm").lower()
        if to not in ("queue", "confirm"):
            raise ValueError(f"Step {index}: send goes to the queue or to Confirm Print")
        if not seen.get("sliced"):
            raise ValueError(
                f"Step {index}: put a slice step before send: there is no G-code to send until the "
                "plate is sliced"
            )
        seen["sent"] = True
        return {"do": "send", "to": to,
                "words": "Add the G-code to the print queue" if to == "queue"
                else "Open Confirm Print for the G-code (only your tap starts the print)"}
    raise ValueError(
        f"Step {index}: do is add, clear, arrange, orient, set, slice or send, not {do or 'empty'}")


def slicer_plan(steps, why=""):
    """Check a list of Slicer steps and hand it to the owner as one card with a button. Nothing is done here."""
    if not isinstance(steps, list) or not steps:
        raise ValueError(
            "steps must be a list: each one an object with do (add, clear, arrange, orient, set, "
            "slice or send)"
        )
    if len(steps) > MAX_STEPS:
        raise Refused(f"That is more than {MAX_STEPS} steps for one plan")
    seen, rows = {}, []
    for i, raw in enumerate(steps, 1):
        if seen.get("sent"):
            raise ValueError(
                f"Step {i}: nothing comes after send; make a second plan for what follows")
        try:
            rows.append(_step(raw, i, seen))
        except ValueError as error:
            if str(error).startswith("Step "):
                raise
            raise ValueError(f"Step {i}: {error}") from None
    return {
        "proposal": "slicer", "steps": rows, "why": " ".join(str(why or "").split())[:600],
        "note": "A plan with a button is on screen. Nothing happens on the plate until the owner "
                "presses it."
    }


def plugin_draft(plugin, why=""):
    """
    A plugin of Confirm Print checks drafted from the owner's words, checked by the same rules as a plugin.json
    from a folder, and handed back as a card. Nothing is installed here: the owner's press installs it, and a new plugin starts off.
    A drafted plugin holds checks only: a pane runs a script and an action sends G-code, so those are written by a person.
    """
    if not isinstance(plugin, dict):
        raise ValueError("plugin must be one object: id, name, version, description and checks")
    if plugin.get("pane") or plugin.get("actions"):
        raise Refused(
            "A drafted plugin holds checks only. A pane or an action (G-code) is written by hand in "
            "the plugin's folder")
    draft = dict(plugin, permissions=[])
    clean = plugins.validate(draft)
    if not clean["checks"]:
        raise ValueError(
            "Give the plugin at least one check: when (material, plate type, hours, grams, cost or "
            "heads) and the words to say"
        )
    if any(row["id"] == clean["id"] and row.get("builtin")
           for row in plugins.listing().get("plugins", [])):
        raise ValueError("That id belongs to a built-in plugin. Choose another id")
    return {
        "proposal": "plugin", "plugin": clean, "why": " ".join(str(why or "").split())[:600],
        "note": "A draft plugin with an Add button is on screen. Nothing is installed until the "
                "owner presses it, and it starts off."
    }

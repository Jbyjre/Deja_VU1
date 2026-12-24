"""
Your own AI app, looking at your printer through Deja Vu1.

An AI app on this computer that speaks the Model Context Protocol (Claude Desktop and many others) starts
`start.py --mcp` (mcp_server.py), which asks here. Off until the owner switches it on, and then in two steps: "look"
reads and never changes anything; "help" also does the small things the built-in assistant may do by itself (a light, a
fan, a pause, a file in the queue). Whatever the assistant has to ask about first, such as heating, cancelling or starting
a print, is refused here and stays in Deja Vu1, where a person presses the button. Every call passes the assistant's own
checks: module switches, watch-only, the limits.
"""

import inspect
import json
import os
import sys
import threading
import time
from collections import deque

import ai_assistant
import ai_assistant_part2 as _part2
import ai_assistant_part3 as _part3
import black_box
import finish_job
import mock_moonraker
import modules
import print_gate
import storage

LEVELS = ("off", "look", "help")
# Rules that go on acting by themselves later are the owner's to write, so no other app touches them.
_NEVER = {"automation_add", "automation_toggle", "automation_remove", "print_watch"}
_PATH = os.path.join(storage.DATA_DIR, "ai_bridge.json")
_lock = threading.Lock()
_calls = deque(maxlen=20)
MAX_ANSWER = 60000


def level():
    data = storage.load_json(_PATH, {})
    value = data.get("level") if isinstance(data, dict) else None
    return value if value in LEVELS else "off"


def set_level(value):
    if value not in LEVELS:
        raise ValueError("Choose off, look or help")
    with _lock:
        storage.save_json(_PATH, {"level": value})
    return status()


def _recordings(printer):
    if not modules.is_enabled(black_box.MODULE):
        raise ai_assistant.Refused("The black box is switched off")
    rows = black_box.status(printer)
    out = []
    for row in rows["records"][:5]:
        rec = black_box.record(printer, row["id"])
        out.append({
            **{
                k: rec.get(k) for k in ("id", "words", "code", "file", "head", "layer", "layers", "z", "practice")
            }, "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(rec["at"])),
            "readings_show": rec["signs"]
        })
    return {"recordings": out, "failed_by_head": rows["by_head"], "pattern": rows["pattern"]}


# Three things an app outside asks for that the built-in assistant has buttons for: (level, words, arguments, how).
_OWN = {
    "check_print": (
        "read",
        "Everything Confirm Print checks for a sliced file on this printer: what blocks it, "
        "warnings, and which head has the right filament. Prints nothing.",
        {"filename": True},
        lambda printer, filename: print_gate.summary(filename),
    ),
    "why_it_stopped": (
        "read",
        "What the black box recorded before the last prints stopped: the head in use, the layer and "
        "what the readings show.",
        {},
        lambda printer: _recordings(printer),
    ),
    "print_the_rest": (
        "safe",
        "Save a new sliced file with only what is missing from a stopped print, to glue onto the "
        "part. Give the height in mm that is still good, or the layer to start from. Starts "
        "nothing.",
        {"filename": True, "good_height_mm": False, "layer": False},
        lambda printer, filename, good_height_mm=None, layer=None: finish_job.make(
            filename, printer, layer, good_height_mm
        ),
    ),
}


def _offered(now):
    names = {"look": ("read",), "help": ("read", "safe")}.get(now, ())
    return {n: t for n, t in _part3.TOOLS.items() if t["level"] in names and n not in _NEVER}


def tools():
    """The list an AI app reads: name, words, a schema of the arguments, and whether it only looks."""
    now, out = level(), []
    for name, tool in sorted(_offered(now).items()):
        wanted = [p for p in inspect.signature(tool["run"]).parameters.values()
                  if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
        open_ended = any(p.kind == p.VAR_KEYWORD
                         for p in inspect.signature(tool["run"]).parameters.values())
        schema = {
            "type": "object", "properties": {p.name: {} for p in wanted},
            "additionalProperties": open_ended
        }
        needed = [p.name for p in wanted if p.default is p.empty]
        if needed:
            schema["required"] = needed
        words = tool["what"] + (f" Arguments: {tool['args']}." if tool["args"] else "")
        out.append({
            "name": name, "description": words, "inputSchema": schema,
            "annotations": {"readOnlyHint": tool["level"] == "read"}
        })
    for name, (kind, words, args, _run) in _OWN.items():
        if now == "help" or (now == "look" and kind == "read"):
            types = {"good_height_mm": "number", "layer": "integer"}
            out.append(
                {
                    "name": name,
                    "description": words,
                    "annotations": {"readOnlyHint": kind == "read"},
                    "inputSchema": {
                        "type": "object",
                        "properties": {a: {"type": types.get(a, "string")} for a in args},
                        "required": [a for a, must in args.items() if must],
                        "additionalProperties": False,
                    },
                }
            )
    for tool in out:            # any of them can be asked of another printer
        tool["inputSchema"]["properties"]["printer"] = {
            "type": "string",
            "description": "A printer's id from the printers tool. The first printer when left out."
        }
    return out


def call(name, args, demo=False):
    """Run one tool. Returns {"ok", "answer"}; a refusal is an answer in words, never an error."""
    now, args = level(), dict(args) if isinstance(args, dict) else {}
    printer = args.pop("printer", None) or mock_moonraker.selected_printer_id()
    if now == "off":
        return {
            "ok": False,
            "answer": "Other AI apps are switched off in Deja Vu1. The owner can switch them on in "
                      "Settings, Advanced"
        }
    if printer not in mock_moonraker.printer_ids():
        return {
            "ok": False,
            "answer": f"There is no printer {str(printer)[:60]}. The printers tool lists them"
        }
    allowed = {t["name"] for t in tools()}
    if name not in allowed:
        known = name in _part3.TOOLS or name in _OWN
        words = ((f"{name} is not open to other AI apps" +
                  (" while they may only look" if now == "look" else "")
                  + ". The owner does this in Deja Vu1")
                 if known else f"There is no tool called {str(name)[:60]}")
        ok, answer = False, {"refused": words}
    else:
        with mock_moonraker.use_printer(printer):
            ctx = _part2._ctx(printer, demo)
            if name in _part3.TOOLS and _part3._needs_yes(name, args, "balanced"):
                ok, answer = False, {
                    "refused": f"{name} with these values needs the owner's yes, so it is done in "
                               "Deja Vu1"
                }
            elif name in _OWN:
                ok, answer = _own(name, args, printer, ctx)
            else:
                ok, answer = _part3._carry_out(name, args, ctx)
    _calls.appendleft({"at": round(time.time()), "tool": str(name)[:60], "ok": bool(ok)})
    image = answer.pop("_image", None) if isinstance(answer, dict) else None
    text = json.dumps(answer, ensure_ascii=False, default=str)
    if len(text) > MAX_ANSWER:
        text = text[:MAX_ANSWER] + " ... (cut short)"
    return {
        "ok": bool(ok), "answer": text,
        "image": {"mime": image[0], "data": image[1]} if image else None
    }


def _own(name, args, printer, ctx):
    try:
        if not modules.is_enabled("file_library") and name != "why_it_stopped":
            raise ai_assistant.Refused("The file library is switched off")
        if not ctx["live"] and name != "print_the_rest":
            raise ai_assistant.Refused("No printer is connected")
        if "filename" in args and not isinstance(args["filename"], str):
            raise ValueError("filename is the name of a file in Files")
        return True, _OWN[name][3](printer, **args)
    except TypeError:
        return False, {"refused": f"{name} takes: {', '.join(_OWN[name][2]) or 'nothing'}"}
    except Exception as error:                  # noqa: BLE001 - the reason is the answer
        return False, {"refused": str(error) or error.__class__.__name__}


def status(here=True):
    """The card in Settings: the switch, what an app needs to be told, and what apps did lately. `here` False (a phone) leaves
    out where Deja Vu1 is installed."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    entry = {
        "command": (sys.executable or "python3").replace("pythonw.exe", "python.exe"),
        "args": [os.path.join(root, "start.py"), "--mcp"]
    }
    if os.environ.get("PORT") and os.environ["PORT"] != "8000":
        entry["env"] = {"PORT": os.environ["PORT"]}
    return {
        "level": level(), "tools": len(tools()),
        "config": json.dumps({"mcpServers": {"deja-vu1": entry}}, indent=2) if here else "",
        "command": " ".join(f'"{p}"' if " " in p else p
                            for p in [entry["command"]] + entry["args"]) if here else "",
        "calls": list(_calls)
    }

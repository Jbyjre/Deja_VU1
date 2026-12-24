"""
Deja Vu1 in a terminal: `python3 start.py --terminal`, or one command such as `python3 start.py --terminal status`.

For a printer you look after over SSH, on a Raspberry Pi with no desktop, or in a script. It is another window on the
Deja Vu1 that is already running on this computer (it starts one when none is), so every rule there holds here too:
Confirm Print checks a file before it starts, watch-only refuses, and a command the printer turns down is shown as
turned down. It never talks to a printer by itself.
"""

import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = int(os.environ.get("PORT", 8000))
HELP = """Deja Vu1 in the terminal

  python3 start.py --terminal                    the full screen: heads, temperatures, camera, files
  python3 start.py --terminal status             every printer on one line each
  python3 start.py --terminal files              the sliced files in Files
  python3 start.py --terminal check FILE         the checks Confirm Print makes, without printing
  python3 start.py --terminal print FILE         check it, ask, then print it
  python3 start.py --terminal rest FILE --height 42.5
                                                 a new file with only what is above 42.5 mm (or --layer 200)
  python3 start.py --terminal pause | resume | cancel
  python3 start.py --terminal send "G28"         one line of G-code
  python3 start.py --terminal wait               stay until the print ends

  --printer NAME   the printer, by name or number (the first one otherwise)
  --json           the raw answer, for a script
  --yes            do not ask before a print starts or is cancelled
  --bed-clear      say that the bed is empty (print asks otherwise)
  --demo           practice printers

It ends with 0 when all is well, 1 when something was refused or went wrong, 2 for a command it does not know and 3
when no printer is connected."""


class Refused(Exception):
    """Deja Vu1 or the printer said no; the words are for the person."""


# ---------------------------------------------------------------------------
# Talking to the Deja Vu1 on this computer
# ---------------------------------------------------------------------------

class Link:
    def __init__(self, port=PORT, demo=False, printer=None):
        self.base, self.demo, self.printer = f"http://127.0.0.1:{port}", demo, printer

    def _url(self, path, params):
        query = {k: v for k, v in params.items() if v is not None}
        if self.demo:
            query["demo"] = 1
        if self.printer:
            query.setdefault("printer", self.printer)
        return self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")

    def raw(self, path, body=None, timeout=20, **params):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self._url(path, params),
            data=data,
            headers={"Content-Type": "application/json"} if data else {})
        try:
            with urllib.request.urlopen(
                    request, timeout=timeout
            ) as reply:  # nosec B310: always this computer's own http address
                return reply.headers.get("Content-Type", ""), reply.read()
        except urllib.error.HTTPError as exc:
            try:
                words = json.loads(exc.read().decode("utf-8", "replace")).get("error")
            except (ValueError, AttributeError):
                words = None
            raise Refused(words or f"Deja Vu1 answered {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise Refused("Deja Vu1 does not answer on this computer") from exc

    def ask(self, path, body=None, timeout=20, **params):
        _kind, raw = self.raw(path, body, timeout, **params)
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise Refused("Deja Vu1 gave an answer that could not be read") from exc

    def printers(self):
        rows = self.ask("/api/fleet").get("printers") or []
        return [r for r in rows if self.demo or not r.get("demo")]

    def choose(self, wanted):
        """Select a printer by number, id or (part of) its name."""
        rows = self.printers()
        if not rows:
            raise NoPrinter("No printer is connected. Add one in Deja Vu1, or use --demo")
        if not wanted:
            self.printer = rows[0]["id"]
            return rows[0]
        low = str(wanted).lower()
        if low.isdigit() and 1 <= int(low) <= len(rows):
            row = rows[int(low) - 1]
        else:
            hits = [r for r in rows if low in (r["id"].lower(), str(r["name"]).lower())] or \
                   [r for r in rows if low in str(r["name"]).lower()]
            if len(hits) != 1:
                raise Refused(
                    f"{'More than one' if hits else 'No'} printer matches {wanted}. There is: "
                    + ", ".join(str(r["name"]) for r in rows))
            row = hits[0]
        self.printer = row["id"]
        return row


class NoPrinter(Refused):
    pass


# ---------------------------------------------------------------------------
# Words and colours
# ---------------------------------------------------------------------------

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_SGR = re.compile(r"\x1b\[[0-9;]*m")


def plain(value, limit=200):
    """Text from a file or a printer with nothing in it that could steer the terminal."""
    return _CONTROL.sub("", str("" if value is None else value))[:limit]


def width(text):
    return len(_SGR.sub("", text))


def fit(text, cols):
    """Exactly `cols` characters wide, colour codes not counted."""
    out, seen, at = [], 0, 0
    while at < len(text) and seen < cols:
        code = _SGR.match(text, at)
        if code:
            out.append(code.group())
            at = code.end()
        else:
            out.append(text[at])
            seen += 1
            at += 1
    return "".join(out) + ("\x1b[0m" if "\x1b" in text else "") + " " * (cols - seen)


class Ink:
    """Colour codes, or nothing at all when colour is not wanted (NO_COLOR, a pipe)."""

    def __init__(self, on=True):
        self.on = on

    def __call__(self, text, *codes):
        return f"\x1b[{';'.join(codes)}m{text}\x1b[0m" if self.on and codes else str(text)

    def rgb(self, text, fore=None, back=None):
        codes = (["38;2;%d;%d;%d" % fore] if fore else []) + (
            ["48;2;%d;%d;%d" % back] if back else []
        )
        return self(text, *codes)


BLUE, GREEN, AMBER, RED, DIM, BOLD = "38;5;75", "38;5;78", "38;5;221", "38;5;203", "38;5;245", "1"
STATE_INK = {"printing": BLUE, "paused": AMBER, "error": RED, "complete": GREEN, "ready": GREEN}


def hex_rgb(value):
    return (tuple(int(value[i:i + 2], 16)
                  for i in (1, 3,
                            5)) if re.fullmatch(r"#[0-9a-fA-F]{6}", str(value or "")) else None)


def hours(value):
    if not isinstance(value, (int, float)):
        return "-"
    minutes = int(round(value * 60))
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def bar(share, cols, ink, code=BLUE):
    share = min(1.0, max(0.0, share or 0.0))
    full = int(share * cols)
    part = "" if full == cols else " ▏▎▍▌▋▊▉"[int((share * cols - full) * 8)].strip()
    return ink("█" * full + part, code) + ink("░" * (cols - full - len(part)), DIM)


def one_line(row, ink):
    word = plain(row.get("state") or "?")
    out = f"{plain(row.get('name'), 28):<20} {ink(f'{word:<9}', STATE_INK.get(word, DIM))}"
    if word in ("printing", "paused"):
        out += f" {100 * (row.get('progress') or 0):3.0f}%  {plain(row.get('current_file'), 44)}"
        if row.get("remaining_hours") is not None:
            out += f"  {hours(row['remaining_hours'])} left"
    problem = row.get("problem")
    if row.get("link_lost"):
        out += ink("  not answering", RED)
    elif isinstance(problem, dict):
        out += ink(f"  {plain(problem.get('title') or problem.get('code'))}", RED)
    return out


def file_row(entry):
    summary = entry.get("summary") or {}
    grams = summary.get("filament_grams")
    about = [
        hours(summary["estimated_hours"]) if summary.get("estimated_hours") else "",
        f"{grams:.0f} g" if isinstance(grams, (int, float)) else "",
        " ".join(summary.get("tools_used") or [])
    ]
    return plain(entry.get("name"), 120), ", ".join(a for a in about if a)


def check_lines(found, ink):
    """Confirm Print's answer, worst first."""
    head = {
        "blocked": ("Blocked", RED), "confirm": ("Ready to print", GREEN),
        "warn": ("Look at this first", AMBER)
    }
    words, code = head.get(found.get("verdict"), (plain(found.get("verdict")), AMBER))
    out = [ink(words, BOLD, code)]
    out += [ink("  ! ", RED) + plain(t) for t in found.get("blocking") or []]
    out += [ink("  ? ", AMBER) + plain(t) for t in found.get("warnings") or []]
    for row in found.get("filament") or []:
        match = row.get("status") == "match"
        out.append(
            ink("  ■ ", GREEN if match else AMBER)
            + f"{plain(row.get('toolhead'))}: the file wants "
            f"{plain(row.get('expected_name') or row.get('expected_hex') or 'any colour')} {plain(row.get('expected_material') or '')}"
            .rstrip() + f", {plain(row.get('loaded_name') or 'nothing')} is loaded")
    grams = found.get("filament_grams")
    out.append(
        ink(
            f"  {hours(found.get('estimated_hours'))}, {grams:.0f} g"
            if isinstance(grams, (int, float))
            else f"  {hours(found.get('estimated_hours'))}",
            DIM,
        )
    )
    return out


# ---------------------------------------------------------------------------
# One command
# ---------------------------------------------------------------------------

def _options(args):
    """(words, options) of a command line. A flag nobody knows is refused, never ignored."""
    words, options, takes = [], {}, ("printer", "height", "layer")
    args = list(args)
    while args:
        arg = args.pop(0)
        if arg.startswith("--"):
            name, eq, value = arg[2:].partition("=")
            if name in takes:
                if not eq and not args:
                    raise ValueError(f"--{name} needs a value")
                options[name] = value if eq else args.pop(0)
            elif name in ("json", "yes", "demo", "bed-clear", "help"):
                options[name] = True
            else:
                raise ValueError(f"There is no option {arg}")
        else:
            words.append(arg)
    return words, options


def _yes(question):
    if not sys.stdin.isatty():
        raise Refused(question + " Add --yes to answer without a person")
    return input(question + " [y/N] ").strip().lower() in ("y", "yes")


def command(link, words, options, say=print, ink=None):
    """Run one command. Returns the exit code."""
    ink = ink or Ink(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    verb, rest = words[0], words[1:]
    raw = options.get("json")

    def show(answer, lines):
        say(json.dumps(answer, indent=1) if raw else "\n".join(lines))

    if verb == "files":
        rows = [f for f in link.ask("/api/files")["files"] if f.get("kind") == "gcode"]
        show(rows, ["  ".join(p for p in file_row(f) if p) for f in rows]
             or ["No sliced files in Files yet"])
        return 0
    if verb == "status" and not options.get("printer"):
        rows = link.printers()
        if not rows:
            raise NoPrinter("No printer is connected. Add one in Deja Vu1, or use --demo")
        show(rows, [one_line(r, ink) for r in rows])
        return (1 if any(
            r.get("problem") or r.get("link_lost") or r.get("state") == "error"
            for r in rows) else 0)
    row = link.choose(options.get("printer"))
    if verb == "status":
        show(link.ask("/api/printer"), [one_line(row, ink)])
        return 1 if row.get("problem") or row.get("link_lost") or row.get("state") == "error" else 0
    if verb in ("check", "print", "rest", "send"):
        if not rest:
            raise ValueError(
                f"{verb} needs {'a line of G-code' if verb == 'send' else 'a file name'}")
        name = " ".join(rest)
    if verb == "check":
        found = link.ask("/api/print/confirm", file=name)
        show(found, check_lines(found, ink))
        return 1 if found.get("verdict") == "blocked" else 0
    if verb == "print":
        found = link.ask("/api/print/confirm", file=name)
        if not raw:
            say("\n".join(check_lines(found, ink)))
        if found.get("verdict") == "blocked":
            raise Refused("Not started: " + "; ".join(
                plain(t) for t in found.get("blocking") or ["Confirm Print blocked it"]))
        if not options.get("yes") and not _yes(f"Print {name} on {plain(row['name'])}?"):
            return 1
        clear = options.get("bed-clear") or _yes("Is the bed empty?")
        if not clear:
            raise Refused("Not started: the bed is not empty")
        answer = link.ask("/api/printer/control/start",
                          {"filename": name, "confirmed": True, "bed_clear": True},
                          timeout=180)
        show(answer, [f"Started {name} on {plain(row['name'])}"])
        return 0
    if verb == "rest":
        body = {"name": name}
        try:
            if options.get("layer"):
                body["layer"] = int(options["layer"])
            elif options.get("height"):
                body["height"] = float(options["height"])
            else:
                raise ValueError
        except ValueError:
            raise ValueError(
                "Say how tall the good part is with --height 42.5, or the layer with --layer 200"
            ) from None
        answer = link.ask("/api/files/finish", body, timeout=120)
        show(answer, [
            f"Saved {answer['name']}: layer {answer['layer']} up, {answer['height']:g} mm tall. The first {answer['good_height']:g} mm stay as they are."
        ])
        return 0
    if verb == "send":
        show(link.ask("/api/printer/control/gcode", {"command": name}), ["Sent"])
        return 0
    if verb in ("pause", "resume", "cancel"):
        if (verb == "cancel" and not options.get("yes")
                and not _yes(f"Cancel the print on {plain(row['name'])}?")):
            return 1
        show(link.ask(f"/api/printer/control/{verb}", {}),
             [{"pause": "Paused", "resume": "Resumed", "cancel": "Cancelled"}[verb]])
        return 0
    if verb == "wait":
        for _ in range(5):                  # a print sent a moment ago may not show yet
            if row.get("state") in ("printing", "paused", "error"):
                break
            time.sleep(3)
            row = next((r for r in link.printers() if r["id"] == link.printer), row)
        while row.get("state") in ("printing", "paused"):
            if not raw and sys.stdout.isatty():
                sys.stdout.write("\r" + fit(one_line(row, ink),
                                            shutil.get_terminal_size((100, 30)).columns - 1))
                sys.stdout.flush()
            time.sleep(5)
            row = next((r for r in link.printers() if r["id"] == link.printer), row)
        if sys.stdout.isatty() and not raw:
            say("")
        show(row, [one_line(row, ink)])
        return 1 if row.get("state") == "error" else 0
    raise ValueError(f"There is no command {verb}")


# ---------------------------------------------------------------------------
# The full screen
# ---------------------------------------------------------------------------

class Screen:
    """What is on the screen, as plain data; `lines()` draws it, so a test can read it without a terminal."""

    def __init__(self, link, ink):
        self.link, self.ink = link, ink
        self.rows, self.state, self.note, self.view = [], {}, "", "heads"
        self.files, self.pick, self.found, self.question = [], 0, None, None
        self.mesh, self.picture, self.typed, self.log = None, None, None, []
        self.running, self.wake = True, threading.Event()

    # -- reading, in its own thread so a slow camera never holds a key press --

    def read(self):
        turn = 0
        while self.running:
            try:
                if turn % 3 == 0:
                    self.rows = self.link.printers()
                    if self.rows and self.link.printer not in [r["id"] for r in self.rows]:
                        self.link.printer = self.rows[0]["id"]
                if self.rows:
                    self.state = self.link.ask("/api/printer")
                if self.view == "camera" and turn % 2 == 0:
                    self.look()
                if self.note == "Deja Vu1 does not answer on this computer":
                    self.note = ""
            except Refused as exc:
                self.note = str(exc)
            turn += 1
            self.wake.set()
            for _ in range(10):
                if self.running:
                    time.sleep(0.1)

    def look(self):
        import jpeg_reader
        try:
            kind, data = self.link.raw("/api/camera/snapshot", timeout=10)
            if "jpeg" not in kind:
                self.picture = ("A practice printer draws its pictures; they show in the browser."
                                if "svg" in kind else "The camera gave no picture.")
                return
            self.picture = jpeg_reader.decode(data, 4)
        except (Refused, ValueError) as exc:
            self.picture = str(exc)

    # -- drawing --

    def current(self):
        return next((r for r in self.rows if r["id"] == self.link.printer), {})

    def head_lines(self, cols):
        ink, out = self.ink, []
        for name, head in sorted((self.state.get("toolheads") or {}).items()):
            colour = hex_rgb(head.get("filament_color_hex"))
            swatch = ink.rgb("██", colour) if colour and ink.on else "■ "
            now, target = head.get("temperature"), head.get("target_temperature")
            active = name == self.state.get("active_toolhead")
            heat = f"{now:4.0f}°" if isinstance(now, (int, float)) else "   -"
            goal = f" of {target:3.0f}°" if target else "        "
            gauge = bar((now or 0) / 300, 12, ink, RED if (now or 0) > 50 else DIM)
            words = "on the carriage" if active else plain(head.get("status"), 20)
            label = ink(name, BOLD, BLUE) if active else ink(name, BOLD)
            out.append(
                f" {label}  {swatch}  {plain(head.get('filament_color_name') or ('empty' if head.get('filament_loaded') is False else ''), 18):<18} "
                f"{heat}{goal}  {gauge}  {words}")
        bed, chamber = self.state.get("bed_temperature"), self.state.get("chamber_temperature")
        rest = []
        if bed is not None:
            rest.append(f"Bed {bed:.0f}°" + (
                f" of {self.state['bed_target']:.0f}°" if self.state.get("bed_target") else ""))
        if chamber is not None:
            rest.append(f"Chamber {chamber:.0f}°")
        return out + ["", " " + ink("   ".join(rest), DIM)]

    def camera_lines(self, cols, height):
        if self.picture is None:
            return [" Asking the camera…"]
        if isinstance(self.picture, str):
            return [" " + plain(self.picture)]
        if not self.ink.on:
            return [" The camera needs a terminal with colours."]
        pic, tall = self.picture, height * 2
        wide = min(cols - 2, int(tall * pic.width / pic.height))
        tall = min(tall, int(wide * pic.height / pic.width)) // 2 * 2
        out = []
        # one character shows two dots: the upper half in one colour, the lower in the other
        for y in range(0, tall, 2):
            cells, last = [" "], None
            for x in range(wide):
                px = x * pic.width // wide
                pair = (pic.pixel(px, y * pic.height // tall),
                        pic.pixel(px, (y + 1) * pic.height // tall))
                if pair != last:
                    cells.append("\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm" % (*pair[0], *pair[1]))
                    last = pair
                cells.append("▀")
            out.append("".join(cells) + "\x1b[0m")
        return out

    def mesh_lines(self, cols, height):
        rows = (self.mesh or {}).get("probed")
        if not rows:
            return [" No bed mesh is loaded on this printer."]
        flat = [v for row in rows for v in row]
        low, high = min(flat), max(flat)
        out = [
            f" Bed mesh: {high - low:.2f} mm between its lowest and highest point. The front of the bed is at the bottom.",
            ""
        ]
        for row in reversed(rows):
            cells = []
            for v in row:
                share = (v - low) / (high - low) if high > low else 0.5
                shade = (int(40 + 215 * share), int(110 + 60 * (1 - abs(share - 0.5) * 2)),
                         int(255 - 215 * share))
                cells.append(self.ink.rgb(f" {v:+.2f} ", (255, 255, 255), shade))
            out.append(" " + "".join(cells))
        return out

    def file_lines(self, cols, height):
        if self.found:
            return [
                " " + line for line in [self.ink(plain(self.found["filename"]), BOLD), ""]
                + check_lines(self.found, self.ink)
            ]
        if not self.files:
            return [" No sliced files in Files yet."]
        top = max(0, min(self.pick - height // 2, len(self.files) - height))
        out = []
        for n, entry in enumerate(self.files[top:top + height], top):
            name, about = file_row(entry)
            line = f" {name[:max(20, cols - 40)]:<{max(20, cols - 40)}}  {self.ink(about, DIM)}"
            out.append(self.ink("›", BOLD, BLUE) + line if n == self.pick else " " + line)
        return out

    def lines(self, cols=100, height=30):
        ink, state = self.ink, self.state
        tabs = []
        for n, row in enumerate(self.rows[:9], 1):
            chosen, label = row["id"] == self.link.printer, plain(row.get("name"), 18)
            dot = (ink("●", STATE_INK.get(row.get("state"), DIM))
                   if not row.get("problem") else ink("!", BOLD, RED))
            tabs.append(f"{dot} {ink(f'{n} {label}', *([BOLD] if chosen else [DIM]))}")
        out = [" " + ink("Deja Vu1", BOLD) + "   " + "   ".join(tabs), ""]
        if not self.rows:
            out += [
                " " + (plain(self.note) or "Looking for printers…"), "",
                " Add a printer in Deja Vu1, or start this with --demo."
            ]
        else:
            row, word = self.current(), plain(state.get("state") or "")
            out.append(" " + ink(
                plain(state.get("current_file") or state.get("state_message") or word, cols
                      - 4), BOLD))
            if word in ("printing", "paused"):
                share, layer = state.get("progress") or 0, state.get("layer") or {}
                about = [f"{100 * share:.0f}%"]
                if layer.get("current") is not None:
                    about.append(f"layer {layer['current']}"
                                 + (f" of {layer['total']}" if layer.get("total") else ""))
                if isinstance(row.get("remaining_hours"), (int, float)):
                    about.append(
                        f"{hours(row['remaining_hours'])} left, done at {time.strftime('%H:%M', time.localtime(time.time() + row['remaining_hours'] * 3600))}"
                    )
                out += [
                    " " + bar(share, max(10, cols - 2), ink, STATE_INK.get(word, BLUE)),
                    " " + ink("   ".join(([word] if word == "paused" else []) + about), DIM)
                ]
            else:
                out += [" " + ink(plain(state.get("state_message")), STATE_INK.get(word, DIM))]
            for problem in (state.get("problems") or [])[:2]:
                out.append(" " + ink(
                    f"! {plain(problem.get('title') or problem.get('details'))} ({plain(problem.get('code'))})",
                    BOLD, RED))
            if state.get("link_lost"):
                out.append(
                    " "
                    + ink("! This printer does not answer. The figures are the last ones it sent.",
                          BOLD, RED))
            out.append("")
            room = max(3, height - len(out) - 3)
            body = {
                "heads": lambda: self.head_lines(cols),
                "camera": lambda: self.camera_lines(cols, room),
                "mesh": lambda: self.mesh_lines(cols, room),
                "files": lambda: self.file_lines(cols, room),
                "console": lambda: [" " + plain(t, cols - 2) for t in self.log[-room:]
                                    ] or [" Type a line of G-code, then Enter."]
            }
            out += body[self.view]()[:room]
        out = out[:height - 2] + [""] * max(0, height - 2 - len(out))
        out.append(" " + (ink(self.question[0] + "  y / n", BOLD, AMBER) if self.
                          question else ink(plain(self.note, cols - 2), AMBER)))
        out.append(" " + self.keys_line(cols))
        return [fit(line, cols) for line in out[:height]]

    def keys_line(self, cols):
        if self.view == "console":
            return self.ink("> ", BOLD, BLUE) + plain(self.typed or "") + "_"
        word = self.state.get("state")
        keys = [("h", "heads"), ("v", "camera"), ("f", "files"), ("m", "mesh"), ("g", "G-code")]
        if self.view == "files":
            keys = [("↑↓", "choose"), ("Enter", "print it" if self.found else "check it"),
                    ("h", "back")]
        elif word == "printing":
            keys = [("p", "pause"), ("c", "cancel")] + keys
        elif word == "paused":
            keys = [("r", "resume"), ("c", "cancel")] + keys
        if len(self.rows) > 1 and self.view != "files":
            keys.append(("1-9", "printer"))
        return "   ".join(f"{self.ink(k, BOLD)} {self.ink(w, DIM)}" for k, w in keys
                          + [("q", "quit")])

    # -- keys --

    def do(self, words, path, body, timeout=60):
        try:
            answer = self.link.ask(path, body, timeout=timeout)
            self.note = words
            return answer
        except Refused as exc:
            self.note = str(exc)
            return None

    def press(self, key):
        """One key. Returns False when it is time to leave."""
        if self.question:
            _words, act = self.question
            self.question = None
            if key in ("y", "Y"):
                act()
            else:
                self.note = "Nothing was sent"
            return True
        if self.view == "console":
            return self.typing(key)
        self.note = ""
        name, word = plain(self.current().get("name")), self.state.get("state")
        if key in ("q", "Q", "ctrl-c"):
            return False
        if key.isdigit() and key != "0" and self.view != "files":
            if int(key) <= len(self.rows):
                self.link.printer = self.rows[int(key) - 1]["id"]
                self.state, self.mesh, self.picture = {}, None, None
        elif key == "p" and word == "printing":
            self.do(f"{name} is pausing", "/api/printer/control/pause", {})
        elif key == "r" and word == "paused":
            self.do(f"{name} is printing again", "/api/printer/control/resume", {})
        elif key == "c" and word in ("printing", "paused"):
            self.question = (f"Cancel the print on {name}?",
                             lambda: self.do("Cancelled", "/api/printer/control/cancel", {}))
        elif key in ("h", "esc"):
            if self.view == "files" and self.found:
                self.found = None
            else:
                self.view = "heads"
        elif key == "v":
            self.view, self.picture = "camera", None
        elif key == "m":
            self.view, self.mesh = "mesh", self.do("", "/api/printer/mesh", None)
        elif key == "g":
            self.view, self.typed = "console", ""
        elif key == "f":
            answer = self.do("", "/api/files", None) or {}
            self.files, self.pick, self.found, self.view = (
                [f for f in answer.get("files", []) if f.get("kind") == "gcode"],
                0,
                None,
                "files",
            )
        elif self.view == "files" and self.files:
            if key == "up" and not self.found:
                self.pick = max(0, self.pick - 1)
            elif key == "down" and not self.found:
                self.pick = min(len(self.files) - 1, self.pick + 1)
            elif key == "enter" and not self.found:
                try:
                    self.found = self.link.ask("/api/print/confirm",
                                               file=self.files[self.pick]["name"],
                                               timeout=120)
                except Refused as exc:
                    self.note = str(exc)
            elif key == "enter":
                file = self.found["filename"]
                if self.found.get("verdict") == "blocked":
                    self.note = "Confirm Print blocked this file. Nothing was sent"
                else:
                    self.question = (f"Print {plain(file, 60)} on {name}? The bed must be empty.",
                                     lambda: self.start(file))
        return True

    def start(self, file):
        if self.do(f"Started {plain(file)}",
                   "/api/printer/control/start",
                   {"filename": file, "confirmed": True, "bed_clear": True},
                   timeout=180):
            self.view, self.found = "heads", None

    def typing(self, key):
        if key == "esc":
            self.view, self.typed = "heads", None
        elif key == "ctrl-c":
            return False
        elif key == "backspace":
            self.typed = self.typed[:-1]
        elif key == "enter":
            line, self.typed = self.typed.strip(), ""
            if line:
                self.log.append("> " + line)
                self.do("", "/api/printer/control/gcode", {"command": line})
                self.log.append(self.note or "ok")
                self.note = ""
        elif len(key) == 1 and key.isprintable():
            self.typed += key
        return True


class Keys:
    """Single key presses, on Windows and everywhere else."""

    NAMES = {
        "\x1b[A": "up", "\x1b[B": "down", "\x1bOA": "up", "\x1bOB": "down", "\r": "enter",
        "\n": "enter", "\x7f": "backspace", "\x08": "backspace", "\x03": "ctrl-c", "\x1b": "esc"
    }

    def __enter__(self):
        if os.name == "nt":
            os.system("")  # nosec B605 B607: an empty command, the documented way to switch a Windows console's colours on
        else:
            import termios
            import tty
            self.fd = sys.stdin.fileno()
            self.saved = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self

    def __exit__(self, *_):
        if os.name != "nt":
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)

    def get(self, wait=0.1):
        if os.name == "nt":
            import msvcrt
            if not msvcrt.kbhit():
                time.sleep(wait)
                return None
            char = msvcrt.getwch()
            if char in ("\x00", "\xe0"):
                return {"H": "up", "P": "down"}.get(msvcrt.getwch())
            return self.NAMES.get(char, char)
        import select
        if not select.select([self.fd], [], [], wait)[0]:
            return None
        text = os.read(self.fd, 32).decode("utf-8", "replace")
        return self.NAMES.get(text) or (None if text.startswith("\x1b") else text[0])


def full_screen(link, ink):
    screen = Screen(link, ink)
    reader = threading.Thread(target=screen.read, daemon=True)
    reader.start()
    out, last, size = sys.stdout, None, None
    # a screen of its own: what was there before comes back at the end
    out.write("\x1b[?1049h\x1b[?25l")
    try:
        with Keys() as keys:
            while True:
                now = shutil.get_terminal_size((100, 30))
                drawn = screen.lines(max(40, now.columns), max(12, now.lines))
                if drawn != last or now != size:
                    out.write("\x1b[H" + "\r\n".join(drawn))
                    out.flush()
                    last, size = drawn, now
                key = keys.get()
                if key and not screen.press(key):
                    return 0
    except KeyboardInterrupt:
        return 0
    finally:
        screen.running = False
        out.write("\x1b[?25h\x1b[?1049l")
        out.flush()


def main(args, ensure=None):
    """`ensure` starts Deja Vu1 when none is running (start.py gives it)."""
    try:
        words, options = _options(args)
        if options.get("help") or words[:1] == ["help"]:
            print(HELP)
            return 0
        link = Link(demo=bool(options.get("demo")))
        try:
            link.raw("/api/health", timeout=4)
        except Refused:
            if not ensure or ensure():
                raise
        ink = Ink(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
        if words:
            return command(link, words, options)
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise ValueError(
                "The full screen needs a terminal. For a script, use a command such as status --json"
            )
        if options.get("printer"):
            link.choose(options["printer"])
        return full_screen(link, ink)
    except NoPrinter as exc:
        print(exc, file=sys.stderr)
        return 3
    except Refused as exc:
        print(exc, file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"{exc}\n\n{HELP}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

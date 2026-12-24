# /// script
# requires-python = ">=3.8"
# dependencies = []
#
# [tool.orcaslicer.plugin]
# name = "Deja Vu1"
# description = "Your Snapmaker U1 from Deja Vu1 beside the plate: live state, heads and spools, and Confirm Print's verdict on each export."
# author = "Deja Vu1 contributors"
# version = "1.0.0"
# ///
#
# Deja Vu1 for OrcaSlicer. Copyright (C) 2026 Deja Vu1 contributors.
# This program is free software: you can redistribute it and/or modify it under the terms of the GNU Affero
# General Public License version 3 as published by the Free Software Foundation (LICENSE in the folder above).
# It is distributed WITHOUT ANY WARRANTY; see the licence for details.
"""
Two capabilities, written against OrcaSlicer's plugin pages (developer reference, read 14 December 2026):

- "Deja Vu1 panel" (a script): opens a panel docked beside the 3D view with every printer Deja Vu1 knows, its state,
  progress and what each head holds. It asks Deja Vu1 again every few seconds while the panel is open.
- "Check with Deja Vu1" (a slicing-pipeline step at G-code post-processing): after each export the file is copied
  into Deja Vu1's Files and Confirm Print's verdict comes back in words. The exported file itself is never changed.

It talks only to the Deja Vu1 address in its settings (this computer by default) and goes through Deja Vu1's own
checks: a file still needs Confirm Print in Deja Vu1 before it prints. Standard-library Python only.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

try:  # OrcaSlicer's embedded module; absent when the helpers below are tested outside OrcaSlicer.
    import orca
except ImportError:  # pragma: no cover - only inside the test runner
    orca = None

DEFAULT_ADDRESS = "http://localhost:8000"
TIMEOUT = 4
UPLOAD_TIMEOUT = 60
MAX_LISTED = 8
DEFAULT_CONFIG = {"address": DEFAULT_ADDRESS, "after_export": "check", "refresh_seconds": 5}
AFTER_EXPORT = ("check", "off")


def clean_address(text):
    """http(s)://host[:port] from what a person typed, or None. No path, no login inside the address."""
    text = (text or "").strip().rstrip("/")
    if not text:
        return None
    if "://" not in text:
        text = "http://" + text
    parts = urllib.parse.urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        return None
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        return None
    if not re.match(r"^[A-Za-z0-9.\-\[\]:]+$", parts.netloc):
        return None
    return f"{parts.scheme}://{parts.netloc}"


def settings(raw):
    """The plugin's settings from OrcaSlicer's stored JSON, with every value checked."""
    try:
        data = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
    except ValueError:
        data = {}
    data = data if isinstance(data, dict) else {}
    out = dict(DEFAULT_CONFIG)
    address = clean_address(data.get("address")) if isinstance(data.get("address"), str) else None
    if address:
        out["address"] = address
    if data.get("after_export") in AFTER_EXPORT:
        out["after_export"] = data["after_export"]
    seconds = data.get("refresh_seconds")
    if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and 2 <= seconds <= 120:
        out["refresh_seconds"] = int(seconds)
    return out


class Unreachable(Exception):
    """Deja Vu1 did not answer, or answered with a refusal; the text says which, in words."""


def _open(request, timeout):
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            body = reply.read(4 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        try:
            said = json.loads(exc.read(64 * 1024).decode("utf-8", "replace")).get("error")
        except (ValueError, AttributeError):
            said = None
        if exc.code == 403:
            raise Unreachable(
                said or
                "Deja Vu1 refused the request. If it lets only paired devices in, run it on this "
                "computer or pair this computer in Settings, Security.")
        raise Unreachable(said or f"Deja Vu1 answered {exc.code}.")
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise Unreachable(
            f"Deja Vu1 is not answering at {request.full_url.split('/api/')[0]} ({reason}). Start "
            "Deja Vu1, or set its address in this plugin's Config tab.")
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        raise Unreachable("Deja Vu1 sent something that is not JSON. Is the address right?")


def get_json(address, path):
    return _open(urllib.request.Request(address + path, headers={"Accept": "application/json"}),
                 TIMEOUT)


def upload(address, path, name):
    """Copy an exported G-code file into Deja Vu1's Files. Returns the name Deja Vu1 saved it under."""
    with open(path, "rb") as f:
        data = f.read()
    url = f"{address}/api/files/upload?name={urllib.parse.quote(name)}"
    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/octet-stream", "Accept": "application/json"})
    answer = _open(request, UPLOAD_TIMEOUT)
    saved = answer.get("name") if isinstance(answer, dict) else None
    if not isinstance(saved, str) or not saved:
        raise Unreachable((answer or {}).get("error")
                          or "Deja Vu1 did not say where it kept the file.")
    return saved


def file_name(output_name, path):
    """The name the file gets in Deja Vu1: OrcaSlicer's output name, else the working file's, ending in .gcode."""
    name = (output_name or path or "export.gcode").replace("\\", "/").rsplit("/", 1)[-1]
    if not name.lower().endswith(".gcode"):
        name = name.rsplit(".", 1)[0] + ".gcode"
    return name


def verdict_words(gate, saved):
    """Confirm Print's answer in a few lines: the verdict, what blocks, what to look at."""
    if not isinstance(gate, dict) or gate.get("connected") is False:
        return (
            "warning",
            f"Deja Vu1 kept {saved} in Files, but no printer is connected, so Confirm Print could "
            "not check it yet."
        )
    verdict = gate.get("verdict")
    blocking = [str(b) for b in gate.get("blocking") or []][:4]
    warnings = [str(w) for w in gate.get("warnings") or []][:4]
    lines = []
    if verdict == "blocked":
        level, lines = "error", [f"Confirm Print would refuse {saved}:"
                                 ] + ["- " + b for b in blocking]
    elif verdict == "confirm":
        level, lines = "warning", [f"{saved} is ready once you have read:"
                                   ] + ["- " + w for w in warnings]
    elif verdict == "clear":
        level, lines = "info", [f"{saved} passed Confirm Print's checks."]
    else:
        level, lines = "warning", [f"Deja Vu1 kept {saved}, but did not give a verdict."]
    hours, grams = gate.get("estimated_hours"), gate.get("filament_grams")
    if isinstance(hours, (int, float)) and isinstance(grams, (int, float)) and hours > 0:
        lines.append(f"About {hours:.1f} h and {grams:.0f} g.")
    lines.append("It waits in Deja Vu1's Files: start it there, through Confirm Print.")
    return level, "\n".join(lines)


def panel_data(fleet):
    """What the panel shows, from GET /api/fleet: names, states and each head's spool. Plain values only."""
    if not isinstance(fleet, dict) or fleet.get("connected") is False:
        return {"printers": [], "note": "No printer is connected to Deja Vu1."}
    rows = []
    for p in (fleet.get("printers") or [])[:MAX_LISTED]:
        if not isinstance(p, dict):
            continue
        heads = []
        docks = p.get("docks") if isinstance(p.get("docks"), dict) else {}
        for th in sorted(docks, key=lambda t: int(t[1:]) if t[1:].isdigit() else 99):
            d = docks[th] if isinstance(docks[th], dict) else {}
            colour = (d.get("color") if isinstance(d.get("color"), str)
                      and re.match(r"^#[0-9A-Fa-f]{6}$", d.get("color")) else None)
            heads.append({"head": th, "colour": colour, "material": str(d.get("material") or ""),
                          "loaded": d.get("loaded") if isinstance(d.get("loaded"), bool) else None,
                          "active": d.get("status") == "active"})
        progress = p.get("progress")
        rows.append({
            "name": str(p.get("name") or p.get("id") or "Printer"),
            "state": str(p.get("state") or ""), "message": str(p.get("state_message") or ""),
            "progress": round(float(progress), 1) if isinstance(progress, (int, float)) else None,
            "file": str(p.get("current_file") or ""), "hours_left": p.get("remaining_hours")
            if isinstance(p.get("remaining_hours"),
                          (int, float)) else None, "demo": bool(p.get("demo")), "heads": heads
        })
    return {"printers": rows, "note": "" if rows else "No printer is connected to Deja Vu1."}


PANEL = """<!doctype html><html><head><meta charset="utf-8"><style>
body{font:13px system-ui,sans-serif;margin:0;padding:10px;color:#1d1d1f;background:#f5f5f7}
@media (prefers-color-scheme:dark){body{color:#f5f5f7;background:#1c1c1e}.p{background:#2c2c2e}}
.p{background:#fff;border-radius:10px;padding:10px;margin:0 0 8px}.n{font-weight:600}.s{opacity:.75;margin:2px 0 6px}
.h{display:flex;align-items:center;gap:6px;margin:2px 0}.c{width:14px;height:14px;border-radius:4px;border:1px solid #8886}
.a{font-weight:600}button{font:inherit;padding:4px 10px;border-radius:8px;border:1px solid #8888;background:none;color:inherit;cursor:pointer}
#note{opacity:.75;margin:6px 0}</style></head><body>
<div id="list"></div><div id="note">Asking Deja Vu1...</div><button id="again" type="button">Ask again</button>
<script>
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
function draw(data) {
  const list = document.getElementById('list');
  list.textContent = '';
  (data.printers || []).forEach(p => {
    const card = el('div', 'p');
    card.appendChild(el('div', 'n', p.name + (p.demo ? ' (demo)' : '')));
    let line = p.message || p.state;
    if (p.progress !== null && p.state === 'printing') line += ' · ' + p.progress + '%';
    if (p.hours_left) line += ' · ' + p.hours_left.toFixed(1) + ' h left';
    card.appendChild(el('div', 's', line));
    p.heads.forEach(h => {
      const row = el('div', 'h' + (h.active ? ' a' : ''));
      const sw = el('span', 'c');
      if (h.colour) sw.style.background = h.colour;
      row.appendChild(sw);
      row.appendChild(el('span', '', h.head + ' ' + (h.loaded === false ? 'empty' : (h.material || 'unknown')) + (h.active ? ' (on the toolhead)' : '')));
      card.appendChild(row);
    });
    list.appendChild(card);
  });
  document.getElementById('note').textContent = data.note || '';
}
orca.onMessage(m => { if (m && m.type === 'data') draw(m.data); else if (m && m.type === 'error') document.getElementById('note').textContent = m.text; });
document.getElementById('again').addEventListener('click', () => orca.postMessage({type: 'refresh'}));
setInterval(() => orca.postMessage({type: 'refresh'}), REFRESH_MS);
orca.postMessage({type: 'refresh'});
</script></body></html>"""


def panel_page(refresh_seconds):
    return PANEL.replace("REFRESH_MS", str(int(refresh_seconds) * 1000))


def ask_for_panel(address):
    """The message the panel's page gets: {'type': 'data', ...} or {'type': 'error', 'text': ...}."""
    try:
        return {"type": "data", "data": panel_data(get_json(address, "/api/fleet"))}
    except Unreachable as exc:
        return {"type": "error", "text": str(exc)}


def check_export(address, gcode_path, output_name):
    """Copy the export into Deja Vu1 and ask Confirm Print. Returns (level, words); never raises."""
    try:
        saved = upload(address, gcode_path, file_name(output_name, gcode_path))
        gate = get_json(address, "/api/print/confirm?file=" + urllib.parse.quote(saved))
    except Unreachable as exc:
        return "warning", str(exc)
    except OSError as exc:
        return "warning", f"Could not read the exported file ({exc})."
    return verdict_words(gate, saved)


if orca is not None:
    class DejaVuPanel(orca.script.ScriptPluginCapabilityBase):
        def get_name(self):
            return "Deja Vu1 panel"

        def get_default_config(self):
            return json.dumps(DEFAULT_CONFIG)

        def execute(self):
            conf = settings(self.get_config())
            self._address = conf["address"]
            if getattr(self, "_panel", None) is not None and self._panel.is_open():
                self._panel.show()
                return orca.ExecutionResult.success("The Deja Vu1 panel is open.")
            self._panel = orca.host.ui.create_dock_panel(
                html=panel_page(conf["refresh_seconds"]),
                title="Deja Vu1",
                width=300,
                height=460,
                on_message=self.on_message,
                on_close=self.on_close,
                dock="right",
            )
            return orca.ExecutionResult.success("The Deja Vu1 panel is open.")

        def on_message(self, message):
            if (isinstance(message, dict) and message.get("type") == "refresh"
                    and getattr(self, "_panel", None) is not None):
                self._panel.post(ask_for_panel(self._address))

        def on_close(self):
            self._panel = None

    class CheckWithDejaVu(orca.slicing.SlicingPipelineCapabilityBase):
        def get_name(self):
            return "Check with Deja Vu1"

        def get_default_config(self):
            return json.dumps(DEFAULT_CONFIG)

        def execute(self, ctx):
            if ctx.step != orca.slicing.Step.psGCodePostProcess or not ctx.gcode_path:
                return orca.ExecutionResult.success()
            conf = settings(self.get_config())
            if conf["after_export"] == "off":
                return orca.ExecutionResult.skipped(
                    "Checking with Deja Vu1 is off in this plugin's Config tab.")
            level, words = check_export(conf["address"], ctx.gcode_path, ctx.output_name)
            orca.host.ui.message(words, title="Deja Vu1", buttons="ok", icon=level)
            # The export always finishes: a refusal is advice, and Confirm Print in Deja Vu1 still decides.
            return orca.ExecutionResult.success(words.splitlines()[0])

    @orca.plugin
    class DejaVu1Plugin(orca.base):
        def register_capabilities(self):
            orca.request_permissions(network_http=[DEFAULT_ADDRESS, "http://127.0.0.1:8000"])
            orca.register_capability(DejaVuPanel)
            orca.register_capability(CheckWithDejaVu)

"""
colour_runs.py
==============

Which colours a G-code file prints, layer by layer: the bands a file is made of when its colours change with height, and the pauses it
asks for. Read from the file itself. Nothing here talks to a printer or edits a file.

A band is a run of layers that use the same tools. Only extrusion counts, so a tool that only purges on the prime tower is not "printing" a
layer (print_preview leaves the tower out of the tally). A file in which every layer uses one tool and the tool changes from band to band
is a file whose colours go by height. A file in which some layers use several tools mixes colours within layers.

Building such a file (typing the layers or heights where colours change) waits for the real slicing engine: this module only reads.
"""

# a tool that pushed less than this through its nozzle in a layer did not print it
MIN_FILAMENT_MM = 0.5
MAX_BANDS = 400            # the list sent to a page; the count of changes stays exact
SENTENCE_BANDS = 6         # how many bands one sentence names before saying "and N more"
PAUSE_COMMANDS = ("M600", "M601", "PAUSE")
# the comment colour_split writes above each hand-swap pause, without its ";"
SWAP_NOTE = "Deja Vu1 hand swap"
MAX_NOTE = 240


def _name(tool):
    return f"T{tool}"


def swap_fields(note):
    """{"swap": what to swap} from the comment above a hand-swap pause, or {} for any other pause. Kept as plain text."""
    if not note or not str(note).startswith(SWAP_NOTE):
        return {}
    text = str(note).split("mm:", 1)[1] if "mm:" in str(note) else ""
    text = "".join(ch for ch in text if ch.isprintable()).strip()[:MAX_NOTE]
    return {"swap": text} if text else {}


def summarise(tops, used, pauses, tool_changes=0):
    """The bands, tools and pauses of one file.

    tops: the top of each layer in millimetres, lowest first. used: {layer index (0-based, same order as tops): {tool number: mm of filament}}.
    pauses: [{"command", "after_layer", "line"}] with after_layer the layer number (1-based) last printed before it, 0 before the first.
    """
    bands = []
    seen = set()
    for i, top in enumerate(tops):
        tools = tuple(sorted(t for t, mm in (used.get(i) or {}).items() if mm >= MIN_FILAMENT_MM))
        if not tools and bands:
            # nothing printed here (or only the tower): the band before carries on
            tools = bands[-1]["_key"]
        if not tools:
            continue
        seen.update(tools)
        if bands and bands[-1]["_key"] == tools:
            bands[-1]["to"] = i + 1
            bands[-1]["z1"] = round(top, 3)
        else:
            bands.append({
                "_key": tools, "from": i + 1, "to": i + 1,
                "z0": round(tops[i - 1], 3) if i else 0.0, "z1": round(top, 3)
            })
    total = len(bands)
    out = []
    for band in bands[:MAX_BANDS]:
        out.append({"from": band["from"], "to": band["to"], "z0": band["z0"], "z1": band["z1"],
                    "tools": [_name(t) for t in band["_key"]]})
    mixed = any(len(b["_key"]) > 1 for b in bands)
    if not seen:
        kind = "none"
    elif len(seen) == 1:
        kind = "one"
    else:
        kind = "mixed" if mixed else "by_height"
    return {
        "kind": kind, "tools": [_name(t) for t in sorted(seen)], "bands": out, "band_count": total,
        "truncated": total > MAX_BANDS, "tool_changes": int(tool_changes),
        "pauses": [dict(p) for p in pauses[:100]], "layers": len(tops)
    }


def _mm(value):
    return f"{value:.1f}".rstrip("0").rstrip(".") + " mm"


def words(summary):
    """What to tell a person about the file's colours, as whole sentences. Empty when there is nothing to say."""
    if not summary:
        return []
    out = []
    bands, kind = summary.get("bands") or [], summary.get("kind")
    if kind == "by_height":
        parts = []
        for band in bands[:SENTENCE_BANDS]:
            tool = band["tools"][0]
            parts.append(f"{tool} to layer {band['to']} ({_mm(band['z1'])})")
        text = "The colours change with height: " + ", then ".join(parts)
        more = summary["band_count"] - min(len(bands), SENTENCE_BANDS)
        if more > 0:
            text += f", and {more} more change" + ("" if more == 1 else "s")
        out.append(text + ".")
    elif kind == "mixed":
        tools = ", ".join(summary["tools"])
        text = f"The file mixes colours within layers ({tools})"
        if summary.get("tool_changes"):
            text += f", with {summary['tool_changes']} head changes in all"
        out.append(text + ".")
    for pause in summary.get("pauses") or []:
        place = (f"after layer {pause['after_layer']}"
                 if pause.get("after_layer") else "before the first layer")
        if pause.get("swap"):
            out.append(
                f"The file contains {pause['command']} {place}, put there by Deja Vu1 for a hand "
                f"swap ({pause['swap']})."
            )
        else:
            out.append(f"The file contains {pause['command']} {place}.")
        if len(out) >= 8:
            break
    return out

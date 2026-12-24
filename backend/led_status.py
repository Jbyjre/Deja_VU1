"""The LED dock rings: decides what each toolhead's ring should show, and
simulates it. The hardware isn't built.

The plan is a ring of WS2812 LEDs beside each dock, readable from across the
room: soft white idle, pulsing green active, amber heating, blinking red error,
and a green arc for progress. The U1's controller has no exposed GPIO, so a
small board (Pi Pico or ESP32) would drive them over the network;
`_write_to_hardware()` is where that goes. See docs/hardware-modules.md.
"""

from mock_moonraker import get_printer_state

# The colors each state maps to, as (red, green, blue), 0-255.
STATE_COLORS = {
    "docked":  (60, 60, 60),     # soft white - parked and ready
    "active":  (0, 200, 60),     # green - this toolhead is printing
    "heating": (255, 150, 0),    # amber - coming up to temperature
    "paused":  (0, 120, 255),    # blue - print is paused
    "error":   (255, 30, 30),    # red - needs attention
    "off":     (0, 0, 0),        # dark - printer is off or idle
}

# How each state should animate.
STATE_EFFECTS = {
    "docked":  "solid",
    "active":  "pulse",          # slow brightness breathing
    "heating": "pulse",
    "paused":  "solid",
    "error":   "blink",          # fast on/off to catch the eye
    "off":     "solid",
}

# How many LEDs are in each dock's ring. 12 is a common, cheap ring size.
LEDS_PER_RING = 12


def _rgb_to_hex(rgb):
    """Turn an (r, g, b) tuple into a '#rrggbb' string for the web dashboard."""
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def decide_ring_state(toolhead_id, toolhead_data, printer_state):
    """What one dock's ring should show: colour, effect and progress arc, from
    that toolhead's state and the printer's."""
    status = toolhead_data.get("status", "docked")
    if status == "active" and printer_state.get("state") not in ("printing", "paused", "error"):
        # A real U1 reports which head sits on the carriage even when idle;
        # that head is ready and not printing.
        status = "docked"
    temperature = toolhead_data.get("temperature") or 0

    if printer_state.get("state") == "error" and status == "active":
        # Checked first: a heater fault leaves the head cooling below 180 C,
        # which would read as "heating".
        state = "error"
    # An active toolhead below temperature is still heating.
    elif status == "active" and temperature < 180:
        state = "heating"
    elif printer_state.get("state") == "paused" and status == "active":
        state = "paused"
    else:
        state = status if status in STATE_COLORS else "docked"

    # Only the toolhead doing the printing shows the progress arc.
    progress = printer_state.get("progress", 0.0) if state == "active" else 0.0
    lit_leds = round(progress * LEDS_PER_RING)

    return {
        "toolhead": toolhead_id,
        "state": state,
        "color_rgb": STATE_COLORS[state],
        "color_hex": _rgb_to_hex(STATE_COLORS[state]),
        "effect": STATE_EFFECTS[state],
        "progress": round(progress, 3),
        "leds_lit": lit_leds,
        "leds_total": LEDS_PER_RING,
        "label": {
            "docked": "Docked / ready",
            "active": "Printing",
            "heating": "Heating up",
            "paused": "Paused",
            "error": "Needs attention",
            "off": "Off",
        }[state],
    }


def get_all_ring_states():
    """What every dock ring should show now, for the dashboard's row of circles."""
    printer_state = get_printer_state()

    rings = [
        decide_ring_state(th_id, th_data, printer_state)
        for th_id, th_data in sorted(printer_state["toolheads"].items())
    ]

    return {
        "simulated": True,      # the dashboard uses this to show its "sim" badge
        "hardware_connected": False,
        # The ring states come from the printer's own state; only the LEDs are missing.
        "note": "No LED rings fitted - this is what they would show." if printer_state.get("real")
        else "Simulated output. No LED hardware connected.",
        "printer_state": printer_state["state"],
        "rings": rings,
    }


# Hardware (not built)

def connect_hardware(host=None, port=None):
    """Would connect to the LED controller board. Returns False, so callers
    simulate."""
    return False


def _write_to_hardware(ring_states):
    """Would send each ring's colour, effect and arc to the board."""
    raise NotImplementedError(
        "LED hardware driver not implemented yet."
    )


def push_update():
    """Send the ring states to the LEDs, or simulate them without hardware."""
    states = get_all_ring_states()

    if connect_hardware():
        _write_to_hardware(states["rings"])
        states["simulated"] = False
        states["hardware_connected"] = True

    return states


# Console simulation:  python3 backend/led_status.py

def simulate():
    """Print to the terminal what each LED ring would be showing."""
    data = get_all_ring_states()

    print("=" * 62)
    print("Deja Vu1 - LED Dock Rings (SIMULATION - no hardware connected)")
    print("=" * 62)
    print(f"Printer state: {data['printer_state']}")
    print()

    for ring in data["rings"]:
        bar = "#" * ring["leds_lit"] + "." * (ring["leds_total"] - ring["leds_lit"])
        print(f"  Dock {ring['toolhead']}  {ring['color_hex']}  "
              f"{ring['effect']:6}  {ring['label']}")
        if ring["state"] == "active":
            print(f"           ring: [{bar}]  {ring['progress'] * 100:.0f}% complete")

    print()
    print("Pending hardware: WS2812 rings + companion controller board.")
    print("=" * 62)


if __name__ == "__main__":
    simulate()

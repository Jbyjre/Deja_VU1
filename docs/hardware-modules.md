# Hardware ideas

Two parts of Deja Vu1 need something you build yourself. The colour checker is built and runs on my U1 ([photos](evidence/README.md#the-colour-checker)), and [its own guide](colour-checker.md) shows how to make one. The LED dock rings are only a design. I'm not planning to build them, but I'm leaving the design here for anyone who wants to.

## Nothing goes inside the printer

The U1 runs on a sealed Rockchip computer. It has no free GPIO pins (the kind you'd wire a sensor to), no I2C bus you can reach, and no documented way to attach anything to its board. So everything here stays outside:

- Nothing is soldered to the printer's mainboard or plugged into it, and no firmware is replaced.
- Everything mounts to the frame or enclosure and has its own power.
- The boards talk to Deja Vu1 over Wi-Fi and never to the printer. They only send readings or show lights.

You can take the whole thing off again in ten minutes, and you have a stock printer.

```
  Snapmaker U1
       │  (network)
       ▼
  Moonraker API
       │
       ▼
  Deja Vu1 backend  ──── Wi-Fi ────►  Companion board (Raspberry Pi Pico W)
       │                                       │
       ▼                                  ┌────┴─────┐
  Dashboard (browser)                     ▼          ▼
                                     WS2812     TCS34725 or AS7341
                                    LED rings   colour sensors
```

The small board (the companion) doesn't decide anything. The Python program works out what each light should show and what each reading means, so all of that can be tested on a laptop without any hardware.

## LED rings on the docks

When a head is parked, you can't see how it's doing. Ready, out of filament, faulted or in the middle of a print, it all looks the same. A ring of light around each dock would tell you from across the room.

| State | Color | Effect |
|---|---|---|
| Docked / ready | Soft white | Solid |
| Printing | Green | Slow pulse |
| Heating | Amber | Slow pulse |
| Paused | Blue | Solid |
| Error | Red | Blink |
| Off | Dark | - |

While a head prints, its ring is also a progress bar that fills around the circle.

If you already have a WLED light strip, Deja Vu1 can show the same states on that, so you may not need rings at all.

### Parts and wiring

| Part | Qty | Approx cost |
|---|---|---|
| WS2812B ring, 12 LED, 45 mm | 4 | $6–12 total |
| Raspberry Pi Pico W | 1 | $6 |
| 5 V 2 A USB power supply | 1 | $6 |
| 3-core wire, JST connectors | - | $4 |
| Printed mounting brackets | 4 | filament only |

That's roughly $22–28 in total, or $6–12 if you already have a spare board and power supply.

WS2812 LEDs form a chain. The data goes out of one ring and into the next, so four rings only need one pin on the board.

```
  Pico W  GPIO0 ──► DIN [Ring T0] DOUT ──► DIN [Ring T1] DOUT ──► T2 ──► T3
          5V    ──► VCC on all four rings
          GND   ──► GND on all four rings  (shared ground with the PSU)
```

- Power the rings from the 5 V supply and not from the Pico's own pin. Forty-eight LEDs at full white draw close to 3 A, which no small board can give.
- Connect the ground of the supply and the ground of the Pico. Without that the LEDs flicker.
- Put a 300–500 Ω resistor on the data line and a 1000 µF capacitor across the power, the usual protection for these.
- The Pico's 3.3 V data signal is usually enough. If it isn't reliable, a level shifter fixes it.

Printed brackets would clip to the frame next to each dock, with nothing glued to the printer and nothing in the head's way. In the software, `backend/led_status.py` already decides what every ring shows and has a simulation you can run. The one function that isn't written is `_write_to_hardware()`, which would send the colours to the board.

## The colour checker

If you load the wrong spool, you usually find out in the middle of a print. Confirm Print already stops a print when the colour the U1 reports doesn't match the file (`backend/print_gate.py`). But a spool without an RFID tag, with no colour typed in on the printer, has no colour the U1 could know about. The checker looks at the filament itself, so it works with any brand.

[The guide](colour-checker.md) has the parts, the case and the wiring, [the benchmark](colour-checker-benchmark.md) says how well it reads 22 real spools, and [the messages](colour-sensor-api.md) are there if you want to build your own. The rest of this page is why it's made the way it is, and what could come next.

### Why light, and not RFID

RFID tags only work with tagged spools from certain makers. A light sensor reads whatever you have on the shelf, including re-spooled filament without a name. It sees colour and not material, so it can't tell PLA from PETG in the same colour. Tagged Snapmaker spools are still useful, because the printer reports their colour and you can check the sensor against it.

### Which sensor

| Sensor | What it measures | I2C address | Notes |
|---|---|---|---|
| TCS34725 | Red, green, blue and clear, with an IR-blocking filter on the chip | 0x29, fixed | Common breakouts carry a white LED. Adafruit's original board (product 1334) is listed as discontinued, but other makers still sell the chip on breakouts. |
| AS7341 | Eight visible channels (415 to 680 nm), clear and near-infrared | 0x39, fixed | More channels should tell close shades apart better. Waveshare's board has two white LEDs of its own (Waveshare wiki). |

I built mine with the AS7341, and the firmware here reads that one. The app can also calibrate a TCS34725. The addresses come from Adafruit's CircuitPython drivers on PyPI (`adafruit_tcs34725.py`, `adafruit_as7341.py`, `adafruit_tca9548a.py`), read on 27 October 2026.

### One sensor now, four later

Mine is one sensor on a Pico W, in a printed holder on the side of the U1, powered from a USB charger next to it. The next step would be one at each of the four rear filament inlets. They stay still while the heads move, so the sensors and their wires don't travel.

Every AS7341 answers on the same address, so four of them can't share one bus. A TCA9548A multiplexer (default address 0x70) gives each its own channel:

```
  Pico W  SDA/SCL ──► TCA9548A (0x70) ──┬── ch0 ──► sensor, inlet 1
                                        ├── ch1 ──► sensor, inlet 2
                                        ├── ch2 ──► sensor, inlet 3
                                        └── ch3 ──► sensor, inlet 4
          3.3 V, GND ──► all boards        (spare channels: second sensor type for side-by-side tests)
  5 V supply ──► Pico W
```

Each sensor would sit in a short printed block in the filament's path. The block needs a normal PTFE coupler at each end so the tube clicks in and out, an open window in front of the sensor (white PTFE tube in between would change every reading), walls that keep out the light of the room, and a fixed back wall so see-through filament always has the same background. The layout at the inlets comes from community designs.

### How it compares

Deja Vu1 divides each channel by a white reference, which is what the sensor counts with something white in the filament's place. An optional dark reference takes away the sensor's own offset. The AS7341's eight bands are joined into a spectrum and turned into a colour, and that is compared with the file's colour by CIEDE2000, a formula that follows how the eye sees differences. The limits come from real spools and are in [the benchmark](colour-checker-benchmark.md). The demo printers still use a simpler distance between two RGB colours (`color_distance()` in `backend/color_check.py`).

A reading never blocks a print. If it's close you get a note, if it's different you get a warning, and if the sensor couldn't read the strand it says so.

### Ideas that aren't built

- Checking by itself when you load filament, and all four inlets at once.
- Setting the head's colour on the printer with one tap, with the command Deja Vu1 already has (`MoonrakerPrinter.set_filament()` in `backend/moonraker_client.py`, which sends `SET_PRINT_FILAMENT_CONFIG` and reads the result back).
- Measuring TD (transmission distance), which is how thick a layer has to be before it hides what's under it. You need that for layered colour pictures. A TD1s tester (AJAX 3D and BIQU) measures it, and you can type the value into Photo Studio, which otherwise starts from an estimate (`estimate_td()` in `backend/photo_studio.py`). It connects over USB, but its data format isn't public, so I don't know if Deja Vu1 could read it. Measuring TD with the checker itself would need light shone through the filament.

### What the four-inlet version would cost

| Part | Qty | Estimated cost |
|---|---|---|
| AS7341 sensor breakout (one per inlet) | 4 | about $19 each |
| TCS34725 sensor breakout (a cheaper alternative) | 4 | about $5–10 each |
| TCA9548A I2C multiplexer | 1 | about $7–14 |
| Raspberry Pi Pico W | 1 | about $5–6 |
| Wiring, PTFE couplers, 5 V power supply | - | about $10–20 |
| Printed sensor blocks | 4 | filament only |
| TD1s filament tester (only for TD) | 1 | about $80–90 |

These are estimates from search results on 27 October 2026 (Adafruit's AS7341 at $18.95, BIQU's TD1s at $79.99 to $89.99 and shown as sold out, the Pico W's $6 launch price). I couldn't open the store pages from the computer I build on, so check the prices before you buy.

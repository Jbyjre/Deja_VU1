# Colour checker benchmark, 22 December 2026

Twenty-two spools off one shelf, 244 readings, one sensor. The question was the one that matters on a four-head printer: **with these spools loaded, does the checker know which is which?**

| With four spools loaded | Release 0.23.4 | Now | Guessing |
|---|---|---|---|
| One spool named right | 91.3 % | **97.1 %** | 25 % |
| All four named right | 67.0 % | **94.3 %** | 0.4 % |
| False alarms on a right spool | 3 of 16 | **0 of 16** | |
| Wrong spools caught, with a warning or a request to look again | 222 of 224 | 220 of 224 | |

[Pick any four of the spools and see what it says](https://deja-vu1.pages.dev/benchmark.html), or [download every raw count](../frontend/benchmark/bench-2026-12-22.json).

Ending the false alarms let two more near shades through: that is the 222 that became 220, and the next thing to improve.

## What was measured

- **Sensor:** an AS7341 (eight colour bands) on a Raspberry Pi Pico W, its own light on, the strand in the printed holder.
- **Spools:** 22 from five makers and one with no name, in PLA, PETG and ABS: solid, glitter, marble, translucent and clear.
- **Readings:** ten in a row for each spool, compared with the colour its maker publishes or a colour meter reading on [FilamentColors.xyz](https://filamentcolors.xyz) (CC BY 4.0).
- **The figures above** use the 15 solid spools with a published colour that were measured in the white holder. Every possible load of four of them was tried: 1,365.

| Which spools count | Spools | Loads of four | One spool right | All four right |
|---|---|---|---|---|
| The label names the colour, and it is published | 9 | 126 | 100 % | 100 % |
| Every solid spool with a published colour | 15 | 1,365 | 97.1 % | 94.3 % |
| Everything measured in the white holder, with see-through spools and estimated colours | 20 | 4,845 | 91.4 % | 73.3 % |

## What the readings changed

**The holder is white now.** The first one was black, and it swallowed the light. The same green spool read `#001801`, close to black, a difference of 46 from its published colour. In a white holder it came within 4 to 9. The three spools measured in the black holder are kept in the file and out of the scores.

**Black corrects itself.** The black reference was taken with the holder empty, and a white holder throws light back at the sensor when no strand is in the way. It came out brighter than real black filament, so black and dark grey both read as pure black, and lavender as a near-black purple. No strand is darker than black, so when one reads below the reference, the app now uses that lower value. In the scores, a spool never corrects its own reading.

**Brightness counts half.** A strand that sits a millimetre further away reads darker, and its hue stays put. The app used to compare plain RGB numbers, where that counts as a different colour. It now uses CIEDE2000 with lightness weighted at half (the 2:1:1 form used for textiles).

All three are in the app and on the printer's own screen. Confirm Print warns past a difference of 14 and asks for a second look past 9. Settings has a strict and a relaxed choice.

## Where it still goes wrong

- **Azure and cyan.** Out of 105 pairs of spools, this is the only pair it mixes up.
- **Near shades slip past the warning.** Four wrong pairings passed as a match: azure and cyan (both ways round), beige taken for peach, and dark grey taken for black glitter.
- **It is not a colour meter.** A typical reading is 8.3 away from the published colour (CIEDE2000; under 3 is hard to see, over 12 is clearly different). With brightness left out, the nine label-named spools sit 4.7 away. Use it to catch a wrong spool, and a real meter to match paint.
- **See-through filament** takes the colour of whatever is behind it.
- **Placing matters more than the sensor.** Ten readings in a row barely move. Taking the green spool out and putting it back moved it by 8.7.

## Were the rules made to fit these spools?

The 9 and the 14 were set after looking at these readings, so it's fair to ask. Three checks, all from the same file:

- **The 97.1 % doesn't use them.** Naming a spool only asks which loaded colour is nearest. The two limits decide when Confirm Print warns you.
- **Limits that never saw the spool.** Take one spool out, set the warning limit from the other fourteen, then judge the one you took out. Do that for all
  fifteen. Fourteen times the limit comes out at 14 again. Without the azure spool it comes out at 13, and azure then sets off a false alarm. So the fair figure
  is **1 false alarm in 16**, where the table above says none, with 208 of the 224 wrong spools still warned about.
- **Half weight came from the textile standard.** It isn't the best number for this shelf:

| How much brightness counts | One spool right, four loaded |
|---|---|
| In full | 94.9 % |
| Two thirds | 98.6 % |
| **Half (what the app uses)** | **97.1 %** |
| 2 / 5 | 94.5 % |
| A third | 94.5 % |

Two thirds would have made a nicer headline. It would also have been picked for these fifteen spools, so the app keeps the published one.

## How far this goes

One sensor, one holder, one room, one afternoon. Most spools were measured once. The limits of 9 and 14 were set from these same spools, so expect a warning or two that this test didn't show. One press was left out: the clear strand was still in the holder when Lava Grey was started, and the counts match the clear spool's. Six spool colours were matched by eye because the label doesn't name one; the first row of the second table leaves them out.

## Run it yourself

The app's own code does the scoring:

```bash
python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json
python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json --held-out
```

To test your own shelf, open **Bench test** on the Filament screen ([how](colour-checker.md#bench-test-page)). Its **Save everything** file works with the same command. The sums are in [`backend/bench_score.py`](../backend/bench_score.py), and `tests/test_bench_score.py` fails if a figure on this page stops being true.

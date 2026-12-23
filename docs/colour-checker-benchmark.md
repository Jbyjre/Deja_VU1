# Colour checker benchmark, 22 December 2026

I took 22 spools off my shelf, put them under one sensor and took 244 readings. On a printer with four heads I mostly wanted to know one thing: **with these spools loaded, does the checker know which is which?**

| With four spools loaded | Release 0.23.4 | Now | Guessing |
|---|---|---|---|
| One spool named right | 91.3 % | **97.1 %** | 25 % |
| All four named right | 67.0 % | **94.3 %** | 0.4 % |
| False alarms on a right spool | 3 of 16 | **0 of 16** | |
| Wrong spools caught, with a warning or a request to look again | 222 of 224 | 220 of 224 | |

You can [pick any four of the spools and see what it says](https://deja-vu1.pages.dev/benchmark.html), or [download every raw count](../frontend/benchmark/bench-2026-12-22.json).

The last row went down a little. Getting rid of the false alarms let two more near shades through, which is why 222 became 220, and that's the next thing I want to improve.

## What was measured

- **Sensor:** an AS7341, which splits light into eight colour bands, on a Raspberry Pi Pico W. It used its own light, with the strand in the printed holder.
- **Spools:** 22 of them, from five makers and one without a name, in PLA, PETG and ABS. Some are solid, others are glitter, marble, translucent or clear.
- **Readings:** ten in a row for each spool. I compared them with the colour its maker publishes, or with a colour meter reading on [FilamentColors.xyz](https://filamentcolors.xyz) (CC BY 4.0).
- **The figures above** use the 15 solid spools with a published colour that I measured in the white holder. There are 1,365 ways to load four of those, and all of them were tried.

| Which spools count | Spools | Loads of four | One spool right | All four right |
|---|---|---|---|---|
| The label names the colour, and it is published | 9 | 126 | 100 % | 100 % |
| Every solid spool with a published colour | 15 | 1,365 | 97.1 % | 94.3 % |
| Everything measured in the white holder, with see-through spools and estimated colours | 20 | 4,845 | 91.4 % | 73.3 % |

## What the readings changed

**The holder is white now.** My first one was black, and it swallowed the light. The same green spool read `#001801`, which is close to black and 46 away from its published colour. In a white holder it came within 4 to 9. The three spools I measured in the black holder are still in the file, but they don't count in the scores.

**Black corrects itself.** I had recorded the black reference with the holder empty, and a white holder throws light back at the sensor when there's no strand in the way. So the reference came out brighter than real black filament. Black and dark grey both read as pure black, and lavender as a very dark purple. No strand should be darker than black, so if one reads below the reference, the app now uses that lower value. In the scores, a spool never corrects its own reading.

**Brightness counts half.** When a strand sits a millimetre further away it reads darker, but its hue hardly changes. The app used to compare plain RGB numbers, where that counts as another colour. Now it uses CIEDE2000 with lightness at half weight (the 2:1:1 form used for textiles).

All three are in the app and on the printer's own screen. Confirm Print warns you past a difference of 14 and asks for a second look past 9, and Settings has a stricter and a more relaxed choice.

## Where it still goes wrong

- It mixes up azure and cyan. Out of 105 pairs of spools, that's the only one.
- Some near shades slip past the warning. Four wrong pairings passed as a match: azure and cyan (both ways round), beige taken for peach, and dark grey taken for black glitter.
- It isn't a colour meter. A typical reading is 8.3 away from the published colour (CIEDE2000, where under 3 is hard to see and over 12 is clearly different). If you leave brightness out, the nine spools with a colour name on the label are 4.7 away. That's good enough to catch a wrong spool, but you'd want a real meter to match paint.
- See-through filament takes the colour of whatever is behind it.
- How you place the strand matters more than the sensor. Ten readings in a row barely move, but taking the green spool out and putting it back moved it by 8.7.

## Were the rules made to fit these spools?

I set the 9 and the 14 after looking at these readings, so it's fair to ask. I checked three things, all from the same file.

- **The 97.1 % doesn't use them.** To name a spool, the app only asks which loaded colour is nearest. The two limits decide when Confirm Print
  warns you.
- **I tried limits that never saw the spool.** Take one spool out, set the warning limit from the other fourteen, then judge the one you took
  out, and do that for all fifteen. The limit comes out at 14 again fourteen times. Without the azure spool it comes out at 13, and then azure
  sets off a false alarm. So the fair figure is **1 false alarm in 16**, where the table above says none, and 208 of the 224 wrong spools still
  get a warning.
- **Half weight came from the textile standard**, and it isn't the best number for this shelf:

| How much brightness counts | One spool right, four loaded |
|---|---|
| In full | 94.9 % |
| Two thirds | 98.6 % |
| **Half (what the app uses)** | **97.1 %** |
| 2 / 5 | 94.5 % |
| A third | 94.5 % |

Two thirds would look better here, but I'd have picked it because it suits these fifteen spools. So the app keeps the published one.

## How far this goes

This was one sensor in one holder, in one room, on one afternoon, and most spools were only measured once. I set the limits of 9 and 14 from these same spools, so another shelf may bring a warning or two that mine didn't.

I left one press out, because the clear strand was still in the holder when I started on Lava Grey, and the counts match the clear spool's. Six spools have no colour name on the label, so I matched those by eye. The first row of the second table leaves them out.

## Run it yourself

The app's own code does the scoring:

```bash
python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json
python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json --held-out
```

To test your own shelf, open **Bench test** on the Filament screen ([how](colour-checker.md#bench-test-page)). Its **Save everything** file works with the same command. The sums are in [`backend/bench_score.py`](../backend/bench_score.py), and `tests/test_bench_score.py` fails if a figure on this page stops being true.

# How Deja Vu1 decides

Six places in the app make a call about your print. This page says what each one looks at, where its numbers come from and when it can't tell.
The file and function names point at the code, in case you want to check.

## Before a print: Confirm Print

Every print starts in the same window. When you press Start, the server works the answer out again, so a page that's out of date can't slip a
print past it (`backend/print_gate.py`).

| It looks at | And then |
|---|---|
| Is the printer idle, with no head reporting a fault? | If not, it won't start |
| Every move in the file: is it inside the machine, above the bed, on a head that exists and not too hot? | A bad one stops the start. A command that rewrites the printer's settings needs your tick |
| The filament the printer says is on each head, against the file | A different colour or material stops the start |
| The nozzle on each head, against the file | A different size stops the start |
| Is there enough filament left on the spool? | A warning, and you decide |
| Care that's overdue | A warning |
| What the colour checker saw | Advice, which never stops you |

**Where the numbers come from.** The U1 can move 270 mm each way. Snapmaker Orca's own U1 profile sets the printable area from 0.5 to 270.5 mm,
so I let a printed line pass the edge by 1.5 mm and a travel move by 5 mm. The heat limits are 300 °C for a nozzle and 120 °C for the bed. They're
all at the top of `backend/gcode_tools.py`, where `analyze` reads the file, and `summary` in `print_gate.py` puts that beside what the printer
says right now.

**When it can't tell.** If a spool has no tag and nobody typed its colour on the printer, there's no colour to compare, so it asks you to look.
It also only reads commands and coordinates, which means it can't see that a model is too thin or that a spool is tangled.

## The colour checker

The sensor turns a strand of filament into a colour, and the app compares that with the colour the file wants. It uses CIEDE2000, the
formula printers and paint makers use for how different two colours look. Lightness only counts half, because a strand that sits a little
further from the sensor reads darker without really changing colour (`compare_reading` in `backend/color_check.py`).

| Difference | It says |
|---|---|
| 9 or less | The same colour |
| 9 to 14 | Close, look again |
| Over 14 | Probably the wrong spool |

With several spools loaded it also asks which of them the reading is nearest to. That's the question the
[benchmark](colour-checker-benchmark.md) scores, with 97 right in 100 when four are loaded.

**Where the numbers come from.** Counting lightness as half is the published setting for textiles. I set the two limits, 9 and 14, from the 22
spools of the benchmark. When a spool is judged by a limit that was set without it, one right spool in 16 gets a false alarm
([how that was tested](colour-checker-benchmark.md#were-the-rules-made-to-fit-these-spools)). Settings has a stricter pair and a more relaxed one.

**When it can't tell.** A reading that's old, weak or taken without a white reference never counts as a match. **It also mixes up azure and
cyan, and with see-through filament it sees whatever is behind it.** That's why it never blocks a print.

## Which head prints which colour

A project from another slicer comes with its own colours, and your four heads hold whatever you loaded. **Match the printer's heads** in Files
and **Match colours** in the Slicer pick a head for each colour (`match_heads` in `backend/colour_map.py`).

Picking the nearest spool one colour at a time goes wrong when a file has a red and a pink, because both can land on your red spool while a
pink one sits unused. So it scores whole combinations instead. Each colour adds how far it is from its spool, and two colours on one head add
how different they were meant to look, since the print loses that difference. The lowest total wins. With four heads and up to six colours it
tries every combination, which is 4,096 at most. With more colours it starts from the nearest spools and improves them one at a time, so it can
miss the very best answer.

**Where the numbers come from.** The distances are measured in OKLab, a published colour space built to follow the eye. 0.08 or less shows as
the same colour and over 0.18 as clearly different, and I picked those two by eye. A spool of another material costs as much as black for
white, so it only gets picked when nothing else is left.

**When it can't tell.** A head with no known colour is left out. You see the plan first, and you can change any row before anything is saved.

## After the first layer

The app reads where each head should have put plastic, looks through the printer's camera and compares the two. It does that itself, without an
AI service (`judge` in `backend/layer_check.py`).

- If at least 80% of a head's spots are covered, that head printed. Under 25% means it printed nothing.
- If the hue is more than 60 degrees off, the wrong colour is on that head. If two heads are wrong in each other's favour, they're swapped.
- If the plastic is too close to the plate's colour, or something is in the way, it says that it can't tell.

It only pauses the print if you've switched that on.

**Where the numbers come from.** I chose them and then checked them on 576 drawn first layers, with no false alarm and no silent miss.
`python3 tools/layer-check-bench.py` runs that again, and [First layer check](layer-check.md#the-numbers-it-uses) has a row for each number.

**When it can't tell.** Anything within 45 mm of the nozzle is hidden behind the print head, so it leaves that out and looks again a layer
later. Drawn pictures are also kinder than a real camera in a dim room.

## Printing only the rest

A part that failed at 60 mm is still good up to 60 mm, so the app writes a new file with only the missing layers
(`backend/finish_print.py`). It follows every line it skips. That way the head in use, each head's temperature, how much filament was pulled
back, the fans and the pressure advance are what the printer would have had by then.

The layers move down by the height you keep. If the slicer let the prime tower fall behind the part, the tower moves down by its own height,
which `_tower_down` works out from the last tower layer you already have.

**Where the numbers come from.** The heights, speeds and temperatures are the file's own. If the first new layer has less than 3 cm² of plastic
you get a warning that it may not stick, and I chose that figure.

**When it can't tell.** It refuses a file with no layer marks, a spiral vase, objects printed one after another, or anything but the tower
printed below its own layer. `tests/finish_print_reader.py` shares no code with it, and compares the old and the new file move by move.

## Your AI

The AI never talks to the printer itself. It asks Deja Vu1 for a named step, and Deja Vu1 checks that step with the same code as the buttons
on the Printer page (`backend/ai_assistant.py`). It can't argue its way past any of these:

- It can't start a print. It opens Confirm Print, and you press start.
- The nozzle goes to 300 °C and the bed to 120 °C at most, the same limits as Confirm Print, and the nozzle stays 2 mm above the bed.
- Nothing moves the head during a print.
- One request does 12 steps at most.
- Halt always works, whatever the AI is doing.

From the start it asks you before it ends a print early. You can also make it ask before every change, or only give advice.
[All five settings](ai-assistant.md#the-limits)

When it watches a print it's judging a photo, so it can miss a fault or see one that isn't there. Every look is saved with its picture so you
can check.

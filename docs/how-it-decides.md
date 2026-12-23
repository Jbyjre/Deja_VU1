# How Deja Vu1 decides

Six places in the app make a call about your print. This page says what each one looks at, where its numbers come from and
when it can't tell. The file and function names point at the code, so you can check.

## Before a print: Confirm Print

Every start goes through one window. The server works the answer out again when you press Start, so a page that is out of
date can't slip a print past it (`backend/print_gate.py`).

| It looks at | And then |
|---|---|
| Is the printer idle, with no head reporting a fault? | If not, no start |
| Every move in the file: inside the machine, above the bed, on a head that exists, not too hot | A bad one stops the start. A command that rewrites the printer's settings needs your tick |
| The filament the printer says is on each head, against the file | A different colour or material stops the start |
| The nozzle fitted on each head, against the file | A different size stops the start |
| Enough filament left on the spool | A warning you accept or not |
| Care that is overdue | A warning |
| What the colour checker saw | Advice, never a stop |

**Where the numbers come from.** The machine is 270 mm each way. Snapmaker Orca's own U1 profile sets the printable area from
0.5 to 270.5 mm, so a printed line may pass the edge by 1.5 mm and a travel move by 5 mm. The heat limits are 300 °C for a
nozzle and 120 °C for the bed. All of them stand at the top of `backend/gcode_tools.py`, whose `analyze` reads the file;
`summary` in `print_gate.py` puts that beside the printer's live state.

**When it can't tell.** A spool without a tag, with no colour typed on the printer, has no colour to compare. Then it asks you
to look. It reads commands and coordinates, so it can't see a model that is too thin or a spool that is tangled.

## The colour checker

The sensor turns a strand into a colour. The app compares it with the colour the file wants, using CIEDE2000, the formula
printers and paint makers use for "how different do these look". Lightness counts half, because a strand that sits a
little further from the sensor reads darker without changing colour (`compare_reading` in `backend/color_check.py`).

| Difference | It says |
|---|---|
| 9 or less | The same colour |
| 9 to 14 | Close, look again |
| Over 14 | Probably the wrong spool |

With several spools loaded it does one more thing: it asks which of them the reading is nearest to. That question is the
one the [benchmark](colour-checker-benchmark.md) scores: 97 right in 100 with four loaded.

**Where the numbers come from.** Half weight for lightness is the published setting for textiles. The two lines, 9 and 14, were
set from the 22 spools of the benchmark. Judged by a line that never saw it, one right spool in 16 gets a false alarm
([how that was tested](colour-checker-benchmark.md#were-the-rules-made-to-fit-these-spools)). Settings has a stricter and a more relaxed pair.

**When it can't tell.** A reading that is old, weak or taken without a white reference never counts as a match. **It gets azure and cyan mixed up, and see-through filament shows whatever is behind it.** So it never blocks a print.

## Which head prints which colour

A project from another slicer names its own colours, and your four heads hold what they hold. **Match the printer's heads** in Files and
**Match colours** in the Slicer pick a head for each (`match_heads` in `backend/colour_map.py`).

Picking the nearest spool for one colour at a time goes wrong when a file has a red and a pink: both can land on your red
spool while a pink one sits unused. So it scores whole combinations. Each colour adds how far it is from its spool. Two colours on
one head add how different they were meant to look, because the print loses that difference. The lowest total wins. With four heads
and up to six colours it tries every combination, 4,096 at most. With more it starts from the nearest spools and improves
that one colour at a time, so it may miss the very best answer.

**Where the numbers come from.** Distances are measured in OKLab, a published colour space built to follow the eye. 0.08 or less
is shown as the same colour and over 0.18 as clearly different; those two were chosen by eye. A spool of another material
costs as much as black for white, so it's picked only when nothing else is left.

**When it can't tell.** A head with no known colour is left out. You see the plan and can change any row before anything is saved.

## After the first layer

The app reads where each head should have put plastic, looks through the printer's camera and compares the two. No AI
service is involved (`judge` in `backend/layer_check.py`).

- At least 80% of a head's spots covered: that head printed. Under 25%: it printed nothing.
- A hue more than 60 degrees off: the wrong colour is on that head. Two heads wrong in each other's favour: swapped.
- When the plastic is too close to the plate's colour, or something is in the way, it says that it can't tell.

It pauses the print only if you switched that on.

**Where the numbers come from.** They were chosen and then checked on 576 drawn first layers, which give no false alarm and no
silent miss. `python3 tools/layer-check-bench.py` runs them again. Each number has its own row in
[First layer check](layer-check.md#the-numbers-it-uses).

**When it can't tell.** Anything within 45 mm of the nozzle is behind the print head, so it leaves that out and looks again a
layer later. Drawn pictures are kinder than a real camera in a dim room.

## Printing only the rest

A part that failed at 60 mm is still good up to 60 mm. The app writes a new file with only the missing layers
(`backend/finish_print.py`). It follows every line it skips, so the head in use, each head's temperature, how much filament was pulled back, the
fans and the pressure advance are what the printer would have had by then.

The layers move down by the height you keep. If the slicer let the prime tower fall behind the part, the tower moves down by
its own height, which `_tower_down` works out from the last tower layer you already have.

**Where the numbers come from.** The heights, speeds and temperatures are the file's own. Under 3 cm² of plastic in the first new layer
you get a warning that it may not stick; that figure was chosen.

**When it can't tell.** It refuses a file with no layer marks, a spiral vase, objects printed one after another, or anything
but the tower printed below its own layer. `tests/finish_print_reader.py`, which shares no code with it, reads both files and compares them move by move.

## Your AI

The AI never talks to the printer. It asks Deja Vu1 for a named step, and Deja Vu1 checks that step with the same code as
the buttons on the Printer page (`backend/ai_assistant.py`). It can't argue its way past these:

- It can't start a print. It opens Confirm Print, and your tap starts it.
- Nozzle 300 °C and bed 120 °C at most, the same limits as Confirm Print. The nozzle stays 2 mm above the bed.
- Nothing moves the head during a print.
- One request does 12 steps at most.
- Halt always works, whatever the AI is doing.

Out of the box it asks you before it ends a print early. You can make it ask before every change, or give advice only.
[All five settings](ai-assistant.md#the-limits)

When it watches a print it is judging a photo, so it can miss a fault or see one that isn't there. Every look is kept with
its picture for you to check.

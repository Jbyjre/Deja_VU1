# How Deja Vu1 decides

Four places in the app make a call about your print. This page says what each one looks at, where its line is and what it
does when you cross it. The file names point at the code, so you can check.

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

## The colour checker

The sensor turns a strand into a colour. The app compares it with the colour the file wants, using CIEDE2000, the formula
printers and paint makers use for "how different do these look". Lightness counts half, because a strand that sits a
little further from the sensor reads darker without changing colour (`backend/color_check.py`).

| Difference | It says |
|---|---|
| 9 or less | The same colour |
| 9 to 14 | Close, look again |
| Over 14 | Probably the wrong spool |

With several spools loaded it does one more thing: it asks which of them the reading is nearest to. That question is the
one the [benchmark](colour-checker-benchmark.md) scores: 97 right in 100 with four loaded. The two lines, 9 and 14, were set
from the same 22 spools, and Settings has a stricter and a more relaxed pair.

**It gets azure and cyan mixed up, and see-through filament shows whatever is behind it.** So it never blocks a print.

## After the first layer

The app reads where each head should have put plastic, looks through the printer's camera and compares the two. No AI
service is involved (`backend/layer_check.py`).

- At least 80% of a head's spots covered: that head printed. Under 25%: it printed nothing.
- A hue more than 60 degrees off: the wrong colour is on that head. Two heads wrong in each other's favour: swapped.
- When the plastic is too close to the plate's colour, or something is in the way, it says that it can't tell.

It pauses the print only if you switched that on. The numbers were set on drawn pictures and are listed, with the reason for
each, in [First layer check](layer-check.md#the-numbers-it-uses).

## Your AI

The AI never talks to the printer. It asks Deja Vu1 for a named step, and Deja Vu1 checks that step with the same code as
the buttons on the Printer page (`backend/ai_assistant.py`). It can't argue its way past these:

- It can't start a print. It opens Confirm Print, and your tap starts it.
- Nozzle 300 °C and bed 120 °C at most. The nozzle stays 2 mm above the bed.
- Nothing moves the head during a print.
- One request does 12 steps at most.
- Halt always works, whatever the AI is doing.

Out of the box it asks you before it ends a print early. You can make it ask before every change, or give advice only.
[All five settings](ai-assistant.md#the-limits)

When it watches a print it is judging a photo, so it can miss a fault or see one that isn't there. Every look is kept with
its picture for you to check.

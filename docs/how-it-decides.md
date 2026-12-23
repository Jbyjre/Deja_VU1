# How Deja Vu1 decides

Four places in the app make a call about your print. This page says what each one looks at, where it draws the line and what it does when
something crosses it. The file names point at the code, in case you want to check.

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

## The colour checker

The sensor turns a strand of filament into a colour, and the app compares that with the colour the file wants. It uses CIEDE2000, the
formula printers and paint makers use for how different two colours look. Lightness only counts half, because a strand that sits a little
further from the sensor reads darker without really changing colour (`backend/color_check.py`).

| Difference | It says |
|---|---|
| 9 or less | The same colour |
| 9 to 14 | Close, look again |
| Over 14 | Probably the wrong spool |

With several spools loaded it also asks which of them the reading is nearest to. That's the question the
[benchmark](colour-checker-benchmark.md) scores, with 97 right in 100 when four are loaded. I set the two limits, 9 and 14, from the same 22
spools, and Settings has a stricter pair and a more relaxed one.

**It mixes up azure and cyan, and with see-through filament it sees whatever is behind it.** That's why it never blocks a print.

## After the first layer

The app reads where each head should have put plastic, looks through the printer's camera and compares the two. It does that itself, without an
AI service (`backend/layer_check.py`).

- If at least 80% of a head's spots are covered, that head printed. Under 25% means it printed nothing.
- If the hue is more than 60 degrees off, the wrong colour is on that head. If two heads are wrong in each other's favour, they're swapped.
- If the plastic is too close to the plate's colour, or something is in the way, it says that it can't tell.

It only pauses the print if you've switched that on. The numbers were set on drawn pictures, and
[First layer check](layer-check.md#the-numbers-it-uses) lists them with the reason for each.

## Your AI

The AI never talks to the printer itself. It asks Deja Vu1 for a named step, and Deja Vu1 checks that step with the same code as the buttons
on the Printer page (`backend/ai_assistant.py`). It can't argue its way past any of these:

- It can't start a print. It opens Confirm Print, and you press start.
- The nozzle goes to 300 °C and the bed to 120 °C at most, and the nozzle stays 2 mm above the bed.
- Nothing moves the head during a print.
- One request does 12 steps at most.
- Halt always works, whatever the AI is doing.

From the start it asks you before it ends a print early. You can also make it ask before every change, or only give advice.
[All five settings](ai-assistant.md#the-limits)

When it watches a print it's judging a photo, so it can miss a fault or see one that isn't there. Every look is saved with its picture so you
can check.

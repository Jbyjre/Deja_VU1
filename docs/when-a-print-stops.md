# When a print stops

Two parts of Deja Vu1 are for the print that did not make it: the black box shows what happened, and **Print only the
rest** saves the half that came out well.

## The black box

While a print runs, Deja Vu1 keeps the last 45 seconds of camera pictures and readings in your computer's memory and
throws the older ones away. When the print pauses, fails, is cancelled or reports a problem, it writes those pictures to
disk with the 20 seconds after them.

Open the Printer page and press **Black box**. Each recording plays back as pictures, with the head in use and its
temperature underneath. Beside it is what the readings show, for example:

- T1 was 17 °C below its target.
- The printer had changed from T0 to T1 3 s before.
- The printer counted 1 repeated head change on T1 in this time.

These are readings. Deja Vu1 does not guess a cause from them.

**One head that keeps failing.** Each problem or failed print adds one line to a tally of which head was in use. Pauses and
cancels do not count, because people pause on purpose. When one head stands out, the page says so.

**Ask for help with it.** **Save as one file** writes the recording as a single web page with the pictures and readings
inside. Send it to a friend or attach it to a question. It opens in any browser and loads nothing from the internet.

- A picture is taken every 3 seconds, so it does not weigh on the printer.
- The newest 12 recordings stay. Press **Keep** on one you want to hold on to.
- Everything stays on your computer. **Record while printing**, on the same page, switches it off.
- A U1 without a working camera link still gets its readings recorded.

## Print only the rest

A part that came off the bed cannot be resumed, but the layers it has are still good.

1. Take the part off the plate and measure it from its bottom to the last clean layer.
2. Press **Print only the rest** (in a black box recording, or on a sliced file's page in Files) and type the
   height in millimetres.
3. Look at the drawing: grey is the part you have, blue is what will be printed. The time, filament and layers stand
   beside what starting again would take. Press **Make the file**.
4. Print the new file, sand both faces lightly and glue the parts together.

The new file starts like the old one: your slicer's own start routine, every head heated the way the file asks for it.
Deja Vu1 then follows the skipped layers without printing them, so the head in use, the temperatures, the filament each
head had pulled back, the fans, the pressure advance and the speed limits are what they would have been. The layers move
down to the bed, and the first one prints slowly with the part fan off.

If your slicer skipped the prime tower on layers without a head change, the tower is shorter than the part. The rest of it
then moves down by its own amount, so it starts on the bed too, and its first layer prints slowly like the part's.

It refuses, and says why, when the file prints one object after another, is a spiral vase, has no layer marks, or prints
something other than the tower below its own layer. If the first new layer is small it warns you: little plastic to hold on
to means a brim or some glue on the plate.

A layer with overhangs under it starts on the bed now, so its underside will be flatter than in one print. For a part that
must carry a load, print it again whole.

## What has been tested

The new files are checked by a separate reader that follows both files move by move and compares position, filament,
temperature and head for every layer that was kept (`tests/test_finish_print.py`). That was also run over sliced
files for the U1 from six versions of Snapmaker Orca and OrcaSlicer, and Print only the rest has run on a real U1. The
short prime tower (23 December 2026) has been checked by that reader on files the tests write, laid out the way OrcaSlicer's
source says it writes them, and has not been on a printer yet. Watch the first
layers of your first one.

The black box has run on a real U1; the tests run it against the stand-in printer.

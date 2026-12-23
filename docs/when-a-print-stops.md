# When a print stops

Two parts of Deja Vu1 are for prints that didn't make it. The black box shows you what happened, and **Print only the rest** saves the half
that came out well.

## The black box

While a print runs, Deja Vu1 keeps the last 45 seconds of camera pictures and readings in your computer's memory. When the print pauses,
fails, is cancelled or reports a problem, it saves those along with the 20 seconds after them.

Open the Printer page and press **Black box**. You can play each recording back as pictures, with the head in use and its temperature
underneath. Next to it you'll see what the readings show, for example:

- T1 was 17 °C below its target.
- The printer had changed from T0 to T1 3 s before.
- The printer counted 1 repeated head change on T1 in this time.

It only gives you the readings and doesn't guess at a cause.

Each problem or failed print also adds a line to a tally of which head was in use. Pauses and cancels don't count, because people pause on
purpose. If one head keeps coming up, the page tells you.

If you want someone else to look at it, press **Save as one file**. You get one web page with the pictures and readings inside, which opens
in any browser and loads nothing from the internet, so you can send it to a friend or attach it to a question.

It takes a picture every 3 seconds, which is little enough not to slow the printer down, and it keeps the newest 12 recordings. Press
**Keep** on one you don't want to lose. A U1 without a working camera link still gets its readings recorded. Everything stays on your
computer, and **Record while printing** on the same page switches it off.

## Print only the rest

You can't resume a part that came off the bed, but the layers it already has are still good.

1. Take the part off the plate and measure it from the bottom to its last clean layer.
2. Press **Print only the rest**, either in a black box recording or on a sliced file's page in Files, and type the height in millimetres.
3. Look at the drawing. Grey is the part you have and blue is what will be printed. You can compare the time, filament and layers with
   starting over. Then press **Make the file**.
4. Print the new file, sand both faces lightly and glue the parts together.

The new file starts the way the old one did, with your slicer's own start routine and every head heated the way the file asks for it. Deja
Vu1 then goes through the skipped layers without printing them. That way the head in use, the temperatures, the filament each head had pulled
back, the fans, the pressure advance and the speed limits end up the way they would have been. The rest of the layers move down to the bed,
and the first one prints slowly with the part fan off.

If your slicer skipped the prime tower on layers without a head change, the tower is shorter than the part. The rest of the tower then moves
down by its own amount, so it starts on the bed too, and its first layer prints slowly like the part's.

Some files can't be done this way: ones that print one object after another, spiral vases, files without layer marks, and files that print
something other than the tower below its own layer. It refuses those and says why. If the first new layer is small, it warns you to use a brim or some
glue on the plate, because there isn't much plastic holding on.

If there was an overhang under that layer, its underside will be flatter than in one print, since it now starts on the bed. And if the part
has to carry a load, print the whole thing again.

## What has been tested

A separate program follows the old and the new file move by move, and compares position, filament, temperature and head for every layer that
was kept (`tests/test_finish_print.py`). I also ran it on sliced files for the U1 from six versions of Snapmaker Orca and OrcaSlicer. Print
only the rest and the black box have both run on a real U1, and the tests run the black box with the stand-in printer.

The short prime tower is new (23 December 2026). It has been checked that way on files the tests write, laid out like OrcaSlicer's source says
it writes them, and it hasn't been on a printer yet. Watch the first layers of your first one.

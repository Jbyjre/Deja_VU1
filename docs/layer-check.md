# First layer check

![Two boats printed in each other's colour, and the check saying that heads T0 and T1 look swapped. The plate is drawn by the app, not photographed](img/marketing/layer-check.jpg)

After the first layer of a print, Deja Vu1 looks at the bed with your printer's camera and tells you, for each
head, whether the plastic is there and in the colour the file asks for. It runs on your computer. There is no AI
service, no cloud account and nothing extra to buy.

It catches:

- two spools loaded the wrong way round ("T0 and T1 look swapped")
- the wrong colour loaded in a head
- a head that printed nothing (not feeding, or the part came off)
- a first layer with a piece missing

When the camera cannot judge something, it says so: too dark, a colour too close to the plate (black on a black
plate), something in front, or a part outside the picture. It does not guess.

On a practice printer (demo data) you can try it at once: open **Printer**, press **First layer**, then **Check
now** or **Try a swapped spool**. The picture there is drawn from the file, and the card says so.

## Set it up once

The camera has to learn where the bed is in its picture. You print four flat shapes once.

1. Open **Printer** and press **First layer** in the tool list.
2. Press **Set up the camera**, then **Add the setup shapes**. "Deja Vu1 camera setup.stl" appears in Files.
3. Slice it and print it with any one head.
4. Deja Vu1 keeps a picture by itself once the first layer is down. If it did not (for example the sliced file was
   renamed), press **Take the picture now** while it prints.
5. In that picture, press the square, the circle, the triangle and the ring, in that order. Press **Save the four
   shapes**.

Set it up again if you move or replace the camera.

## Use it

With **Check by itself after the first layer** ticked (on from the start), each print is checked once, between
layers 2 and 4. **Pause the print if it looks wrong** is off unless you tick it, and in Watch-only mode nothing is
paused: the card says so. A problem shows on the card and on
the **This print** tile, pops up as a message, and is written to the Logbook (Maintenance). **Check now** works from
layer 2 to layer 10; later the bed has moved too far down for the setup to fit.

The camera pictures stay on this computer. Only the last checked one and the setup picture are kept, they are left
out of backups, and they are shown only while the camera bridge is switched on in Settings.

## How it works

1. **The file.** It reads the first layer of the print's own G-code (OrcaSlicer, Snapmaker Orca, PrusaSlicer and
   Cura comment styles): where each head puts plastic, square millimetre by square millimetre. It leaves out the
   skirt, the prime tower, supports and sparse infill.
2. **The camera.** The four shapes you pressed give the mapping from bed millimetres to picture pixels.
3. **The pictures.** Three pictures, two seconds apart. The printer reports where its print head is, so the check
   leaves out the spots within 45 mm of it, and while the head is over the parts it waits for it to move off (a tool
   change does that). A picture taken with the head lifted well above the print, as in a pause, is not used: the bed
   would not be where the setup fits. For each spot it then keeps the middle reading of the pictures that agree, so anything else
   moving through the view is ignored. A part that stayed behind the head is not judged: the result says so, and when
   it runs by itself it looks again after the next layer, up to layer 4.
4. **The judgement.** Colours are compared with CIEDE2000, the standard formula for how different two colours look
   (checked against its published test values in `tests/test_layer_check.py`). A head is there when at least 80% of
   its spots differ from the bare plate. Under 25% means nothing printed; in between means patchy. Missing or patchy
   is only said when the file's colour would stand out from the plate in the light the other heads show. A colour is
   called wrong only for a gross difference: another hue (more than 60 degrees), a vivid colour that looks grey, or
   black and white the wrong way round. Two heads are swapped when what the camera sees in the two places differs in
   the opposite direction to what the file asks.

## The numbers it uses

| Number | What it does | Where it comes from |
|---|---|---|
| CIEDE2000 | How different two colours look | A published standard; checked against its test values |
| 9 | Colour difference before a spot counts as covered (more on a noisy plate) | Chosen, then checked on the drawn cases |
| 80% and 25% | Share of a head's spots that must be covered: there, or nothing there | Chosen |
| 16 | "Nothing there" is said only for a colour that would differ this much from the plate in any light | Chosen |
| 60 degrees | Hue difference before a colour is called wrong | Chosen |
| 36 | Brightness change between pictures that marks a spot as moved over | Chosen |
| 45 mm | Spots this close to the nozzle are behind the print head and left out | Chosen |
| 20 s | The longest it waits, over the three pictures, for the head to leave the parts | Chosen |
| 4 mm | Nozzle height above which a picture is not used (a pause lifts the head and moves the bed) | Chosen |
| 900 spots a head, 3 pictures 2 s apart | Keeps it quick on a small computer | Chosen |
| Layers 2 to 10 | When it runs by itself: after the first layer, before the print grows out of the fit | Chosen |

These numbers were set on drawn pictures. They are named at the top of `backend/layer_check.py` and
`backend/layer_watch.py`, so a change is one line, and the bench run shows what it does.

## What it cannot do

- A colour close to the plate in that light (white on a light plate, black on a dark one): it says it cannot tell.
- Thin lines, gaps in sparse infill, supports, the skirt and the prime tower are left out on purpose.
- It looks once after the first layer. A part that comes loose at layer 40 is for the print watch.
- The camera must see the print. A head resting over a small part for the whole of layers 2 to 4 leaves that part
  unjudged: the check says so instead of guessing. A door or a hand in the way leaves those spots out.

## What has been tested

The check runs on a real U1 through its camera. Its bench uses drawn pictures: `python3 tools/layer-check-bench.py` draws 576 cases (six colour
pairs, six lights, four plates, a good print and three planted faults) and reported on 22 December 2026:

| Planted | Right | Cannot tell | False alarm | Silent miss |
|---|---|---|---|---|
| nothing (good print) | 116 | 28 | 0 | 0 |
| spools swapped | 137 | 7 | 0 | 0 |
| patch missing | 126 | 18 | 0 | 0 |
| head missing | 99 | 45 | 0 | 0 |

Every "cannot tell" comes from a colour close to the plate in that light, such as white and grey on a grey plate or
black on a near-black plate.

The setup, the check by itself after the first layer, the pause and the Logbook entry are tested against a stand-in
printer that serves camera pictures (`tests/test_layer_watch.py`). The JPEG reader that opens the camera's pictures
is tested against reference pixels (`tests/test_jpeg_reader.py`).

How often it says "cannot tell" on your printer depends on its plate, chamber light and filament colours.

## Test it on your U1 (about 15 minutes, two small prints)

1. Update Deja Vu1, add your printer and check the camera shows on the Printer screen. Turn the chamber light on.
2. Do the setup above.
3. Print something small with two colours on the first layer (two 20 mm squares, one per head, sliced in Snapmaker
   Orca). Watch the print as usual.
4. After layer 2, open **First layer**. Note what it says and take a screenshot.
5. Swap the two spools (or load a third colour in one head) and print it again. It should say they look swapped, or
   that a colour is wrong.

Both screenshots, with a photo of the plate, show whether it works on your printer. If it says "cannot tell", note
the two colours and the plate: that is what the thresholds need.

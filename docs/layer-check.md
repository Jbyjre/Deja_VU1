# First layer check

![Two boats printed in each other's colour, and the check saying that heads T0 and T1 look swapped. The plate is drawn by the app, not photographed](img/marketing/layer-check.jpg)

After the first layer, Deja Vu1 looks at the bed through your printer's camera. For each head it tells you whether the plastic is there and
whether it's the colour the file asks for. It all happens on your computer, without an AI service, a cloud account or anything extra to buy.

It can catch:

- two spools that are swapped ("T0 and T1 look swapped")
- a wrong colour in one head
- a head that printed nothing, because it isn't feeding or the part came off
- a first layer with a piece missing

Sometimes the camera can't judge something. It might be too dark, the colour might be too close to the plate (black on a black plate), or
something could be in front of it or outside the picture. Then it tells you so and doesn't guess.

You can try it right away on a practice printer (with demo data on). Open **Printer**, press **First layer**, then **Check now** or **Try a
swapped spool**. The picture there is drawn from the file, and the card says so.

## Set it up once

The camera has to learn where the bed is in its picture, so you print four flat shapes once.

1. Open **Printer** and press **First layer** in the tool list.
2. Press **Set up the camera**, then **Add the setup shapes**. "Deja Vu1 camera setup.stl" appears in Files.
3. Slice it and print it with any one head.
4. Deja Vu1 takes a picture by itself once the first layer is down. If it didn't, for example because you renamed the sliced file, press
   **Take the picture now** while it prints.
5. In that picture, press the square, the circle, the triangle and the ring, in that order. Then press **Save the four shapes**.

You'll have to do it again if you move or replace the camera.

## Use it

**Check by itself after the first layer** is ticked from the start, and it checks each print once, between layers 2 and 4. If you also tick
**Pause the print if it looks wrong**, it does that too, but not in Watch-only mode, and the card says so. A problem shows on the card and on
the **This print** tile, pops up as a message and goes into the Logbook (Maintenance).

**Check now** works from layer 2 to layer 10. After that the bed has moved too far down for the setup to fit.

The pictures stay on this computer. Only the last one it checked and the setup picture are kept. They're left out of backups, and you only see
them while the camera bridge is switched on in Settings.

## How it works

1. **The file.** It reads the first layer from the print's own G-code (it knows the comments of OrcaSlicer, Snapmaker Orca, PrusaSlicer and
   Cura), and works out where each head puts plastic, one square millimetre at a time. It leaves out the skirt, the prime tower, supports and
   sparse infill.
2. **The camera.** The four shapes you pressed tell it which spot on the bed is which pixel in the picture.
3. **The pictures.** It takes three, two seconds apart. The printer says where its print head is, so the check leaves out every spot within
   45 mm of it. If the head is over the parts, it waits for it to move away, which a tool change does. It doesn't use a picture where the head
   is lifted well above the print, as in a pause, because the bed isn't where the setup expects it then. For each spot it keeps the middle
   reading of the pictures that agree, so anything else that moves through the view is ignored. If a part stayed behind the head, the result
   says it wasn't judged, and when it runs by itself it looks again after the next layer, up to layer 4.
4. **The judgement.** It compares colours with CIEDE2000, the standard formula for how different two colours look
   (`tests/test_layer_check.py` checks it against the published test values). A head's plastic is there when at least 80% of its spots differ
   from the bare plate. Under 25% means nothing printed, and in between means patchy. It only says missing or patchy when the file's colour
   would stand out from the plate in the light the other heads show. It only calls a colour wrong when it's far off: another hue (more than
   60 degrees), a vivid colour that looks grey, or black and white the wrong way round. Two heads are swapped when the difference between the
   two places goes the opposite way from what the file asks.

## The numbers it uses

| Number | What it does | Where it comes from |
|---|---|---|
| CIEDE2000 | How different two colours look | A published standard, checked against its test values |
| 9 | The colour difference before a spot counts as covered (more on a noisy plate) | I chose it, then checked it on the drawn cases |
| 80% and 25% | How many of a head's spots must be covered to say it's there, or that nothing is | Chosen |
| 16 | It only says "nothing there" for a colour that would differ this much from the plate in any light | Chosen |
| 60 degrees | How far off the hue is before a colour is called wrong | Chosen |
| 36 | A brightness change between pictures that means something moved over the spot | Chosen |
| 45 mm | Spots this close to the nozzle are behind the print head and left out | Chosen |
| 20 s | The longest it waits, over the three pictures, for the head to leave the parts | Chosen |
| 4 mm | Above this nozzle height a picture isn't used, because a pause lifts the head and moves the bed | Chosen |
| 900 spots a head, 3 pictures 2 s apart | Keeps it quick on a small computer | Chosen |
| Layers 2 to 10 | When it can run: after the first layer, and before the print grows out of the fit | Chosen |

I set these on drawn pictures. They're at the top of `backend/layer_check.py` and `backend/layer_watch.py`, so changing one is a single line,
and the bench run below shows what it does.

## What it cannot do

- If a colour is close to the plate in that light, such as white on a light plate or black on a dark one, it says it can't tell.
- It leaves out thin lines, gaps in sparse infill, supports, the skirt and the prime tower on purpose.
- It looks once, after the first layer. If a part comes loose at layer 40, that's for the AI print watch.
- The camera has to see the print. If the head stays over a small part all through layers 2 to 4, that part isn't judged, and the check says
  so. A door or a hand in the way leaves those spots out.

## What has been tested

It runs on a real U1 through its camera. The numbers below are from drawn pictures. `python3 tools/layer-check-bench.py` draws 576 cases with
six colour pairs, six lights and four plates, each as a good print and with three planted faults. On 22 December 2026 it gave this:

| Planted | Right | Cannot tell | False alarm | Silent miss |
|---|---|---|---|---|
| nothing (good print) | 116 | 28 | 0 | 0 |
| spools swapped | 137 | 7 | 0 | 0 |
| patch missing | 126 | 18 | 0 | 0 |
| head missing | 99 | 45 | 0 | 0 |

Every "cannot tell" comes from a colour that's close to the plate in that light, such as white and grey on a grey plate or black on a
near-black one. How often you'll see it depends on your plate, your chamber light and your filament.

The setup, the check by itself, the pause and the Logbook entry are tested with a stand-in printer that serves camera pictures
(`tests/test_layer_watch.py`), and the JPEG reader that opens those pictures is tested against reference pixels
(`tests/test_jpeg_reader.py`).

## Test it on your U1 (about 15 minutes, two small prints)

1. Update Deja Vu1, add your printer and check that the camera shows on the Printer screen. Turn the chamber light on.
2. Do the setup above.
3. Print something small with two colours on the first layer, such as two 20 mm squares with one per head, sliced in Snapmaker Orca. Watch the
   print as you normally would.
4. After layer 2, open **First layer**, note what it says and take a screenshot.
5. Swap the two spools, or load a third colour in one head, and print it again. It should say they look swapped, or that a colour is wrong.

Both screenshots and a photo of the plate show whether it works on your printer. If it says "cannot tell", write down the two colours and the
plate, because that's what I need to adjust the numbers.

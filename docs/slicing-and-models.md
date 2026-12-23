# Prepare, slice and inspect a plate

![The Slicer with a duck on the U1's plate being painted with a second colour](../frontend/img/slicer-paint.jpg)

A printer can't read a 3D model. It needs G-code, a long list of movements, temperatures and amounts of plastic, and a slicer is what makes
that list. Deja Vu1 has a whole one built in, from putting a model on the plate to checking the finished toolpath.

If you know Snapmaker Orca you'll find your way around, with the settings on the left, the tools across the top and Slice plate in the corner.
Snapmaker Orca's engine does the slicing underneath, and the screen itself is Deja Vu1's own.

## The Slicer

**Prepare** shows the U1's plate, a 276 × 293 mm sheet with a 270 × 270 × 270 mm printable area, using the outline and numbers from Snapmaker's U1
profile (version 2.4.1). To put a model on it, drop an STL, 3MF, OBJ or STEP file, press **Add models**, choose one from the empty plate's list, or press
**Open in Slicer** on a model in Files.

- A STEP file (`.step` or `.stp`, what CAD programs export) is turned into a model by the slicing engine on your computer, which can take up to five
  minutes. The result goes into your library as an STL with the same name. If it has several bodies they come in as one model, and **Split into parts**
  separates them again. The online demo has no Snapmaker Orca, so it can't open a STEP file.
- A 3MF with several models or plates opens with each model as its own object, on the plate it stood on. One you saved from this Slicer comes back exactly
  how you left it.

### Tools and keys

The tools are Add, Delete, Arrange, Auto-orient, Move, Rotate, Scale, Lay on face, Cut, Split into parts, Paint colours, Paint supports, Measure, Show overhangs,
Show on the printer, Undo and Redo. Press **?** for every key. They're the same as Snapmaker Orca's:

| Key | What it does |
|---|---|
| A, Q | Arrange, orient |
| M, R, S, F, C, N, L, U | Move, rotate, scale, lay on face, cut, paint colours, paint supports, measure |
| 1 to 4 | Give the selection to a head |
| Ctrl+C, X, V, K | Copy, cut, paste, clone |
| Ctrl+A, Ctrl+D | Select all, delete all (Ctrl+Z brings it back) |
| Ctrl+R, Ctrl+G, Ctrl+Shift+G | Slice, save the G-code, print |
| Ctrl+S | Save the plate as a 3MF project |
| Tab | Switch between Prepare and Preview |

**Moving things.** Drag a model to move it. The selected one has handles: arrows to move along an axis, rings to turn (5° steps, or hold Alt to turn freely) and a corner to scale. The arrow keys move it 10 mm (Shift 1 mm, Alt 0.1 mm, and with Ctrl
it moves the way the camera sees it). The object panel has the exact position, size, turn and scale, which head prints it, the plate it's on, and walls, infill and supports for that object alone. It also has Drop to plate, Lay flat, Reset, Mirror, Duplicate and Set aside.

**Looking around.** The left button turns the view around the selected model, 0.8° a pixel, and the model stays where it is on the screen. With Ctrl it turns around the middle of the screen. The right or middle button pans. The wheel zooms toward the
pointer, a tenth at a time, I and O zoom too, and Z fits everything in. Ctrl+0 is the usual view (from the front, at 45°), and Ctrl+1 to 6 are top, bottom, front, rear, left and right without perspective. Shift and the left button draw a box that selects what it
touches (Ctrl adds, Alt takes away). On a touchscreen you pinch and pan with two fingers. The camera button has Orca's four options: zoom to the pointer, swap the turn and pan buttons, reverse the wheel, and turning speed.

**Plates.** There can be up to 16, with up to 32 models each, as tabs along the bottom. Double-click a tab to name it. If nothing is selected, Arrange does every plate and moves what doesn't fit onto the next, adding plates if it has to, and one Ctrl+Z takes it all
back. Each plate is sliced by itself.

**Problems** show up on the plate as they happen, and each one has its fix next to it. It looks for models that are over the edge, too big for the U1, floating, below the plate, overlapping or probably drawn in inches or metres. It also points out surfaces that hang out more than 45° with
supports off, several heads without a prime tower, and a prime tower that will be tall and narrow.

**Show on the printer** draws the plate's objects on the bed of the 3D printer on the Printer screen, in their heads' colours and where they'll print, before you slice. The first time, the case turns see-through and you look from above, because the gantry hides the bed from
the front. **Take the Slicer's plate off** removes it, and so does starting a print. This sends nothing to the printer.

### Cut a model

Select a model and press **C**. You'll see a plane in the 3D view, with a yellow line where it goes through the model. Choose **Flat** (top and bottom), **Front** (back and front) or **Side** (right and left), set the height with the slider or by typing millimetres, and tilt it up to 89°
if you like. You can also drag the plane by its arrow or border.

For each part you choose Keep or Remove, and whether the flat cut face goes on the plate (**Cut face down**). The panel says how thick each part is and how large the cut face is. Each part you keep becomes its own object with the cut closed, even around a hollow inside. Ctrl+Z puts the
whole model back. If the plane misses the model, Cut stays off and the panel says so.

**Join with pins** (off at first) puts up to two pins on one part and matching sockets in the other, with a diameter, height and gap you set. The panel tells you when there's no room for one.

Deja Vu1 saves each part to Files as `cut-<code>.stl`, so the engine slices exactly what you see. Cut parts lose any colours painted in a 3MF, because an STL can't hold them, and each part prints with one head. Split into parts keeps the paint.

### Paint colours and supports

Press **N** to paint colours. Choose a head (T0 to T3), then drag on the model with the **Brush** (set its size with the slider, or Alt and the wheel), or click with **Fill**, which spreads until it meets an edge sharper than the angle you set (at 180° it covers the whole surface). Shift
erases, and each stroke is one undo step. The panel says how much of the model each head prints, and the prime tower comes on when you use a second head.

A large flat triangle is painted as one piece. **Finer triangles** splits every triangle into four, so the brush can paint smaller patches, and the shape stays the same. If a 3MF was painted in another slicer you'll see its colours and can keep painting.

Press **L** for supports. Paint **Supports here** (green) where you want them and **No supports here** (red) where you don't. If supports are off for that object, the panel says the green spots won't do anything and has **Turn supports on for this object**. **Only where painted** stops the engine from
adding its own.

Before it slices or saves, Deja Vu1 stores a painted model in Files as `paint-<code>.3mf`, in the format Snapmaker Orca reads, so the engine prints what you painted.

### Heads and filament

Press a head to choose its filament. You can take what the printer reports for that head, one of your own spools, a material, or one of the engine's own filaments for it (Snapmaker's, Generic and others, with their temperatures, flow and cooling). There are twenty materials: PLA, PETG, ABS, ASA, TPU,
PVA, PA, PC, PLA-CF, PETG-CF, PETG-GF, PCTG, PA-CF, PA-GF, PA6-CF, PA6-GF, PAHT-CF, PC-ABS, PEBA and BVOH. Those are the types the U1's firmware knows, plus the ones the engine's U1 filaments use.

Then you can set the colour and, folded away, eleven numbers: nozzle and bed temperature, first-layer temperatures, flow ratio, most flow, fan limits, fan on overhangs, fan off for the first layers, and slow down under so many seconds a layer. Each box shows the filament's own value, and a blank
one keeps it. The bed number is for the textured plate the U1 comes with.

**Sync** reads the four heads from the printer again, and a line under the heads says where one is different from what the printer reports. If you've chosen something else, **Set PLA-CF on the printer** (with the material you chose) tells the printer that's what the head holds, with the same command as the
Printer screen's filament card. The printer only takes it while it's idle and there's filament in that head, and otherwise the picker says so. The U1's firmware refuses carbon-fibre, glass-fibre, nylon, PC, PCTG, PEBA, PVA and TPU with a 0.2 mm nozzle, so Deja Vu1 does too.

The engine sets the nozzle temperature for each head and can't do it for each object. If you want **A temperature for this object alone**, the panel says so and offers **Print it with T<n>**, a head nothing else on the plate uses, and you set the temperature there.

### Settings

On the left you'll find the printer, the four heads with a nozzle and layer height each, and the print preset with its layer height, infill, walls, supports, prime tower and a speed slider from 50 to 120 % of the preset. **All settings** opens every print setting the app has (122), in Orca's groups (Quality, Strength,
Speed, Support, Multi-material, Others), with Simple and Advanced, a search and a plain note next to each one. The box shows the preset's own value until you change it, and changed ones are marked.

There's no separate profile to keep. Deja Vu1 builds one from the U1 presets that fit your four heads, read from the installed engine, plus whatever you changed. That's also why the engine's refusals show up right where you type.

**Save** keeps the preset, every changed setting, the speed and each head's filament and numbers under a name, and picking the name puts them all back. The arrow next to it has Rename, Delete, Export and Import. If an imported file has a setting the engine doesn't know, or a value that doesn't fit, that one is left out
and it says how many. Colours and spools aren't part of a saved set.

### Prime tower and print order

The **prime tower** shows as a see-through block as soon as you use two heads, and Arrange keeps objects away from it. It starts in the engine's usual corner (15, 220 mm), and you can move it from its card or from the settings.

**Print order** (in the Tune group) prints one object at a time, so each one finishes before the next starts. The card lists the objects in the order they'll print, the arrows move one up or down, and **Tallest last** sorts them from lowest to tallest. Snapmaker Orca refuses the plate if
objects are too close together, or if a finished one is too tall for the print head to pass over, so the card checks both and names the object that's in the way. The three numbers it uses come from the engine's printer settings. If the engine has none, or you've measured your own printer, you can type them in, and
they're only used for this slice and never saved into your presets. A warning here doesn't stop you from slicing, because the engine checks again anyway. If you reload the page, the order is forgotten.

### Colours by height and blends

This card (also under Tune) plans colour work that the engine does itself.

- **Change head at a height** switches the whole plate to another head from a height you type or take from the Preview. It only works while every object prints with one head, because that's the only case the engine does it in.
- **Pause to swap a spool** stops at a height with the U1's own filament change command, on any plate.
- **Blends** mix two heads of the same material layer by layer, in a ratio of 1:1, 2:1, 1:2, 3:1 or 1:3.

If the engine wouldn't follow your plan, the card says why and Slice plate waits until it's fixed. That happens with a head change on a plate that already uses several heads or a blend, two materials in one blend, or two changes at one height. After the slice it reads the G-code back and tells you the layer where each change landed. The plan is saved with the project.

You can also choose which head prints the walls of the prime tower. If your heads hold different materials, the card suggests the one that sticks well to all the others, going by Snapmaker's table, and offers interlocking walls if a pair only bonds partly. The engine prints one tower per plate, so you can't have one per material.

### Calibration prints

Also under Tune, these make a test tower for the head you pick: temperature, flow, pressure advance, retraction or ringing. The card shows the numbers the test will use and the one printer command it adds (Klipper's `TUNING_TOWER`, or the settings it changes while the tower prints), and tells you if your printer doesn't list a command the test needs.

**Put the tower on the plate** replaces what's on the plate, and then you slice and print like always. When it's done, type in what you see (the best band, the height of the best corners, or how many ripples you counted) and **Work it out** gives you the number. **Keep it** writes that into the head's filament numbers.

The test's own settings only count for that slice, and the plate can only hold the tower. After the pressure advance or ringing test, restart the printer's firmware before the next print, because Klipper keeps the test's speed limits until then. The online demo only describes these tests, since they need the engine and a printer.

### Slice, look and print

**Slice plate** saves the plate, builds the working profile and runs the engine on that plate. Your original files stay as they were, and objects stay where you put them (`--arrange 0`). You see which stage it's at and can cancel, but there's no percentage, because the engine doesn't give a real one. If you change the plate or a setting afterwards, the slice is marked as out of date.

**Preview** draws every move in the sliced G-code. You can colour it by line type, head, speed, flow, layer height or line width. There's a layer slider with two ends, a move slider with play, a switch for travel moves and a view from underneath. The time and filament are the slicer's own, from the file, along with the filament per head, tool changes and
retractions. The shares by line type are rough, since they're only length divided by speed. The purge line at the start is drawn with layer 1 and isn't counted as a layer.

It also checks a few things that matter with four heads, and each one takes you to the layer where it happens: a head printing where no object uses it, several heads without a prime tower, a tall and narrow tower (one press gives it a rib wall, internal ribs and a brim), and overhangs with supports off.

**Print plate** opens Confirm Print, which compares the file with the printer and tells you if something's wrong. **More** saves the G-code or adds it to the queue. Adding something to the queue never starts a print or skips Confirm Print, and a file that's blocked can still be looked at but won't print by itself.

**Save project** (the download button, or Ctrl+S) saves everything in one 3MF, laid out like Snapmaker Orca does it: every plate that has models, their names, and each model with its head and settings. Add that file to the Slicer and the plates come back.

Arrange is a quick packing that names what doesn't fit, and Auto-orient picks the way up with the least overhang. Both are Deja Vu1's own. The engine has its own versions, which I ran on 22 November 2026 ([engine support](engine-support.md)), but the Slicer doesn't use them yet.

## The slicing engine

Press **Install engine** in the Slicer's Printer block. Deja Vu1 downloads Snapmaker Orca's official release for your computer (about 137 MB on Linux, 175 MB on Windows, 274 MB on macOS), checks that it's the file Snapmaker published, and unpacks it into its own folder. Nothing is downloaded until you press it, and it only looks for a newer one when you press **Check for a newer one**.

Snapmaker Orca is open source under the AGPL-3.0 and runs as a separate program. Deja Vu1 doesn't contain its code, and the card shows its source and licence. If you already have Snapmaker Orca or OrcaSlicer installed, that copy is never read or changed. How the file is checked, and what I've run, is in [engine support](engine-support.md).

You can also use a Snapmaker Orca you installed yourself (**Use my own Snapmaker Orca**). The Linux build I've tested for different layer heights per head calls itself **Snapmaker_Orca 02.08.01.55**. Stock OrcaSlicer 2.4.2 slices too, but only with one layer height for all heads.

To set up an engine of your own:

1. Install and open it the normal way, and check that its own U1 setup works.
2. Turn on **Auto-print pipeline** and **Filament inventory** in Settings.
3. Save the nozzles, materials, colours, preferred heights and spools that are in T0 to T3. The Slicer's **Heads** block reads and writes the same records, and **Sync** reads them from the printer. This only describes what's fitted and doesn't change the printer.
4. Choose the program (**Use my own Snapmaker Orca**, or type its full path in the older Slicing settings) and let the Slicer check it. It reads the version, and the list of settings if the engine can export one. If you change the program, the check runs again. Passing the check doesn't mean every shape or system has been tested.
5. The Slicer lists the engine's U1 presets that fit your heads. Some builds keep their presets in a packed file that Deja Vu1 won't unpack. For those, choose a matching unpacked profiles folder that contains `Snapmaker/`, or use complete exported JSON files in the advanced setup. The Linux build needed WebKitGTK 4.1, JavaScriptCore and mspack, so follow the engine's own installation notes.
6. Look over the compatibility notes. If you're using a preset made for another U1 nozzle or material, you have to confirm that. The installed files aren't touched, and the working copies are part of Deja Vu1's backup.

A blank number keeps the preset's value. If a preset has a value Deja Vu1 doesn't know, it's left alone, but you can't edit it to something the engine doesn't support. Smooth-plate temperatures only count for that bed type. Edit-as-new keeps the old profile in case you want it back. If you point Deja Vu1 at preset files outside its own folder, back those up yourself.

## When the engine check or a slice fails

The message says what went wrong and what to try (press **Why?** on the slice bar). It also says where it stopped: reading the model, checking the engine, the presets or the layer heights, preparing the plate, slicing, checking the G-code or saving it.

Deja Vu1 recognises these from the text the engine or the system prints, or from how the program ended:

| Cause | What it looks like | What the message offers |
|---|---|---|
| Missing library (Linux) | `error while loading shared libraries: X: cannot open shared object file` | The library's name. For `libwebkit2gtk-4.1.so.0` and `libjavascriptcoregtk-4.1.so.0` you get the Debian or Ubuntu package and a command to copy, and for any other one a hint to search the package manager. |
| AppImage without FUSE 2 | `libfuse.so.2` in the output | Install FUSE 2, or use a build that isn't an AppImage. |
| System too old | ``version `GLIBC_2.38' not found`` | Use an engine build made for this system, or update the system. |
| Missing library (macOS) | `Library not loaded: X` | Reinstall the engine. |
| No screen | `cannot open display` | Start Deja Vu1 from a desktop session, or run the engine under `xvfb-run`. |
| Out of memory | `std::bad_alloc`, or the system killing the process | Close other programs, or try a smaller model. |
| Crash | A POSIX signal (segmentation fault, abort, killed) | Slice again, then copy the report. |
| Windows load errors | Exit codes 0xC0000135, 0xC000007B, 0xC0000005 | Reinstall the engine, and repair the Visual C++ Redistributable for 0xC0000135. |
| Not a runnable program | The system refuses to start the file | Download the build for this computer's system and processor. |
| Help printed to a console window (Windows) | `--help` exits cleanly with only start-up log lines such as `sentry_init returned: 0` | Nothing to do. Deja Vu1 asks for the settings file instead and reads the version from it. If that file isn't Orca's, the check says it didn't answer like OrcaSlicer's command line. |
| Orca's own errors | Its `result.json` return codes | What the code means and one fix (a model outside the plate, a preset that doesn't fit, and so on). |

On Windows, Snapmaker Orca prints its `--help` in a console window of its own (its source calls `attach_console_on_demand` first), so a program that reads the engine's output never sees it. The check then runs `--export-settings` into a throw-away folder. A file with a version, `layer_height` and `nozzle_diameter` counts as Orca's answer, and that's the
`version` you see. The program's name decides whether it's shown as Snapmaker_Orca or OrcaSlicer. The real 2.4.1 engine was read this way on Windows 11 on 22 November 2026.

For anything else you get "Orca exited with code N" with the engine's last line, and the report still has the rest.

**Copy report for help** (**Copy report** on a finished slice) makes one JSON report. It has the Deja Vu1 version, how it was running, your operating system, the engine's version and last check, the names of the profile and presets, the model's name, size and a short fingerprint, the stage it reached, the command, the exit code, the start and end of the engine's output, the G-code
files that came out, and the cause. Home folders show as `~`. It does name your files, so read it before you share it. Settings, **Copy a report for help**, has the slicing lines too. The last 20 slices are kept in `slice-receipts.json` in the data folder, so a report is still there after an update or a restart. If Deja Vu1 stopped during a slice, that one comes back as failed with
the cause "interrupted", and nothing from it was queued.

I tested the causes against what real failing programs print (the Linux loader, the AppImage runtime, GTK) and against stand-in engines that fail each way, on Linux. The Windows exit codes and the macOS loader text come from their documentation, and I haven't seen them from a real engine. I checked the package names against Debian's and Ubuntu's lists. `libmspack.so.0` has no
single name, because Ubuntu 24.04 calls it `libmspack0t64`.

## Different heights per head

You can print fine detail with one head and thick, fast layers with another. Choose **Different preferred heights per head** in a native profile, and it uses the height you saved for each head. The engine has to support this, and Deja Vu1 checks that first by reading the engine's own list of settings (it looks for `extruder_layer_height`). If the engine doesn't, the profile is refused, and it never
switches to one shared height without telling you. In shared mode every head uses the same height. If you change the nozzles on the printer, an old profile is marked as out of date.

Heights have to be multiples of 0.005 mm and fit the nozzle's limits, and so does the first layer. They also need a common step that isn't too fine for any of the nozzles, because purging can use that step. So 0.14 and 0.28 mm works on 0.4 and 0.6 mm nozzles. 0.2 and 0.3 mm doesn't, because it needs 0.1 mm steps and the 0.6 mm nozzle can't go under 0.12 mm. That's stricter than
the engine's experimental fine-grid mode, on purpose.

I checked these pairs in the engine's G-code: 0.14/0.28 mm on 0.4/0.6 mm nozzles, 0.2/0.4 mm on 0.4/0.8 mm, and 0.1/0.2 mm on two 0.4 mm nozzles. These are preferred heights. First layers, shared walls and features that can't be combined may be finer. Bridges span a gap with round strands whose declared height follows the nozzle width, so look at the material in the Preview and
don't only go by the layer comments. This also isn't the same as adaptive layers, which change the thickness as the model gets taller.

The U1's own start macros pass the check before a print without any limits being changed. An older preset once failed because it had inherited a generic start sequence that moved to X300 and purged at X290. That kind of start is now refused when you make the profile, and the whole file is still checked against 270 × 270 × 270 mm.

## Finding models and bringing them in

**Models, Find a model.** Type what you want and press Search, and a new tab opens with results from the sites you starred. MakerWorld, Printables and Thingiverse are starred to begin with, and Cults, MyMiniFactory, Thangs, Yeggi, GrabCAD and Snapmaker Space (Snapmaker's own model site at space.snapmaker.com) are one press away. Each site's tile searches only that site. If Printables is
your only star, you get its own search page. Otherwise it's one web search limited to your sites, because I couldn't check the other sites' search addresses. Model sites can't be shown inside another page, so they open in their own tab, signed in as you, and Deja Vu1 only sends them your search words. Your stars and last six searches stay in this browser. Snapmaker's wiki, forum, store and
your Snapmaker Account (account.snapmaker.com) are listed under Snapmaker.

**Models, Bring it in.** Download a model the way you usually do. With Watch my Downloads on, every new `.3mf`, `.stl`, `.obj` or `.zip` that arrives in your Downloads folder (or another folder you choose) is offered on any screen within about two seconds, with Open in Slicer, Keep in Files and Not this one.

- It only offers files that arrive after you switch it on, and it never moves, changes or deletes anything in the folder.
- The page does the asking while it's open and visible, so nothing watches the folder when Deja Vu1 is closed.
- Only the computer that runs Deja Vu1 can switch this on, choose the folder or take a file from it. A phone can see whether it's on, but never the folder's path or the names in it.
- A `.zip` is unpacked with the same checks as a 3MF: 20 model files at most, up to 64 MB each, and everything else is left out.
- **Or paste a link to a model file.** It takes `https://` links to public sites only (never this computer or your home network, not even after a redirect), up to 64 MB. If you paste the address of a model's web page, it tells you to use the page's download button.

Files shows where each model came from: the site and page (from the link, or from what Windows or Linux recorded with the download), and the designer, title and licence if the 3MF has them. I haven't run the Windows part of that yet (it reads the Zone.Identifier note). macOS doesn't record it in a way Deja Vu1 can read, so there you only see the 3MF's own credits.

**Colours on the heads.** If you open a project with more than one colour in Files, the colours panel lists each filament with a head. **Match the printer's heads** gives each colour to the closest loaded spool. The line under it says whether that's close, a similar shade you should check, or a different colour, and whether that head holds another material. If the colour checker has a fresh, calibrated
reading of a head, it uses that instead of what the printer reports, and says so. Where one word ends and the next begins is my own choice: another shade of the same colour counts as similar.

**Searching and sorting.** Once you have two files, the library has a search box (name, material, or the designer and site a model came from) and a sort: newest, last used, by name, or longest print. It remembers your sort on that device. A model under 10 mm across gets a May be in inches tag, and you can fix that in the Slicer with Scale × 25.4. A 3MF with several plates says how many. The time and
filament stored in a sliced 3MF show in the Projects list and not on the Library's cards.

### Projects from your slicers

Files opens on Projects, one list of everything you can open, newest first. Press Show them once and it also lists the recent projects of Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer on this computer. Stop showing my slicers' projects takes that back. Deja Vu1 only reads each slicer's own list of recent projects and the parts of the files it
needs, it never changes a slicer's folder, and the browser gets names and details but no paths.

- Each row says which slicer made it, how many plates it has, its colours and how many heads they need. If it was sliced, you also see the time and weight stored in it. If not, there's nothing there, because I don't want it to guess.
- You can search by name, slicer or material, sort by newest, last opened, name or longest print, filter by slicer, and switch between List and Grid.
- **Open** copies it into Files and puts it on the Slicer's plate. If it was made for another printer (from MakerWorld, Bambu Studio, Printables, PrusaSlicer, Elegoo, Creality or another slicer in the OrcaSlicer family), it's set up for the U1 first. Its plates and painted colours stay, more than four colours are fitted onto the four heads, and a short list says what didn't carry over. The original stays in Files next to
  the U1 copy. If the converter can't read a file, it still comes in as it is, and it says why.
- If you save a project again in its slicer, it shows as Changed in that slicer when you come back to the window, or within 8 seconds while you're looking at the list. Open new version brings it in again, and the earlier copies stay in Files with a date in the name.
- Open in my slicer starts whatever program your computer uses for .3mf files, and Show in folder opens its folder. **Open in Snapmaker Orca** starts Snapmaker Orca itself. It uses the one in the Slicer's Engine settings, or else looks in the usual place (`C:\Program Files\Snapmaker_Orca` on Windows, `/Applications/Snapmaker_Orca.app` on a Mac, `snapmaker-orca` on Linux). If you only have OrcaSlicer, the button says Open in
  OrcaSlicer. These only work in a browser on the computer that runs Deja Vu1.
- A new project shows up once its slicer has written it to its own recent list. G-code opens in the file viewer under Library, because it has no plate.

I ran all of this in the test suite and in a browser (1366 and 390 px, light and dark) against stand-in slicer folders. I haven't run it yet with a real install of each slicer, with the Windows and macOS ways of starting a program, or by opening a converted project in Snapmaker Orca itself.

## Models and project fidelity

Your original files are never changed. Edits are stored separately, and Save-as puts the originals in the project too. The usual 3MF colours and simple face paint show in the 3D view. OBJ materials and textures from outside files and very finely divided paint aren't fully read, so look over a complicated imported project in the engine's preview before you print it. An STL only holds a shape. The AR view uses the original
model.

If a project has several plates, you pick the one you want. Its parts, paint, per-part settings and original data stay with it. A project with lists that contradict each other, an unknown bed origin or a text encoding Deja Vu1 can't read is refused. If a source has fewer material slots than the four-head profile, the copy that goes to the engine is filled up to match. That used to crash the engine with one three-plate test
project, and all three of its plates slice now.

The 3D view takes up to two million triangles in total, and exact contact checks and picking go up to 250,000 per object. They can't tell you whether a model is watertight, has enough support or leaves room for the toolhead. Heavy models still move slowly on a computer without a graphics chip.

## Images, calibration and reliefs

Photo Studio turns a picture into something you can print. It makes tiles that mix four colours of dots, calibration sheets with sixteen swatches, layered-colour pictures and reliefs. A relief uses the brightness of the picture as height, so it isn't a real landscape or a CAD model. Print colour layers flat and at the thickness they were made with.

For a new layered-colour recipe, load the exact slicing profile you printed the swatches with. The recipe remembers the process and material settings, the backing, the layer order, the printer, spools, nozzles and thickness. If one of those changes, the recipe is marked or refused. Older recipes say `process_untracked`, and it's best to make those again with a profile loaded. It can't measure your room's light, humidity or how
old the filament is. These projects can't use different layer heights per head.

## What the numbers mean

A job's time and grams come from the engine, and stay empty if it didn't give any. In the file inspector you'll also see a rough time, worked out from distance and speed, which leaves out heating, acceleration, pauses and macros. If a weight is worked out from length, it assumes 1.75 mm filament and a usual density for that material, and says so. Pushing filament back after a retraction isn't counted as new filament. The preview
may leave out some points and says when it does, but the check before a print reads every instruction.

See also [what has been run](engine-support.md) and [backing up the app's data](backup-and-recovery.md).

# Prepare, slice and inspect a plate

A model describes a shape. A slicing engine turns it into G-code: the movement,
heating and extrusion instructions a printer follows. The Slicer is the screen
where that happens in Deja Vu1. It is laid out like Snapmaker Orca, with the
settings at the left, a tool strip across the top and Slice plate in the
corner, so nothing has to be learned. It runs on Snapmaker Orca, which does the
slicing, and the whole screen is Deja Vu1's own.

## The Slicer

**Prepare** shows the U1's own plate: a 276 × 293 mm sheet with a 270 × 270 ×
270 mm printable area, drawn from the outline and numbers in Snapmaker's U1
profile (version 2.4.1), in the app's light or dark room. Put a model on it by
dropping an STL, 3MF, OBJ or STEP file, pressing **Add models**, choosing a file
in the empty plate's list, or pressing **Open in Slicer** on a model in Files. A
STEP file (`.step` or `.stp`, the format CAD programs export) is turned into a
model by the slicing engine on your computer (its `--export-stls` command, up to
five minutes); the model goes into your library as an STL under the same name
and opens on the plate, and a STEP file with several bodies comes in as one
model that **Split into parts** separates again. The online demo does not
have Snapmaker Orca, so it cannot open a STEP file and says so. A 3MF
saved by the Slicer comes back with its objects where they were. A 3MF with
several models or several plates opens with each model as an object of its own,
on the plate it stood on.

- **Tool strip.** Add, Delete, Arrange, Auto-orient; Move, Rotate, Scale, Lay on
  face, Cut, Split into parts; Paint colours and Paint supports; Measure and Show
  overhangs, Show on the printer; Undo and Redo. Press **?** for every key. They are Snapmaker Orca's: A
  arranges, Q orients, M, R, S, F, C, N, L and U pick the tool, 1 to 4 give the selection a head, Ctrl+C, X, V and K copy,
  cut, paste and clone, Ctrl+A selects all, Ctrl+D deletes all (Ctrl+Z brings it
  back), Ctrl+R slices, Ctrl+G saves the G-code, Ctrl+Shift+G prints, Ctrl+S saves
  the plate as a 3MF project, Tab switches between Prepare and Preview.
- **Show on the printer.** Draws the plate's objects, in their heads' colours,
  on the bed of the 3D printer on the Printer screen, to scale and where they
  will print, before you slice. The first time, the case turns see-through and
  the view looks from above, because from the front the gantry hides the bed.
  **Take the Slicer's plate off** under the picture removes it, and a print that
  starts hides it. Nothing is sent to the printer.
- **A temperature for one object.** The slicing engine sets the nozzle
  temperature per head's filament, never per object. The object panel's **A
  temperature for this object alone** says so and offers **Print it with T<n>**,
  a head nothing else on the plate uses; then set that head's temperature under
  Heads.
- **Cut.** Select a model and press **C** (or the Cut button). A plane shows in
  the 3D view and a yellow line marks where it goes through the model. Choose
  **Flat** (a top and a bottom part), **Front** (a back and a front part) or **Side**
  (a right and a left part), set the height with the slider or by typing
  millimetres, and tilt the plane up to 89° about either of the two axes that lie
  in it. For each part choose Keep or Remove, and whether its flat cut face goes
  on the plate (**Cut face down**). It is on for the top part by default, whose
  cut face already looks down, so that part is only lowered; for the bottom part
  it turns the part over. The panel says how thick each part is and how large the
  cut face is. Cut makes each kept part an object of its own, closes the cut face
  with a flat surface (also round a hollow inside the model) and selects the
  parts; Ctrl+Z puts the whole model back. A plane that misses the model says so
  and Cut stays off. Deja Vu1 saves each part to Files as `cut-<code>.stl` a moment
  after the cut, and again before it slices or saves the plate, so the engine
  slices the parts you see. Cut parts lose the colours painted in a 3MF (an STL
  holds none); each part prints with one head. Split into parts works the same
  way. **Join with pins** (off at first) puts up to two pins on one part's cut face
  and matching sockets in the other, with a diameter, height and gap you set; the
  panel says when the face has no room for one. Drag the plane's arrow or its
  border in the 3D view to move the cut.
- **Paint colours.** Select a model and press **N**. Choose a head (T0 to T3), then
  drag on the model with the **Brush** (its size is a slider, or Alt and the wheel)
  or click with **Fill**, which spreads the paint until it meets an edge sharper
  than the angle you set (at 180° it covers the whole surface). Shift erases. The
  panel says how much of the model each head prints. Each stroke is one undo step.
  A large flat triangle is painted whole: **Finer triangles** splits every triangle
  into four, so the brush paints smaller patches; the shape stays the same. The
  plate counts a painted head as used, so the prime tower comes on. A 3MF painted
  in another slicer shows its colours and can be painted further.
- **Paint supports.** Press **L**. Paint **Supports here** (green) where supports
  must go and **No supports here** (red) where they must not. If supports are off
  for the object, the panel says the green spots print nothing and offers **Turn
  supports on for this object**. **Only where painted** stops the engine adding
  supports of its own.
- **Painted models are saved with their paint.** Before the plate is sliced or
  saved, Deja Vu1 saves a painted model to Files as `paint-<code>.3mf`, whose
  triangles carry the colours and the support marks in the format Snapmaker Orca
  reads, so the engine prints what you painted. While you paint, this happens when
  you leave the painting tool. A cut drops the paint (each part prints with one
  head); Split into parts keeps it.
- **Save project.** The download button beside Slice plate (or Ctrl+S) saves the
  plate as a 3MF: every model where it stands, with its head and its own settings.
  When other plates hold models, it saves every plate in one 3MF, with their names,
  laid out the way Snapmaker Orca lays out plates. Adding that file to the Slicer
  puts the plates back.
- **The view.** The left button turns the view round the selected model (or all of
  them), 0.8° a pixel, and the model stays where it is on the screen. Ctrl and the
  left button turn it round the middle of the screen. The right or middle button
  pans, so what was under the pointer follows it. The wheel zooms a tenth a notch
  towards the pointer (small trackpad steps add up); I and O zoom, Z fits. Ctrl+0
  is the default view (from the front, at 45°); Ctrl+1 to 6 are top, bottom,
  front, rear, left and right through a flat lens, until you turn the view again.
  Shift and the left button draw a box that selects what it touches (Ctrl adds,
  Alt takes away). On a touch screen two fingers pinch and pan. The camera button
  offers Orca's four options: zoom to the pointer, swap the turn and pan buttons,
  reverse the wheel, and the turning speed.
- **On the plate.** Drag a model to move it. The selected model shows handles:
  arrows to move along an axis, rings to turn (5° steps, Alt for free), a corner
  to scale. The arrow keys move the selection 10 mm (Shift 1 mm, Alt 0.1 mm, Ctrl
  the way the camera sees it).
- **Object panel.** Exact position, size, turn and scale, the head that prints
  it, the plate it is on, walls, infill and supports for that object only, Drop to
  plate, Lay flat, Reset, Mirror, Duplicate and Set aside.
- **Plates.** Tabs along the bottom, up to 16 plates of up to 32 models each.
  Double-click a tab to name the plate. Arrange with nothing selected arranges
  every plate and moves what does not fit onto the next plates, adding plates as
  needed (one Ctrl+Z takes it all back). Each plate is sliced on its own.
- **Problems.** Shown on the plate as they happen, each with its fix one press
  away: over the edge, bigger than the U1 can print, floating or below the plate,
  overlapping, a model that looks drawn in inches or metres, surfaces that hang
  out more than 45° where supports are off, a multi-head plate with the prime
  tower off, and a prime tower that will be tall and narrow.
- **Prime tower.** Shown as a see-through block as soon as two heads are used.
  Arrange keeps objects clear of it. It starts at the engine's default corner
  (15, 220 mm) and can be moved from its card or the full settings sheet.
- **Heads and filament.** Press a head to choose its filament: what the printer
  reports for that head (one press uses it), the spools you own, the material
  (twenty types: PLA, PETG, ABS, ASA, TPU, PVA, PA, PC, PLA-CF, PETG-CF,
  PETG-GF, PCTG, PA-CF, PA-GF, PA6-CF, PA6-GF, PAHT-CF, PC-ABS, PEBA and BVOH,
  the material types the U1's firmware knows plus the ones the engine's U1
  filaments use), one of the engine's own filaments
  for that material (Snapmaker's, Generic and others; its temperatures, flow and
  cooling go into the slice), the colour, and a fold of eleven numbers (nozzle and
  bed temperature, first-layer temperatures, flow ratio, most flow, fan limits, fan
  on overhangs, fan off for the first layers, slow down under so many seconds a
  layer) with the filament's own value shown in each box; a blank box keeps it.
  The bed number is for the textured plate the U1 comes with. **Sync** reads the four heads from
  the printer again. A line under the heads says where one differs from what the
  printer reports (material, colour or nozzle). When the head you chose differs
  from what the printer reports, **Set PLA-CF on the printer** (with the material
  you chose) tells the printer that head holds it in that colour, the same
  command the Printer screen's filament card sends: the printer's own screen
  shows it and the app reads it back before it says it worked. The printer takes
  it only while it is idle and only for a head with filament loaded, and the
  picker says so instead of offering the button. The U1's firmware refuses
  carbon-fibre, glass-fibre, nylon, PC, PCTG, PEBA, PVA and TPU types with a
  0.2 mm nozzle, so Deja Vu1 does too.
- **Settings dock.** The printer; the four heads with the nozzle and a layer
  height for each; the print preset with its
  layer height, infill, walls, supports and prime tower dials and a speed slider
  from 50 to 120 % of the preset; and **All settings**, a sheet of every print
  setting the app offers (122) in Orca's groups (Quality, Strength, Speed,
  Support, Multi-material, Others) with Simple and Advanced, a search, the
  preset's own value in each box, changed values marked and a plain-words note
  beside each. A blank box uses the preset. The dock keeps no profile of its own:
  it rebuilds one working profile from the stock U1 presets that fit the four
  heads (read from the installed engine) plus what you changed, so the engine's
  own refusals appear where you type.
- **Saved settings.** Under the dock's print settings, **Save** keeps the preset, every
  changed setting, the speed and each head's filament choice and numbers under a
  name. Pick one to put them all back; the arrow beside Save offers Rename, Delete,
  Export and Import. A file is a plain JSON file; one that holds a setting the engine
  does not have, or a value that does not fit, is read with those left out and says
  how many. The heads' colours and spools are not part of a set.

**Slice plate** saves the plate as a source-preserving 3MF (the original files
stay intact), rebuilds the working profile, and runs the engine on that one
plate with `--arrange 0`, so objects stay where you put them. A slice has named
stages and Cancel; no fabricated percentage is shown. A change to the plate or
the settings marks the slice out of date at once.

**Preview** reads the sliced G-code in the browser with every move kept. Its layer
numbers are the slicer's own: the purge line the U1's start code lays down before
the first layer is drawn with layer 1 and is not counted as a layer. It
colours the toolpath by line type, head, speed, flow, layer height or line width;
has a layer slider with two ends, a move slider with play, a switch for travel
moves and a view from underneath; and shows the slicer's own time and filament
(the file's header), the filament per head, tool changes and retractions. The
shares by line type are nominal (length over requested speed). Checks that
matter on a tool changer each jump to the layer where they happen: a head that
prints where no object uses it, a multi-head plate sliced without a prime tower,
a tall and narrow tower (with a one-press strengthening: rib wall, internal ribs,
a brim), and overhangs with supports off.

**Print plate** opens Confirm Print for the sliced file, which checks it against
the printer and says no in words. **More** saves the G-code or adds it to the
queue. Queueing never starts a print or bypasses Confirm Print. Blocked output
remains inspectable and never enters the automatic queue handoff.

**Print order** (the Tune group of the toolbar) prints one object at a time. Turn the
switch on and each object finishes before the next one starts. The card lists the
objects of the plate in the order they will print; the arrows move one earlier or
later, and **Tallest last** sorts them from the lowest to the tallest. Snapmaker
Orca refuses the plate when objects stand too close together or when an object
that prints before another is too tall for the print head to pass over, so the
card runs both checks on the plate and names the object that is the trouble. The
three numbers it uses (space between objects, height limit to the lid, height
limit to the rod) come from the printer settings in the engine. Where the engine
gives none, or where you have measured your own printer, type them in; a typed number goes to the engine
for the working profile only and never into your saved presets. A warning here
never blocks a slice, because the engine checks again and has the last word.
The order you set is the order the plate's file lists the objects in, which is the
order the engine prints them in. It is not remembered when you reload the page.

**Calibration prints** (the Tune group of the toolbar) make a test tower for the head
you pick: temperature, flow, pressure advance, retraction or ringing. The card
shows the numbers the test will use and the one printer command it adds to the
G-code (Klipper's `TUNING_TOWER`, or the settings it changes while the tower
prints), and says when the printer does not list a command the test needs.
**Put the tower on the plate** replaces the plate with the tower; slice and print
as usual. The test's own settings (a speed, no infill, the top temperature) apply
to that slice only, and the plate must hold only the tower. After the print, type what the tower shows (the
best band, the height of the best corners, or the ripples you counted) and
**Work it out** gives the number. **Keep it** writes that number into the head's
filament numbers. Klipper keeps the speed limits of the pressure advance and
ringing tests until the printer's firmware restarts, so restart it before the next
print. The online demo describes the tests and makes nothing, because they need
Snapmaker Orca's engine and a printer.

**Colours by height and blends** (the Tune group of the toolbar) plan colour work
the engine does itself. **Change head at a height** switches the whole plate to
another head from a height you type or take from the Preview's layer; it works
while every object prints with one head, because that is the only case the engine
applies it in. **Pause to swap a spool** stops the print at a height with the U1's
own filament change command, for any plate. **Blends** mix two heads of the same
material layer by layer in a ratio you pick (1:1, 2:1, 1:2, 3:1 or 1:3) and an object
set to a blend prints with it. The card refuses a plan the engine would not
follow (a head change on a plate with several heads, a head change together with a
blend, two materials in one blend, two changes at one height) and says why, and
Slice plate waits until it is fixed. After the slice the card reads the G-code
back and says at which layer each change and pause landed. The plan is saved in
the project, so it comes back when the project is opened again.

The same card places the **prime tower**: move it on the plate, and pick the head
that prints its walls. When the heads hold different materials, the card suggests
the head whose material sticks well to every other one, from Snapmaker's material
table, and offers interlocking walls where a pair only bonds partly. The engine
prints one tower per plate, so a tower per material is not possible.

Built into Deja Vu1 for now: **Arrange** is a quick packing (it names objects
that do not fit) and **Auto-orient** picks the way up with the least overhang.
The engine also has its own arrange and orient. They ran for real on
22 November 2026 ([engine support](engine-support.md)), but the Slicer does not use
them yet.

## The slicing engine

Press **Install engine** in the Slicer's Printer block and Deja Vu1 downloads
the official Snapmaker Orca release for this computer (about 137 MB on Linux, 175
MB on Windows, 274 MB on macOS), checks it is the file Snapmaker published,
unpacks it into its own folder and uses it. Snapmaker Orca is open source under
the AGPL-3.0 and runs as a separate program; Deja Vu1 does not include its
code, and the card shows its source and licence. The engine and its settings
live under the app's data folder, and your own Snapmaker Orca or OrcaSlicer is
never read or changed. Nothing is downloaded until you press the button, and a
newer release is looked for only when you press **Check for a newer one**. How
the file is trusted, and what was and was not run, is in
[engine support](engine-support.md).

You can also use a Snapmaker Orca you installed yourself (**Use my own Snapmaker
Orca**). The current verified specialised Linux build identifies itself as
**Snapmaker_Orca 02.08.01.55**. Stock OrcaSlicer 2.4.2 remains a shared-height
route; its historical successful slices do not prove per-head support. The builds
and systems that have been run for real are listed in
[engine support](engine-support.md).

For an engine of your own, in order:

1. Install and open your engine normally. First verify its own U1 setup.
2. Enable **Auto-print pipeline** and **Filament inventory** in Settings.
3. Save the fitted T0–T3 nozzles, materials, colours, preferred heights and
   explicit spool identities. These records do not change fitted hardware (the
   Slicer's **Heads** block reads and writes the same records; **Sync** reads
   them from the printer again).
4. Choose the program (**Use my own Snapmaker Orca**, or enter its full path in
   the older Slicing settings) and let the Slicer check it. The check reads its
   actual version/help and, where available, exported option schema. Changing the
   executable invalidates its capability result. Schema recognition is not a
   claim that every geometry or platform has been tested.
5. The Slicer lists the engine's stock U1 presets that fit your heads. Some
   engine builds package presets in an opaque cache. For those, select a matching
   unpacked profiles folder containing `Snapmaker/`, or use complete exported
   JSON files in advanced setup. The app does not unpack proprietary engine
   caches. The Linux build needed WebKitGTK 4.1, JavaScriptCore and mspack runtime
   libraries; follow the engine's installation requirements.
6. Review compatibility; explicitly acknowledge using another U1 nozzle/material
   variant where needed. Installed files stay intact. Internal working copies
   live in application storage and enter app-data backups.

Quality/shells, infill, support/adhesion, speed and per-material temperature,
flow/cooling groups expose validated engine options. Blank numeric overrides
inherit their installed preset. Unsupported inherited values are preserved;
unsupported edits are refused. Cooling enablement and bed-type selection still
come from the resolved presets. Smooth-plate temperature fields apply only to
that bed type. Edit-as-new keeps the previous profile for recovery. External
exported preset paths remain external resources and must be backed up separately.

## When the engine check or a slice fails

The message names the cause and what to try, in the Slicer (the slice bar's **Why?**). Each failed slice also says where it stopped: reading the
model, checking the engine, checking the presets, checking layer heights,
preparing the plate, slicing, checking the G-code or saving it.

Causes Deja Vu1 recognises by the text the engine or the system prints, or by
how the program ended:

| Cause | What it looks like | What the message offers |
|---|---|---|
| Missing library (Linux) | `error while loading shared libraries: X: cannot open shared object file` | The library name. For `libwebkit2gtk-4.1.so.0` and `libjavascriptcoregtk-4.1.so.0`, the Debian or Ubuntu package and a command to copy. For any other library, a hint to search the package manager. |
| AppImage without FUSE 2 | `libfuse.so.2` in the output | Install FUSE 2, or use a build that is not an AppImage. |
| System too old | ``version `GLIBC_2.38' not found`` | Use an engine build made for this system, or update the system. |
| Missing library (macOS) | `Library not loaded: X` | Reinstall the engine. |
| No screen | `cannot open display` | Start Deja Vu1 from a desktop session, or run the engine under `xvfb-run`. |
| Out of memory | `std::bad_alloc`, or the system killing the process | Close other programs, try a smaller model. |
| Crash | A POSIX signal (segmentation fault, abort, killed) | Slice again, then copy the report. |
| Windows load errors | Exit codes 0xC0000135, 0xC000007B, 0xC0000005 | Reinstall the engine; repair the Visual C++ Redistributable for 0xC0000135. |
| Not a runnable program | The system refuses to start the file | Download the build for this computer's system and processor. |
| Help printed to a console window (Windows) | `--help` exits cleanly with only start-up log lines such as `sentry_init returned: 0` | None needed: Deja Vu1 asks for the settings file instead and reads the version from it. If that file is not Orca's, the check says it didn't answer like OrcaSlicer's command line. |
| Orca's own errors | Its `result.json` return codes | The code's meaning and one fix (a model outside the plate, an incompatible preset, and so on). |

On Windows, Snapmaker Orca's `--help` writes to a console window of its own (its source calls
`attach_console_on_demand` before it prints), so a program that reads the engine's output never sees the help
text. The check then runs `--export-settings` into a throw-away folder; a file with a version, `layer_height` and
`nozzle_diameter` counts as Orca's answer and its `version` is the one shown. The program's name decides whether
the app is shown as Snapmaker_Orca or OrcaSlicer. This route has run only against a stand-in engine so far.

Anything else keeps the old wording ("Orca exited with code N") and its last
line, and the report still holds the engine's output.

**Copy report for help** (and **Copy report** on a finished slice) makes one JSON
report: the Deja Vu1 version, how it was running (local server, printer, watch-only),
the computer's operating system, the engine's version and last check, the profile
and preset file names, the model's name, size and a short fingerprint, the stage
reached, the command that ran, the exit code, the start and end of the engine's
output, which G-code files came out, and the cause. Home folders are shown as `~`.
It names your files and engine output, so read it before you share it. Settings,
**Copy a report for help**, also carries the slicing lines. The last 20 slices are kept in
`slice-receipts.json` in the data folder, so a report is still there after an update or a restart. A slice that was
waiting or running when Deja Vu1 stopped comes back as failed with the cause "interrupted": it did not finish and
nothing from it was queued.

What is verified: the cause rules run against the text real failing programs print
(the Linux loader, the AppImage runtime, GTK) and against stand-in engines that fail
each way, on Linux. The Windows exit codes and the macOS loader text are matched by
their documented values and have not been seen from a real Windows or macOS engine.
The package names are checked against Debian's and Ubuntu's package lists;
`libmspack.so.0` has no single name because Ubuntu 24.04 calls it `libmspack0t64`.

## Different heights per head

Choose **Different preferred heights per head** in a native profile. It uses the
saved physical-head heights, not the older standalone calculator's drawing.
A capable engine receives `extruder_layer_height` and, when advertised, exact
coordination mode in the machine working copy; the process receives the computed
common step. Shared mode removes these preferences and uses the common height.
Unsupported engines refuse per-tool mode; they never silently substitute shared
heights. Changing fitted tools makes an old profile stale.

The integration accepts exact multiples of 0.005 mm. Each preference and the
first layer must fit the nozzle's limits. The common step must also satisfy every
fitted head's minimum, because purge and fallback paths can use that step. This
is deliberately more conservative than the engine's experimental fine-grid mode.
For example 0.14/0.28 mm works on 0.4/0.6 mm nozzles; 0.2/0.3 mm requires a
0.1 mm grid below the fitted 0.6 mm nozzle's 0.12 mm minimum and is refused.

Actual verified pairs: 0.14/0.28 mm on 0.4/0.6 mm nozzles; 0.2/0.4 mm on
0.4/0.8 mm; 0.1/0.2 mm on two 0.4 mm nozzles. These are preferred heights.
First layers, shared geometry and features that cannot combine may be finer.
Bridges span a gap and can use round strands whose declared height reflects
nozzle width. Inspect model deposition and tool changes, not layer comments alone.
This differs from adaptive layers, which change thickness through a model's height.
No physical mixed-nozzle print is verified here.

Native U1 startup macros passed pre-flight without changing safety limits or
removing commands. The historical stock preset failure came from a generic
inherited toolchanger sequence containing X300 travel and X290 purge extrusion.
Known literal out-of-volume startup extrusion is now refused during profile
creation. The entire output is still checked against 270 × 270 × 270 mm. No
physical purge-region exception has been established.

## Finding models and bringing them in

**Models, Find a model.** Type what you want and press Search: a new tab opens with results from the sites you
starred (MakerWorld, Printables and Thingiverse start starred; Cults, MyMiniFactory, Thangs, Yeggi, GrabCAD and
Snapmaker Space, Snapmaker's own model site at space.snapmaker.com, are a press away). Each site's tile searches only that site. When Printables is the only starred site the search uses
Printables' own search page; otherwise it is one web search limited to the starred sites, because the other sites'
own search addresses could not be checked. Model sites refuse to be shown inside another page, so they always open
in their own tab, signed in as you, and Deja Vu1 sends them nothing but your search words. Stars and your last six
searches stay in this browser only. Snapmaker's wiki, forum, store and your Snapmaker Account (account.snapmaker.com)
are listed under Snapmaker.

**Models, Bring it in.** Download a model the usual way. With Watch my Downloads on, each new `.3mf`, `.stl`, `.obj`
or `.zip` that lands in your Downloads folder (or a folder you choose) is offered on any screen within about two
seconds: Open in Slicer, Keep in Files, or Not this one.

- Only files that arrive after you switch it on are offered. The folder is only read: nothing in it is moved,
  changed or deleted.
- The page asks for new files while it is open and visible, so nothing watches the folder while Deja Vu1 is closed.
- Only the computer running Deja Vu1 can switch the watcher on, choose its folder or take a file from it. A phone or
  another computer sees whether it is on, never the folder's path or the names of the files in it.
- A `.zip` is unpacked with the same checks as a 3MF: at most 20 model files, each up to 64 MB, everything else left
  out.
- **Or paste a link to a model file:** `https://` links only, to public sites only (never this computer or your home
  network, including after a redirect), up to 64 MB. A link to a model's web page is refused with a note to use the
  page's download button instead.

Every model brought in keeps where it came from, shown under its name in Files: the site and page (from the pasted
link, or the address Windows or Linux recorded with the download), and the designer, title and licence when a 3MF's
own metadata says them. Reading the page Windows records beside a download (its Zone.Identifier note) has not run on
Windows yet; macOS does not record it in a form Deja Vu1 reads, so there only the
3MF's own credits show.

**Colours on the heads.** Open a project with more than one colour in Files and its colours panel lists each filament with a head. With a printer connected, Match the printer's heads sends each colour to the closest loaded spool, and under each colour a line says how well the chosen head fits: a close colour, a similar shade to check, or a different colour (with the head that is closer, or a note to load the colour first), and whether that head holds another material. When the colour checker has a fresh, calibrated reading of a head, that measured colour is used instead of the one the printer reports, and the line says so. The bands are Deja Vu1's own: a different shade of the same colour counts as similar, another colour as different.

**Files, search and sort.** With two or more files, the library has a search box (a file's name, its materials, or
the designer and site a model came from) and a sort: newest first, last used first, by name, or longest print first.
The sort is remembered on that device. A model under 10 mm across carries a May be in inches tag, and its panel says
to open it in the Slicer and press Scale × 25.4 on the warning there. A 3MF project with more than one plate says how
many. The Library's cards do not show the print time and filament stored inside a sliced 3MF; the Projects list does.

**Projects.** Files opens on Projects: one list of everything you can open, newest first. Beside your own files it lists
the recent projects of Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge
Orca and PrusaSlicer on this computer, once you press Show them. The question is asked one time, and Stop showing my
slicers' projects takes the answer back. Deja Vu1 reads only each slicer's own list of recent projects and the parts
of each project file it needs. It never changes a slicer's folder, and the browser sees names and details, never paths.

- Each row says which slicer made the project, how many plates it has, its colours and how many heads they need. A
  project that was sliced also shows the estimated time and weight stored in it. A project that was never sliced shows
  none: nothing is estimated.
- Search by name, slicer or material, sort by newest, last opened, name or longest print, filter by slicer, and switch
  between List and Grid (remembered on that device). Choose a row for its picture and details.
- **Open** is the main action. It brings a copy into Files and puts the project on the Slicer's plate. A project made
  for another printer (MakerWorld, Bambu Studio, Printables, PrusaSlicer, Elegoo, Creality and the other
  OrcaSlicer-family slicers) is set up for the U1 first: its plates and painted colours stay, more than four colours are
  fitted onto the four heads, and a short list in words says what did not carry over, in a window when there is
  something to say. The project as it came stays in Files beside the U1 copy. A 3MF with no slicer project in it opens
  as a model. A file the converter cannot read still comes in as it is, and says why.
- A project you save again in its slicer shows as Changed in that slicer when the window gets focus back, or within
  8 seconds while the part is on screen. Open new version brings it in again. The earlier copies stay in Files under a
  dated name.
- Open in my slicer starts the program this computer uses for .3mf files, and Show in folder opens its folder. Only a
  browser on this computer can use them. The computer decides which program opens a .3mf, so it is not always the
  slicer the project came from. **Open in Snapmaker Orca** starts Snapmaker Orca itself with the project, whatever
  program the computer uses for .3mf files: the one the Slicer's Engine settings use, else the one found in its usual
  place (`C:\Program Files\Snapmaker_Orca` on Windows, `/Applications/Snapmaker_Orca.app` on a Mac, `snapmaker-orca`
  on Linux). With only OrcaSlicer installed the button says Open in OrcaSlicer. Only a browser on this computer can use it.
- A slicer lists a project when it has opened or saved it, so a new project shows up after the slicer has written it
  to its recent list. G-code opens in the file viewer under Library, because it has no plate.

What ran: the list, Open, the conversion of each source's sample project, the permission and the slicer hand-off run
in the test suite and in a browser (1366 and 390 px, light and dark) against stand-in slicer folders. Not run yet: a
real install of each slicer, the Windows and macOS ways of starting a program, and opening a converted project in
Snapmaker Orca itself.

## Models and project fidelity

Sources are immutable; editing stores transforms separately. Save-as includes
original input files for recovery. Core material/vertex colours and simple face
paint are displayed; external OBJ materials, textures and subdivided paint are
not fully interpreted. Preserving payloads does not establish correct rendering
or full vendor per-part semantics. Review complex imported projects in the engine.
STL is shape-only; AR still uses the original source geometry.

Multi-plate projects require selecting one plate. Separation retains model parts,
paint, per-part settings and original recovery data. Inconsistent instance lists,
unknown bed origins and unsupported document encodings are refused. All three
plates of the historical crashing fixture now slice separately with clear
pre-flight. When a source has fewer material slots than the chosen four-head
profile, temporary engine input reconciles its preset identity arrays with that
explicit profile. Source bytes and per-part assignments remain intact.

The viewport allows two million triangles total; detailed contact/picking checks
are bounded at 250,000 triangles per object. Bounding boxes and mesh contacts do
not guarantee watertightness, support adequacy or toolhead clearance. Heavy model
frame pacing is still poor with the cloud's SwiftShader software renderer.

## Images, calibration and reliefs

Photo Studio makes four-tool dithered colour tiles, sixteen-swatch calibration
sheets, measured layered-colour images and closed image-heightmap reliefs. A
heightmap uses image brightness, with no geographic elevation or full CAD.
Generated colour layers must remain upright and at their original thickness.

For new measured colour recipes, load and select the exact slicing profile used
for the printed swatches. The recipe records process/material settings, backing,
layer order, printer, spools, nozzles and thickness. Changes invalidate tracked
recipes or refuse their slicing contract. Older recipes are explicitly
`process_untracked`; recreate them with a tracked profile. Lighting, humidity,
material ageing and physical colour measurements are not automatically measured.
Generated colour projects refuse different preferred heights across tools.

## What the numbers mean

Job time/grams come from engine metadata and remain unknown when missing. The
file inspector separately labels nominal distance/speed time, excluding heating,
acceleration, pauses and macros. Its length-derived weight states the 1.75 mm
filament/reference-density assumptions. Retraction recovery does not add new
filament. Preview sampling is disclosed; full pre-flight checks every instruction.
See [current evidence](engine-support.md) and
[app-data recovery](backup-and-recovery.md).

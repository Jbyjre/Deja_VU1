# Changelog

Newest first. Each entry says what changed for someone using the dashboard,
and what is and isn't verified. The version numbers match the `VERSION` file,
the app's version history (Settings › Updates, from
`frontend/versions.json`) and the releases on GitHub. Version numbers before
0.8.0 were given afterwards to rounds of work, dated from the git history;
0.8.0 is the first version published as a download.

From 0.9.0 on, every merge to `main` publishes a release: a merge that does not
raise `VERSION` by hand gets the next number by itself (`tools/next-release.py`).

**25 December 2026: every button pressed, and failures that say what to do**

- On a Mac that keeps its scroll bars in view, panels keep their place. Slim bars now sit inside the panels, and a window half the screen wide has a layout of its own.
- In Safari 16 the Activity box stood open on every screen. It stays shut until you ask for it.
- Buttons that did nothing work again: opening a finished print that has a cost, saving your hours in the Day plan, Copy in the assistant and on a phone, and Serve, Retry and Rematch in the games.
- With no printer added, the printer's place in the sidebar opens **Add a printer**.
- A grey button says what it waits for when you point at it.
- **Halt** says so when it can't reach the printer, also from the keyboard (H H) and from **Find anything**. It used to keep quiet.
- Every entry of **Find anything** goes somewhere. "Add a printer" and "AI assistant" went nowhere.
- **Cancel** counts every time while the slicing engine downloads or a plate is sliced. The button was drawn again every second, and a press in that moment was lost.
- A switch, slider or list whose change was refused goes back to what it was. The build plate, the first layer check, a plugin's permissions, the runout sensors and others went on showing the new value.
- On a phone, the message about the Slicer's plate sits under the picture and leaves the model in view.
- **What's new** after an update lists the changes. It used to repeat the version's name three times. Headings in windows no longer get the frame that marks a button.
- The G-code console fills its floating window, and the page reloads after an update as soon as you have finished typing.
- A wrong pairing code gets an answer, and **Check again** under Phone & away says what it found.
- A printer that is switched off is named on every screen, with what to check and **Try again now**. Some cards kept saying "Ready to go", "Idle" or "1 ready". With two printers, others said "No printer connected".
- What you have typed and not saved stays when the printer or Deja Vu1 drops out and comes back, and when a card reads the printer again. Under Head care, a limit you were typing could be wiped by that.
- The **Bed mesh** card says when it can't read the printer, and why. It used to say "No mesh loaded".
- Messages from the printer that have no error code, such as "Timer too close", come with what happened and what to do. These 11 explanations are in English in every language for now.
- When a command is refused or a list can't be read, the screen says so and why. A card that didn't load is read again until it does.
- A problem message shows its whole text. The last line, which has the advice, used to be cut off.
- Deleting a spool, a logbook entry, a conversation, a slicing profile, a rule or a screen look asks first.
- Blackjack deals, doubles and stands by the rules, and Brick Break pauses with P.
- On a Mac, tips and key lists name ⌘ and Option, and the delete key of a MacBook removes files on the printer too.
- Without 3D graphics the Slicer says why, and names Lockdown Mode on a Mac.
- Checked by pressing every button on every screen with no printer, one, several and one that is switched off, at phone width and in the online demo: 9,588 presses in Chromium.
  Another 1,041 were in Safari on macOS 15 with a stand-in printer. Safari 16 and 17 weren't run; the page's styles were compared with the published list of what they support.

**25 December 2026: a proper Mac app**

- On a Mac, Deja Vu1 is an app now. The install line puts it in Applications, it's in the Dock while it runs, and quitting it stops Deja Vu1.
- macOS 15 and newer ask whether Deja Vu1 may find devices on your network. Press **Allow** and setup goes on to your printer. Before, some Macs
  never asked and kept the printer out of reach. If you said no, setup tells you and opens the right setting.
- The slicing engine installs on a Mac. The download used to finish and then stop with "the slicing program was not in it".
- You can quit Terminal after installing. On macOS 15 that used to cut Deja Vu1 off from the printer.
- Deja Vu1 keeps a plugged-in Mac awake while a print runs.
- New Macs get the Deja Vu1 folder in the home folder, away from iCloud. It no longer looks in your Downloads folder unless you ask it to search for a slicer.
- Older versions of Safari can read every script.
- [Deja Vu1 on a Mac](docs/mac.md) has every step, every question macOS asks and what to press.
- A browser without 3D graphics gets the reason on the Slicer's screen. It used to sit behind a panel.
- Checked on GitHub's Macs with a stand-in printer: macOS 15 on an Intel chip, and macOS 26 and 27 on Apple chips. On macOS 15 every
  screen was also opened in Safari. No real U1 was connected to a Mac.

**25 December 2026: several printers, and every screen checked**

- Several U1s? Setup finds them all, and one press connects them together. Each gets the name you gave it on its own screen, and you can rename it there and then.
- The list of your printers has **Edit** now. Change a printer's name, move it to a new address or sign in again, and its history, queue and upkeep stay.
  Before, you had to remove it and add it again.
- A printer you already added isn't added twice, even if its address changed. A list can hold 12.
- Typed the address of your router by mistake? Deja Vu1 now says that it isn't a printer and where to find the right address.
- In the nine other languages, about 230 texts without a translation came out as a mix of two languages, and so did a third of the version history. They
  show in English now, and the new setup and printer texts are translated.
- The tour points at what is really on your screen, on a phone as well, and the Slicer has a short tour of its own.
- The dark look is readable in every step of setup, and each step fits on a laptop screen.
- On a phone, the bar at the bottom marks the place you are in, and the row of tabs scrolls to the open one.
- Adding a sample model at the end of setup takes under a second. It took 12.
- Fixed: a colour warning for two names of the same colour, a server error for a missing time-lapse or logbook entry, and texts that named a
  place that no longer exists.
- Turning on **Away from home** now tells you what keeps Deja Vu1 running while you're out: the computer awake, with a page of it open.
- `python3 start.py --stop` stops a running copy, and `--help` lists the options.
- Checked with stand-in printers on Linux, on a computer screen and a phone screen, light and dark.

**24 December 2026, afternoon: install with one line, and a shorter setup**

- One line installs Deja Vu1 on Windows, Mac or Linux and opens it. The same line updates it, and repairs a copy with missing or broken files. Your
  settings, printers and files stay. It's in the [README](README.md#install) and in [Getting started](docs/getting-started.md).
- No Python on your computer? The line gets a copy that only Deja Vu1 uses, checks it against a known checksum, and leaves the rest of your computer alone.
- There's an icon to open it again: in the Start menu on Windows, in Applications on a Mac, and in the app menu on Linux.
- Another program on port 8000 no longer stops the start. Deja Vu1 moves to the next free port, says so, and stays there.
- Setup is shorter: your printer first, then a look, then your phone. Each step asks for one thing, and the code to scan with your phone is on the page.
- Skipped setup? Pages that need a printer now have two buttons: connect your U1, or try the demo.
- Fixed: a first start on some Macs took 20 seconds and then said it wasn't working. Fixed too: colour checker readings over USB were refused at times
  while the sensor switched to Wi-Fi.
- Checked on GitHub's Windows, Mac and Linux computers, with no printer connected. The line hasn't been tried on Windows 10 or on a Raspberry Pi
  itself yet ([what ran where](docs/testing.md)).

**24 December 2026: pages your own AI can read**

- Get help from the AI you already use. [Docs for your AI assistant](docs/ai/README.md) now opens with a few lines to paste into ChatGPT, Claude or
  Gemini, so it can help you install Deja Vu1, connect your printer or fix a problem from the project's own pages.
- Those pages are in one folder now. The list of pages and the version that holds everything in one file are both in `docs/ai/`.
- Asking an AI to change the code? The page for that now says, area by area, where things are, what usually goes wrong and which tests to run.
- Installed with git or GitHub Desktop before 23 December? The project's history was rewritten that day to tidy old notes and names, with every file the
  same. Your copy needs [one step, once](docs/getting-started.md#installed-with-git-or-github-desktop-before-the-history-rewrite). Zip installs update as usual.

**23 December 2026, evening: your colours matched as a set, and a harder look at the colour checker's numbers**

- Two shades no longer end up on one head by accident: match the printer's heads (Files) and Match colours (Slicer) used to give each colour its nearest
  spool, so a red and a pink could both land on red while your pink spool sat unused. They now compare whole combinations and keep the best one.
- Print only the rest takes files with a short prime tower. If your slicer skips the tower on layers without a head change, the tower ends up shorter
  than the part, and such a file used to be refused. The tower now moves down by its own amount. Checked move by move on files the tests write; not on a printer yet.
- The colour checker's results, tested harder: the benchmark guide now answers whether the rules were made to fit the spools: judged by a
  limit that never saw it, 1 right spool in 16 gets a false alarm, and the 97.1 % stays as it was. `python3 tools/bench-score.py FILE --held-out` shows it.
- [How Deja Vu1 decides](docs/how-it-decides.md) says where every number comes from and when the app can't tell, for six decisions.

**23 December 2026: a demo you can press, and a page that shows what is different**

- Slice in the online demo: a Benchy is waiting on the plate. Slice it, look at its layers and print it on a practice printer that is free, or drop
  in an STL of your own. The page has its own small slicer; the app you install uses Snapmaker Orca's.
- Press the printer's screen: its real pages, in all ten looks, in the demo and on the product page. Pause the print, heat the bed, open a file.
- Make a rule and watch it fire. Rules in the demo run on Lenny, Big Bertha and Walter until you reload the page.
- Know what is only a demo. An "Online demo" button lists seven things to try, says what works there and what needs the app, and turns orange when you
  press something that needs it.
- The colour checker's results in one grid, before and after, with what got better marked.
- A calmer product page, with a table of what a U1 does by itself and what this adds.
- A shorter README, one page that lists every guide, and new pictures of the real thing with nothing drawn over them.
- Halt is easy to read in the demo, in the light and dark looks, with its keys shown beside it.
- What has been tested is now one table, with [the full record](docs/evidence/record.md) behind it.
- Smoother on a phone: a phone spent much of its time working out the page's styles again every time a reading changed. That work is down by
  about 97 % on the screens measured, and the Printer screen went from 23 to 43 pictures a second in the same browser test.
- On a narrow phone the buttons at the top of a screen wrap onto a second line instead of leaving the screen.
- Fixed: leaving Games before they had finished loading raised a script error.
- Fixed: when two prints of a file ended in the same second, the older one could be shown as the last print.
- Checked in Chromium at computer and phone width.

**22 December 2026: the colour checker measured on 22 real spools, and a demo you run**

- The colour checker names the right spool 97 times in 100 with four loaded (91 before). 244 readings of 22 real spools showed
  what to change: brightness counts half, black corrects itself, and the printed holder is white. It no longer warns about a spool that
  was right (3 of 16 before). The printer's own screen uses the same rule.
- See every reading. The benchmark page has a chart you can load with any four of those spools, the raw counts to download, and a list of what it
  still gets wrong: azure and cyan are the pair it mixes up.
- Run the demo yourself. Lenny, Big Bertha and Walter print quietly until you do something. Drag a print back and forth, speed it up,
  swap a spool, jam a head or cut the Wi-Fi, and rename them if you like. On other screens the controls fold away.
- A new product page: the film is first. Point at the photo of the printer to see what each part does, try the checker with real spools, and
  look at the AI's find through a magnifier.
- New pictures and README, from photos of a real U1 with notes drawn on them.
- [How it decides](docs/how-it-decides.md) is one page on what stops a print, where the checker's lines are and what the AI may not do.
- Checked in Chromium at computer and phone width.

**22 December 2026: a film, and pages that show the big features first**

- Watch the film: four minutes on a real U1: the AI, the printer's new screen and the colour checker. It is at the top of the
  README, the product page and the online demo, with captions and buttons that jump to a part.
- A shorter README: it opens on the AI, the screen and the colour checker with photos from the printer, then how to try it and
  install it. The questions and the update steps moved to Getting started.
- A new product page and new pictures, most of them photos from the printer or a real AI conversation.
- The online demo shows the AI's work. Its AI screen holds a part the assistant designed, in two versions.
- The Filament screen starts with the colour checker, and the dock rings come after it.
- Asking your AI to change a part finds the part you mean: "Headphone hook" and "Headphone-hook" are now one name, so a change
  is saved as the next version instead of a new part.
- On a phone, a pop-up message covers nothing you need. The print's progress and the printer's own buttons stay free to press.
- A smaller download: the film, the documentation pictures and the demo's recording stay online; the app never used them.
- Checked in Chromium at computer and phone width. The film's player was not tried in Safari or on an iPhone.

**22 December 2026: a bench test page for the colour checker**

- One page for testing your spools: pick the spool in your hand (tap it in the photo of the stacks), press Measure or the
  space bar, and go to the next with Enter. Open it from the Filament screen, the Right colour loaded? card or the search bar.
- One white and one black for every spool: recorded once, they count for all of them and are still there after a restart.
  Before, a reference applied only while the sensor's brightness stayed exactly the same.
- Nothing gets in the way. A reading that is too bright, too dim or moving is kept and labelled. Every reading is saved as
  it arrives, with your notes and tags. A note typed while Deja Vu1 is not answering is saved when it is back.
- Results you can show. How far each colour is from the maker's or a published one, whether the right spool is the nearest
  match, whether it is recognised again, how steady it is, and a table comparing ways of reading. Download as one web page,
  a spreadsheet, a data file or a short summary.
- "Check the colour" on the old card now waits for the next reading there, without opening the setup window.
- Checked in Chromium with the sensor's firmware as a stand-in. Not run on a real sensor yet.

**22 December 2026: see why a print stopped, print only the part that is missing, and use Deja Vu1 by ear, in a terminal
or from your own AI app**

- Black box: the last 45 seconds before a print pauses, fails, is cancelled or reports a problem are kept: camera pictures,
  the head in use, its temperature, and what the readings show. A tally says when one head keeps failing. Save a recording
  as one web page to ask for help with.
- Print only the rest. For a print that came off the bed: say how tall the good part is and Deja Vu1 writes a new file
  with only the layers above it. The heads start as warm and as primed as they would have been. It says why when it
  cannot: print-by-object files, spiral vases, files without layer marks, a prime tower that ends too low.
- Sounds and radio: each device can play a tune or say a sentence when a print finishes or needs you, with quiet
  hours. Internet radio plays while you work and turns itself down when a printer speaks.
- In a terminal: `python3 start.py --terminal` draws the heads, the camera, the bed mesh and your files, over SSH too.
  Single commands such as `check`, `print` and `rest` have exit codes for scripts.
- Your own AI app: Claude Desktop and other apps that use MCP can read your printer through Deja Vu1. It is off until you
  switch it on, and it doesn't heat, cancel or start a print.
- Confirm Print names the layer a short spool runs dry on, and two colours in a file that look alike, also to someone
  with colour blindness.
- Also fixed: the 3D twin's card keeps what you are typing when a reading changes and stays clear of the other heads'
  labels when it can. In dark mode, help boxes, bed preheat, file reports and the match line in Confirm Print are readable
  again. AI Check now no longer sends an alert about an empty bed when nothing is printing.
  On a slow computer the dashboard no longer opens with "Could not reach the backend" when one of its own files arrives late.
- Checked with practice and stand-in printers, by a separate reader that compares each new file with the original move by
  move, and in Chromium at 1366 and 390 px in light and dark. Not yet run on a real U1.

**22 December 2026: the printer's camera checks the first layer, any sliced file can be checked, and colour changes show
their cost**

- First layer check. After the first layer, Deja Vu1 looks at the bed with the printer's camera and says for each head
  whether the plastic is there and in the colour the file asks for: two spools swapped, a wrong colour, a head that printed
  nothing or a missing piece. It can check by itself and pause the print. You set the camera up once with four printed
  shapes. It is arithmetic on your computer, with no AI service. It leaves out what the print head covers, waits for the
  head to move off and looks again a layer later when it could not see. Checked on 576 drawn camera pictures (no false
  alarm and no silent miss) and against a stand-in printer; not yet run on a real U1's camera.
- Check a sliced file. `tools/check-gcode.py`, from the source code, and a GitHub Action report moves outside the bed,
  refused commands and temperatures over the limits, with line numbers.
- What colour changes cost. Confirm Print shows the head changes, the prime tower's grams and their price.
- Updates on Windows: a file that Windows holds for a moment no longer stops an update or a save.
- The product page shows the two checks and the printer's own screen app.
- Checked in Chromium at 1366 and 390 px: the First layer card light and dark, with and without demo data, Confirm
  Print's new line, and the product page. Not checked on a real phone.

**20 December 2026: the search opens full width, the printer's password is named where you type it**

- Search (Ctrl+K) opens as one full-width sheet. In the Glass look its results were squeezed into a narrow column beside the
  typing field, and the dim meant for the page greyed the sheet itself. The results now fill the sheet, the page behind it dims
  (the sidebar, the camera window and the messages too), and in dark mode the chosen result is readable.
- Search on a phone: in the More sheet the results open as a card under the field, above the sheet's buttons. The More sheet no
  longer jumps between two sizes: its height limit was worked out from a bar that included the sheet itself.
- The printer's password: when this computer's `ssh` does not take the password from Deja Vu1 and a terminal window opens instead,
  the window, the page and the guide now say to type `snapmaker` (Snapmaker's standard root password) and that nothing shows while
  typing. A failed step also names this computer's `ssh` program and its version, so a report says which one refused the password.
- Checked in Chromium at 1536 by 864, 1920 by 1080, 1366 by 768 and 390 px, in Glass, Workbench and Control room, light and dark.
  Not checked on a real phone or on Windows' own `ssh`.

**19 December 2026: the computer keeps the printer, Snapmaker's settings on Deja Vu1's screen, steadier colour readings, a video for every error code and Play here on the printer's screen**

- The printer stays on the network while Deja Vu1's screen is on. Snapmaker's screen program is what reconnects Wi-Fi and starts SSH at start-up, so with Deja Vu1's screen in its place a dropped link stayed down. A small network keeper now does those jobs: it reconnects, restarts the Wi-Fi service with the saved network, asks for an address again, keeps Wi-Fi power saving off and starts SSH as the stock screen does. The screen runs in a memory group of its own, so it can't squeeze Moonraker or Wi-Fi out. The Printer screen page lists the keeper's log in plain words.
- Watch the screen and Use a look work on a stock U1. A stock U1 refuses uploads to its config folder ("Bad Request"), so both now go through Moonraker's database.
- The app stops stalling. The server queues up to 128 waiting connections instead of Python's 5, which held most of a page's requests back for up to 51 s and showed as "the server stopped answering". The Printer screen page answers from memory while it checks the printer's ports in the background.
- Snapmaker's settings on Deja Vu1's screen: Settings opens on a menu in Snapmaker's order: Wi-Fi (scan, join with an on-screen keyboard, forget; a new network is kept only once the printer has joined it), Calibration, Maintenance (each head's nozzle and counts, Root Access, the filament sensor test, firmware restart, the connection log), Print preferences, Print detection and About. A switch the printer refuses goes back and says so.
- Visit Snapmaker's screen and come back without a restart. Bring it back on the Printer screen page, or hold the bottom left corner for 5 seconds.
- Every word fits on the printer's screen. Button labels step down a size before they are cut, in all ten looks, and long text fades at the edge where it scrolls.
- A video for every error code: a code now takes Snapmaker's video from its guide when it has none of its own, so 165 of the 413 codes have one (the nine videos Snapmaker's wiki embeds, each checked on Snapmaker's YouTube channel on 19 December). The other 248 offer a YouTube search for the code, labelled as a search whose videos are other people's. On the printer, Video & help shows a QR code for the video, the guide or the search, and the plain-words help still shows without the internet.
- Play here: the error's video on the printer's own screen: turn on Videos on the printer screen in Settings, Advanced, Optional extras, and the video sheet on the U1 offers Play here. Deja Vu1 on your computer fetches Snapmaker's video for that code with yt-dlp and FFmpeg and sends the pictures over your network; the screen plays them at 480 by 270 with English captions where YouTube has them, no sound, and buttons for back 10 s, Pause, forward 10 s and Close. A video does not start during a print, and a print that starts pauses it. On slow Wi-Fi it drops from 12 to 8 to 6 pictures a second. Only the videos Snapmaker's error table links can play, and the printer needs a key that changes at each start. The Printer screen page says whether it is ready and gives the install commands for Windows, Mac and Linux. Fetching YouTube videos this way may go against YouTube's terms of service, so the extra starts off.
- A half-made screen look survives a reload. The look maker in Settings keeps what you changed until you save or reset it.
- The colour checker holds steady. A head's colour rests on its last few good readings, so one odd reading no longer flips the card; a real change shows as "just changed" and switches on the next reading that agrees. New options in the setup window: how close counts as the right colour, how steady the colour shown is, whether the printer's screen shows the colours, and a name for each head's sensor. A colour that doesn't match is still only a note.
- Dark and blue spools read on the colour checker. Firmware 1.0.2 allows for the ordinary noise on a dim colour band, which 1.0.1 took for a moving spool, so a blue spool no longer keeps saying "Couldn't read this sample". A spool that really moves is still flagged. Press Download code.py in the setup window and copy it onto the Pico again.
- The colour checker's holder puts the strand under the sensor's window: the slit sits where the Waveshare drawing puts the AS7341's window (3.2 mm from the hole's edge), and the light chimney fits between the chip and its two LEDs.
- Sounds with more character: a chime when a warm-up reaches its temperatures, a short fanfare when a print finishes and a Music box sound set, all made in code from our own notes. Heated can be switched off like every other alert, and nothing changes without a speaker.
- Checked: the printer screen's 509 tests, among them new ones for the settings, the help sheet in every look, every error code's links and a check that no button sits over another on any page in any look; the colour checker's 18 new tests and its browser walk with the real firmware as a stand-in Pico. Not run on a real U1 or a real Pico W: the network keeper, the settings pages, the visit, the sounds and the colour checker's options.

**18 December 2026, later: watch the printer's screen and pick its look from your computer**

- Watch the screen: the Printer screen place has a new card, Your printer's screen, from here. Press Watch the screen and it shows what the U1's touch screen shows right now. The picture comes from the printer's own screen, copied at most every 1.5 seconds for three minutes at a time while the card is open. When the screen stops answering, the card says so and greys the last picture instead of calling it live.
- Pick the screen's look from here. The card lists every look the printer's screen has, its own and yours. Press one and the screen switches within a few seconds and says on the printer that Deja Vu1 switched it. In Settings, Look, Send and use it now sends a look you made and switches the printer to it in one go.
- How it reaches the printer. Deja Vu1 writes one small file through Moonraker, the same way it sends a look, and the screen writes its picture to Moonraker's read-only logs folder. Nothing is copied unless someone asked in the last few minutes. Watch-only mode sends nothing; with demo data on, the picture is the screen's own drawing of a demo printer.
- Copying the screen's picture is about nine times faster, for this and for the screen's own pictures.
- Checked: 18 new tests, among them the screen's real main loop with a stand-in display and printer, the routes against a stand-in Moonraker and the card in Node. Not yet run on a real U1: a U1's own screen needs the screen from this version, put on the printer again from the Printer screen place.

**18 December 2026: the printer's screen no longer flicks between pages, and the way back to Snapmaker's screen works**

- One copy of Deja Vu1's screen, always: when the printer's supervisor stopped its screen program hard, version 0.20.98 and older could leave a copy of Deja Vu1's screen running, and each stop added one more. Several copies drawing at once take turns frame by frame: the screen flicks between pages and looks, the clock jumps back and forth, and the start-up plays again and again. Now Deja Vu1's screen runs under its own keeper, apart from the supervisor, one copy at a time, and a new copy stops any older one before it draws. A copy whose keeper is gone stops on its own.
- Snapmaker's screen comes back when you ask. Back to Snapmaker's screen first tells every part to stop, then stops every copy, then takes Deja Vu1 off the screen program's place even while it is busy. Before, the switch-back could fail halfway and the printer started Deja Vu1's screen again, so the screen kept reloading. Holding a corner for 8 seconds and three crashes in ten minutes use the same way back.
- Switching on again cleans up: put it on my printer stops every copy an older version left running, then starts one.
- Gentler on a busy printer: when the printer doesn't answer, the screen now waits 2.5, then 5, then 10 seconds before it asks again, instead of asking up to four times a second, so a busy or restarting Moonraker gets room to answer. The first answer brings the usual pace back.
- Safer file updates on the printer: each file is written beside the old one and swapped in whole, so a script the printer is running isn't changed under it. A file aimed outside the Deja Vu1 folder is skipped.
- A restart is the sure way back. Switching the printer off and on always brings Snapmaker's screen first. The guide now says what to do if the screen flicks by itself.
- Checked on a made-up printer: a private copy of the system where a loop plays the printer's supervisor. The fault from 0.20.98 was made again (more than one copy drawing after hard stops), then both Back to Snapmaker's screen and switching on again were run over it: none and exactly one copy were left. Not yet run on a real U1.

**18 December 2026: putting Deja Vu1's screen on the printer has its own place, in four checked steps**

- Easy to find: Printer screen is now a place of its own in the sidebar (Alt+3, or More on a phone), the finder knows it, and the assistant can open it. When a U1 is connected for the first time, the Overview offers it once.
- Four steps that check themselves. Find the printer, turn on Root Access on the printer, the screen files on this computer and the printer's password. Each step gets a green tick when Deja Vu1 sees it done, checked again every few seconds while the page is open. The Root Access step writes out the three taps on the printer's own screen.
- One button: put it on my printer tries the screen until the next restart. When it works, Keep it has it start after every restart. Only check the printer changes nothing.
- The password is typed in the app. Snapmaker's standard password is filled in. It goes to this computer's ssh for that one run and isn't saved or logged. No terminal window is needed, though one is still offered when a computer's ssh will not take the password from the app.
- A bar that follows the real work. It moves as the printer takes the files and as it reports each step: the checks, the switch and the wait for the new screen to draw. A wrong password stops it at the start.
- Clear answers when something is off. A printer that doesn't answer, Root Access switched off, a wrong password, a changed printer key after a firmware update, a missing ssh on Windows or an old copy without the screen files each get a sentence and the button that fixes it.
- The way back on the same page: hold any corner of Deja Vu1's screen for 8 seconds, restart the printer, or press Snapmaker's screen for good or Take Deja Vu1 off the printer here.
- **Settings › Look** keeps the look maker and now links to the new place.
- In English for now: the new place's words show in English whichever language you picked; the rest of the app stays in your language.

**18 December 2026: Tester mode is off until you switch it on**

- Off by default: Tester mode now starts off on every copy, including copies that turned it on by themselves earlier. A copy where someone switched it on keeps it on.
- One switch, in Settings: the setup screen no longer has a tester tick, and no other screen has a tester button. The Something felt off button is gone: the questions in Tester mode ask what went wrong instead.
- Tester mode still keeps everything on this computer and sends nothing anywhere.

Checked with new tests (the four steps, the password never stored, the bar that moves only for what the printer took, nothing asked at start-up) and with a real ssh server on this computer standing in for the printer: a wrong password stopped at the start, and the right one sent all the files and ran the printer's checks. The new screens were not looked at in a browser, and nothing here has run on a real U1.

**18 December 2026: a printer reading can no longer go stale after Deja Vu1 asks the printer directly**

- Fresher readings: when Deja Vu1 asked a real printer for its status while the printer was sending an update, the older answer could land after the newer update and replace it. The printer sends only what changes, so that older value stayed: a bed that had reached its temperature could keep reading cold, and a guided bed measure would wait for it. A value the printer sent after the question now always stays.
- Steadier tests: two new tests hold the order of answers and updates, and the bed measure test that sometimes failed on a busy computer now passes every time. The automatic checks on Python 3.8 now show their closing summary, so a failure there can be read.

Checked against the Moonraker stand-in, 48 times in a row on a fully loaded computer. Not run on a real U1.

**18 December 2026: the colour checker says what colour it sees and pictures**

- The answer first. Everywhere the colour checker shows, it now draws a strand of filament in the colour the sensor sees and says it in words, such as "Sees orange", with the hex code and how old the reading is.
- Never an empty box: a head with no colour says why (no reading yet, the reading is old, the filament is hard to see, the white card is missing, the brightness changed) and has one button that opens the setup step that fixes it.
- The setup window keeps the answer on top. The head you are setting up shows its live answer at the top of the window while you work through the steps.
- A strip of light instead of bars: step 4 shows the eight bands as the colours of light they stand for, marks the strongest and says in a sentence what comes back most. Until the white card is recorded it says this is light, not yet a colour. The raw numbers are one press away.
- Side by side: the Filament card and Confirm Print show the file's colour, the printer's report and the checker's view as swatches with names, and say "Same colour", "Close, worth a look" or "Different colour". A different colour is a warning: you can still print.
- On the Filament screen's top bar: the Colour checker button shows a dot and the colour for each head.
- On the U1's own screen: with the Deja Vu1 screen installed on the printer, the Filament sheet shows an eye, a dot in the measured colour and its name under each head, in amber when it differs from the printer's report.
- The same colour name everywhere. The server now sends the colour's name with each reading, so a sentence and a swatch never call one colour two names. Warnings name the colour first, with the code after it.

Checked with new tests in Node and Python and with the screen simulator. The browser screens were not looked at in a browser this time, and nothing here has run with a real sensor.
**17 December 2026: the printer's screen shows a live 3D twin of your print, three new looks, and takes looks from your own AI**

- A live twin after a quiet moment: during a print, with no touch for 2 minutes, the screen switches to the app's 3D twin drawing your print layer by layer from the print's own G-code and the head's real position. A touch, a pause, a problem or the end of the print brings the usual screen back. Settings, Screen, Live twin after picks 1, 2 or 5 minutes, or Never.
- Three ways to see it, four angles, and you can turn it. Case shows the printer as a solid, Open shows the inside, Drawing shows an engineering drawing with a title block. The angle button steps through Corner, Front, Side and Top. Drag a finger to turn the printer by hand, or press Spin and it turns slowly by itself.
- Three new looks. Timer puts the time left in big digits that roll over like an oven clock. Twin makes the 3D printer the home screen. Dots is a quiet field of dots that pulls toward your finger like gravity and swings back when you let go.
- Smoother edges: rounded cards, circles and bars are drawn with soft edges, so curves have no steps.
- The screen says what the printer does. A reading that stops arriving shows as old after 8 seconds and then as not answering, never as a fresh number. A command the printer refuses shows as refused with the reason. Each heater shows Heating or Cooling beside its number. The head's position comes from the printer's report.
- New looks arrive by themselves. A look you save into the printer's looks folder appears on the screen as an offer: Use it or Not now.
- Looks from your own AI, in one paste. Settings, Look, Paste what your AI wrote, Show it. The page reads the answer, mends the usual slips (curly quotes, comments, a trailing comma, a missing bracket), shows a preview, and lists what it changed in plain words. Copy a message back to my AI sends the notes back to your AI so it can fix them. The look maker now offers all eight layouts.
- 47 new texts in nine languages: an AI wrote the translations and no native speaker has read them.

Checked with the screen simulator, a real browser on the look maker at 1366 and 390 px, and the test suite: 4062 tests in three parts, all passed except 13 browser checks of pages this work did not touch (see `docs/testing.md`). Not run on a real U1: the frame rate on the printer's own processor, the live twin on a real print, and the install changes.

**16 December 2026, night: the printer's screen follows Snapmaker's own layout, flat, with the app's 3D twin on start-up**

- Enhanced looks like the screen you know. A status bar shows the head in use with its nozzle size and temperature, the bed, the chamber, the camera, the network and Wi-Fi. Three square buttons sit on the left, then the four filament circles and a card with the Start button. Light, Night and High contrast use the same layout.
- Flat, like Snapmaker's own screen: plain cards on a plain wall: no gradients, no glow, no shading. The Glass look is retired (a printer set to it opens Enhanced), and the glow and waves walls draw plain.
- Control, Toolheads, Movement and More: every page has a back arrow. Control has cards for the bed, speed, fan and LED strip, each opening a sheet with minus, plus and presets. Toolheads attaches a head, sets its temperature and retracts or extrudes 10 mm. Movement has step sizes, a ring of arrows for X and Y, Z up and down, home and the head's live position; it asks once before it moves the head during a print, and it will not move an axis the printer has not homed. More holds Temps, Calibrate, Queue, notes, Phone, Connections, Help and the filament sensor test.
- Filament page with Loading and Unloading: pick heads, then load them with the printer's own feeding, or unload them with an unload macro the printer lists. When it lists none, the screen says so and points to Snapmaker's screen instead of guessing a command. Tap a spool to see it turning, with Feed, Use and Heat.
- Motion with a bounce: a pressed button sinks and springs back past its size. Cards rise into place one after another, the highlight glides between rows, switches and the tab underline overshoot, home lines slide into each other, a heating head's ring fills with its real temperature and the print's bar carries moving stripes. Everything moves only while a reading changes or you touch the screen.
- The 3D twin from the app on start-up. The start-up plays pictures of the app's real twin swinging from side to side on the screen's flat wall colour, with the progress bar that moves only on real steps.
- A clip on the screen, for filming: Settings, This printer, Play clip plays a short video on the printer's screen. `tools/make-screen-clip.py` turns a video into the file, and `python3 -m dvscreen --reel` makes a reel of the screen's own pages in motion.
- Readings the printer gives. Chamber temperature, fan speed, head position and nozzle size are read from the printer. What it does not report shows dim, never as a made-up number.

Checked with the screen simulator and the test suite. Nothing here has run on a real U1 yet. The meanings of the three square buttons on Snapmaker's home screen are not documented anywhere found, so Enhanced uses Control, Settings and Files.

**16 December 2026, evening: the printer's screen gets a colour pass, nine stronger looks**

- Nine looks, each built from one colour scale. Every look now uses one tinted grey scale for the wall, cards, borders and words, one highlight colour and the same green, amber and red for ok, warning and problem. Glass has a mint highlight on a deep blue-teal wall, Enhanced has solid graphite cards with a blue highlight, Halo glows orange on a warm ember wall, Big is yellow on black, Workshop is amber on warm charcoal, Daylight and Paper use a deep blue on light cards, Night stays dim amber.
- Easier to read. Words reach at least 7:1 contrast against their card and quieter words 4.5:1, checked by a new test on every look, including glass panels over the lightest part of their wall.
- Neon, Sunset and Carbon retired: a printer set to one of them opens Glass, Halo or Workshop instead, so a saved choice keeps working.
- Calmer buttons: a chosen button shows a light tint of the highlight with a thin ring instead of a heavy block, and Stop and Cancel use a deep red with white words on every dark look.
- Highlight picks that stay readable. A highlight you pick in Make it yours takes a lighter shade on dark looks and a deeper one on light looks.
- Big buttons settings fit. The Screen settings rows no longer run into the buttons below them in the Big layout.

Checked with the screen simulator and the test suite. Nothing here has run on a real U1 yet.

**16 December 2026, later: the printer's screen redrawn, with glass that reads as glass, Make it yours, a print queue, notes and alerts**

- Twelve redrawn looks. Glass panels now blur and tint the wall behind them, bend it a little at the edges, catch light along the top and sit on a soft shadow. Panels inside panels stay flat so they never stack. Neon, Sunset and Carbon join; Aurora opens as Glass and Blueprint as Workshop, so a saved look keeps working.
- Make it yours. Change any look's highlight colour, panels (glass, solid or flat), corners, text size, wall and icons on the printer. Undo all puts the look back.
- Smooth icons and sliding pages: every icon has soft edges at any size, and pages slide into place. Motion stays off in Night, High contrast and wherever you switch it off.
- Speaker and alerts: the U1 has no speaker of its own, so sound needs a USB audio adapter and a small speaker. Pick which events make a sound, choose a chime, wood, soft, bright or retro tone, or flash the printer's light instead.
- A print queue. Line up to ten files and reorder them. When a print ends the screen offers the next one; you check the plate and press start, and nothing starts by itself.
- Leave a note. A short note for whoever uses the printer next shows on the screen and clears itself after three days.
- A welcome: three short steps the first time the screen starts.
- Tidier sheets: long error explanations and file details scroll with a hint instead of cutting text off.

Checked with the screen simulator and the test suite. Nothing here has run on a real U1 yet, and no speaker was tried.

**16 December 2026, the printer's screen grows up: eleven looks in four levels, mixing, your own AI, icons and motion, sound, a clock face, files from any slicer, and Tester mode you switch on yourself.** Nine changes.

- Tester mode is off until you switch it on. Settings, Tester mode, or the last setup step. The record stays on this computer, and a report reaches anyone only if you save it and attach it to a GitHub bug report yourself. The card says so in those words.
- Eleven looks in four levels on the printer's screen. Enhanced keeps a plain dark printer screen and makes it smoother; Preset holds Glass, Big buttons, Workshop and Daylight; New holds Aurora, Halo, Blueprint, Night, Paper and Contrast; Yours holds the looks you make. A look can now set the wall behind the panels, the icons, the text size, the motion and its sounds.
- Mix looks on the printer. Layout from one look, colours from a second, wall from a third, icons, motion and sound from a fourth, with a picture of the mix before you save it.
- Have your own AI make a look. The printer's screen card in Settings offers a guide to hand any AI. It lists every key, the readability rules and a prompt to copy; open the file it writes and send it to the printer.
- Drawn icons and small animations: buttons and tabs carry icons the screen draws itself, the print and heat icons move, and a turning U1 shows while the screen starts and while it waits for the printer. Motion can be On, Light or Off.
- Sound with a USB speaker: short tunes when a print starts, finishes, needs you or stops, a heads-up near the end, a soft, bright or retro style, a volume, and quiet nights where only a problem sounds.
- A clock face while printing: the screen dims to a large progress ring with the time left instead of going dark.
- Files from any slicer, plates and the firmware: the screen reads time, grams, colours and the picture from Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer, SuperSlicer and Cura files, prints one plate of a `.gcode.3mf`, says which firmware and screen program the printer runs, and reads the colour checker with no computer on.
- Error help that remembers. A swap test tells you whether a fault moved with a part, **It's fixed** remembers which step worked, and a head the print won't use again offers to turn its heater off.

Checked with 40 new tests (3772 in all) and pictures of every page in every look drawn by the screen's own code. Nothing in this entry has run on a real U1 or with a real speaker.

**16 December 2026, Deja Vu1 on the printer's own screen, Print anyway, a heads-up before each filament change, looks of your own for the printer's screen, and prints that fit your day.** Six changes.

- Deja Vu1 on the U1's touchscreen: a screen of its own for the printer, with four looks (Glass, Big buttons, Workshop, Daylight), error codes explained in plain words with steps and a QR code to Snapmaker's guide (the last 20, with when each was seen, kept after a restart), the next filament change counted down, printing from the screen (with the time a print started now would finish, marked when that falls in the night) and the phone page served by the printer itself, so no computer has to stay on. It installs over the network with Snapmaker's Root Access, with one press in Settings, Look, The printer's screen (a window on your computer asks for the printer's root password, so Deja Vu1 doesn't see it) or by hand (`python3 onprinter/install-from-computer.py <address>`), needs no custom firmware, and a restart brings Snapmaker's screen back unless you choose `keep`. Tested with stand-ins only; it has not yet run on a real U1. [On the printer's own screen](docs/on-printer.md)
- Print anyway. Confirm Print's findings are advice: a colour that differs from the file, an overdue maintenance date or a nozzle mismatch shows with its reason, and Print anyway starts the print. A missing bed tick no longer greys out the button. What the printer itself refuses, such as a print already running, still stops a start, and the queue's automatic starts don't pass a problem.
- When the print next stops for you. The Printer page says roughly how long until the next filament change or pause in the file, and with notifications set up your phone hears about it ten minutes ahead (`GET /api/print/next-stop`). Tested against a stand-in printer.
- Looks of your own for the printer's screen. Settings, Look, The printer's screen: start from any of the four looks, change its 13 colours, layout, see-through panels and corners, and a picture of the touchscreen drawn by the screen's own code changes as you go, on seven example screens (printing, waiting, paused, an error, files, controls, settings). Keep up to 12, download one as a small file to share, open one someone shared, and send it to the printer through Moonraker, where it shows under Settings, Look without a restart. Contrast notes say when text may be hard to read and never stop a save or a send. Sending was checked against a stand-in Moonraker.
- Fit it to your day. Confirm Print now says when the file's filament changes, pauses and its end fall if it starts now, and finds the earliest start in the next day and a half that puts all of them in the hours you are around. Start at 22:00 shows its colour change at 22:59 and its end at midnight; Start at 06:15 puts both in the morning, and the button queues the file to start by itself then, keeping a Print anyway choice, and the queue shows that time with a Start now button. Your hours come from notification quiet hours until you set them (Change, under the plan). A spool your inventory says is too short is named too. Advice only: Start print works as before. Deja Vu1 starts a planned print itself, so it has to be running then, on a computer or on the printer with its phone page on; a planned start found more than half an hour late waits for you instead of starting in the night. Planned starts follow the queue switch and hold when a print ended on that printer after you planned, so a part on the bed isn't printed over. Tested against the demo printer and a stand-in.
- App updates now carry the printer's screen: an update replaced only the app's own folders, so the printer screen's files stayed at their first version; they now update with the rest.

**14 December 2026, Deja Vu1 in Italian, Brazilian Portuguese, Japanese and Korean.** Settings, Appearance, Language now offers Italiano, Português (Brasil), 日本語 and 한국어, and setup offers them on a first start: ten languages with English. All 8,694 texts are translated in each. Italian speaks to you as "tu" and Brazilian Portuguese as "você"; both write buttons as a verb and break long words at a syllable. Japanese uses the polite form and Japanese punctuation, Korean the polite form with words kept whole at the end of a line. Japanese and Korean pages use the fonts your computer already has (Hiragino, Yu Gothic or Meiryo for Japanese; Apple SD Gothic Neo or Malgun Gothic for Korean; Noto Sans CJK on Linux), so nothing is downloaded. Two pieces side by side in English stay side by side in every new language, and every count word is chosen by number. They are machine translated and no native speaker has read them yet. The fit check ran on every screen at 1366 and 390 px in each new language.

- Overview reads in your language from top to bottom, in all nine languages. The progress line ("Layer 113 of 240", "done 20:33"), the reason under the time left, the Needs you lines ("Demo printer 2 is paused: …", "Dock T3 error") and the count above them ("5 things across 3 printers · next one done 20:33") showed English in the middle of translated text, because each was joined from pieces. Each piece is now translated before it is joined, and "2 maintenance overdue" reads as a count.
- The Slicer's view buttons fit their words. In Italian, Portuguese, French and Spanish the short view names ("Dessous", "Traseira") broke into two or three lines in 30 px buttons. The buttons now grow to their word and the plate tabs place themselves from what both measure: beside the view buttons where there is room, above them where there is not. At 1024 px the plate tabs no longer cover two view buttons or sit under the Ask button, the page no longer scrolls sideways, and a block's name ("IMPRIMANTE", "TÊTES") stays whole.

[What was checked](docs/translating.md#what-was-checked).

**14 December 2026, STEP files in the Slicer, twenty material types, a head's filament sent from the Slicer, Snapmaker Space and Account on Models, and Open in Snapmaker Orca.** Five changes.

- STEP files open in the Slicer. Drop a `.step` or `.stp` file on the plate, choose it with Add models or add it in Files. The slicing engine on your computer turns it into a model (up to five minutes), the model is kept in Files as an STL under the same name and opens on the plate. A file with several bodies comes in as one model that Split into parts separates again. The online demo has no engine and says so.
- Twenty material types for a head: besides PLA, PETG, ABS, ASA, TPU, PVA, PA and PC, a head can now hold PLA-CF, PETG-CF, PETG-GF, PCTG, PA-CF, PA-GF, PA6-CF, PA6-GF, PAHT-CF, PC-ABS, PEBA and BVOH: the types the U1's firmware knows and the ones the engine's U1 filaments use. The Slicer, the head records and the four-head editor share one list. Like the firmware, Deja Vu1 refuses fibre-filled, nylon, PC, PCTG, PEBA, PVA and TPU types with a 0.2 mm nozzle and says why.
- Set a head's filament on the printer from the Slicer: when the material or colour you chose for a head differs from what the printer reports, the head's picker offers Set it on the printer. It sends the same command as the Printer screen's filament card and reads it back before saying it worked. A printing printer and an empty head get a sentence instead of the button.
- Snapmaker Space and your Snapmaker Account on Models: Snapmaker Space (space.snapmaker.com) is one of the model sites you can star and search, and Account (account.snapmaker.com) sits under Snapmaker beside the wiki, forum and store. Both addresses were read from Snapmaker's own site on 14 December 2026.
- Open in Snapmaker Orca from Files. A project in Files, Projects now has Open in Snapmaker Orca, which starts Snapmaker Orca itself with the project whatever program your computer uses for .3mf files: the one the Slicer's Engine settings use, else the one in its usual place on Windows, macOS or Linux. The usual place on a Mac was corrected to `/Applications/Snapmaker_Orca.app`.

Checked with new tests for the STEP conversion against a stand-in engine (19), the material list against the firmware's table and the engine's U1 profiles (11), and Open in Snapmaker Orca on each system's command (6), and with the Slicer's browser check. No real engine converted a STEP file here, and no U1 received a new material type.

**12 December 2026, "continue on this computer" is one message, the Automations builder fits a screen, and the Slicer's buttons and the plate drawing read well in light and dark.** Eight changes.

- One message to continue where you were. When your phone or another computer was on a screen, the notification orb now says "Your Phone was on Games. Open the same here?" with an Open here button. It used to be a row of its own above the dock, which on a phone stacked a fourth item over the print pill and the bottom bar.
- Making an automation takes one screen. On a computer the When, Only if, Then and On steps of the builder sit side by side, the examples sit above them in four columns and the name and Save button share a row, so a rule needs no scrolling. On a phone the steps stack as before.
- Photo studio: the empty preview is a dashed box that says what to do, and it goes once there is a picture. The file button, the status line and the arrow on the calibration section match the other screens.
- Readable in light and dark: the Slicer's blue buttons (Add models, Slice plate, Install engine) had white text at 3.2 to 1 and now use the dark text made for the accent colour (5.7 to 1). On the plate drawing that opens from the Printer's "This print" sheet, the object numbers were dark on dark in the dark look, and the objects, numbered balloons and dimension labels were black blocks and smears. The drawing is white paper in dark as it is in light, and the numbers follow the theme.
- Connection settings in the connection orb works from any screen. The button in the orb's details card (the small pill at the corner showing your link to the printer) did nothing unless you were already in Settings. It now opens Settings on the Connection group.
- The console's command list stays open while you type. In Printer, Console, clicking away from the command box and straight back into it closed the suggestion list a moment later, under what you were typing, so the arrow keys and Tab stopped working. The list now closes only when the box really lost the keyboard.
- The Find bar keeps its results while you type. The same slip was in the search box in the toolbar: clicking away and straight back closed the results a moment later. It now closes them only when the box really lost the keyboard.
- Painting and several plates in your language: the 73 texts of the painting tools and the several-plate projects are translated into Spanish, German, French and Simplified Chinese, and the painting head buttons are named as one sentence ("Paint with head T1"). The translations are machine made and no native speaker has read them.

Checked with a new browser check of the offer, the builder, the Photo studio, the connection orb's button and the contrast of the Slicer's buttons and the plate drawing (`tools/screen-polish-check.js`, 34 checks at 1366 and 390 px, light and dark, `tests/test_shell8_browser.py`); the text audit with its new contrast finding over 200 screens in light and dark at both widths (0 findings; its first runs found the Slicer's buttons and the plate drawing's numbers); the painting check (42 of 42); the settings check on 31 views at 1366 and 390 px (63 and 62 settings, 47 typed fields, 0 findings); and the button sweep at 1366 and 390 px (508 and 544 presses, 0 script errors). The sweeps listed 7 buttons. Pressed by hand, 6 work (a menu that opens, a star that toggles and re-sorts the list, a printer picture that opens the printer, a 3D camera view the sweep cannot see) and one did nothing, the connection orb's Connection settings button, which is fixed: it now opens Settings. The translation check (`tools/i18n-check.js`: 32 loader scenarios and 19 screens in English and in pseudo, no differences) had one example pointing at a sentence the Slicer no longer has; it uses one it has. The whole suite ran three times (3,453, 3,454 and 3,455 tests, 12 December 2026): the first run found two real failures, the console's command list closing under what was typed and the tester's walk tapping the old offer's button, both fixed; the next two passed except for one check of the colour checker setup window's browser test each time, a different one in each run, which failed on the loaded computer and passed on its own (`docs/testing.md`). Not checked: the new texts by a native speaker, the offer from a real phone, a real printer, and the screens that still scroll (Farm desk, Upkeep, Models, Library and Settings' Look & layout).

**12 December 2026, paint colours and supports in the Slicer, and projects with several plates.** Four changes.

- Paint colours onto a model: select a model and press N: choose a head, then paint with a brush or a fill that stops at sharp edges. Shift erases, each stroke is one undo step, and Finer triangles splits every triangle into four so the brush paints smaller patches. The plate counts a painted head as used. A 3MF painted in another slicer shows its colours and can be painted further.
- Paint where supports go. L paints "supports here" in green and "no supports here" in red. When supports are off for the object, the panel says so and turns them on with one button; "Only where painted" stops the engine adding supports of its own.
- Painted models print as painted. Before slicing or saving, a painted model is saved to Files as a 3MF whose triangles carry the paint in the format Snapmaker Orca reads.
- Several plates in one project: a 3MF with several models or plates opens with each model on the plate it stood on. Plates can be named (double-click the tab), the object panel moves a model to another plate, and Arrange with nothing selected moves what does not fit onto the next plates. Ctrl+S saves every plate in one 3MF, laid out the way Snapmaker Orca lays out plates, and that file opens again with the same plates. Reading a plate back from a project whose last plates were empty could place it off the bed; that is fixed.

Checked with 21 painting checks in Node (`tests/slicer_paint_check.js`), 6 new plate-project tests, and 42 browser checks (`tools/slicer-paint-check.js`, a stand-in engine, at 1366 and 390 px in light and dark). Not checked: a painted model or a project with several plates in the real engine, or on a real U1.

**12 December 2026, typing in the Slicer's head heights survives a refresh, the demo speed is remembered on screen, and five more texts in every language.** Three changes.

- A layer height you are typing for one head stays put. In the Slicer's Heads block, the block was drawn again when the slicing engine answered or when you moved to the next head, so a height half typed (such as "0.") vanished and the cursor left the field. The block now waits until you leave the field, then updates and keeps the cursor where you moved it.
- The demo speed shows what the practice printer runs at. After a reload or a change of printer, Settings showed Real time while the practice printer kept running at 60x or 300x. The buttons now ask the server.
- Translated pages: the head on the toolhead, the Needs you count, the print's cost line and the practice farm. The Printer page's picked-up head now reads "T1 on the toolhead" and is translated, as are its temperature row, the Overview's "All 5", and the running print's cost line. Practice printers' "with half mid-print" is "Already printing" with a choice of 0% to 100%.

Checked with a new browser check of every screen at 1366 and 390 px (`tools/settings-check.js`: every saved setting read back after a reload, typing kept while the screen refreshes; 0 findings at 390 px after the fixes), the button sweep at 390 px and `tests/test_flow_settings.py`. Not checked: fields inside windows a button opens, a real printer, and a native speaker's reading of the new texts.
**12 December 2026, print more colours than the U1 has heads.** Two ways, both in Files under the colours panel of a project with more than four colours.

- Split into jobs: whole objects are grouped into the fewest jobs of up to four colours each, and Files saves one copy per job with the other objects switched off and the job's colours on the heads. Each job says which objects it prints and in how many colours.
- One print with hand swaps. Colours that follow each other in height share a head, and the print pauses where one ends so you can load the next. Files says how often the print stops, at what height, which spool comes out of which head and which goes in, and which spools to load before you start. The heights come from where each colour is in the model, with room for the solid layers above and below it. Swaps that can wait for each other share one pause. The saved copy shows its pauses and slices from Files; Deja Vu1 adds a pause before each height to the G-code, with a note that Confirm Print reads out. A plan that cannot work says why: more than four colours at one height, colours of different materials one after the other, or several plates in one project.

Checked with `tests/test_colour_split.py` (28 tests, including a slice through a stand-in engine whose saved G-code carries the pauses) and a browser check of the Files section at 1366 px, 390 px and in dark (`tools/colour-split-check.js`). Not tried yet: changing a spool during one of these pauses on a real U1, slicing such a copy on the real engine, and whether the engine leaves out an object switched off in a job's copy. The 63 new texts are machine translated into all four languages.

**12 December 2026, the 3D twin's code is in smaller files.** The twin looks and works as before. I drew it in Chromium through 23 views (case modes, the layer slider, the drawing, the bed mesh, a drag, a head change) with the old code and the new, and every picture, label and reading matched. A frame takes as long to draw as it did.

**12 December 2026, only this computer picks the program that slices, and the security scan's 97 low findings are read.** Two changes.

- A phone can no longer point the slicer at a different program. With "any device on my network", any device that could open the dashboard could set the slicer program's path to a file on the computer whose name contained "orca", and the next slice ran it. Choosing a different program now works on the computer that runs Deja Vu1 only, and another device is told so. Sending the path that is already set still works, so a settings form saved from a phone is not refused.
- Every low finding of the static scan was read in its file. `docs/security.md` lists the seven kinds (45 swallowed errors, 32 program launches and their imports, 8 random generators, 7 false password alarms, 5 XML imports) and what each is for. One was a real gap and is fixed (above). One is written down, not fixed: Forget all keys does not say when the macOS Keychain or the Linux keyring refused to remove a key, because the exit codes of those two programs for "nothing to delete" were not checked on a real Mac or a Linux desktop.

Checked with `tests/test_security.py` (an unpaired device is refused, this computer is not, the same path sent again is accepted) and the Bandit scan itself; nothing ran on Windows, macOS or a second real device.

**12 December 2026, the Head care, Calibrate and Bed mesh sheets in all four languages, and the Digital twin sheet on a phone.** Three changes.

- Care, Calibrate and Bed mesh read in Spanish, German, French and Simplified Chinese. The care steps and their schedules, the calibration buttons and what the printer answered, and every note about a bed mesh (its tilt, curve and twist, how it differs from the mesh before it, the one next step and where each guide comes from) were English in every language. 137 more texts are translated, 8,308 in each language, and the check that every text is translated, refused or stale finds none in any of the four.
- Bed mesh notes are whole sentences. The notes were joined from English pieces, which no translation can replace as one text. A tilt now gives one line for front to back and one for left to right, a bump's place and its X and Y are two short lines, and a curve names its shape before the colon (Bowl, Dome, Saddle or Curve). The wording is the same, except that the front and back edges line now reads "sit ... above the middle" like the left and right one.
- The Digital twin sheet fits a phone. On a screen as narrow as a phone, a sheet with nothing to show beside its main part still kept an empty 240 px panel under it. On the Digital twin sheet that left the 3D picture with no height and, with the longer words of French, Spanish and German, cut the head buttons (T0 to T3, Bed, Chamber) off the bottom. The empty panel is gone, the 3D picture keeps at least 220 px and the sheet scrolls to the buttons. The text audit now reports 0 findings for the Printer and Maintenance screens at 1366 and 390 px, light and dark, in English and in all four languages.

Not done: nobody who speaks these languages has read them; the 12-hour clock times, a few state words that the printer sends ("docked", "active") and file names stay in English. The Digital twin sheet was checked in a desktop browser at phone width, not on a real phone.

**12 December 2026, Library folders, a sliced plate's cost and corrected time, Print on another U1, and a calmer colour checker setup.** Five changes.

- Sort the library into folders: Files, Library has a folder bar: All files, each folder you make and No folder. A file goes into a folder from its own panel, a folder can be renamed or deleted (its files stay in the library), and search covers every folder. Up to 100 folders with names of up to 40 characters; capitals never make a second folder. The files on disk keep their names and places, and the online demo plays the same folders.
- A sliced plate shows what it costs and how long it will really take. The Slicer's result lists the estimated cost (filament and electricity, from the prices you keep in Print cost) and, once the printer has three finished prints to compare, the estimate corrected by how that printer's own prints ran against theirs. The corrected time appears only once that printer has three finished prints to compare; a material with no price is counted at $20 a kilogram and the card says so.
- A bed temperature outside the guide's range is flagged before you slice. Snapmaker's range for the material on the textured PEI plate is checked against the plate's bed temperature, and the Slicer says which value is out of range and what the range is.
- Print on another U1. With more than one printer, the Slicer's menu lists the others (name and state); choosing one makes it the printer on screen and opens its Confirm Print for the sliced plate.
- The colour checker setup waits for you. The white and dark references wait for two steady readings in a row (26 seconds at most) and say why they refuse; a line at the top says "Next, step N", the window opens on the step you were at, and a Pico that has sent nothing for 12 seconds is named.

Checked with `tests/test_file_folders.py`, `test_slicer_estimates.py`, `test_colour_guide.py` and four browser checks against a stand-in printer and the demo data: `tools/folders-check.js`, `tools/folders-demo-check.js`, `tools/slicer-check.js` and `tools/colour-setup-check.js`. Nothing here ran on a real U1, a real Pico W or a second real printer; the corrected time and cost are checked against the stand-in's history. The 99 new texts are machine translated into all four languages.

**12 December 2026, all four languages checked in a browser, the first-run setup fits in every language, and the colour checker says why it refused a reference.** Four changes.

- Spanish, German, French and Simplified Chinese on every screen: the colour checker's readings (colour names such as "dark red" and "light grey", and the sentences that say whether the printer reports the same colour) and the Send to phone window are now translated; 8,079 texts in each language. A plural that picks its own word ("3 Tore") no longer swallows the space before the next piece of the line ("3 Tore · best run of 5"). The five sentences of the print check and the Match and Wrong colour chips of the Right colour loaded? card are translated, and a colour that is near the file's now reads "Close call" instead of the verb "Close" in every language. Every screen opens in English and in the pseudo language without a script error, and the text-fit check at 1366 and 390 px found nothing in any of the four languages once the Farm desk's Head heading stopped breaking in Spanish.
- The first-run setup fits in every language. The strip of nine step names ran over the title and the Skip button in French, German and Spanish on a laptop screen, and in English on a window about 1280 px wide. The strip now shows only the numbers and the current step's name when the names do not fit.
- The Printer screen's tool list and the times read in your language. The list of tools on the left of the Printer screen cut "Ventilateurs et lumière" and "Mantenimiento de cabezales" short in French and Spanish; it now grows to fit the longest name (and stays 172 px wide where every name fits). "3 h ago", "2 d ago", "T0 fed" and "Macro ran" were English in all four languages; they are translated, and each figure in the heating line ("Heating: head T0 177 of 220°") is its own text so it can be. The French sentence that offers to open what your other computer was showing now reads "Ton autre ordinateur était sur Imprimante".
- A refused white or dark reference says what to change. A reading that was too bright, too dark or still moving cannot be kept as the white or dark reference. The refusal now names that one cause and what to do about it (close the holder's lid, press Find the right brightness, hold still). After a reference is kept, a note says when the white reads under 10 % or over 85 % of the chip's range, or when the dark reading is more than 15 % as bright as the white (light is leaking in); the reference stays either way.

Checked with the tests and the browser checks named in `docs/translating.md`. The translations are machine made and no native speaker has read them. Nothing here ran on a real Pico W or a real U1.

**11 December 2026, Deja Vu1 in French and Simplified Chinese.** Settings, Appearance, Language now offers Français and 简体中文, and setup offers them on a first start. All 7,965 texts are translated in both, and the 653 texts added since German was made are now in German and Spanish too. French speaks to you as "tu", writes buttons as a verb ("Enregistrer") and keeps French spacing, with a no-break space before : ; ! ? so a mark doesn't start a line alone; long French words break at a syllable. Chinese uses Chinese punctuation, a space between Chinese and Latin words, and the Chinese font your computer already has (PingFang SC, Microsoft YaHei or Noto Sans CJK SC), so nothing is downloaded. Labels quoted inside sentences were checked against the labels themselves and made to match. A sentence built from two pieces side by side ("No live link to Printer A since 10:32") could cut a name in two when a translation put words between the pieces; the Chinese sentences keep them together now, a test checks every language for it, and German and Spanish now finish "…, and more" where it stayed English before. They are machine translated and no native speaker has read them yet. The checks that open the page in a browser (every screen in each language, the fit audit at 1366 and 390 px, the setup walk) have not run; the translation checks and the tests have. [What was checked](docs/translating.md#what-was-checked).

**11 December 2026, send a file to your phone with a QR code.** On a library file or a kept time-lapse, **Send to phone** makes a link that lasts ten minutes and shows it as a QR code. Your phone's camera opens it and the phone saves that one file. You can copy the link instead, see when the phone has opened it and press **Stop sharing** to end it at once. Only a browser on the computer running Deja Vu1 can make a link; the link opens that one file for any device on your network that has it, paired or not, and nothing else. No link is made with "only this computer" chosen, and an ended, stopped or unknown link all get the same plain answer. The key is not written to disk, to the console or to a log. Checked with 30 tests of the module and the server (expiry, the limit of twelve, a key that is not a key, a deleted file, a name that could break a header, a Range request, another device refused, the key kept out of the console) and in Chromium at 1366 and 390 px in light and dark, with a request made the way a phone would make it. It has not been opened from a real phone: the test computer had no network address, so the check told the server it has one. Listed in What leaves this computer and in `docs/security.md`.

**11 December 2026, the colour checker is easier to set up and shows what it sees in more places.** Four changes to the optional colour checker.

- A setup you can follow. The setup window opens with what the checker does and the four things you need. It then has seven steps that tick as each one works: print the holder, load the program and wire the sensor (the five wires are listed in the window), connect the Pico by Wi-Fi or USB, find the sensor and give it a head, test the channels, set the brightness, record the white and dark references, check a colour. `docs/colour-checker.md` follows the same seven steps, and its long test record now sits at the end. The empty card no longer promises a setup time that nobody has measured.
- A reading you can read. On the Filament screen each head with a reading shows its colour in words ("Looks dark orange") with its hex code and its age, and says whether the printer reports the same colour for that head: the same, close, or different with a reason to look at the spool and check the sensor is assigned to the right head. A head the printer reports no colour for says so.
- Use it where you work. **Use this colour for a new spool** fills the colour and a starting name in the spool form on the same screen, adds nothing until you press Add spool and sends nothing to the printer. On the Printer screen, pressing a spool in the 3D view shows a Colour checker line on its card. Confirm Print already showed the reading beside the file's colour.
- Dock status rings: the card says in one line that the rings are not built yet and that the WLED bridge can send the same colours to a WLED strip you already own, with a button to its setup.

Checked with the real firmware file as a stand-in Pico and a stand-in printer in Chromium, and with tests on hand-made readings. It has not run on a real Pico W, the holder has not been printed and no spool has been measured, so there is still no accuracy figure.

**11 December 2026, the 3D twin draws prints of any size, and the AI screen gets an AI settings card.** Three additions.

- Prints of any size in the twin. A file over 32 MB used to leave the twin with an outline and a reason. Deja Vu1 now reads a big file from the printer in small pieces in the background, never all at once, and the line under the model says how far it has got ("the printer's copy is 480 MB and is still being read (37 %)"). The page keeps asking until the layers are ready. A very long print is simplified: points are thinned first, then only every second, fourth or eighth layer is kept, and the line says "simplified because it is so long". A file the printer will not hand over, or one over 8 GiB, says why. Checked with generated multi-colour files and the stand-in printer: 250 MB read in 48 s with the program using 64 MB, 600 MB in 112 s, and a 21 MB file gives exactly the picture the whole-file read gives. Not run: a real U1 serving a file that large during a print.
- AI settings: the AI screen has one card for the choices about the AI itself. Print watch and making parts can each use their own connected AI and their own model, such as a cheaper one for the camera looks; a job left on "Same as chat" follows the AI in use, and a job whose AI is disconnected goes back to it. **Where hints show** has three levels: all of them, only the ones that explain a problem (Explain these checks, What first?, Explain the replies), or none. Buttons jump to How much it may do, How much it says and Print watch's settings. A saved value that is damaged now reads as the default instead of stopping the screen. Checked with a scripted model and two stand-in local AIs in Chromium at 1366 and 390 px; not run: a real second AI answering for a job.
- What the slicers' plugins need. `docs/engine-support.md` now records what was found on 11 December 2026: OrcaSlicer 2.5 has a Python plugin system with a permission prompt (and its own wiki says that is not a sandbox), Snapmaker Orca's release notes through V2.4.2 mention no plugins, and the licence question for a plugin that runs inside an AGPL-licensed slicer is stated with its sources. The export hand-off script keeps working in any slicer.

**11 December 2026, Confirm Print can print a colour on another head, shows where a file changes colour, names materials that bond weakly and warns about commands the printer does not know.** Four additions to the screen you see before a print starts.

- Print a colour on another head. When a head holds the wrong colour and another head holds the right one, each colour row has a "Prints on" list, and the fix list offers the swap that leaves fewer refusals. A sentence says which colour prints on which head, with a Put back button. The printer refuses the change during a print and gives its table back by itself when a print ends, fails or is cancelled, so a swap holds for the next print only; closing the dialog without printing puts the table back. The app asks the printer to change it and reads the table back before it says it worked. This follows Snapmaker's published firmware source and a stand-in printer. It has not run on a real U1.
- Where a file changes colour. Confirm Print says whether a file uses one colour, changes colour at a height (with the bands listed) or mixes colours within layers, and names a pause command (M600, M601 or PAUSE) with the layer before it. The layer slider on the Printer screen gets tick marks at each change and says "The colour changes here, to T2." It says what the file contains and makes no claim about what the printer does with a pause. Choosing colours by height in the Slicer is not built yet.
- Materials that bond weakly: when the plate mixes materials that Snapmaker's published bonding table for the U1 rates as bondable (weaker than strong), Confirm Print says so for each pair and passes on Snapmaker's note that Beam Interlocking in its slicer strengthens the joint. A strong pair, a material the table lacks and a plate of one material say nothing.
- Commands the printer does not know. Confirm Print compares the commands a file calls with the table the printer reports about itself. A printer skips a command it does not know with an "Unknown command" note and carries on, so whatever that command should have done does not happen. A missing command shows as a warning with its name and first line, never as a block, and a missing pause command says the print does not stop there. When the printer gives no list, or reports an error, the screen says it could not compare. Practice printers have no firmware to ask and say nothing. This has not been seen on a real U1.

**11 December 2026, What the printer said lately also lists updates waiting, a throttled processor, announcements and power devices.** A printer's Moonraker announces more than its status. Deja Vu1 now keeps six of those announcements in the Care card's list: **an update waiting** (read when the link comes up and whenever the printer's update manager checks again; a system package count above zero, new commits for a repository, or two known versions that differ), **an update's progress**, **the processor throttled** (told apart from throttling that only happened earlier since start-up), **announcements** from the printer's feeds with their link when it is a web address, and **a power device changing state**. An update waiting and a throttled processor also appear as a message when they first show. The same list is not announced again after a reconnect, and a restart of Deja Vu1 announces an update that is still waiting once more. Deja Vu1 doesn't install an update. A changed file list, process statistics, the job queue, webcams and the printer's request for a sudo password are not kept. Not run on a real U1: it may have no update manager, announcement feeds or power devices, and Moonraker says the throttled notification needs a Raspberry Pi tool, so a U1 may never send it; a printer that sends none shows nothing new.

**11 December 2026, the Printer screen's controls say why they are locked, keep the nozzle off the bed, hold heaters to the printer's own limits and suggest a bed temperature from Snapmaker's table.** While a print runs or is paused, a line in the Move card names what waits (homing, moving the head, extruding, head changes, feeding, turning the motors off, probing the bed and the printer's own buttons) and what still works; a paused print may still extrude, for a filament change. The printer's own buttons and Motors off are off during a print, and the server refuses a macro there too, because a macro's own text can move the head or change what is loaded. A hand move or a nozzle height nudge that would put the nozzle through the bed is refused with the room left (the printer's lowest Z plus 0.1 mm, raised by its Z offset), and a move down is refused when the printer has not said where the nozzle is. A heater target above the limit the printer's own configuration gives is refused, naming the limit. A second move, home, extrusion, head change, feed or macro waits while the first is still running on that printer. Under the bed temperature, the Temperatures sheet suggests the middle of Snapmaker's published range for the materials in the heads on the textured PEI plate, shows the range and the guide it comes from, and sets the bed only when you press **Set bed to X**. Materials the table does not cover, a plate other than the textured one and heads whose ranges do not overlap get no number. The preset warm-up buttons keep your own numbers, which can sit outside Snapmaker's range (the TPU preset's 50 °C bed is above its 30 to 35 °C). Not run on a real U1: the printer's own limits as the stand-in gives them, and how it answers a move that arrives while the head is moving. Also fixed: a vibration compensation run could keep a record with no selected shaper when the printer's replies reached Deja Vu1 after the command returned; it now waits for them and falls back to the printer's own stored lines.

**11 December 2026, a Calibrate sheet tunes a heater, runs the vibration compensation and keeps a dated copy of your head offsets.** The Printer screen has a new Calibrate button. Its sheet has four parts. **Heater tuning** runs the printer's own `PID_CALIBRATE` on a head or the bed at a target you choose, from 30 °C up to the lower of this app's limit and the heater's own maximum, shows the three numbers the printer prints and keeps each tuning with its date. **Vibration compensation** shows the input shaper the printer runs now, reads it again when you ask, and runs the printer's own `SHAPER_CALIBRATE` once you tick that the plate is clear. The printer homes, picks up its first head (T0) and shakes it along X and then Y, and the sheet keeps the type and frequency it ends with. **Head offsets** lists each head's X, Y and Z offset in millimetres as the printer reports them, keeps a dated copy on request and shows how far each head has moved since the last copy. The U1 runs its own offset calibration and its Dynamic Flow Calibration from the touchscreen, so the sheet quotes Snapmaker's guidance for when each is worth doing and where to tap, and does not start them. **Flow and pressure advance** shows each head's pressure advance and smooth time and opens the Slicer's calibration prints. A run cannot be stopped from Deja Vu1: the printer finishes it, and only Halt ends it early, after which the printer needs a firmware restart. The sheet says so before you start. While a run lasts, Deja Vu1 refuses every other printer control and every print start, except Halt and the firmware restart. It doesn't send `SAVE_CONFIG`; the sheet says whether the printer's own settings keep a new tuning by themselves. Deja Vu1 builds in no limit for a good or bad offset or tuning, because Snapmaker publishes none: the sheet reports millimetres and leaves the judgement to a test print. A button that cannot be used says why, and a printer that is not a U1 or does not list the command gets a sentence naming what is missing. The tool palette on the Printer screen now stops below the cards above it and scrolls on a short window, with slightly shorter buttons under 880 px of height, so ten buttons cannot cover the Discard button on a halted print's card. Checked on practice printers, on a stand-in Moonraker that prints the same lines and keeps the G-code it was sent, and in Chromium at 1366 px in light and dark and at 390 px. Not checked on a real U1: that its settings and objects carry the fields the sheet reads, the exact lines its two commands print and how long they take, whether it keeps the result across a restart, and the head offsets after a real offset calibration. The online demo shows recorded readings and refuses to start a run, saying that a run needs Deja Vu1 on your computer.

**10 December 2026, a Head care sheet keeps track of each head's tool changes, hours and cleaning.** The Printer screen has a new Head care button. Its sheet shows, for each of the U1's four heads, the printer's own count of tool changes, retries and errors, the print hours that head has run, and the two care jobs Snapmaker's maintenance guide for the U1's core parts describes: cleaning the pogo pins (every 4 to 6 months) and cleaning and greasing the steel pins and balls (quarterly). Deja Vu1 cannot see a pin, so you press **Done today** or **Done on another day** when you do a job, and the card then counts the days and the tool changes since, says when a job is due soon or overdue, and says where the interval comes from. A month is counted as 30 days. Snapmaker publishes no number of tool changes between jobs, so none is built in; you can type your own limit, and a job then shows as due soon at 80 percent of it and overdue at the limit. If the printer itself raises its toolhead maintenance message (code 0001-0523-0000-0037) the card quotes Snapmaker's sentence for it until every job has been recorded after that message; the message does not name a head, so it shows above all of them. Print hours go only to heads that a print's file names (the tools it calls up, or a weight for each filament slot); prints whose files do not say are counted apart and the card says how many. The 3D twin marks a head whose job is due with "care due soon" or "care overdue" on its tag, and on All printers the Farm desk has a Heads across your printers card that lists every printer's heads with the most tool changes first, each with its care and the day care was last recorded. Checked on practice printers, on a stand-in Moonraker that reports per-head counters and a history with and without head information, and in Chromium at 1366 px in light and dark and at 390 px. Not checked on a real U1: that its counters and history carry the fields the card reads in the way the stand-in does, how its counters behave across a firmware reset (the card says when a count went back), and which head the printer's own maintenance message refers to, if any. The online demo shows recorded counts and says that Done needs Deja Vu1 on your computer.

**10 December 2026, the Bed mesh card keeps every mesh with its date, says what shape the bed has, and measures it for you.** The card on the Printer screen now keeps each mesh the printer reports, up to 30 per printer, and under the map it says in plain sentences how far apart the lowest and highest points are, where on the bed they sit, and how much of the shape is a tilt, a bowl or dome, a twist, or bumps and dips. Each mesh is compared with the one before it: the smallest, largest and mean change, the standard deviation and where the bed changed most. The one thing to do comes only from sources that are published. Klipper's bed mesh guide says a printer that can probe its whole bed normally reaches a spread of one layer height or less, so the card asks for your layer height. Snapmaker's page on a severely tilted heated bed says to reinstall the plate. The card says nothing about heat changing the shape, because neither source does. **Measure the bed** runs on the server, so closing the page or a phone going to sleep does not stop it. You tick that the bed is clear, can ask for the bed to be heated first and settle for up to 30 minutes, and Deja Vu1 probes with the printer's own BED_MESH_CALIBRATE command, keeps the result and turns the heater off afterwards if it turned it on. Stop works until the probe begins; once the printer is probing it runs to the end, and Halt stops it at once but the printer then needs a firmware restart (the card says so before you start). The older Probe, Load and Clear buttons, and a print start, wait while a measure runs. A box paints the printer's mesh on the 3D twin's bed in the map's colours (paler, because of the twin's light), and a button beside it makes the twin's case see-through and looks from above. Checked on practice printers, on a stand-in Moonraker built around Klipper's `bed_mesh` object and in Chromium at 1366 px in light and dark and at 390 px, including a pixel check that the lowest corner of a mesh paints at the front left of the plate. Not checked on a real U1: a measure with the bed heated, how long its probe takes, and that the U1 numbers its rows from the front and its columns from the left as Klipper's documentation says (the map and the twin already assumed it). The online demo shows recorded meshes and says that measuring and keeping need Deja Vu1 on your computer.

**10 December 2026, the assistant keeps every version of a part you make and can set up the Slicer's plate for you.** Every model the assistant makes, scales, turns, mirrors or drills is now a version of a part, and an earlier version isn't replaced. The AI screen has a Parts card: pick a part and a version to see it in 3D, with its size, volume, weight if solid (volume times the density of the material you pick, labelled as an upper figure because a print uses less) and a check that the shell is closed, with the number of gaps, faces turned inside out or separate pieces named in words. Open in Slicer, Download, Rename, Forget (the files stay), Build on this version (the next change starts from an earlier one and nothing is deleted), Measure again for a file you edited elsewhere, and Ask for a change are on the card; any STL, 3MF or OBJ, from your library or from your computer, can start a part (a file added from your computer doesn't replace one you already have). The chat's model card says which version it made and what the check found, and offers See it in 3D and Open in Slicer. For the Slicer, the assistant can now send a plan: a card listing steps in plain words (put models on the plate, empty the plate, arrange, turn for the least support, change settings, slice, then open Confirm Print or add the G-code to the queue). Nothing happens until you press Run this in the Slicer; each step ticks as it is done, a step that fails stops the plan with its reason, Stop cancels a running slice, and the plan can't start a print, only open Confirm Print. A message you send from the Slicer carries what is on the plate. Also fixed: the Slicer's own Add to the queue button sent the wrong field and always failed; it now queues the G-code. What was checked: 65 new tests of the measuring, the version record, the routes, the plan's rules and a plan sent through the real chat loop, 53 checks of the Parts card and 35 of a plan run in Chromium at 1366 and 390 px, light and dark, against a stand-in engine and a stand-in local AI. Not checked: a real AI choosing these tools, the real slicing engine on a plan, and a real U1 (docs/ai-assistant.md).

**10 December 2026, Files shows what is on the printer, and you can rename, delete, download and print it from there.** Files has a fourth part, On the printer. It lists every G-code file the printer keeps in its own storage, as a list or a grid, with the picture the slicer left inside each file, the folder it sits in, its size and when it changed. Search finds part of a name or a folder, and Newest, Name and Biggest sort the list; the sort and the view stay as you left them. Choose files to download them, delete them or, for one file, rename it. Delete names the files, says the printer has no bin and starts on Keep them. A rename that picks a name the printer already holds is refused with the reason and replaces nothing. The file the printer is running or has paused shows Printing now, its box cannot be ticked, and Deja Vu1 doesn't ask the printer to rename or delete it; if the printer refuses anything it says so in words, and the older message that blamed the API key no longer appears for a file in use. Print copies the file into your Files and opens Confirm Print, so the checks run before the print starts; a copy doesn't replace a file you added yourself and is saved as `name-printer.gcode` when the name is taken. Print waits while any print runs. A practice printer keeps no files and the part says so, and with no printer it says that. The time-lapses a printer recorded stay in Printer, Camera and time-lapses, linked from the bottom of the part. Not built yet: sharing a file or a time-lapse to a phone by QR code for a short time. What was checked: 29 tests of the routes against a stand-in printer built from Moonraker's file manager and 70 checks in Chromium at 1366 and 390 px, light and dark. Nothing ran on a real U1, so how its firmware answers a rename, a delete and a request for a picture has not been seen (docs/testing.md).

**10 December 2026, the Slicer prints one object at a time in an order you set, and makes calibration towers.** The Slicer's toolbar has a Tune group with two new buttons. **Print order** has a switch for printing one object at a time, lists the plate's objects in print order with arrows to move each, and checks the two rules Snapmaker Orca applies (objects far enough apart, every object but the last low enough) on the plate, naming the object at fault. The numbers it checks against come from the engine's printer settings or from what you type, and typed numbers apply to the working profile only. **Calibration prints** makes a temperature, flow, pressure advance, retraction or ringing tower, adds Klipper's tuning command to the sliced file, checks that the printer lists the command, and turns what you read off the printed tower into a number you can keep in the head's filament numbers. A calibration slice uses its own settings for that slice only. The filament numbers gained pressure advance and retraction length. Checked with the stand-in engine and the demo printer: 39 and 16 new unit checks, 20 and 31 new browser checks, and the Slicer's existing 104. **Not run on the real engine, a real printer or a printed tower**, so the tower sizes and the engine's reaction to a typed clearance are unverified.

**9 December 2026, touch the printer in 3D, look at any layer, and see every printer's camera and spools on one wall.** Press a head, a spool, the bed or the chamber light in the Printer screen's 3D picture and a small card opens beside it with that part's readings and the controls that fit: heat a head or the bed, load filament, stop when it runs out, the chamber light and the fans. A control the printer would refuse is switched off and says why, for example while a print runs. Pressing a temperature tag now opens that card, where it used to open the Temperatures sheet. A quiet line under the picture says where what you see comes from (the printer's own position, the print file's timing, the last place a head was seen, a practice printer's simulation) and how old the last reading is. The Feed button no longer starts the picture's filament animation by itself: the picture waits for the printer's filament sensor to change, so it shows what the printer did and not what was asked of it. A layer slider appears under the picture once the print's layers are known. Drag it to see the print as it stood after any earlier layer; the words beside it give the layer, its height and the layer the printer is at, and Back to live (or the end of the slider) follows the printer again. Nothing is sent to the printer. The picture now also draws a print's supports and prime tower, which it left out before; inner walls and sparse infill stay out because they cannot be seen from outside. All printers has a Wall view next to Cards: each printer shows a still picture from its camera (one at a time, never the live stream, every 3 seconds while it prints and every 8 seconds otherwise, and only for printers on screen), its state and progress ring, and each head with the colour, name and material of the spool it holds, or "empty". A picture that stops arriving stays on screen, dimmed, with the printer's own words and its age. Pressing a printer's picture opens that printer. Four printers or more start as a wall; your choice of Cards or Wall and of Live pictures is remembered. Checked in Chromium on Linux with software graphics at 1366 and 390 px, light and dark, against practice printers and the Moonraker stand-in. Not checked on a real U1, and the new words show in English until the next translation round. A print file over 160 MB still shows the outline with the reason, as before.
**9 December 2026, Deja Vu1 in German.** Settings, Appearance, Language now offers Deutsch, and setup offers it on a first start. All 7,323 texts are translated, in the informal "du", with the common German printer words (Druckbett, Düse, Druckkopf, Referenzfahrt). Long compound words break at a syllable so they fit cards and phone screens, and button labels that ran long were shortened. Sentences that count things now read right in both languages: "1 setting changed" was left in English before, in Spanish too, because a sentence with one of something never matched its translation. A translation can now choose its own words for an English plural ending or for "it" and "them". Spanish also got the 546 texts added since 23 November. The German is machine translated and no native speaker has read it yet. The checks that open the page in a browser (every screen in German, the fit audit at 1366 and 390 px, the setup walk) have not run yet; the translation checks and the tests have.

**1 December 2026, you choose who can use Deja Vu1, and its pages run only their own scripts.** Settings has a new Security group. It lets in any device on your network (the default), this computer and paired devices, or only this computer, and the choice takes effect at once. "Only this computer" also turns paired devices away, hands no page to another device and closes the network port at the next start; phones, the Wi-Fi colour checker and Away from home stop working while it is on, and the card says so. Only the computer itself can let every device in again or choose "only this computer", so a lost phone cannot undo the lock. The card shows where Deja Vu1 can be reached, the paired devices with their browser, address and when each was last seen, a list of what other devices asked for lately and what was turned away (a command, a web page from another site, a name the dashboard does not answer to), Unpair all, a restart button when the port needs one, and what protects it and what does not. The old on/off checkbox under Paired devices is gone; a copy that had it on starts with "paired devices". Pages now carry a Content-Security-Policy that lets scripts run only from Deja Vu1's own files, and a Permissions-Policy that switches off the browser powers it doesn't ask for. The page has no inline handler or inline script, so four small handlers moved into one listener, and a plugin's pane is now its own page with its own policy, because a frame built from text inherits the page's policy and the pane's script would have been refused. A request the browser labels cross-site is refused even when its Origin is missing. `docs/security.md` is the new threat model: what Deja Vu1 exposes, who can reach it, what each protection stops, what does not, and how to run each check. The audit fixed these: a backup carried paired-device keys and restoring an old one could bring back a device you had unpaired (they are left out of backups now and dropped from older ones when restored); a paired device could switch the lock off for everyone; there was no limit on simultaneous connections (it is 256); a 3MF colour-swap plan was parsed without refusing XML declarations, the one reader that skipped that check; a notification address was opened without checking that it was http or https; and a file named like a Windows device (`CON.stl`, `NUL.gcode`) was accepted (it gets a trailing `_`). One bug that is not about security turned up while testing the card: pressing text inside a row of a scrolled Settings group moved the screen under the pointer and lost the click, because a handler written for the keyboard centred the whole scroll area; it now acts only for keyboard focus. Verified on Linux: `tests/test_security.py` (64 tests against the real server, with a Host label standing in for another device), `node tools/csp-check.js` (all 20 places and every part of every screen open in Chromium at 1366 and 390 px with the policy enforced, a plugin pane runs, and an inline script and an inline handler written into the page are both refused), `node tools/security-check.js` (the card in light, dark and at phone width, including a real mouse press), `python3 tools/security-audit.py` (116 GET routes asked twice, the second round changes no file), planted tokens that appear in no answer and no backup, and a Bandit scan that reports nothing at medium or high severity after two fixes and twelve documented exceptions. Not built: a limit on how often commands can arrive, a scan of uploaded G-code for commands that change firmware settings, and an update signature check. Not run on Windows, macOS, a real printer or a real second device; the pages hosted on Cloudflare do not carry the new headers.

**29 November 2026, Settings lists everything that can leave your computer, and a test keeps the list true.** Settings, Help has a new card, What leaves this computer. It says first that Deja Vu1 sends no usage counts, no analytics and no crash reports and needs no account, then lists each connection with where it goes, when it happens, what is sent and how to stop it: checking for a new version (off until you turn on automatic checks), installing the slicing engine, an error code's guide, the AI you connect, alerts to your phone, a model link you paste, Away from home, the links you click, and on your own network your printer and its camera, Home Assistant, WLED and Spoolman, and finding a printer. A Print watch alert can carry the camera picture the AI judged, and the list says so. The same list is the new page docs/privacy.md and a section of the README. A new test reads the code and fails when a backend module opens a connection, or a web address appears in the backend or in a script, that the list does not name, when a script fetches from another site or a page loads something from a CDN, and when Tester mode could reach out. Checked: the list was written from reading each module, and the card, the document and the test share one file, frontend/privacy.json; the card was looked at at 1366 and 390 px in light and dark. Not checked: no network traffic was captured while Deja Vu1 ran, so the list says what the code does, and a connection the test cannot see (a program Deja Vu1 starts, such as Tailscale) is on the list by hand. The card's texts are not in the translation catalogue and show in English.

**29 November 2026, Files opens on your projects, from every slicer, and Open sets them up for the U1.** Files now opens on Projects: your own files and, after you say yes once, the recent projects of Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer on your computer, newest first. Each row says which slicer made the project, how many plates it has, its colours and how many heads they need, and the time and weight stored in a project that was sliced (a project that wasn't sliced shows none). You can search by name, slicer or material, sort, filter by slicer and switch between List and Grid. Open puts a project on the Slicer's plate. One made for another printer (MakerWorld, Bambu Studio, Printables, PrusaSlicer, Elegoo, Creality and the other OrcaSlicer-family slicers) is set up for the U1 as it opens, with its plates and painted colours kept and more than four colours fitted onto the four heads, and a short list in words says what did not carry over. The separate converter step is no longer needed for the usual case; the converter stays in the Library part. A project you save again in its slicer shows as changed, and Open new version brings it in beside the earlier copy, which stays in Files. Open in my slicer and Show in folder start this computer's own .3mf program and file manager. Files has three parts now: Projects, Library and Queue, and the toolbar has Photo to print. Deja Vu1 only reads a slicer's list of recent projects, doesn't change a slicer's folder, and does not read any of them until you answer the question. The repository also has issue forms for a bug, an idea and a report from your printer, and a pull request template. Checked: the list, the permission, Open and the conversion of a sample project from each source run in the suite and in a browser (1366 and 390 px, light and dark) against stand-in slicer folders. Not checked: a real install of each slicer, the Windows and macOS ways of starting a program, and opening a converted project in Snapmaker Orca itself. The translations of the new texts are still to come, so they show in English.

**29 November 2026, the colours panel is readable in dark mode.** In Files, the head cards and the filament rows of Colours on the U1's heads kept their pale light-mode backgrounds in dark mode, so the light text on them was nearly unreadable (contrast 1.1 and 2.5 against the 4.5 that body text needs). They use the dark theme's raised surface now, and the hatched marker for a head with nothing on it shows. The panel's browser check runs in dark as well and measures the contrast from the rendered colours: it fails on the old styles and reads 9.4 and 13.8 on the new ones.\n\n**29 November 2026, see what it costs when colours share a head.** In Files, the colours panel of a project that uses more colours than the U1 has heads now says so ("5 colours are used and the U1 has 4 heads") and, under the heads, lists each colour that has to print as another one with how different the two look: a barely visible, a visible or a big difference, each with a coloured dot. The lines change as soon as you pick another head for a colour, and Group alike colours brings the suggested grouping back. The warnings the converter writes into its report use the same words. The head prints the colour painted most, so the line names that filament by number. The three levels are Deja Vu1's own bands on the OKLab colour distance; no standard defines them. Checked with 7 new unit tests, a route test, and a Chromium check at 1366 and 390 px (`tools/colour-plan-check.js`), and on the online demo's five-colour sample. Splitting a model into jobs of four colours and pausing for a hand swap are not built yet.

**29 November 2026, the colour checker's setup window keeps working after it is closed and opened again.** A dialog's close event arrives after the dialog has closed, so a window opened again at once could receive the old window's close and lose its two-second refresh. Then Turn it on stayed on "Turning on..." because nothing asked the server again. The setup window now ignores a late close event, and it also looks at the sensors the moment the module list is read again, so Turn it on clears in under half a second instead of waiting for the next refresh. The phone QR sheet, the time-lapse video player, plugin panes and the print replay had the same late close event and now ignore it too, and a test reads every dialog's close handler. Found by running the setup check's Settings and first-run steps in one browser session: 1 of 6 runs passed before the fix and 18 of 18 after. The cause was the page's own timer: the server and the network answered every request. Not run on a real Pico W.

**27 November 2026, the colour checker setup is easy to find.** The Set up the colour checker button was hidden unless the module was on and a real printer was selected, and it sat inside the Filament screen's Right colour loaded? card. It is now a blue button in the toolbar of Maintenance, Filament, a button on the card that shows with the module off and with demo data on, a Set up button on the Right colour loaded? row in Settings, Optional extras, and an entry in the search bar (Ctrl+K, colour checker). All four open the same window, which says what is missing and turns the module on. The guide starts with where to find it. Checked: a browser run in Chromium at 1366 px opens the window from each of the four places with the module off. Not checked: a phone-width layout of the new toolbar button, a real Pico W, a real router, or any spool.

**27 November 2026, an easier first run of the colour checker.** The setup window says at its top when Right colour loaded? is switched off and turns it on with one press. It offers up to three of this computer's addresses, because a VPN or a virtual adapter can list a wrong one first and the Pico tries them in turn, and it no longer complains about an address or a printer before the app has answered. A Copy the report button under step 2 gathers what Deja Vu1 and the Pico say, with no Wi-Fi name, password or pairing code, so a problem can be sent in one message. The Pico firmware (1.0.1) reports an unexpected failure and carries on, starts again after five in a row, says when another program answers at the address, and times its loops in whole milliseconds. The guide gained Before you start, a firewall section (a Wi-Fi that Windows calls Public, a `netsh` rule, a phone test) and a table of what each console line means. Checked: the firmware file under MicroPython 1.22.1 against the real server; its calls into CircuitPython 10.3.2 and the AS7341 library 1.2.27 compared with their source; a stand-in Pico at this computer's network address with the device lock off and on (pairing, an unplug and replug, a wrong code); the setup window in Chromium at 1366 and 390 px. Not checked: a real Pico W, a real router or firewall, the AS7341 through this firmware, Chrome on Windows 11, a printed holder, or any spool. No accuracy figure exists.

**25 November 2026, set up the colour checker over Wi-Fi.** The Right colour loaded? card has a Set up the colour checker window. A Pico W with a Waveshare AS7341 sensor, powered from a USB wall charger beside the printer, sends its readings over your home Wi-Fi to Deja Vu1, or down a USB cable to a page in Chrome or Edge. The window takes your Wi-Fi name and password (they never reach Deja Vu1's server) and hands them to the Pico four ways: a settings.toml download, the lines on the clipboard, over the USB cable, or typed by hand. It lists a Pico it has heard so you pick its head, tests the eight channels, finds the brightness, records the white and dark references and shows the measured colour. A white reference now belongs to the gain and light it was recorded at, and a sample taken at other settings shows no colour and says why. The Pico's own LED blinks to say what is wrong (not on the Wi-Fi, cannot reach Deja Vu1, refused, sensor not answering). `tools/colour-holder.py` makes four STL files for a black holder and a Pico cradle, and the Bench test part records spools whose colour you know for `tools/colour-bench.py`, which quotes no rate from fewer than 10 spools. Checked with the real firmware file running against stand-in hardware and a model of the sensor, the real server over real sockets, and Chromium on Linux at 1366 and 390 px with a fake USB port. Not checked: a real Pico W, a real router, the AS7341, Chrome on Windows 11, a printed holder, or any spool. No accuracy figure exists. [The guide](docs/colour-checker.md)

**25 November 2026, the Slicer cuts models.** Select a model in the Slicer and press C, or the Cut button, to cut it with a plane. Choose a flat, front or side plane, set its height with the slider or in millimetres and tilt it up to 89° about either axis that lies in it. The 3D view shows the plane and a yellow line where it goes through the model. For each part choose Keep or Remove, and whether its flat cut face goes on the plate. Cut makes each kept part an object of its own, closes the cut face (round a hollow inside the model too) and selects the parts; Ctrl+Z puts the whole model back. A plane that misses the model says so and Cut stays off. Split into parts did not work for slicing before: every piece went to the engine as the whole original model. Deja Vu1 now saves each cut or split part to Files as its own STL (`cut-<code>.stl`) before it slices or saves the plate, so the engine slices what is on the plate. Such parts lose the colours painted in a 3MF, and the Slicer says so. A hidden copy of a file that is also shown no longer prints. Ctrl+S, or the download button beside Slice plate, saves the plate as a 3MF project that the Slicer reads back. Checked: 23 geometry checks (every part closed and the volumes adding up across 1,800 random cuts of a sphere, a donut and a star block; 0.19 s for a 489,000-triangle model), 35 plate-model checks, and the Slicer's 104 browser checks in Chromium with the stand-in engine, which include that the server holds each part's cut shape and that a sliced plate names the two cut files and not the model. Not checked: a cut plate on the real slicing engine (it could not be downloaded where this was built) or on a real U1; pins to join cut parts again, dragging the plane in the 3D view and painted colours in cut parts are not built.

**25 November 2026, the version history speaks your language.** Settings, Version and updates was the one screen whose own words were left out of the translation list, so its version history, its update messages and its repair and stop wording stayed in English however the app was set. Those words are now listed and translated, and four sentences that were built from pieces (the download count, the restart message, the number of slices stopped and the tour button) are each one whole sentence now, so they read properly in every language. 70.4 per cent of the words on screen are reached by the catalogue, up from 63.3 per cent. Checked with the translation walk over 19 screens in English and a test language, 107 tests for translations, versions and updates, and the screen itself in Spanish on a computer and a phone. The Spanish is machine translated and no Spanish speaker has read it yet.

**25 November 2026, see how well each head fits a colour.** In Files, the colours panel of a multi-colour project now says under each colour how well the chosen head's loaded spool fits it: a close colour, a similar shade to check, or a different colour, with the head that is closer or a note to load the colour first, and whether the head holds another material. When the colour checker has a fresh, calibrated reading of a head, Match the printer's heads uses that measured colour instead of the one the printer reports, and the panel says which it used. Checked with tests that stand in for the printer and the colour checker, and in the browser at computer and phone sizes; the colour checker itself is not built yet, so no measured colour has come from a real one. The new words have machine-translated Spanish that no Spanish speaker has read yet.

**25 November 2026, search and sort your files.** Files has a search box (name, material, or the designer and site
a model came from) and a sort that the device remembers: newest first, last used first, by name or longest print
first. A model under 10 mm across is tagged May be in inches, with the Slicer's Scale × 25.4 named on its panel, and a
3MF project with several plates says how many. Checked in Chromium on Linux at 1366 and 390 px; print time and
filament inside a sliced 3MF are not read yet.

**25 November 2026, find a model and bring it straight in.** Models has a search box: one search opens a new tab with results from the sites you star (MakerWorld, Printables and Thingiverse to start, with Cults, MyMiniFactory, Thangs, Yeggi and GrabCAD a press away), each site's tile searches only that site, and your last six searches are listed. Snapmaker's wiki, forum and store are there too. Under Bring it in, switch on Watch my Downloads: each new 3MF, STL, OBJ or zip you download is offered on any screen within about two seconds, to open on a Slicer plate or keep in Files. The folder is only read, only the computer running Deja Vu1 can switch it on, and nothing watches while the page is closed. You can also paste a link to a model file (public `https://` sites only, up to 64 MB). Every model brought in shows where it came from under its name in Files: the site and page, and the designer, title and licence when the 3MF says them. Checked with the tests and in the browser at computer and phone sizes; the download address Windows records and a real model site's download were not tried.

**25 November 2026, plugins: add your own house rules, buttons and panes, each allowed only what you tick.** Settings has a Plugins card. Add a plugin folder there and it starts switched off and allowed nothing: its card lists what it asks for (see the printer, send it G-code, see or save your files, reach the internet) and you tick what you agree to. A plugin can refuse or warn about a print in Confirm Print (the example refuses PETG on the smooth plate and warns before a print of more than 12 hours), add buttons that send a few G-code lines, offer those buttons as a Then in Workshop, Automations, and open a small pane of its own. The pane runs sealed off from the rest of Deja Vu1 and reaches it through one checked call; a pane that throws an error or stops answering is closed and its plugin switched off. Until you press Allow the real printer, everything a plugin sends goes to a practice printer and its card lists what it sent. Start with every plugin off is always on the card, `?safe=1` does the same, and Deja Vu1 offers it by itself after a page froze with a pane open. Print cost is now a built-in plugin with the same switch as before. The guide is `docs/plugins.md`, with a full example in `docs/plugins/house-rules`. Checked with the tests and in the browser on a computer and a phone-sized window; no plugin has run against a real U1 yet.

**25 November 2026, choose which AI watches your prints and how much it says.** With two or more AIs connected, Print watch's Customize has Which AI looks: it can be another connected AI than the one you chat with, for example a cheaper one for the many looks a long print takes. If that AI is later removed, the watch goes back to the one in use. The AI screen has How much it says (Short, Normal or Detailed), which sets how long its chat replies are. Tested with stand-in AIs and in Chromium at 1366 and 390 px in English and Spanish; not tried with two real paid services.

**25 November 2026, a ChatGPT sign-in that says what happened.** When Sign in with ChatGPT or your plan says no, the AI screen now names the reason: plan use not allowed on the approval page, with a Try again and allow plan use button; a plan, workspace or setting that doesn't let apps use it, where signing in again won't help; the plan's allowance for apps used up; a sign-in code that ran out or was already used; ChatGPT's sign-in busy or refusing; or a network that blocks OpenAI. When port 1455 is taken by another program, the screen says the sign-in comes back on another port. Checked against a stand-in for OpenAI's sign-in and API with each refusal recorded; not checked against OpenAI itself, and whether a free ChatGPT plan works this way is still not known. The new words on the AI screen have machine-translated Spanish that no Spanish speaker has read yet.

**25 November 2026, print watch follows your rules and learns from your marks.** On the AI screen, Print watch now rates each look as nothing wrong, a cosmetic flaw, a fixable problem, a failing print or a crash risk, and says why in two or three sentences with how sure it is. Under Customize you choose what it does about each kind: note it, send an alert, pause and ask you, or let the AI decide, in which case it says why it chose what it did. A pause still goes through the Pause button's checks, happens only while printing and, with Look twice before pausing, only once a second picture agrees; print watch doesn't cancel or start a print. It also takes one look near the end of a print. Recent looks keeps the last 30 looks on your computer with the picture each one studied. Mark a look Correct or Wrong, or Ignore things like this, and your last ten marks go with the next looks as examples. Try it on a recorded time-lapse takes frames from a video in your browser and has your AI judge them with your rules, pausing and sending nothing, so you can see what it would have done. The earlier Pause a clear failure and Send me an alert switches carry over into the new rules. Checked with tests against a stand-in printer and a scripted AI, and in Chromium at 1366 and 390 pixels wide, with frames taken from a real video. An alert from print watch now carries the picture it studied on ntfy.sh, Discord and Telegram (Add the picture to alerts, on unless you turn it off; an alert held for quiet hours goes later with its words only). Not checked with a real AI judging a real U1's camera, and the pictures were checked against stand-ins of the three services, not the services themselves. The new words have machine-translated Spanish that no Spanish speaker has read yet.

**25 November 2026, replay an ended print on the 3D twin.** Printer › Prints has Replay on each ended G-code print, and the history line in Files has Replay the last print. The window opens close on the print as the twin draws it from the file's own G-code, layer by layer, with the whole printer a press away. Under it are the layer, the time in, the bed's and the working head's temperatures at that layer, a chart of the temperatures with a mark at each AI watch note and pause and at the end, and the time-lapse frame of that moment when one was taken. Play runs the print forward, the bar scrubs to any layer, and Jump to where it went wrong goes to the first note or pause before a failure. While a print runs, Deja Vu1 now keeps a light trace of it on your computer: a point each layer and every 30 seconds, thinned on a long print so it stays a few hundred kilobytes at most, carried on after a restart and deleted with its print. Prints from before this version replay their layers without the readings, and a print whose file has left Files says its layers can't be drawn; nothing is filled in. Checked with the stand-in printer and demo prints given a trace, at 1366 and 390 pixels wide, light and dark. Not checked on a real U1. The new words have machine-translated Spanish that no Spanish speaker has read yet.

**25 November 2026, Deja Vu1 remembers the files you printed.** A file that comes back now carries its history. Files, under the file's name, Confirm Print, at the top, and the Slicer, in its status line, say how often it printed before and how the last time ended, on which day and printer; a print that failed or was stopped also says the layer it stopped at and what the AI watch or the printer said. A file is known again by a fingerprint of its contents worked out on your computer, so a renamed copy counts, and a model counts with the G-code sliced from it. When the file once finished, Print it like the time it worked opens Confirm Print on the G-code of that print, which checks it as usual and lists each head that now holds another material, colour or roll; a head is compared only where both prints report it, so nothing is guessed. Show that print opens Printer › Prints with only the prints behind the line. Prints also has What your prints say: how much longer or shorter a printer runs than its estimates, how often each material finished, how much filament prints use against their files' plans and how many failed prints stopped in the first three layers, each shown once three or more prints back it and each opening the prints behind it. The record now keeps the layer a print ended on and up to five notes from the AI watch, which the print's page shows. The AI watch's first-layer check now sees the layer the printer reports; before, it never fired on a U1. Checked with a stand-in printer and the demo data at 1366 and 390 pixels wide, light and dark. Not checked on a real U1. The new words have machine-translated Spanish that no Spanish speaker has read yet.

**24 November 2026, Deja Vu1 runs only while you use it, uses the Snapmaker Orca you already have, and opens faster.** Deja Vu1 no longer starts with the computer: the Settings switch is gone, and a start-up entry from an older version is taken away the next time Deja Vu1 starts (Windows, macOS and Linux). Started from a launcher, it stops on its own 5 minutes after its last page closes, so no Python is left running; a running print, a slice, a time-lapse being copied, an update or an engine install keeps it going until that ends. With no page open it reads the printer every 2 seconds instead of 4 times a second, and the search for a printer that moved to a new address waits until a page is open. When Snapmaker Orca is already on the computer, setup and the Slicer use that copy and say so, instead of offering to download it again. The double-click launchers check for Python 3.8 or newer and say what to do when it is missing; on Windows, the launcher offers to install Python 3.12 with winget, Windows' own installer, after you press Y. A phone or tablet on the home network now gets the dashboard's files compressed, about 1.2 MB on a first visit instead of about 3.1 MB, and a browser on the same computer gets them as they are, which measured faster there. Keeping a connection open made each request on the same computer wait for the network's small-packet delay; that delay is off now. [How Deja Vu1 runs](docs/how-it-runs.md) says what it needs from your computer, what runs and when, and when it stops. Checked on Linux: the timings, memory and processor figures in that page, the tests for each change and the setup walk. Not checked: the Windows launcher and winget were not run on Windows, the places a Windows or macOS Snapmaker Orca install is looked for come from its documentation, and no fix has run on a real U1 yet.

**24 November 2026, one path through the app: from a model to a print and back, a camera window you control, and every print on record.** Each screen now leads to the next one. Confirm Print offers a way out for each reason it holds a print (open the model in the Slicer, see what each head has loaded, record a nozzle swap, go to the bed check, or add the file to the queue while another print runs), and each one takes you to its spot. A print that starts opens the Printer page. When it ends, its summary leads to the print's record, a second print of the same file and the next file in the queue; the queue doesn't start a print by itself. One Activity button in the top bar lists the long jobs (a slice, an upload, a print starting, a download), each one press from its place. Printer › Prints keeps every print on this computer, day by day and searchable, with the picture at the end, the time it took against the estimate, filament per head, notes, the time-lapse, Reprint and Open in Slicer. Time-lapses play inside Deja Vu1 with play and pause, a scrub bar, frame steps, speed and full screen, and stop at the end unless you turn Loop on. The arrow on any camera view opens one camera window you can move, resize, zoom into, pin over every screen, show full screen or save a picture from; the other camera views wait while it is open, so the printer sends one stream. Setup now looks for the printer as soon as its step opens, says that the U1 joins 2.4 GHz Wi-Fi only when none is found, installs the slicing engine, offers your own AI as optional, and opens the sample 3DBenchy in the Slicer at the end. After an update, Show me what's new walks through every spot that changed and puts you back on the screen, part and scroll position where you started. The page also opens a new live connection when it has heard nothing from Deja Vu1 for 50 seconds, so a dropped link no longer leaves the readings frozen. Checked with a stand-in printer at 1366 and 390 pixels wide. Not checked on a real U1. The camera window has no share button yet, and the new words have machine-translated Spanish that no Spanish speaker has read yet.

**23 November 2026, Deja Vu1 has run on a real U1, and what that run found is fixed.** On 22 November 2026 Deja Vu1 0.20.37 on Windows 11 ran against a real Snapmaker U1 (stock firmware 2.1.2): it connected, homed, moved, heated, tool-changed, sliced with the real engine and printed a two-colour file to the end (80 of 80 layers), paused, resumed, skipped an object, cancelled and pressed Halt; [docs/testing.md](docs/testing.md) has the dated record and the README no longer says the app is untested on a U1. What it found and what changed: after Halt and a firmware restart the U1 kept the halted print and restarted it by itself ten minutes later. Deja Vu1 now reads the printer's saved-print flag, shows "The printer still holds a halted print" with a Discard button that asks twice, lists it under Needs you and holds Confirm Print until you decide. Confirm Print asks you to tick that you looked at the bed and it is clear after a print ended, and draws where the leftover part sits on the plate map. The printer's own "detected dirty bed" pause says "Take what is on the bed off, then press Resume". "What does this mean?" on an error opens the explanation and no longer the This print panel. Time-lapse takes a frame every 90 seconds as well as every few layers, so a long print is not left with one frame, and says so when the camera keeps sending the same picture. The assistant says nothing happens until you approve a step, and offers your other connected AIs and a Retry when the saved one fails. The Slicer refreshes by itself after the engine installs, and Slice plate is off with the reason beside it for a model larger than the U1. The slicing engine runs at lower priority so the dashboard keeps answering while it works. A command the printer refuses comes back as a 409 (a printer that cannot be reached stays 502), the raw JSON text after Halt is a sentence, Resume shows "heating" while it heats, and buttons are at least 36 px high on a touch screen. The engine table lists Snapmaker Orca 01.10.01.50 on Windows as run. Not fixed and not reproduced here: the dashboard stopping for seconds under load and the head position lagging the printer (2 ms idle and 90 to 140 ms under load against the stand-in printer; a Windows localhost delay is a possibility that is written down, not confirmed), the Printer screen half drawn after switching looks, and the exact text of the Halt error. The saved-print flag is named from the firmware's published source; no real U1 has been run with the fix. Checked: the full suite of 2,030 tests on Python 3.13 in 29 minutes (one failure, the tester walk's count of setup steps, fixed and rerun: it passed); browser checks of each fix against a stand-in Moonraker printer in Chromium (`tools/livefix-check.js`, 32 checks), the error-code window and the whole browser walk after a click-handling fault they found in the first version of the explain-button fix, and the text audit.

**23 November 2026, Deja Vu1 in Spanish, with a language step in setup.** The first start now opens with Language: English or Español (Spanish). A Spanish browser sees Spanish highlighted and nothing changes until you press it. Pressing it reloads the page in Spanish and setup goes on there; Continue keeps English. Settings, Appearance, Language lists both. All 6,278 texts on screen have a Spanish version, with the screen names Confirmar impresión, Requiere tu atención, Imprimir un archivo, Precalentar, Empezar de nuevo and Preguntar used the same way everywhere. The Spanish is machine translated and no native speaker has read it, so expect word choices a Spanish speaker would change; the release notes, the product page and the documents stay English, and so do the words a printer reports about itself ("docked", "active") and printer and file names. Choosing a language in Settings never reloaded the page when the address ended in #/place, which it always does after the first click; it reloads now. Sixteen sentences that were built from a bare English word ("1 maintenance task overdue", "It was cancelled", "were left out", a nozzle or hotend swap) are whole sentences per case, so a translation can reorder them, and the Readings table's Head heading no longer breaks into pieces at phone width. Checked in Chromium on Linux with demo data: 6,278 of 6,278 texts pass the placeholder, tag, link and kept-name checks; all 19 screens and every part of them open the same cards in English and pseudo with no script error; the text audit with Spanish on 90 screens at 1366 and 390 px found one fault, fixed, and then none; setup has 30 checks, 11 on the Language step. Not checked: a native speaker's reading, a phone, searching the command bar in Spanish, a real printer with the app in Spanish. [Translating Deja Vu1](docs/translating.md).

**22 November 2026, a language list in Settings and the machinery to translate Deja Vu1.** Settings, Look & layout, Appearance has a Language list. It shows English and every language whose translation is installed. None is installed yet: the first round of translation has not been made, so the list holds English only. When a language is installed, choosing it reloads the page in that language, dates and times follow it, and a text without a translation stays English. Behind the list: `frontend/strings/en.json` holds the 6,231 texts on screen (the page, its scripts and the sentences the server writes for Confirm Print, maintenance, slicing, the engine install and the queue), each under a short key made from the words, so a changed text becomes a missing one and a removed text drops out. `python3 tools/i18n.py extract` writes the list, `status` says what each of 20 languages lacks and how many merges have passed since the last round, `todo` hands a translator the missing texts, and `merge` stores an answer only when its placeholders, tags, code, links and kept names came back unchanged, and `review` shows what a reviewer should read first. Four places in the app looked at their own English words to decide what to do (the Settings groups, the help buttons beside card titles, the command bar's search targets, the Farm and Maintenance anchors) and now work in any language, and the 3D printer's tags no longer rebuild every frame when the words on screen differ from the ones the code drew. `?lang=pseudo` shows every listed text accented and about a third longer, which is how missing texts and labels that no longer fit are found. Checked in Chromium on Linux with demo data, with the pseudo language and a two-text German stand-in: 25 loader scenarios; all 19 screens and every part of them open the same cards, headings and help buttons in English and in pseudo (putting the old English-only lookup back made 17 screens differ); the text audit with longer words ran on 270 screens at three widths, light and dark, and one run reported 10 findings on the 3D printer's sheet at 1024 px while four other browser runs shared the computer, while the same screens run alone found nothing; 67 percent of the visible words on those screens come from the list, and the rest are figures, file and printer names, release notes and sentences the code builds in pieces. Not checked: a real translation, a native speaker's reading, a phone, a right-to-left language (Arabic and Hebrew wait for a mirrored layout), the product page, which stays English. [How a round of translation runs](docs/translating.md).

**22 November 2026, 3MF projects slice: stray points, projects from other slicers and the engine's version check.** A slice could end with "Nothing to slice" while the model sat well inside the plate on screen. The real Snapmaker Orca engine (the v2.4.1 Linux release) reproduced three refusals, and each one slices now. A 3MF file can store a point that no triangle uses. The engine measures every stored point when it checks that a model fits, so one stray point outside the plate made it refuse the whole plate, at any height and even under the bed. Deja Vu1 now leaves unused points out of the temporary copy it hands the engine, and your library file stays as it was. Projects saved by Bambu Studio, Orca and Snapmaker Orca describe a model through a container object, and the engine read a plate built from one as empty. The plate now points at the model's parts, with their positions combined. The engine also refused a project that its own window had saved ("Unsupported 3MF version": the file says 2.4.0.1 and the engine is build 01.10.01.50). Deja Vu1 now tries once more with the engine's own `--allow-newer-file` switch after that refusal, and keeps the first message if the engine has no such switch. When the engine still finds no model inside the plate, the message names the object and says how far it reaches past which edge, or how tall it is against the printer's limit. It no longer tells you to add a model to a plate that has one, and it no longer quotes the "Unable to create exclude triangles" line that every U1 slice prints. Fifteen more of the engine's error codes have words and next steps. The v2.4.1 release calls itself 2.4.1 in its settings file and 01.10.01.50 in its help text, so a Windows engine of that release is no longer shown as a different build from the one tested on Linux. Checked with the real engine on Linux: the three refusals, then slices of the repaired files, a model rotated and scaled, one object on each of three heads, an OBJ, a 3MF the engine exported (as a plate source and on its own) and an STL on its own; 1951 tests pass. Not checked: Windows and macOS engine runs. The model from the Windows tester's report was not available, so which of these causes produced that report is not confirmed.

**22 November 2026, the Slicer: models slice again, the controls are Snapmaker Orca's, and each head gets its own filament.** The first run of the real Snapmaker Orca engine (the v2.4.1 Linux release the Engine button downloads) found a fault in Deja Vu1. A plate stored every triangle with three private corners, so the engine saw a surface in loose pieces and refused the 3DBenchy, a gear and a vase with "empty layer" (exit code -100). Corners that meet are now shared, and all of them slice. The mouse and keys follow Orca's own list: the left button turns the view round the selected model at 0.8° a pixel, the right button pans so what was under the pointer follows it, the wheel zooms a tenth a notch toward the pointer, Ctrl+0 to 6 give the default, top, bottom, front, rear, left and right views (the six flat ones through a flat lens), 1 to 4 choose the head, A arranges, Q orients, arrows move 10 mm, Ctrl+C, X, V, K and D copy, cut, paste, clone and delete all, Shift and a drag select with a box, Ctrl+R slices, Ctrl+G saves the G-code and Ctrl+Shift+G prints. Press ? for every key. The camera button offers Orca's four camera options. In the Preview the arrows move the layer and move sliders and L shows one layer. Press a head to choose its filament: what the printer reports, your own spools, the material, one of the engine's filaments for the U1 (34 of them), a colour, and eleven temperature, flow and cooling numbers shown beside the filament's own. A line under the heads says where one differs from the printer, and Sync names what it read. Save keeps the print settings, the speed and each head's filament choice under a name; the sets can be renamed, exported to a file and imported. The Preview's layer numbers equal the engine's (a 48 mm model showed 242 layers and now shows 240). Camera and keys were read from Orca's v2.4.1 source and measured in Chromium (`tools/slicer-check.js`, 86 checks). The real engine passed `tools/engine-selftest.py` (9 of 9 steps) on Linux, and a slice made through the Slicer's own screen carried the chosen filament, colour and temperatures. Not verified: the Windows and macOS installs, a trackpad pinch, a touch screen, a real graphics card. The managed engine has no per-head layer-height options, so different heights per head are refused with a plain message. Cut, painting, text and the other Orca tools say they are not in the Slicer yet.

**22 November 2026, the Slicer: Snapmaker Orca's layout on the U1's own plate, with the engine installed for you.** Slicing has a place of its own in the sidebar, with two parts, Prepare and Preview. Prepare draws the U1's plate in the app's own colours, with its printable area (270 × 270 mm, 270 mm tall), its sheet outline and the printer's name where the real plate carries it, instead of the dark blue grid, and the 3D view in Files draws the same plate (the printer's 3D twin keeps its own bed for now). Put STL, 3MF and OBJ models on it (drop them on the plate, press Add, or press Open in Slicer in Files), then move, turn, scale, mirror, duplicate, lay one on a face, split a model into its parts, arrange and auto-orient them. Each model gets a head from T0 to T3 and its own walls, infill and supports. Every change has undo and redo, and the common tools have keys. The four heads sit beside the printer with the spools it reports and a layer height for each head. The Process block has Layer, Infill, Walls, Supports, the prime tower and a speed slider, and **All settings** opens a sheet with all 118 print settings in Orca's groups (Quality, Strength, Speed, Support, Multi-material, Others), Simple and Advanced, a search that reads the names and the notes, a plain-words note beside each setting, the settings you changed marked and one press to put each back to the preset. Problems show as they happen, each with a fix: an object over the plate's edge, a plate with several heads and no prime tower (the tower is drawn on the plate, and a tall, narrow one offers the engine's stronger wall and frame settings), and overhangs that probably need supports. Slice plate runs the engine, follows its stages and opens the Preview: the toolpaths in 3D coloured by line type, head, speed, flow, layer height or line width, a layer slider, a move slider with play, the time and filament the engine worked out, and warnings that jump to the spot. Print plate opens Confirm Print, and More saves the G-code or adds it to the queue. The plate comes back where you left it after a reload. The links to Slice, Layers and Prepare open the Slicer, and the first Files slicing screens are out of sight. The **Engine** button downloads Snapmaker's own Orca release (v2.4.1 for Linux, Windows or macOS) into Deja Vu1's own folder, checks it against the file's SHA-256 (recorded from the release, or the one GitHub lists for a newer release), starts it once before using it, keeps it apart from any Snapmaker Orca or OrcaSlicer you have, and offers updates while the old engine keeps working. It stays a separate program under its AGPL-3.0 licence, with the source and licence linked in its card; the card also holds the time limit per slice. Error messages that sent you to Files, Slicing now point to the Engine button. What was checked: the full test suite (1911 tests, no failures on the second full run; the first had six failures, all fixed), 54 browser checks of the Slicer in Chromium at 1366 and 390 px in light and dark against a stand-in engine (`tools/slicer-check.js`), the install against a local stand-in release server (download, checksum, unpacking, a bad archive, a bad engine, cancel, update), pictures of every part, and the online demo re-recorded. Not checked: **Snapmaker's own engine was not run**, so the Linux unpacking, the macOS copy, a real slice and the engine's own arrange and orient are unverified (`python3 tools/engine-selftest.py` runs them on your computer and prints each step), nor was a real graphics card or a real phone. Not built yet: cutting a model, painting colours and supports, calibration prints, printing one object at a time, saving a project with several plates, sending a plate to another U1, a movable prime tower and a time estimate corrected by your printer's history. Details: `docs/slicing-and-models.md` and `docs/engine-support.md`.

**21 November 2026, error codes: the printer's own code, in Snapmaker's words, with their guide and videos.** A U1 that pauses or stops a print on its own shows a code such as 0002-0523-0000-0038 on its touchscreen. Deja Vu1 read none of the four places where the printer reports it, so a pause with a code looked like a pause you pressed, and the logbook skipped it. It now reads all four. The Printer screen, Overview and Needs you name the problem ("Paused: Printing Anomaly (0002-0523-0000-0038)"), a notification carries a **What does this mean?** button, and the logbook adds an entry with what was printing, how far along, the readings from the seconds before and the time the printer stopped reporting it. The window splits the code into level, module, sub-module and issue and quotes Snapmaker's title and details word for word from the 413 codes of their error code reference table (read from the wiki on 21 November 2026, with its address and date). It opens the wiki's guide inside the app on request (read from the wiki, kept on your computer for 14 days, pictures and clips included) and shows Snapmaker's YouTube videos behind a play button, some starting at the minute the wiki links. Maintenance → Error codes looks up any code by number or by words and lists what the printer said lately: problems, error replies and shutdown reasons. The AI assistant explains a code from the same table and guide and shows the video in the chat. Automation rules that fire on "the printer reports an error" now also fire for a pause raised with a warning or error code. Tester mode lists the codes a real printer reported as printer findings, with the code and Snapmaker's title only. A code the table does not list is shown as not listed, and Deja Vu1 writes no explanation of its own. After a reconnect the app asks the printer for the problems it holds and forgets any that cleared while the link was down. `tools/update-error-codes.py` rebuilds the table from the wiki. What was checked: the full test suite (1882 tests, no failures), 18 browser checks of the window in Chromium at 1366 and 390 px (`tools/errorhelp-check.js`), the text and layout audit (no findings), pictures in light and dark, a stand-in printer that raises problems the way the firmware's published source describes, and each video against YouTube's embed check. Not checked: a real U1 raising a code, and video playback, which the test computer's network did not let start (the player loaded and showed each video's title). Details: `docs/error-codes.md`.

**21 November 2026, cards that stack have their gap back, printer cards have their padding back, and the text audit finds both.** A rule added in the last build outweighed the ones that spaced panels and padded the printer cards, so panels that stack touched on Readings, History, Slicer, Files and Maintenance, and the printer cards on All printers had no inner padding (their checkboxes sat on the card edge and "Ready" touched the right side). Panels are 14 px apart again on every screen, the printer cards have their padding, and Readings, History and Camera & time-lapses start 14 px under the toolbar (an empty leftover container had added 34 px). Smaller fixes: the last time label on the Farm timeline no longer breaks to one character a line, the Files converter card lines up with the cards below it, Photo studio and Automations use the same 14 px, the camera screen's "U1 built-in camera" and low-latency rows match the app's other disclosure rows and its placeholder says what is true (the demo does show a picture), and the camera note in an Overview sheet has padding. `tools/text-audit.js` now also reports text broken into slivers, text touching the edge of its panel, panels touching, overlapping or not 14 px apart, and controls that a box cuts away or pushes out of the window, each shown to fail on a planted fault first. What was checked: the full test suite (1806 tests, no failures), the text audit over 450 screens (five widths, light and dark, very long names, no findings) and its keyboard pass at 1366 and 390 px (no findings), the browser walk with axe-core on 21 places (168 visits, 17 workflow runs, no problems), screenshots of every changed screen at 1366 px, all in Chromium on Linux with demo data and software graphics. Not checked: the glass over the moving 3D printer on a real graphics card (software graphics here), a real phone, and a real U1.

**21 November 2026, the Printer screen as one room, a camera you see whole, text that always fits, and a technical glass look.** The 3D printer now fills the whole window behind the sidebar and the toolbar, and everything else floats over it as glass. Each head, the bed and the chamber show their temperature on the machine itself, on a short line to the part; press one to open the temperatures. The print card sits top left, the camera window top right under Halt, and a column of labelled buttons (Temperatures, Move, Extrude, Fans and lights, Bed mesh, Buttons, Console, Print) at the left, which shrinks to icons in a narrow window. The side columns and their dividers are gone. The camera window takes the shape of the picture the printer sends, on the Printer screen and on Overview, so the whole print shows instead of a cropped strip. Overview is rebuilt around that camera, with a status card under it (progress has a tick at every tenth) and readable Needs you and printer lists at the side. Every screen is glass over one calm room: the sidebar, the toolbar and the tool column are clear glass, panels are frosted, and a faint grid and the colours of the loaded filaments sit behind them. Corners are tighter, buttons are flat with a hairline, figures are monospaced, and reduced transparency, increased contrast and reduced motion are honoured. Text stays inside its box. Names and labels stay on one line and end in an ellipsis, and the full text shows when you rest the pointer on it. File names are cut in the middle so the extension stays visible, long names inside a sentence break at underscores and dots, nothing is smaller than 11 px, and a notification shows three lines at most. The sidebar opens when you rest on its icons or flick the pointer to the left edge of the window, stays open while you are near it, closes about a second and a half after you leave, closes sooner when you move far away or click elsewhere, and now opens above a sheet. The Sidebar setting under Look & layout (Always open) still keeps it open. Small things fixed on the way: the Preview a backup button no longer slips out of the Settings card beside Download full app backup, the search shortcut hint sits in the middle of the search box, small controls meet the 24 px target size, a control you reach with the keyboard scrolls clear of the floating corner, and the "continue on this computer" offer no longer sits under notifications. `tools/text-audit.js` is the check behind this: it opens every screen, sheet and Settings group at five widths (1366, 1024, 768, 600 and 390 px), in light and dark, with printer, file and task names made about 70 characters longer, and reports text that is cut, outside its panel, a control that a box cuts away or pushes out of the window, over other text, wrapped where a label must not wrap, under 11 px, unreadable when cut, or on a control under 24 px or without a name; with `--focus` it also tabs through each screen and reports any stop with no visible focus. Its first run, at two widths, found 1033 problems; its last run, 450 screens with the keyboard check, found none. What was checked: the full test suite (1803 tests), the frame walk (93 checks), the first-run walk (40), the set-up walk (19), the page-bug checks (62), the browser walk with axe-core on 21 places (168 visits and 17 workflow runs, no problems), the text audit (450 screens, no findings) and the opening scene captured again at laptop and phone size, all in Chromium on Linux with demo data and software graphics, plus screenshots at 1366, 1024 and 390 px in light and dark. Not checked: the glass over the moving 3D printer on a real graphics card (software graphics here), the opening scene, a real phone, and a real U1.

**20 November 2026, the printer in the middle of the Printer screen, a calm Overview, a sidebar that opens when you point at it, and a time left that follows your file.** The Printer screen puts the 3D printer in the middle with nothing around it. Small tiles on either side show temperatures, tuning, the print and the camera; a row of buttons under the printer opens Move, Extrude, Fans and lights, Bed mesh, the printer's own buttons, the console and Print. A press on a tile or a button opens a sheet over the screen. Move, Extrude, Tune and the printer's own buttons bring the 3D printer and the camera next to the controls, so you can watch what each press does. Nothing on the screen scrolls. Drag the edge of a side column to resize it; the 3D picture holds still while you drag and redraws once when you let go. Halt appears on the Printer screen and on no other screen; H H still halts the selected printer from anywhere. Overview shows what the selected printer is doing with its camera under it, what needs you (the first three, with the rest one press away) and every printer; temperatures, quick control, maintenance, totals and the phone link open in sheets. The 3D printer no longer sits on Overview. The bar along the bottom is gone: pick a printer in the sidebar, and the notification orb, Ask and the connection words float in the bottom right corner. The connection words show only for demo data, watch-only mode or a lost link. The sidebar shows icons and opens over the page when you point at it. It closes 3 seconds after your pointer leaves, or 0.7 seconds after you choose a place, and Settings, Look and layout keeps it open instead. When Deja Vu1 starts, the 3D printer fills the screen for 3 seconds, turning slowly, then pulls back into place while the rest of the app rises around it. A click or a key skips it and Settings, Look and layout turns it off. It stays out of the way with reduced motion and on a computer that draws 3D in software. A first start now opens on the Printer screen. The 3D printer stays sharp when nothing moves it: it used to drop to a third of its resolution after one slow drawing and stay there, and now a still picture draws at full size and a moving one drops no lower than half. Time left uses one estimate everywhere (Overview, Printer, the printers list, automations and Home Assistant). It starts from the estimate the slicer wrote into the file, adds how this print is running as it goes, and uses the slicer's own progress or the file's own time track where it has them. A 7 hour file with a slow start no longer reads as 16 hours, and the screen says where the figure comes from. Practice printers appear under Printer only after you switch them on in Settings. "Print health" is now "Ready to print": a quiet ring, a short kind phrase, and a list of what would help instead of what costs points. The AI screen's print watch shows the live camera with what the AI looks for and its last verdict laid over it, and a scan line runs while it checks. Bambu Studio, MakerWorld and other slicers' projects turn into Snapmaker U1 profiles from a banner at the top of Files, and from a "Bambu to U1 profiles" button in the toolbar. Checked in Chromium on Linux with demo data and software graphics: all 1789 unit tests (three failed on the first full run and passed after their fixes), the frame walk (94 checks), the tester walk (40 checks), the page-bug checks (62 checks, including no freezes on an idle printer), the accessibility pass over 21 places (no problems), and screenshots at 1366, 1024 and 390 px in light and dark. Not tried on a real graphics card, a real phone or a real U1. The time estimate is tested with stand-in numbers; whether the U1 reports the slicer's progress (M73) is not verified.

**20 November 2026, a calmer Printer screen you click into, Maintenance as a list you can filter, Files takes a dropped file anywhere, and the note button no longer covers the page.** Maintenance shows each job as one flat row (its name, how far along it is, Mark done and Not now) under a band that counts Overdue, Due soon and OK next to your print hours, prints and filament. Press a count to see only those jobs and press it again to see all of them; the keyboard works too. Files with nothing in it is one drop zone that opens the file chooser when you press it, and a file dragged over the Files screen outlines the whole screen. On Printer the twin's tools take two compact rows, which leaves the 3D view more height, and the temperature target boxes show °C so the text fits. The gesture hint under the twin shows for people who chose "New to 3D printing". Tester mode's "Something felt off" button now sits in the strip beside Find (only its flag shows in a narrow window or on a phone) and no longer floats over the camera and the move pad. On a phone, the "continue here" offer has its own background, so the page no longer shows through it, and the strip keeps the printer's name by dropping its small meter. The offer says "your other computer" when it cannot name the device. After you first connect a real printer, one message offers to open Deja Vu1 in its own window; Settings, Desktop app keeps the full choice. With no AI connected, the AI screen shows its headline with the three things it adds beside it. The Printer screen is calm until you click into something: Temperatures, Camera and Print a file are open and every other section (Extrude, Tune, Fans and lights, Move, the printer's own buttons, Bed mesh, Objects on the plate, the G-code console) shows its title and opens with one press, and the screen remembers what you opened. Temperatures shows the readings; Set temperatures shows the target boxes and the material buttons. The 3D printer turns slowly by itself on the Printer screen and stops while your pointer is over it (it stays still if your system asks for reduced motion); click it and it fills the screen with all its view buttons, and Escape or Close puts it back. Checked in Chromium on Linux with demo data and a 390 px window: the frame walk (83 checks), the tester walk (40 checks), the accessibility pass over 21 places (no problems) and the unit tests that read the frontend. Not tried on a real phone or a real U1.

**20 November 2026, Deja Vu1 is one connected surface: a sidebar of eight places, panes you can resize, and a strip along the bottom with Halt.** The bar across the top is gone. Overview opens on the selected printer in 3D with its readings under it and a side pane for what needs you, your printers and your totals. Printer is one cockpit: heads, bed and tuning on the left, the twin in the middle with the console under it, the camera and the move pad on the right. Each divider moves with the mouse, by touch, or from the keyboard (arrow keys move it 12 px, Shift 48 px, Home and End go to the limits, Enter collapses the pane); the sizes stay in your browser and Settings, Look & layout, Reset layout puts them back. The sidebar lists Overview, Printer, Slicer, Files, Models, AI, Maintenance and Settings, with Automations, Photo studio and Games under More, and narrows to icons by itself in Printer, Slicer and Files. Printers, the Farm and the practice printers are now parts of Printer, and old links such as `#/slice`, `#/queue` and `#/prefs` land in the new place. Each place shows its parts as tabs in the first row of the screen. A strip along the bottom holds one instrument per printer (a small stack of lines fills as its print grows), the connection, the notification orb and **Halt**: one press stops the selected printer (or press H twice), then one line says what happened and offers Restart firmware. If the printer refuses, the line says so. Settings, Halt has "Ask before Halt" for a second press. Ctrl+K lists every place, part, settings group and action with its keys. Settings is one place with groups and a search, Preferences folded in, demo data under Advanced, and watch-only described in one line. Setup now asks whether you are new to 3D printing or know your way around; the second shows no explainer lines, the first keeps short hints for the first few visits. Cards lose their boxes and become cells on one surface, and dark mode is rebuilt on lighter surfaces instead of shadows. Models holds the Bambu and MakerWorld converter and links to five model sites. The online demo follows: Halt there shuts the simulated printer down until Restart firmware. Checked: the frame walk (`node tools/pagebar-walk.js`, 79 checks in Chromium: no bar across the top, the eight places and their parts, old links, auto-narrow, Halt with its two-press setting, the H H shortcut and Restart, the command bar, dividers by keyboard and mouse, Settings search, no explainer lines, a 390 px phone, Workbench and Control room and dark), the browser walk, the first-run walk, axe-core 4.14.1 (no violations on the places scanned in light and dark), text contrast measured from rendered pixels (lowest 5.36:1), and frame time on the Printer screen with software graphics (median frame 16.7 ms, was 33.3 ms). Overview now draws the 3D printer, so its mean frame went from about 22 ms to about 29 ms in the same setup. Not tested: Halt on a real U1 (it uses the same stop route as the old Emergency stop; the runs used the simulated printer and the Moonraker stand-in), Windows and macOS browsers, a real phone, and screen readers other than axe-core's rules.

**20 November 2026, Start over in the assistant stays started over, and a failed slice always says where it stopped.** If you pressed Start over in the AI assistant as an answer was arriving, the answer could save the old conversation back to disk, and it came back on the next message or after a restart. Deja Vu1 now saves an answer before the chat reads as finished and doesn't write a cleared conversation again. A slice job that failed, was cancelled or finished now gets its stage ("Slicing", for example) and its finish time in the same update as its result, so the Slicing screen doesn't show a failed job without the stage for a moment. The server no longer prints a traceback when a browser closes a connection before its answer arrives. The automatic tests on GitHub use the current checkout and Python set-up steps, and three tests that failed now and then on a busy machine wait for what they check. Two new tests cover the assistant and slice fixes; each fails on the code before the fix. Verified: 1729 tests on Python 3.13.18 (Linux, 20 November 2026); the three tests ran 38 times in a row with no failure.

**19 November 2026, Tester mode needs no setup, asks the same 22 questions any time, and its report opens with what to fix first.** Recording starts with the first launch. There is no day picker, no end date and no first-run pop-up; a quiet line in Settings, Tester mode says what is recorded and what isn't recorded. The 22 questions (nine sections, each skippable, with a one-press "Didn't try it" on the two phone and AI questions) can be answered whenever you like from Settings, Tester mode, and the answers go into the report as typed. The report opens with six headline figures and at most ten "Fix first" items, each with what happened, how often, the screen, the last presses before it and where to look in the code. Requests that waited at the same moment are one item that names what the server was doing, requests that failed because the page lost the server are one item, the app's own faults are kept apart from conditions around it (the printer off, the network down, the computer asleep), and a failed slice keeps the engine's whole output. The headline and the ten closed rows fit one 1366 by 800 screen. `tools/tester-reports.py` combines several reports the same way. Fixed from a tester's report: a script error when the print-health gauge was replaced while it animated; keeping a time-lapse or a printer video held a connection for the whole copy, and a browser keeps six connections to one address, so six long copies made every other request wait; a copy is now a background job with progress and videos play as they arrive; the time-lapse list stays on screen when the switch is flipped; the AI shortcut in the Time-lapses heading keeps its width; a saved camera address that fails falls back to the printer's own camera by itself and says so; a moment without the server shows no "Failed to fetch" errors and the page speaks only when it lasts; an idle printer's page no longer freezes (10 freezes, 4,044 ms in all, in ten idle seconds before; none after, on the stand-in printer with software graphics). A slice that exited with 4294967196 on Windows is now read as Orca's -100 (a slicing error) and its whole output is kept; the cause of that one slice is not known yet. Tested: 1726 tests passed (34 more than before), `node tools/testfix-check.js` (62 checks in Chromium), `node tools/tester-walk.js` (39 checks) and the online demo, re-recorded for the new copy-jobs route. Not tested: a real Windows slice, a real U1 with this build, a real phone, a computer with a graphics card; the checks use a stand-in printer.

**18 November 2026, every screen has one slim bar at the top, and the work starts higher on the page.** The large banner with the
Deja Vu1 name stays on Overview. Every other screen opens with a bar that names the screen, shows its parts as tabs (on
Printer: Control, Live readings, History & upkeep, Camera & time-lapses; on Files: Your files, Slice, Queue, Layer heights)
and carries the buttons that screen needs: Emergency stop on Printer, Add printer on Printers, Add files on Files. Search,
the printer button, the demo switch and a ? button sit at the right. The ? button opens a short note about the screen with
its Show me this screen button, also for people who turned the beginner tips off. The greeting row, the demo banner and the
intro sentence under the tabs are gone from the page: demo data is still labelled by the Simulated label and the switch. The
first card now starts 112 px down an 800 px laptop window on Overview (it was 323) and 143 px down on Printer, Files and
Settings (it was 379); on a 390 px phone it starts at 92 and 131 (it was 144 and 204). The Emergency stop in the bar presses
the Printer screen's own button, so it still asks first and still says so when the printer refuses, and the card's copy
steps aside on a computer so there is one. A link to a screen opens it with the right top from the first moment. The sidebar
shows the Deja Vu1 name at its top. Dark, Workbench, Control room, reduced transparency, increased contrast and reduced
motion each have their form of the bar. Tested: 1692 tests passed (11 new, `tests/test_pagebar.py`), a new Chromium walk of
the bar (`node tools/pagebar-walk.js`, 22 checks), the browser walk again (136 visits and 17 workflow runs, no problems), the
first-run walk (19 checks) and the online demo served from static files. Not tested: pressing Yes on the bar's Emergency
stop, because that stops a printer (the button it presses is the unchanged one on the Printer screen), a real phone, and a
real U1; the screenshots and walks use simulated printers. An accessibility scan with the newest axe release also reports
six controls whose spoken name leaves out their visible text (the sidebar's Overview, Printer and Maintenance items and its
fold button, the version chip, the printer button). The same six appear on the code from before the bar. They are not fixed yet.

**18 November 2026, the 3D twin follows homing as the printer really moves.** Pressing Home made the twin's bed drop
to the bottom of the machine at once while the real bed had not moved: at the start of a homing move Klipper reports a
position it makes up past the far end of the axis and counts the real motion from there. The twin now keeps each homing
axis where it was and moves it by the motion the printer reports, so the bed rises toward the nozzle at the real speed, and
it takes the printer's own position again once Klipper sets the endstop position. The readout under the twin says Homing
meanwhile. Tested with a stand-in printer replaying Klipper's Z homing sequence, watched in Chromium, and with seven tests
of the sequence (`tests/test_twin_homing.py`).

**17 November 2026, Tester mode is always on in this build and asks its own questions.** A tester no longer turns anything on:
Deja Vu1 keeps its record from the first start, on your computer only, and nothing is sent anywhere. The record is wider. It
holds how each control was pressed (mouse, touch, pen or keyboard, a double or right press, held keys, where it landed, the
pause before it) in the order it happened, switches, sliders and list choices you changed, keyboard shortcuts, each step of
setup and the quick tour, how fast the app opens, how much memory the page and the server use, dropped connections, requests the
server itself answered slowly, and every error with the control pressed just before it, the lines of code, the part of the app
and what the printer was doing. You choose a test round of 1, 2 or 3 days; a button beside **Something felt off** shows the day,
and when the days are up the app asks 52 questions in 12 short sections (saved as you type, every one skippable, with what the
app recorded next to it) and then saves the report. **Something felt off** takes a tag (Broken, Slow, Confusing, Looks wrong,
Idea, Works well), and right after an error one press saves a note with that error. The report opens with **Fix these first**, a
ranked list of errors, slow controls, failed requests, failed slices, low frame rates, notes and troubled answers, each naming the
part of the app and where to look; the zip adds `findings.md` with the same list. `tools/tester-reports.py` reads both report
versions and adds the questions, the combined work list (`--findings`), every written answer (`--answers`) and how the first run
went. `TESTER_ALWAYS_ON` in `backend/modules.py` gives back the optional switch, and `DEJAVU_TESTER=0` keeps one run out of the
record. Checked in Chromium on Linux against a stand-in printer at 1366 and 390 px, and the online demo on a static server
(it records nothing). Recording cost on the Printer page with the 3D twin: press to next paint -1.1 %, the page's main-thread
time +3.7 %, median frame time equal, mean frame time +9 % from a few slow frames in software rendering (`docs/testing.md`).
Not yet tried on a real U1, on Windows or on macOS.

**17 November 2026, Tester mode.** Settings has a new Tester mode part. Switched on (or started with `DEJAVU_TESTER=1`),
Deja Vu1 keeps a record on your computer of how it behaved while you used it: every error, every button that was slow to
show a change, every request that failed or took over two seconds, printer connects and drops, refused commands and how
each print ended, Confirm Print checks, slices and conversions, how smoothly the 3D twin and the G-code preview drew, and
which features you tried. A **Something felt off** button on every screen saves a note with the screen and your last ten
actions. **View report** shows everything before you send it, and **Save tester report** writes one zip (a report page that
opens with no internet, the same data as JSON, the raw events and a README) that stays under 25 MB. Addresses, keys, Wi-Fi
names, serial numbers, folders with a user name, and file, printer and spool names are replaced before anything is
written, in the browser and again on the server. Nothing is sent anywhere. `tools/tester-reports.py` combines several
reports into totals, and `docs/beta-testing.md` is rewritten for the double-click install and this flow. Checked in Chromium
on Linux against a stand-in printer, with the switch off (the browser sends nothing, every route answers 403) and on;
recording cost on the Printer page with the 3D twin, measured over 24 alternating pairs: press to next paint +2.5 %,
page main-thread time +2.1 %, frame time within the noise (`docs/testing.md`). Not yet tried on a real U1, on Windows or
on macOS.

## 0.23.18 (26 December 2026): Every button answers, and a silent printer says so on every screen

- Every button answers, and a silent printer says so on every screen

## 0.23.17 (25 December 2026): Deja Vu1 is a Mac app now, and several printers connect at once

- Deja Vu1 is a Mac app now, and several printers connect at once

## 0.23.16 (24 December 2026): Install it free takes you straight to the line to paste

- Install it free takes you straight to the line to paste

## 0.23.15 (24 December 2026): One line installs Deja Vu1 on Windows, Mac or Linux, with a shorter setup

- One line installs Deja Vu1 on Windows, Mac or Linux, with a shorter setup

## 0.23.14 (24 December 2026): Clearer messages in the app, and guides in plainer words

- Clearer messages in the app, and guides in plainer words

## 0.23.13 (24 December 2026): One folder for your own AI's pages

- The pages for your own AI are in one folder, and the code says plainly what each file does

## 0.23.12 (24 December 2026): The product page plays each feature, and you can use the slicer on it

- The product page plays each feature, and you can use the slicer on it

## 0.23.11 (23 December 2026): Get help from the AI you already use

- Get help with Deja Vu1 from the AI you already use (#223)

## 0.23.10 (23 December 2026): Clearer guides and README, and a product page you can press

- Clearer guides and README, and a product page where you can press the parts (#222)

## 0.23.9 (23 December 2026): Two small improvements

- Close shades keep their own head, and a failed print with a short prime tower can be finished
- A clearer film: the benchmark results, the fix video on the U1's own screen, and time to read each feature (#218)

## 0.23.8 (23 December 2026): Halt is easier to read in the demo

- Halt is easy to read in the demo, and a part's figures read properly in a screen reader (#217)

## 0.23.7 (23 December 2026): Smoother on a phone

- Smoother on a phone, every button stays on the screen, and a demo that says what it can do (#216)

## 0.23.6 (23 December 2026): Slice a model and press the printer's screen in the online demo

- Slice a model, press the printer's new screen and make a rule in the online demo, and see what Deja Vu1 adds to a U1

## 0.23.5 (23 December 2026): Tell your spools apart 97 times in 100, and run a demo that waits for you

- Tell your spools apart 97 times in 100, and run a demo that waits for you

## 0.23.4 (22 December 2026): Watch the film, and see the AI, the new screen and the colour checker first

- Watch the film, and see the AI, the new screen and the colour checker first

## 0.23.3 (22 December 2026): A shorter address for the site and demo: deja-vu1.pages.dev

- A shorter address for the site and demo: deja-vu1.pages.dev

## 0.23.2 (22 December 2026): The guides now say the colour checker and printer screen run on a real U1

- The guides now say the colour checker and printer screen run on a real U1

## 0.23.1 (22 December 2026): Say which links have been used for real, and Play here on a real U1

- Say which links have been used for real, and Play here on a real U1

## 0.23.0 (22 December 2026): A bench test page for the colour checker

- Test your spools one by one: pick a spool, press Measure, write what you noticed. One white and one black count for all.
- A results report with colour differences, right-spool matches, steadiness and your notes, to view or download.
- "Check the colour" waits for the next reading on the card, without opening the setup window.
- Checked with a stand-in sensor.

## 0.22.5 (22 December 2026): Show Deja Vu1 on a real U1, and fix the demo and phone screens

- Show Deja Vu1 on a real U1, and fix the demo and phone screens

## 0.22.4 (22 December 2026): An update that was put back is announced once, with what to do

- One message for each try: when an update did not start and the version before it was put back, the red message came again on
  every visit for two days and read like a new failure. It now shows once.
- What to do stays on the page. Version & updates shows the time of the last try and the cure under Check for updates. The
  AttributeError of 0.22.0 and earlier is explained: press Stop Deja Vu1, open it again and install once more.
- Checked in Chromium with a saved failed try. Not run on Windows.

## 0.22.3 (22 December 2026): Play any YouTube video on the printer's own screen

- Send a YouTube link to the U1's screen. Printer screen has a box for it: Play on the printer starts the video there
  within a few seconds, with pause, 10 seconds back and forward, and captions. There is no sound.
- See that it works before you walk to the printer. Try it on this computer fetches a few seconds and shows a picture
  from the video, or says what is missing. After Play, the page says "Playing" once the printer has asked for the video.
- Videos on the printer's screen run at their full 12 pictures a second. The screen waited too long between pictures.
- A video that YouTube offers only in pieces plays too, and a link that ran out is asked for again.
- Checked with the real yt-dlp and FFmpeg on a film served in the test machine, and the screen's own program. YouTube
  refuses that machine, so YouTube itself and a real U1 are not tested yet.
- New versions arrive sooner: the same tests now run side by side before each release.

## 0.22.2 (22 December 2026): Updates install again on a copy that has been open since an older version

- An update no longer stops with "AttributeError: module 'storage' has no attribute 'replace_file'". It happened when Deja Vu1
  had stayed open since version 0.20.x and had already updated itself to 0.21.0 or 0.22.0. The previous version was put back each time and no
  data was lost.
- If you see that message now: press Stop Deja Vu1 in Settings > Version & updates, open Deja Vu1 again and install
  once more. A copy on 0.22.1 or older needs this once; it cannot be mended from outside.
- An update that does not start now says this step too.

## 0.22.1 (22 December 2026): The printer's screen always has a way to Settings

- Settings on every look. The Twin and Timer looks had no way from Home to Settings, so the look could not be changed on
  the printer. Both have a Settings button now, while printing too, and a test presses it on every look.
- Pick a look from the computer at any time. Printer screen lists the looks before the printer has sent a picture, so a
  screen that cannot be watched can still be switched. A look picked there is no longer lost when the page asks for the
  next picture straight after it.
- Check again finds new programs. On Windows, yt-dlp, FFmpeg and Deno installed while Deja Vu1 was open are found with no
  restart, and the button shows that it is looking. Tested with stand-in folders, not on a Windows computer.

## 0.22.0 (22 December 2026): See why a print stopped, and print only the part that is missing

- Black box: the last 45 seconds before a print stops, as pictures with the head in use and its temperature
- It says what the readings show and which head keeps failing, and saves a recording as one file to share
- Print only the rest: say how tall the good part is and get a new file with only the missing layers
- Sounds and spoken alerts on each device, with quiet hours, and internet radio while you work
- Deja Vu1 in a terminal: a full screen over SSH, or one command for a script
- Your own AI app can read your printer through Deja Vu1; it doesn't heat, cancel or start a print
- Confirm Print names the layer a short spool runs dry on
- Confirm Print says when two colours in a file look alike, also with colour blindness
- The 3D twin's card keeps what you are typing when a reading changes, and stays clear of the other heads' labels when it can
- AI Check now no longer sends an alert about an empty bed when nothing is printing
- In dark mode, help boxes, bed preheat, file reports and the match line in Confirm Print are readable again
- On a slow computer the dashboard no longer opens with "Could not reach the backend" by mistake

## 0.21.0 (22 December 2026): The printer's camera checks the first layer against the file

- The printer's camera checks the first layer against the file
- It says when two spools are swapped, a colour is wrong, a head printed nothing or a piece is missing, and can pause the print
- Try it on a practice printer with Try a swapped spool; on your printer, set up the camera once with four printed shapes
- Confirm Print shows what the colour changes cost: head changes, prime tower grams and money
- Check any sliced file from the source code with tools/check-gcode.py, or in your own GitHub repository with the bundled Action
- A bed temperature above the U1's 100 °C rating is warned about before a print
- An update or a save no longer fails when Windows holds a file for a moment

## 0.20.105 (21 December 2026): The printer's text console stays off Snapmaker's screen as well as Deja Vu1's

- The printer's text console stays off Snapmaker's screen as well as Deja Vu1's

## 0.20.104 (21 December 2026): The printer's screen looks back through the layers

- The printer's own screen stays on the printer, hides its address and looks back through the layers

## 0.20.103 (21 December 2026): Shorter README, 23 new pictures and setup docs for AI assistants

- Shorter README, 23 new pictures and setup docs for AI assistants

## 0.20.102 (20 December 2026): Search opens full width and works on a phone

- Search opens full width, works on a phone, and the printer's root password is named where it is asked for

## 0.20.101 (20 December 2026): Play a repair video on the U1's own screen

- Play an error's video on the U1 screen, use Snapmaker's settings from Deja Vu1's screen and keep the printer on the network

## 0.20.100 (18 December 2026): Watch the printer's screen and pick its look from your computer

- Watch the printer's screen and pick its look from your computer (#192)

## 0.20.99 (18 December 2026): One copy of the printer's screen at a time

- The printer's screen runs one copy at a time, and Back to Snapmaker's screen works (#191)

## 0.20.98 (18 December 2026): Put Deja Vu1 on the printer's screen in four steps

- Put Deja Vu1 on the printer's own screen from its own sidebar place, in four steps that check themselves; Tester mode stays off until you switch it on (#190)

## 0.20.97 (18 December 2026): Printer screen: a stock-style layout, a live 3D twin and three new looks

- Printer screen: a flat stock-style layout, a live 3D twin of your print, three new looks and looks from your own AI (#185)

## 0.20.96 (18 December 2026): Printer readings stay current when Deja Vu1 asks the printer directly

- Printer readings stay current when Deja Vu1 asks the printer directly (#189)

## 0.20.95 (18 December 2026): A release with one odd file installs the rest

- A release with one odd file installs the rest and names what was left out (#188)

## 0.20.94 (18 December 2026): Update from an old copy, and see why an update didn't start

- Update from a copy older than 0.20.89, and see why an update didn't start (#187)

## 0.20.93 (18 December 2026): The colour checker's reading, by name, wherever it shows

- See what colour the colour checker reads, by name, everywhere it shows (#186)

## 0.20.92 (16 December 2026): Printer screen: Filament, Temperatures, Calibrate and a 3D start-up

- Printer screen: one colour set, a live top bar, working Filament, Temperatures and Calibrate screens, and a 3D start-up (#184)

## 0.20.91 (16 December 2026): Printer screen: nine looks with readable, consistent colours

- Printer screen: nine looks with readable, consistent colours

## 0.20.90 (16 December 2026): Printer screen: twelve looks, a print queue, notes and alerts

- Printer screen: glass that reads as glass, twelve looks, Make it yours, a print queue, notes and alerts (#182)

## 0.20.89 (16 December 2026): Deja Vu1 on the U1's touchscreen

- Deja Vu1 on the U1 touchscreen: eleven looks you can mix, moving icons and sound, plain-word errors, Print anyway and prints that fit your day (#181)

## 0.20.88 (16 December 2026): One ZIP to download, and an online demo without the flicker

- Try the online demo without the flicker, download one ZIP, and recover when a removed printer is remembered

## 0.20.87 (15 December 2026): Change Deja Vu1 with your own AI

- Change Deja Vu1 with your own AI from Settings, Your changes, and see the connection pill and camera buttons clear on every screen (#179)

## 0.20.86 (14 December 2026): STEP files, twenty materials and filament per head in the Slicer

- Open STEP files in the Slicer, choose twenty material types, set a head's filament from the Slicer, and open projects in Snapmaker Orca (#177)

## 0.20.85 (14 December 2026): Plate and glue advice, spool tags and files from OrcaSlicer

- Get plate and glue advice for each printer, read spool tags, see the Slicer's plate on the 3D printer, give one object its own temperature, and send files from OrcaSlicer

## 0.20.84 (14 December 2026): Colour changes, pauses and blends by height in the Slicer

- Choose colour changes, pauses and blends by height in the Slicer, place the prime tower, unload a head by name, and have the helper draft plugins (#175)

## 0.20.83 (13 December 2026): Each object's filament and cost in the Slicer's Preview

- See each object's filament and cost in the Slicer Preview, check the first layer from underneath, and use the Preview on a phone

## 0.20.82 (13 December 2026): Side panels that dock, and cut parts that join with pins

- Dock side panels, float the console and object list, join cut parts with pins, and keep a project's settings

## 0.20.81 (13 December 2026): Push and pull back filament on the Printer screen

- Push and pull back filament on the Printer screen, move its camera, add printers from Settings, and see the busiest screens without scrolling

## 0.20.80 (12 December 2026): Keep the toolbar search results open when you click away and straight back

- Keep the toolbar search results open when you click away and straight back

## 0.20.79 (12 December 2026): A smaller Automations builder, and one message to continue elsewhere

- Continue on this computer is one message, the Automations builder fits one screen, and the Slicer buttons and plate drawing read well in light and dark

## 0.20.78 (12 December 2026): Paint colours and supports in the Slicer, with several plates

- Paint colours and supports onto models in the Slicer, and keep several plates in one project

## 0.20.77 (12 December 2026): The Slicer's head heights survive a refresh

- Typing in the Slicer's head heights survives a refresh, the demo speed shows on screen, and five more translated texts

## 0.20.76 (12 December 2026): Print a project with more than four colours

- Files offers jobs of up to four colours, or one print that pauses for a spool to be swapped by hand.

## 0.20.75 (12 December 2026): The 3D twin's code is in smaller files

- The code that draws the 3D twin is in smaller files now. The twin looks and works as before

## 0.20.74 (12 December 2026): Status colours without red and green

- Status colours without red and green, colour matching in the Slicer, and sliced project figures in the library

## 0.20.73 (12 December 2026): Only this computer picks the program that slices

- Only this computer picks the program that slices, and the security scan's low findings are read

## 0.20.72 (12 December 2026): Head care, Calibrate and Bed mesh in four languages

- Head care, Calibrate and Bed mesh in four languages, and the Digital twin sheet on a phone

## 0.20.71 (12 December 2026): Library folders, a sliced plate's cost, and Print on another U1

- Library folders, a sliced plate's cost and corrected time, Print on another U1, and a calmer colour checker setup

## 0.20.70 (12 December 2026): Spanish, German, French and Simplified Chinese

- Deja Vu1 in Spanish, German, French and Simplified Chinese, and a Printer tool list that fits every language

## 0.20.69 (11 December 2026): Set up the colour checker in seven steps, and send a file to your phone

- Set up the colour checker in seven short steps, see its reading across the app, and send a file to your phone with a QR code (#159)

## 0.20.68 (11 December 2026): The 3D twin draws prints of any size

- The 3D twin draws prints of any size, and the AI screen gets an AI settings card (#158)

## 0.20.67 (11 December 2026): Confirm Print can print a colour on another head

- Confirm Print can print a colour on another head, shows where a file changes colour, names weak-bonding materials and warns about unknown commands (#157)

## 0.20.66 (11 December 2026): Tune a heater and the vibration compensation

- Calibrate from the Printer screen: tune a heater, run the vibration compensation and keep a copy of your head offsets (#155)

## 0.20.65 (10 December 2026): Head care: tool changes, hours and cleaning for each head

- Head care: see each head's tool changes and hours and keep track of cleaning (#154)

## 0.20.64 (10 December 2026): Measure the bed mesh and compare it with the last one

- Measure the bed mesh, keep it with its date and compare it with the last one (#153)

## 0.20.63 (10 December 2026): Every version of the parts the assistant makes

- Keep every version of the parts the assistant makes, and let it set up the Slicer's plate for you (#152)

## 0.20.62 (10 December 2026): Files shows what is on the printer: rename, delete, download and print it

- Files shows what is on the printer: rename, delete, download and print it

## 0.20.61 (10 December 2026): Print one object at a time, and calibration towers

- Print one object at a time in an order you set, and make calibration towers in the Slicer (#150)

## 0.20.60 (10 December 2026): Touch the printer in 3D, and every camera on one wall

- Touch the printer in 3D, look at any layer, and see every printer's camera and spools on one wall (#149)

## 0.20.59 (9 December 2026): Read what the printer said in the console

- Read what the printer said in the console, and find its own buttons by what they do

## 0.20.58 (2 December 2026): See the printer's delay on every screen, and forget every saved key in one press

- See the printer's delay on every screen, and forget every saved key in one press

## 0.20.57 (1 December 2026): Choose who can use Deja Vu1

- Settings, Security: you choose who can use Deja Vu1, and pages run only their own scripts

## 0.20.56 (29 November 2026): See everything that can leave your computer

- Settings lists everything that can leave your computer, and a test keeps the list true

## 0.20.55 (29 November 2026): Files opens on your projects from every slicer, and Open sets them up for the U1

- Files opens on your projects from every slicer, and Open sets them up for the U1

## 0.20.54 (29 November 2026): The colours panel in Files is readable in dark mode

- The colours panel in Files is readable in dark mode

## 0.20.53 (29 November 2026): What it costs when colours share a head

- Colour checker setup window keeps refreshing after it is reopened, and Files shows what it costs when colours share a head

## 0.20.52 (27 November 2026): Find the colour checker's setup from anywhere

- Find the colour checker's setup from the Filament toolbar, the search bar and Settings, with the module off or demo data on

## 0.20.51 (27 November 2026): Colour checker guide: plainer wording in four sentences

- Colour checker guide: plainer wording in four sentences

## 0.20.50 (27 November 2026): Set up the colour checker from one window

- Set up the colour checker from one window, send a report when it does not work, and keep the Pico running after a fault

## 0.20.49 (25 November 2026): The colour checker over Wi-Fi, with a holder to print

- Set up the colour checker over Wi-Fi, print its holder and bench-test your spools

## 0.20.48 (25 November 2026): The Slicer cuts models with a plane and slices the parts it makes

- The Slicer cuts models with a plane and slices the parts it makes

## 0.20.47 (25 November 2026): Show the version history and update messages in your own language

- Show the version history and update messages in your own language

## 0.20.46 (25 November 2026): See how well each head's loaded spool fits a colour before you print

- See how well each head's loaded spool fits a colour before you print

## 0.20.45 (25 November 2026): Search and sort your files, and see when a model may be drawn in inches

- Search and sort your files, and see when a model may be drawn in inches

## 0.20.44 (25 November 2026): Plugins, and a model straight onto a plate

- Plugins: add your own house rules, buttons and panes, each allowed only what you tick; find a model and bring downloads straight onto a plate

## 0.20.43 (25 November 2026): Print watch that follows your rules

- Print watch that follows your rules, shows its picture, and lets you choose its AI; a ChatGPT sign-in that says what happened

## 0.20.42 (25 November 2026): Replay an ended print on the 3D twin

- Replay an ended print on the 3D twin

## 0.20.41 (25 November 2026): Deja Vu1 remembers the files you printed

- Deja Vu1 remembers the files you printed: their history where you open them, Print it like the time it worked, and facts from your own prints

## 0.20.40 (25 November 2026): One path from a model to a print, and every print on record

- One path from a model to a print and back, every print on record, a camera window you control, and Deja Vu1 runs only while you use it

## 0.20.39 (23 November 2026): Deja Vu1 on a real U1

- Deja Vu1 on a real U1: a halted print it still holds, a bed-clear tick, and Spanish with a language step

## 0.20.38 (22 November 2026): A language list in Settings and the machinery to translate Deja Vu1

- A language list in Settings and the machinery to translate Deja Vu1

## 0.20.37 (22 November 2026): 3MF projects from other slicers slice

- 3MF projects slice: stray points, projects from other slicers and the engine's version check

## 0.20.36 (22 November 2026): Credits say where the Slicer's mouse and key behaviour was read from

- Credits say where the Slicer's mouse and key behaviour was read from

## 0.20.35 (22 November 2026): The Slicer: models slice on the real engine

- The Slicer: models slice on the real engine, Orca's camera and keys, a filament picker per head, saved settings

## 0.20.34 (22 November 2026): The Slicer, with the engine installed for you

- The Slicer: Snapmaker Orca's layout on the U1's own plate, with the engine installed for you

## 0.20.33 (21 November 2026): Error codes in Snapmaker's words, with their guides and videos

- Error codes: the printer's code, in Snapmaker's words, with their guides and videos

## 0.20.32 (21 November 2026): Dark mode you can read

- Dark mode readings you can read, Farm jobs labelled, and tidier panels and toggles

## 0.20.31 (21 November 2026): Gaps and padding back where they belong

- Cards that stack have their gap back, printer cards have their padding back, and the text audit finds both

## 0.20.30 (21 November 2026): The Printer screen is one room

- The Printer screen is one room, Overview shows the whole camera picture, and every screen is glass with text that always fits

## 0.20.29 (21 November 2026): Ready to print lists what would help as +30 and +5

- Ready to print lists what would help as +30 and +5

## 0.20.28 (21 November 2026): The printer in the middle, and a time left that follows your file

- The printer in the middle of the Printer screen, a calmer Overview, a sidebar that opens on hover, and a time left that follows your file

## 0.20.27 (20 November 2026): A Printer screen you click into, and Files takes a dropped file anywhere

- A calmer Printer screen you click into, Maintenance as a list you can filter, and Files takes a dropped file anywhere

## 0.20.26 (20 November 2026): A sidebar with eight places

- A new frame: one connected surface, a sidebar of eight places, and a strip along the bottom with Halt

## 0.20.25 (20 November 2026): Start over in the assistant stays started over

- Start over in the assistant stays started over, and a failed slice always says where it stopped

## 0.20.24 (20 November 2026): The tester report, checked against the first testers' run

- The tester report is checked against a replay of the first testers' run, and the Tester card and questions pass an accessibility scan

## 0.20.23 (19 November 2026): Tester mode asks the same 22 questions any time

- Tester mode records from the first start, asks the same 22 questions any time, and its report opens with what to fix first

## 0.20.22 (19 November 2026): The other large files are split up too

- The remaining large files are split into smaller parts; nothing changes on screen

## 0.20.21 (18 November 2026): The dashboard's largest files are split up

- The dashboard's largest files are split into smaller parts; nothing changes on screen

## 0.20.20 (18 November 2026): Housekeeping

- Housekeeping, and screens moving to one surface

## 0.20.19 (18 November 2026): Every screen has one slim top bar with its own tabs and buttons

- Every screen has one slim top bar with its own tabs and buttons

## 0.20.18 (18 November 2026): The 3D twin's bed and head stay where they really are while the printer homes

- The 3D twin's bed and head stay where they really are while the printer homes

## 0.20.17 (18 November 2026): Tester mode ranks what to fix

- Keep Tester mode on from the first start, ask the test questions in the app and rank what to fix

## 0.20.16 (18 November 2026): Set up from a phone, and see start-up problems right away

- Connect a printer with Continue in setup, set up from a phone, see start-up problems at once, and keep files with non-English names

## 0.20.15 (16 November 2026): Calibrate a colour sensor from a white reference

- Calibrate a colour sensor from a white reference, see it in Confirm Print, and check every screen in a real browser

## 0.20.14 (16 November 2026): The Extended Firmware links lead to its new home

- Follow the Extended Firmware links to its current home (#100)

## 0.20.13 (16 November 2026): Each release's full notes in the changelog

- Read each release's full notes under its own version in the changelog (#99)

## 0.20.12 (16 November 2026): The online demo opens on the dashboard

- Open the online demo on the dashboard, see the camera as soon as demo data starts, and keep printer file rows inside a phone screen (#98)

## 0.20.11 (13 November 2026): How each part of Deja Vu1 is tested

- See how each part of Deja Vu1 is tested, including the AI assistant on a real U1 (#97)

## 0.20.10 (12 November 2026): Sign in to your Claude or ChatGPT plan, and set up print watch

- Sign in to your Claude or ChatGPT plan from the app, set up print watch, reopen saved chats, and slice with the stock U1 settings in one press (#96)

- Sign in to your ChatGPT plan from inside Deja Vu1 with OpenAI's Sign in with ChatGPT for open-source
  apps: press Continue with ChatGPT, approve it in the browser, and requests count against your plan through
  OpenAI's Responses API. Nothing to install, no key. The sign-in is kept by the computer's keyring,
  refreshed before it runs out and revoked at OpenAI when you sign out. From another device, paste the
  address the browser ended on. Codex stays available for people who already use it. Tested against a
  stand-in for OpenAI's sign-in and API.
- Claude plan: Sign in with Claude runs Claude Code's own sign-in from the app and passes on the code the
  page shows, so no terminal is needed. When Claude Code says nobody is signed in, "I'm already signed in"
  checks with one tiny request, because that status can be wrong while requests still work.
- The AI screen leads with what your AI does: print watch first, then print doctor (a photo of a failed
  print gives the cause and the fix, and goes in the logbook), a spool from a photo, rules in your own
  words, making a part, better print settings and catch me up. Your AI, how much it may do, cost and
  privacy are small cards below. Keys are explained once, where they are offered.
- Print watch can be set up: how often (2 to 60 minutes), an extra look at the first layers, what to look
  for (spaghetti, knocked loose, nozzle blob, layer shift, warping, stringing), how readily it worries,
  your own notes, a comparison with the last picture (a print that stopped growing), a second look before
  it pauses, and an alert. Check now looks at once, and the card shows the picture it studied.
- Conversations are saved on this computer: the clock button lists them, newest first, and opens one
  where you left off. Your message shows the moment you send it.
- The chat is simpler: one chip in the header for the AI and its model, a photo button, and suggestions
  only on the first few opens. Results come back as cards: temperatures as gauges, a sliced file with
  Print it, a new model with its picture and Open it, spools as swatches, care tasks and queue lists.
- Ask to go somewhere and the assistant opens the right card and lights it: the digital twin, the
  camera, the console, time-lapses, the logbook and 30 more places. It no longer opens every answer with
  the printer's state, and when it can't do something it says what it can do instead.
- The assistant can add, switch and delete automations, change print watch, read the printers, list and
  keep time-lapses, delete a file (it asks first), switch light and dark, and start a tour.
- Automations: "Have my AI look through the camera" as an action, two ready-made AI rules, and Describe a
  rule, which turns a sentence into a rule. These appear only while an AI is connected.
- Disconnecting the last AI removes every AI touch: the shortcuts, the glow and the features. The Ask
  button stays as a small round button.
- Slicing setup: Use the stock U1 settings makes a profile from Snapmaker's own presets for your nozzles
  in one press (the printer preset, its Standard process near 0.2 mm and each head's stock material), then
  Check it all works slices the sample 3DBenchy. Find installed U1 profiles now lists the stock materials
  for the 0.4 mm nozzle ("Generic PLA", "Generic PETG"), which were left out because their names don't
  say U1.
- Time-lapses: the printer's own recorded videos are listed under the flipbooks, to play or keep a copy on
  this computer, and any flipbook saves as a video file made in the browser.
- Add a spool from a photo: with an AI connected it reads the label and adds the spool; without one, the
  colour is measured from the photo and the form fills in.
- Clearer names in the sidebar: Files, Slice, Queue, Filament and Maintenance. Old links still work.
- Keyboard: G then a letter goes to a place (G F for Files, G S for Slice), Alt+1 to 9 for the first
  nine, and ? lists every shortcut. After a few visits the "Show me this screen" buttons and intro lines
  step aside; Preferences, Beginner tips brings them back.

## 0.20.9 (12 November 2026): Parts from an outline, gears, and an AI that watches the print

- Draw a part as an outline or profile, make gears, slice from the chat, and let your AI watch a print through the camera (#95)

- Draw a part and ask for it: the assistant pushes any outline up into a solid (with holes and
  rounded corners), spins a profile into a round part such as a cup or a knob, makes spur gears from
  their teeth and tooth size, and rounds the corners of boxes. It can trace an outline from a photo
  of a sketch. These shapes are exact, closed solids and can be cut like any other part.
- Ask the assistant to slice a model with one of your saved profiles: it reports the slicer's own
  time and filament figures and opens Confirm Print for the result.
- Print watch: switch it on from the AI screen and your AI looks at the camera every 5 to 60 minutes
  while a real printer prints, warns you on screen when something looks wrong, and pauses only if
  you allow it. Tested with stand-in cameras and AIs in the suite.

## 0.20.8 (11 November 2026): An AI assistant that uses your own AI

- Ask an AI assistant to explain, plan and work the printer, using your own AI (#92)

- Ask the assistant for a part with holes, slots or pockets: it builds a model from parts that are
  added, cut away or kept where they overlap, can use a model from your library as one of the parts,
  and drills round holes straight into a library model. A wedge and a torus join the simple shapes.
  The cuts are made on a 0.4 mm grid (coarser for a large part, and the answer gives the size); flat
  faces stay exact and edges round off by about one grid step. Checked: closed surfaces and volumes
  within 0.2% of the exact figure in the suite, and a plate with four holes and a pocket made through
  a full conversation in the browser.
- See what a message costs before you send it. The assistant shows about how many tokens the next
  answer reads and its price, from the service's list price or a price you type on the AI screen
  (Cost and limit), and starts from the service's own count once it has answered. Set a limit per
  request: a message over it isn't sent, and a request with several rounds stops before passing it.
  Plans and local models show no charge per message.
- Write to the assistant in any language and it answers in that language, keeping screen names,
  settings, file names and G-code as they are. Checked through a Claude plan with a question in
  Spanish.
- `tools/translate.py` translates the app's strings or a guide through the AI you connected, with
  code, placeholders and links protected, kept names checked and screen names translated once and
  reused. Checked through a Claude plan with five strings into Simplified Chinese.
- GitHub Models is off the list of key services: GitHub retired it on 30 July 2026. A saved
  connection to it is dropped and another connection takes over. 29 key services remain.
- The assistant's tests pass on machines without Claude Code installed (they failed on GitHub's
  test machines after the last release).

- An AI assistant, using your own AI: a Claude plan through Claude Code, a ChatGPT plan through Codex,
  an API key from any of 30 services, or a model on your computer (Ollama, LM Studio or another
  address). It reads the printer, files, queue, care list, spools, history and camera, homes, moves,
  cools and adjusts by itself, and waits for Approve before it heats, pushes filament, runs a macro
  or cancels a print. It makes simple shapes and scaled, turned or mirrored copies of models. Heater
  limits, the printer's size, homing, a 2 mm gap above the bed and read-only typed G-code hold in
  every setting, and it cannot start a print: it opens Confirm Print. Keys stay on your computer and
  out of backups. Verified with a real Claude plan on a demo printer; the 30 service addresses
  answered without a key. The assistant has since run on a real U1 and through a paid API key
  (13 November, `docs/testing.md`).

## 0.20.7 (11 November 2026): Receive colour-checker readings with their sensor identity and age

- Receive colour-checker readings with their sensor identity and age

- Colour-checker companions can send identified raw and calibrated observations through a versioned
  API. Each channel is assigned to one head on one printer; old, repeated, wrong-sensor and low-quality
  readings cannot appear as a current colour. The colour card shows each sensor's status and reading
  details. Assignments survive restart; readings do not. Pico firmware, guided calibration and optical
  advice in Confirm Print remain to build. Verified with synthetic messages and a Moonraker stand-in,
  not a physical colour sensor.

## 0.20.6 (9 November 2026): The 3D twin shows filament, spools and belts moving

- The 3D twin shows filament moving in its tubes, spools turning, belts running, the chamber light and heads docking, and the online demo accepts Feed and the lights

## 0.20.5 (9 November 2026): The 3D twin draws prints from their own layers

- The 3D twin draws prints from their own layers and shows where the head really is, the online demo's fleet bar works, and cards fill their screens without gaps

## 0.20.4 (8 November 2026): A shorter README, and a record of what ran on a real U1

- A shorter README with fresh pictures, and a dated record of what was tested on a real U1

## 0.20.3 (6 November 2026): Updates install while a print runs

- Updates install while a print runs, connections recover faster, and Settings lists only the optional extras
- Glass is the default look again, the sidebar shows what is happening, Check slicer reads Windows builds of Snapmaker Orca, and the plate has keyboard commands

**7 November 2026, the Glass look, a sidebar that shows what is happening, and Check slicer on Windows.**
Glass (frosted panels and the moving background) is the look a new copy opens in; a look you chose yourself
stays as you chose it, and Preferences → Appearance → Look still offers Workbench and Control room. The
sidebar now shows the live state of the printer you are looking at (a coloured dot, its name and a progress
line while it prints), a count on Overview of the printers that need you and on Care of the printers with
upkeep due, and, from two printers on, a small menu beside Printer to choose which one the Printer page shows.
Arrow keys, Home and End move through the items, `[` hides or shows the labels, "Tools & learn" folds, and with
icons only a label appears beside the item you point at or focus. Preferences → Appearance has a new Spacing
choice, Comfortable (as before) or Compact (less room around cards and sidebar items, same text size; the
Overview page is about 5 % shorter). In the plate editor, click the model view and use Shift + arrow keys to move the selected object (Alt for 0.1 mm, Ctrl or Cmd for 10 mm), Shift + Page Up/Down to lift it, R to turn it, comma and full stop to pick another object, L, D and F to lay flat, drop and fit, Delete to remove, and Ctrl or Cmd with Z, Y, D and S to undo, redo, duplicate and save; typing in a field doesn't trigger them, and the arrow keys alone still turn the camera. Check slicer now works with the Windows builds of Snapmaker Orca and
OrcaSlicer: read from Snapmaker's source, `--help` on Windows prints to a console window of its own, so a
program that reads the engine's output (Deja Vu1) got only start-up log lines and the check said "didn't answer
like OrcaSlicer's command line". When `--help` prints nothing readable and the engine exits cleanly, Deja Vu1
now asks it to write its settings file (`--export-settings`), accepts it only if the file has Orca's shape (a
version, `layer_height`, `nozzle_diameter`) and reads the version from it, with the line "this build prints its
help to a console window" in the result. Engine runs on Windows also no longer open a console window, and Snapmaker's U1 presets are also read from the slicer's own data folder (`system/Snapmaker`, which Snapmaker's source says holds a copy) when the program folder has none. The last 20 slices and their reports are now kept across a restart (`slice-receipts.json` in the data folder); a slice that was waiting or running when Deja Vu1 stopped comes back as failed with the cause "interrupted" instead of vanishing. Checked:
the new check against a stand-in engine that behaves as the Windows report showed (4 new tests), the restart receipts (6 new tests), the preset-folder fallback (3 new tests), the plate keyboard commands (5 source tests, and in Chromium on the library's sample model), and the
sidebar in Chromium in all three looks, light and dark, at 1366 px, 1000 px and 390 px (18 combinations: no page errors, no sideways scroll, every item named, hidden on the phone), with Spacing measured at 1366 px. Not checked:
the engine check on a real Windows computer (no Windows build could be run here) and a slice after it.

**6 November 2026, updates, connections and Settings.** An update no longer waits for a print, a paused
print or a printer that isn't answering: the printer holds the file it prints and runs it by itself, so Deja Vu1
restarting doesn't touch a print. From the moment an install is ready to restart, Deja Vu1 sends no printer
anything new (moves, heating, uploads, G-code and the camera's stop message are held back, the emergency stop
still goes through) and lets a command already on its way finish. A running slice gets up to 90 seconds to
finish, then is stopped cleanly. A print that finishes or is cancelled during the restart is still noticed, an
unfinished time-lapse carries on, and an automation rule that was already true does not fire again. The update
check no longer holds the lock that the launcher's "is it alive?" question needs, so a slow GitHub answer can't
make a healthy dashboard look stopped or a fresh update look dead; the first check waits 45 seconds after a
start; the launcher, the page and the offline page ask a new light route, `/api/app/alive`; a left-over staging
folder no longer blocks the next update; a second launcher waits instead of applying the same update twice;
and Stop keeps Deja Vu1 stopped for at most four hours (found by reading the code: the old rule could outlive a
Windows "Shut down" with Fast Startup, so the 5-minute check never started it). A printer link that was open
when the computer slept reopens at once, the live page reconnects when a phone is unlocked or the network
returns, and a printer on another network is explained in words. Settings > Modules became **Optional extras**
with six rows (Slicing, the low-latency camera, Dock status rings, the WLED bridge, the Home Assistant bridge, the
colour check); the camera, time-lapses and Continue on another device switch in their own cards, the print cost
prices moved into the Print cost card, and every other part of Deja Vu1 is always on (a copy that had switched one
off gets it back once). Checked with unit tests, a stand-in printer and the real launcher on Linux (a real
download, restart and health check took 7 seconds); not tried on Windows or macOS.

## 0.20.2 (6 November 2026): Check slicer says which engine builds have been run

- Check slicer says which engine builds have been run, and a changed engine waits for a new check

## 0.20.1 (6 November 2026): Slicing says why it failed, and one report holds the details

- Slicing says why it failed, and one report holds the details

## 0.20.0 (6 November 2026): Workbench

- Preferences, Appearance, Look: Workbench (the new default: flat panels with thin borders, small corners, numbers that line up, colour only for status, nothing moving behind the page), Control room (denser, squarer and grey, with colour only when something needs you) or Glass (the frosted look with the moving background).
- Every look works with the Light, Dark and System themes.
- Emergency stop has a deep red fill with white words in every look, so it always stands out.
- In the dark theme, overdue and due-soon tasks show their red and yellow again, and twelve tinted labels are easier to read.
- The Copy buttons on the command boxes and the twin's printing tag are easier to read.

Why a new default look. Design writing from 2026 lists the same signs of interfaces
made with AI tools: frosted glass with glows, purple or blue gradients, the same default
typefaces, pill-shaped controls, sparkle icons, cards inside cards and decoration that moves
for no reason (for example [925 Studios](https://www.925studios.co/blog/ai-slop-design-tells)
and [Superdesign](https://superdesign.dev/blog/why-ai-design-looks-generic); these are blog
posts, not studies). Deja Vu1's Glass look had most of them. Guidance for operator screens
points the other way: neutral surfaces, colour kept for status, density where the readings
are, precise readouts over decoration (the ISA-101 approach described by
[Control.com](https://control.com/technical-articles/going-gray/) and the
[ISA blog](https://blog.isa.org/the-high-performance-hmi)). Workbench and Control room follow
that guidance in `frontend/looks.css`; nothing was copied from another product.

How it was checked, and a correction to 0.19.0. `theme-boot.js` sets `data-ui` before the
page is drawn. A Chromium pass measured every piece of text against the flat background
behind it on all 16 places at 1366 px, for each look in light and dark: none below WCAG AA in
Workbench or Control room, and in Glass only a disabled button (WCAG sets no contrast
requirement for disabled controls). The 0.19.0 check of the dark theme read some colours
wrongly (the `oklch()` and `color(srgb ...)` formats), so it reported no failures where twelve
tinted labels were still mixed with white; the check now converts every colour through the
browser, and those labels are fixed here. Grouped dark rules that carried an id had hidden the
overdue and due-soon tints; `tests/test_looks.py` now fails on an id inside a group. The
README's older screenshots still show the Glass look; the new picture of the three looks is
`docs/img/looks.jpg`. Not seen on a real phone, Windows or macOS.

## 0.19.0 (6 November 2026): Find your way

- A sidebar on the left lists every place: Overview, Printers, Printer, Library, Prepare, Jobs, Materials, Care, Settings and Preferences, with Automations, the farm desk, layer heights, Photo studio, the practice farm and games under Tools & learn. It folds to icons, and phones keep the bottom bar.
- Every page has its own link. Back and Forward move between pages, a refresh stays where you were, and a copied link opens the same page on another browser.
- The print queue has its own place, Jobs, and search uses the new names.
- Preferences, Appearance, Theme: Light, Dark, or System to follow your computer. The choice is applied before the page is drawn, so a reload doesn't flash the other theme.
- In the dark theme, filament swatches, camera pictures and the 3D print keep their real colours, and a black filament keeps a thin outline so you can see it.
- Confirm Print says when a file is no longer in your files, instead of showing a server error.

How the sidebar is built. Each sidebar place opens an existing screen and, where the
screen is in parts, one part of it (`frontend/rail.js`), so no card moved: remembered
screens, tours, search places and another device's handoff still resolve. Links are
`#/<place>` (for the Printer page `#/printer/<printer id>`); old screen names such as
`#/files` or `#/maintenance` open the matching place. Checked in Chromium at 1366, 1024
and 390 px: all 16 places, Back, Forward, a refresh, a copied link and an old link, with no
page errors (`tests/test_rail.py` keeps every place pointing at a real screen and part).

How the dark theme was checked. `frontend/theme-boot.js` runs in the page head, before
the page is drawn, and sets `data-theme` on the page; `frontend/dark.css` (loaded last)
holds the dark colours. A Chromium pass on all 16 places, at 1366 and 390 px, measured every
piece of text against the flat background behind it: the first dark version had 95 places
below WCAG AA (4.5:1, or 3:1 for large text), the released one has none. Text on gradients
and inside canvases was checked by eye in screenshots, not measured. The colour tokens and
each accent's dark text shade are measured in `tests/test_dark_theme.py` (4.5:1 or better
on every dark panel). Light stays the default. Not yet seen on a real phone or on Windows
or macOS.

## 0.18.0 (5 November 2026): Checks you can trust

- Watch-only mode (Settings): the server refuses every command to your real printers, so nothing moves, heats, prints or changes. You still see everything, the camera works, and emergency stop always goes through.
- The print health score is held below fair, and reads Can't start, whenever Confirm Print would refuse the start. A wrong material now costs points like a wrong colour.
- A spool with no known weight shows Weight unknown instead of 0 g. Weights say whether they were weighed or estimated, Spoolman imports keep unknown weights unknown, and every spool has a Weigh button.
- A finished print is charged to the roll its head had when the print started, even if another roll was picked during the print. Recent charges can be moved to another roll.
- After a print ends, the next queued print waits until you press Part removed, bed clear for that printer and that print. Confirm Print and Needs you remind you too.

Watch-only mode, and where it is enforced. The refusal happens where Deja Vu1 talks
to a printer (`backend/moonraker_client.py`): while the mode is on, its HTTP requests may
only read (GET, plus the status query and emergency stop Moonraker takes as POSTs) and its
WebSocket calls may only be the read methods it uses. So a screen, an automation rule or
the queue cannot send a command another way. Printer commands sent from the page are
refused first with the same words (409, `watch_only: true`). `DEJAVU_WATCH_ONLY=1` keeps it
on for one start. Tested against the stand-in Moonraker in `tests/fake_moonraker.py`:
pause, cancel, home, the console and a start were refused and no write reached it, while
emergency stop went through (`tests/test_real_printer.py` `TestWatchOnly`). Not yet run on
a physical U1.

Three trust problems reproduced by research, now fixed: a file needing PLA, with PETG
loaded in the same red, was refused by Confirm Print while the health dial read 100 / good
(`tests/test_print_gate.py`). A Spoolman spool with no starting weight was stored as 0 g, the
same as an empty roll; Spoolman's own `remaining_weight` is the starting weight minus the
used weight, or none when the starting weight is unknown (Spoolman `eccb05e`,
`spoolman/api/v1/models.py`, checked 5 November 2026). Spools an older import saved as 0 g
go back to Weight unknown on the next import, unless they were weighed here. A finished
print was charged to the roll assigned at the end, not the one loaded at the start; the
start-time map is now saved when a real printer starts a print and kept through a restart.
A print Deja Vu1 did not see start is not charged to an assigned roll.

Bed clearance: a print that finishes, fails or is cancelled leaves that printer's bed
waiting to be cleared. The confirmation is tied to the printer and to the print that ended
last there, and is saved in `print_queue.json`. Nothing in that printer's queue starts,
by hand or by itself, until it is given. Prints started outside the queue are not stopped;
Confirm Print warns instead.

## 0.17.0 (2 November 2026): Wherever the printer is

- Find printers now looks from every network connection this computer has. Look further also tries the address ranges a second router or mesh system often uses, and your Tailscale network, including home networks a device there shares.
- If a saved U1 stops answering, Deja Vu1 looks for its serial number at a new address and switches to it by itself, then tells you.
- Settings, Away from home explains how Snapmaker's app reaches a printer on another network (through Snapmaker's cloud) and the three ways Deja Vu1 does it without a cloud.
- A printer's readings keep reaching the page even when one of Deja Vu1's own checks fails, so the twin no longer freezes while the printer prints.
- If a printer's own updates stop mid-print while the connection stays open, Deja Vu1 reads it directly every 2 seconds, and the twin says so.
- A U1 is also recognised by the model name its software reports, so the twin always draws it.
- Print a file lists the files already on the printer. Copy to my files brings one over so Confirm Print checks it; the printer's own queue shows too.
- Bed mesh has a 3D view you can turn.
- With the community Extended Firmware, the printer's camera plays as WebRTC video. Elsewhere the picture stream works as before.
- A printer without a temperature history shows the chart from live readings instead of an error.

How Snapmaker's app reaches a printer on another network, and what Deja Vu1 does.
I looked up how Snapmaker's phone app and Snapmaker Orca reach a U1 that isn't on
the same network. Snapmaker's quick start for Snapmaker Orca (wiki.snapmaker.com,
checked 2 November 2026) describes two binding modes: in Cloud mode "the printer and
computer are not required to be on the same local area network" and the ports include
MQTTS 8883; LAN mode needs the same network. Snapmaker's printer software matches: its
Moonraker talks to a local MQTT broker and a separate Snapmaker program carries the cloud
link and the link mode "cloud" or "lan" (u1-moonraker a308cfa,
`components/client_manager.py`, `lava/moonraker.conf`). So the printer connects out to
Snapmaker's servers and the app meets it there. Deja Vu1 has no cloud and Snapmaker's
cloud protocol is not published, so it does not use it. Instead, the side at home connects
out through Tailscale (Away from home), and finding a printer now covers every network
the computer is on, the ranges home routers often use, and the Tailscale network:
online devices and the home networks they share (`tailscale status --json`, fields
checked in Tailscale 57ca6e1 `ipn/ipnstate/ipnstate.go`; `tailscale set
--advertise-routes` and `--accept-routes` in `cmd/tailscale/cli/set.go`). An earlier
version found my U1 on what looked like another network most likely because the
two networks were one home network under two Wi-Fi names, where the printer's mDNS
announcement still reaches the computer; this is not verified.

The twin that didn't move. My U1, joined mid-print, showed a twin that
didn't move. A stand-in U1 replaying a real G-code file mid-print through the real
connection code followed correctly ("In step with the printer, within 0.1 mm" in
Chromium), so the cause is something a physical U1 does differently, not yet seen. Three
ways a real printer could freeze the page are closed: the live feed published a reading
only after its own checks ran, so one failing check stopped all updates for that printer
(the reading now goes out first, `tests/test_live_feed_robust.py`); a status stream that
goes quiet mid-print while the socket stays open is now noticed after 5 s and the printer
is read directly (`tests/test_printer_extras.py` TestQuietStream); and a U1 is also
recognised by `product_info.machine_type`. The next report from my computer will
show which, if any, it was: failing checks are written to the logs once a minute.

WebRTC camera: the Extended Firmware lists its camera in Moonraker as
`webrtc-camerastreamer` at `/webcam/webrtc` (SnapmakerU1-Extended-Firmware 36fbd40). Its
signalling was read from the camera program it builds (paxx12/v4l2-mpp 87bda8e,
`apps/stream-http`; GPL-3, protocol only, no code copied). Tested against the stand-in's
signalling; video from a real camera has not been tried.

Checked here: the new code against the simulated printer and the Moonraker stand-in
(`tests/test_refind.py`, `tests/test_webrtc_relay.py`, `tests/test_printer_extras.py`,
`tests/test_live_feed_robust.py`), the pages in Chromium at 1366 px and 390 px. Not yet
tried: a physical U1, a real Tailscale subnet route, a real second router, and WebRTC
video from a real Extended Firmware camera.

## 0.16.0 (2 November 2026): Everything your printer offers

- Temperatures has a chart of every heater and sensor over the last 5, 10 or 20 minutes, from the printer's own record when it keeps one.
- Bed mesh shows how flat your bed measured as a coloured map, with the spread from lowest to highest point. Probe again, load a mesh the printer saved, or stop using it.
- Macros that take settings, such as a temperature, are marked with … and open a small form with the macro's own defaults.
- Fans, lights and sensors: set the printer's other fans and its lights, switch each filament sensor on or off, see whether filament is in, and check the endstops.
- On a U1, Feed runs the printer's own automatic feeding for a head. The printer picks the right feeder and channel itself.
- The G-code console suggests every command the printer knows, with the printer's own description.
- Print a file on the Printer page: add a G-code file, preview it and start it through Confirm Print without leaving the page.
- A printer waiting for work looks ready: Pause and Cancel appear only during a print; otherwise you see Print a file and Warm up. Heaters at rest say not heating instead of showing an empty bar.
- Your printers: calm cards without coloured tints, the readings in one row, a quiet Open printer button, group commands that appear once you tick a printer, and Add a printer folded to one button.
- The twin's bed no longer flickers while the model turns, and it looks like the real U1 plate: bronze-brown, with its markings.
- Settings, Modules: switches move at once and the list stays put. Modules are grouped and can be searched.

Where the new readings come from. Every reading is the printer's own answer,
read from Moonraker's endpoints: `server/temperature_store` (one reading a second,
20 minutes), `printer/objects/query` for the bed mesh, the macros' own text and the
feeder variable, `printer/query_endstops/status` and `printer/gcode/help`
(`backend/printer_extras.py`). Every new button is checked in `printer_control.py`
before any G-code: fan speeds `SET_FAN_SPEED` only for the printer's `fan_generic`
fans, lights `SET_LED`, sensors `SET_FILAMENT_SENSOR`, saved meshes
`BED_MESH_PROFILE LOAD=` or `BED_MESH_CLEAR` (not during a print), macro settings
only those the macro's text reads and only as one word each, so a value can't add a
second command. The fan, light, sensor and feeding names follow Snapmaker's
published U1 configuration (u1-klipper `lava/printer.cfg`: `cavity_fan`,
`cavity_led`, `e0_filament` to `e3_filament`, the `AUTO_FEEDING` macro and its
`_FILAMENT_FEED_VARIABLE` table). Deja Vu1 doesn't name a feeder module or channel
itself; it shows the ones the printer reports and runs the printer's own macro. The
printer's output pins are shown and never switched: on the U1 they are the heads'
heater switches.

The twin's bed: measured frame by frame while turning the model 2 px at a time
(software rendering): the jagged flicker seen through the door came from the case's
inside floor and the hidden frame's base plate, both topped at 40 mm, drawn at the
same height. The base plate now stops 1.5 mm lower. In the door area the
back-and-forth change between frames fell from 15.5 to 3.9; what is left is the
ordinary shimmer of moving edges. The plate's colour and markings follow Snapmaker's
shop photo of the U1 textured PEI plate (checked 2 November 2026).

Checked here: the new readings and commands against the simulated printer and the
Moonraker stand-in (`tests/test_printer_extras.py`), the Printer page, Your printers
and Modules in Chromium at 1366 px and 390 px. Not yet tried: any of this on a
physical U1, and whether the shipped U1 firmware's configuration still matches
Snapmaker's published one.

## 0.15.0 (2 November 2026): Always there

- Started without a window, Deja Vu1 0.14.0 lost the answer to every button you pressed, so buttons said the dashboard server might not be running. Every button gets its answer again, and what Deja Vu1 writes goes to files in its logs folder.
- Every way of starting Deja Vu1 (the double-click files and the paste blocks) runs it without a window, so closing a window doesn't stop it.
- On Windows, Deja Vu1 now starts by itself when you sign in and after the computer wakes, and Windows checks every 5 minutes that it is running. Stop in Settings keeps it stopped until you start it again or restart the computer.
- If Deja Vu1 keeps running but stops answering, it is restarted after about 2 minutes. If it stops, it starts again within seconds.
- The page you see when Deja Vu1 isn't answering waits and reconnects on its own first, then offers a Start Deja Vu1 button. The paste-in commands are the last thing on it.
- A printer's own camera shows as a live picture, up to 15 a second, on the Printer page and Overview. The camera starts faster, uses the picture address the printer gives and tries the printer's web port too.
- Deja Vu1 reaches the printer through either port it answers on, 7125 or the web port 80, and switches by itself when one doesn't answer.
- A button whose answer is lost says it isn't known whether the printer got the command, so you check before sending it again.
- Settings, Version & updates, Copy a report for help: version, how Deja Vu1 started, the checks, the printer link and recent notes, ready to paste. Keys and passwords are left out.

What went wrong, and the evidence: on my own computer (2 November 2026),
after pasting the Start block the dashboard loaded, but moving or homing "didn't go
through", connecting kept asking whether the dashboard server was on, and a reload
showed the offline page. The 0.14.0 background start runs the server with
`pythonw.exe` and no console on Windows, so Python starts it with no output streams
(`sys.stderr` is `None`). The server wrote one line per command to `sys.stderr`
while sending the reply, so every command (POST) raised an error and the browser's
connection closed with no answer; pages and readings (GET) were not logged and kept
working. Reproduced on Linux by starting the server with its output streams closed:
`POST /api/printer/control/jog` got no reply (curl status 000), and the same request
answers normally after this change (`tests/test_no_window.py`). Also found: on Windows
the server's "reuse address" option lets a second copy take the same port at the same
time; it now holds the port exclusively. Not yet known: whether my reload
landed on the offline page because the server had stopped (the new logs and Copy a
report for help will show it). Linux checks made here: a killed server was back in
2 seconds, a frozen one restarted after 2 minutes 22 seconds, Stop was respected by
the 5-minute check, `deja-vu1://start` started Deja Vu1 through the desktop's own link
handler, and the offline page in Chromium went back to the dashboard by itself.
Not tested on Windows or macOS: the Task Scheduler task, the Windows link
registration, the macOS link app and LaunchAgent restart, Quick Edit switching off.

## 0.14.0 (1 November 2026): Your printer, its own page

- Each printer has its own page (Printer, where Control was): the 3D twin with the camera and a Move pad beside it, temperatures with PLA, PETG and TPU warm-up buttons, extrude and retract, speed, flow, part fan and pressure advance, the printer's own macros and bed mesh, motors off, the G-code console and an emergency stop. Opening a printer goes there.
- Overview is a page of cards about now: Needs you, Right now, the camera, temperatures, quick control, your printers, maintenance and totals.
- The camera and time-lapses moved from Settings to the printer page, and the camera picture refreshes as fast as the printer makes pictures.
- The name you gave the printer on the printer itself is shown everywhere. Connected is green, a ready printer says Ready, and the printer button in the top bar shows its state, progress and finish time.
- Deja Vu1 keeps running after the PowerShell or Terminal window is closed, and the Start block also starts it at sign-in.
- The twin keeps the head inside the printer while it homes, no longer flickers while it turns, has a Turn slowly button, and lets you drag the real head with Move head.
- Slicing shows Layer heights per head under the slice bar and loads your tools by itself; the slicing cards no longer run into each other.
- A finished print sets off the background dots and a message, with no pop-up to close.
- Automations: rules for a percentage, minutes left, a layer, an error or a lost printer; actions to turn the heaters off or run a printer macro; ten examples to start from.
- Care: Not now snoozes a due task without hiding it; a recorded nozzle swap updates that head's nozzle for slicing.
- Preferences has its own tab: units, the screen to open on, the Move step, cameras, the finish celebration and your warm-up temperatures.
- Notifications and remote access explain how to set them up; Look on this computer is short and clear; phones get a tighter layout without the computer-only tools.
- One phone that pairs twice is listed once, and the version history reads as app news.

The new movement, extrude, tuning, macro, bed mesh and emergency stop commands were tested against the simulated printer and the Moonraker stand-in. Not yet tried: the background start on Windows and macOS (tested on Linux).

## 0.13.8 (1 November 2026): A page of its own for each printer

- Give each printer its own page with full controls, and make Overview a page of cards

## 0.13.7 (31 October 2026): Make updates finish every time, and say plainly when Deja Vu1 is ready

- Make updates finish every time, and say plainly when Deja Vu1 is ready

## 0.13.6 (31 October 2026): Keep every part drawing with a real printer, and reload pages after any update

- Keep every part drawing with a real printer, and reload pages after any update

## 0.13.5 (31 October 2026): Keep the dashboard reachable: start with the computer, restart after a crash

- Keep the dashboard reachable: start with the computer, restart after a crash

## 0.13.4 (31 October 2026): Get ready for a real U1: connection, controls and the twin following the head

- Get ready for a real U1: connection, controls and the twin following the head

## 0.13.3 (31 October 2026): Make the 3D twin match the production U1 in Snapmaker's photos

- Make the 3D twin match the production U1 in Snapmaker's photos

## 0.13.2 (30 October 2026): Product page wording

- Updated wording on the product page.

## 0.13.1 (30 October 2026): Housekeeping

- Behind-the-scenes housekeeping. Nothing in the app changed.

## 0.13.0 (28 October 2026): in step with the print

- The 3D twin follows the print's own G-code. The preview of the running
  file (`backend/print_preview.py`) now carries a timeline: where the nozzle is
  after each move, which byte of the file that move ends at, and when it happens
  by the file's own feed rates. On a real printer Deja Vu1 now also reads
  Klipper's `motion_report.live_position` (where the nozzle is now; `toolhead`'s
  `position` is the last command and runs up to a second or two ahead) and
  `virtual_sdcard.file_position` (the byte read up to), both named in Klipper's
  `docs/Status_Reference.md`. Each reading looks for the nozzle along the path
  just before that byte, which fixes the moment in the file; between readings
  the nozzle runs along the G-code at the pace the printer has been keeping, and
  each reading pulls it back into step over a third of a second. The walls
  appear where and when they are laid (each bit of wall carries the time it is
  printed), the plastic just laid glows for three seconds, and a move the file
  doesn't hold (a tool change, a purge, a park) shows the live position instead.
  A line under the twin says whether it is in step. Tested in Node against the
  two-Benchy sample with a printer simulated from the same file: one reading
  finds the moment exactly, and with readings four times a second and the
  printer at 0.8 times the file's speeds the playhead stayed within 0.016 s.
  The simulated printer, which reports no live position, is followed from its
  progress. A U1 that prints a file's T1 on another head (`extruder_map`) now
  colours the walls by the head that prints them.
- Colours from any slicer, on four heads: `backend/colour_map.py` reads which
  filaments a project actually uses (each object's and part's filament, per-feature
  settings, height ranges and the colour painted on each triangle) and suggests a
  head for each: unused ones are dropped, four or fewer keep a head each, and more
  than four are grouped by how alike they look (OKLab), never putting two
  materials on one head while another grouping exists. With a printer connected,
  **Match the printer's heads** sends each colour to the closest loaded head. A
  new panel in Files, **Colours on the U1's heads**, shows the four heads and a
  row per filament to change; **Save a copy with these heads** writes a project
  that uses at most four (`GET /api/colours/plan`, `POST /api/colours/apply`).
  The painted-triangle format, the per-feature setting names and how Orca opens
  PrusaSlicer files were read from OrcaSlicer's source (commit `97e6c71`). The
  converter applies the plan by itself to a project with more than four filaments,
  so a five-colour MakerWorld project converts instead of only warning, and the
  slicing workspace points to the panel instead of refusing with "more material
  slots". A new sample, `sample_makerworld_five_colours.3mf`, is a Benchy painted
  in five colours with a sixth, unused slot. Opening a saved copy in Snapmaker
  Orca has not been tried.
- More slicers: the converter now takes projects from Creality Print, QIDI
  Studio, Flashforge's Orca and other OrcaSlicer forks (recognised by their
  project settings) and from PrusaSlicer, whose own layout Orca opens with its
  paint and per-object extruders (its colours are listed for you to load).
  **Pick up where you left off** also finds recent projects from Bambu Studio,
  Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer
  (folder names from each project's `version.inc`; PrusaSlicer's
  `PrusaSlicer.ini`), and a profile made from your Orca presets can now set a
  filament for each of the four heads. Cura's `;TYPE:WALL-OUTER` and
  `;TYPE:SKIN` (read in CuraEngine's `gcodeExport.cpp`) are drawn in the twin.
- Slicing, clearer: in the slicing workspace, converting a project made for
  another printer and fitting its colours now sit under the slice bar instead of
  inside the folded "Source & import information".
- Notifications: a repeated message counts up (×2, ×3) instead of stacking, a
  long message stays longer (about a quarter of a second a word, nine seconds for a
  problem), a hairline shows the time left and stops while you point at it, a
  message that arrives while the tab is hidden waits for you, a bubble can be
  flicked away on a touch screen, and the list survives a reload in the same tab.
  "Open the same here?" moves into the orb after nine seconds, button and all.
- Faster, tidier: large JSON replies (a print's preview, the file list) are
  sent compressed when the browser accepts it: the two-Benchy preview drops from
  842 KB to 271 KB. File names wrap after `_`, `-` and `.` instead of mid-word,
  and search fits its placeholder.

**27 October 2026, planning folders moved out of this repository.**
The same change brought the colour checker design in
[`docs/hardware-modules.md`](docs/hardware-modules.md) up to date.

**27 October 2026, launch film version 18.** The product page and the README now
show a 75-second film (version 18) in place of the 60-second version 17. It tells
the same story with no new information, at a calmer pace: the music slower, each
caption on screen longer, fewer things moving at once, and the scenes filmed again
from the 0.12.0 app with slower cursor moves. It shows 920 automated tests (a full
run passed on 27 October 2026).

## 0.12.0 (27 October 2026): one thing at a time

- One part of a screen at a time: Overview (Right now, Live readings,
  History & upkeep), Printers (Your printers, Farm desk, Practice farm), Files
  (Your files, Slicing, Layer heights), Care (Upkeep, Filament & colour) and
  Settings (This copy, Look & feel, Features, Phone & away, Alerts & smart home,
  Camera) open on their first part, with **Everything** for the full page. Measured
  at 1366 px: Settings went from 8,803 to 4,643 pixels tall, Printers from 4,233 to
  1,544, Files from 3,047 to 1,410. Cards are sorted by id or title (`app.js`
  `SECTIONS`), so cards drawn later find their part and a card no rule names joins
  the first one. Search, tours and links open the part that holds their target.
- Get ready to slice. Files → Slicing starts with five steps: turn on, find the
  slicer, check it answers, pick presets, add a model. **Find it for me**
  (`POST /api/slicer/find`) lists Snapmaker Orca and OrcaSlicer programs in the
  usual install folders, one level deep, skipping installers, archives and project
  files; nothing runs until **Use this**, which saves the path and checks it. With
  nothing found it links both slicers' GitHub release pages. Walked through in
  Chromium with a stand-in program; no real Windows or macOS install searched yet.
- Other Klipper printers (`backend/machines.py`). A printer without Snapmaker's
  `print_task_config` is described from its own report: volume from the toolhead's
  `axis_minimum` / `axis_maximum`, heads from its extruders, kinematics and nozzle
  from `configfile` settings (Klipper `ee2c6fb`). The pre-flight and Confirm Print
  check files against that printer; an unreported size turns the bounds check off
  with a warning. Its card says "untested type"; the twin card shows its facts
  instead of a U1. Tested against the Moonraker stand-in playing a one-head
  235 × 235 × 250 mm printer; no physical non-U1 printer.
- Search fixed: `finder.js` compared titles that explain.js had given an ⓘ
  button, so 55 of 58 "Go to" places opened nothing. Titles are compared without
  it; `tests/test_finder.py` checks every place names a real card.
- Wording: "Auto-print" reads "Slicing" wherever a person sees it (the module
  id stays `auto_print`). The greyed-out Slice button on a plate says why and links
  the set-up.
- Smaller downloads: the unused version 1 and 16 web films left
  `frontend/media/` (masters stay in `marketing-library/07-videos/`): the update
  package is 56 MB instead of 74 MB.
- Not verified: a non-U1 printer, the slicer search on Windows
  or macOS, real phones. With software graphics, the 3D twin in view costs about
  460 ms a frame on both 0.11.1 and this version; real GPUs unmeasured here.

## 0.11.1 (27 October 2026): Tidier code and clearer wording

- Tidier code and clearer wording across the app.
- The quick tour, sheets and 3D twin run more smoothly.

## 0.11.0 (26 October 2026): your phone, from anywhere

- Away from home: Settings → Away from home now does the setup. It finds
  Tailscale on this computer (`tailscale status --json`), and **Turn on Away from
  home** runs Tailscale's own `tailscale serve --bg --yes http://127.0.0.1:<port>`,
  which shares the dashboard privately with your own Tailscale devices at an
  `https://<computer>.<tailnet>.ts.net` address. Funnel (public sharing) isn't
  used. If the tailnet hasn't switched HTTPS on, the link Tailscale prints becomes
  a button and the card checks again every few seconds until it is done. Then it
  shows the address and a code to scan, with the one-time pairing code in it.
  **Stop sharing** runs `tailscale serve --https=443 off`. Formats were read from
  Tailscale's source (`ipn/ipnstate`, `ipn/serve.go`, `cmd/tailscale/cli`).
- Only this computer can switch it. `POST /api/remote/share` and `/stop`
  answer 403 unless the request is from this computer at `localhost`. Tailscale
  Serve passes on the phone's own Host header (`ipn/ipnlocal/serve.go`), so a
  phone through the share isn't taken for this computer and the device lock
  still applies.
- Installable away from home: the shared address is https, so Chrome on the
  phone installs Deja Vu1 without the home-network setting.
- The printer itself: the remote guide covers the Extended Firmware's
  experimental Tailscale option, which lets a computer elsewhere add the printer
  by its Tailscale address.
- A glass orb: the notification orb loses its centre dot. The whole
  translucent sphere carries the colour (blue at rest, green, amber or red for a
  message) and glides between them; unread messages make it glow softly.
- Verified: unit tests against a stand-in `tailscale` program in Tailscale's
  formats (not connected, connected, HTTPS approval, sharing, stopping, its own
  refusal) and through the real server (a phone's or a tailnet request is refused
  with 403); Chromium at 1366 px and 412 px. Not verified: a real Tailscale
  account, phone or printer.

## 0.10.0 (26 October 2026): connections you can count on

- Printer connections checked against the printers' own code: every
  connection path was read against Snapmaker's `u1-moonraker` (`a308cfa`, still
  the newest), Snapmaker's `u1-klipper` (now `93cb12f`, firmware 2.0.0) and the
  community Extended Firmware (`417e639`, with its camera service `v4l2-mpp`
  `9279584`). These are GPL-3 projects and Deja Vu1 is MIT, so no code was
  copied: the addresses, login rules, camera paths and message formats were
  matched to what their code does.
- Printers with a login: the Extended Firmware's "Web Authentication"
  switches off Moonraker's trusted-network rule and creates an `admin` user
  with a random password. **Add a printer** and setup now offer a sign-in when
  a printer asks for one: `POST /access/login`, then `GET /access/api_key` with
  that token (both from Moonraker's `authorization.py`). Only the key is saved;
  the password is used for those two requests and never stored or logged
  (`POST /api/printers/login`).
- Addresses as people type them: `192.168.1.50` or `u1.local` become
  `http://…:7125`; the address boxes no longer insist on `http://`.
- Camera: pictures come first from the camera Moonraker lists
  (`/server/webcams/list`; the Extended Firmware publishes
  `/webcam/snapshot.jpg` there), then from Snapmaker's own monitor. The monitor
  request now carries the integer `req_id` that `repeater.py` expects, waits
  past its 10-second limit, and a `{"state": "failed"}` reply is shown as a
  failure instead of being taken for success. If both fail, both reasons are
  shown. A listed camera address is only ever fetched from the printer itself.
- Find my printer's camera (Settings → Camera, `POST /api/camera/find`)
  tries the listed camera's MJPEG feed (`/webcam/stream.mjpg` on the Extended
  Firmware), checks that a picture really arrives and saves it.
- Firmware 2.0.0 file names. Klipper ends a command's arguments at `#`, `*`
  or `;` (`klippy/gcode.py`), and 2.0.0 refuses the resulting empty name. Start
  now refuses such a name first. The app's own uploads already
  replace those characters.
- A simpler phone: the strip under the header (search, Camera, Set up &
  help) and the line under the tab bar move into **More**, which becomes a
  sheet: search, Care, Automations, Photo studio, Games, Settings, then Camera,
  Show me this screen, Help & setup and Install app. The demo notice is one
  line, the print bar is one row (hidden on Control, which has its own
  buttons), the status strip steps aside while the print bar shows the same
  thing, and "Needs you" keeps its buttons beside each item. Cards that belong
  to the computer stay there: the desktop app, the update commands, recovery
  folders, remote-access setup, slicer paths, Stop and the phone QR code.
  Settings shows the newest two versions and the first six modules, with one
  tap for the rest. Measured at 390 px wide against 0.9.0, the page
  is shorter on every screen: Settings 16,779 → 9,952 pixels, Overview
  5,825 → 5,062, Files 5,154 → 4,775, Care 4,959 → 4,542, Control 2,470 → 2,091.
- Install on Android. Chrome installs a web app only from a secure address
  (Chromium `installable_evaluator.cc`): HTTPS with a valid certificate,
  localhost, or an address in its "Insecure origins treated as secure" setting
  (`chrome://flags`, available on Android). A phone opens Deja Vu1 at a plain
  home-network address, so Chrome offered only a shortcut. **More → Install
  app** (and Settings → Install on this phone) now detects the case: a one-tap
  Install button when Chrome allows it; otherwise the exact setting and this
  computer's address with copy buttons; Safari's Share steps on iPhone; and the
  HTTPS tunnel as the other route.
- One dot colour: while a print ran, the dots filled from the bottom in the
  filament's colours, which read as an orange line over black. Every dot is now
  one colour, the colour set's own unless **Settings → Appearance → Dot colour**
  picks another (seven presets or any colour).
- Wording: the app, the product page and the link-preview image no longer
  carry testing-status notes. Demo data stays labelled as demo data. The
  README's Current status keeps the full record.
- Verified: the full suite, Chromium at 1366 px and at 412 px (the Pixel 6 Pro's
  width) on the local server, a network address and the static online demo.
  Not verified: a real Extended Firmware camera, a real Android
  install through the Chrome setting.

## 0.9.0 (25 October 2026): updates that install every time

- Fixed: 0.8.0's Install button could never install. Its check for running
  slice jobs read the job list wrongly and crashed with a server error before
  anything was downloaded, on every copy and every channel (reproduced with the
  real 0.8.0 release). The check was fixed on `main`, and now a check that fails
  this way is logged and no longer blocks the update that fixes it. 0.8.0 copies
  need one manual update (the one-paste command below); from 0.9.0 on the button
  works. Tested end to end on Linux: a downloaded copy installed the published
  release and the newest files from GitHub, then restarted.
- A release with every merge: the release workflow now runs on every merge
  to `main`. If `VERSION` is new it publishes it; otherwise it numbers the next
  patch release, writes it into `VERSION`, `frontend/versions.json` and this
  changelog, commits that to `main` and publishes it. Automatic checks for
  releases now run every hour instead of once a day.
- Update with a command: one paste for PowerShell or Terminal stops Deja Vu1
  in Documents (politely through the new stop action, or by ending its server
  process on older copies), installs the newest release over it and starts it.
  It is in the README, the getting-started guide, the product page and Settings,
  and `tests/test_install_blocks.py` keeps every copy identical. The Mac/Linux
  block was run on Linux against the real 0.8.0 release; the Windows block has
  not been run on Windows yet.
- Look after this copy. Settings → Version & updates gains Restart, Repair
  files (the newest published files go back over the app, even at the same
  version; data untouched), Safety copy now and Stop (from the computer it runs
  on only). A failed install opens the update command.
- A second launcher opens the first. Starting Deja Vu1 while it already runs
  opens the running copy instead of failing with a misleading Python message.
- Shorter words: the About card and the update card say less, more plainly.

### Also in 0.9.0: your phone by QR code, help on every card, a nine-stop tour, clearer demo printers

- Your phone, by scanning a code: Overview → Connect your phone (also in
  Settings and setup) shows a QR code of this computer's address with a
  one-time pairing code in it. The phone's camera opens the dashboard and the
  phone pairs itself; the sheet on the computer says when it has. Typing
  stays possible, with the colon picked out, because a dot in its place
  (`10.0.0.10.8000`) or a missing `http://` makes phones search the web and
  show unrelated pages about routers. Help covers the firewall, guest Wi-Fi,
  VPNs and computers with more than one address. A phone arriving by the code
  skips the computer's setup. The launcher window draws the code too.
  `backend/qr.py` makes the codes with the standard library only.
- A quick tour of nine stops replaces the 53-stop tour of every screen. A
  glass callout with a pointer and a pulsing beacon glides from stop to stop
  across screens, and the page stays clickable. Every screen has a "Show me
  this screen" button with one to four more tips. Version tours use the same
  callouts.
- Help on every card: a small ⓘ sits after each of the 65 card titles. Press it, or the
  title itself, for a short note: what the card is, how you use it, and sometimes a tip.
  Words such as G-code, slicer, 3MF or heads are underlined in the notes; press one to see
  what it means right there. Settings → Your space → What the words mean lists them all, and
  Ctrl+K finds it. Each screen's intro line, setup and the update step are shorter and plainer,
  with the fine print folded under "More about…". `tests/test_explain.py` checks every note
  still matches a card and keeps the wording free of filler.
- Demo printer 1, 2 and 3: the pretend printers were called U1 · Workshop,
  Studio and Garage, which read like parts of the app. Saved records still
  match (their ids did not change).
- Fixes found by pressing every button on every screen: installing an
  update failed with a server error before it started (the slicing check
  misread its job list); if setup closed some other way, the header and tabs
  stayed hidden; the online demo's "Mark done" showed an error; tour stops
  could sit under the sticky top bar; the first screen lacked its "Show me this
  screen" button; the 3D twin kept drawing while out of
  sight (about a CPU core in software WebGL), and now draws only when seen.
- Launch film version 16, 16:9 only, now on the product page and in the
  README: the 3DBenchy, the quick tour and scanning onto a phone. By the
  owner's decision the "V2" films and 9:16 cuts are set aside.
- Tested: 867 automated tests; QR codes identical, module for module, to
  python-qrcode across 872 cases and read back by zxing-cpp and OpenCV; the
  phone flow end to end in Chromium (a computer page and an iPhone-sized page
  on a network address); every visible button on every screen at 1366 and
  390 px and on the online demo. Not tested: a real phone camera scanning the
  code, a real home network, Windows' firewall prompt.

### Also in 0.9.0: install in one paste

- README, getting started and the product page now lead with copy-and-paste
  install blocks: PowerShell for Windows, Terminal for Mac, Linux and a
  Raspberry Pi. Each downloads the newest release into Documents, unzips it and
  starts it; running it again repairs the app and keeps `backend/data/`. A
  winget line installs Python on Windows. The ZIP download and GitHub Desktop
  stay as no-code options. The product page has Copy buttons and an Install
  link in its menu. `tests/test_install_blocks.py` keeps the three copies identical.
- Tested: the Terminal block on Linux (download, unzip, start; the copy reports
  itself as an updatable download and keeps saved data when run again). Not run
  here: the PowerShell block on Windows and the Terminal block on a Mac.

### Also in 0.9.0: campaign art direction and clearer app copy

- Rebuilt the campaign around six distinct compositions: large typography,
  cobalt/ink/paper fields, enlarged UI details, a dimensional conceptual loop,
  a vermilion refusal panel and an owner-testing poster. Twenty-four exports
  cover square, 4:5 feed, 16:9 and native 1200 × 628 horizontal feed layouts.
  The loop is labelled AI-generated conceptual art, not hardware evidence.
- Added purpose, stage and suggested primary text to campaign captions, with
  a placement/use guide. Render checks now cover palette contrast, text bounds,
  evidence/action overlap and file sizes. Marketing effectiveness is unmeasured.
- Replaced vague onboarding titles and clarified phone pairing, automation
  services and core-vs-optional requirements. The copy review records exact
  before/after scope; most operational app strings retain their existing wording.

### Also in 0.9.0: public copy and marketing images

- Shorter project-page and README introductions, consistent search/share
  descriptions, and a visible first-connection invitation. Claims distinguish
  reported filament data, missing information, target update timing and
  separately installed slicing engines.
- Current editorial screenshots, two share-image sizes, five explainer boards
  and the standalone campaign pack. Simulation, historical Linux engine
  evidence and estimated twin geometry are labelled. Existing versioned films
  and brand icons are preserved; current post/video descriptions are drafted.
- Reproducible capture/render tools and a desktop/phone product-page check.
  Plain-text captions and alternatives accompany the campaign pack. Real-device
  performance remains unverified.

## 0.8.0 (24 October 2026): updates that find you

The first version published as a GitHub release.

- Updates: the updater only ever looked for published GitHub releases, and none
  existed, so no copy could update. `.github/workflows/release.yml` now publishes
  a release, with `deja-vu1-update.zip` and notes from `frontend/versions.json`,
  whenever `main` gets a new stable `VERSION`. Tests run first.
- Copies made with git or GitHub Desktop now update in the app too
  (`app_updates.git_info`, `_git_prepare`): fetch, then a fast-forward only. It
  refuses when tracked files were changed by hand or the copy has its own
  commits, and the launcher returns to the previous commit (`git reset --keep`)
  if the new version fails its startup check. On Windows it finds GitHub
  Desktop's own git when git is not installed separately. Tested with real git
  repositories on Linux; not yet run on Windows.
- Automatic update checks (still off until you turn them on) repeat daily while
  the server runs, not only at startup.
- Version history: Settings → Version & updates shows the installed version,
  how this copy updates, every version's changes and a full-screen interactive
  tour for each. `tests/test_versions.py` keeps `VERSION`, `versions.json`, this
  file and the release notes in step.
- Notification orb: a translucent orb in the bottom-right corner. Messages rise
  out of it and sink back in; click it for the last 30 and for update news.
- Desktop app: Settings → Desktop app installs Deja Vu1 from Chrome or Edge, or
  makes the launcher open its own app window (Edge or Chrome `--app` mode,
  `backend/desktop.py`, `DEJAVU_WINDOW`). The launcher now opens a window once
  per start, not again after an update restart.
- Setup tour: 54 stops on a computer (53 on a phone) covering every screen, with things to try, and an
  explanation of the three demo printers (Workshop, Studio, Garage) and the
  Photo studio tab.
- README and product page: the ways to use Deja Vu1, how the pieces connect,
  and install/update steps for each kind of copy, at the top.
- Fixed: `test_heaters_settle_toward_their_target` failed in the full suite for
  about half of the possible simulator clock positions, because the deliberate
  heater ripple can read up to about 0.3 °C over target. It now allows that.
- Validation: 852 tests pass (473.0 s, Python 3.13.17, Linux) with both rounds combined. Chromium at 1366
  and 390 px walked setup, all 54 tour stops (none missing where the part is shown), every version tour,
  the orb and both new Settings cards, plus the static online demo. Chromium
  reports the dashboard installable on `localhost`; installing in a visible
  Chrome/Edge window and the launcher's app window on Windows/macOS are untried.

### Also in 0.8.0: the real print in the twin, newest builds, a memory that lasts

- Digital twin: the print itself, from its own G-code (`backend/print_preview.py`,
  `GET /api/print/preview`): outside walls per layer and head, in each head's loaded colour,
  clipped at the layer being printed, the rest faint above; a Print close-up view. A real
  printer's copy is downloaded with Moonraker's file download (checked in its docs); the
  library or the samples otherwise. Case on / See-through / Case off, with frame, motors,
  belts and lead screw (estimated, labelled); print, rest, labels and turntable options.
- Engineering drawing: zoned border, numbered balloons with leaders and a parts list, notes,
  centre lines, the print's height, the print in its colours, a full title block.
- Demo: the Workshop printer prints a new sample, two two-colour Benchies
  (`two_benchies_two_colours.gcode`), its head following the boat it prints. Tests that
  assumed the old 4.6 h job were updated.
- 3D viewer: a textured 276 × 293 mm plate with a grid on it only, a studio backdrop drawn
  in the view, a contact shadow and better lighting; plate objects take loaded colours.
- Mixed layer heights: rebuilt around a goal (detail, balanced, fastest, one height), plain
  sentences per head with Thinner/Thicker, expert controls under Fine-tune. Rules unchanged.
- Updates: a Newest builds channel (`backend/app_updates.py`): per-file git-hash checks
  against GitHub's tree, only changed files downloaded, launcher rollback as before;
  15-minute automatic checks, optional automatic install when idle; Update with git for
  git copies; the page reloads itself after a restart.
- Memory: last-good copies beside every record and self-repair (`backend/storage.py`);
  safety copies every 6 hours, at start-up and before updates, restorable with undo
  (`backend/memory.py`, Settings → Your data is safe).
- Insights from the printer's history (`backend/insights.py`, Overview); Orca import of
  recent projects and own presets (`backend/orca_import.py`, Files); an optional device
  lock (`backend/pairing.py`); About, credits and Check it yourself (`backend/selfcheck.py`,
  `CREDITS.md`).
- Games moved to `frontend/games.js`, loaded when the Games tab opens.
- Fixed: Snapmaker Orca is detected for slicing; API-key refusals over the WebSocket say
  how to fix them; a heater fault shows on its own dock ring; Restart firmware clears an
  error on a real printer (only while it reports one); time-lapse frame lists skip hidden
  files.
- Not verified: a real phone; Orca import on Windows/macOS;
  automatic install outside tests.

## 0.7.0 (23 October 2026): technical tools, the real Benchy and a working online demo

Built and tested; never published as a download.

- Sample files: the real 3DBenchy (public domain, CC0, since February 2025; reduced from
  225,706 to 60,000 triangles with its edge structure unchanged), an involute 24-tooth
  module-2 gear and a twisted vase replace the cubes and the L-bracket. A new, clearly
  labelled sample slicer (`backend/sample_slicer.py`) cuts real layers from them: a
  240-layer Benchy, a Benchy + gear + vase plate with skip-object labels, a three-colour
  coaster. The 3MF project samples carry the new models. Old names stay buildable.
- Mixed layer heights: the Layer stack (`frontend/layer-stack.js`) replaces the four loose
  height boxes in the Files planner and Tools & filaments: a base layer, ×N per head, the
  allowed range, crossed-out choices with reasons, a section view and four smart set-ups.
  "Mixed" profiles add the thick-layer mode and tolerance; they reach an engine only when
  its exported schema lists `extruder_layer_height_mode`.
- Process settings: 106 OrcaSlicer settings in an Orca-style tabbed editor driven by one
  table (`backend/process_settings.py`, `GET /api/slicer/schema`); names and choices
  checked against OrcaSlicer's `PrintConfig.cpp`. Blank inherits; per-extruder list values
  keep their shape. Not yet sliced with a real engine in this round.
- Farm desk (`frontend/desk.js`): dispatch timeline, best printer, print right now, filament
  outlook, worth printing. Telemetry panel (`frontend/telemetry.js`). Logbook
  (`backend/logbook.py`, `frontend/logbook.js`, `/api/logbook`), with failures logged by
  themselves. Real printers' cards link to the printer's own web page.
- Converter card at the top of Files; finder (`frontend/finder.js`) over screens, settings,
  actions, printers and files.
- Online demo: print controls, skip-object, temperatures, homing, console, queueing, the
  logbook and the converter (real recorded reports) work in an in-browser simulation;
  everything else still says it's a recording.
- Digital twin: parked heads inside the chamber, level with the carriage; touchscreen above
  the door; lit chamber; clearer door glass. Simulated heaters report a small PID ripple.
- Launch film: the 60-second V1 (16:9) on the product page and in the README (a 10 MB web
  encode; the local server now answers byte ranges under `/media/`).
- Fixed: embedded thumbnail text no longer appears as a G-code setting; the printer-page
  link handles bracketed IPv6 addresses.

## 0.6.0 (23 October 2026): a realistic 3D twin and a livelier background

Built and tested; never published as a download.

- Launch video version 14 ("V1 at 60 s"): version 12's 75-second film, its music and
  its click and keystroke sounds, re-cut to exactly 60 s in both shapes and re-filmed from
  the current app. The new twin gets 9 s (the 3D model turned by hand and gliding to a stop,
  a toolhead clicked open, then the same model as a drawing and its Front view, estimated
  sizes marked "≈"); the live Dots background is shown through the cursor and as the film's
  own scenery. Version 13's cuts are unchanged. Not checked by ear; measured only.
- Launch video version 15 ("V2 updated"): version 13's 60-second film, music and headline
  move, re-cut so the twin gets 7.5 s (model, glide, a head's live details, then the
  drawing), with the same live background, scenery and fixes as version 14. Version 13's
  files are kept. A version 14 callout that pointed at blank space during a scroll is fixed
  in both.
- Digital twin rebuilt (`frontend/twin3d.js`, `frontend/twin3d-scene.js`, WebGL 2): a
  detailed model of the U1 from Snapmaker's official product picture (in Snapmaker's
  Orca profile) and published figures, with studio lighting, reflections, soft
  shadows, real materials, live head/bed/docks/spools/screen/print, exact click
  picking and a gliding drag. The Drawing mode is now made from the same geometry
  (edge ink, dimensions, balloons, title block, "Show the case", PNG download); the
  previous SVG drawing remains for browsers without WebGL 2. Estimated: the body's
  own size (about 390 × 460 × 480 mm), dock spacing, inside layout. Measured in
  software WebGL only (about 250 ms a frame on the CPU); real GPUs unmeasured.
- Background: Dots by default; stronger, faster reactions (push, stir, curl, glow);
  Constellation style, Time of day colours, Reaction setting; "Little surprises" (click
  ripple, triple-click bloom, long-press charge, minute sweep, the time in dots on the
  hour, a burst when a print finishes, two keyboard secrets); a running print fills
  the dots from the bottom in its filament's colour. Reduced motion turns it all off.

## 0.5.0 (22 October 2026): interface refresh: live background, 3D twin, games, setup

Built and tested; never published as a download.

- New background that reacts to the cursor (`frontend/backdrop.js`): Flow, Layer
  lines, Dots and Still, in Glacier, Mint, Dusk, Graphite or Filament colours, chosen
  in Settings → Appearance and in setup. Glacier (blue) replaces the red/filament
  glow as the default; the old behaviour is the "Filament" set. It animates only while
  the pointer moves and for the glide afterwards, and stops for a hidden tab, reduced
  motion or reduced transparency. Content cards no longer blur what is behind them.
  Measured in headless Chromium (software rendering) with the mouse moving over the
  Overview: median frame 16.7 ms with Flow, Layer lines or Dots, against 33.4 ms for the
  previous version; 95th percentile 33 ms. Not measured on real devices.
- Digital twin: a shaded 3D model of the U1 (`frontend/twin3d.js`, raw WebGL) beside
  the engineering drawing. Built to Snapmaker's published outer size (584 × 499 ×
  730 mm) and 270 mm build cube; head, bed, docked heads, spools and parts are live.
  Colours, panel tints, screen and spool placement, dock spacing and which side feeds
  which head are drawn by eye and labelled as illustrative. The drawing gained zoom,
  an "Outer size" option with overall dimensions, and SVG download.
- Games: Pac-Man rewritten (a new maze with a ghost house, ghosts released one at a
  time, smooth movement at sensible speeds, a two-second READY, pause on tab switch);
  it previously lost all three lives in about four seconds without input. Tetris
  rewritten (tapping the board used to restart the game; now it turns the piece; ghost
  piece, hold, wall kicks, lock delay, touch buttons). Snake rewritten (no longer starts
  by itself; buffered turns, smooth movement, game-over card). Sky Dash rebuilt on a
  canvas (it rebuilt every pipe element 50 times a second). Every game's timer now runs
  from the screen's refresh at a fixed rate, so speed is the same at 60 Hz and 144 Hz,
  and every playing field is sized to fit the window.
- Setup is now full screen with a named step bar and a new "Make it yours" step.
  Fixed during the work: a closed full-screen dialog must not stay laid out over the page.
- Clearer layout: Overview first in the tab bar, "Fleet" shown as "Printers", one
  sentence under the tab bar explaining each tab, the Overview reorganised (twin with
  controls and health beside it), plainer card subtitles, jump links at the top of
  Settings, and plainer wording for the continue-on-another-device banner.
- README rule: every change, by any AI or person, must also be reflected in the online
  demo. Frontend changes reach it automatically; changed routes need the recorder.
- Tests: `tests/test_frontend_refresh.py` (maze reachability, published outer size,
  script order, tab introductions, game timers). README pictures re-captured.

## 0.4.0 (21 October 2026): slicing workspace and app-data recovery

Built and tested; never published as a download.

- Launch video version 13: two new 60-second cuts (16:9 and 9:16), told problem
  first, then six features, each headline landing before the app shows it. New
  lounge-jazz music with a recorded vibraphone; same click and keystroke sounds.
  Re-filmed from the simulated farm; checked by measurement, not by ear. The
  75-second version 12 cuts are kept.
- Refresh all five README files, product-page/PWA descriptions and maintainer
  context. Distinguish core/optional dependencies, current/historical media and
  actual engine output/physical testing; remove repeated launch history.
- Unified object editing, profiles, fitted tools, slicing status and output preview.
  Phone settings omit the viewport; phone preview keeps layer navigation visible.
  Arrange now frames the moved objects, and selection reuses unchanged geometry.
- Supported external engines consume distinct physical-head layer heights. Exact
  coordination, first layers, nozzle limits, capability changes and stale tools
  are validated. Three real Linux nozzle/height combinations passed pre-flight.
- Fixed CLI working-preset context and legacy standard-flow migration; no engine
  source or startup commands are modified. Generic out-of-volume startup
  extrusion is refused. Added cancellation, per-printer jobs and atomic queue handoff.
- Separate 3MF plates with original recovery data. Reconcile source preset identity
  slots with selected CLI materials; three separated fixture plates now real-slice.
- Expand profile groups, material temperature/flow/cooling overrides and edit-as-new.
  Unexposed or inherited settings remain in the resolved working copies.
- Tracked colour recipes bind to print/material settings, backing and layer order.
  Changed conditions refuse stale recipes; physical colour accuracy remains unverified.
- Full app-data ZIP, checksums and isolated recovery with launchers. Connection
  secrets are omitted, existing data stays intact and restored automatic actions
  are disabled. Linux recovery startup tested; Windows/macOS remain unverified.

## 0.3.0 (20 October 2026): plate editing, real slicing and a first updater

Built and tested; never published as a download. Recorded at the time as "round-two launch readiness".

- Blocked engine output is kept for inspection and never automatically queued.
  Slice reports show unknown when the engine supplies no time or weight. The
  file inspector labels its older length/density assumptions explicitly.
- Tool forms reject a changed printer immediately, including late load replies;
  a browser check confirms no filament command is sent from a stale form.

- Generated four-tool colour paint survives a plate save-as and real-engine
  round trip. Layer settings remain attached; transforms that would invalidate
  the layer recipe are refused.
- Colour recipes now export as a single multipart object, keeping raised colour
  layers together. The bridge checks printer/tool identity and both first and
  later layer heights. Measured recipes are printer-specific. Selected-settings
  export included tool assignments and measured recipes; this historical pass did not include full restore.
- Mixed-nozzle presets limit bridge width to the smallest nozzle and require
  explicit review before using materials listed for another U1 nozzle variant.
  A real mixed-nozzle slice was blocked by startup extrusion outside 270 mm.
  A converted three-plate fixture crashed Orca; single-plate conversions passed.
- G-code layers follow file order, including sequential objects; startup purge
  can be excluded when framing a layer. Added selected-object outlines, broadest
  surface lay-flat, cached transforms, bounded ZIP streaming and 3MF unit handling.


- Connected explicit spool assignments to Confirm Print’s weight check. New
  inventories start empty; existing records are preserved. Duplicate physical
  spool assignments are refused. Without measured per-tool usage, a multi-tool
  print no longer consumes the whole weight from one guessed spool.
- Converter now refuses unknown materials, unsupported nozzles, malformed
  settings objects and nonfinite layer heights. Mixed-nozzle arrays stay intact
  with explicit limitations. Simulated cancel records partial history, docks
  the active head and turns off all heater targets. Offline local settings and
  slice workers retain the selected printer without opening a connection.

- Added original four-tool image-to-3MF generation with optional serpentine
  error diffusion, physically measurable sixteen-swatch recipes and calibrated
  layer stacks. Measurements are tied to spool identity, colour, nozzle and
  layer thickness. Layered mode refuses uncalibrated settings.
- Added closed heightmap relief geometry. Real Orca 2.4.2 sliced tile, swatch
  and relief projects; all passed pre-flight. Physical colour tests
  remain outstanding. Image brightness is not geographic elevation.

- Replaced the single-model transform controls with an undoable multi-model
  plate workspace, arbitrary rotation, mirroring, scaling, arrange, drop/lay-flat,
  object settings and exact surface-point measurements. Geometry checks run in
  a bounded browser worker and distinguish box overlap from mesh contact.
- 3MF save-as retains original model/property/texture parts and source recovery
  copies. Added required model relationships after a real-engine test exposed
  empty imported geometry. A two-object T0/T1 slice now passes pre-flight.
- Added G-code speed/feature information, layer heights, event markers and
  nominal movement time with its limits. Retraction recovery no longer counts
  as newly consumed filament. Travel filtering now uses one GPU draw call.

- Added installed-preset discovery, bounded inheritance resolution, matching
  machine/material checks and a native print-settings form. Generated working
  presets leave the installation intact. Saved tools feed nozzle arrays and
  colours; a shared layer height passes through the nozzle planner. Separate
  preferred heights are explicitly unsupported by this stock-engine path.
- Verified a real OrcaSlicer 2.4.2 Linux slice through the bridge: 125 layers,
  6.62 g, 0.231 h from the engine, clear pre-flight. Fixed lost system identity
  during preset resolution and selected-printer scope on slicing workers.

- Time-lapse now captures each real printer’s own stock camera, independently of
  open browser tabs. Duplicate pictures are skipped, failures are visible and
  retried, and late replies cannot enter a different print’s session. Real status notifications now wake the live feed.

- Added per-printer four-tool preparation records and a native editor in
  Auto-print. Idle-only colour/material changes use physical head numbers and
  read-back verification; firmware refusals remain errors. Confirm Print also
  checks known material mismatches.

Validation: all 732 Python tests pass on Python 3.12 Linux (133.8 s); Chromium desktop/phone checks
cover setup, privacy, search, viewer transforms and offline handling. A browser
connection test rejects a wrong API key, accepts the authenticated stand-in
and keeps the selected printer after reload.

- Added skippable/replayable setup, a name stored only in the browser, feature
  search and explicit public-demo guidance. Added a network-only service worker
  with an offline explanation; printer readings and commands aren't cached.
- Added opt-in app release checks, SHA-256 verification, safe staging and a
  supervising launcher with file rollback after failed startup. Linux process
  tests cover good/broken releases and preserved data. No real release published;
  Windows/macOS and real network delivery remain unverified.
- Added selected-printer stock camera snapshots with a dedicated authenticated
  monitor connection, renewals and idle shutdown. Tested with fake Moonraker;
  a real U1 camera still needs testing. Existing manual MJPEG is separate.
- Added triangulated OBJ geometry loading, viewer pan/scale/quarter-turn rotation,
  measured bounds and save/export of prepared STL copies. STL loses colour/tool
  metadata; overlap checking and multi-model editing are future work.
- Added local OrcaSlicer path detection; actual slicing still needs a separately
  installed engine and compatible presets, and has not run with a real engine here.
- Fixed refused print starts overwriting job summaries and disabled modules
  continuing background actions. A request already in flight cannot be recalled.
- Rewrote computer, phone, firewall, remote-access and release guides. Clarified
  incomplete configuration backup and the real-hardware test requirements.

## 0.2.0 (14 October 2026): online demo, planner and printer finder

Built and tested; never published as a download. Recorded at the time as "Phase 2 work".

Local setup, printer reliability and file preparation improvements.

### Added
- Online demo on the public Cloudflare link (`/?demo`, and **Try the
  demo** on the product page). The real dashboard plays a recording of the
  simulated farm (`tools/online-demo/record.py` → `frontend/demo/`): every
  reading for the three simulated U1s and 150 seconds of live feed on a
  loop, with a jam halfway. Files, the planner and Photo Studio work;
  changes say "this is a recording". Checked in Chromium against a plain
  static server; the published link can't be reached from the build
  sandbox, so it hasn't been opened there yet.
- Digital twin v2: drawn the drafting way: one ink, ISO-style line
  weights, hidden edges dashed (worked out per solid from the view), a
  phantom-line build volume, dimensions with arrowheads, a sheet border and
  a title block with the scale. Click a toolhead, a balloon, a part or the
  bed for its details. Dock spacing is approximate (the printer doesn't report it).
- Nozzle size and swap counters from the U1's firmware (u1-klipper
  `extruder.get_status`: `nozzle_diameter`, `switch_count`, `retry_count`,
  `error_count`), shown in the twin's details. Printers that don't report
  them show "not reported", never 0.
- Mixed-nozzle planner (Files tab) and a nozzle check in Confirm
  Print: Limits from Snapmaker/OrcaSlicer `8931178`; a common grid keeps
  each toolhead's preferred layer height on whole steps.
- **Find printers on my network** and **Test** (Fleet → Add a printer):
  mDNS `_snapmaker._tcp` (from u1-moonraker `a308cfa`) and `_moonraker._tcp`,
  then port 7125 on the home network. Tested against the stand-in
  Moonraker.
- Double-click starters (`start-windows.bat`, `start-mac.command`,
  `start-linux.sh`, `start.py`) and `docs/getting-started.md`. Tested on
  Linux only.
- Photo Studio fits the photo's tones to the filaments (on by
  default), and leaves out tool changes the model doesn't reach.
- The plate map is a top-view drawing with numbered balloons.
- `GET /api/printer/job`, `POST /api/tools/layer-plan`,
  `POST /api/printers/discover`, `POST /api/printers/test`.

### Fixed
- A port outside 1-65535 was accepted, and the printer showed
  "Connecting…" forever. It's refused with the reason now.
- Spoolman's settings were saved in the real `backend/data/` even under
  the test runner.

### Added (earlier in Phase 2)
- Skip one object (Control tab). When a print labels its objects, they
  show on a map of the bed; pick one, confirm, and only that one stops.
  Refuses names the print doesn't have and the last object left. Read back
  from the printer. Protocol checked in Snapmaker's
  u1-klipper `exclude_object.py`.
- Multi-plate conversions land on the right plates: every plate's
  objects are moved onto the U1's 270 mm plate grid, from Snapmaker Orca's
  `PartPlate.cpp`. Before, plate 2 onward landed between plates.
- Conversion errors with codes (`CV-101`...), the stage that failed and
  what to try, and a **Copy report** button for bug reports.
- OrcaSlicer projects convert too.
- Import from Spoolman (Care tab → Filament inventory). Imports again
  update instead of duplicating; hand-added spools are left alone.
- Add to Home Screen: an app icon, name and manifest.
- A sample with three labelled cubes, and a three-plate MakerWorld-style
  sample, to try skip-object and the plate fix in demo mode.
- README screenshots, a status table, and [docs/beta-testing.md](docs/beta-testing.md).

### Changed
- Photo Studio stays in step with what's set. Changing a colour, TD,
  size or layer setting rebuilds the model by itself; until it has, the old
  model is greyed out and can't be saved. A change made mid-build is built
  straight after instead of being lost. A rough colour match now says which
  colour would help. HEIC photos get a clear message.
- Filament colours are asked for every 30 s as well as pushed, so
  missed touchscreen-change notifications do not leave stale readings.
- A raw `T4`-`T15` in a file now says to run the filament add-on's
  post-processor (multiACE rewrites them into `ACE_SWAP_HEAD`).
- The demo's idle printer (Garage) now has the sample files' colours
  loaded, so the demo tour can really start a print.

### Fixed
- Panels that refresh every 5 s (print cost, dock rings, colour check,
  maintenance on Overview) no longer blink: their entrance animation played
  on every refresh, and the cost row could sit invisible mid-animation.
- **Add spool** cleared the form even when the server refused the spool;
  it now keeps what was typed and says why.
- Converted and studio files no longer offer "Convert" again.

### Not verified yet
The converter's output and studio
3MFs haven't been opened in Snapmaker Orca; Spoolman import hasn't met a
running Spoolman. See the status table in the README.

## 0.1.0 (4 August 2026): the first dashboard

Built and tested; never published as a download.

The history before this changelog, in short (see `git log` for detail):

- Real printer connection: a Moonraker client written from Moonraker's,
  Klipper's and Snapmaker's U1 source, contract-tested over real sockets
  against a stand-in built from that source.
- The big features: fleet command center, Photo-to-Print Studio,
  auto-print pipeline, farm sandbox.
- Dashboard screens: fleet, live updates over WebSocket, files, G-code
  and 3D viewers, automations, phone layout, AR preview, low-latency camera.
- Hardening: safe saves, hidden secrets, stricter inputs, streamed
  model reading.
- Liquid Glass interface, the games tab, printer control, pairing,
  notifications, filament tracking, and the maintenance module it began with.

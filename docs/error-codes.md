# Error codes

When the U1 pauses or stops a print, its touchscreen shows a pop-up with a code such as `0002-0523-0000-0038`. That doesn't tell you much. Deja Vu1 reads the
code from the printer, says what it means in Snapmaker's own words, and opens Snapmaker's guide and videos next to it.

## Where you see it

- On the Printer screen and Overview, the print card shows the level (Notice, Warning or Error), Snapmaker's title for the code and the code itself, with a
  **What does this mean?** button. You also get a notification with the same button.
- **The window it opens** splits the code into its four groups (level, module, sub-module, issue). Below that are Snapmaker's title and details, word for word, with the page they came
  from and the day I read them. If there's a video for the code you see it there, and **Show Snapmaker's guide here** opens the guide with its steps, pictures and clips. You can look up any other
  code in the search box, by number or by words such as "filament runout".
- **Needs you and the printer cards** name the problem ("Big Bertha is paused: Printing Anomaly"), so you don't only see "paused".
- **Maintenance → Error codes** looks up a code without a printer connected. It also lists what the printer said lately, including error replies and the reason for a shutdown.
- **The logbook** adds an entry when a code appears: what was printing, how far it had got, the readings from the seconds before, and when the printer stopped reporting it.
- **The AI assistant** explains a code from the same table and guide, and can show the video in the chat. It already knows which problem the printer is reporting. It's told to answer in Snapmaker's words and to
  say so when a code isn't in the table.
- **Tester mode** counts the codes a real printer reports and lists them in the report as the printer's own, with only the code and Snapmaker's title.
- **Automations** can use "the printer reports an error" as a trigger. It also fires when the printer pauses by itself with a warning or error code, but a notice doesn't trigger it.

If you pause the print yourself there's no code. It just says "Paused", and it isn't logged as a problem.

## Where the words come from

Snapmaker has a [U1 error code reference table](https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/u1_error_codes) on its wiki. Deja Vu1 keeps a copy in
`backend/reference/u1_error_codes.json`, with the page's address and the day I read it (21 November 2026).

The table has 413 codes: 40 notices, 241 warnings and 132 errors, in nine modules (motion control, toolhead, filament feeder, heated bed, chamber temperature, homing, G-code, detection and calibration,
slicing file). 218 codes have a guide, and 11 of those are only matched by the error's name, which the window tells you. 140 have a video of their own. 64 have neither, so for those you get the table's text and a note about it.

The wiki also has guides for codes that aren't in its own table (`0003-0528-0000-0027` is one), and the app finds those too. If a code is in neither, Deja Vu1 says it isn't listed and shows what the four groups still tell you. On the computer it doesn't make up an explanation for a code.

### Beyond the table

Some things aren't in the table, so they're in `backend/reference/u1_messages.json`, each with the page it came from and the day I checked it (16 December 2026). The table's page was last edited on 25 June 2026, so the 413 codes were still all of them that day.

- One code that's only on a slicer page: `0003-0529-0000-0014` ("Unable to parse move 'G1 X-nan Y-nan'") comes from [Snapmaker Orca's page about it](https://wiki.snapmaker.com/en/snapmaker_orca/0003-0529-0000-0014).
- One known cause: for `0003-0529-0000-0001`, Snapmaker's [known issues page](https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/known_issues_and_quick_fixes) points to multi-colour files from Snapmaker Orca before 2.1.2 set to Deutsch or Français. You'll see that below the table's words.
- Eleven messages without a code: "Timer too close", "Lost communication with MCU", "Heater ... not heating at expected rate", "Extrude below minimum temp", "Extrude only move too long", "Move exceeds maximum extrusion", "Move out of range", "Must home axis first", "MCU shutdown", "Unrecognized Gcode type" and "Unable to parse move". The first nine come from the firmware the U1 builds on, and I
  checked them against its published source. The other two are from Snapmaker Orca's wiki. The Printer screen and Overview show what such a message means, and **What does this mean?** opens the steps, in my own plain words, with a link to the closest Snapmaker page. The printer's own screen shows the same. When a command is refused with one of these, the first step comes right after the printer's words. If the printer does send a code, the code wins.

Snapmaker's wiki warns that the code on the screen may not be the real source of the fault, and the window repeats that. If a fix doesn't work, they ask you to write down the code and contact their support.

To refresh the table, run `python3 tools/update-error-codes.py`. It reads the wiki's table and guides, checks each video with YouTube and rewrites the file. It's worth running before a release, or when Snapmaker adds codes.

## Guides and videos

A guide is only read from the wiki when you press the button. It arrives as plain headings, text, pictures and clips, over https and only from the wiki's own address, and nothing from the wiki runs in the app. A copy stays on your computer for 14 days, so it opens without the internet, and **Read it again** gets a fresh one.

The app links 9 videos from Snapmaker's YouTube channel, some of them starting at the minute the wiki points to. I checked each one on the channel on 19 December 2026. A code without its own video gets the first one in its guide, so 165 of the 413 codes have a video. For the other 248 there's **Search YouTube for this code**, which searches for "Snapmaker U1", the code and its title. It says that these are other people's
videos and that Deja Vu1 hasn't checked them.

Nothing loads from YouTube until you press play. Then YouTube gets the address of the page, and the line under the button tells you that. You can also **Open it on YouTube instead**. On the printer's touchscreen, Video & help shows the same video, guide or search as a QR code, and Play here plays the video right on that screen if you've turned on Videos on the printer screen ([the custom UI](on-printer.md)).

The online demo doesn't read the wiki. It has the table's words and videos for the codes it recorded, and links to the guide.

## How the printer reports a code

The U1's firmware reports a problem in four places, and Deja Vu1 reads all of them:

1. `print_stats.exception` says why the print is paused or stopped. It clears when the print resumes, restarts or is cancelled, so Deja Vu1 only shows it while the print is paused or stopped.
2. `exception_manager.exceptions` has problems that stay until something clears them.
3. There are two notifications to every connected program, one when a problem is raised (with the time) and one with the list of standing problems.
4. The code can be written into a message, such as an error reply to a G-code line.

The code is just the printer's own numbers for level, module, sub-module and issue, four digits each. Printers that aren't U1s don't have the first three, and work like they did before. Deja Vu1 only reads all this, and it changes nothing about what the printer does.

## What was checked

- On a real U1 (firmware 2.1.2, 22 November 2026): the printer paused a print for a dirty bed, and went into shutdown twice after Halt. The Logbook recorded all three. The guide said the Halt code isn't in Snapmaker's table, which is right.
- Against the source: I read the firmware's published source for the field names, the order of the four groups and which level pauses or stops. The table is from 21 November 2026, and every video passed YouTube's embed check that day.
- In the test suite: `tests/fake_moonraker.py` raises problems the way that firmware does. The tests cover a pause and a stop with a code, a standing problem that's cleared, a resume, and a printer without these fields.
- In a browser: the window, a guide with 10 pictures, the video button, the Maintenance card and the assistant's card, in Chromium at 1366 and 390 pixels, light and dark. The cloud computer I build on loads YouTube's player with each video's title but blocks the playback itself.

The table and guides come from Snapmaker's English wiki, so there are no other languages. If your U1 shows a code that doesn't match the window, please [open an issue](https://github.com/Jbyjre/Deja_VU1/issues).

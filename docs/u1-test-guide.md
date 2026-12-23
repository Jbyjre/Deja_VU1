# Trying the custom UI on your U1 in 30 minutes

This goes through every part of [the custom UI on the printer's own screen](on-printer.md), in an order where you can undo each step. Snapmaker's screen is never more than one restart away. Write down what you see in the table at the end, or take a photo of the screen, which is even better.

## Before you start (5 minutes)

- On the printer, go to Settings › Maintenance › Root Access. It asks you to accept Snapmaker's terms, so read them and decide for yourself. Then the screen shows the printer's address and the root password.
- On your computer, open Deja Vu1 at **Printer screen** in the sidebar. All four steps should have a green tick.
- You also need a phone on the same network, and no print running.

## The steps

| # | Do this | You should see | Time |
|---|---|---|---|
| 1 | Press **Only check the printer** | The printer's own lines under the bar and "The printer is ready for Deja Vu1's screen. Nothing was changed." | 2 min |
| 2 | Press **Put it on my printer** | The bar fills with the real steps. The printer's screen goes dark for a few seconds, then shows Deja Vu1, and the result says "Checked" or "Not sure" about the printer keeping it through a restart | 3 min |
| 3 | Open Control and tap its tabs, then the back arrow | Each tap lands on what's under your finger | 2 min |
| 4 | Hold the top-left corner of the screen | After 3 seconds "Keep holding for Snapmaker's screen", and after 8 Snapmaker's own screen, with no line of text (such as an address) at its bottom left | 1 min |
| 5 | Press **Put it on my printer** again | Deja Vu1's screen is back | 2 min |
| 6 | On the printer, go to Settings and pick a few of the looks, then **Mix looks** and save a mix | Each look changes the layout and not only the colours, and you see the mix before you save it | 3 min |
| 7 | In the app, make a look and press **Send to the printer** | The printer offers it by itself, without a restart, and it's under Settings › Look | 3 min |
| 8 | On the printer, go to Settings, Screen, **On my phone**, and scan the QR code with the phone | Deja Vu1's dashboard opens on the phone, straight from the printer | 3 min |
| 9 | Open Files, pick a small one and start it, then press Pause and Resume on Home | The file's time, grams, colours and finish time. Pause and Resume work, and if the printer refuses something, the screen says so | 5 min |
| 10 | Restart the printer | Deja Vu1's screen comes back about 20 seconds after the printer's own start-up, because **Put it on my printer** keeps it | 3 min |

If your taps land in the wrong place in step 3, change `swap_xy`, `invert_x` or `invert_y` in `/home/lava/printer_data/config/dejavu1/screen.json` (Mainsail and Fluidd show the folder as `config`), then press **Put it on my printer** again.

If anything goes wrong, step 4 always brings Snapmaker's screen back, and so does **Snapmaker's screen for good** on the Printer screen page. If you do see a line with an address at the bottom left of Snapmaker's screen, take a photo of it and press **Only check the printer**. One of its lines says whether the printer's text console was drawing and whether it held an address (`docs/on-printer.md`, "An address shows at the bottom left").

## Optional: sound, motion, the clock face and the Controls (13 more minutes)

1. Plug a USB speaker into the printer, then press **Put it on my printer** again so the screen finds it. Settings, Sound and motion, **Test sound** should play a short tune. If you hear nothing, `cat /proc/asound/cards` over `ssh` shows whether the printer saw the speaker.
2. On the same page, set **Moving parts** to On and press **Replay start**. The 3D printer should turn smoothly while the bar fills step by step. If it stutters, try **Light**.
3. Start a small print and leave the screen alone for the time that's set under Settings, Screen. It should dim to the clock face, and a tap wakes it.
4. Open **Filament**, **Temperatures** and **Calibrate**. Set the bed to 60, then press **All off**. The bed icon in the top bar should turn amber and move while it heats, and All off should turn every heater off.

## Optional: after a restart (5 more minutes)

1. Press **Only until the next restart** (the smaller button), then restart the printer. Snapmaker's screen should come back, because a restart undoes that one.
2. Press **Put it on my printer**, then restart. About 20 seconds after the printer's own start-up, Deja Vu1's screen should take over.
3. Press **Snapmaker's screen for good** and restart again. Snapmaker's screen should stay.

## What to write down

| Step | Worked? | What the screen or window said |
|---|---|---|
| 1 Only check the printer | | |
| 2 Put it on my printer | | |
| 3 Touch in the right place | | |
| 4 Corner hold | | |
| 5 Back again | | |
| 6 Looks | | |
| 7 Look sent | | |
| 8 Phone page | | |
| 9 Print, pause, resume | | |
| 10 Restart keeps Deja Vu1's screen | | |
| Sound, motion, clock face | | |
| Only until the next restart gives Snapmaker's screen | | |
| Snapmaker's screen for good | | |

If something failed, two files on the printer say why: `/tmp/dejavu1-use-stock` (why Snapmaker's screen took over) and `/tmp/dejavu1-screen.log` (the screen's own log). Connect with `ssh root@<printer address>` and `cat` shows them. `top -b -n 1 | grep -E "dvscreen|python3"` shows how much memory and processor time the screen uses. Please send what you find as [an issue](https://github.com/Jbyjre/Deja_VU1/issues), and it can go into [What has been tested](testing.md).

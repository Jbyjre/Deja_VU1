# Trying Deja Vu1's printer screen on a real U1 in 30 minutes

This walks through every part of [Deja Vu1 on the printer's own screen](on-printer.md) that this release has not yet run on a
real U1, in an order where each step can be undone. Write down what you see in the table at the end; a photo of the screen is
the best record. Every step leaves Snapmaker's screen one restart away.

## Before you start (5 minutes)

- On the printer: Settings › Maintenance › Root Access. Switching it on asks you to accept Snapmaker's terms; read them
  and decide for yourself. The screen then shows the printer's address and the root password.
- On your computer: Deja Vu1, opened at **Printer screen** in the sidebar, with a green tick on all four steps.
- A phone on the same network, and no print running.

## The steps

| # | Do this | You should see | Time |
|---|---|---|---|
| 1 | Press **Only check the printer** | The printer's own lines under the bar and "The printer is ready for Deja Vu1's screen. Nothing was changed." | 2 min |
| 2 | Press **Put it on my printer** | The bar fills with the real steps; the printer's screen goes dark for a few seconds, then shows Deja Vu1, and the result says "Checked" or "Not sure" about the printer keeping it through a restart | 3 min |
| 3 | Tap each tab along the bottom | Each tap lands on the tab under your finger | 2 min |
| 4 | Hold the top-left corner of the screen | After 3 seconds "Keep holding for Snapmaker's screen", after 8 Snapmaker's own screen, with no line of text (an address, say) at its bottom left | 1 min |
| 5 | Press **Put it on my printer** again | Deja Vu1's screen is back | 2 min |
| 6 | Settings on the printer: pick a few of the eight looks, then **Mix looks** and save a mix | Each look changes the layout, not only the colours; the mix shows before you save it | 3 min |
| 7 | In the app, make a look and press **Send to the printer** | It appears under Settings › Look on the printer, without a restart | 3 min |
| 8 | Settings on the printer: **Phone address**, then scan the QR code with the phone | Deja Vu1's dashboard opens on the phone, served by the printer | 3 min |
| 9 | Print tab: pick a small file and start it; on Home, press Pause, then Resume | The file's time, grams, colours and finish time; Pause and Resume work; a refusal is shown in words | 5 min |
| 10 | Restart the printer | Deja Vu1's screen comes back about 20 seconds after Snapmaker's start-up, because **Put it on my printer** keeps it | 3 min |

If step 3 lands in the wrong place, change `swap_xy`, `invert_x` or `invert_y` in
`/home/lava/printer_data/config/dejavu1/screen.json` (Mainsail and Fluidd show the folder as `config`), then press
**Put it on my printer** again. If any step goes wrong, step 4 always brings Snapmaker's screen back, and so does **Snapmaker's screen for good** on the Printer screen page.
If a line with an address does show at the bottom left of Snapmaker's screen, take a photo of it and press **Only check the printer**:
one of its lines says whether the printer's text console was drawing and whether it held an address (`docs/on-printer.md`, "An address shows at the bottom left").

## Optional: sound, motion, the clock face and the Controls sheets (13 more minutes)

1. Plug a USB speaker into the printer, then press **Put it on my printer** again so the screen finds it. Settings, Sound and
   motion, **Test sound** should play a short tune. If nothing plays, `cat /proc/asound/cards` over `ssh` shows whether
   the printer saw the speaker.
2. On the same page, set **Moving parts** to On and press **Replay start**: the 3D printer should turn smoothly while
   the bar fills step by step. If it stutters, try **Light**.
3. Start a small print and leave the screen alone for the time set under Settings, Screen. It should dim to the clock
   face; a tap wakes it.
4. Controls: open **Filament**, **Temperatures** and **Calibrate**. Set the bed to 60, then press **All off**. The top
   bar's bed icon should turn amber and move while it heats, and All off should set every heater to off.

## Optional: after a restart (5 more minutes)

1. Press **Only until the next restart** (the smaller button), then restart the printer. Snapmaker's screen should come
   back, because that button is a trial that a restart undoes.
2. Press **Put it on my printer**, then restart. About 20 seconds after Snapmaker's start-up, Deja Vu1's screen should
   take over.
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

If something failed, these files on the printer say why: `/tmp/dejavu1-use-stock` (why Snapmaker's screen took over)
and `/tmp/dejavu1-screen.log` (the screen's own log). With `ssh root@<printer address>`, `cat` shows them, and
`top -b -n 1 | grep -E "dvscreen|python3"` shows how much memory and processor time the screen uses. The results
belong in [What has been tested](testing.md).

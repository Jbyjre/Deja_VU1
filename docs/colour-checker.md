# The colour checker

![The colour checker hooked onto the side of a U1, with its wires running down to a Raspberry Pi Pico W on the table](img/u1/checker-wired.jpg)

The colour checker is a small sensor you build yourself. It looks at the filament on its way into the printer, and Deja Vu1 compares that colour with the one your file wants and with what the printer says is on that head. A Raspberry Pi Pico W sends the readings to the app over your home Wi-Fi or a USB cable.

Mine is on my U1 ([photos](evidence/README.md#the-colour-checker)). With four spools loaded it names the right one 97 times in 100, which I [measured on 22 real spools](colour-checker-benchmark.md). It only gives advice, so it never stops you from starting a print.

## What you get once it is on

It tells you the colour. It can't tell you the material.

| Where | What it shows |
|---|---|
| **Maintenance, Filament, Right colour loaded?** | For each head, a strand of filament in the colour the sensor sees, the answer in words ("Sees orange"), its hex code and how old the reading is. Below that, the printer's report and the checker's view are side by side, with "Same colour", "Close, worth a look" or "Different colour". If a head has no colour yet, it says why and has a button to the setup step that fixes it. |
| **Use this colour for a new spool** | One press on that card fills in the colour and a starting name in the spool form on the same screen. You add the material and press **Add spool**. Nothing goes to the printer. |
| **Confirm Print** | The file's colour, the printer's report and the sensor's reading as three swatches with their names. If they don't agree, it asks you to look at the spool, and you can still print. |
| **Printer screen** | When you press a spool in the 3D view, its card has a **Colour checker** line with the colour and how it compares with the printer's report, or what the checker is waiting for. |
| **Top bar of the Filament screen** | The **Colour checker** button shows a coloured dot and the colour for each head ("Colour checker: T0 orange, T1 blue"), or "Finish the colour checker setup" while a head has no colour. |
| **The U1's own screen** | With the custom UI on the printer, the Filament sheet shows an eye, a dot in the measured colour and its name under each head. The name turns amber when it isn't what the printer reports. |
| **Colours to heads** | If a head has a fresh reading, matching a colour to that head uses the measured colour, and it tells you so. |

If the module is off, or demo data is on, you can still find the setup. The blue **Set up the colour checker** button is in the toolbar of the Filament screen, on the Right colour loaded? card, under **Set up** in Settings, Optional extras, and in the search bar (Ctrl+K, then type colour checker).

## What you need

![The parts out of the case: the blue AS7341 board with its light on, the coloured wires, the printed lid and the green Pico W](img/u1/checker-sensor.jpg)

| Part | Notes |
|---|---|
| Waveshare AS7341 spectral colour sensor | The board with a white 6-pin socket, and a cable with push-on sockets. It runs on 3.3 V or 5 V and has two white LEDs of its own. |
| Raspberry Pi Pico **W** with pins soldered on | A plain Pico has no Wi-Fi. A Pico W only joins 2.4 GHz networks. |
| A micro-USB cable that carries data | With a charge-only cable the board gets power, but no drive shows up on your computer. |
| A USB wall charger (5 V) | Any phone charger works. It powers the Pico, and the Pico powers the sensor. |
| White PLA or PETG | For the holder. My first one was black, and it made everything read too dark ([the benchmark](colour-checker-benchmark.md#what-the-readings-changed)). |

## The seven steps

Press **Set up the colour checker** (Maintenance, Filament). The window has these same seven steps and ticks each one when it works. If the module is off, it offers to turn it on. This page has the detail behind each step.

1. **Print the holder, load the program, wire the sensor.** [Step 1](#step-1-build-it).
2. **Connect the Pico to Deja Vu1** by Wi-Fi or USB. [Step 2](#step-2-connect-the-pico).
3. **Find the sensor and give it a head** (T0 to T3). [Step 3](#step-3-find-it-and-give-it-a-head).
4. **Test the channels.** [Step 4](#step-4-test-the-channels).
5. **Set the brightness.** [Step 5](#step-5-set-the-brightness).
6. **Record the white and dark references.** [Step 6](#step-6-record-the-references).
7. **Check a colour.** Put in a strand, and the colour appears in the window and on the card.

Before you start:

1. Deja Vu1 has to be running on this computer whenever the Pico sends readings. If the app is closed, the Pico blinks twice and waits.
2. Add your printer in Deja Vu1 first (Printers). The Pico's settings carry that printer's id, and a demo printer doesn't work.
3. Switch on **Right colour loaded?** (Maintenance, Filament, **Turn on**, or Settings, Optional extras). You can skip this, because the setup window has a **Turn it on** button at the top while it's off.
4. Your Wi-Fi needs a 2.4 GHz name, since a Pico W can't join a network that's only 5 GHz.
5. The Pico has to get through this computer's firewall. [The section below](#let-the-pico-reach-this-computer) has the steps, and a way to test it with a phone.

### How it is laid out

The sensor sits inside a closed block, with the filament running 1 to 2 mm below it. The Pico sits outside, next to the block, as far as the sensor's 20 cm cable reaches. One USB wall charger plugs into the Pico and powers both boards.

Never power the Pico from the printer, and don't connect anything to the printer's electronics. The block stands next to the filament path, on a table or on a mount you add.

## Step 1: build it

There are three jobs, and you can do them in any order.

**Print the holder.** `python3 tools/colour-holder.py --out holder` writes four STL files. You can also download the same ones from the setup window.

| File | What it is |
|---|---|
| `test-coupon.stl` | A short piece with the board's pocket, the chimney and a bit of the channel. Print this one first. |
| `sensor-block.stl` | The block. It has the channel for the strand, a chimney that keeps the light of the board's own LEDs off the chip, a slit that limits what the chip sees, and sockets for PTFE tube at both ends. |
| `sensor-lid.stl` | The lid, with four ribs that press the board down. |
| `pico-cradle.stl` | A base for the Pico. Its pins drop into two grooves, a cable tie holds it and the antenna end hangs free. |

Print the block with the pocket facing up, in white PLA or PETG, with 0.2 mm layers and 3 walls. Look at the cable slot in the preview. It's the longest bridge at 10 mm, so add support there if it sags. Close the seam around the lid with black tape.

**Measure your board before you print the block.** The makers' documents give the size of the sensor board (30.5 × 23 mm), the size of the Pico and how much room its antenna needs. In Waveshare's drawing, the sensor's see-through window is 3.2 mm in from the edge with the two mounting holes, halfway down the 23 mm side, with a white LED 3.5 mm on either side. I read those positions off the drawing to about 0.3 mm. It doesn't say how thick the board is or how tall its socket is, so those two are estimates. Measure yours with a ruler or calipers and pass the numbers in:

```bash
python3 tools/colour-holder.py --out holder --chip-x 3.4 --board-t 1.5 --tube-od 4.1
```

`--chip-x` is the distance from the edge with the two mounting holes to the middle of the see-through window, with the white socket on the right (3.2 mm if you leave it out). The window is on the small chip right next to that edge. It isn't on the two larger chips in the middle of the board. `--tube-od` starts at 4.0 mm, which is a guess, so measure the PTFE tube you use. `--help` lists every setting. Print the test piece, lay the board in it and check that the chip sits over the slit before you print the block.

The Pico's antenna needs a free area of 14 × 9 mm (from Raspberry Pi's datasheet), which is why the cradle leaves the last 14 mm of the board free. Keep it away from metal. The grooves for the pins are 17.78 mm (0.7 inch) apart. That number is on Raspberry Pi's mechanical drawing without a label, so lay your Pico on the printed cradle and check.

**Load the program.**

1. Download CircuitPython 10.3.2 for the Raspberry Pi Pico W from circuitpython.org/board/raspberry_pi_pico_w. Hold the white BOOTSEL button, plug the Pico into your computer, let go, and drag the `.uf2` file onto the `RPI-RP2` drive. A drive called `CIRCUITPY` appears.
2. Download the library bundle for CircuitPython 10.x from circuitpython.org/libraries. Copy `adafruit_as7341.mpy` and the folders `adafruit_bus_device` and `adafruit_register` from its `lib` folder into `CIRCUITPY/lib`. (If you're a developer, `circup install adafruit_as7341` does the same.)
3. Copy `code.py` onto `CIRCUITPY`. You get it with the **Download code.py** button in the setup window, or from `hardware/colour-checker/code.py` in the repository. It's the same file.

**Wire the sensor** with the Pico unplugged. Hold the Pico with its pins up and the USB socket at the top.

| Cable | Pico pin |
|---|---|
| Red VCC | 36, 3V3(OUT) |
| Black GND | 38, GND |
| Blue SDA | 6, GP4 |
| Yellow SCL | 7, GP5 |
| Orange INT, green GPIO | nothing, leave them hanging |

Never put red on pin 39 or 40, because those are 5 V. The sensor board can take it, but the board could then pull the data wires above the 3.3 V the Pico accepts. I worked that out from the board's "3.3 V/5 V" label and haven't tested it.

## Step 2: connect the Pico

Use Wi-Fi if you can. USB is the second choice, and you can set up both.

### Wi-Fi

Open the setup window and type your Wi-Fi name and password. The password stays in that window. It goes into a file you copy, or down the USB cable, and Deja Vu1's server never gets it. The window also lists this computer's addresses on your home network and fills in the printer.

There are four ways to give the details to the Pico:

| Way | What you do |
|---|---|
| A. Download | Press **Download settings.toml**, plug the Pico into your computer, copy the file onto `CIRCUITPY` (replace the old one) and eject the drive. |
| B. Copy the lines | Press **Copy to the clipboard**, open `settings.toml` on `CIRCUITPY` in any text editor, paste and save. In Windows Notepad choose *Save as type: All files*, or it becomes `settings.toml.txt` and the Pico ignores it. |
| C. Over USB | Connect the Pico in the USB cable panel, then press **Send to the Pico now**. The Pico keeps the details in its own memory and joins the Wi-Fi straight away. |
| D. By hand | Type the lines from the window into `settings.toml` yourself. |

The file looks like this:

```toml
CIRCUITPY_WIFI_SSID = "HomeNet"
CIRCUITPY_WIFI_PASSWORD = "your password"
DV1_SERVER = "192.168.1.23:8000"
DV1_PRINTER = "<printer id from the window>"
```

**You can do it without a computer.** If the printer runs Deja Vu1's custom UI with the phone page switched on ([On the printer's own screen](on-printer.md)), the printer is a Deja Vu1 server too. Put the printer's address in `DV1_SERVER`, for example `DV1_SERVER = "192.168.1.40:8000"`, and the Pico sends its readings there. The screen then lists which heads it has readings for under Settings, This printer, and its home page tells you when the checker sees another colour on a head than the printer reports.

`DV1_SERVER` can hold several addresses with commas between them. The Pico tries them in turn and keeps the one that works. The window also offers this computer's `name.local` as a spare. CircuitPython documents `.local` names through `getaddrinfo`, but I haven't tried one on a Pico W with a Windows computer, so rely on the numbers. Settings the app sent over USB win over `settings.toml`, one by one. **Forget the Wi-Fi saved on the Pico** in the USB cable panel erases them, and the Pico goes back to `settings.toml`. That file is plain text on the `CIRCUITPY` drive, so anyone who has the Pico can read the password.

The Pico only reads `settings.toml` when it starts, so unplug it and plug it back in after every change.

Your router can give this computer a new address after a restart. If the readings stop one day, make the file again, or tell your router to always give this computer the same address.

### Let the Pico reach this computer

The Pico calls Deja Vu1 at this computer's address, so the firewall has to let that call in. Deja Vu1 checks the Host name, the Origin and the optional device lock on every request, the same as for the dashboard. It doesn't check which network a caller is on, so use a firewall rule that names your own network, like the `netsh` line below. That keeps the rest of the internet out.

**Test it with a phone first.** Join the phone to the same Wi-Fi and open `http://` followed by this computer's address from the setup window, for example `http://192.168.1.23:8000`. If Deja Vu1 opens, the Pico can reach it too. With the device lock on, the phone has to pair first. If the page doesn't open, it's the firewall or the address.

**Windows.** Microsoft's support page says that a network you first join in Windows 11 is set to Public, and recommends leaving it like that. If Windows asked whether Python may use your networks, allow it for the kind your Wi-Fi is set to. If the phone test still fails, there are two ways to fix it.

- You can add a rule for Deja Vu1's port and leave the network Public. Open Command Prompt as administrator and run this line, with your own port if you changed `PORT`. It only lets in devices on your own network:

```
netsh advfirewall firewall add rule name="Deja Vu1 colour checker" dir=in action=allow protocol=TCP localport=8000 profile=private,public remoteip=localsubnet
```

- Or you can set the network to Private under Settings, Network & internet, Wi-Fi, the network you're on, Network profile type, Private network. Microsoft says that makes your computer visible to other devices and allows file and printer sharing, so only do it on a network you trust.

To remove the rule later, run `netsh advfirewall firewall delete rule name="Deja Vu1 colour checker"`.

**macOS.** The first start may ask whether Python may accept incoming connections. Choose Allow.

**Linux.** With `ufw`, allow your own network to reach the port, with your network's range: `sudo ufw allow from 192.168.1.0/24 to any port 8000 proto tcp`.

The `netsh` line and the Windows setting come from Microsoft's documentation, which I read on 27 November 2026 (the `add rule` reference lists `localport`, `profile` and `remoteip=localsubnet`, and the support page on public and private networks has the Settings path). The macOS and Linux lines describe how those systems usually behave. I haven't tried any of these steps on the system they're for.

### USB cable

On the computer the Pico is plugged into, open Deja Vu1 in Chrome or Edge at `http://localhost:8000`, open the USB cable panel and press **Connect with USB**. Chrome only allows USB on that address. The page reads what the Pico says and passes the readings on, so it has to stay open. If the Pico already sends over Wi-Fi, the cable only carries setup and commands, so no reading arrives twice.

If the Wi-Fi gives you trouble, use the cable to find out why, because the Pico explains each problem in words there.

## Step 3: find it and give it a head

Power the Pico. Within a minute the window lists a colour checker with its signal strength. Pick a head (T0 to T3) and press **Assign**.

## Step 4: test the channels

The sensor splits light into eight bands. The window draws them as a strip in their own colours (violet, deep blue, blue, cyan, green, yellow, orange, red), marks the strongest one, and says in a sentence which colour comes back most and how much of the sensor's range it uses. Until you've recorded the white card, a line under the strip says that this is light and not a colour yet. The raw numbers are under **Numbers for each band**.

Point the sensor into open space, then hold white paper 5 mm from it. Every band should jump, and the window names any that didn't.

## Step 5: set the brightness

Put something white (paper or filament) where the filament goes and press **Find the right brightness**. The Pico picks the strongest gain that keeps its brightest channel under half of the chip's range, and remembers it when you unplug it. Over Wi-Fi the answer comes with the next reading, a few seconds later.

If the white is still too bright at the lowest gain, the window turns the sensor's light down by itself, one step at a time (20 mA or more to 10, then 6, then 4), tries again and tells you what it did. You can also set the gain and the light by hand.

## Step 6: record the references

First record white with the white target in place, at the brightness from the last step. Then record dark with the holder empty.

You don't need to time the press. The window waits for two steady readings in a row (26 seconds at most) and says "Hold still" with the reason while the reading moves. If the white is much too bright or too dim, it sets the brightness first. When it refuses a reference it tells you what the sensor saw and what to change: too bright, too dim, still moving, no reading yet, or a reading more than 5 seconds old.

When it keeps one, it says how bright that was as a share of the chip's range. It adds a note if the white is near the top or very low, if a change of brightness cleared the dark one, or if the dark one is more than 15 % as bright as the white. That last one means light is getting in, so close the holder's lid.

A reference only counts for the settings it was recorded at. If you change the gain or the light, the card says so, shows no colour and asks for the white reference again. If you swap the sensor board, open the last step and press **This is a new sensor**, because a new chip needs new references.

## Step 7: check a colour

Put in a strand. The colour shows up in the window and on the card. While the window is open, its top always shows the answer for the head you're setting up: the strand in the colour the sensor sees with its name, or why there's no colour yet and a button to the step that fixes it. If a reading wobbles, the last steady colour stays for 10 seconds with a label, so the card doesn't flash between a colour and an error.

The line at the top also says what to do next ("Next, step 6") and has a button that takes you there. If you open the window halfway through the setup, it opens at the step you're on. If the Pico hasn't sent anything for 12 seconds, the line says so and what to check first.

## Options

The setup window ends with Options. They only change what the screens say, since a colour that doesn't match is always a note and you can still print.

- **How close counts as the right colour:** Relaxed only notes colours that are clearly different, Normal is what it starts with, and Strict notes close shades too.
- **How steady the colour shown is:** each head's colour comes from its last 5 good readings (Steady, which it starts with) or 9 (Very steady). It takes the middle value of each band, so one odd reading never flips the card. When you really change the spool, the card says the colour just changed and shows the new one from the next reading that agrees. "Each reading as it comes" turns this off.
- **Show the sensor's colours on the printer's own screen:** this is on. If you turn it off, they stay on the computer.
- **A name for each head's sensor:** up to 24 characters, such as "Left top". The cards show it next to the head.

They're saved on this computer in the data folder (`colour_checker_prefs.json`).

## Bench test page

This page is for testing many spools in one sitting, and it's how I got [the benchmark](colour-checker-benchmark.md). You can open it with **Bench test** on the Filament screen, **Bench test your spools** on the Right colour loaded? card, "Colour bench test" in the search bar, or at `http://localhost:8000/bench.html`. If the colour checker is switched off, the page has a **Switch it on** button.

1. **Connect the sensor.** Plug in its USB cable and press **Connect USB** (Chrome or Edge), or power it and let it use Wi-Fi. The rest of the app lets go of the cable while this page is open and takes it back afterwards.
2. **Set the light and record the cards once.** Put a white card in front of the sensor, press **Set brightness**, then **Record white**. Then put your blackest filament there and press **Record black**. Those two count for every spool and are still there after a restart.
3. **Pick the spool in your hand** in the photo of the stacks, in the list or with the arrows, and press **Measure this spool** (or the space bar). Enter goes to the next spool that has no reading.
4. **Write what you noticed**, or tap a tag. Notes save by themselves. If Deja Vu1 isn't answering, the note waits in the browser and is saved when it does.

The page keeps every reading, even one that's too bright, too dim or moving, and shows the sensor's warning with it. If the light setting changes after the white card, the counts are scaled, the colour is marked as adjusted and a button sets the light back.

**Results** show how far each reading is from the maker's or a published colour. That's ΔE, the CIEDE2000 colour difference, where 0 is identical, under 3 is hard to see and over 12 is clearly different. You also see whether the nearest colour on your list is the right spool, whether a spool you measured twice is recognised, how steady the sensor is, a table that compares ways of reading the same numbers, and your notes. You can download it as one web page with charts, as a spreadsheet with every reading, as one file with everything, or as a short summary.

The list starts with my 22 spools, with brand, material, colour and photo. If the label doesn't name a colour, I matched it by eye. Those are marked as a best match and don't count towards the colour score, and a colour nobody publishes is marked as an estimate. Maker colours are the makers' own published codes, and measured ones are colour meter readings from [FilamentColors.xyz](https://filamentcolors.xyz) (CC BY 4.0). The transmission distances, which say how much light a filament lets through, are from Prusa or FilamentColors.xyz. You can correct any spool or add your own on the page. Everything is saved as it comes in, in `bench_test.json` in the data folder, and goes into backups.

## Bench test in the setup window

Open **Bench test** in the setup window. For each spool, say what it is, pick the colour on its label or listing, put the strand in and take three readings. Take it out and put it back in for each new insertion. Hold a few spools back as **blind**, and don't adjust anything because of them. Then press **Download all readings** and run:

```bash
python3 tools/colour-bench.py report colour-bench.json --out report.md --csv samples.csv
```

The report shows how steady the readings are, how far they are from each label colour, which near shades get mixed up and how the blind spools did. It gives no percentage for fewer than 10 spools, and it always shows the exact counts with a 95 % range. A label colour comes from the maker or the seller and nobody measured it, so the distance to it tells you how far the checker is from what the spool says, which isn't the same as its accuracy. `python3 tools/colour-bench.py synthetic --out test.json` makes a report from invented readings if you want to see one, and it has a banner that says so.

## What the Pico's light means

The Pico W's own LED repeats this after each reading.

| Light | Meaning |
|---|---|
| Steady on | Readings reach Deja Vu1, or Wi-Fi isn't set up and it's using USB. |
| 1 blink | Not on the Wi-Fi. The name or password is wrong, it's out of range, or the network is only 5 GHz. |
| 2 blinks | It's on the Wi-Fi but can't reach Deja Vu1. |
| 3 blinks | Deja Vu1 answered and refused, because the sensor has no head yet, the module is off or the device lock is on. |
| 4 blinks | The sensor doesn't answer. Check its four wires. |

## If something does not work

| What you see | Try this |
|---|---|
| 2 blinks | Deja Vu1 has to be running on the computer, on the same Wi-Fi. Test with a phone and follow [Let the Pico reach this computer](#let-the-pico-reach-this-computer). (A Windows firewall that only allows Python on Private networks blocks a Wi-Fi that's set to Public.) Compare the address in `DV1_SERVER` with the one in the setup window. The window offers up to three of this computer's addresses and the Pico tries them in turn, so if a VPN or a virtual adapter comes first, that only costs a few seconds once. |
| The Pico says "Something answered at that address, but it is not Deja Vu1" | Another program uses that port, or the port in `DV1_SERVER` is wrong. Use the one the setup window shows. |
| The window says **Right colour loaded?** is switched off | Press **Turn it on** at the top of the window. |
| The Pico says "The firmware hit an unexpected problem" | It carries on by itself, and starts again after five in a row. Press **Copy the report** (below) and send it with the Pico's console text. |
| 1 blink | Check the name and password, including capitals. The Pico W can't join a network that's only 5 GHz. Some routers hide the 2.4 GHz band behind one shared name, so turn on a separate 2.4 GHz name. |
| 3 blinks, "not assigned" | Open the setup window and assign the sensor to a head. |
| 3 blinks, "device lock" | The Pico has to pair like a phone does. Show a pairing code (Settings, Pair a phone), put it in the pairing code box of the setup window, make the file again and give it to the Pico within 10 minutes. I've only tested this against prepared answers and not against a locked server. |
| The Pico ignores `settings.toml` | The file may be called `settings.toml.txt`. Also, unplug the Pico and plug it in again after every change. |
| "No AS7341 answered at 0x39" | Unplug the USB and check red on pin 36, black on pin 38, blue on pin 6 and yellow on pin 7. Usually blue and yellow are swapped. |
| The USB panel says the port is busy | Close other pages and programs that show the Pico, such as a serial console, code.circuitpython.org or Mu. |
| The window keeps saying "Hold still" | The reading keeps moving. Rest the white target flat on something steady, or put it in the holder, and take your hand off it. |
| The window says the Pico has gone quiet | There's been no reading for 12 seconds. Check that the Pico has power and that Deja Vu1 is running on this computer, then look at the blink table above. |
| The colour disappears after you change something | The white reference belongs to the gain and light it was recorded at. Record it again. |
| A dark or blue spool keeps saying "Couldn't read this sample" | Firmware 1.0.1 took ordinary noise on a dim colour band for movement. Press **Download code.py** in the setup window and copy it onto `CIRCUITPY` again. Version 1.0.2 allows for that noise and still notices a spool that moves. |
| The card shows no colour for a head | The reading is older than 30 seconds, the sensor marked it as unreadable, there's no white reference yet, or Deja Vu1 isn't sure enough of the colour. The card says which one it is. |

### If nothing works: send a report

Open the setup window, go to step 3 (Find the sensor), **If nothing works: copy a report to send**, and press **Copy the report**. It names the sensor and how it connects, its signal, settings and warnings, which steps are done, the firmware on the Pico next to the one this version offers, and what the Pico and the app say. There's no Wi-Fi name, password or pairing code in it. Add what the Pico's light does and, if you can read it, the Pico's console text. The USB panel shows the same lines, or you can use a serial console such as code.circuitpython.org. This is what they mean:

| Line | Meaning |
|---|---|
| `Deja Vu1 colour checker firmware 1.0.2 (protocol 1)` | The program started. Compare the number with the one in the report. |
| `Wi-Fi "name" (from file), app at 192.168.1.23:8000` | The settings it read. `from usb` means the app saved them on the Pico. |
| `AS7341 found. LEDs on at 10 mA, gain 16x.` | The sensor answered. |
| `#12 nm 415:… 680:… clear:… nir:…` | One reading, as raw counts. `<< saturated`, `low_light` or `unstable` comes after it when the light, the target or the holder is off. |
| `Wi-Fi: Readings are reaching Deja Vu1.` | The app accepted the reading. Any other `Wi-Fi:` line says what's wrong. |

## Privacy and safety

- The Wi-Fi password never reaches Deja Vu1's server, and no route sends it anywhere. The Pico never repeats it in a message.
- The Pico only talks to Deja Vu1 on your home network. Don't open Deja Vu1 to the internet. The Pico's requests go through the same checks as the dashboard's (Host name, Origin, optional device lock), and no header gets around them.
- On a USB charger the Pico sends a reading every two seconds. That doesn't count as an open page, so it won't keep Deja Vu1 running after you close the last one.
- The sensor board uses 20 mA with its light off and 70 mA with it on (Waveshare). The firmware never sets the light above 20 mA, because Waveshare doesn't publish the LEDs' limit.

## What has been tested

It runs on a real U1. On top of that, the automated tests cover the parts below, and the last column says what each one can't show.

| Part | Evidence | What this run cannot see |
|---|---|---|
| Parts arrival (25 November 2026) | I ran an arrival-test program on the real boards. The sensor answered at 0x39, both LEDs lit and all eight bands changed. | Anything with the firmware in this folder. |
| Firmware | The real `code.py` runs on a computer with stand-in hardware modules and a model of the sensor: readings, commands, auto gain, saved settings, joining Wi-Fi, the clock, posting to the real server over real sockets, LED patterns, failures, a surprising reply from whatever answers on the port, and getting through an unexpected failure (it restarts after five in a row). | A real Pico W, a real router, a real AS7341, Windows. |
| Firmware under MicroPython (27 November 2026) | The same file runs under MicroPython 1.22.1 with stand-in modules, posts to the real server over a real socket, and the app accepts the readings: every command, auto gain, saved Wi-Fi settings, and what happens when the app can't be reached. | CircuitPython itself (its floats are single precision, MicroPython's are double), a real chip. |
| Calls into CircuitPython and the sensor library (27 November 2026) | `wifi.radio.connect(timeout=)`, `socketpool` (`getaddrinfo`, `connect`, `sendall`, `recv_into`, `settimeout`), `supervisor.serial_bytes_available` and `supervisor.reload`, `ConnectionError` and `gc.collect` exist in CircuitPython 10.3.2's source with the signatures the firmware uses. The firmware's gain names, status read (`<BHHHHHH`), bank helpers and LED calls match `adafruit_as7341` 1.2.27's source. | The compiled `.mpy` in the library bundle, the register traffic on a real chip. |
| Network address and device lock (27 November 2026) | A stand-in Pico reaches the real server at this computer's network address (not loopback), with the lock off and on. It pairs with a code in its settings, keeps its key when it's unplugged, is refused in words with no code or a wrong one, and pairs again after being unpaired. | A real router and a real firewall. |
| Setup window | Chromium on Linux at 1366 and 390 px: both routes, the settings file, the channel test, brightness, references, a colour, Confirm Print, the override record and the bench. | Chrome on Windows 11. A fake USB port stood in for Web Serial. |
| Reading in the app | A stand-in Pico's reading shown in words on the Filament card next to a stand-in printer's report, the "Use this colour" button filling in the spool form without adding a spool, and the Printer screen's spool card making its Colour checker line from that reading. (The card's text was checked. A spool wasn't pressed with a real pointer.) | A real sensor on a real spool, and pressing a spool on the Printer screen. |
| Holder | Closed meshes, a strand channel that runs straight through, a chimney between chip and LEDs, walls over 0.8 mm. | Printing it, fitting a real board, light leaks. |
| Bench test page (22 December 2026) | Chromium on Linux at 1366 and 390 px, light and dark, with the firmware as a stand-in Pico on a fake USB port: connecting, brightness, one white and black for every spool, measuring, notes, removing and undoing, a server restart, the results and downloads (`node tools/bench-check.js`). I used it the same day with the real sensor on 22 real spools ([the benchmark](colour-checker-benchmark.md)). | A second sensor or another U1. |
| Easy-to-read view (18 December 2026) | Every state of a head's checker (no checker, no reading, old reading, unreadable, no white card, settings changed, unsure, a colour, a demo) gives a title, words and a tone in Node. The fix button opens the right step, text from a sensor or a file is escaped, and the colour's name matches the server's. The U1 screen's Filament sheet was drawn by the screen simulator and looked at. | The setup window, the Filament card, Confirm Print and the top-bar button weren't looked at in a browser, because the computer they were built on has no Chromium. A real sensor. |

The tests are `tests/test_colour_firmware.py`, `tests/test_colour_wifi.py`, `tests/test_colour_lan.py` (skips on a computer with no network address besides loopback), `tests/test_colour_micropython.py` (skips without the `micropython` program, `sudo apt install micropython`), `tests/test_colour_library_contract.py` (skips without the Adafruit library's source, see its docstring), `tests/test_sensor_settings.py`, `tests/test_sensor_wifi.py`, `tests/test_colour_holder.py`, `tests/test_colour_bench.py`, `tests/test_bench_test.py`, `tests/test_colour_guide.py`, `tests/test_colour_look.py`, `tests/test_colour_checker_files.py` and `tests/test_colour_setup_browser.py` (which runs `node tools/colour-setup-check.js`). [docs/testing.md](testing.md) has the dates, and the [API](colour-sensor-api.md) describes the messages.

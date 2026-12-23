# Send from your slicer to Deja Vu1

You can keep slicing in Snapmaker Orca or OrcaSlicer. Set this small script up once, and every G-code file you export is also copied to Deja Vu1. It waits there in Files, and Confirm Print checks the heads, the filament, the plate and your plugins' house rules before it prints.

The script doesn't change your exported file. If Deja Vu1 isn't running, the export still finishes and the script just tells you it couldn't reach it.

## Set it up (once)

1. You need Python 3 on the computer (the same one Deja Vu1 uses).
2. In the slicer, open the process settings and find **Others › Post-processing scripts**.
3. Type the path to Python, a space, then the path to `send_to_dejavu1.py` in this folder, each in quotes:

   Windows:
   ```
   "C:\Users\you\AppData\Local\Programs\Python\Python312\python.exe" "C:\Users\you\Deja_VU1\slicer-handoff\send_to_dejavu1.py";
   ```
   macOS or Linux:
   ```
   /usr/bin/python3 /home/you/Deja_VU1/slicer-handoff/send_to_dejavu1.py;
   ```
4. Save the process preset, then slice and export like you always do.

Add `--open` before the file path if you want Deja Vu1's Files screen to open after each export. If Deja Vu1 runs on another computer on your network, add `--to http://ADDRESS:8000`, and add that computer's name to `DEJAVU_ALLOWED_HOSTS` there.

## Check it by hand

```
python3 send_to_dejavu1.py some-export.gcode
```

If it worked, it prints `Deja Vu1: Sent some-export.gcode to Deja Vu1...`. If not, it prints the reason.

## What has been checked

I ran the script by hand against Deja Vu1. A file arrived in Files, and a closed address gave its message and no error. I haven't run it from inside Snapmaker Orca or OrcaSlicer yet. The steps follow the slicers' documented post-processing field, which gives the script the exported file's path as its last word.

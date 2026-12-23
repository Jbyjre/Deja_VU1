# Deja Vu1 in a terminal

This is for a server without a screen, for working over SSH, or for a script. It comes with Deja Vu1 and runs on Windows, macOS and Linux.

```bash
python3 start.py --terminal
```

That opens a full screen with the four heads and their colours and temperatures, the print with its layer and time left, the bed mesh, your
files, and the printer's camera drawn in coloured blocks. The keys are listed at the bottom. `p` pauses, `c` cancels after asking you, `f`
opens your files, `v` the camera and `m` the bed mesh. `g` sends a line of G-code, `1` to `9` pick another printer and `q` leaves.

## One command at a time

| Command | What it does |
|---|---|
| `status` | Every printer on one line |
| `files` | The sliced files in Files, with time, grams and heads |
| `check FILE` | What Confirm Print says about the file, without printing |
| `print FILE` | Checks, asks, then starts |
| `rest FILE --height 42.5` | Writes a new file with [only what is above 42.5 mm](when-a-print-stops.md#print-only-the-rest) |
| `pause`, `resume`, `cancel` | The running print |
| `send "G28"` | One line of G-code |
| `wait` | Stays until the print ends |

Put them after `python3 start.py --terminal`. `--printer NAME` picks a printer by name or number, `--json` gives you the raw answer and
`--demo` uses the practice printers.

A script can go by the exit code. It's 0 when all is well, 1 when something was refused or went wrong, 2 for a command it doesn't know and 3
when no printer is connected. So this prints a file and tells you when it's done:

```bash
python3 start.py --terminal print cup.gcode --yes --bed-clear && python3 start.py --terminal wait && echo "Done"
```

A file that Confirm Print blocks won't start from here either. In a script, `print` also refuses until you give it both `--yes` and
`--bed-clear`, because someone has to have looked at the bed.

It talks to the Deja Vu1 that's running on the same computer and starts it if it has to. All of the app's rules still hold, including
watch-only mode, switched-off modules and the checks before a print.

I tested it on Linux with the practice and stand-in printers. The keyboard handling for Windows is written from Python's documentation and
hasn't run on Windows yet.

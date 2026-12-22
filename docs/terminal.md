# Deja Vu1 in a terminal

For a server without a screen, a session over SSH, or a script. It needs nothing beyond Deja Vu1 itself, on Windows,
macOS and Linux.

```bash
python3 start.py --terminal
```

That opens the full screen: the four heads with their colours and temperatures, the print with its layer and time left, the
bed mesh, your files and the printer's camera drawn in coloured blocks. The keys stand at the bottom: `p` pauses, `c` asks and
then cancels, `f` opens your files, `v` the camera, `m` the bed mesh, `g` a line of G-code, `1` to `9` another printer, `q`
leaves.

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

Put them after `python3 start.py --terminal`. `--printer NAME` picks a printer by name or number, `--json` gives the raw
answer and `--demo` uses the practice printers.

A script can rely on the exit code: 0 when all is well, 1 when something was refused or went wrong, 2 for a command it does
not know, 3 when no printer is connected. So this prints a file and tells you when it is done:

```bash
python3 start.py --terminal print cup.gcode --yes --bed-clear && python3 start.py --terminal wait && echo "Done"
```

A file Confirm Print blocks never starts from here. In a script, `print` also refuses until you say both `--yes` and
`--bed-clear`: someone has to have looked at the bed.

It talks to the Deja Vu1 running on the same computer and starts it if it is not running, so every rule of the app holds here
too: watch-only mode, switched-off modules, the checks before a print.

Tested on Linux against the practice and stand-in printers. The Windows keyboard handling is written from Python's
documentation and has not been run on Windows yet.

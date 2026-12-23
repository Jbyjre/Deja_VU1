# Check a sliced file without the app

`tools/check-gcode.py` looks for problems in a sliced file before it reaches your printer. It runs the part of Confirm Print that only needs the file, and it works with an export from any slicer. You need Python 3.8 or newer. It changes nothing and sends nothing anywhere.

It comes with the source code (`git clone`, or the green Code button on GitHub) and isn't in the app download.

```bash
python3 tools/check-gcode.py my_print.gcode
```

For each file you get a verdict (`clear`, `check` or `blocked`), the time and grams per head, the number of head changes, what the prime tower takes, and every problem with its line number. It looks for:

- a move outside the 270 mm build volume,
- a command the U1's firmware refuses, such as an arc it can't run,
- a temperature over the limits (a bed above the U1's 100 °C rating is a warning),
- a head the U1 doesn't have,
- and settings commands that a print file has no reason to send.

It reads `.gcode` files and the sliced plates inside `.gcode.3mf` files. `--strict` makes it fail on warnings too, and `--json` prints the reports for a script to read. Exit code 0 means nothing would block the print, 1 means a file is blocked, and 2 means a file couldn't be read or no file matched.

It can't check anything that needs your printer, like the filament in each head, the spool's weight or the commands your firmware lists. Confirm Print in the app does those.

## On GitHub

If you keep sliced files in a repository, like the job files of a print farm or a kit you publish, this can run on every push. A problem shows up next to the file, and the run fails.

```yaml
name: Check print files
on: [push, pull_request]
jobs:
  gcode:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: Jbyjre/Deja_VU1@main
        with:
          files: "prints/**/*.gcode"
```

`files` takes patterns separated by spaces (`**` reaches into folders). `strict: "true"` fails on warnings too.

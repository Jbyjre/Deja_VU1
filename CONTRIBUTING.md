# Contributing

Thanks for looking. What helps most is a report from your own U1. I've only been able to test Deja Vu1 on one, and yours is on another network with other filaments ([how to test it](docs/beta-testing.md)). Everyone here follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Running it

```bash
python3 backend/app.py                 # http://localhost:8000
python3 tools/test-chunks.py           # the whole suite, three parts at once: about 36 minutes
```

You need Python 3.8 or newer and nothing else. Flip **Demo data** in the header to try everything without a printer.

## House rules

The project is built on these, so a change that breaks one needs a very good reason.

- **No dependencies.** It's standard-library Python and plain HTML, CSS and JavaScript, without a build step or a CDN. The fonts are in `frontend/fonts/`, so it works offline.
- **No invented numbers.** With no printer and no demo data, panels are empty. They never show zeros or placeholders, and demo data always has a label.
- **Honest controls.** A button says what it sent, then shows only what the printer reports back. If the printer refuses, the app says so.
- **Facts from source.** Read how Moonraker, Klipper, Snapmaker's firmware, Orca or another service works in its source or docs, note the commit, and test against a stand-in that follows it. If you couldn't check something, say so in the docs.
- **Ideas, not code, from GPL projects.** This project is MIT. You can study how a GPL or non-commercial project works, but write the code fresh and never paste theirs. [CREDITS.md](CREDITS.md) lists what Deja Vu1 talks to and ships.
- **Plain words.** An error says what happened and what to do.
- **Accessible.** Use real buttons and form controls, visible focus and targets of at least 24 px, and respect reduced motion, reduced transparency and increased contrast.

## Making a change

1. Add or update a test in `tests/` for what you changed.
2. Run `python3 tools/preflight.py`. It takes under a minute and catches what usually turns a pull request red, such as Python newer than 3.8, a broken Cloudflare config or a version that doesn't match. Then run the suite. Both should pass. After you push, `python3 tools/preflight.py --after-push` shows the pull request's checks.
3. If it's on screen, try it at desktop width and at phone width (390 px), with demo data on and off.
4. Title the pull request with what a U1 owner can now do, because every merge to `main` publishes a release and the title becomes its release note ([docs/releasing.md](docs/releasing.md)).
5. GitHub runs the whole suite on Python 3.8, 3.10, 3.12 and 3.13 for every pull request (`.github/workflows/tests.yml`).

## Pieces that work on their own

You can use the first three without anything else from Deja Vu1. The plugin is the link between OrcaSlicer and the app. They're MIT licensed
unless it says something else.

- **A stand-in U1** (`tests/fake_moonraker.py`, started with `python3 tools/stand-in-printer.py`) answers like the printer does, so you can build a printer tool without a printer on your desk.
- **A G-code checker** for the command line, with a GitHub Action that runs it on every push ([docs/check-gcode.md](docs/check-gcode.md)).
- **The colour sensor's messages**, if you want to design your own sensor ([docs/colour-sensor-api.md](docs/colour-sensor-api.md)).
- **An OrcaSlicer plugin** that hands a sliced file to Deja Vu1 ([orca-plugin/README.md](orca-plugin/README.md), AGPL 3.0).

## Good places to help

- Reports from your Snapmaker U1: what Moonraker sends, and what the dashboard got right and wrong ([docs/first-connection.md](docs/first-connection.md)). Other firmware versions and the Extended Firmware are the most useful.
- Readings from your own colour checker next to filament of a known colour ([docs/colour-checker.md](docs/colour-checker.md)).
- Maintenance intervals from Snapmaker's documentation or from wear you measured.
- Accessibility fixes, clearer error messages, and tests for edge cases.

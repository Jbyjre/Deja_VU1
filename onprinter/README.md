# onprinter

Deja Vu1 for the Snapmaker U1's own touchscreen. The guide for people is [docs/on-printer.md](../docs/on-printer.md).

- `dvscreen/`: the screen program, standard-library Python 3.7+ with no packages. `python3 -m dvscreen --sim out/`
  draws every page in every look into PNG files, without a printer.
- `scripts/`: what runs on the printer (`install.sh`, `start.sh`, `stop.sh`, `gui-launcher.sh`, `phone-page.sh`).
- `install-from-computer.py`: copies `onprinter/`, `backend/` and `frontend/` to `/userdata/dejavu1` over `ssh` and
  runs `install.sh`.

Tests: `python3 -m unittest tests.test_onprinter_screen`. Fonts: `tools/make-screen-fonts.py` bakes Inter (SIL Open
Font License, `dvscreen/fonts/LICENSE-Inter.txt`).

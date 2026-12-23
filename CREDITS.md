# Credits

Deja Vu1 stands on other people's work: the printer software every U1 runs, the slicers that turn models into G-code,
the community firmware, Snapmaker's own documentation and a handful of open fonts and models. This page names each one,
says what Deja Vu1 does with it and gives its licence.

All the code in this repository was written for Deja Vu1 and is released under the MIT licence ([LICENSE](LICENSE)).
Where Deja Vu1 needed a fact from another project, such as an API address, a file format or the size of the U1's plate,
it was read from that project's public source or documentation and the code was written here. Nothing is copied from the
GPL and AGPL projects below. The one exception in licence is `orca-plugin/`, which runs inside OrcaSlicer and carries
OrcaSlicer's AGPL 3.0 for that folder.

## What Deja Vu1 talks to

- **Moonraker** (Arksine/moonraker, GPL-3.0) and **Klipper** (Klipper3d/klipper, GPL-3.0), with Snapmaker's U1 builds of
  them (Snapmaker/u1-moonraker, Snapmaker/u1-klipper). Every printer connection goes through Moonraker's published web
  API. Deja Vu1's client (`backend/moonraker_client.py`) and the stand-in printer its tests use
  (`tests/fake_moonraker.py`) follow that API and its documentation. The G-code pre-flight reads lines the way Klipper's
  tokeniser does.
- **The community Extended Firmware for the U1** (paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware, with its camera
  service paxx12/v4l2-mpp, GPL-3.0). Deja Vu1 shows the camera it publishes and signs in the way its Web Authentication
  expects, as its source and documentation describe.
- **OrcaSlicer** (SoftFever/OrcaSlicer, AGPL-3.0) and **Snapmaker Orca** (Snapmaker/OrcaSlicer, AGPL-3.0). Deja Vu1 runs
  one of them as a separate slicing engine that you install, or that it downloads for you from the official release.
  Neither is bundled. The U1's plate size, nozzle layer limits, preset folders and file formats come from their profiles.
  The Slicer's mouse and keys (turn rate, pan, zoom step, standard views and shortcuts) match Snapmaker Orca's, so your
  hands already know them. The OrcaSlicer plugin (`orca-plugin/`) uses only OrcaSlicer's documented `orca` module.
- **The Snapmaker Wiki** (wiki.snapmaker.com). Deja Vu1 keeps Snapmaker's U1 error code table (codes, titles, details
  and the guide each points to, with the page address and the day it was read) and quotes it as written, naming the
  source. It fetches a troubleshooting guide only when you ask for one and keeps it on your computer. The wiki states no
  licence for its text, so the repository holds the table of short facts and no guide text. Snapmaker's videos play in
  YouTube's own player after you press play.
- **Radio Browser** (radio-browser.info), a public list of internet radio stations run by volunteers. Deja Vu1 asks it only
  when you search for a station, and holds no copy.
- **Model Context Protocol** (modelcontextprotocol.io), the open standard AI apps use to reach other programs. Deja Vu1's end
  of it is written from the published specification, without its software kits.
- **Colour blindness simulation:** the matrices published by G. M. Machado, M. M. Oliveira and L. A. F. Fernandes, "A
  Physiologically-based Model for Simulation of Color Vision Deficiency", IEEE Transactions on Visualization and Computer
  Graphics, 2009. Confirm Print uses them to say when two colours look alike.
- **Services you choose to connect:** Spoolman, WLED, Home Assistant, ntfy, Discord, Telegram, Tailscale, Cloudflare
  Tunnel and the AI providers in Settings. Deja Vu1 uses each one's public API with your own account or key.

## Shipped with Deja Vu1

- **3DBenchy** by Creative Tools (3dbenchy.com), public domain (CC0) since February 2025. The sample model and the
  two-colour sample prints are cut from it (`backend/sample_assets/3dbenchy.stl`, reduced to 60,000 triangles).
- **Fonts:** Bricolage Grotesque, Instrument Sans and IBM Plex Mono, under the SIL Open Font License. Their licences are next to
  them in `frontend/fonts/`.
- **The Claude, ChatGPT and Gemini marks** on the product page's buttons belong to Anthropic, OpenAI and Google. The drawings are from Simple
  Icons (CC0). They're there so you can pick the AI you use, and none of the three has endorsed Deja Vu1.
- **Inter** by Rasmus Andersson, under the SIL Open Font License, drawn into small bitmap fonts for the printer's own
  screen (`onprinter/dvscreen/fonts/`, licence beside them; made by `tools/make-screen-fonts.py`).

## For the colour checker

- **CircuitPython** (adafruit/circuitpython, MIT) and Adafruit's **adafruit_as7341**, **adafruit_register** and
  **adafruit_bus_device** libraries (MIT). The colour checker's firmware (`hardware/colour-checker/code.py`) runs on
  CircuitPython and imports the AS7341 library. You install them on the Pico from Adafruit's bundle; Deja Vu1 does not
  ship them. The firmware itself follows the libraries' documented properties and the chip's datasheet.
- **CIE 1931 colour-matching curves**, as the multi-lobe fit in Table 1 of Wyman, Sloan and Shirley, "Simple Analytic
  Approximations to the CIE XYZ Color Matching Functions", *Journal of Computer Graphics Techniques* 2(2), 2013. Only the
  published coefficients are used, in `backend/sensor_calibration.py`.
- **AS7341 channel wavelengths** (eight visible bands from 415 to 680 nm), from the manufacturer's datasheet (ams OSRAM),
  used by the same file.
- **Reference colours and transmission distances for the bench test spools** (`backend/reference/bench_spools.json`):
  the makers' published figures (Prusa Research and Anycubic), and colour meter readings and transmission distances published by
  [FilamentColors.xyz](https://filamentcolors.xyz) under
  [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The values are used unchanged.

## In the first launch film

The first launch film is no longer in the repository (its history holds it).

- **Music** played from recorded instruments: the Salamander Grand Piano V3 by Alexander Holm (CC BY 3.0, so every post
  of a film credits it), the VSCO 2 CE solo contrabass, Virtuosity Drums, and the VCSL vibraphone and shaker (all CC0).

## Names

Snapmaker and U1 are Snapmaker's trademarks. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
Snapmaker sponsored a U1 for the project through its Innovation Fund (delivered 31 October 2026), and Deja Vu1 is tested
on it. The 3D twin is drawn from Snapmaker's published product photos and specifications; where a size is measured from
a photo or estimated, the app says so.

## Testers

U1 owners on the Snapmaker forum try Deja Vu1 on their own printers and send reports from the app. Their reports shape
what gets fixed first. Testers stay anonymous here unless they ask to be named.

## How it was made

Deja Vu1 is written with the help of AI coding assistants (Claude and OpenAI Codex), working from the maintainer's
direction. `CLAUDE.md` and `.claude/rules/` hold the working notes those sessions follow, and every change is in the
public history. Every claim in the app and README is meant to be checkable: Settings › About › "Check it yourself" runs a
set of real checks in your own copy, and the full test suite runs with `python3 -m unittest discover tests`.

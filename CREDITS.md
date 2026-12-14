# Credits

Deja Vu1 is its own code (MIT licence, see [LICENSE](LICENSE)). It works
alongside, talks to, or ships a few things made by others. They are listed
here with what Deja Vu1 does with each.

## Talked to, never copied

- **Moonraker** (Arksine/moonraker, GPL-3.0) and **Klipper**
  (Klipper3d/klipper, GPL-3.0), and Snapmaker's U1 builds of them
  (Snapmaker/u1-moonraker, Snapmaker/u1-klipper). Deja Vu1 talks to a
  printer through Moonraker's published web API. Its own client
  (`backend/moonraker_client.py`) and the stand-in printer used by the tests
  (`tests/fake_moonraker.py`) were written from reading that source and its
  documentation; no code was copied. The G-code pre-flight reads lines the
  way Klipper does, written from reading Klipper's tokeniser.
- **The community Extended Firmware for the U1** (paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware
  and its camera service paxx12/v4l2-mpp, GPL-3.0). Deja Vu1 reads the camera
  it publishes and signs in the way its Web Authentication expects. The
  addresses and formats were read from its source and documentation; no code
  was copied.
- **The Snapmaker Wiki** (wiki.snapmaker.com). Deja Vu1 keeps Snapmaker's U1 error code reference table (the codes,
  their titles and details, the guide each points to, with the page address and the day it was read) and quotes
  it as written, naming its source. It reads troubleshooting guides from the wiki when you ask for one and keeps
  them on your computer only. The pages state no licence for their text, so Deja Vu1 keeps the table, a list of
  short facts, and no guide text. Snapmaker's videos play in YouTube's own player after you press play.
- **OrcaSlicer** (SoftFever/OrcaSlicer, AGPL-3.0) and **Snapmaker Orca**
  (Snapmaker/OrcaSlicer, AGPL-3.0). Used as an external slicing engine that
  you install yourself; nothing of either is bundled. Facts about the U1
  (plate size, nozzle layer limits, preset folder names and file formats)
  were read from their profiles and source; no files were copied. The Slicer's mouse and keys (the turn rate, the pan,
  the zoom step, the standard views and the shortcut list) were read from Snapmaker Orca's source and shortcut list and
  written again here; no code was copied. The OrcaSlicer plugin (`orca-plugin/`, AGPL-3.0 for that folder) was written
  from OrcaSlicer's published plugin developer pages and calls only its documented `orca` module.

- **CircuitPython** (adafruit/circuitpython, MIT) and Adafruit's **adafruit_as7341**, **adafruit_register** and
  **adafruit_bus_device** libraries (MIT). The colour checker's firmware (`hardware/colour-checker/code.py`) runs on
  CircuitPython and imports the AS7341 library. Deja Vu1 does not ship them: you install them on the Pico from
  Adafruit's bundle. The firmware is Deja Vu1's own code, written from the libraries' documented properties and the
  chip's datasheet.

## Shipped with Deja Vu1

- **3DBenchy** by Creative Tools (3dbenchy.com), public domain (CC0) since
  February 2025. The sample model and the two-colour sample prints are cut
  from it (`backend/sample_assets/3dbenchy.stl`, reduced to 60,000
  triangles).
- **Fonts**: Bricolage Grotesque, Instrument Sans and IBM Plex Mono, under
  the SIL Open Font License; their licences are beside them in
  `frontend/fonts/`.

## Published numbers used

- **CIE 1931 colour-matching curves**, as the multi-lobe fit in Table 1 of Wyman, Sloan and Shirley,
  "Simple Analytic Approximations to the CIE XYZ Color Matching Functions", *Journal of Computer Graphics
  Techniques* 2(2), 2013. Only the published coefficients are used, in `backend/sensor_calibration.py`; the
  code around them is Deja Vu1's own.
- **AS7341 channel wavelengths** (eight visible bands from 415 to 680 nm), from the manufacturer's
  datasheet (ams OSRAM), used by the same file.

## In the launch film

`frontend/media/` holds the launch film the product page plays. The app does
not need it. The film's working files and the tools that made it are kept in
the maintainer's private repository.

- **Film music** is played from recorded instruments: the Salamander Grand Piano
  V3 by Alexander Holm (CC BY 3.0, so every post of a film must credit it), the
  VSCO 2 CE solo contrabass, Virtuosity Drums, and the VCSL vibraphone and shaker
  (all CC0).

## Names

Snapmaker and U1 are Snapmaker's names. Deja Vu1 is an independent project,
not made or endorsed by Snapmaker. Snapmaker sponsored a U1 for the project
through its Innovation Fund (delivered 31 October 2026), and Deja Vu1 is
tested on it. The digital twin is drawn from
Snapmaker's published product photos and specifications; where a size is
measured from a photo or estimated, the app says so.

## How it was made

Deja Vu1 is written with the help of AI coding assistants (Claude and OpenAI Codex), working
from the maintainer's direction; `CLAUDE.md` and `.claude/rules/` hold the
working notes those sessions follow. Every claim in the app and README is meant to be checkable:
Settings → About → "Check it yourself" runs a set of real checks in your own
copy, and the full test suite runs with `python3 -m unittest discover tests`.

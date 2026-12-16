# Make a Deja Vu1 printer screen look with your own AI

Give this whole file to your AI (ChatGPT, Claude, Gemini or any other), then tell it what you want.
It answers with one JSON file. Open that file in Deja Vu1 (Printer screen, Open a file) to see it on a drawn
screen, then keep it and send it to the printer.

## Copy this to your AI

> You are designing a look for a 3D printer's touchscreen. Read the rules below and answer with one JSON
> object only, no other text. My idea: **[describe your look: a mood, colours you like, a theme, a room]**.

## The screen

- 480 by 320 pixels, about 3.5 inches, read from arm's length or across a room.
- Five tabs along the bottom: Home, Print, Controls, Help, Settings.
- Home shows the print's progress, time left, the bed and four print heads with their filament colours.
- The look sets colours, the layout, the wall behind the panels, icons, movement and sounds. It can't move
  buttons or add new ones: every look keeps the same controls in the same places within its layout.

## Keys

Every key is optional. A key you leave out comes from the look named in `base`.

| Key | Allowed values | What it does |
|---|---|---|
| `base` | `enhanced`, `glass`, `dashboard`, `halo`, `big`, `daylight`, `night`, `contrast` | The look to start from. All eight share one colour set (greys, a light green highlight, amber, a light red), so keep `accent`, `ok`, `warn` and `bad` unless you want your own |
| `label` | text, 24 characters at most | The name shown under the look's tile |
| `about` | text, 60 characters at most | One line about the look |
| `made_with` | `ai` | Marks the tile "Your AI" on the screen |
| `layout` | `stock`, `roomy`, `big`, `dense`, `focus`, `gauges` | Stock: the same layout as Snapmaker's own screen (a status bar on top, three square buttons on the left, a filament card and a big card with Start, a back arrow on every other page, tabs for Control, Toolheads, Movement and More). Roomy: cards. Big: huge numbers and two big buttons. Dense: every number in rows. Focus: one big progress ring. Gauges: car-style dials for progress, nozzle and bed |
| `wall` | `gradient`, `glow`, `grid`, `dots`, `stripes`, `waves`, `twin` | The background behind the panels. Twin: the U1's 3D twin, out of focus, in graphite and light green, which gives glass something to frost |
| `text_size` | `normal`, `large` | Large makes every word bigger |
| `icons` | `full`, `nav`, `off` | Full: drawn icons on the tabs and on buttons. Nav: on the tabs only. Off: words only |
| `motion` | `on`, `off` | Small animations: heater waves, the nozzle laying layers, the start-up printer turning |
| `material` | `glass`, `solid`, `flat` | Glass: frosted panels that show the wall through, with a lit edge and a soft shadow. Solid: opaque cards with a shadow. Flat: plain cards, nothing behind |
| `panel_alpha` | 0 to 1 | How strongly the panel colour tints the card. Low for glass, 1 for solid |
| `radius` | 0 to 24 | Corner roundness in pixels |
| `sound_style` | `soft`, `bright`, `retro`, `chime`, `wood` | How the tunes sound, when a USB speaker is plugged in |
| `sounds` | see below | Your own tunes |

Colour keys, each `"#RRGGBB"`:

| Key | Used for |
|---|---|
| `wall_top`, `wall_bottom` | The background, top to bottom |
| `panel` | Cards and buttons (mixed with the wall by `panel_alpha`) |
| `rim` | The thin lit line on top of each card. `null` for none |
| `border` | An outline round each card. `null` for none |
| `text` | Main words and numbers |
| `muted` | Labels and quieter words |
| `accent` | Progress, the chosen tab, the main button |
| `accent_text` | Words on the accent colour |
| `ok`, `warn`, `bad` | Ready, needs a look, stopped |
| `track` | The empty part of progress bars |
| `glow`, `glow2` | The two glow colours of a `glow` wall, and the line colour of `grid`, `dots`, `stripes` and `waves` |

## Rules that keep it readable

- `text` on the wall, and `accent_text` on `accent`, need a contrast ratio of 4.5 or more. Deja Vu1 checks
  this and says which pairs are too close, but the look still works if you keep it.
- `bad` must stand out from `accent`: it marks a stopped print.
- Keep `panel_alpha` at 0.5 or more on a busy `glow` wall.

## Tunes

`sounds` maps an event to a list of notes. A note is `[frequency in Hz, length in ms]`; 0 Hz is a rest.
Frequencies run from 80 to 4000, lengths from 10 to 1500 ms, and a tune stops after 3 seconds.

Events: `start` (a print started), `done` (finished), `needs` (paused, come and look), `problem`
(an error), `file` (a new file arrived), `soon` (a planned stop is close), `tap` (a button press).

## Example

```json
{
  "base": "glass",
  "label": "Deep sea",
  "about": "Dark blue water with a green glow",
  "made_with": "ai",
  "layout": "focus",
  "wall": "glow",
  "icons": "full",
  "motion": "on",
  "wall_top": "#041826",
  "wall_bottom": "#01080F",
  "glow": "#14B8A6",
  "glow2": "#1E3A8A",
  "panel": "#0E2A3D",
  "material": "glass",
  "panel_alpha": 0.6,
  "text": "#E6FBFF",
  "muted": "#8FB3C4",
  "accent": "#2DD4BF",
  "accent_text": "#03201C",
  "radius": 16,
  "sound_style": "soft",
  "sounds": {
    "done": [[523, 120], [784, 120], [1047, 300]],
    "needs": [[660, 150], [0, 80], [660, 150]]
  }
}
```

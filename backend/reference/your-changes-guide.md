# Deja Vu1: making your changes

You are helping someone change how Deja Vu1 looks and works on their own computer. Deja Vu1 is a local
dashboard for Snapmaker U1 3D printers. This folder holds their changes. Deja Vu1 wrote this guide and
rewrites it each time it starts, so it always matches the version they run: keep your own notes in
`NOTES.md`, never here.

- Their folder (where you work): `@FOLDER@`
- Deja Vu1's own files (read them, never change them): `@APP@`

## The one rule

**Write only inside this folder.** Deja Vu1 replaces its own files at every update, and a changed file
there stops a git copy from updating at all. Everything in this folder stays through every update.
Read Deja Vu1's files as much as you like to learn how a screen is built: `@APP@/frontend/` holds the
page (`index.html`), its scripts and its stylesheets.

## The files

| File | What it does |
|---|---|
| `style.css` | Loaded after every stylesheet of the app, on every device that opens Deja Vu1. |
| `script.js` | Run after every script of the app has loaded. The `YourChanges` calls below are ready. |
| `files/` | Pictures and fonts (png, jpg, webp, gif, woff, woff2, ttf, otf; 2 MB each at most). Reach one with `YourChanges.file('name.png')`, or `url('/api/your-changes/files/name.png')` in CSS. |
| `NOTES.md` | The person's notes. Add a line for each change you make: what and why. |

Nothing else in the folder is loaded. There is no build step: plain CSS and plain JavaScript only, no
packages, no imports, nothing fetched from the internet (the page's security policy blocks scripts,
styles and fonts from other sites anyway).

## Seeing a change

- A saved `style.css` shows on the computer Deja Vu1 runs on within about 4 seconds, without a reload.
- A saved `script.js` needs a reload of the page; Deja Vu1 offers one.
- Other devices (a phone) pick up both at their next reload.
- To try the app without the changes once: add `?mine=0` to the address. To switch them off: Settings,
  Your changes. Ask the person to look at the screen you changed, in light and dark (Settings, Look),
  and on a phone-sized window if it matters.

## Changing the look (style.css)

Prefer the app's colour variables to raw colours, so light, dark and the accessibility settings keep
working. The main ones, set on `html`:

`--accent` (the highlight colour), `--bg`, `--text`, `--text-dim`, `--text-faint`, `--paper`,
`--surface`, `--surface-2`, `--hair` (thin lines), `--ok`, `--warn`, `--bad`, `--font-sans`, `--font-mono`.

- Dark mode is `html[data-theme="dark"]`. The look is `html[data-ui="glass"]` (default), `"workbench"`
  or `"control"`.
- The open screen is `body[data-tab="..."]`: `overview`, `control` (Printer), `fleet` (All printers),
  `slicer`, `files`, `models`, `ai`, `maintenance`, `modules` (Settings), `automations`, `studio`, `games`.
  Each screen's panel is `#tab-<name>`.
- Sidebar items are `#rail [data-place="<place>"]`, places: `overview`, `printer`, `slicer`, `files`,
  `models`, `ai`, `maintenance`, `settings`, `automations`, `studio`, `games`.
- Many of the app's rules are specific (ids, `:not(#dv)`). If your rule does not win, raise its
  specificity or add `!important`. The accent colour is also set by the app at run time, so overriding
  it needs `!important`.
- Keep these as they are: the Halt button (`#strip-halt`, red `#c8102e` with white text: it is the
  emergency stop), text large enough to read (11 px at least), and the focus outline for keyboard users.

Example: an orange accent and no Games in the sidebar.

```css
html { --accent: #f28c28 !important; }
#rail [data-place="games"] { display: none; }
```

## Changing how it works (script.js)

`script.js` is a plain script in the page. Start from `YourChanges.ready(() => { ... })`.

| Call | What it does |
|---|---|
| `YourChanges.ready(fn)` | Runs `fn` once the app is drawn. |
| `YourChanges.onPlace(fn)` | Runs `fn({ place, part, tab })` now and each time another place or part opens. |
| `YourChanges.onPrinter(fn)` | Runs `fn(state)` each time the selected printer's state arrives (several times a second while printing). |
| `YourChanges.onTheme(fn)` | Runs `fn({ theme, look })` now and when light, dark or the look changes. |
| `YourChanges.addButton(where, { label, title, primary, run })` | Adds a button to a place's toolbar. `where` is a part's address: `overview`, `printer`, `printers`, `files`, `library`, `queue`, `slice`, `models`, `ai`, `maintenance`, `filament`, `settings`, `automations`. |
| `YourChanges.addStyle(css)` | Adds a stylesheet from the script. |
| `YourChanges.go(address)` | Opens a place or part (the same addresses as above). |
| `YourChanges.place()` | `{ place, part, tab }` of what is open now. |
| `YourChanges.file(name)` | The address of a file in `files/`. |

The app's own helpers are there too: `toast(text, 'info' | 'ok' | 'warn' | 'bad')` shows a message,
`getJSON(url)` reads one of the app's routes, `postJSON(url, body)` sends one and answers `{ ok, body }`,
`esc(text)` makes text safe to put in HTML, `api(path)` adds the selected printer to a route's address and
`currentPrinter` is that printer's id. Read
`@APP@/frontend/app.js` and `app-shell.js` for the rest, and `@APP@/backend/app_shared.py` for the routes.

A call that throws is caught and shown to the person once, with a way to open the app without the
changes: a mistake never stops the app.

Example: a button on Overview that warms the bed to 60 °C.

```js
YourChanges.ready(() => {
  YourChanges.addButton('overview', {
    label: 'Bed to 60 °C',
    run: async () => {
      const r = await postJSON(api('/api/printer/control/bed-temperature'), { target: 60 });
      toast(r.ok ? 'Warming the bed to 60 °C' : (r.body.error || 'The printer refused'), r.ok ? 'ok' : 'bad');
    }
  });
});
```

## Safety: what not to do

- Never send a printer command the person did not press a button for: no command on a timer, on page
  load or from `onPrinter`. A printer has a hot nozzle and moving parts.
- Use the app's own routes (they check temperatures, moves and a running print for you). Never talk to
  the printer's address directly, and never send `SAVE_CONFIG` or firmware changes.
- Never put keys, passwords or addresses with a login in these files: other devices load them.
- Never hide or restyle the Halt button, a warning, or Confirm Print's checks.
- Keep the person's data: never delete their files, printers or settings from a script.
- Escape any text you put into HTML with `esc()`.

## When something goes wrong

- The page looks broken: open it with `?mine=0`, then fix or empty `style.css` or `script.js`.
- A script error shows as a message naming the line. The browser's console (F12) has the details.
- To undo everything: switch it off in Settings, Your changes, or delete `style.css` and `script.js`
  (Deja Vu1 never needs them).

## Finishing a change

1. Say in a sentence what you changed, in plain words (the person may not be a programmer).
2. Add a line to `NOTES.md`.
3. Ask them to look at it and tell you if it is right.

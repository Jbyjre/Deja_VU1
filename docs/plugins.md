# Plugins

A plugin adds something to Deja Vu1 without changing the app itself. It can have a small screen of its own (a pane), house rules that Confirm Print checks before every print, and buttons that send the printer a few lines of G-code. You add one in Settings, Plugins, with Add a plugin folder.

A plugin can only do what you allow. Each one starts switched off and isn't allowed anything, so you can read what it asks for, tick what you agree to, and then switch it on.

## What a plugin folder holds

There's one `plugin.json` and, if it has a pane, one script. Only `.json`, `.js`, `.css`, `.md` and `.txt` files are taken, up to 200 KB each and 500 KB in all.

```json
{
  "id": "house-rules",
  "name": "House rules",
  "version": "1.0.0",
  "description": "What it does, in one sentence.",
  "author": "Your name",
  "permissions": ["printer.read", "printer.command"],
  "pane": { "title": "Heads at a glance", "script": "pane.js" },
  "checks": [
    { "id": "no-petg-smooth", "level": "refuse", "say": "No PETG on the smooth plate.",
      "when": { "material": "PETG", "bed_type_contains": "smooth" } }
  ],
  "actions": [
    { "id": "say-hello", "name": "Say hello on the printer's screen", "gcode": ["M117 Hello"] }
  ]
}
```

- `id` is 2 to 40 lower-case letters, digits and hyphens. A new copy with the same `id` replaces the old one, starts switched off again and goes back to the practice printer.
- `permissions` can be any of the five below. Only ask for what the plugin needs.
- `pane` is optional: a title and the script that draws it.
- `checks` are optional, up to 20. Each is a refusal (`"level": "refuse"`, the print can't start) or a warning (`"level": "warn"`, you confirm it), with the sentence Confirm Print shows and the conditions that all have to be true.
- `actions` are optional, up to 10, with 1 to 20 lines of G-code each. They need `printer.command`. Each one gets a button on the plugin's card, and you can pick it under Then in Workshop, Automations.

`docs/plugins/house-rules` is a complete example that you can add as it is.

## Permissions

| Permission | What it lets the plugin do |
|---|---|
| `printer.read` | See the printer's state, temperatures and loaded filament |
| `printer.command` | Send the printer G-code |
| `files.read` | See your list of print files |
| `files.write` | Save a G-code or text file to your files |
| `network` | Reach websites from its pane |

A plugin never sees the printer's address or serial number. It can keep a few values of its own with `storage.get` and `storage.set`, which need no permission.

## Conditions for checks

A check applies when all the conditions in its `when` are true.

| Condition | True when |
|---|---|
| `material` | A head the print uses holds this material (`"PETG"`) |
| `bed_type_contains` | The plate the file was sliced for contains this text |
| `hours_over` | The print is estimated at more than this many hours |
| `grams_over` | It uses more than this many grams of filament |
| `cost_over` | Its estimated cost is more than this |
| `heads_over` | It uses more than this many heads |

## The pane

A pane's script runs in a sealed frame. It can't read Deja Vu1's page, its storage or its cookies, and it can't reach the network unless you allowed `network`. It only talks to Deja Vu1 through one function:

```js
const state = await dejavu.call('printer.state');
document.getElementById('root').textContent = state.state;
```

The calls are `printer.state`, `printer.command` (`{ gcode: 'M117 Hi' }`, one line a call), `files.list`, `files.save` (`{ name, text }`), `storage.get` (`{ key }`) and `storage.set` (`{ key, value }`). The server checks each one again against what you allowed, and a pane can make 20 calls a second at most. If you show text from the printer or a file, write it with `textContent` and not `innerHTML`.

## Staying safe

- **The practice printer.** Everything a plugin sends goes to a simulated printer until you press Allow the real printer on its card. The card lists what it sent. If the plugin changes, it goes back to practice.
- **Switched off on a problem.** If a pane throws an error or misses three answers in a row, it's closed and its plugin is switched off, with the reason on its card.
- **Safe start.** The Plugins card always has Start with every plugin off. You can also open Deja Vu1 with `?safe=1` at the end of the address, and it offers this by itself if a plugin's pane was open when the page last froze.
- Watch-only mode and the hold during an update count for plugins too.

## Built in

Print cost is a built-in plugin. Its switch is the same one as on the Prints screen's Print cost card. Safe start turns it off too, and if you take away its `printer.read` permission, it stops.

## From your slicer

You can also send each export from Snapmaker Orca or OrcaSlicer to Deja Vu1, so your plugins' checks run on it in Confirm Print. `slicer-handoff/README.md` explains how.

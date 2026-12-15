# Your changes

Ask your own AI to change how Deja Vu1 looks and works. You keep using Deja Vu1 as you installed it: there is no
copy of the project to make, keep up to date or merge. Your changes sit in one folder on your computer, stay through
every update and are never sent anywhere.

It works with any AI that can edit files on your computer: Claude Code, Codex, Cursor, VS Code with an assistant, or
one you run yourself. You can also write the changes by hand.

## Start

1. Open Settings, **Your changes**, on the computer Deja Vu1 runs on, and press **Set up my folder**.
2. Press **Copy its path** (or **Open the folder**).
3. Start your AI in that folder. With Claude Code, in a terminal:

   ```
   cd "<the path you copied>"
   claude
   ```

   With Codex, run `codex` instead. With Cursor or VS Code, open the folder.
4. Say what you want. **Copy a prompt for your AI** gives you a first message to paste. Some ideas: make the sidebar
   orange, hide Games, add a Preheat PLA button to Overview.

A change to the look shows on that computer within a few seconds, without a reload. A change to how something works
needs a reload, and Deja Vu1 offers one. Phones and other devices pick up both the next time they load the page.

## What is in the folder

The folder is `your-changes` inside your Deja Vu1 data folder (`backend/data/your-changes/` unless you set
`DEJAVU_DATA_DIR`). Updates never write there.

| File | What it is |
|---|---|
| `style.css` | Your changes to the look. Loaded after every stylesheet of the app. |
| `script.js` | Your changes to how it works. Run after every script of the app has loaded. |
| `files/` | Pictures and fonts the two can use (png, jpg, webp, gif, woff, woff2, ttf, otf; 2 MB each at most). |
| `AGENTS.md` | The guide your AI reads first: the rule to write only in this folder, the app's colour names and screens, the calls `script.js` can use and what never to do. Deja Vu1 writes it again each time it starts, so it matches the version you run. |
| `CLAUDE.md` | Points Claude Code at `AGENTS.md`. |
| `NOTES.md` | Your own notes. Deja Vu1 never writes to it. The guide asks your AI to add a line for each change. |

Nothing else in the folder is loaded. Plain CSS and JavaScript only: no build step and no packages, and the page's
security policy blocks scripts, styles and fonts from other sites.

## If something goes wrong

- **A mistake in `script.js`** is caught. Deja Vu1 shows one message with the problem and an **Open without them**
  button, and the rest of the app keeps working.
- **The page will not open at all:** add `?mine=0` to the end of the address (for example
  `http://localhost:8000/?mine=0`). That visit opens without your changes; the folder is untouched.
- **To stop using them:** switch off **Use my changes** in Settings, Your changes. Switch it on again whenever you like.
- **To undo everything:** delete `style.css` and `script.js`. Deja Vu1 never needs them.

## Who can change what

- Only someone at the computer Deja Vu1 runs on can write the folder: you, or an AI you started there. No page and no
  route writes to it.
- Setting up the folder and switching your changes on or off work only from a browser on that computer. A phone or
  another device can see whether they are on, never the folder's path.
- When they are on, every device that opens Deja Vu1 loads them, so never put a key or a password in these files.
- Restoring a backup can bring the folder back. It then stays off until you switch it on again in Settings.
- The guide tells your AI to leave Halt, warnings and Confirm Print's checks alone and to send a printer command only
  from a button you press. Your changes run with the same rights as the page, so read what your AI made before you
  rely on it, as you would any code you add.

## The online demo

The online demo has no computer behind it, so it has no folder to change. The Your changes card says so there.

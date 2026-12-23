# Your changes

You can ask your own AI to change how Deja Vu1 looks and works. You keep the copy you installed, so there's no second project to make,
update or merge. Your changes go in one folder on your computer. They survive every update and are never sent anywhere.

It works with any AI that can edit files on your computer, such as Claude Code, Codex, Cursor, VS Code with an assistant, or one you run
yourself. You can write the changes by hand too.

## Start

1. On the computer that runs Deja Vu1, open Settings, **Your changes**, and press **Set up my folder**.
2. Press **Copy its path** or **Open the folder**.
3. Start your AI in that folder. For Claude Code, that's this in a terminal:

   ```
   cd "<the path you copied>"
   claude
   ```

   For Codex, run `codex` instead. In Cursor or VS Code, just open the folder.
4. Say what you want. **Copy a prompt for your AI** gives you a first message to paste. You could ask it to make the sidebar orange, hide
   Games, or add a Preheat PLA button to Overview.

If you change how something looks, you see it on that computer within a few seconds, without a reload. If you change how something works,
the page has to reload, and Deja Vu1 offers to do that. Phones and other devices get both the next time they load the page.

## What is in the folder

The folder is `your-changes` in your Deja Vu1 data folder. That's `backend/data/your-changes/`, unless you set `DEJAVU_DATA_DIR`. Updates
never write there.

| File | What it is |
|---|---|
| `style.css` | Your changes to the look. It loads after all of the app's own stylesheets. |
| `script.js` | Your changes to how it works. It runs once all of the app's scripts have loaded. |
| `files/` | Pictures and fonts for those two (png, jpg, webp, gif, woff, woff2, ttf, otf, up to 2 MB each). |
| `AGENTS.md` | The guide your AI reads first. It says to write only in this folder, names the app's colours and screens, lists the calls `script.js` can use and says what never to do. Deja Vu1 writes it again each time it starts, so it always matches your version. |
| `CLAUDE.md` | Sends Claude Code to `AGENTS.md`. |
| `NOTES.md` | Your own notes, which Deja Vu1 never writes to. The guide asks your AI to add a line for each change. |

Nothing else in the folder is loaded. It has to be plain CSS and JavaScript, without a build step or packages, and the page's security
policy blocks scripts, styles and fonts from other sites.

## If something goes wrong

- If there's a mistake in `script.js`, Deja Vu1 catches it, shows you what the problem is with an **Open without them** button, and the
  rest of the app keeps working.
- If the page won't open at all, add `?mine=0` to the end of the address, like `http://localhost:8000/?mine=0`. That opens it once without
  your changes and leaves the folder alone.
- To stop using your changes, switch off **Use my changes** in Settings, Your changes. You can switch it back on whenever you like.
- To undo everything, delete `style.css` and `script.js`. Deja Vu1 doesn't need them.

## Who can change what

Only someone at the computer that runs Deja Vu1 can write in the folder, so that's you or an AI you started there. No page and no route of
the app writes to it. Setting it up and switching your changes on or off also only works from a browser on that computer. A phone can see
whether they're on, but never where the folder is.

When they're on, every device that opens Deja Vu1 loads them, so don't put a key or a password in these files. If you restore a backup, the
folder can come back with it, and it stays off until you switch it on again.

The guide tells your AI to leave Halt, warnings and Confirm Print's checks alone, and to only send a command to the printer from a button
you press. Still, your changes can do anything the page can do. Read what your AI made before you rely on it, like you would with any code.

## The online demo

The online demo doesn't have a computer behind it, so there's no folder to change, and the card there tells you so.

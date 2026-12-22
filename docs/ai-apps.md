# Your own AI app and your printer

Deja Vu1 has an assistant of its own. If you would rather talk to an AI app you already use on this computer, such as Claude
Desktop, that app can read your printer through Deja Vu1. It works over the Model Context Protocol (MCP), the standard many AI apps
share for using other programs.

## Switch it on

It is off until you choose. Open **Settings, Advanced, Your own AI app**:

- **Only look** lets the app read the printer, your files, the queue, the camera, past prints and the black box. It changes
  nothing.
- **Look and help** also lets it pause, set a light or a fan, line up files and save the rest of a stopped print.

Then copy the settings the card shows into the AI app. In Claude Desktop that is Settings, Developer, **Edit Config**. Quit the
app, open it again and ask:

- How is my printer doing?
- Is `cup.gcode` safe to print with what is loaded now?
- Why did last night's print stop?

## What stays with you

Heating, pushing filament, running macros, calibrating, cancelling and starting a print are refused, whatever the app asks. So
are rules that would act by themselves later. The answer tells the app that a person does this in Deja Vu1. Every other call
passes the same checks as the built-in assistant: watch-only mode, switched-off modules and the limits.

What the app reads goes to the company that runs its AI, camera pictures included. Deja Vu1 sends nothing by itself. Only
apps on the computer running Deja Vu1 can connect, and the card lists what was asked lately.

## For other clients

The command is `python3 start.py --mcp`. It speaks MCP over standard input and output: the 2026-07-28 revision, and
the older ones that open with `initialize` (2025-11-25 back to 2024-11-05).

Tested with recorded messages of both kinds and with the practice printers. It has not been run inside each AI app.

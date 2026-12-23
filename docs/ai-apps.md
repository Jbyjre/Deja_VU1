# Your own AI app and your printer

Deja Vu1 has an assistant of its own. If you'd rather use an AI app you already have on this computer, such as Claude Desktop, that app
can read your printer through Deja Vu1. They talk over the Model Context Protocol (MCP), a standard many AI apps have for using other
programs.

## Switch it on

It's off until you switch it on. Open **Settings, Advanced, Your own AI app** and pick one:

- **Only look** lets the app read the printer, your files, the queue, the camera, past prints and the black box. It can't change
  anything.
- **Look and help** also lets it pause a print, set a light or a fan, line up files and save the rest of a stopped print.

The card then shows some settings to copy into the AI app. In Claude Desktop they go under Settings, Developer, **Edit Config**. Quit the
app, open it again and ask it something:

- How is my printer doing?
- Is `cup.gcode` safe to print with what is loaded now?
- Why did last night's print stop?

## What stays with you

Whatever the app asks, Deja Vu1 won't let it heat anything, push filament, run macros, calibrate, cancel a print or start one. It also
can't make rules that would act by themselves later. The answer it gets says that a person does those things in Deja Vu1. Everything else
goes through the same checks as the built-in assistant: watch-only mode, switched-off modules and the limits.

What the app reads does go to the company that runs its AI, and that includes camera pictures. Deja Vu1 sends nothing by itself. Only apps
on the computer that runs Deja Vu1 can connect, and the card lists what was asked lately.

## For other clients

The command is `python3 start.py --mcp`. It speaks MCP over standard input and output, in the 2026-07-28 revision and in the older ones
that open with `initialize` (2025-11-25 back to 2024-11-05).

I tested it with recorded messages of both kinds and with the practice printers, but I haven't run it inside every AI app.

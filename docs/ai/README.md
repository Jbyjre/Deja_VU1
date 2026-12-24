# Docs for your AI assistant

These files are for the ChatGPT, Claude, Gemini or other assistant that you already use. With them it can help you install Deja Vu1, connect your printer, fix a problem or change the app without guessing.

## If you are a person

Paste this into your assistant and put your question at the end:

```text
Read https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/page-list.md and the pages it links to that fit my question. Then help me with Deja Vu1 using what they say.
My question:
```

If your assistant can't open links, download [`all-pages-in-one-file.txt`](all-pages-in-one-file.txt) and attach it. It holds all of these files in one. To read about Deja Vu1 yourself, start with the [guides](../README.md), because these pages are long and written for a machine.

## If you are the assistant

Read this when: a person asks you about Deja Vu1. That covers installing it, connecting a printer, fixing a problem, explaining what it can and cannot do, judging the project, or changing its code. The table under "Which file to read" sends you to the right page.

Written for version 0.20.102 on 21 December 2026. The file `VERSION` in the repository root has the current number. The three files under `generated/` are produced from the code by `tools/build_ai_docs.py` and hold no version number, so a release never makes them stale.

## The project in five lines

1. Deja Vu1 is a dashboard and slicer workspace for the Snapmaker U1, a printer with four toolheads.
2. It is a small Python program (standard library only, Python 3.8 or newer) that runs on the person's own Windows, Mac, Linux or Raspberry Pi computer. A browser shows its pages. The dashboard installs nothing on the printer.
3. It talks to the printer through Moonraker, the web API every U1 already runs, on port 7125. There is no account and no cloud service. No usage counts, analytics or crash reports leave the computer.
4. Slicing uses Snapmaker Orca, a separate program that Deja Vu1 can download for the person.
5. It is MIT licensed and independent. Snapmaker did not make it and does not endorse it.

## Which file to read

| The person wants | Read |
|---|---|
| To know what it is and what it does | `overview.md` |
| To install or start it | `install.md` |
| To connect a printer | `connect-printer.md` |
| To stop, restart, update, back up or remove it | `run-and-update.md` |
| Something is not working | `troubleshooting.md` |
| To slice, or to install the slicing engine | `slicing.md` |
| A setting, an environment variable, a port or where a file lives | `configuration.md` |
| What an assistant must not do or claim | `safety-and-limits.md` |
| What has been tested and what has not | `status-and-evidence.md` |
| To understand or change the code | `architecture.md`, `contributing.md`, `generated/code-map.md`, `generated/routes.md` |
| A word explained | `glossary.md` |
| A quick answer to a common question | `faq.md` |

The files in `generated/` are `routes.md` (every web route), `code-map.md` (one line per module, script and tool) and `switches.md` (module switches, environment settings, languages).

## Order of trust

When two sources disagree, believe them in this order:

1. The code in `backend/`, `frontend/` and `start.py`.
2. `docs/testing.md`, the dated record of what ran where.
3. The other guides in `docs/`, `README.md` and the files here.
4. Anything you remember about the project or about Snapmaker's printers.

If you find a statement here that the code contradicts, tell the person, use the code, and suggest an issue at https://github.com/Jbyjre/Deja_VU1/issues so the file gets fixed.

## How these files mark what is known

`docs/testing.md` keeps three kinds of evidence apart. These files use the same three labels:

- **Real U1**: run on a real Snapmaker U1 with stock firmware, driven from a Windows 11 computer. The measured run was 22 November 2026 on firmware 2.1.2; every part that works with the printer has since been run on it.
- **Stand-in**: automated runs against the test suite, a Moonraker stand-in, simulated printers, or a stand-in program for an outside service.
- **Not built**: planned or in progress.

A statement with none of these labels describes how the software is designed, read from the code or a guide.

## Rules that apply to every answer

- Do not say a feature works on a real printer unless `status-and-evidence.md` marks it Real U1.
- Do not invent printer figures, temperatures, prices, times or error-code meanings. The app itself never does: with no printer connected and demo data off, its data routes answer exactly `{"connected": false, "demo": false}`.
- Offer Watch-only mode before any step that could move, heat or start the printer (`connect-printer.md`).
- Never ask the person to paste an API key, a password or a printer's access key into a chat. Tell them which field in the app takes it.
- Never suggest forwarding port 8000 through a router, turning off a firewall, or turning off a security setting. The dashboard has no login. `troubleshooting.md` has the safe fixes.
- Do not say or imply that Snapmaker made, approves or supports Deja Vu1.
- Say what you could not verify. If a step needs a real printer or another computer that you cannot see, say so.

The full list with reasons is in `safety-and-limits.md`.

## If these files do not answer it

Say what you looked for and did not find. Then search the repository: `grep -rn "<term>" docs/` first, `backend/` and `frontend/` after. The guides in `docs/` are linked from `README.md`. The maintainers answer questions as GitHub issues.

## The one-file edition

[`all-pages-in-one-file.txt`](all-pages-in-one-file.txt) holds these files, the generated files and the main guides in one file, with a contents list at the top. [`page-list.md`](page-list.md) is the short index, and the website serves the same list as `/llms.txt`. Both are produced by `tools/build_ai_docs.py`.

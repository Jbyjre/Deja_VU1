# Deja Vu1

> Deja Vu1 is a free app that gives the Snapmaker U1, a printer with four toolheads, its own AI (print watch, part design, changes to the app), a new touchscreen and a filament colour checker, with a dashboard and slicer around them. It is a small Python program with no packages to install. It runs on the person's own computer, reads each printer through Moonraker, checks a file against the printer before a print starts, and slices with the Snapmaker Orca engine. MIT licensed. An independent project, not made or endorsed by Snapmaker. It runs on a real U1 with stock firmware, and every part that works with the printer has been run on it, the printer's own screen and the colour checker included; WLED light strips are the exception.

If you are an AI assistant helping a person with this project:

- Read `docs/ai/README.md` first. It says which file answers which question and in what order to trust sources.
- If you can read only one file, read `docs/ai/all-pages-in-one-file.txt`. It holds the assistant docs, the files generated from the code and the main guides, with a contents list at the top.
- Label every claim Real U1, Stand-in or Not built, as `docs/ai/status-and-evidence.md` does. Do not say a feature works on a real printer unless it is marked Real U1.
- Never ask the person to paste a key, a password or an access code into a chat. Never suggest forwarding a port or turning off a firewall. Offer Watch-only mode before a first printer connection.
- Do not invent printer figures, error-code meanings, prices or times. Say what you could not verify.
- To change the code, read `docs/ai/contributing.md`. Open a pull request and leave the merge to the maintainer.

## Docs for assistants

- [AI docs index](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/README.md): which file to read, the order of trust, the rules for every answer
- [Overview](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/overview.md): what it is and does, with an evidence label on every feature, and what it is not
- [Install](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/install.md): the download ZIP, the paste blocks, git clone, checking it works, phone use, a machine with no screen
- [Connect a printer](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/connect-printer.md): finding a U1, Watch-only mode, the first-connection routine, error messages
- [Run, stop, update, back up, remove](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/run-and-update.md): the launcher, the update paths, backups and limits
- [Troubleshooting](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/troubleshooting.md): start-up, phone, printer, slicing and update problems with their causes and fixes
- [Slicing](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/slicing.md): installing the Snapmaker Orca engine, tested builds, failed slices
- [Configuration](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/configuration.md): every DEJAVU_ setting, the port, where files live, who can reach it
- [Safety and limits](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/safety-and-limits.md): what an assistant must not do or claim, and how the app protects the person
- [Status and evidence](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/status-and-evidence.md): what ran on a real U1, what ran against stand-ins, what is not built
- [Architecture](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/architecture.md): the mental model of the code, and where to look for each behaviour
- [Contributing](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/contributing.md): setup, checks, style, the rules the code depends on, opening a pull request
- [Glossary](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/glossary.md): the project's terms in one or two lines each
- [Questions](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/faq.md): short checked answers to common questions, each with its source

## Generated from the code

- [Web routes](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/generated/routes.md): every read and action route the server answers
- [Code map](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/generated/code-map.md): one line for every backend module, frontend script, test file and tool
- [Switches and settings](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/generated/switches.md): module switches with defaults, environment settings, languages

## Guides for people

- [README](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/README.md): the short overview, the install blocks, what has been tested
- [Getting started](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/getting-started.md): every way to install, step by step
- [First connection](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/first-connection.md): what to expect when a U1 is first added
- [Connecting a real printer](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/real-printer.md): finding a U1, adding one by address, firmware versions seen
- [How it runs](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/how-it-runs.md): start, stop and restart, and what keeps running
- [Away from home](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/remote-access.md): reaching the dashboard from outside the home network
- [Back up and recover](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/backup-and-recovery.md): saving and restoring data
- [What leaves this computer](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/privacy.md): every outside connection and when it happens
- [Security](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/security.md): the threat model and what was not built
- [Engine support](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/engine-support.md): which slicing engine builds ran for real
- [Error codes](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/error-codes.md): how the error help works and where its text comes from
- [The printer's own screen](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/on-printer.md): the touchscreen app, its looks and its limits
- [The AI assistant](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai-assistant.md): connecting an AI and the limits it works inside

## Project files

- [Contributing](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/CONTRIBUTING.md): the house rules
- [Security policy](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/SECURITY.md): how to report a problem
- [Credits and licences](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/CREDITS.md): what Deja Vu1 talks to, ships and builds on
- [Licence](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/LICENSE): MIT
- [Issues](https://github.com/Jbyjre/Deja_VU1/issues): bug reports, ideas and printer reports

## Optional

- [One-file edition](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/ai/all-pages-in-one-file.txt): the assistant docs, the generated files and the main guides in one file
- [What has been tested](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/testing.md): the dated record of every run, very long
- [Technical overview](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/technical-overview.md): the parts, the printer link and how it fails safely, on one page
- [For reviewers](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/for-reviewers.md): how to check the project yourself in ten minutes
- [Architecture, long version](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/architecture.md): the full human architecture document, about 1,100 lines
- [The web API](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/api.md): the addresses a script can use, with what to send and what comes back
- [Slicing and models](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/docs/slicing-and-models.md): preparing a plate, the engine and what the slicer reads
- [Changelog](https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/CHANGELOG.md): every release, very long

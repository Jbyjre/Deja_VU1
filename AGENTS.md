# Notes for coding agents

Deja Vu1 is a dashboard and slicer workspace for the Snapmaker U1. It is Python's standard library plus plain HTML, CSS and JavaScript: no packages, no framework, no build step. It talks to printers through Moonraker. MIT licensed.

This file is the short version. The full set for assistants is in [`docs/ai/`](docs/ai/README.md), and `llms-full.txt` holds it in one file.

## If a person asked you to help them use it

Read `docs/ai/README.md`, then the file it points to for their question (`install.md`, `connect-printer.md`, `troubleshooting.md`, `slicing.md`). Rules for every answer:

- Mark what you say as Real U1, Stand-in or Not built, as `docs/ai/status-and-evidence.md` does. Do not say a feature works on a real printer unless that file marks it Real U1.
- Do not invent printer figures, error-code meanings, times or prices.
- Offer Watch-only mode before a first connection to a real printer.
- Never ask the person to paste a key, a password or an access code into a chat. Never suggest forwarding a port or turning off a firewall: the dashboard has no login.
- Do not say or imply that Snapmaker made or approves it.

## If a person asked you to change the code

Read `docs/ai/contributing.md` and `docs/ai/architecture.md`. Short version:

```bash
python3 backend/app.py                  # the server alone, http://localhost:8000
python3 tools/preflight.py              # before every push, under a minute
python3 -m unittest tests.test_api      # one test module; name the one nearest your change
python3 -m unittest discover tests      # the whole suite, once, before you push (it is long)
ruff check --select E701,E702 backend tests tools   # must stay clean
python3 tools/build_ai_docs.py          # after a route, module, script, setting or guide changes
```

- Python 3.8 compatible. Standard library only. One statement per line, about 120 columns. Match the file you are in.
- JavaScript in Prettier style: single quotes, two spaces, 120 columns, no trailing commas.
- No inline handler and no inline script in markup. Escape everything that reaches `innerHTML` with `esc()`.
- Read `.claude/rules/<area>.md` before editing that area. `CLAUDE.md` lists them.
- Do not read `CHANGELOG.md`, `docs/architecture.md` or `frontend/index.html` whole. Search first.
- Never copy code from GPL or AGPL projects. Study behaviour, then write your own. Never name a studied project as a feature's source.
- Words in the repository say what a U1 owner can now do. No em dashes, no stock praise, no personal information.
- A test that skips where Node, Playwright or Chromium is missing must skip, not fail.

## Pull requests

Open a pull request from a branch and stop. The maintainer reviews and merges. Do not merge, force-push, rewrite history, edit workflows or turn on auto-merge unless the person who started your session is the repository's owner and told you to. Fill in the pull request template. The title becomes the release note, so write what a U1 owner can now do. Say what ran and what did not.

## Where things are

| | |
|---|---|
| Server and routes | `backend/app.py`, `app_get.py`, `app_post.py`, `app_part1.py` (list: `docs/ai/generated/routes.md`) |
| Printer link | `backend/moonraker_client.py`, `backend/mock_moonraker.py` |
| Confirm Print | `backend/print_gate.py` |
| Pages | `frontend/index.html`, `frontend/app.js` and one script per feature |
| Tests | `tests/` (`tests/fake_moonraker.py` is a Moonraker stand-in) |
| Tools | `tools/` (list: `docs/ai/generated/code-map.md`) |
| Printer's screen app | `onprinter/` |

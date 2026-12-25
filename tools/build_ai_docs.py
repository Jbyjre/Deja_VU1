#!/usr/bin/env python3
"""Builds the generated half of the AI docs and checks that both halves still
agree with the code.

    python3 tools/build_ai_docs.py            write the generated files
    python3 tools/build_ai_docs.py --check    change nothing; exit 1 and say why when a file is out of date or a rule fails

docs/ai/*.md are written by hand. Generated from the code:

- docs/ai/generated/routes.md: every web route, from the route tables in
  backend/app*.py
- docs/ai/generated/code-map.md: one line per module, script, tool and test
  folder, from its first comment
- docs/ai/generated/switches.md: the module switches, the DEJAVU_* settings and
  the languages
- docs/ai/all-pages-in-one-file.txt: the AI docs and the guides an assistant
  needs, in one file
- frontend/llms.txt: a copy of docs/ai/page-list.md, under the name assistants
  look for

No generated file has the version number or a date, because the release commit
changes VERSION on every merge. --check also fails on a link in page-list.md to
a missing file, a DEJAVU_* setting that docs/ai/configuration.md doesn't
describe, and an advertising word, an email address or a dead link in a
hand-written page.

Run it after changing a route, a module, a script, a setting or a guide in the
one-file edition. If that file conflicts in a merge, take either side and run
this again. Works on Python 3.8.
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "Jbyjre/Deja_VU1"
BLOB = "https://github.com/" + REPO + "/blob/main/"
RAW = "https://raw.githubusercontent.com/" + REPO + "/main/"

# The hand-written AI docs, in reading order. Each starts with a line that says
# when to read it.
AI_DOCS = [
    "README", "overview", "install", "connect-printer", "run-and-update", "troubleshooting",
    "slicing", "configuration", "safety-and-limits", "status-and-evidence", "architecture",
    "contributing", "glossary", "faq"
]
GENERATED = ["routes", "code-map", "switches"]
PAGE_LIST = "docs/ai/page-list.md"
ONE_FILE = "docs/ai/all-pages-in-one-file.txt"
# The guides the one-file edition holds after the AI docs: what an assistant
# needs to install, run, explain and judge the app.
GUIDES = [
    "README.md", "docs/getting-started.md", "docs/first-connection.md", "docs/real-printer.md",
    "docs/how-it-runs.md", "docs/remote-access.md", "docs/backup-and-recovery.md",
    "docs/privacy.md", "docs/engine-support.md", "docs/error-codes.md", "docs/layer-check.md",
    "docs/check-gcode.md", "docs/when-a-print-stops.md", "docs/terminal.md", "docs/ai-apps.md",
    "docs/sounds-and-radio.md", "docs/technical-overview.md", "docs/for-reviewers.md",
    "docs/security.md", "SECURITY.md", "CREDITS.md", "CONTRIBUTING.md"
]
# The language files in frontend/strings that are not a language.
NOT_LANGUAGES = {"meta", "languages"}
STOCK = ("seamless", "robust", "powerful", "leverage", "game-changer", "cutting-edge",
         "state-of-the-art", "revolutionary", "supercharge", "unlock the", "dive into", "elevate",
         "streamline", "effortless")
EM_DASH = "\u2014"
INSTALL_SITE = "https://deja-vu1.pages.dev/install."


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def clean(text):
    """One line of plain text for a table cell: no em dash, no pipe, no line breaks."""
    text = text.replace(EM_DASH, " - ").replace("\u2013", "-").replace("|", "/").replace("`", "'")
    return re.sub(r"\s+", " ", text).strip()


def sentence(text, limit=170):
    """The first full sentence of a paragraph, cut at a word boundary when it is
    long. A short opening such as "The web server." runs on into the next
    words."""
    text = clean(text)
    for match in re.finditer(r"(?<=[a-z0-9\)])\. (?=[A-Z])", text):
        if match.start() >= 40:
            text = text[:match.start() + 1]
            break
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:.") + "..."
    return text


def first_paragraph(raw, name):
    """The first block of real words in a doc or comment: skips rules, the file's
    own name and a bare title."""
    stem = re.escape(pathlib.PurePosixPath(name).stem)
    lines = []
    for line in raw.splitlines():
        stripped = line.strip().lstrip("*#/ ").strip()
        if re.fullmatch(r"[=\-~_*# ]*", stripped):
            if lines:
                break
            continue
        stripped = re.sub(
            r"^" + stem + r"(\.\w+)?\s*[:\-\u2013\u2014]\s*", "", stripped, flags=re.I
        )
        if (not lines and
            (re.fullmatch(stem + r"(\.\w+)?", stripped, flags=re.I) or len(stripped.split()) < 3)):
            continue
        lines.append(stripped)
    return " ".join(lines)


def python_doc(path):
    try:
        tree = ast.parse(read(path), filename=path)
    except SyntaxError:
        return ""
    return sentence(first_paragraph(ast.get_docstring(tree) or "", path))


def script_doc(path):
    text = read(path)
    block = re.match(r"\s*(?:#!.*\n)?\s*(?:'use strict';\s*)?/\*+(.*?)\*/", text, flags=re.S)
    if block:
        return sentence(first_paragraph(block.group(1), path))
    lines = []
    for line in text.splitlines():
        if line.startswith("#!") or not line.strip():
            if lines:
                break
            continue
        if line.lstrip().startswith("//"):
            lines.append(line.strip()[2:])
        else:
            break
    return sentence(first_paragraph("\n".join(lines), path))


# Better words than these files' own first lines.
DESCRIPTIONS = {
    "backend/app.py": "The web server: route tables, security checks and the request handler "
    "(DejaVuHandler). Its GET and POST answers are in app_get.py and app_post.py, "
    "shared helpers in app_shared.py.",
    "backend/mock_moonraker.py": "One interface for simulated and real printers: the simulation, "
    "and the calls that reach the real client.",
    "backend/live_feed.py": "The 250 ms tick that pushes live state to every open page.",
    "backend/fleet.py": "The printer registry: up to 12 printers, each with its own link, queue and "
                        "records.",
    "tools/browser-walk.js": "Opens every place and the main workflows in Chromium at 1366 and 390 "
    "px, light and dark, with and without demo data, and plants script "
    "text in names to check it shows as text.",
}


def described(path):
    if path in DESCRIPTIONS:
        return DESCRIPTIONS[path]
    return python_doc(path) if path.endswith(".py") else script_doc(path)


def api_strings(node):
    out = []
    for child in ast.walk(node):
        if (isinstance(child, ast.Constant) and isinstance(child.value, str)
                and child.value.startswith("/api/")):
            out.append(child.value)
    return out


def table_routes(tree):
    """{table name: [(route, module switch or '')]} for the module-level dicts and
    sets of routes in app_shared.py."""
    tables = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)):
            continue
        name = node.targets[0].id
        value = node.value
        rows = []
        if isinstance(value, ast.Dict):
            for key, val in zip(value.keys, value.values):
                if (isinstance(key, ast.Constant) and isinstance(key.value, str)
                        and key.value.startswith("/api/")):
                    gate = ""
                    if (isinstance(val, ast.Tuple) and val.elts
                            and isinstance(val.elts[0], ast.Constant)):
                        gate = val.elts[0].value or ""
                    rows.append((key.value, gate))
        elif isinstance(value, (ast.Set, ast.Tuple, ast.List)):
            rows = [(item.value, "") for item in value.elts if isinstance(item, ast.Constant)
                    and isinstance(item.value, str) and item.value.startswith("/api/")]
        if rows:
            tables[name] = rows
    return tables


def compared_routes(path):
    """Routes a handler compares the request path with, and the prefixes it tests
    with startswith."""
    tree = ast.parse(read(path), filename=path)
    exact = []
    prefixes = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for part in [node.left] + list(node.comparators):
                exact.extend(api_strings(part))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr == "startswith"):
            for arg in node.args:
                for value in api_strings(arg):
                    prefixes.append(value)
    return exact, prefixes


def nested_routes(path):
    """Routes a handler finds in two steps: a prefix with startswith, then the
    rest of the path (`verb`) or its ending. An id in the path reads `<id>`."""
    tree = ast.parse(read(path), filename=path)
    found = []

    def calls(test, name, on):
        """The strings `on.name("...")` is asked about in an if's condition."""
        out = []
        for node in ast.walk(test):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == name and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == on):
                out += [c.value for c in ast.walk(ast.Module(node.args, []))
                        if isinstance(c, ast.Constant) and isinstance(c.value, str)]
        return out

    # the two ways the handlers name the rest of a path
    rest = {ast.dump(ast.parse(code, mode="eval").body) for code in ("verb", "parts[4]")}

    def inside(branch, prefix):
        for node in ast.walk(branch):
            if isinstance(node, ast.Compare) and ast.dump(node.left) in rest:
                found.extend(prefix + c.value for c in node.comparators
                             if isinstance(c, ast.Constant) and isinstance(c.value, str))
            elif isinstance(node, ast.If):
                for start in calls(node.test, "startswith", "verb"):
                    ends = calls(node.test, "endswith", "verb")
                    found.extend(prefix + start + "<id>" + end for end in ends)
                    if not ends:
                        found.append(prefix + start + "*")
            elif (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                  and getattr(node.targets[0], "id", "") == "actions"):
                found.extend(prefix + key.value for key in node.value.keys)
            elif (isinstance(node, ast.Attribute) and node.attr == "POSTS"
                  and isinstance(node.value, ast.Name)):
                found.extend(prefix + key for key in dict_keys(node.value.id, "POSTS"))

    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            prefixes = [p for p in calls(node.test, "startswith", "route") if p != "/api/"]
            ends = calls(node.test, "endswith", "route")
            for prefix in prefixes:
                if ends:
                    found.extend(prefix + "<id>" + end for end in ends)
                    continue
                branch = ast.Module(node.body, [])
                own_id = any(isinstance(n, ast.Name) and n.id == "parts" for n in ast.walk(branch))
                inside(branch, prefix.rstrip("/") + ("/<id>/" if own_id else "/"))
        elif isinstance(node, ast.SetComp) and isinstance(node.elt, ast.JoinedStr):
            prefix = node.elt.values[0].value
            found.extend(prefix + item.value for item in node.generators[0].iter.elts)
    return found


def dict_keys(module, name):
    """The keys of a module-level dict in the backend."""
    for node in ast.parse(read(f"backend/{module}.py")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name:
            return [key.value for key in node.value.keys]
    return []


def unique(items):
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def routes_md():
    tables = table_routes(ast.parse(read("backend/app_shared.py")))
    get_exact, get_prefix = compared_routes("backend/app_get.py")
    app_exact, app_prefix = compared_routes("backend/app.py")
    post_exact, post_prefix = compared_routes("backend/app_post.py")

    def rows(names):
        out = []
        for name in names:
            out.extend(tables.get(name, []))
        return out

    reads = rows(["_FARM_ROUTES", "_DATA_ROUTES", "_APP_ROUTES"])
    seen = {route for route, _ in reads}
    reads += [(route, "") for route in unique(get_exact + app_exact) if route not in seen]
    writes = rows(["_CONTROL_ACTIONS", "_QUEUE_ACTIONS"])
    seen = {route for route, _ in writes}
    writes += [(route, "") for route in unique(post_exact + nested_routes("backend/app_post.py"))
               if route not in seen]
    out = [
        "# Web routes (generated)", "",
        "Generated by `tools/build_ai_docs.py` from the route tables in `backend/app_shared.py` and "
        "the comparisons in `backend/app_get.py`, `backend/app_post.py` and `backend/app.py`. Do "
        "not edit by hand.", "",
        "How to read it: a route under Reads answers GET (the server only reads). A route under "
        "Actions answers POST (it changes something). Every POST must come from a page of this "
        "server (an Origin check, answer 403 otherwise) and a device that is allowed in (Settings, "
        "Security). The `Module switch` column names the module whose switch must be on; with the "
        "switch off the route answers 403. A blank cell means the table names no switch for it; the "
        "handler may still check one. Parameters and answers are in the handler: "
        "`backend/app_get.py` for GET, `backend/app_post.py` for POST, `backend/app_shared.py` for "
        "the tables. `<id>` stands for the id of a printer, spool or rule. A path with a trailing "
        "`*` is a prefix the server tests with `startswith`.",
        "",
        "With no printer connected and demo data off, a data route answers exactly `{\"connected\": "
        "false, \"demo\": false}`.", "",
        "%d read routes, %d action routes." % (len(reads), len(writes)), "", "## Reads (GET)", "",
        "| Route | Module switch |", "|---|---|"
    ]
    for route, gate in sorted(reads):
        out.append("| `%s` | %s |" % (route, ("`%s`" % gate) if gate else ""))
    prefixes = sorted(set(get_prefix + app_prefix))
    if prefixes:
        out += [
            "", "Prefixes the GET handlers test: " + ", ".join("`%s*`" % p for p in prefixes) + "."
        ]
    out += ["", "## Actions (POST)", "", "| Route | Module switch |", "|---|---|"]
    for route, gate in sorted(writes):
        out.append("| `%s` | %s |" % (route, ("`%s`" % gate) if gate else ""))
    prefixes = sorted(set(post_prefix))
    if prefixes:
        out += [
            "", "Prefixes the POST handlers test: " + ", ".join("`%s*`" % p for p in prefixes) + "."
        ]
    return "\n".join(out) + "\n"


def files(folder, suffix):
    return sorted(
        p.relative_to(ROOT).as_posix() for p in (ROOT / folder).glob("*" + suffix) if p.is_file())


def table(heading, paths, note):
    out = ["## " + heading, "", note, "", "| File | What it is |", "|---|---|"]
    for path in paths:
        if pathlib.PurePosixPath(path).name in ("__init__.py",):
            continue
        out.append("| `%s` | %s |" % (path, described(path) or "(no description in the file)"))
    return out + [""]


def code_map_md():
    backend = files("backend", ".py")
    scripts = files("frontend", ".js")
    tools = files("tools", ".py") + files("tools", ".js")
    tests = files("tests", ".py")
    out = [
        "# Code map (generated)",
        "",
        "Generated by `tools/build_ai_docs.py`. Each description is the first sentence of the "
        "file's own opening comment, so a file without one says so. Do not edit by hand. "
        "`docs/architecture.md` is the long hand-written map; `docs/ai/architecture.md` is the "
        "short one.",
        "",
        "%d backend modules, %d front-end scripts, %d tools, %d test files."
        % (len(backend), len(scripts), len(tools), len(tests)),
        "",
    ]
    out += table(
        "Backend modules (backend/*.py)", backend,
        "The server is plain Python with no packages. `app.py` is the web server; its answers are "
        "in `app_get.py` and `app_post.py`.")
    out += table(
        "Front-end scripts (frontend/*.js)", scripts,
        "Plain JavaScript with no build step, loaded by `frontend/index.html` in a fixed order. "
        "Each page script adds to shared globals; `rail.js` (the sidebar) loads last.")
    out += table(
        "Tools (tools/*.py and tools/*.js)", tools,
        "Release, check and picture tools. The `*-check.js` files drive Chromium through a feature; "
        "they skip where Node, Playwright or Chromium are missing.")
    out += ["## Folders", "", "| Folder | What it holds |", "|---|---|"]
    for folder, words in (
        ("backend/", "The server and its modules."),
        ("backend/plugins_builtin/", "Features that run as built-in plugins."),
        (
            "frontend/",
            "The pages, styles, fonts and pictures the browser loads; also published as the product "
            "page and the online demo.",
        ),
        (
            "frontend/strings/",
            "One JSON file of words per language, written by `tools/i18n.py`; never edit by hand.",
        ),
        (
            "frontend/demo/",
            "The recording the online demo plays (`tools/online-demo/record.py` writes it).",
        ),
        ("tests/", "The unittest suite and the Moonraker stand-in `fake_moonraker.py`."),
        ("tools/", "Release tools, checks, picture and recording tools."),
        ("docs/", "Guides and the evidence; `docs/ai/` holds the AI docs."),
        ("onprinter/", "The optional app for the U1's own screen."),
        ("hardware/", "Firmware and designs for the colour checker."),
        ("orca-plugin/", "A plugin for Snapmaker Orca that hands a plate to Deja Vu1."),
        ("slicer-handoff/", "A script that hands a file from another slicer to Deja Vu1."),
        ("reference/", "Snapmaker's published tables the app reads (error codes)."),
    ):
        if (ROOT / folder).is_dir():
            out.append("| `%s` | %s |" % (folder, words))
    return "\n".join(out) + "\n"


def literal(node, names):
    """ast.literal_eval that also reads a name set earlier in the file to a plain
    value (TESTER_ALWAYS_ON = False)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names.get(node.id)
    if isinstance(node, ast.List):
        return [literal(item, names) for item in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(literal(item, names) for item in node.elts)
    if isinstance(node, ast.Dict):
        return {literal(k, names): literal(v, names) for k, v in zip(node.keys, node.values)}
    return None


def registry():
    tree = ast.parse(read("backend/modules.py"))
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == "REGISTRY":
                return literal(node.value, names)
            if isinstance(node.value, ast.Constant):
                names[node.targets[0].id] = node.value.value
    return []


def module_kinds():
    """(extras, settings): the ids with a switch in Settings, Advanced, Optional
    extras, and the ids with a switch in their own card."""
    found = {}
    for node in ast.parse(read("backend/modules.py")).body:
        if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in ("EXTRAS", "SETTINGS")):
            found[node.targets[0].id] = literal(node.value, {}) or ()
    return set(found.get("EXTRAS", ())), set(found.get("SETTINGS", ()))


def env_settings():
    """{name: sorted files} for every DEJAVU_* name the launcher and the backend read."""
    found = {}
    paths = ["start.py"] + files("backend", ".py")
    for path in paths:
        for name in set(re.findall(r"DEJAVU_[A-Z0-9_]+", read(path))):
            found.setdefault(name, []).append(path)
    return {name: sorted(places) for name, places in found.items()}


def languages():
    names = {}
    meta = ROOT / "frontend" / "strings" / "languages.json"
    if meta.is_file():
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                names = {
                    k: (v if isinstance(v, str) else (v.get("name") if isinstance(v, dict) else ""))
                    for k, v in data.items()
                }
            elif isinstance(data, list):
                names = {d.get("code"): d.get("name", "") for d in data if isinstance(d, dict)}
        except ValueError:
            names = {}
    codes = sorted(p.stem
                   for p in (ROOT / "frontend" / "strings").glob("*.json")
                   if p.stem not in NOT_LANGUAGES)
    return codes, names


def switches_md():
    out = [
        "# Module switches, settings and languages (generated)", "",
        "Generated by `tools/build_ai_docs.py` from `backend/modules.py`, the launcher and backend "
        "source, and `frontend/strings/`. Do not edit by hand. What each setting means is in "
        "`docs/ai/configuration.md`.", "",
        "## Module switches", "",
        "The server enforces every switch: with a module off, its routes answer 403 and its "
        "background work (automation, queue advancement, camera capture, time-lapse, filament "
        "deduction) stops. `status` says whether the feature is built (`ready`), needs hardware "
        "that is still in progress (`hardware_pending`) or needs a program or service the person "
        "installs (`optional`). A new copy starts with the module on or off as `default` says. "
        "`switch` says where the person flips it: Settings, Advanced, Optional extras for add-ons "
        "that need something outside Deja Vu1; its own card in Settings for a few ordinary "
        "settings; none for the parts of Deja Vu1 itself, which have no switch on screen.",
        "", "| Module id | Name | Status | Default | Switch | What it does |",
        "|---|---|---|---|---|---|"
    ]
    extras, settings = module_kinds()
    for item in registry():
        where = ("Settings, Advanced, Optional extras" if item.get("id") in extras
                 else "its own card in Settings" if item.get("id") in settings else "none")
        out.append("| `%s` | %s | `%s` | %s | %s | %s |" %
                   (item.get("id"), clean(item.get("name", "")), item.get("status", ""),
                    "on" if item.get("default_enabled") else "off", where,
                    sentence(item.get("description", ""), 150)))
    out += [
        "", "## Settings the code reads from the environment", "",
        "Set one before the program starts. Names starting `DEJAVU_` plus `PORT`. A name in the "
        "Files column is where the code reads it.", "", "| Setting | Read in |", "|---|---|",
        "| `PORT` | `backend/app_shared.py`, `start.py` |"
    ]
    for name, places in sorted(env_settings().items()):
        out.append("| `%s` | %s |" % (name, ", ".join("`%s`" % p for p in places)))
    codes, names = languages()
    out += [
        "", "## Languages", "", "Files in `frontend/strings/`: "
        + ", ".join("`%s`" % c for c in codes) + ". English is the source; the others are "
        "machine translated and not yet read by a native speaker (`docs/translating.md`).", ""
    ]
    if names:
        out += (["| Code | Name |", "|---|---|"] +
                ["| `%s` | %s |" % (c, clean(str(names.get(c, "")))) for c in codes])
    return "\n".join(out) + "\n"


RULE = "=" * 78


def llms_full(overrides=None):
    """The one-file edition. `overrides` is {path: text} for files about to be
    written, so --check can compare without touching the disk."""
    parts = []
    index = []
    sources = (["docs/ai/%s.md" % n for n in AI_DOCS] +
               ["docs/ai/generated/%s.md" % n for n in GENERATED] + GUIDES)
    for path in sources:
        body = (overrides[path] if overrides and path in overrides else read(path)).rstrip("\n")
        index.append((path, len(body.encode("utf-8"))))
        parts.append("%s\nFILE: %s\nURL: %s\n%s\n\n%s\n" % (RULE, path, BLOB + path, RULE, body))
    head = [
        "# Deja Vu1: the AI docs and the guides in one file", "",
        "> Deja Vu1 is a dashboard and preparation workspace for Snapmaker U1 printers. It runs on "
        "the person's own Windows, Mac or Linux computer, talks to the printer's Moonraker, and "
        "slices with Snapmaker Orca. MIT licensed. An independent project, not made or endorsed by "
        "Snapmaker.", "",
        "This file is generated by `tools/build_ai_docs.py` from the files listed below; do not "
        "edit it. Each section starts with a line of `=` signs, then `FILE:` and `URL:`. Links "
        "inside a section are relative to that file's folder in the repository (%s). A shorter "
        "index is `docs/ai/page-list.md`; the first file below says which section to read for which "
        "task." % BLOB, "", "## Contents", ""
    ]
    for path, size in index:
        head.append("- %s (%d KB)" % (path, max(1, round(size / 1024.0))))
    return "\n".join(head) + "\n\n" + "\n".join(parts)


def outputs():
    """Paths this script writes. A link to one is fine before the first run: the run creates it."""
    return {"docs/ai/generated/%s.md" % name
            for name in GENERATED} | {"frontend/llms.txt", ONE_FILE}


def link_problems(text, label):
    """Absolute links to this repository's files that point at nothing."""
    bad = []
    for url in re.findall(
        r"\((https://(?:github\.com/%s/blob/main|raw\.githubusercontent\.com/%s/main)/([^)#\s]+))"
        % (re.escape(REPO), re.escape(REPO)),
        text,
    ):
        if url[1] not in outputs() and not (ROOT / url[1]).exists():
            bad.append("%s: %s does not exist" % (label, url[1]))
    return bad


def relative_link_problems(path):
    bad = []
    base = (ROOT / path).parent
    for target in re.findall(r"\]\(([^)\s]+)\)", read(path)):
        if re.match(r"[a-z]+:|#|mailto:", target):
            continue
        local = target.split("#")[0]
        if not local:
            continue
        resolved = (base / local).resolve()
        try:
            known = resolved.relative_to(ROOT.resolve()).as_posix() in outputs()
        except ValueError:
            known = False
        if not known and not resolved.exists():
            bad.append("%s: link to %s goes nowhere" % (path, local))
    return bad


def prose_problems(path):
    text = read(path)
    bad = []
    if EM_DASH in text:
        bad.append("%s: has an em dash (use a colon, a comma or a full stop)" % path)
    lowered = text.lower()
    for word in STOCK:
        if word in lowered:
            bad.append("%s: uses the advertising word '%s'" % (path, word))
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        bad.append("%s: holds something that looks like an email address" % path)
    # the install line's own address is the exception
    if "workers.dev" in text or "pages.dev" in text.replace(INSTALL_SITE, ""):
        bad.append("%s: names the demo address; link to the README's Try it first instead" % path)
    return bad


def install_lines(path):
    """The install lines in a markdown file, by language."""
    found = {}
    for lang, body in re.findall(r"```(powershell|bash)\n(.*?)```", read(path), re.S):
        if INSTALL_SITE in body:
            found.setdefault(lang, set()).add(body.strip())
    return found


def block_problems():
    """The install lines in the AI docs must be the ones in
    docs/getting-started.md, character for character."""
    bad = []
    guide = install_lines("docs/getting-started.md")
    for path in ("docs/ai/install.md", "docs/ai/run-and-update.md"):
        have = install_lines(path)
        for lang in ("powershell", "bash"):
            if have.get(lang) != guide.get(lang):
                bad.append("%s: the install line for %s differs from docs/getting-started.md" %
                           (path, lang))
    return bad


def problems():
    bad = []
    hand = ["docs/ai/%s.md" % n for n in AI_DOCS] + [PAGE_LIST]
    for path in hand:
        if not (ROOT / path).is_file():
            bad.append("%s is missing" % path)
    if bad:
        return bad
    for path in hand:
        bad += prose_problems(path)
        if path.endswith(".md"):
            bad += relative_link_problems(path)
    bad += link_problems(read(PAGE_LIST), PAGE_LIST)
    bad += block_problems()
    configuration = read("docs/ai/configuration.md")
    for name in sorted(env_settings()):
        if name not in configuration:
            bad.append("%s is read by the code but not described in docs/ai/configuration.md"
                       % name)
    for path in GUIDES:
        if not (ROOT / path).is_file():
            bad.append("%s is listed in GUIDES but does not exist" % path)
    return bad


def wanted():
    """{relative path: text} of every generated file."""
    return {
        "docs/ai/generated/routes.md": routes_md(),
        "docs/ai/generated/code-map.md": code_map_md(),
        "docs/ai/generated/switches.md": switches_md(),
        "frontend/llms.txt": read(PAGE_LIST),
    }


def main(argv):
    check = "--check" in argv
    bad = problems()
    if bad:
        print("AI docs: %d problem(s)" % len(bad))
        for line in bad[:40]:
            print("  " + line)
        return 1
    generated = wanted()
    if check:
        stale = []
        for path, text in generated.items():
            target = ROOT / path
            if not target.is_file() or target.read_text(encoding="utf-8") != text:
                stale.append(path)
        target = ROOT / ONE_FILE
        if not target.is_file() or target.read_text(encoding="utf-8") != llms_full(generated):
            stale.append(ONE_FILE)
        if stale:
            print("AI docs out of date: " + ", ".join(stale))
            print("Run: python3 tools/build_ai_docs.py")
            return 1
        print("AI docs are current.")
        return 0
    for path, text in generated.items():
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    (ROOT / ONE_FILE).write_text(llms_full(), encoding="utf-8", newline="\n")
    print("Wrote " + ", ".join(list(generated) + [ONE_FILE]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

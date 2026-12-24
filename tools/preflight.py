"""Checks to run before every push, so the pull request's checks start green.

    python3 tools/preflight.py              # fast checks, about 15 seconds
    python3 tools/preflight.py --after-push # the pull request's checks for the commit you pushed

The fast checks cover what a pull request's own checks depend on and what is easy to forget:

  * every Python file parses as Python 3.8 (GitHub Actions still runs 3.8; no parenthesised `with`, no `match`, no `X | Y` in
    annotations that run at import),
  * `python -m compileall -q backend tests` (the first step of the Tests workflow),
  * `ruff check --select E701,E702 backend tests tools` when ruff is installed,
  * `wrangler.jsonc` keeps its `previews` block (Cloudflare builds each pull request branch with `wrangler preview`, which
    reads it and fails in zero seconds without it),
  * VERSION and the top of frontend/versions.json agree,
  * the AI docs are current: `tools/build_ai_docs.py --check` finds no stale generated file (docs/ai/generated, docs/ai/all-pages-in-one-file.txt,
    frontend/llms.txt) and no broken rule in the hand-written ones. Fix it with `python3 tools/build_ai_docs.py`.

They do not replace the full suite (`python3 -m unittest discover tests`, run once before the push). `--after-push` reads the check
runs GitHub has for HEAD (needs `gh`), prints each and exits 1 while one has failed, so a red check is seen at once.
Standard library only.
"""
import ast
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAILED = []


def report(ok, text, detail=""):
    print(("ok   " if ok else "FAIL ") + text)
    if not ok:
        FAILED.append(text)
        for line in str(detail).splitlines()[:12]:
            print("     " + line)


def tracked(pattern):
    out = subprocess.run(
        ["git", "ls-files", pattern], cwd=str(ROOT), capture_output=True, text=True
    )
    return [f for f in out.stdout.split("\n") if f]


def python_38_grammar():
    bad = []
    files = tracked("*.py")
    for name in files:
        try:
            ast.parse((ROOT / name).read_text(encoding="utf-8"),
                      filename=name,
                      feature_version=(3, 8))
        except SyntaxError as exc:
            bad.append(f"{name}:{exc.lineno}: {exc.msg}")
    report(not bad, f"{len(files)} Python files parse as Python 3.8", "\n".join(bad))


def compile_step():
    done = subprocess.run([sys.executable, "-m", "compileall", "-q", "backend", "tests"],
                          cwd=str(ROOT),
                          capture_output=True,
                          text=True)
    report(done.returncode == 0,
           "compileall of backend and tests (the Tests workflow's first step)",
           done.stdout + done.stderr)


def ruff_step():
    ruff = shutil.which("ruff")
    if not ruff:
        print(
            "skip ruff is not installed (the Tests workflow does not run it; the notes ask for it "
            "to stay clean)"
        )
        return
    done = subprocess.run([ruff, "check", "--select", "E701,E702", "backend", "tests", "tools"],
                          cwd=str(ROOT),
                          capture_output=True,
                          text=True)
    report(done.returncode == 0, "ruff E701 and E702 stay clean", done.stdout + done.stderr)


def worker_config():
    text = (ROOT / "wrangler.jsonc").read_text(encoding="utf-8")
    try:
        config = json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))
    except ValueError as exc:
        report(False, "wrangler.jsonc is valid JSON with comments", exc)
        return
    report(
        "previews" in config,
        'wrangler.jsonc has a "previews" block (Cloudflare builds pull request branches with it)')
    report(
        config.get("assets", {}).get("directory") == "./tools/old-address",
        "wrangler.jsonc publishes ./tools/old-address (the old address forwards; Cloudflare Pages "
        "publishes frontend/)"
    )


def version_agrees():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    top = json.loads(
        (ROOT / "frontend" / "versions.json").read_text(encoding="utf-8"))["versions"][0]["version"]
    report(version == top, f"VERSION ({version}) matches the top of frontend/versions.json ({top})")


def ai_docs_current():
    done = subprocess.run([sys.executable,
                           str(ROOT / "tools" / "build_ai_docs.py"), "--check"],
                          cwd=str(ROOT),
                          capture_output=True,
                          text=True)
    report(done.returncode == 0,
           "the AI docs are current (python3 tools/build_ai_docs.py rewrites them)",
           done.stdout + done.stderr)


def after_push():
    if not shutil.which("gh"):
        print("gh is not installed: read the pull request's checks on GitHub")
        return 1
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True
    ).stdout.strip()
    remote = subprocess.run(
        ["git", "remote", "get-url", "origin"], cwd=str(ROOT), capture_output=True, text=True
    ).stdout.strip()
    match = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", remote)
    if not match:
        print("origin is not a GitHub address")
        return 1
    done = subprocess.run([
        "gh", "api", f"repos/{match.group(1)}/commits/{sha}/check-runs?per_page=100", "--jq",
        '.check_runs[] | [.name, .status, (.conclusion // "-")] | @tsv'
    ],
                          capture_output=True,
                          text=True)
    if done.returncode:
        print(done.stderr.strip())
        return 1
    rows = [line.split("\t") for line in done.stdout.splitlines() if line]
    for name, status, conclusion in rows:
        print(f"{conclusion if status == 'completed' else status:12} {name}")
    print(f"{len(rows)} checks on {sha[:7]}")
    return (1 if any(c in ("failure", "timed_out", "cancelled", "action_required")
                     for _, _, c in rows) else 0)


def film_agrees():
    sys.path.insert(0, str(ROOT / "tools"))
    import film_check
    problems = film_check.problems()
    report(not problems, "the film is the same cut everywhere", "; ".join(problems))


def main():
    if "--after-push" in sys.argv:
        return after_push()
    python_38_grammar()
    compile_step()
    ruff_step()
    worker_config()
    version_agrees()
    ai_docs_current()
    film_agrees()
    if FAILED:
        print(f"\n{len(FAILED)} check(s) failed: fix them before pushing")
        return 1
    print(
        "\nFast checks passed. Run the full suite once before pushing, then `python3 "
        "tools/preflight.py --after-push`."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

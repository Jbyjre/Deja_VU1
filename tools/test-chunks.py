"""Run the whole test suite in three chunks at once, so a 50 minute serial run takes about a third of that.

    python3 tools/test-chunks.py [--commit REV] [--out DIR]

Each chunk runs in its own checkout of one commit (a git worktree under DIR, default a folder in the system's
temporary files), because some tests write into the checkout they run from. The browser tests, the slow ones, are
dealt out first so every chunk gets about the same share. Each chunk's output goes to DIR/chunk-a.txt, -b and -c,
and ends with an `exit=` line; read that line, not the end of the output. The command exits 1 when a chunk failed.
It needs git and the same things the suite needs (Node, Playwright and Chromium are optional: the browser tests skip
without them). Standard library only, Python 3.8.
"""
import argparse
import glob
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOW = ("browser", "walk", "colour_checker_files", "part_check", "sanity_check")


def modules():
    names = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "tests", "test_*.py")))
    return [n for n in names if any(k in n for k in SLOW)], [n for n in names if not any(k in n for k in SLOW)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--commit", default="HEAD", help="the commit to test (default HEAD; uncommitted changes are not included)")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "dejavu1-test-chunks"))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    sha = subprocess.run(["git", "-C", ROOT, "rev-parse", args.commit], check=True, capture_output=True, text=True).stdout.strip()
    slow, fast = modules()
    chunks = {"a": [], "b": [], "c": []}
    keys = list(chunks)
    for i, name in enumerate(slow + fast):
        chunks[keys[i % 3]].append(name)
    running = []
    for key, names in chunks.items():
        tree = os.path.join(out, "tree-" + key)
        if os.path.isdir(tree):
            subprocess.run(["git", "-C", tree, "checkout", "--detach", "-f", sha], check=True, capture_output=True)
        else:
            subprocess.run(["git", "-C", ROOT, "worktree", "add", "--detach", tree, sha], check=True, capture_output=True)
        log = open(os.path.join(out, "chunk-%s.txt" % key), "w")
        cmd = "python3 -m unittest %s; echo exit=$?" % " ".join("tests." + n for n in names)
        running.append((key, log, subprocess.Popen(["bash", "-c", cmd], cwd=tree, stdout=log, stderr=subprocess.STDOUT)))
        print("chunk %s: %d test files, output in %s" % (key, len(names), log.name))
    failed = False
    for key, log, proc in running:
        proc.wait()
        log.close()
        with open(log.name, encoding="utf-8", errors="replace") as fh:
            tail = fh.read()[-400:].strip().splitlines()
        code = tail[-1] if tail else "no output"
        print("chunk %s finished: %s" % (key, code))
        failed = failed or code != "exit=0"
    print("The trees are left in %s; remove one with `git worktree remove --force <tree>`." % out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

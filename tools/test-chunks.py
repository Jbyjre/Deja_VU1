"""Run the whole test suite in three chunks at once, so a 50 minute serial run takes about a third of that.

    python3 tools/test-chunks.py [--commit REV] [--out DIR] [--part 1/4]

Each chunk runs in its own checkout of one commit (a git worktree under DIR, default a folder in the system's
temporary files), because some tests write into the checkout they run from. The chunks take test files from one shared
list, the slow browser tests first, so none sits idle while another still has a queue. A failing file is printed as soon
as it ends. Each chunk's output goes to DIR/chunk-a.txt, -b and -c, and ends with an `exit=` line; DIR/times.txt holds
how long each file took and how many tests it ran, longest first. The command exits 1 when a file failed.
--part 1/4 runs only the first of four shares of the files, so several computers can split the suite: every file is in
exactly one share (GitHub's runs use this).
It needs git and the same things the suite needs (Node, Playwright and Chromium are optional: the browser tests skip
without them). Standard library only, Python 3.8.
"""
import argparse
import glob
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOW = ("browser", "walk", "colour_checker_files", "part_check", "sanity_check")


def modules():
    names = sorted(
        os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "tests", "test_*.py")))
    return [n for n in names if any(k in n for k in SLOW)], [
        n for n in names if not any(k in n for k in SLOW)
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--commit",
                    default="HEAD",
                    help="the commit to test (default HEAD; uncommitted changes are not included)")
    ap.add_argument(
        "--only", nargs="+", metavar="NAME", help="just these test files, such as test_api"
    )
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "dejavu1-test-chunks"))
    ap.add_argument(
        "--part", default="1/1", metavar="N/OF", help="only this share of the files, such as 1/4"
    )
    args = ap.parse_args()
    part, of = (int(n) for n in args.part.split("/"))
    if not 1 <= part <= of:
        ap.error("--part is a share such as 1/4")
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    sha = subprocess.run(
        ["git", "-C", ROOT, "rev-parse", args.commit], check=True, capture_output=True, text=True
    ).stdout.strip()
    slow, fast = (args.only, []) if args.only else modules()
    waiting = queue.Queue()
    for name in (slow + fast)[part - 1::of]:
        waiting.put(name)
    print("%d test files in three chunks, output in %s" % (waiting.qsize(), out), flush=True)
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"],
                           capture_output=True,
                           text=True).stdout.splitlines()
    untested = ""
    if args.commit == "HEAD" and dirty:
        untested = "WARNING: %d files have changes that are not committed. They are NOT tested here; commit first." % len(
            dirty)
        print(untested, flush=True)
    results = []

    def work(key):
        tree = os.path.join(out, "tree-" + key)
        with open(os.path.join(out, "chunk-%s.txt" % key), "w", encoding="utf-8") as log:
            bad = 0
            while True:
                try:
                    name = waiting.get_nowait()
                except queue.Empty:
                    break
                started = time.time()
                done = subprocess.run([sys.executable, "-m", "unittest", "tests." + name],
                                      cwd=tree,
                                      stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT)
                said = done.stdout.decode("utf-8", "replace")
                log.write("== %s\n%s\n" % (name, said))
                log.flush()
                counts = re.findall(r"^Ran (\d+) tests?", said, re.M)
                skipped = re.findall(r"skipped=(\d+)",
                                     said.strip().splitlines()[-1] if said.strip() else "")
                results.append((time.time() - started, name, int(counts[-1]) if counts else 0,
                                int(skipped[-1]) if skipped else 0, done.returncode))
                if done.returncode:
                    bad = 1
                    print("FAILED %s: %s" %
                          (name, ", ".join(re.findall(r"^(?:FAIL|ERROR): (\S+)", said, re.M))
                           or "no test ran"),
                          flush=True)
                    # why, also where nobody keeps the files
                    print("\n".join(said.strip().splitlines()[-80:]), flush=True)
            log.write("exit=%d\n" % bad)

    for key in "abc":
        tree = os.path.join(out, "tree-" + key)
        if os.path.isdir(tree):
            subprocess.run(["git", "-C", tree, "checkout", "--detach", "-f", sha],
                           check=True,
                           capture_output=True)
        else:
            subprocess.run(["git", "-C", ROOT, "worktree", "add", "--detach", tree, sha],
                           check=True,
                           capture_output=True)
    workers = [threading.Thread(target=work, args=(key,)) for key in "abc"]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    results.sort(reverse=True)
    with open(os.path.join(out, "times.txt"), "w", encoding="utf-8") as fh:
        for seconds, name, count, skips, code in results:
            fh.write("%7.1f s  %4d tests  %2d skipped  %s%s\n" %
                     (seconds, count, skips, name, "  FAILED" if code else ""))
    bad = sorted(r[1] for r in results if r[4])
    print("%d tests in %d files, %d skipped, %d files failed%s" %
          (sum(r[2] for r in results), len(results), sum(
              r[3] for r in results), len(bad), ": " + ", ".join(bad) if bad else ""))
    print("The trees are left in %s; remove one with `git worktree remove --force <tree>`." % out)
    if untested:
        print(untested)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Runs the install check on one of GitHub's Macs, in a workflow run of its own,
and waits for the result. Used by .github/workflows/tests.yml.

    python3 tools/ask-for-a-mac.py macos-26

Exit code 0: it passed, or GitHub had no such Mac free (a warning on the run
that asked). Exit code 1: it went wrong on the Mac.
"""
import json
import os
import subprocess
import sys
import time

EVERY = 20  # seconds between two looks
NO_MAC_AFTER = 13 * 60  # GitHub itself gives up at 15 minutes and calls it a failure
TOO_LONG = 50 * 60


def gh(*args):
    done = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if done.returncode:
        raise OSError(done.stderr.strip() or f"gh ended with {done.returncode}")
    return json.loads(done.stdout) if done.stdout.strip() else None


def started(runs, name):
    """The run with that name, or None while GitHub hasn't listed it yet."""
    return next((run for run in runs["workflow_runs"] if run["display_title"] == name), None)


def verdict(jobs, waited):
    """'passed', 'failed', 'no mac' or 'wait' from the jobs of a Mac's run."""
    job = next((j for j in jobs["jobs"] if j["name"].startswith("On ")), None)
    if job is None or job["status"] == "queued":
        return "no mac" if waited >= NO_MAC_AFTER else "wait"
    if job["status"] != "completed":
        return "wait"
    if job["conclusion"] == "success":
        return "passed"
    return "failed" if job["steps"] else "no mac"


def take_away(run):
    """Ends a run that never got its Mac and removes it, so it isn't listed as red."""
    try:
        gh("-X", "POST", f"{run}/cancel")
    except OSError:
        pass  # GitHub had just given up on it
    try:
        for _ in range(10):
            time.sleep(6)
            if gh(run)["status"] == "completed":
                break
        gh("-X", "DELETE", run)
    except OSError as error:
        print(f"The run that found no Mac stays in the list: {error}", flush=True)


def main():
    mac = sys.argv[1]
    here = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions"
    asker = f"{os.environ['GITHUB_RUN_ID']}.{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
    name = f"Install on {mac} (for run {asker})"

    gh("-X", "POST", f"{here}/workflows/tests.yml/dispatches", "-f",
       f"ref={os.environ['GITHUB_REF_NAME']}", "-f", f"inputs[mac]={mac}", "-f",
       f"inputs[commit]={os.environ['GITHUB_SHA']}", "-f", f"inputs[name]={name}")
    begun = time.time()
    run = None

    while time.time() - begun < TOO_LONG:
        time.sleep(EVERY)
        try:
            if run is None:
                listed = gh(f"{here}/workflows/tests.yml/runs?event=workflow_dispatch&per_page=50")
                run = started(listed, name)
                if run:
                    print(run["html_url"], flush=True)
                continue
            result = verdict(gh(f"{here}/runs/{run['id']}/jobs"), time.time() - begun)
        except OSError as error:
            print(f"GitHub didn't answer, asking again: {error}", flush=True)
            continue
        if result == "passed":
            print(f"Everything passed on {mac}.")
            return 0
        if result == "no mac":
            take_away(f"{here}/runs/{run['id']}")
            print(f"::warning::GitHub had no {mac} free, so nothing was checked on one.")
            return 0
        if result == "failed":
            print(f"::error::It went wrong on {mac}: {run['html_url']}")
            return 1

    print(f"::error::No result from {mac} after {TOO_LONG // 60} minutes.")
    return 1


if __name__ == "__main__":
    sys.exit(main())

# How a release is made

This page is for whoever maintains the project. A release is a named version published on GitHub, and the app offers it to people as an update.

The app looks at this project's fixed `/releases/latest` address, which gives the newest stable release and never a draft or prerelease ([GitHub release API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)). The root `VERSION` file says which version is installed. Only `major.minor.patch` releases are offered, and they're compared as numbers, so
`1.10.0` is newer than `1.9.0`.

The launcher is a small Python program that needs Python 3.8 or newer. There's no bundled Python, native installer or signing service.

## Publishing a version

Every merge to `main` publishes a release (`.github/workflows/release.yml`), so updates are small and come often. The one exception is a merge for the marketing video. Put `[marketing video]` in its merge message, and its changes go out with the next release.

- If the merge raised `VERSION` to a stable number that has no release yet, that number is published.
- Otherwise `tools/next-release.py` picks the next patch number (0.9.0 -> 0.9.1). It writes `VERSION`, a new entry at the top of `frontend/versions.json` (the merged pull request titles as its changes, and one tour stop at the version history) and a `CHANGELOG.md` heading. The workflow commits that as `Release <version>` and pushes it to `main`. A push made with the workflow's own token starts no
  other workflow, so it can't loop. If `main` moved in the meantime, it rebases and tries three times.
- If `main` is already tagged with a release (a re-run), nothing is published. The same goes for a `-dev` `VERSION`.

Then it runs the test suite and builds two packages with `tools/package-update.py`. `Deja_VU1.zip` has every app file. `deja-vu1-update.zip` leaves out the `onprinter` folder, and it's the name and the kind of package that updaters from before 0.20.89 look for. It writes the notes with `tools/release-notes.py` and publishes release `v<version>`, marked latest, on that exact commit.

If you want a release with its own name, summary and tour, raise `VERSION` by hand in the pull request. Add the entry at the top of `frontend/versions.json` (name, date, summary, `highlights` that point at real elements, `changes`) and a `## <version> (<date>): <name>` heading in `CHANGELOG.md`. `tests/test_versions.py` fails if they disagree or a tour stop points at nothing.

GitHub records a SHA-256 `digest` for each uploaded file ([GitHub release-asset API](https://docs.github.com/en/rest/releases/assets#get-a-release-asset)), and the app refuses a file without one. To publish by hand, run `python3 tools/package-update.py` from a clean checkout (it needs git) and upload that exact ZIP to a release whose tag matches `VERSION`.

0.8.0 was the first version published this way. Its own Install button crashes in its slicing check (`slicer_bridge.jobs()` returned a dict that it read as a list), so people with 0.8.0 update once with the one-paste command in [Getting started](getting-started.md) (`tools/update_blocks.py`, kept the same everywhere by `tests/test_install_blocks.py`). Never change the first lines of `start-windows.bat`, not even by a byte. Windows
reads a running batch file again from its saved position after an update replaces it.

## Looking after a copy

Settings › Updates also has:

- **Restart** (`POST /api/app/restart`, only with the launcher: exit code 75, and the launcher starts it again).
- **Repair files** (`POST /api/app/repair`). The newest release goes back over the app, even at the same version. For newest-files copies, it copies every file that differs from `main`. Your data isn't touched, and git copies are refused.
- **Safety copy now** and **Stop** (`POST /api/app/stop`, only from the computer it runs on).

If you start a second launcher while one is running, it opens the running copy.

## Copies made with git or GitHub Desktop

A copy with a `.git` folder follows its branch on GitHub and not the releases. **Check for updates** runs `git fetch`, compares the copy with its upstream branch, and lists the titles of the new commits and the upstream `VERSION`.

**Install** checks again that the printer and the slicer are idle, writes the current commit into `.dejavu-update/git-pending.json`, and runs `git merge --ff-only`. The launcher restarts the server and does the same start-up check as for releases. If the new version fails it, the launcher runs `git reset --keep <previous commit>`, which refuses if that would throw away something you changed since.

It doesn't start if you changed tracked files by hand, if the copy has commits of its own, if the branch has no upstream, or if it isn't on a branch. Untracked and ignored files, including `backend/data/`, are left alone. On Windows it uses git from PATH, or the one GitHub Desktop keeps in `%LOCALAPPDATA%\GitHubDesktop\app-<version>\resources\app\git\cmd\git.exe` (newest version folder first). I know that location from community answers and not from GitHub's
documentation. Without git, the app explains how to pull in GitHub Desktop. I tested this with real git repositories on Linux, and it hasn't run on Windows or macOS yet.

## What an install protects

Checking for updates is off until you turn it on. Then it checks at start-up and every hour while the server runs (every 15 minutes for newest files and git copies), or when you press the button. A request has the app's name in it, and no private name, printer details, API keys or settings. GitHub sees your public network address, like any website does.

The app downloads over HTTPS from GitHub's own hosts, checks the SHA-256 and looks at every entry in the archive. It refuses paths that lead outside the folder, duplicates, links, Windows' reserved file names, archives that are too large and anything inside the data folder. Then it puts the files ready, checks once more that the printer and slicer are idle, and asks the launcher to restart.

The launcher stops the old server, saves the earlier files, and writes down each replacement before making it. The new one has to answer with the expected version and its own process ID. If it doesn't, the old files come back, and if everything was interrupted halfway, the next launch recovers from that journal.

- Your data (`backend/data/`, or your own `DEJAVU_DATA_DIR`) is never part of it. If a custom folder overlaps the app's files, the install refuses.
- A `.git` checkout never gets the release package. It updates through git, fast-forward only, so your own code changes are safe.
- Old app files that aren't in the new package stay where they are. Removing them would need a migration step that doesn't exist yet.

This checks that the file is the one GitHub published. It isn't a signature, so someone who could replace both the release and its digest could publish different code. That's why the GitHub account that publishes has to be well protected. Passing the start-up check also doesn't prove that every feature of a new version works. Data migrations, a failing disk, permissions and the real delivery need their own release testing, and the updater doesn't migrate
data or promise to undo that.

If the app says a recovery copy exists, leave `.dejavu-update/` as it is and start the launcher again. If the recovery itself fails, stop and read the error, and don't delete the backup folder or your data. Keep your own copy of the whole data folder before you use the updater for the first time. The [app-data backup](backup-and-recovery.md) can be restored separately, within its file limits. It leaves out external engines, external presets and printer
firmware, so keep those yourself, and try a restore once before you rely on it.

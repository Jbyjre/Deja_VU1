"""Opt-in update checks and validated update staging. No user data is uploaded.

Two channels:
  stable  - published GitHub releases with a checksummed update package;
  latest  - the newest build on the main branch. Every app file is compared
            with GitHub's record of it (its git blob hash), only the files
            that differ are downloaded, and each download must hash to that
            exact record before anything is staged.
Either way the double-click launcher swaps the files in with the server
stopped and rolls back if the new version doesn't start (apply_pending).
Your data folder is never part of an update.
"""
import hashlib
import importlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import threading
import time
from urllib.parse import quote, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import zipfile

import storage

if 'ROOT' in globals():
    # The launcher keeps running through every update and loads this file again before it applies the next one. What this
    # file uses has to be loaded again with it: storage from the version the launcher started with may lack a function
    # that this version calls, and then every later update was put back until Deja Vu1 was closed and opened.
    storage = importlib.reload(storage)

ROOT = Path(__file__).resolve().parent.parent
_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, 'app-updates.json')
REPO = 'Jbyjre/Deja_VU1'
BRANCH = 'main'
API = f'https://api.github.com/repos/{REPO}/releases/latest'
COMMIT_API = f'https://api.github.com/repos/{REPO}/commits/{BRANCH}'
TREE_API = 'https://api.github.com/repos/{repo}/git/trees/{tree}?recursive=1'
RAW = 'https://raw.githubusercontent.com/{repo}/{sha}/{path}'
CHANNELS = ('stable', 'latest')
LATEST_EVERY = 15 * 60          # how often automatic checks look for a newer build
RELEASE_EVERY = 60 * 60         # and for a new release: every merge to main publishes one
CHECK_READ = 15                 # seconds one GitHub answer about versions may take
MAX_BYTES = 128 * 1024 * 1024
MAX_UNPACKED = 512 * 1024 * 1024
# held only for an instant: the page's status reads must never wait behind GitHub
_lock = threading.Lock()
# one GitHub check at a time; a second caller waits for the first one's answer
_check_lock = threading.Lock()
CHECK_WAIT = 45                  # seconds a second caller waits for the check already running
_last = None
_busy = False
ROOT_FILES = {'VERSION', 'start.py', 'start-windows.bat', 'start-mac.command',
              'start-linux.sh', 'README.md', 'CHANGELOG.md', 'LICENSE',
              'SECURITY.md', 'CONTRIBUTING.md', 'CREDITS.md', 'BUILD.json'}


def version(root=ROOT):
    try:
        return (Path(root) / 'VERSION').read_text().strip()
    except OSError:
        return '0.1.0-dev'


def version_key(value):
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-([a-zA-Z0-9.-]+))?', value)
    if not match:
        raise ValueError('The release has an unsupported version number')
    # Stable releases only; local development builds sort before the same stable release.
    return tuple(int(match[n]) for n in (1, 2, 3)) + (not bool(match[4]),)


def settings():
    out = {
        'automatic': False, 'channel': 'stable', 'auto_install': False,
        **storage.load_json(_PATH, {})
    }
    if out['channel'] not in CHANNELS:
        out['channel'] = 'stable'
    return out


def save_settings(body):
    changes = {}
    if 'automatic' in body:
        if not isinstance(body['automatic'], bool):
            raise ValueError('Choose whether automatic update checks are on or off')
        changes['automatic'] = body['automatic']
    if 'auto_install' in body:
        if not isinstance(body['auto_install'], bool):
            raise ValueError('Choose whether updates install by themselves')
        changes['auto_install'] = body['auto_install']
    if 'channel' in body:
        if body['channel'] not in CHANNELS:
            raise ValueError('Choose stable releases or the newest builds')
        changes['channel'] = body['channel']
    if not changes:
        raise ValueError('Choose whether automatic update checks are on or off')
    global _last
    with _lock:
        before = settings()
        storage.save_json(
            _PATH, {
                **before, **changes, 'checked_at': 0 if changes.get('channel', before['channel'])
                != before['channel'] else before.get('checked_at', 0)
            })
        if changes.get('channel', before['channel']) != before['channel']:
            _last = None            # a check on the other channel no longer applies
    return status()


_ORIGIN_PATH = os.path.join(_DATA_DIR, 'update-origin.json')


def _remember_origin(record):
    """Where the release just staged came from, for Settings, Updates. A failed write never stops an update."""
    try:
        storage.save_json(_ORIGIN_PATH, {**record, 'at': int(time.time())})
    except OSError:
        pass


def origin():
    """
    Where this copy of Deja Vu1 came from, as far as the updater knows, in words and facts Settings can show: the
    source, what it was checked against and when. None-valued fields are things it did not record. A copy that was
    not installed by the updater (a download or a git folder) says so instead of guessing.
    """
    root_kind = install_kind()
    note = storage.load_json(_ORIGIN_PATH, {})
    note = note if isinstance(note, dict) else {}
    raw = storage.load_json(str(ROOT / 'BUILD.json'), {})
    built_at = (raw.get('installed_at')
                if isinstance(raw, dict) and isinstance(raw.get('installed_at'), int) else 0)
    # Whichever install happened last says where the files came from (a main-branch build keeps the release's number).
    if (note.get('channel') == 'stable' and note.get('version') == version() and root_kind != 'git'
            and (note.get('at') or 0) >= built_at):
        return {
            'channel': 'stable', 'source': 'A published release on GitHub', 'repo': REPO,
            'version': note['version'], 'asset': note.get('asset'), 'sha256': note.get('sha256'),
            'checked': 'The package matched the SHA-256 digest GitHub publishes for it. It is not '
                       'signed.',
            'at': note.get('at')
        }
    built = build()
    if built.get('commit') and root_kind != 'git':
        return {
            'channel': 'latest', 'source': 'The newest build on GitHub (main branch)', 'repo': REPO,
            'commit': built['commit'], 'title': built.get('title') or None,
            'checked': "Every file matched GitHub's own record of it for that commit. It is not "
                       "signed.",
            'at': None
        }
    if root_kind == 'git':
        return {
            'channel': 'git',
            'source': 'A git folder that follows its branch on GitHub',
            'repo': REPO,
            'checked': 'Updates are fast-forwards only, and git checks every object by its hash. It '
                       'is not signed.',
            'at': None,
        }
    return {
        'channel': 'download', 'source': 'A download or a copy made by hand', 'repo': None,
        'checked': 'Not recorded. Updating from Settings, Updates records where each update comes '
                   'from.',
        'at': None
    }


def build(root=ROOT):
    """Which commit this copy came from, when it was installed by the updater."""
    data = storage.load_json(str(Path(root) / 'BUILD.json'), {})
    return {k: data[k] for k in ('commit', 'date', 'title') if isinstance(data.get(k), str)}


def install_kind(root=ROOT):
    """'git' for a copy made with git or GitHub Desktop, 'download' for a ZIP or release copy."""
    return 'git' if (Path(root) / '.git').exists() else 'download'


def status():
    s = settings()
    kind = install_kind()
    launcher = os.environ.get('DEJAVU_LAUNCHER') == '1'
    git_found = bool(find_git()) if kind == 'git' else None
    # A git copy follows its branch on GitHub (git fetch + fast-forward), whatever the channel says.
    return {
        'version': version(), 'automatic': s['automatic'], 'channel': s['channel'],
        'auto_install': s['auto_install'], 'latest': _last, 'build': build(), 'origin': origin(),
        'install_kind': kind, 'git_checkout': kind == 'git', 'git_found': git_found,
        'launcher': launcher, 'install_supported': launcher
        and (git_found if kind == 'git' else True), 'busy': _busy,
        'note': 'Checks contact GitHub with the app name only. No profile name, printer details or '
                'settings are sent.'
    }


# ---- copies made with git or GitHub Desktop -------------------------------
# A git copy follows its branch on GitHub. Updating is a fast-forward only:
# it refuses when files were changed by hand or the copy has its own commits,
# so nothing local is ever overwritten or merged.

def _desktop_git_key(path):
    match = re.search(r'app-(\d+)\.(\d+)\.(\d+)', str(path))
    return tuple(int(n) for n in match.groups()) if match else (0, 0, 0)


def find_git(windows=None):
    found = shutil.which('git')
    if found:
        return found
    if os.name == 'nt' if windows is None else windows:
        # GitHub Desktop ships its own git and does not add it to PATH.
        base = Path(os.environ.get('LOCALAPPDATA', '')) / 'GitHubDesktop'
        bundled = sorted(base.glob('app-*/resources/app/git/cmd/git.exe'),
                         key=_desktop_git_key,
                         reverse=True)
        if bundled:
            return str(bundled[0])
    return None


def _git(root, *args, timeout=60):
    git = find_git()
    if not git:
        raise ValueError(GIT_MISSING)
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    done = subprocess.run([git, '-C', str(root), *args],
                          capture_output=True,
                          text=True,
                          timeout=timeout,
                          encoding='utf-8',
                          errors='replace',
                          stdin=subprocess.DEVNULL,
                          creationflags=flags,
                          env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'LC_ALL': 'C'})
    if done.returncode:
        raise RuntimeError(done.stderr.strip()[:300])
    return done.stdout.strip()


GIT_MISSING = (
    'Git was not found on this computer. In GitHub Desktop choose Fetch origin, then Pull origin, '
    'then close and reopen the launcher.')


def git_info(root=ROOT, fetch=True):
    """Compare this copy with its branch on GitHub. Fetching downloads history only; no file changes."""
    root = Path(root)
    branch = _git(root, 'rev-parse', '--abbrev-ref', 'HEAD')
    if branch == 'HEAD':
        raise ValueError(
            'This copy is not on a branch. Open it in GitHub Desktop and choose the main branch')
    try:
        upstream = _git(root, 'rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}')
    except RuntimeError:
        raise ValueError(
            f'The branch "{branch}" is not linked to GitHub. Open GitHub Desktop and publish or '
            'switch to main'
        )
    if fetch:
        remote = upstream.split('/', 1)[0]
        _git(root, 'fetch', '--quiet', remote, timeout=120)
    behind = int(_git(root, 'rev-list', '--count', 'HEAD..@{u}'))
    ahead = int(_git(root, 'rev-list', '--count', '@{u}..HEAD'))
    changed = bool(_git(root, 'status', '--porcelain', '--untracked-files=no'))
    try:
        remote_version = _git(root, 'show', '@{u}:VERSION').strip()
    except RuntimeError:
        remote_version = version(root)
    titles = (_git(root, 'log', '--format=%s', '-n', '8', 'HEAD..@{u}').splitlines()
              if behind else [])
    return {
        'branch': branch, 'upstream': upstream, 'behind': behind, 'ahead': ahead,
        'changed': changed, 'remote_version': remote_version, 'titles': titles,
        'head': _git(root, 'rev-parse', 'HEAD')
    }


def git_release_info(info):
    behind, ready = info['behind'], info['behind'] and not info['ahead'] and not info['changed']
    if not behind:
        message = f'You have the latest version on GitHub ({info["branch"]}).'
    elif info['changed']:
        message = (
            f'{behind} update{"s" if behind != 1 else ""} on GitHub, but files in this folder were '
            'changed by hand. Nothing is overwritten: review them in GitHub Desktop, then pull '
            'there.')
    elif info['ahead']:
        message = 'This copy has its own commits. Update it in GitHub Desktop so nothing is lost.'
    else:
        message = f'{behind} update{"s" if behind != 1 else ""} ready from GitHub.'
    return {
        'kind': 'git', 'version': info['remote_version'], 'available': bool(behind),
        'installable': bool(ready), 'behind': behind, 'changes': info['titles'],
        'branch': info['branch'], 'checked_at': int(time.time()), 'message': message
    }


def _git_check():
    global _last
    try:
        found = git_release_info(git_info())
    except ValueError as exc:
        found = {'kind': 'git', 'error': str(exc), 'checked_at': int(time.time())}
    except Exception:
        # No git output in the reply: remote addresses can contain credentials.
        found = {
            'kind': 'git',
            'error': 'Could not reach GitHub with git. Check your internet connection, '
            'or update in GitHub Desktop (Fetch origin, then Pull origin).',
            'checked_at': int(time.time())
        }
    with _lock:
        _last = found
    return status()


def _git_prepare(root, before_commit):
    global _busy
    with _lock:
        if _busy:
            raise ValueError('An update is already being prepared')
        _busy = True
    try:
        base = root / '.dejavu-update'
        if base.exists():
            raise ValueError(
                'An update or recovery copy already exists. Restart with the launcher first')
        try:
            info = git_info(root)
        except RuntimeError:
            raise ValueError('Could not reach GitHub with git. Nothing was changed')
        result = git_release_info(info)
        if not result['installable']:
            raise ValueError(result['message'])
        if before_commit:
            before_commit()
        # Journal before moving: the launcher returns to this commit if the new version does not start.
        storage.save_json(str(base / 'git-pending.json'),
                          {'version': result['version'], 'from': info['head']})
        try:
            _git(root, 'merge', '--ff-only', '--quiet', '@{u}', timeout=180)
        except Exception:
            shutil.rmtree(base, ignore_errors=True)
            raise ValueError(
                'Git could not update this copy. Nothing was changed; try Pull origin in GitHub '
                'Desktop'
            )
        return {'ready': True, 'version': result['version']}
    finally:
        _busy = False


def _trusted_url(url):
    parsed = urlparse(url)
    if (parsed.scheme != 'https' or parsed.username or parsed.password
            or parsed.port not in (None, 443) or parsed.hostname not in {
                'api.github.com', 'github.com', 'release-assets.githubusercontent.com',
                'raw.githubusercontent.com'
            }):
        raise ValueError('The release download address is not trusted')
    return url


class _ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _trusted_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read_url(url, limit, progress=None, timeout=30):
    request = Request(_trusted_url(url), headers={'User-Agent': 'DejaVu1-updater',
                      'Accept': 'application/vnd.github+json'})
    with build_opener(_ReleaseRedirect()).open(request, timeout=timeout) as response:
        if progress is None:
            data = response.read(limit + 1)
        else:
            # Read in pieces so the page can show how far the download has got.
            try:
                total = int(response.headers.get('Content-Length') or 0) or None
            except ValueError:
                total = None
            parts, got = [], 0
            progress(0, total)
            while got <= limit:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                parts.append(chunk)
                got += len(chunk)
                progress(got, total)
            data = b''.join(parts)
    if len(data) > limit:
        raise ValueError('The release is too large for the built-in updater')
    return data


# ---- the install job ------------------------------------------------------
# Installing runs on its own thread, not inside the Install request: a 58 MB
# download on a slow line took minutes with nothing on screen, and a reload
# lost even that. The page asks for this record (in /api/app/info) and shows
# each step; a reload finds the same record.

STEPS = {
    'checking': 'Getting ready. Your printers are not touched and a print keeps going',
    'safety': 'Making a safety copy of your settings',
    'download': 'Downloading the update',
    'verify': 'Checking the download',
    'unpack': 'Unpacking the new files',
    'slices': 'Letting the slice that is running finish first (up to a minute and a half)',
    'restarting': 'Restarting into the new version. A print keeps going on the printer',
    'failed': 'The update could not be installed',
}
_job = {'state': 'idle'}


def job():
    """The install job as the page shows it: state, step, words, and download progress."""
    with _lock:
        return dict(_job)


def set_job(state, step=None, message=None, **extra):
    with _lock:
        _job.clear()
        _job.update({'state': state, 'step': step, 'words': STEPS.get(step or state, ''),
                     'message': message, 'at': int(time.time())}, **extra)


def job_running():
    with _lock:
        return _job.get('state') in ('working', 'restarting')


# The release's packages. FULL_ASSET holds every app file. LEGACY_ASSET leaves out the folders that updaters from
# before 0.20.89 refuse (they reject the whole package for one file outside the folders they know), so a copy that
# old can still update; the version it installs then offers the missing folders as an Install of its own.
FULL_ASSET = 'Deja_VU1.zip'
LEGACY_ASSET = 'deja-vu1-update.zip'
LEGACY_LEAVES_OUT = ('onprinter',)
# A file that shows each folder is present, and its name in words.
PARTS = {'onprinter/dvscreen/looks.py': 'the printer-screen files'}


def missing_parts(root=ROOT):
    """Words for the folders this copy lacks (an update from an older version skipped them)."""
    return [words for path, words in PARTS.items() if not (Path(root) / path).is_file()]


def release_info(data, repair=False):
    tag = data.get('tag_name', '')
    if data.get('draft') or data.get('prerelease') or '-' in tag:
        raise ValueError('Only stable published releases can be installed')
    newer = version_key(tag) > version_key(version())
    missing = missing_parts()
    # Repair, or a copy missing a folder, puts the published files back over it, so the same version counts.
    complete = (repair or bool(missing)) and version_key(tag) >= version_key(version())
    assets = {a.get('name'): a for a in data.get('assets', []) if isinstance(a, dict)}
    asset = assets.get(FULL_ASSET) or assets.get(LEGACY_ASSET)
    digest = (asset or {}).get('digest', '') or ''
    verified = bool(re.fullmatch(r'sha256:[0-9a-fA-F]{64}', digest))
    ready = newer or complete
    if newer and not repair:
        message = 'A newer version is ready.'
    elif missing and complete and not repair:
        message = f"This copy is missing {' and '.join(missing)}. Install puts them in place."
    elif complete:
        message = 'The published files are ready to go back over this copy.'
    elif repair:
        message = (
            'This copy is newer than the newest release, so there is nothing to repair it from.'
        )
    else:
        message = 'You have the latest stable version.'
    return {
        'version': tag.lstrip('v'), 'available': ready, 'installable': ready and verified,
        'url': (asset or {}).get('browser_download_url'), 'digest': digest,
        'asset': (asset or {}).get('name') or '', 'checked_at': int(time.time()), 'message': message
        + (' This release has no verified update package yet.' if ready and not verified else '')
    }


def check():
    """
    Ask GitHub whether a newer version exists. The slow part (the network) runs outside _lock, so
    /api/app/info, which the launcher and every open page ask all the time, answers at once even
    while GitHub is slow; before, a hung check made the dashboard look stopped and a freshly
    updated copy look dead.
    """
    global _last
    if not _check_lock.acquire(timeout=CHECK_WAIT):
        return status()
    try:
        # Someone else's check finished while this one waited: its answer is the answer.
        if _last is not None and time.time() - (_last.get('checked_at') or 0) < 5:
            return status()
        if install_kind() == 'git':
            return _git_check()
        channel = settings()['channel']
        try:
            found = latest_info() if channel == 'latest' else release_info(
                json.loads(_read_url(API, 2 * 1024 * 1024, timeout=CHECK_READ)))
        except HTTPError as exc:
            found = {
                'error': (
                    'No stable release has been published yet. Choose "Newest builds" to get each '
                    'improvement as soon as it is published.')
                if exc.code == 404 and channel == 'stable' else
                'GitHub could not answer the update check. Try again later.',
                'checked_at': int(time.time())
            }
        except ValueError as exc:
            found = {'error': str(exc), 'checked_at': int(time.time())}
        except Exception:
            # No exception text: proxy URLs and credentials must never enter a public response.
            found = {
                'error': 'Could not check GitHub. Check your internet connection or try again '
                         'later.',
                'checked_at': int(time.time())
            }
        found['channel'] = channel
        with _lock:
            # not if the channel was changed while GitHub answered
            if settings()['channel'] == channel:
                _last = found
        return status()
    finally:
        _check_lock.release()


# -- the newest build on main ---------------------------------------------------

_HEX40 = re.compile(r'[0-9a-f]{40}')
_hash_cache = {}


def git_blob_sha(data):
    """Git's own name for a file's content: sha1 of "blob <size>\0" + bytes."""
    return hashlib.sha1(b'blob %d\x00' % len(data)
                        + data).hexdigest()  # nosec B324: git's own object id, not a security check


def _local_sha(path):
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), st.st_size, st.st_mtime_ns)
    hit = _hash_cache.get(key)
    if hit is None:
        try:
            hit = git_blob_sha(path.read_bytes())
        except OSError:
            return None
        _hash_cache[key] = hit
    return hit


def _newest(root):
    """(commit sha, commit, {path: tree entry}, [paths that differ here])."""
    commit = json.loads(_read_url(COMMIT_API, 2 * 1024 * 1024, timeout=CHECK_READ))
    sha = str(commit.get('sha', ''))
    tree_sha = str(((commit.get('commit') or {}).get('tree') or {}).get('sha', ''))
    if not _HEX40.fullmatch(sha) or not _HEX40.fullmatch(tree_sha):
        raise ValueError('GitHub gave an unexpected answer about the newest build')
    tree = json.loads(
        _read_url(TREE_API.format(repo=REPO, tree=tree_sha), 32 * 1024 * 1024, timeout=CHECK_READ))
    if tree.get('truncated'):
        raise ValueError('The newest build lists too many files for the built-in updater')
    wanted = {}
    for entry in tree.get('tree') or []:
        path = entry.get('path')
        if (entry.get('type') == 'blob' and path != 'BUILD.json' and allowed_path(path)
                and _HEX40.fullmatch(str(entry.get('sha', '')))
                and entry.get('mode') in ('100644', '100755')):
            wanted[path] = entry
    for needed in ('VERSION', 'start.py', 'backend/app.py', 'frontend/index.html'):
        if needed not in wanted:
            raise ValueError('The newest build is missing required application files')
    root = Path(root)
    changed = sorted(p for p, e in wanted.items() if _local_sha(root / p) != e['sha'])
    return sha, commit, wanted, changed


def latest_info(root=ROOT):
    sha, commit, wanted, changed = _newest(root)
    meta = commit.get('commit') or {}
    title = (str(meta.get('message') or '').strip().splitlines()[0][:160]
             if meta.get('message') else '')
    date = str((meta.get('committer') or {}).get('date') or '')[:25]
    size = sum(int(wanted[p].get('size') or 0) for p in changed)
    return {
        'channel': 'latest', 'commit': sha[:7], 'title': title, 'date': date,
        'available': bool(changed), 'installable': bool(changed), 'changed': len(changed),
        'bytes': size, 'checked_at': int(time.time()), 'message': (
            f'A newer build is ready: {len(changed)} file{"s" if len(changed) != 1 else ""} changed '
            f'({max(1, round(size / 1024))} KB).' if changed else 'You have the newest build.')
    }


def _stage_latest(root, base, before_commit, step=None):
    sha, commit, wanted, changed = _newest(root)
    if not changed:
        raise ValueError('Every file already matches the newest build. Nothing needed changing')
    total = sum(int(wanted[p].get('size') or 0) for p in changed)
    if total > MAX_BYTES:
        raise ValueError('The newest build is too large for the built-in updater')
    stage = base / 'stage'
    done = 0
    for path in changed:
        entry = wanted[path]
        if step:
            step('download', done=done, total=total, files=len(changed))
        done += int(entry.get('size') or 0)
        data = _read_url(RAW.format(repo=REPO, sha=sha, path=quote(path)),
                         int(entry.get('size') or 0) + 1)
        if git_blob_sha(data) != entry['sha']:
            raise ValueError(f'{path} did not match GitHub\'s record of it. Nothing was installed')
        dest = stage / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if entry.get('mode') == '100755' or path.endswith(('.sh', '.command')):
            dest.chmod(0o755)
    meta = commit.get('commit') or {}
    info = {
        'commit': sha,
        'date': str((meta.get('committer') or {}).get('date') or '')[:25],
        'title': str(meta.get('message') or '').strip().splitlines()[0][:160]
        if meta.get('message')
        else '',
        'installed_at': int(time.time()),
    }
    (stage / 'BUILD.json').write_text(json.dumps(info, indent=2))
    files = changed + ['BUILD.json']
    _protect_data(root, files)
    new_version = (stage / 'VERSION').read_text().strip() if 'VERSION' in changed else version(root)
    if before_commit:
        before_commit()
    storage.save_json(str(base / 'pending.json'), {'version': new_version, 'files': files})
    return {'ready': True, 'version': new_version, 'commit': sha[:7], 'changed': len(changed)}


def git_update(root=ROOT):
    """
    A development copy (a git checkout) updates with git itself: a fast-forward
    pull, refused if any tracked file has local changes, so nothing is lost.
    """
    root = Path(root)
    if not (root / '.git').exists():
        raise ValueError('This copy was not installed with git')
    git = find_git()                 # PATH, or the git GitHub Desktop keeps for itself
    if not git:
        raise ValueError(GIT_MISSING)
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    dirty = subprocess.run([git, '-C', str(root), 'status', '--porcelain', '--untracked-files=no'],
                           capture_output=True, text=True, timeout=30, env=env,
                           encoding='utf-8', errors='replace')
    if dirty.returncode or dirty.stdout.strip():
        raise ValueError(
            'This copy has local code changes. Commit or set them aside first; nothing was changed')
    pulled = subprocess.run([git, '-C', str(root), 'pull', '--ff-only'],
                            capture_output=True,
                            text=True,
                            timeout=180,
                            env=env,
                            encoding='utf-8',
                            errors='replace')
    words = re.sub(r'://[^/\s@]+@', '://', (pulled.stderr or pulled.stdout or '').strip())
    if pulled.returncode:
        raise ValueError('Git could not bring this copy up to date: '
                         + (words.splitlines() or ['no reason given'])[-1][:200])
    return {'updated': 'Already up to date' not in (pulled.stdout or ''), 'version': version(root)}


_RESERVED = {'con', 'prn', 'aux', 'nul'
             } | {f'{prefix}{i}' for prefix in ('com', 'lpt') for i in range(1, 10)}


def escapes(name):
    """True for a name that could land outside the app folder on any computer. These stop a whole update."""
    if not isinstance(name, str) or not name:
        return True
    return ('\\' in name or ':' in name or PurePosixPath(name).is_absolute()
            or any(x in ('', '.', '..') for x in name.split('/')))


def _name_problem(name):
    """Why one file of a release can't be written here, in words, or '' when it can."""
    parts = name.split('/')
    if any(x != x.rstrip(' .') or x.split('.')[0].casefold() in _RESERVED for x in parts):
        return "Windows can't use its name"
    if parts[0].startswith('.') or '__pycache__' in (x.casefold() for x in parts):
        return 'it belongs to git or a cache, not the app'
    if len(parts) > 1 and parts[0].casefold() == 'backend' and parts[1].casefold() == 'data':
        return 'it would replace your saved data'
    return ''


# Read only on GitHub and on the public demo site, never by an installed copy, so no download carries them.
NOT_PACKAGED = ('docs/img/', 'frontend/demo/', 'frontend/media/')


def allowed_path(name):
    """The files the app is made of: what the release package holds and Newest files downloads."""
    if escapes(name) or _name_problem(name) or name.startswith(NOT_PACKAGED):
        return False
    p = PurePosixPath(name)
    return (name in ROOT_FILES or (p.parts[0] in ('backend', 'frontend', 'docs', 'onprinter')
            and len(p.parts) > 1 and p.parts[1].casefold() not in ('data', '__pycache__')))


def release_path(name):
    """
    What this copy accepts from a checked release package: any file the app folder
    can hold, so a folder a later version adds installs too. allowed_path is the
    narrower list a package is built from.
    """
    return not escapes(name) and not _name_problem(name)


def _protect_data(root, files):
    data = Path(os.environ.get('DEJAVU_DATA_DIR') or (Path(root) / 'backend' / 'data')).resolve()
    for name in files:
        path = (Path(root) / name).resolve()
        if path == data or data in path.parents:
            raise ValueError(
                'This update would overlap your custom data folder. Nothing was installed')


def unpack(data, target, expected_version, left_out=None):
    """
    Check every entry before writing any file. A name that could land outside the
    app folder stops the whole update. Any other file this computer can't take (a
    link, a name Windows can't use, your saved data, a second copy of one name) is
    left out and named in left_out as (name, why), so one odd file never blocks the rest.
    """
    target = Path(target)
    left = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 12000 or sum(x.file_size for x in entries) > MAX_UNPACKED:
            raise ValueError('The unpacked release is too large')
        names = set()
        keep = []
        for entry in entries:
            name = entry.filename
            if entry.is_dir():
                continue
            if escapes(name):
                raise ValueError(
                    'The release has a file that would be written outside the app folder '
                    f'({name[:80]}). Nothing was changed. Choose Newest files and press Install '
                    'instead')
            why = ('it is a link'
                   if stat.S_ISLNK(entry.external_attr >> 16) else _name_problem(name) or
                   ('a file with the same name, apart from capitals, came first'
                    if name.casefold() in names else ''))
            if why:
                left.append((name, why))
                continue
            names.add(name.casefold())
            keep.append(entry)
        for needed in ('VERSION', 'start.py', 'backend/app.py', 'frontend/index.html'):
            if needed.casefold() not in names:
                raise ValueError('The release is missing required application files')
        if archive.read('VERSION').decode().strip() != expected_version:
            raise ValueError('The package version does not match the release')
        for entry in keep:
            dest = target / entry.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(archive.read(entry))  # zipfile also verifies each CRC
            if entry.filename.endswith(('.sh', '.command')):
                dest.chmod(0o755)
    if left_out is not None:
        left_out.extend(left)
    return [e.filename for e in keep]


def left_out_words(left):
    """One sentence naming what a release install left out, or '' when nothing was."""
    if not left:
        return ''
    shown = '; '.join(f'{name} ({why})' for name, why in left[:5])
    after = (
        'Everything else was installed. If something looks missing, choose Newest files and press '
        'Install, or press Repair files')
    if len(left) == 1:
        return f'One file in the release could not be put on this computer and was left out: {shown}. {after}'
    if len(left) <= 5:
        return f'{len(left)} files in the release could not be put on this computer and were left out: {shown}. {after}'
    return (
        f'{len(left)} files in the release could not be put on this computer and were left out, '
        f'among them {shown}. {after}')


def _clear_stale_stage(base):
    """
    A staging folder left by an update that never restarted (the page closed, the restart didn't
    happen) is only a half-done download: the launcher swaps the files in while this server is
    stopped, so while it runs nothing is applying that folder, and it is removed so the update can
    start over. A folder that holds a recovery journal (a swap that was interrupted) or a git
    rollback note is kept: the launcher needs it at the next start.
    """
    if (base.exists() and not (base / 'journal.json').exists()
            and not (base / 'git-pending.json').exists()):
        _discard(base)
    if base.exists():
        raise ValueError(
            'An update or recovery copy already exists. Restart with the launcher first')


def prepare(root=ROOT, before_commit=None, channel=None, repair=False, step=None):
    """
    Stage an update for the launcher to apply. With repair=True the newest
    published files go back over this copy even when the version is the same,
    which mends files that were deleted or changed by hand.
    """
    global _busy
    root = Path(root)
    channel = channel or settings()['channel']
    step = step or (lambda name, **extra: None)
    if os.environ.get('DEJAVU_LAUNCHER') != '1':
        raise ValueError(
            'Close this server and open the app with its double-click launcher to install updates')
    if install_kind(root) == 'git':
        if repair:
            raise ValueError(
                'This copy was made with git. Repair it in GitHub Desktop: Repository, then Discard '
                'all changes')
        return _git_prepare(root, before_commit)
    with _lock:
        if _busy:
            raise ValueError('An update is already being prepared')
        _busy = True
    try:
        if channel == 'latest':
            base = root / '.dejavu-update'
            _clear_stale_stage(base)
            try:
                return _stage_latest(root, base, before_commit, step)
            except Exception:
                shutil.rmtree(base, ignore_errors=True)
                raise
        info = release_info(json.loads(_read_url(API, 2 * 1024 * 1024)), repair)
        if not info['installable']:
            raise ValueError(info['message'])
        data = _read_url(info['url'],
                         MAX_BYTES,
                         progress=lambda got, total: step(
                             'download', done=got, total=total, version=info['version']))
        step('verify', version=info['version'])
        if hashlib.sha256(data).hexdigest() != info['digest'][7:].lower():
            raise ValueError('The download checksum did not match. Nothing was installed')
        _remember_origin({
            'channel': 'stable', 'version': info['version'], 'asset': info['asset'] or LEGACY_ASSET,
            'sha256': info['digest'][7:].lower()
        })
        base = root / '.dejavu-update'
        _clear_stale_stage(base)
        stage = base / 'stage'
        step('unpack', version=info['version'])
        try:
            left = []
            files = unpack(data, stage, info['version'], left)
            _protect_data(root, files)
            if before_commit:
                before_commit()
            storage.save_json(str(base / 'pending.json'), {
                'version': info['version'], 'files': files,
                'left_out': [list(x) for x in left[:50]]
            })
        except Exception:
            shutil.rmtree(base, ignore_errors=True)
            raise
        return {'ready': True, 'version': info['version'], 'left_out': len(left)}
    finally:
        _busy = False


def _words(exc):
    return str(exc) if isinstance(exc, ValueError) else f'{type(exc).__name__}: {exc}'


def _discard(base):
    """
    Remove a finished update folder. The plan files go first, so whatever
    Windows keeps locked (an antivirus scan, an open folder window) can never be
    applied or rolled back a second time; a folder that won't go is moved aside.
    """
    for name in ('pending.json', 'git-pending.json', 'journal.json'):
        try:
            (base / name).unlink()
        except OSError:
            pass
    shutil.rmtree(base, ignore_errors=True)
    if base.exists():
        try:
            base.rename(base.with_name(f'{base.name}-old-{int(time.time())}'))
        except OSError:
            pass


last_error = ''
last_note = ''


def apply_pending(root, health_check):
    """Launcher only, with server stopped. Journal first; roll back on startup failure.

    health_check starts the new server, checks its version, and stops it before
    returning False. Data lives outside these paths and is never moved. When it
    returns False, last_error says why in words. It raises only when the previous
    files could not be put back; the journal is then kept for the next start.
    """
    global last_error, last_note
    last_error = last_note = ''
    root = Path(root)
    base = root / '.dejavu-update'
    for old in root.glob('.dejavu-update-old-*'):
        shutil.rmtree(old, ignore_errors=True)
    pending = base / 'pending.json'
    git_pending = base / 'git-pending.json'
    if git_pending.exists():
        plan = json.loads(git_pending.read_text())
        if not re.fullmatch(r'[0-9a-f]{40}', str(plan.get('from', ''))):
            raise ValueError('Invalid update recovery plan; the recovery copy was kept')
        started = health_check(plan['version'])
        if not started:
            try:
                # --keep refuses rather than discarding anything changed since.
                _git(root, 'reset', '--keep', plan['from'], timeout=120)
            except Exception:
                raise ValueError(
                    'The new version did not start and git could not return to the previous one. '
                    'Open GitHub Desktop to check the folder; the recovery note was kept')
            last_error = (
                'The new version did not start, so git returned this copy to the previous one'
            )
        _discard(base)
        return started
    if not pending.exists():
        return None
    plan = json.loads(pending.read_text())
    files = plan['files']
    if not files or any(not release_path(n) for n in files):
        raise ValueError('Invalid update recovery plan')
    _protect_data(root, files)
    backup = base / 'backup'
    journal = base / 'journal.json'
    def restore(items):
        for name, existed in reversed(items):
            dest = root / name
            if existed:
                shutil.copy2(backup / name, dest)
            elif dest.exists():
                dest.unlink()
    if journal.exists():
        recovery = json.loads(journal.read_text())
        if any(name not in files or not isinstance(existed, bool) for name, existed in recovery):
            raise ValueError('Invalid update recovery journal; the recovery copy was kept')
        restore(recovery)
        _discard(base)
        last_error = 'The last update stopped part-way (the computer or the window closed), so the previous files were put back'
        return False
    changed = []
    try:
        for name in files:
            dest = root / name
            # Refuse symlinks at every existing component, including custom installations.
            if any(p.is_symlink() for p in [dest] + list(dest.parents) if p != root.parent):
                raise ValueError('Updates cannot replace symbolic links')
            existed = dest.exists()
            if existed:
                saved = backup / name
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
            changed.append((name, existed))
            storage.save_json(str(journal), changed)
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp = dest.with_name(dest.name + '.update-tmp')
            shutil.copy2(base / 'stage' / name, temp)
            storage.replace_file(temp, dest)
        if not health_check(plan['version']):
            raise ValueError(f"Version {plan['version']} did not start")
    except Exception as exc:
        last_error = _words(exc)
        try:
            restore(changed)
        except Exception as again:
            last_error += f'. Putting the previous files back also failed ({_words(again)}); the next start tries again'
            raise ValueError(last_error) from None
        _discard(base)
        return False
    left = plan.get('left_out') or []
    last_note = left_out_words([(str(x[0]), str(x[1]))
                                for x in left
                                if isinstance(x, list) and len(x) == 2])
    _discard(base)
    return True


def automatic_check():
    """
    One automatic check, if one is due: the newest builds (and git copies, which
    follow main) every 15 minutes, releases every hour. Off until
    the user opts in. Returns the result when a check ran.
    """
    s = settings()
    if not s['automatic']:
        return None
    every = LATEST_EVERY if s['channel'] == 'latest' or install_kind() == 'git' else RELEASE_EVERY
    if time.time() - s.get('checked_at', 0) < every:
        return None
    result = check()
    with _lock:
        s = settings()
        s['checked_at'] = int(time.time())
        storage.save_json(_PATH, s)
    return result


def watch(install, stop=None, tick=60, first_wait=45):
    """
    For the server's lifetime: run automatic checks as they fall due and, if
    the user chose it, install a ready update through `install` (a print
    never stops it: the printer runs its file by itself; a refusal is tried again next round).
    """
    stop = stop or threading.Event()
    # Not at once: right after a start (above all after an update) the launcher is checking that this
    # copy answers, and the network may still be coming up. The first check waits a little.
    if first_wait and stop.wait(first_wait):
        return
    while not stop.is_set():
        try:
            result = automatic_check()
            s = settings()
            if (result and s['auto_install'] and result.get('install_supported')
                    and (result.get('latest') or {}).get('installable')):
                install()
        except Exception:
            # a failed round is retried at the next check; nothing is half-installed
            pass
        if stop.wait(tick):
            break

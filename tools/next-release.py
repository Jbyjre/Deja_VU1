"""Numbers the next release when a merge didn't raise VERSION by hand.

Every merge to main publishes a release (.github/workflows/release.yml). If
VERSION is already released, this raises the last number by one (0.9.0 ->
0.9.1) and writes the new entry in VERSION, at the top of
frontend/versions.json and in CHANGELOG.md. The changes are the titles of the
merges since the last release.

The "What's new" walk stops at every spot that changed. A change to a screen
lists its spot under "next" > "highlights" at the top of frontend/versions.json
({tab, target, title, text}, as in a version's highlights); the release moves
them into the new entry and empties the list.

A merge with more to tell than its title writes it under "next" > "changes", one
sentence each. The release then lists those, in the app and on GitHub, and keeps
the title as its name.

Usage: python3 tools/next-release.py <last released tag, e.g. v0.9.0> Prints
the new version number.
"""
import datetime
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


# git trailers at the end of a commit message
_TRAILER = re.compile(r'^[A-Z][A-Za-z]*(?:-[A-Za-z]+)*-(?:by|session|id):', re.I)


def starting_point(since, root=ROOT):
    """The commit on main that the tag stands for. A tag can point at a copy of it
    with another number (old commit messages were tidied on 23 December 2026);
    its files are the same, so main's copy is found by them."""
    git = ['git', '-C', str(root)]
    if subprocess.run(git + ['merge-base', '--is-ancestor', since, 'HEAD']).returncode == 0:
        return since
    files = subprocess.check_output(git + ['rev-parse', f'{since}^{{tree}}'], text=True).strip()
    for line in subprocess.check_output(git + ['log', '--first-parent', '--format=%H %T'],
                                        text=True).splitlines():
        commit, tree = line.split()
        if tree == files:
            return commit
    raise SystemExit(f'{since} is not in the history of main, and no commit there has its files.')


def titles(since, root=ROOT):
    """One line per change on main since the tag, newest first: the pull request
    title where there is one."""
    out = subprocess.check_output([
        'git', 'log', '--first-parent', '--format=%s%x1f%b%x1e',
        f'{starting_point(since, root)}..HEAD'
    ],
                                  cwd=root,
                                  text=True)
    found = []
    for record in out.split('\x1e'):
        if not record.strip():
            continue
        subject, _, body = record.strip().partition('\x1f')
        titled = re.match(r'^Merge (?:pull request )?#\d+:\s*(.+)$', subject)
        if titled:
            # "Merge pull request #170: <title>": the title is on the first line
            subject = titled.group(1)
        elif subject.startswith('Merge pull request'):
            # GitHub's own form, "Merge pull request #170 from <branch>", has
            # the title on the first line of the body. "Signed-off-by: ..."
            # lines aren't titles.
            lines = [
                line.strip()
                for line in body.splitlines()
                if line.strip() and not _TRAILER.match(line.strip())
            ]
            subject = lines[0] if lines else ''
        if _TRAILER.match(subject):
            continue
        if subject and not subject.startswith('Merge branch'):
            found.append((subject[:1].upper() + subject[1:])[:200])
    return found


# Everyone who uses the app reads the release notes, so notes about running the
# project (planning, marketing films) are left out.
_INTERNAL = re.compile(r'\[marketing video\]|private repo|launch film|marketing', re.I)


def public(changes):
    return [c for c in changes if not _INTERNAL.search(c)]


def bump(version):
    major, minor, patch = (int(n) for n in re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', version).groups())
    return f'{major}.{minor}.{patch + 1}'


def write(root, new, changes, today):
    root = pathlib.Path(root)
    changes = public(changes or []) or ['Small improvements and fixes']
    name = changes[0].rstrip('.')
    if len(name) > 80:
        name = name[:77].rsplit(' ', 1)[0].rstrip(' ,;:') + '...'   # whole words only
    (root / 'VERSION').write_text(new + '\n')
    path = root / 'frontend' / 'versions.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    waiting = data.get('next') or {}
    written = public(c for c in waiting.get('changes') or [] if isinstance(c, str) and c.strip())
    listed = written or changes
    stops = [
        h for h in waiting.get('highlights') or [] if isinstance(h, dict) and h.get('target', '').startswith('#')
        and h.get('title') and h.get('text')
    ]
    if 'next' in data:
        data['next'].update(highlights=[], changes=[])
    data['versions'].insert(
        0, {
            'version': new, 'date': today.isoformat(), 'name': name, 'published': True,
            'summary': listed[0].rstrip('.')
            + '.' if len(listed) == 1 else f'{len(listed)} improvements, listed below.',
            'changes': listed, 'highlights': stops + [{
                'title': 'What changed', 'tab': 'modules', 'target': '#version-history',
                'text': 'Every version is listed here, newest first. Open What changed for the full '
                        'list.'
            }],
        })
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    log = root / 'CHANGELOG.md'
    text = log.read_text(encoding='utf-8')
    first = text.index('\n## ') + 1
    entry = f'## {new} ({today.day} {today:%B %Y}): {name}\n\n' + \
        ''.join(f'- {c}\n' for c in changes) + '\n'
    log.write_text(text[:first] + entry + text[first:], encoding='utf-8')


if __name__ == '__main__':
    tag = sys.argv[1]
    current = (ROOT / 'VERSION').read_text().strip()
    new = bump(
        re.sub(
            r'-.*$', '',
            max(current,
                tag.lstrip('v'),
                key=lambda v: tuple(int(n) for n in re.findall(r'\d+', v)[:3]))))
    write(ROOT, new, titles(tag), datetime.datetime.now(datetime.timezone.utc).date())
    print(new)

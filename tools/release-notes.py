"""Prints the GitHub release notes for a version from frontend/versions.json,
which the app's version history also reads.

Usage: python3 tools/release-notes.py 0.8.0
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = 'https://github.com/Jbyjre/Deja_VU1'
GUIDE = f'{REPO}/blob/main/docs/getting-started.md'


def what_changed(entry):
    """The changes, each said once: most versions have one, and it is their name and
    summary too."""
    name, summary, changes = entry['name'].rstrip('.'), entry['summary'], entry['changes']
    lines = []
    if not any(text.startswith(name) for text in changes + [summary]):
        lines += [f'## {name}', '']
    if len(changes) == 1:
        only = changes[0]
        return lines + [only if only[-1] in '.!?)' else only + '.', '']
    if summary.rstrip('.') not in changes and not re.fullmatch(r'\d+ improvements, listed below\.',
                                                               summary):
        lines += [summary, '']
    return lines + [f'- {change}' for change in changes] + ['']


def getting_it(package='Deja_VU1.zip', checksums=True, updates='Settings › Updates'):
    """GitHub shows a line break in these notes as one, so a paragraph is one line."""
    lines = [
        '### Getting it', '',
        f'If you already have Deja Vu1, open {updates} and press Check for updates. If Install '
        "can't finish there (0.8.0's button has a bug), "
        f'[paste the update command]({GUIDE}#updating) once instead.', '',
        f'New here? [Paste one block]({REPO}#install) into PowerShell on Windows, or into '
        'Terminal on a Mac or Linux. If you would rather not, download '
        f'`{package}` below, extract it and double-click the launcher for your computer. '
        f'[Getting started]({GUIDE}) has every step, and the '
        '[online demo](https://deja-vu1.pages.dev/?demo) needs no install.'
    ]
    if checksums:
        lines += ['', "`SHA256SUMS.txt` has each zip's SHA-256 checksum, to check a download."]
    return lines


def notes(version):
    data = json.loads((ROOT / 'frontend' / 'versions.json').read_text(encoding='utf-8'))
    entry = next((v for v in data['versions'] if v['version'] == version), None)
    if entry is None:
        raise SystemExit(f'frontend/versions.json has no entry for {version}')
    return '\n'.join(what_changed(entry) + getting_it()) + '\n'


if __name__ == '__main__':
    sys.stdout.write(
        notes(sys.argv[1] if len(sys.argv) > 1 else (ROOT / 'VERSION').read_text().strip()))

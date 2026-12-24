"""The line to paste that installs, updates, repairs and starts Deja Vu1, kept in
one place. README, the guides, the product page, Settings, the offline page and
the launcher window show it (tests/test_install_blocks.py).

It runs frontend/install.ps1 or frontend/install.sh from the website. The
script finds the copy that is there, or picks a folder; gets Python when there
is none; checks the download; stops the running copy; replaces the app's files
and starts it. Saved data isn't in the download, so it stays.
"""
SITE = 'https://deja-vu1.pages.dev'
POWERSHELL_LINE = f'irm {SITE}/install.ps1 | iex'
SHELL_LINE = f'curl -fsSL {SITE}/install.sh | sh'

# The launcher of an older version asks for these names while it updates.
UPDATE_POWERSHELL = START_POWERSHELL = POWERSHELL_LINE
UPDATE_BASH = START_BASH = SHELL_LINE


def for_this_computer(kind='update', windows=None):
    """The line for the operating system this runs on."""
    import os
    windows = os.name == 'nt' if windows is None else windows
    return POWERSHELL_LINE if windows else SHELL_LINE

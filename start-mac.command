#!/bin/sh
# Double-click to start Deja Vu1. It stops five minutes after its last page
# closes, and it doesn't start with the computer. Without Python on this Mac,
# install.sh gets a copy that only Deja Vu1 uses.
cd "$(dirname "$0")" || exit 1
PY=$(sh frontend/install.sh --python) && [ -n "$PY" ] && exec "$PY" start.py
echo
echo "Deja Vu1 couldn't start: it needs Python 3.8 or newer, a free program from python.org."
echo "Open https://www.python.org/downloads/ , press the yellow Download button and run the installer."
echo "Then double-click this file again."
printf 'Press Return to close this window. '
read -r _
exit 1

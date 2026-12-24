#!/bin/sh
# Starts Deja Vu1, like `python3 start.py`. It stops five minutes after its last
# page closes, and it doesn't start with the computer. Without Python 3.8 or
# newer, install.sh gets a copy that only Deja Vu1 uses.
cd "$(dirname "$0")" || exit 1
PY=$(sh frontend/install.sh --python) && [ -n "$PY" ] && exec "$PY" start.py
echo
echo "Deja Vu1 couldn't start: it needs Python 3.8 or newer."
echo "Install it with your system's software centre, or in a terminal (Ubuntu, Debian, Mint, Raspberry Pi OS):"
echo "  sudo apt install python3"
echo "Then start Deja Vu1 again."
exit 1

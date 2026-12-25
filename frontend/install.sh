#!/bin/sh
# Puts Deja Vu1 on a Mac, a Linux computer or a Raspberry Pi and starts it:
#
#     curl -fsSL https://deja-vu1.pages.dev/install.sh | sh
#
# Run it again to update or repair. It replaces the app's own files and leaves
# backend/data (settings, printers, files) alone. It needs no password.
#
# DEJAVU_HOME       the folder to use, instead of finding or choosing one
# DEJAVU_ZIP        a package to install (a file or an address), not checked
# DEJAVU_NO_START   1 = install without starting
# DEJAVU_OWN_PYTHON 1 = give Deja Vu1 its own Python even when there is one

REPO=https://github.com/Jbyjre/Deja_VU1
RELEASE=$REPO/releases/latest/download
HELP=$REPO/blob/main/docs/getting-started.md

# A computer without Python 3.8 or newer gets its own copy, used by Deja Vu1
# alone: python.org's source, built by the python-build-standalone project.
PY_VERSION=3.14.11
PY_BUILD=20261215
PY_PATH=python-build-standalone/releases/download/$PY_BUILD

say() { printf '%s\n' "$*"; }

fail() {
  {
    say ''
    say "Deja Vu1 isn't installed yet: $1"
    shift
    for line in "$@"; do say "$line"; done
    say "Every step, and what to do when one fails: $HELP"
  } >&2
  exit 1
}

have() { command -v "$1" >/dev/null 2>&1; }

mac() { [ "$(uname -s)" = Darwin ]; }

# A Terminal set to open with Rosetta says x86_64 on a Mac with an Apple chip.
machine() {
  if mac && [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then say arm64
  else uname -m
  fi
}

# fetch ADDRESS FILE. A broken-off download never counts as done.
fetch() {
  rm -f "$2"
  if have curl; then
    if [ -t 2 ]; then bar=--progress-bar; else bar=-sS; fi
    curl -fL $bar --retry 3 --connect-timeout 20 -o "$2" "$1" && return 0
  fi
  if have wget; then
    wget -q -T 30 -O "$2" "$1" && return 0
  fi
  if [ -n "${PY:-}" ]; then
    "$PY" -c 'import sys, urllib.request as u; u.urlretrieve(sys.argv[1], sys.argv[2])' \
      "$1" "$2" 2>/dev/null && return 0
  fi
  rm -f "$2"
  return 1
}

checksum() {
  if have sha256sum; then sha256sum "$1"
  elif have shasum; then shasum -a 256 "$1"
  else openssl dgst -sha256 -r "$1"
  fi | cut -c1-64
}

own_python_folder() {
  if mac; then say "$HOME/Library/Application Support/Deja Vu1/python"
  else say "${XDG_DATA_HOME:-$HOME/.local/share}/deja-vu1/python"
  fi
}

# Works for Deja Vu1: 3.8 or newer, with the parts a cut-down system Python
# can lack.
good_python() {
  "$1" -c 'import sys, ssl, ctypes, zlib, zipfile; sys.exit(sys.version_info < (3, 8))' \
    >/dev/null 2>&1
}

find_python() {
  PY=
  own=$(own_python_folder)/bin/python3
  for p in "$(command -v python3 2>/dev/null)" /opt/homebrew/bin/python3 /usr/local/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /usr/bin/python3 "$own"; do
    [ -n "$p" ] && [ -x "$p" ] || continue
    if [ "${DEJAVU_OWN_PYTHON:-}" = 1 ] && [ "$p" != "$own" ]; then continue; fi
    # Without Apple's developer tools, the Mac's own python3 only opens a
    # window that offers to install them.
    if mac && [ "$p" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if good_python "$p"; then
      PY=$p
      return 0
    fi
  done
  return 1
}

# The build for this computer and its checksum, or nothing.
python_build() {
  bits=$(getconf LONG_BIT 2>/dev/null || say 64)
  libc=gnu
  if ls /lib/ld-musl-* >/dev/null 2>&1; then libc=musl; fi
  case "$(uname -s) $(machine) $bits $libc" in
    'Darwin arm64 '*)
      say 'aarch64-apple-darwin 31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c' ;;
    'Darwin x86_64 '*)
      say 'x86_64-apple-darwin 9e108fdb39f20ebcd1e618c3ece8d34e9b98731429e5f81729c867e94604b191' ;;
    'Linux x86_64 64 gnu')
      say 'x86_64-unknown-linux-gnu af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19' ;;
    'Linux x86_64 64 musl')
      say 'x86_64-unknown-linux-musl 9e78ba6b59e5d13fc9055d96908a6c15611e414d89ef9513debc6e5e7159f8f4' ;;
    'Linux aarch64 64 gnu')
      say 'aarch64-unknown-linux-gnu 0d5e1d3b73331d78d11d2d8653f20fb6efb1ac2fac62845cd7fdd87dc2da2758' ;;
    'Linux aarch64 64 musl')
      say 'aarch64-unknown-linux-musl a9c3edce9dbf8ebebabec2f3c4cae02953f2f4d85bb6d9ae1962bf614720a56e' ;;
    # A Raspberry Pi can run a 64-bit kernel under a 32-bit system.
    'Linux armv7l 32 gnu' | 'Linux aarch64 32 gnu')
      say 'armv7-unknown-linux-gnueabihf 7d7e32465bd52d54662ace1b18bc328e4b955152cbfa77287b59300fad1ad6fa' ;;
  esac
}

python_help() {
  if mac; then
    say 'Install Python from https://www.python.org/downloads/ and paste the line again.'
  elif have apt-get; then say 'Install Python with:  sudo apt install python3   and paste the line again.'
  elif have dnf; then say 'Install Python with:  sudo dnf install python3   and paste the line again.'
  elif have pacman; then say 'Install Python with:  sudo pacman -S python   and paste the line again.'
  elif have apk; then say 'Install Python with:  apk add python3   and paste the line again.'
  else say 'Install Python 3 with your system'"'"'s software centre and paste the line again.'
  fi
}

get_python() {
  # shellcheck disable=SC2046
  set -- $(python_build)
  [ $# -eq 2 ] || fail 'it needs Python 3.8 or newer.' "$(python_help)"
  folder=$(own_python_folder)
  name="cpython-$PY_VERSION%2B$PY_BUILD-$1-install_only_stripped.tar.gz"
  say "This computer has no Python 3.8 or newer. Getting a copy just for Deja Vu1 (about 30 MB)..."
  say "It goes in $folder and changes nothing else."
  fetch "https://github.com/astral-sh/$PY_PATH/$name" "$TMP/python.tgz" ||
    fetch "https://releases.astral.sh/github/$PY_PATH/$name" "$TMP/python.tgz" ||
    fail "Python couldn't be downloaded." "$(python_help)"
  [ "$(checksum "$TMP/python.tgz")" = "$2" ] ||
    fail "the Python download arrived damaged." 'Paste the line again in a minute.'
  # Unpacked beside its place: /tmp can be small (a Raspberry Pi) or closed to
  # programs.
  NEW=$folder.new
  rm -rf "$NEW"
  mkdir -p "$NEW" && tar -xzf "$TMP/python.tgz" -C "$NEW" ||
    fail "Python couldn't be unpacked. Is the disk full?" "$(python_help)"
  good_python "$NEW/python/bin/python3" ||
    fail "the downloaded Python doesn't run on this system." "$(python_help)"
  rm -rf "$folder"
  mv "$NEW/python" "$folder" || fail "nothing can be saved in $folder."
  PY=$folder/bin/python3
}

# The folder of the copy that ran last. Every start writes it into the file
# its icon runs (Mac) or the link behind the offline page's Start button.
last_copy() {
  if mac; then
    sed -n "s/^cd '\{0,1\}\([^']*\)'\{0,1\} || exit 90\$/\1/p" \
      "$HOME/Library/Application Support/Deja Vu1/start.sh" 2>/dev/null
    sed -n "s/^cd '\(.*\)' && DEJAVU_NO_BROWSER=1 exec .*/\1/p" \
      "$HOME/Applications/Deja Vu1 Link.app/Contents/MacOS/deja-vu1-link" 2>/dev/null
  else
    sed -n 's/^Path=//p' \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/deja-vu1-link.desktop" 2>/dev/null
  fi | head -n 1
}

can_write() {
  mkdir -p "$1" 2>/dev/null && (: >"$1/.dejavu-write-test") 2>/dev/null &&
    rm -f "$1/.dejavu-write-test"
}

choose_folder() {
  if [ -n "${DEJAVU_HOME:-}" ]; then
    DEST=$DEJAVU_HOME
    return
  fi
  for d in "$(last_copy)" "$HOME/Documents/Deja_VU1" "$HOME/Deja_VU1"; do
    case "$d" in '' | *Trash*) continue ;; esac
    if [ -f "$d/start.py" ]; then
      DEST=$d
      return
    fi
  done
  # On a Mac a new copy goes straight in the home folder: macOS asks before a
  # program may open Documents, and iCloud can take files out of it.
  DEST=$HOME/Documents/Deja_VU1
  if mac || [ ! -d "$HOME/Documents" ] || ! can_write "$DEST"; then
    DEST=$HOME/Deja_VU1
  fi
}

get_app() {
  if [ -n "${DEJAVU_ZIP:-}" ]; then
    if [ -f "$DEJAVU_ZIP" ]; then cp "$DEJAVU_ZIP" "$TMP/app.zip"
    else fetch "$DEJAVU_ZIP" "$TMP/app.zip"
    fi
    return
  fi
  # Twice, because a release can come out between the two downloads.
  for _ in 1 2; do
    fetch "$RELEASE/Deja_VU1.zip" "$TMP/app.zip" || return 1
    fetch "$RELEASE/SHA256SUMS.txt" "$TMP/sums.txt" || return 1
    want=$(sed -n 's/^\([0-9a-f]\{64\}\) .*Deja_VU1\.zip$/\1/p' "$TMP/sums.txt")
    [ -n "$want" ] && [ "$(checksum "$TMP/app.zip")" = "$want" ] && return 0
  done
  return 2
}

# Ask the running copy to stop, then end what is left of it. A print goes on:
# the printer runs its file by itself.
stop_running() {
  port=$(cat "$DEST/backend/data/port.txt" 2>/dev/null)
  "$PY" - "${port:-8000}" <<'EOF' >/dev/null 2>&1 || true
import socket, sys, time, urllib.request as u
port = int(sys.argv[1])
ask = u.Request('http://127.0.0.1:%d/api/app/stop' % port, data=b'{"for_update":true}',
                headers={'Content-Type': 'application/json'})
u.build_opener(u.ProxyHandler({})).open(ask, timeout=5).read()
for _ in range(30):
    time.sleep(0.5)
    socket.create_connection(('127.0.0.1', port), 1).close()
EOF
  if have pkill; then
    # pkill reads a pattern, so a folder such as "apps (new)" has to be escaped.
    here=$(printf '%s' "$DEST" | sed 's/[][\.*^$(){}?+|]/\\&/g')
    pkill -f "$here/start\.py --(foreground|app)" 2>/dev/null
    pkill -f "$here/backend/app\.py" 2>/dev/null && sleep 1
  fi
  return 0
}

put_in_place() {
  mkdir -p "$TMP/app" && "$PY" -m zipfile -e "$TMP/app.zip" "$TMP/app" 2>/dev/null &&
    [ -f "$TMP/app/start.py" ] && [ -f "$TMP/app/backend/app.py" ] ||
    fail "the download couldn't be unpacked. Is the disk full?" 'Paste the line again in a minute.'
  if [ -f "$DEST/start.py" ]; then stop_running; fi
  can_write "$DEST" || fail "nothing can be saved in $DEST." \
    'Choose another folder by putting this in front of sh:  DEJAVU_HOME="$HOME/dejavu1"'
  cp -R "$TMP/app/." "$DEST/" ||
    fail "the files couldn't be copied to $DEST. Is the disk full?" 'Your settings are safe.'
  chmod +x "$DEST"/*.command "$DEST"/*.sh "$DEST/frontend/install.sh" 2>/dev/null
  return 0
}

start() {
  [ "${DEJAVU_NO_START:-}" = 1 ] && return 0
  cd "$DEST" && "$PY" start.py --background </dev/null
}

main() {
  if [ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ]; then
    fail 'it was started with sudo.' 'Paste the line again without sudo. It needs no password.'
  fi
  if [ "${1:-}" != --python ] && [ "${DEJAVU_WSL:-}" != 1 ] &&
    grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null; then
    fail 'this is Linux inside Windows, which usually cannot see your printer.' \
      'Open PowerShell and paste this line there:' \
      '  irm https://deja-vu1.pages.dev/install.ps1 | iex' \
      'To install it here anyway, put DEJAVU_WSL=1 in front of sh.'
  fi
  TMP=$(mktemp -d 2>/dev/null || mktemp -d -t dejavu1) || fail 'the disk has no room left.'
  NEW=
  trap 'rm -rf "$TMP" ${NEW:+"$NEW"}' EXIT
  trap 'exit 130' INT TERM

  if [ "${1:-}" = --python ]; then
    # start-mac.command and start-linux.sh ask which Python to use.
    find_python || get_python >&2
    say "$PY"
    return
  fi

  choose_folder
  find_python || get_python
  if [ -e "$DEST/.git" ]; then
    say "The copy in $DEST came from GitHub Desktop or git, so it stays as it is."
    say 'Update it in the app: Settings, Updates.'
    start
    return
  fi
  if [ -f "$DEST/start.py" ]; then say "Updating Deja Vu1 in $DEST..."
  else say "Installing Deja Vu1 in $DEST..."
  fi
  get_app
  case $? in
    0) put_in_place ;;
    *)
      [ -f "$DEST/start.py" ] ||
        fail "the download from GitHub didn't work." \
          'Check the internet connection and paste the line again.'
      say "The newest version couldn't be downloaded, so the copy you have starts instead."
      ;;
  esac
  start
}

main "$@"

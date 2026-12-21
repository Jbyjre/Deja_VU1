#!/bin/sh
# Switch the printer's screen to Deja Vu1 until the next restart (and start the phone page if it was installed).
# Run as root on the printer. Nothing on the printer's disk is changed: two bind mounts in memory, gone at restart.
#   /tmp/dejavu1-stock/gui   a way back to Snapmaker's screen program (named gui, so it keeps its usual name)
#   /usr/bin/gui             the stand-in (gui-launcher.sh), which the printer's supervisor starts in its place
# Deja Vu1's screen itself runs under screen-keeper.sh, apart from the supervisor, one copy at a time.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
STOCK=/tmp/dejavu1-stock/gui
GUI=/usr/bin/gui
SCRIPTS="$DIR/onprinter/scripts"
LAUNCHER="$SCRIPTS/gui-launcher.sh"
KEEPER_PID=/tmp/dejavu1-keeper.pid

mounted() { grep -q " $1 " /proc/mounts 2>/dev/null; }
# Found by reading /proc, so nothing depends on pkill, pgrep or killall being on the printer.
pids_of() {    # programs whose command line holds $1
    for p in /proc/[0-9]*; do
        c=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null) || continue
        case "$c" in *"$1"*) echo "${p#/proc/}" ;; esac
    done
}
named() {      # programs named $1
    for p in /proc/[0-9]*; do
        [ "$(cat "$p/comm" 2>/dev/null)" = "$1" ] && echo "${p#/proc/}"
    done
}
# Every copy of Deja Vu1's screen and its keeper stops, older versions' copies included.
stop_screens() {
    pid=$(cat "$KEEPER_PID" 2>/dev/null)
    case "$pid" in ''|*[!0-9]*) ;; *) kill "$pid" 2>/dev/null ;; esac
    for p in $(pids_of "screen-keeper.sh") $(pids_of "python3 -m dvscreen"); do kill "$p" 2>/dev/null; done
    n=0
    while [ -n "$(pids_of "python3 -m dvscreen")" ] && [ "$n" -lt 5 ]; do sleep 1; n=$((n + 1)); done
    for p in $(pids_of "screen-keeper.sh") $(pids_of "python3 -m dvscreen"); do kill -9 "$p" 2>/dev/null; done
    rm -f "$KEEPER_PID"
}

if [ ! -x "$GUI" ]; then
    echo "There is no $GUI, so this doesn't look like a Snapmaker U1 on its own firmware. Nothing changed."
    exit 1
fi
if [ ! -f "$LAUNCHER" ] || [ ! -f "$SCRIPTS/screen-keeper.sh" ]; then
    echo "Deja Vu1's files in $DIR are incomplete. Send them again from the app. Nothing changed."
    exit 1
fi

# Any earlier Deja Vu1 screen stops first, older versions included, so only one copy ever draws. The flag stops an
# older launcher from starting a new copy meanwhile; it is cleared once everything is in place.
echo "Deja Vu1's screen is being switched on" > /tmp/dejavu1-use-stock
stop_screens

# The way back to Snapmaker's screen, kept before anything is switched.
if ! mounted "$STOCK"; then
    if mounted "$GUI"; then
        # Something already stands in for Snapmaker's program but no way back was kept: take it off first.
        umount "$GUI" 2>/dev/null || umount -l "$GUI" 2>/dev/null
    fi
    mkdir -p /tmp/dejavu1-stock
    [ -e "$STOCK" ] || touch "$STOCK"
    mount --bind "$GUI" "$STOCK" || { echo "Couldn't keep a way back to Snapmaker's screen, so it stays on."; exit 1; }
fi
if [ ! -s "$STOCK" ] || cmp -s "$STOCK" "$LAUNCHER"; then
    umount "$STOCK" 2>/dev/null
    echo "Couldn't keep a way back to Snapmaker's screen, so it stays on. Restart the printer, then try again."
    exit 1
fi

# The stand-in. A copy from an earlier version is swapped for this one.
chmod 755 "$LAUNCHER" "$SCRIPTS/screen-keeper.sh" "$SCRIPTS/net-keeper.sh" 2>/dev/null
if mounted "$GUI" && [ ! "$GUI" -ef "$LAUNCHER" ]; then
    umount "$GUI" 2>/dev/null || umount -l "$GUI" 2>/dev/null
fi
if ! mounted "$GUI"; then
    if ! mount --bind "$LAUNCHER" "$GUI"; then
        echo "Couldn't switch the screen, so Snapmaker's screen stays on."
        exit 1
    fi
    mount -o remount,ro,bind "$GUI" 2>/dev/null
fi

rm -f /tmp/dejavu1-use-stock /tmp/dejavu1-crashes
# The printer's text console must not draw over either screen, Deja Vu1's now or Snapmaker's when it comes back.
[ -f "$SCRIPTS/console-quiet.sh" ] && sh "$SCRIPTS/console-quiet.sh" >/dev/null 2>&1
if [ -f "$DIR/phone-page.on" ]; then
    sh "$SCRIPTS/phone-page.sh" start
fi
# Deja Vu1's screen starts on its own, apart from the printer's supervisor, and lives past this login. Beside it the
# network keeper takes over the Wi-Fi and SSH jobs Snapmaker's screen program does (net-keeper.sh says which).
detach() {
    if command -v setsid >/dev/null 2>&1; then
        setsid sh "$1" </dev/null >/dev/null 2>&1 &
    elif command -v nohup >/dev/null 2>&1; then
        nohup sh "$1" </dev/null >/dev/null 2>&1 &
    else
        sh "$1" </dev/null >/dev/null 2>&1 &
    fi
}
[ -f "$SCRIPTS/net-keeper.sh" ] && detach "$SCRIPTS/net-keeper.sh"
detach "$SCRIPTS/screen-keeper.sh"
# The supervisor notices its screen program has stopped and starts it again: now the stand-in, which draws nothing.
for p in $(named gui); do kill "$p" 2>/dev/null; done
echo "Deja Vu1's screen is on until the printer restarts."

#!/bin/sh
# Stands in for Snapmaker's screen program (/usr/bin/gui) while Deja Vu1's screen is switched on. The printer's own
# supervisor starts it exactly as it starts Snapmaker's screen, and it only holds that place: it draws nothing and
# starts nothing. Deja Vu1's screen runs on its own (scripts/screen-keeper.sh), so the supervisor stopping or
# restarting this program can never leave a second copy of the screen drawing.
# As soon as Deja Vu1's screen asks for it, is stopped or isn't running, this starts Snapmaker's own screen in its
# place, so the printer always has a working screen.
STOCK=${DEJAVU_STOCK:-/tmp/dejavu1-stock/gui}
FLAG=${DEJAVU_FLAG:-/tmp/dejavu1-use-stock}
KEEPER=${DEJAVU_KEEPER_PID:-/tmp/dejavu1-keeper.pid}
GUI=${DEJAVU_GUI:-/usr/bin/gui}
POLL=${DEJAVU_POLL_S:-2}
GRACE=${DEJAVU_KEEPER_GRACE_S:-20}   # seconds with no keeper before Snapmaker's screen comes back by itself
QUIET=${DEJAVU_CONSOLE_QUIET:-${DEJAVU_DIR:-/userdata/dejavu1}/onprinter/scripts/console-quiet.sh}

stock() {
    # The printer's text console goes off first, so no line of text (an address, say) lands on Snapmaker's screen.
    [ -f "$QUIET" ] && sh "$QUIET" >/dev/null 2>&1
    if [ -s "$STOCK" ] && [ -x "$STOCK" ]; then
        exec "$STOCK" "$@"
    fi
    # The kept copy of Snapmaker's program is gone: take this stand-in off its place and start the real one.
    umount "$GUI" 2>/dev/null || umount -l "$GUI" 2>/dev/null
    if ! grep -q " $GUI " /proc/mounts 2>/dev/null && [ -s "$GUI" ]; then
        exec "$GUI" "$@"
    fi
    echo "Snapmaker's screen program couldn't be found; a restart brings it back" >&2
    exit 1
}

keeper_alive() {
    pid=$(cat "$KEEPER" 2>/dev/null)
    case "$pid" in ''|*[!0-9]*) return 1 ;; esac
    kill -0 "$pid" 2>/dev/null || return 1
    # A number can be reused by another program after the keeper ends.
    if [ -r "/proc/$pid/cmdline" ]; then
        tr '\0' ' ' < "/proc/$pid/cmdline" | grep -q "screen-keeper" || return 1
    fi
    return 0
}

missing=0
while :; do
    [ -f "$FLAG" ] && stock "$@"
    if keeper_alive; then
        missing=0
    else
        missing=$((missing + POLL))
        if [ "$missing" -ge "$GRACE" ]; then
            echo "Deja Vu1's screen wasn't running" > "$FLAG"
            stock "$@"
        fi
    fi
    sleep "$POLL"
done

#!/bin/sh
# Give the screen back to Snapmaker right now. A restart does the same.
# Works on what any version of Deja Vu1 left running: the flag first, so nothing starts a new copy of Deja Vu1's
# screen meanwhile, then every copy stops, then the stand-in comes off /usr/bin/gui. Snapmaker's own program is only
# taken off its way back once nothing runs from that way back any more.
STOCK=/tmp/dejavu1-stock/gui
GUI=/usr/bin/gui
FLAG=/tmp/dejavu1-use-stock
KEEPER_PID=/tmp/dejavu1-keeper.pid
SCRIPTS=${DEJAVU_DIR:-/userdata/dejavu1}/onprinter/scripts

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

# Programs named gui that are a shell running a script: Deja Vu1's stand-in, never Snapmaker's own program.
standins() {
    for p in $(named gui); do
        case "$(readlink "/proc/$p/exe" 2>/dev/null)" in
            */sh|*/dash|*/bash|*/ash|*/busybox) echo "$p" ;;
        esac
    done
}

[ -s "$FLAG" ] || echo "Snapmaker's screen was asked for" > "$FLAG"

stop_screens

# The printer's text console goes off before Snapmaker's screen comes back, so no line of text (an address, say) can
# land on it. A restart brings the console back.
[ -f "$SCRIPTS/console-quiet.sh" ] && sh "$SCRIPTS/console-quiet.sh" >/dev/null 2>&1

# The stand-in sees the flag and starts Snapmaker's screen by itself within a few seconds.
n=0
while [ -n "$(standins)" ] && [ "$n" -lt 6 ]; do sleep 1; n=$((n + 1)); done

# Off /usr/bin/gui, even while something still has the stand-in open.
if mounted "$GUI"; then
    umount "$GUI" 2>/dev/null || umount -l "$GUI" 2>/dev/null
fi
# A stand-in from an older version doesn't watch the flag: stopping it lets the supervisor start Snapmaker's program.
left=$(standins)
[ -n "$left" ] && kill $left 2>/dev/null
if ! mounted "$GUI"; then
    umount "$STOCK" 2>/dev/null    # refused while Snapmaker's screen runs from it, which is fine: it goes at restart
fi
if mounted "$GUI"; then
    echo "Snapmaker's screen is back for now, but the switch couldn't be undone fully. A restart finishes it."
else
    echo "Snapmaker's screen is back."
fi

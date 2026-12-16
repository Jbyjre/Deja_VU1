#!/bin/sh
# Stands in for Snapmaker's screen program (/usr/bin/gui) while Deja Vu1's screen is switched on. The printer's own
# supervisor starts it exactly as it starts Snapmaker's screen. Whenever Deja Vu1's screen can't run, or asks for
# it, Snapmaker's own screen is started instead, so the printer always has a working screen.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
STOCK=${DEJAVU_STOCK:-/tmp/dejavu1-stock/gui}
FLAG=${DEJAVU_FLAG:-/tmp/dejavu1-use-stock}
CRASHES=${DEJAVU_CRASHES:-/tmp/dejavu1-crashes}
LOG=${DEJAVU_SCREEN_LOG:-/tmp/dejavu1-screen.log}
CONFIG=${DEJAVU_SCREEN_CONFIG:-/home/lava/printer_data/config/dejavu1}
HEART=${DEJAVU_HEARTBEAT:-/tmp/dejavu1-heartbeat}
STALL=${DEJAVU_STALL_S:-90}     # seconds without a heartbeat before a screen counts as hung
CHECK=${DEJAVU_CHECK_S:-15}

stock() {
    exec "$STOCK" "$@"
}

[ -f "$FLAG" ] && stock "$@"
command -v python3 >/dev/null 2>&1 || { echo "no python3" > "$FLAG"; stock "$@"; }

# Three crashes within ten minutes: Snapmaker's screen until the next restart.
now=$(date +%s)
recent=0
if [ -f "$CRASHES" ]; then
    for t in $(cat "$CRASHES"); do
        [ $((now - t)) -lt 600 ] && recent=$((recent + 1))
    done
fi
if [ "$recent" -ge 3 ]; then
    echo "Deja Vu1's screen stopped 3 times in 10 minutes" > "$FLAG"
    stock "$@"
fi

cd "$DIR/onprinter" || stock "$@"
rm -f "$HEART"
PYTHONPATH="$DIR/onprinter" DEJAVU_HEARTBEAT="$HEART" nice -n 5 python3 -m dvscreen --config "$CONFIG" >>"$LOG" 2>&1 &
child=$!
# A screen that stops answering (its heartbeat goes quiet) is stopped, which counts as a crash below.
(
    while kill -0 "$child" 2>/dev/null; do
        sleep "$CHECK"
        beat=$(cat "$HEART" 2>/dev/null)
        case "$beat" in ''|*[!0-9]*) beat=$now ;; esac
        t=$(date +%s)
        if [ $((t - beat)) -gt "$STALL" ] && kill -0 "$child" 2>/dev/null; then
            echo "$(date) Deja Vu1's screen stopped answering for ${STALL}s, so it was stopped" >>"$LOG"
            kill -9 "$child" 2>/dev/null
            break
        fi
    done
) &
dog=$!
trap 'kill "$child" "$dog" 2>/dev/null' TERM INT HUP
wait "$child"
code=$?
# A signal ends the first wait early; the second one collects the real exit code.
if kill -0 "$child" 2>/dev/null; then
    wait "$child"
    code=$?
fi
kill "$dog" 2>/dev/null
case "$code" in
    0) exit 0 ;;
    3) [ -s "$FLAG" ] || echo "asked for on Deja Vu1's screen" > "$FLAG"; stock "$@" ;;
    *) echo "$now" >> "$CRASHES"; sleep 2; exit "$code" ;;
esac

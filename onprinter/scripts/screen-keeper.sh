#!/bin/sh
# Runs Deja Vu1's screen on the printer and keeps exactly one copy of it going. start.sh starts this on its own,
# apart from the printer's supervisor, so nothing else can start a second copy. One keeper runs at a time.
#   - A screen that stops answering (its heartbeat goes quiet) is stopped, and counts as a crash.
#   - After 3 crashes in 10 minutes, or when the screen asks for it, Snapmaker's screen comes back until the next
#     restart: this writes the flag file and the stand-in (gui-launcher.sh) starts Snapmaker's screen.
#   - Whenever this keeper ends, the flag is written too, so the printer never sits on a frozen picture.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
FLAG=${DEJAVU_FLAG:-/tmp/dejavu1-use-stock}
CRASHES=${DEJAVU_CRASHES:-/tmp/dejavu1-crashes}
LOG=${DEJAVU_SCREEN_LOG:-/tmp/dejavu1-screen.log}
CONFIG=${DEJAVU_SCREEN_CONFIG:-/home/lava/printer_data/config/dejavu1}
HEART=${DEJAVU_HEARTBEAT:-/tmp/dejavu1-heartbeat}
PIDFILE=${DEJAVU_KEEPER_PID:-/tmp/dejavu1-keeper.pid}
STALL=${DEJAVU_STALL_S:-90}     # seconds without a heartbeat before a screen counts as hung
CHECK=${DEJAVU_CHECK_S:-15}
FIRST=${DEJAVU_FIRST_WAIT_S:-2}   # lets Snapmaker's screen finish stopping before Deja Vu1's starts drawing

is_keeper() {
    kill -0 "$1" 2>/dev/null || return 1
    if [ -r "/proc/$1/cmdline" ]; then
        tr '\0' ' ' < "/proc/$1/cmdline" | grep -q "screen-keeper" || return 1
    fi
    return 0
}

old=$(cat "$PIDFILE" 2>/dev/null)
case "$old" in
    ''|*[!0-9]*) ;;
    *) if [ "$old" != "$$" ] && is_keeper "$old"; then echo "Deja Vu1's screen is already running."; exit 0; fi ;;
esac
echo "$$" > "$PIDFILE"

child=""
dog=""
finish() {
    [ -n "$child" ] && kill "$child" 2>/dev/null
    [ -n "$dog" ] && kill "$dog" 2>/dev/null
    [ "$(cat "$PIDFILE" 2>/dev/null)" = "$$" ] && rm -f "$PIDFILE"
}
give_back() {
    [ -s "$FLAG" ] || echo "$1" > "$FLAG"
    echo "$(date) $1: Snapmaker's screen until the next restart" >>"$LOG"
    finish
    exit 0
}
# Whoever stops the keeper decides which screen comes next (stop.sh writes the flag, start.sh starts a new keeper).
trap 'finish; exit 0' TERM INT HUP

sleep "$FIRST"
while :; do
    [ -f "$FLAG" ] && { finish; exit 0; }
    command -v python3 >/dev/null 2>&1 || give_back "there is no python3 on this printer"
    now=$(date +%s)
    recent=0
    if [ -f "$CRASHES" ]; then
        for t in $(cat "$CRASHES"); do
            case "$t" in ''|*[!0-9]*) continue ;; esac
            [ $((now - t)) -lt 600 ] && recent=$((recent + 1))
        done
    fi
    [ "$recent" -ge 3 ] && give_back "Deja Vu1's screen stopped 3 times in 10 minutes"
    # The log lives in memory (/tmp), so it is kept short.
    if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 1000000 ]; then
        tail -n 300 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
    fi
    cd "$DIR/onprinter" 2>/dev/null || give_back "Deja Vu1's files are missing from $DIR"
    rm -f "$HEART"
    PYTHONPATH="$DIR/onprinter" DEJAVU_HEARTBEAT="$HEART" DEJAVU_PARENT=$$ \
        nice -n 5 python3 -m dvscreen --config "$CONFIG" >>"$LOG" 2>&1 &
    child=$!
    (
        while kill -0 "$child" 2>/dev/null; do
            sleep "$CHECK"
            beat=$(cat "$HEART" 2>/dev/null)
            case "$beat" in ''|*[!0-9]*) beat=$now ;; esac
            if [ $(($(date +%s) - beat)) -gt "$STALL" ] && kill -0 "$child" 2>/dev/null; then
                echo "$(date) Deja Vu1's screen stopped answering for ${STALL}s, so it was stopped" >>"$LOG"
                kill -9 "$child" 2>/dev/null
                break
            fi
        done
    ) &
    dog=$!
    wait "$child"
    code=$?
    kill "$dog" 2>/dev/null
    child=""
    dog=""
    case "$code" in
        0) give_back "Deja Vu1's screen was stopped" ;;
        3) give_back "asked for on Deja Vu1's screen" ;;
        *) echo "$now" >> "$CRASHES"; echo "$(date) Deja Vu1's screen ended with code $code" >>"$LOG"; sleep 2 ;;
    esac
done

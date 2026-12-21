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
TROUBLE=${DEJAVU_TROUBLE_LOG:-$CONFIG/screen-trouble.log}      # what the screen wrote down about itself (dvscreen/safety.py)
KEEPER_LOG=${DEJAVU_KEEPER_LOG:-/home/lava/printer_data/logs/dejavu1-screen-keeper.log}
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
# The main log lives in memory (/tmp) and is gone after a restart, which is when a person asks why the screen went back.
# What matters (a stop, a crash, a hand-back) is also kept in Moonraker's logs folder, short, where it survives. The folder
# is never made: where Moonraker has none (a test, a computer) nothing is written.
log_line() {
    echo "$(date) $1" >>"$LOG"
    [ -d "$(dirname "$KEEPER_LOG")" ] || return 0
    echo "$(date '+%Y-%m-%d %H:%M:%S') $1" >>"$KEEPER_LOG" 2>/dev/null
    if [ "$(wc -c < "$KEEPER_LOG" 2>/dev/null || echo 0)" -gt 65536 ]; then
        tail -n 200 "$KEEPER_LOG" > "$KEEPER_LOG.tmp" 2>/dev/null && mv "$KEEPER_LOG.tmp" "$KEEPER_LOG"
    fi
}
# The newest line the screen wrote down about its own trouble, short, so the reason Snapmaker's screen came back says
# what went wrong and not only that something did.
last_trouble() {
    line=$(tail -n 1 "$TROUBLE" 2>/dev/null | tr -d '\r' | cut -c1-120)
    [ -n "$line" ] && printf '%s' "$line"
}
give_back() {
    why="$1"
    case "$why" in
        *"times in"*) hint=$(last_trouble); [ -n "$hint" ] && why="$why. It wrote down: $hint" ;;
    esac
    [ -s "$FLAG" ] || echo "$why" > "$FLAG"
    log_line "$why: Snapmaker's screen until the next restart"
    finish
    exit 0
}
# Snapmaker's screen asked for on Deja Vu1's screen is a visit: a watcher (dvscreen/visit.py) runs on its own while it
# lasts and brings Deja Vu1's screen back when the app asks or a finger is held in the bottom left corner.
visit() {
    echo "Visiting Snapmaker's screen (asked for on Deja Vu1's screen)" > "$FLAG"
    if command -v python3 >/dev/null 2>&1 && [ -f "$DIR/onprinter/dvscreen/visit.py" ]; then
        if command -v setsid >/dev/null 2>&1; then
            (cd "$DIR/onprinter" && PYTHONPATH="$DIR/onprinter" setsid python3 -m dvscreen.visit --config "$CONFIG" \
                --start "$DIR/onprinter/scripts/start.sh" --log "$LOG" </dev/null >>"$LOG" 2>&1 &)
        else
            (cd "$DIR/onprinter" && PYTHONPATH="$DIR/onprinter" nohup python3 -m dvscreen.visit --config "$CONFIG" \
                --start "$DIR/onprinter/scripts/start.sh" --log "$LOG" </dev/null >>"$LOG" 2>&1 &)
        fi
    fi
    echo "$(date) Snapmaker's screen for a visit: the app or a 5 s hold in the bottom left corner brings Deja Vu1's back" >>"$LOG"
    finish
    exit 0
}
# The printer keeps Moonraker, its web server, the camera service and Wi-Fi in one memory group with a shared limit.
# Started over SSH, this keeper and the screen would land in that group too and squeeze Moonraker when memory runs short,
# which the computer sees as a lost printer. So the screen gets a group of its own with a ceiling (the screen uses about
# 70 MB): if it ever grows past it, the screen stops and comes back, and Moonraker is never the one that gives way.
CGROUPS=${DEJAVU_CGROUP_ROOT:-/sys/fs/cgroup}
SCREEN_MEMORY=${DEJAVU_SCREEN_MEMORY:-192M}
own_group() {
    [ -f "$CGROUPS/cgroup.procs" ] || return 0                      # no cgroup v2 here: nothing to move out of
    was=$(sed -n 's/^0:://p' /proc/$$/cgroup 2>/dev/null)
    group="$CGROUPS/dejavu1"
    if mkdir -p "$group" 2>/dev/null && [ -f "$group/cgroup.procs" ]; then
        [ -f "$group/memory.max" ] && echo "$SCREEN_MEMORY" > "$group/memory.max" 2>/dev/null
        if echo $$ > "$group/cgroup.procs" 2>/dev/null; then
            echo "$(date) the screen runs in its own memory group (ceiling $SCREEN_MEMORY), apart from ${was:-/}" >>"$LOG"
            return 0
        fi
    fi
    if echo $$ > "$CGROUPS/cgroup.procs" 2>/dev/null; then
        echo "$(date) the screen left the memory group ${was:-/} for the printer's main one" >>"$LOG"
    fi
}
own_group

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
                log_line "Deja Vu1's screen stopped answering for ${STALL}s, so it was stopped"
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
        3) visit ;;
        *) echo "$now" >> "$CRASHES"; log_line "Deja Vu1's screen ended with code $code"; sleep 2 ;;
    esac
done

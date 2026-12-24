#!/bin/sh
# Keeps the printer's text console from drawing on the screen, until the
# printer restarts.
#
#     console-quiet.sh          switch the drawing off (safe to repeat)
#     console-quiet.sh check    is the console drawing, and does it hold a line with an address?
#
# The console writes driver notices and new addresses straight into the
# screen's memory, at the bottom left. Snapmaker's screen only repaints what
# changes, so such a line stays there. This switches the drawing and the
# blinking cursor off. Nothing on the disk changes, and a printer without a
# console is left alone.
VTCON=${DEJAVU_VTCON_DIR:-/sys/class/vtconsole}
FBCON=${DEJAVU_FBCON_DIR:-/sys/class/graphics/fbcon}
VCS=${DEJAVU_VCS:-/dev/vcs}

# The consoles that draw on the screen (the frame buffer one), one folder per line.
screen_consoles() {
    for d in "$VTCON"/vtcon*; do
        [ -f "$d/name" ] || continue
        grep -qi "frame buffer" "$d/name" 2>/dev/null && echo "$d"
    done
}

# True while any of them is switched on.
drawing() {
    for d in $(screen_consoles); do
        [ "$(cat "$d/bind" 2>/dev/null)" = 1 ] && return 0
    done
    return 1
}

quiet() {
    [ -w "$FBCON/cursor_blink" ] && echo 0 > "$FBCON/cursor_blink" 2>/dev/null
    for d in $(screen_consoles); do
        [ "$(cat "$d/bind" 2>/dev/null)" = 1 ] && echo 0 > "$d/bind" 2>/dev/null
    done
    return 0
}

# 0 when the text the console holds has a network address in it, 1 when not, 2 when it can't be read.
holds_address() {
    [ -r "$VCS" ] || return 2
    tr -c '[:print:]' ' ' < "$VCS" 2>/dev/null | grep -Eq '([0-9]{1,3}\.){3}[0-9]{1,3}'
}

say_state() {
    if [ -n "$(screen_consoles)" ]; then
        if drawing; then state="the printer's text console is drawing on the screen"; else state="the printer's text console is switched off"; fi
        joiner=" and"
    else
        state="the printer's text console"
        joiner=""
    fi
    holds_address
    case $? in
        0) echo "$state$joiner holds a line with a network address, which is what can show at the bottom left of Snapmaker's screen" ;;
        1) [ -n "$joiner" ] && echo "$state and holds no network address" ;;
        *) [ -n "$joiner" ] && echo "$state" ;;
    esac
}

case "$1" in
    check) say_state ;;
    *) quiet ;;
esac
exit 0

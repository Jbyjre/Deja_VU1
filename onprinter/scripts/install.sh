#!/bin/sh
# Runs on the printer, as root, from the folder the files were copied to (/userdata/dejavu1).
#   install.sh check    checks this printer can run Deja Vu1's screen and says which screen is on; changes nothing
#   install.sh try      Deja Vu1's screen until the next restart (the default, and the safe first step)
#   install.sh keep     also after every restart (adds a start-up file; a firmware update removes it again)
#   install.sh off      Snapmaker's screen now and after restarts; Deja Vu1's files stay for next time
#   install.sh remove   Snapmaker's screen back and every Deja Vu1 file on the printer removed
#   install.sh stay     Deja Vu1 starts after every restart; the screen on show now is left alone
#   install.sh leave    Deja Vu1 no longer starts after a restart; the screen on show now is left alone
# Whenever Deja Vu1 is on the printer, the printer's text console stays off the screen (scripts/console-quiet.sh).
# Add "nophone" to leave out the phone page.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
HEART=${DEJAVU_HEARTBEAT:-/tmp/dejavu1-heartbeat}
LOG=${DEJAVU_SCREEN_LOG:-/tmp/dejavu1-screen.log}
FLAG=${DEJAVU_FLAG:-/tmp/dejavu1-use-stock}
BOOT=${DEJAVU_BOOT_FILE:-/etc/init.d/S99dejavu1}
OEM=${DEJAVU_OEM_DEBUG:-/oem/.debug}
WAIT=${DEJAVU_START_WAIT_S:-40}
mode=${1:-try}
phone=on
[ "$2" = "nophone" ] && phone=off

# Each check prints one line. needs() stops a try or keep; notes are for information only.
problems=0
ok() { echo "  ok    $1"; }
bad() { echo "  NO    $1"; problems=$((problems + 1)); }
note() { echo "  note  $1"; }

checks() {
    if [ "$(id -u)" = 0 ]; then ok "running as root"; else bad "not root: log in as root (Root Access on the printer)"; fi
    if command -v python3 >/dev/null 2>&1; then
        if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 7) else 1)'; then
            ok "python3 $(python3 -c 'import platform; print(platform.python_version())')"
        else
            bad "python3 is older than 3.7"
        fi
    else
        bad "no python3 on this printer"
    fi
    if [ -e /dev/fb0 ]; then ok "screen device /dev/fb0"; else bad "no /dev/fb0 screen device"; fi
    if [ -x /usr/bin/gui ]; then ok "Snapmaker's screen program /usr/bin/gui"; else bad "no /usr/bin/gui: not a U1 on its own firmware"; fi
    for other in helixscreen guppyscreen klipperscreen; do
        if pgrep -i "$other" >/dev/null 2>&1; then
            note "$other is running: Deja Vu1's screen goes on top of it, and off or remove gives it back"
        fi
    done
    if grep " /usr/bin/gui " /proc/mounts 2>/dev/null | grep -qv dejavu1; then
        note "another program already stands in for Snapmaker's screen: Deja Vu1 goes on top, off gives it back"
    fi
    if [ -f /home/lava/printer_data/config/moonraker.secrets ] || grep -qs "^\[authorization\]" /home/lava/printer_data/config/moonraker.conf; then
        note "Moonraker may ask for a key: if the screen says so, add \"moonraker_key\": \"<key>\" to /home/lava/printer_data/config/dejavu1/screen.json"
    fi
    if ls /dev/input/event* >/dev/null 2>&1; then ok "touch input found"; else note "no touch input found: the screen would show but not respond"; fi
    if [ -f "$DIR/onprinter/scripts/console-quiet.sh" ]; then
        words=$(sh "$DIR/onprinter/scripts/console-quiet.sh" check 2>/dev/null)
        [ -n "$words" ] && note "$words"
    fi
    where=$DIR
    while [ ! -d "$where" ] && [ "$where" != "/" ]; do where=$(dirname "$where"); done
    free_kb=$(df -Pk "$where" 2>/dev/null | awk 'NR>1 {v=$4} END {print v}')
    case "$free_kb" in
        ''|*[!0-9]*) note "couldn't read the free space" ;;
        *) if [ "$free_kb" -gt 51200 ]; then ok "$((free_kb / 1024)) MB free"; else bad "only $((free_kb / 1024)) MB free, 50 MB needed"; fi ;;
    esac
    if command -v python3 >/dev/null 2>&1 && python3 - <<'EOP' 2>/dev/null
import socket
s = socket.create_connection(("127.0.0.1", 7125), 3)
s.close()
EOP
    then ok "Moonraker answers on this printer"; else note "Moonraker didn't answer: the screen will show 'Looking for the printer'"; fi
}

where_now() {
    if grep -q " /usr/bin/gui " /proc/mounts 2>/dev/null; then
        if [ -s "$FLAG" ]; then
            echo "Right now: Snapmaker's screen, because $(head -n 1 "$FLAG")."
        else
            echo "Right now: Deja Vu1's screen."
        fi
    else
        echo "Right now: Snapmaker's screen."
    fi
    if stays; then echo "After a restart: Deja Vu1's screen."; else echo "After a restart: Snapmaker's screen."; fi
}

# A restart starts Deja Vu1 when the start-up file is in place and the printer keeps its own changes (/oem/.debug).
stays() { [ -x "$BOOT" ] && [ -e "$OEM" ]; }

# Puts the start-up file in place and says plainly if the printer would not keep it.
write_boot() {
    touch "$OEM" 2>/dev/null || note "couldn't create $OEM, so the printer may not keep the start-up file through a restart"
    cat > "$BOOT" <<EOS
#!/bin/sh
# Deja Vu1's screen after a restart. Remove this file (or run install.sh off or remove) for Snapmaker's screen.
case "\$1" in
    start) sh "$DIR/onprinter/scripts/console-quiet.sh" >/dev/null 2>&1; (sleep 20; sh "$DIR/onprinter/scripts/start.sh") >/tmp/dejavu1-boot.log 2>&1 & ;;
    stop) sh "$DIR/onprinter/scripts/stop.sh" ;;
esac
EOS
    chmod 755 "$BOOT"
    [ -f "$DIR/onprinter/scripts/console-quiet.sh" ] && sh "$DIR/onprinter/scripts/console-quiet.sh" >/dev/null 2>&1
    if stays; then
        echo "Checked: Deja Vu1 starts after every restart (start-up file in place, and the printer keeps it)."
    else
        echo "Not sure: the start-up file is in place but the printer may not keep it through a restart. Run this again after one restart to see."
    fi
}

# After a switch, wait for the screen's heartbeat. If it never comes, give the screen back and say why.
verify() {
    started=$(date +%s)
    while [ $(($(date +%s) - started)) -lt "$WAIT" ]; do
        beat=$(cat "$HEART" 2>/dev/null)
        case "$beat" in ''|*[!0-9]*) ;; *) if [ "$beat" -ge "$started" ]; then return 0; fi ;; esac
        if [ -s "$FLAG" ]; then break; fi
        sleep 2
    done
    echo "Deja Vu1's screen didn't start, so Snapmaker's screen is back. Nothing else changed."
    if [ -s "$FLAG" ]; then echo "Reason: $(head -n 1 "$FLAG")."; fi
    if [ -s "$LOG" ]; then
        echo "The last lines of the screen's log ($LOG):"
        tail -n 8 "$LOG" | sed 's/^/    /'
    fi
    rm -f "$BOOT"
    sh "$DIR/onprinter/scripts/stop.sh" >/dev/null 2>&1
    return 1
}

case "$mode" in
    check)
        echo "Checking this printer for Deja Vu1's screen:"
        checks
        where_now
        if [ "$problems" -eq 0 ]; then
            echo "This printer can run Deja Vu1's screen. Nothing was changed."
            exit 0
        fi
        echo "Fix the lines marked NO first. Nothing was changed."
        exit 1
        ;;
    try|keep)
        echo "  step  checks"
        checks >/tmp/dejavu1-check.txt 2>&1
        if [ "$problems" -ne 0 ]; then
            grep "^  NO" /tmp/dejavu1-check.txt
            echo "Nothing changed."
            exit 1
        fi
        if [ "$phone" = on ]; then touch "$DIR/phone-page.on"; else rm -f "$DIR/phone-page.on"; fi
        if [ "$mode" = keep ]; then write_boot; fi
        rm -f "$HEART"
        echo "  step  starting"
        sh "$DIR/onprinter/scripts/start.sh" || exit 1
        echo "  step  waiting"
        verify || exit 1
        echo "Checked: Deja Vu1's screen is drawing. Hold any corner of it for 8 seconds to get Snapmaker's screen back."
        where_now
        ;;
    stay)
        if [ ! -f "$DIR/onprinter/scripts/start.sh" ]; then echo "Deja Vu1's screen files are not on this printer, so there is nothing to start after a restart."; exit 1; fi
        if [ "$phone" = on ]; then touch "$DIR/phone-page.on"; fi
        write_boot
        where_now
        ;;
    leave)
        rm -f "$BOOT"          # the screen on show now stays; a restart brings Snapmaker's screen
        echo "Deja Vu1 no longer starts after a restart. The screen on show now is left alone."
        where_now
        ;;
    off)
        rm -f "$BOOT"          # first, so a restart brings Snapmaker's screen even if the rest is cut short
        sh "$DIR/onprinter/scripts/phone-page.sh" stop 2>/dev/null
        sh "$DIR/onprinter/scripts/stop.sh"
        echo "Snapmaker's screen stays on after restarts too. Deja Vu1's files are kept: 'install.sh try' brings it back."
        where_now
        ;;
    remove)
        rm -f "$BOOT"
        sh "$DIR/onprinter/scripts/phone-page.sh" stop 2>/dev/null
        sh "$DIR/onprinter/scripts/stop.sh"
        rm -rf "$DIR"
        echo "Deja Vu1 is off the printer. Its settings in /home/lava/printer_data/config/dejavu1 stay unless you delete them."
        ;;
    *)
        echo "install.sh check|try|keep|stay|leave|off|remove [nophone]"
        exit 2
        ;;
esac

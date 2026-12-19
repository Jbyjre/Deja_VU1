#!/bin/sh
# Keeps the printer on the network while Deja Vu1's screen stands in for Snapmaker's.
#
# On a U1, Snapmaker's screen program (/usr/bin/gui) does network jobs that nothing else on the printer does:
#   - it loads the Wi-Fi network saved on its screen (printer_data/gui/wpa_supplicant.conf) into the Wi-Fi service, so
#     after a restart, or after the service stops, Wi-Fi comes back only while it runs;
#   - with Root Access switched on, it starts the SSH service at start-up (S50dropbear only starts with --force on a
#     retail printer, and the screen program is what passes it).
# With Deja Vu1's screen in its place those jobs fall to this keeper. It never touches a link that works: it acts only
# when Wi-Fi has been down for a while, the Wi-Fi service is gone or SSH should be running and isn't. It also keeps the
# Wi-Fi chip's power saving off (a sleeping chip answers the computer late or not at all) and writes what it saw and
# did, in plain words, to Moonraker's logs folder, where Deja Vu1 on the computer and the printer's screen read it.
# It stops by itself once Snapmaker's screen is back (the flag file), because that program does these jobs again.
#
# Every path and program can be set from outside, so the tests run it with stand-ins. `--once` does one round.
FLAG=${DEJAVU_FLAG:-/tmp/dejavu1-use-stock}
PIDFILE=${DEJAVU_NET_PID:-/tmp/dejavu1-net.pid}
LOGS=${DEJAVU_LOGS:-/home/lava/printer_data/logs}
LOG=${DEJAVU_NET_LOG:-$LOGS/dejavu1-network.log}
STATE=${DEJAVU_NET_STATE:-/tmp/dejavu1-net.state}
IFACE=${DEJAVU_WIFI_IF:-wlan0}
SAVED=${DEJAVU_SAVED_WIFI:-/home/lava/printer_data/gui/wpa_supplicant.conf}
SYSTEM_CONF=${DEJAVU_SYSTEM_WIFI:-/etc/wpa_supplicant.conf}
GUI_CONFIG=${DEJAVU_GUI_CONFIG:-/home/lava/printer_data/config/gui_config.json}
DROPBEAR_INIT=${DEJAVU_DROPBEAR_INIT:-/etc/init.d/S50dropbear}
NETDIR=${DEJAVU_NET_SYS:-/sys/class/net}
WPA_CLI=${DEJAVU_WPA_CLI:-wpa_cli}
WPA_SUP=${DEJAVU_WPA_SUP:-wpa_supplicant}
IW=${DEJAVU_IW:-iw}
DHCPCD=${DEJAVU_DHCPCD:-dhcpcd}
IPCMD=${DEJAVU_IP:-ip}
DMESG=${DEJAVU_DMESG:-dmesg}
WPA_RUN=${DEJAVU_WPA_RUN:-/var/run/wpa_supplicant}
MEMINFO=${DEJAVU_MEMINFO:-/proc/meminfo}
CHECK=${DEJAVU_NET_CHECK_S:-15}
DOWN_NUDGE=${DEJAVU_DOWN_NUDGE_S:-30}       # Wi-Fi down this long: ask the service to reconnect
DOWN_RESTART=${DEJAVU_DOWN_RESTART_S:-75}   # still down: start the service again with the saved network
GONE_RESTART=${DEJAVU_GONE_RESTART_S:-20}   # the Wi-Fi service hasn't answered this long: start it again
NO_ADDRESS=${DEJAVU_NO_ADDRESS_S:-45}       # joined but no address this long: ask for one again
LOW_MEMORY_MB=${DEJAVU_LOW_MEMORY_MB:-60}
once=
[ "$1" = "--once" ] && once=1

say() {
    mkdir -p "$(dirname "$LOG")" 2>/dev/null
    echo "$(date '+%Y-%m-%d %H:%M:%S') $1" >> "$LOG" 2>/dev/null
    # The log is read over the network and kept short: about the last 300 lines.
    if [ "$(wc -c < "$LOG" 2>/dev/null || echo 0)" -gt 65536 ]; then
        tail -n 300 "$LOG" > "$LOG.tmp" 2>/dev/null && mv "$LOG.tmp" "$LOG"
    fi
}
have() { command -v "$1" >/dev/null 2>&1; }
running() {    # is a program with this name running? (read from /proc, so nothing depends on pidof)
    for p in /proc/[0-9]*; do
        [ "$(cat "$p/comm" 2>/dev/null)" = "$1" ] && return 0
    done
    return 1
}
pids_named() {
    for p in /proc/[0-9]*; do
        [ "$(cat "$p/comm" 2>/dev/null)" = "$1" ] && echo "${p#/proc/}"
    done
}
# Remembered between rounds in a small file, so a test's --once rounds and a long run behave the same.
get() { sed -n "s/^$1=//p" "$STATE" 2>/dev/null | tail -n 1; }
put() {
    { grep -v "^$1=" "$STATE" 2>/dev/null; echo "$1=$2"; } > "$STATE.tmp" 2>/dev/null && mv "$STATE.tmp" "$STATE"
}
num() { case "$1" in ''|*[!0-9-]*) echo "${2:-0}" ;; *) echo "$1" ;; esac; }

root_access_on() {    # the stock screen's own Root Access switch: "open_root" under "system", any nonzero number
    [ -f "$GUI_CONFIG" ] || return 1
    tr -d ' \t\r\n' < "$GUI_CONFIG" 2>/dev/null | grep -Eq '"open_root":(true|-?[0-9]*[1-9])'
}

keep_ssh() {
    root_access_on || return 0
    running dropbear && return 0
    [ -x "$DROPBEAR_INIT" ] || [ -f "$DROPBEAR_INIT" ] || return 0
    last=$(num "$(get ssh_try)")
    now=$(date +%s)
    [ $((now - last)) -lt 300 ] && return 0
    put ssh_try "$now"
    sh "$DROPBEAR_INIT" start --force >/dev/null 2>&1
    sleep 1
    if running dropbear; then
        say "Root Access is on, so SSH was started (Snapmaker's screen does this at start-up; Deja Vu1's screen is on instead)."
    else
        say "Root Access is on but SSH didn't start. Switching the printer off and on brings it back with Snapmaker's screen."
    fi
}

wifi_state() { "$WPA_CLI" -i "$IFACE" status 2>/dev/null | sed -n 's/^wpa_state=//p' | head -n 1; }
wifi_address() {
    a=$("$WPA_CLI" -i "$IFACE" status 2>/dev/null | sed -n 's/^ip_address=//p' | head -n 1)
    if [ -z "$a" ] && have "$IPCMD"; then
        a=$("$IPCMD" -4 addr show dev "$IFACE" 2>/dev/null | sed -n 's/.* inet \([0-9.]*\).*/\1/p' | head -n 1)
    fi
    echo "$a"
}

start_wifi_service() {    # $1 says why, for the log
    conf=$SYSTEM_CONF
    [ -s "$SAVED" ] && conf=$SAVED
    for p in $(pids_named wpa_supplicant); do kill "$p" 2>/dev/null; done
    sleep 1
    rm -f "$WPA_RUN/$IFACE" 2>/dev/null
    if have "$IPCMD"; then "$IPCMD" link set "$IFACE" up 2>/dev/null; elif have ifconfig; then ifconfig "$IFACE" up 2>/dev/null; fi
    if "$WPA_SUP" -B -i "$IFACE" -c "$conf" >/dev/null 2>&1; then
        if [ "$conf" = "$SAVED" ]; then
            say "$1, so the Wi-Fi service was started again with the network saved on the printer."
        else
            say "$1, so the Wi-Fi service was started again. No network is saved on the printer's own screen yet."
        fi
    else
        say "$1, and the Wi-Fi service wouldn't start again. Switching the printer off and on brings Wi-Fi back."
    fi
    put restarted "$(date +%s)"
}

keep_power_save_off() {
    have "$IW" || return 0
    if "$IW" dev "$IFACE" get power_save 2>/dev/null | grep -qi "on"; then
        if "$IW" dev "$IFACE" set power_save off 2>/dev/null; then
            say "Wi-Fi power saving was on and is now off, so the printer answers the computer without delay."
        fi
    fi
}

keep_wifi() {
    [ -d "$NETDIR/$IFACE" ] || return 0      # no Wi-Fi on this printer (a cable, or a test without one)
    if ! have "$WPA_CLI"; then
        [ -n "$(get no_cli)" ] || { say "This printer has no wpa_cli, so Deja Vu1 can't look after its Wi-Fi."; put no_cli 1; }
        return 0
    fi
    now=$(date +%s)
    state=$(wifi_state)
    if [ -z "$state" ]; then
        gone=$(num "$(get gone_since)" 0)
        [ "$gone" -eq 0 ] && { put gone_since "$now"; say "The Wi-Fi service stopped answering."; return 0; }
        last=$(num "$(get restarted)" 0)
        if [ $((now - gone)) -ge "$GONE_RESTART" ] && [ $((now - last)) -ge 120 ]; then
            start_wifi_service "The Wi-Fi service had stopped"
            put gone_since 0
        fi
        return 0
    fi
    put gone_since 0
    keep_power_save_off
    if [ "$state" = "COMPLETED" ]; then
        down=$(num "$(get down_since)" 0)
        if [ "$down" -ne 0 ]; then
            say "Wi-Fi is back after $((now - down)) s."
            put down_since 0
            put nudged 0
        fi
        address=$(wifi_address)
        if [ -z "$address" ]; then
            none=$(num "$(get no_address_since)" 0)
            if [ "$none" -eq 0 ]; then
                put no_address_since "$now"
            elif [ $((now - none)) -ge "$NO_ADDRESS" ] && have "$DHCPCD"; then
                "$DHCPCD" -n "$IFACE" >/dev/null 2>&1
                say "Wi-Fi was joined but the printer had no address for $((now - none)) s, so it asked the router for one again."
                put no_address_since "$now"
            fi
        else
            put no_address_since 0
            before=$(get address)
            if [ -n "$before" ] && [ "$before" != "$address" ]; then
                say "The printer's address changed from $before to $address. Deja Vu1 on the computer finds it again by itself."
            elif [ -z "$before" ]; then
                say "On Wi-Fi at $address."
            fi
            put address "$address"
        fi
        return 0
    fi
    # Joining, scanning or disconnected: give Wi-Fi time to come back by itself first.
    down=$(num "$(get down_since)" 0)
    if [ "$down" -eq 0 ]; then
        put down_since "$now"
        say "Wi-Fi dropped (the service says $state)."
        return 0
    fi
    gap=$((now - down))
    if [ "$gap" -ge "$DOWN_NUDGE" ] && [ "$(num "$(get nudged)" 0)" -eq 0 ]; then
        "$WPA_CLI" -i "$IFACE" reconnect >/dev/null 2>&1
        put nudged 1
        say "Wi-Fi has been down for $gap s, so it was asked to reconnect."
        return 0
    fi
    last=$(num "$(get restarted)" 0)
    # Backs off: at most once every two minutes, then every ten once it has tried a few times.
    tries=$(num "$(get tries)" 0)
    wait_s=120
    [ "$tries" -ge 3 ] && wait_s=600
    if [ "$gap" -ge "$DOWN_RESTART" ] && [ $((now - last)) -ge "$wait_s" ]; then
        put tries $((tries + 1))
        start_wifi_service "Wi-Fi has been down for $gap s"
    fi
}

watch_memory() {
    avail=$(sed -n 's/^MemAvailable: *\([0-9]*\) kB/\1/p' "$MEMINFO" 2>/dev/null)
    case "$avail" in ''|*[!0-9]*) return 0 ;; esac
    mb=$((avail / 1024))
    low=$(num "$(get low)" 0)
    if [ "$mb" -lt "$LOW_MEMORY_MB" ] && [ "$low" -eq 0 ]; then
        say "The printer is low on memory: $mb MB free. Moonraker may answer slowly until some is freed."
        put low 1
    elif [ "$mb" -ge $((LOW_MEMORY_MB + 40)) ] && [ "$low" -eq 1 ]; then
        say "The printer has memory to spare again: $mb MB free."
        put low 0
    fi
    have "$DMESG" || return 0
    kills=$("$DMESG" 2>/dev/null | grep -ci "out of memory\|oom-kill")
    before=$(num "$(get kills)" -1)
    if [ "$before" -ge 0 ] && [ "$kills" -gt "$before" ]; then
        who=$("$DMESG" 2>/dev/null | grep -i "killed process" | tail -n 1 | sed -n 's/.*(\([^)]*\)).*/\1/p')
        say "The printer ran out of memory and stopped a program${who:+ ($who)}."
    fi
    put kills "$kills"
}

if [ -z "$once" ]; then
    old=$(cat "$PIDFILE" 2>/dev/null)
    case "$old" in
        ''|*[!0-9]*) ;;
        *) if [ "$old" != "$$" ] && kill -0 "$old" 2>/dev/null && tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null | grep -q net-keeper; then
               exit 0
           fi ;;
    esac
    echo "$$" > "$PIDFILE"
    trap '[ "$(cat "$PIDFILE" 2>/dev/null)" = "$$" ] && rm -f "$PIDFILE"; exit 0' TERM INT HUP
    rm -f "$STATE"
    say "Deja Vu1's screen is on, so Deja Vu1 now looks after the printer's Wi-Fi and SSH."
fi

while :; do
    if [ -f "$FLAG" ]; then
        [ -z "$once" ] && say "Snapmaker's screen is back, and it looks after Wi-Fi and SSH again."
        [ "$(cat "$PIDFILE" 2>/dev/null)" = "$$" ] && rm -f "$PIDFILE"
        exit 0
    fi
    keep_wifi
    keep_ssh
    watch_memory
    [ -n "$once" ] && exit 0
    sleep "$CHECK"
done

#!/bin/sh
# Deja Vu1's dashboard served by the printer itself, for a phone or tablet on the same Wi-Fi: no computer needed.
# It runs at low priority so the print always comes first.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
PIDFILE=/tmp/dejavu1-phone.pid
case "$1" in
    start)
        if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
            exit 0
        fi
        mkdir -p /home/lava/printer_data/dejavu1-data
        cd "$DIR" || exit 1
        DEJAVU_ON_PRINTER=1 DEJAVU_NO_BROWSER=1 DEJAVU_WINDOW=none \
            DEJAVU_DATA_DIR=/home/lava/printer_data/dejavu1-data PORT=8000 \
            nohup nice -n 10 python3 backend/app.py >/tmp/dejavu1-phone.log 2>&1 &
        echo $! > "$PIDFILE"
        ;;
    stop)
        [ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" 2>/dev/null
        rm -f "$PIDFILE"
        ;;
    *)
        echo "phone-page.sh start|stop"
        exit 2
        ;;
esac

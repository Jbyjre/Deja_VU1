#!/bin/sh
# Switch the printer's screen to Deja Vu1 until the next restart (and start the phone page if it was installed).
# Run as root on the printer. Nothing on the printer's disk is changed: two bind mounts in memory, gone at restart.
DIR=${DEJAVU_DIR:-/userdata/dejavu1}
STOCK=/tmp/dejavu1-stock/gui    # named gui, so Snapmaker's screen keeps its usual process name

if [ ! -x /usr/bin/gui ]; then
    echo "There is no /usr/bin/gui, so this doesn't look like a Snapmaker U1 on its own firmware. Nothing changed."
    exit 1
fi
if ! grep -q " /usr/bin/gui " /proc/mounts; then
    mkdir -p /tmp/dejavu1-stock
    [ -e "$STOCK" ] || touch "$STOCK"
    mount --bind /usr/bin/gui "$STOCK" || { echo "Couldn't keep a way back to Snapmaker's screen. Nothing changed."; exit 1; }
    chmod 755 "$DIR/onprinter/scripts/gui-launcher.sh"
    if ! mount --bind "$DIR/onprinter/scripts/gui-launcher.sh" /usr/bin/gui; then
        umount "$STOCK"
        echo "Couldn't switch the screen. Nothing changed."
        exit 1
    fi
    mount -o remount,ro,bind /usr/bin/gui 2>/dev/null
fi
rm -f /tmp/dejavu1-use-stock /tmp/dejavu1-crashes
if [ -f "$DIR/phone-page.on" ]; then
    sh "$DIR/onprinter/scripts/phone-page.sh" start
fi
# The supervisor notices its screen program has stopped and starts it again: now Deja Vu1's.
killall gui 2>/dev/null || pkill -x gui 2>/dev/null
echo "Deja Vu1's screen is on until the printer restarts."

#!/bin/sh
# Runs on the printer, as root, from the folder the files were copied to (/userdata/dejavu1).
#   install.sh try      Deja Vu1's screen until the next restart (the default, and the safe first step)
#   install.sh keep     also after every restart (adds a start-up file; a firmware update removes it again)
#   install.sh remove   Snapmaker's screen back and every Deja Vu1 file on the printer removed
# Add "nophone" to leave out the phone page.
DIR=/userdata/dejavu1
mode=${1:-try}
phone=on
[ "$2" = "nophone" ] && phone=off

if [ "$(id -u)" != 0 ]; then
    echo "Run this as root (the printer's Root Access user)."
    exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "This printer has no python3, which Deja Vu1's screen needs. Nothing changed."
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 7) else 1)'; then
    echo "This printer's python3 is older than 3.7. Nothing changed."
    exit 1
fi
if [ ! -e /dev/fb0 ]; then
    echo "This printer shows no /dev/fb0 screen device, so Deja Vu1's screen can't draw. Nothing changed."
    exit 1
fi

case "$mode" in
    try|keep)
        if [ "$phone" = on ]; then touch "$DIR/phone-page.on"; else rm -f "$DIR/phone-page.on"; fi
        if [ "$mode" = keep ]; then
            touch /oem/.debug
            cat > /etc/init.d/S99dejavu1 <<'EOS'
#!/bin/sh
# Deja Vu1's screen after a restart. Remove this file (or run install.sh remove) for Snapmaker's screen.
case "$1" in
    start) (sleep 20; sh /userdata/dejavu1/onprinter/scripts/start.sh) >/tmp/dejavu1-boot.log 2>&1 & ;;
    stop) sh /userdata/dejavu1/onprinter/scripts/stop.sh ;;
esac
EOS
            chmod 755 /etc/init.d/S99dejavu1
        fi
        sh "$DIR/onprinter/scripts/start.sh"
        ;;
    remove)
        sh "$DIR/onprinter/scripts/phone-page.sh" stop
        sh "$DIR/onprinter/scripts/stop.sh"
        rm -f /etc/init.d/S99dejavu1
        rm -rf "$DIR"
        echo "Deja Vu1 is off the printer. Its settings in /home/lava/printer_data/config/dejavu1 stay unless you delete them."
        ;;
    *)
        echo "install.sh try|keep|remove [nophone]"
        exit 2
        ;;
esac

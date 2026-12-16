#!/bin/sh
# Give the screen back to Snapmaker right now. A restart does the same.
umount /usr/bin/gui 2>/dev/null
umount /tmp/dejavu1-stock/gui 2>/dev/null
pkill -f "python3 -m dvscreen" 2>/dev/null
killall gui 2>/dev/null || pkill -x gui 2>/dev/null
echo "Snapmaker's screen is back."

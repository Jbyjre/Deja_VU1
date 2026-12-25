#!/bin/bash
# What macOS does with a program that talks to the home network, by how it was started.
here=$(cd "$(dirname "$0")" && pwd); out=$PWD/out; mkdir -p "$out"; exec > >(tee "$out/log.txt") 2>&1
sw_vers; uname -m; whoami; csrutil status
ifconfig | grep -E '^[a-z]|inet ' | grep -B1 'inet '; netstat -rn -f inet | head -8; arp -a | head
gw=$(route -n get default | awk '/gateway/{print $2}')
echo "$gw 53" > "$out/target.txt"
for p in 53 80 22 7; do nc -z -G 2 -v "$gw" $p; done
defaults read /Library/Preferences/com.apple.network.local-network 2>&1 | head -5
codesign -dv /usr/bin/curl 2>&1 | head -3
export DEJAVU_OWN_PYTHON=1
PY=$(sh "$here/../../frontend/install.sh" --python); echo "python $PY"
codesign -dv --verbose=2 "$(readlink -f "$PY")" 2>&1 | head -12; dwarfdump --uuid "$(readlink -f "$PY")"; otool -L "$(readlink -f "$PY")" | head -5
otool -l "$(readlink -f "$PY")" | grep -A3 -E 'LC_BUILD_VERSION|LC_VERSION_MIN'
shot() { screencapture -x "$out/$1.png" || echo "no screenshot"; }
buttons() { osascript -e 'tell application "System Events" to get {name, name of every window, name of every button of every window} of (every process whose name contains "UserNotification" or name contains "Notification")' 2>&1 | head -5; }
allow() { osascript -e 'tell application "System Events" to tell process "UserNotificationCenter" to click button "Allow" of window 1' 2>&1 | head -3; }

plist() { cat <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>io.github.jbyjre.lab.$1</string><key>CFBundleName</key><string>Lab $1</string>
<key>CFBundleExecutable</key><string>$1</string><key>CFBundlePackageType</key><string>APPL</string><key>LSUIElement</key><true/>
<key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundleVersion</key><string>1</string>
<key>NSLocalNetworkUsageDescription</key><string>Deja Vu1 looks for your printer on your home network and shows what it is doing.</string>
</dict></plist>
P
}
apps=$HOME/Applications; mkdir -p "$apps"
bundle() { mkdir -p "$apps/$1.app/Contents/MacOS" "$apps/$1.app/Contents/Resources"; plist "$1" > "$apps/$1.app/Contents/Info.plist"; }
line() { echo "exec '$PY' '$here/probe.py' $1 $2 '$out' $3"; }

# a script as the app's program, as the icon is today
bundle script; { echo '#!/bin/sh'; line script 40 6; } > "$apps/script.app/Contents/MacOS/script"; chmod +x "$apps/script.app/Contents/MacOS/script"
# the same, signed on this Mac
cp -R "$apps/script.app" "$apps/signedscript.app"; mv "$apps/signedscript.app/Contents/MacOS/script" "$apps/signedscript.app/Contents/MacOS/signedscript"
plist signedscript > "$apps/signedscript.app/Contents/Info.plist"; { echo '#!/bin/sh'; line signedscript 40 6; } > "$apps/signedscript.app/Contents/MacOS/signedscript"
/usr/bin/codesign --force --sign - "$apps/signedscript.app"
# a small program that starts the script and leaves with it
for n in program stays; do
  bundle $n; clang -O2 -DNAME=$n -o "$apps/$n.app/Contents/MacOS/$n" "$here/launcher.c"
  wait_for=6; [ $n = stays ] && wait_for=45
  { echo '#!/bin/sh'; line $n 40 $wait_for; } > "$apps/$n.app/Contents/Resources/run"
  /usr/bin/codesign --force --sign - "$apps/$n.app"; dwarfdump --uuid "$apps/$n.app/Contents/MacOS/$n"
done
"$PY" "$here/probe.py" step 4 "$out"; echo "== step"; cat "$out/step.txt"
for n in script signedscript program stays; do
  echo "== $n"; open "$apps/$n.app"; sleep 5; shot $n-5s; buttons; sleep 7; shot $n-12s; allow; sleep 8; shot $n-20s; allow; sleep 22; cat "$out/$n.txt"
done
echo "== Terminal"; { echo '#!/bin/sh'; echo "'$PY' '$here/probe.py' terminal 45 '$out' 3"; } > "$out/t.command"; chmod +x "$out/t.command"
open -a Terminal "$out/t.command"; sleep 12; shot terminal-12s; echo "Terminal ends"; pkill -x Terminal; sleep 6; shot terminal-18s; buttons; sleep 6; allow; sleep 24; cat "$out/terminal.txt"
echo "== LaunchServices and the log"
log show --last 8m --style compact --predicate 'eventMessage CONTAINS[c] "local network"' 2>/dev/null | cut -c1-260 | sort -u -k5 | head -60
plutil -p /Library/Preferences/com.apple.networkextension.plist 2>/dev/null | grep -i -E 'lab\.|python|bundle' | head -20
rm -f "$out/t.command"

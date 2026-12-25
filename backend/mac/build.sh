#!/bin/sh
# Builds the Mac app from main.m, Info.plist and frontend/icon-512.png. Needs a
# Mac with Apple's developer tools. Run it after a change to one of those, and
# commit deja-vu1, deja-vu1.icns and CodeResources with it: a Mac asks again
# whether Deja Vu1 may use the network when the app changes, so it stays as it
# is from one release to the next.
set -e
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
app="$work/Deja Vu1.app/Contents"
mkdir -p "$app/MacOS" "$app/Resources" "$work/icon.iconset"

for size in 16 32 128 256 512; do
  sips -z $size $size ../../frontend/icon-512.png --out "$work/icon.iconset/icon_${size}x$size.png"
  if [ $size -lt 512 ]; then
    sips -z $((size * 2)) $((size * 2)) ../../frontend/icon-512.png \
      --out "$work/icon.iconset/icon_${size}x$size@2x.png"
  fi
done >/dev/null
iconutil -c icns -o "$app/Resources/deja-vu1.icns" "$work/icon.iconset"

clang -Os -Wall -Werror -fobjc-arc -framework Cocoa -arch x86_64 -mmacosx-version-min=10.15 \
  -o "$work/intel" main.m
clang -Os -Wall -Werror -fobjc-arc -framework Cocoa -arch arm64 -mmacosx-version-min=11.0 \
  -o "$work/apple" main.m
lipo -create -output "$app/MacOS/deja-vu1" "$work/intel" "$work/apple"
strip -x "$app/MacOS/deja-vu1"
cp Info.plist "$app/Info.plist"
codesign --force --sign - "$work/Deja Vu1.app"
codesign --verify --strict "$work/Deja Vu1.app"

cp "$app/MacOS/deja-vu1" "$app/Resources/deja-vu1.icns" "$app/_CodeSignature/CodeResources" .
ls -l deja-vu1 deja-vu1.icns CodeResources

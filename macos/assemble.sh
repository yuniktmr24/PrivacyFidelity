#!/bin/sh
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
B="$(cd "$1" && pwd)"
APP="$B/PrivacyFidelity.app"
test -x "$APP/Contents/Resources/Runtime/PFEngine"
cp "$SRC/Info.plist" "$APP/Contents/"
plutil -lint "$APP/Contents/Info.plist"
mkdir -p "$B/Mark.iconset"
swiftc -swift-version 5 -target arm64-apple-macosx14.0 -module-cache-path "$B/swift-cache" \
  "$SRC/Icon.swift" -o "$B/draw-mark"
"$B/draw-mark" "$B/Mark.iconset"
iconutil -c icns "$B/Mark.iconset" -o "$APP/Contents/Resources/PrivacyFidelity.icns"
swiftc -swift-version 5 -O -target arm64-apple-macosx14.0 -module-cache-path "$B/swift-cache" \
  "$SRC/main.swift" "$SRC/Web.swift" "$SRC/SmokeTest.swift" -o "$APP/Contents/MacOS/PrivacyFidelity"
# Local testing only. No certificate, Team ID, Apple submission or Gatekeeper override.
codesign --force --sign - --timestamp=none "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

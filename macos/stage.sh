#!/bin/sh
# Prepare local preview resources from the runtime produced by freeze.sh.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
B="$(cd "$1" && pwd)"
PW="$(cd "$2" && pwd)"
APP="$B/PrivacyFidelity.app/Contents"
RES="$APP/Resources"
test ! -e "$B/PrivacyFidelity.app"
test -x "$B/frozen/PFEngine/PFEngine"
test -x "$PW/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell"
test -x "$PW/ffmpeg-1011/ffmpeg-mac"
mkdir -p "$RES/Browsers" "$APP/MacOS"
mv "$B/frozen/PFEngine" "$RES/Runtime"
for folder in chromium_headless_shell-1208 ffmpeg-1011; do
    cp -cR "$PW/$folder" "$RES/Browsers/" || cp -R "$PW/$folder" "$RES/Browsers/"
done
"${PYTHON:-python3}" "$SRC/notices.py" "$RES"

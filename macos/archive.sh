#!/bin/sh
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
B="$(cd "$1" && pwd)"
mkdir -p "$2"
OUT="$(cd "$2" && pwd)"
NAME="PrivacyFidelity-0.7.0a2-macOS-arm64-LOCAL.zip"
test ! -e "$OUT/$NAME"
cmp "$SRC/Info.plist" "$B/PrivacyFidelity.app/Contents/Info.plist" || {
    echo "Version mismatch. Rebuild the local app before archiving." >&2
    exit 1
}
"${PYTHON:-python3}" "$SRC/audit.py" "$B/PrivacyFidelity.app"
cd "$B"
ditto -c -k --keepParent --norsrc PrivacyFidelity.app "$OUT/$NAME"
cd "$OUT"
unzip -tq "$NAME"
shasum -a 256 "$NAME" > "$NAME.sha256"
cat "$NAME.sha256"

#!/bin/sh
# Run only on a Mac with an active GUI session. The prompt-free check uses synthetic fixtures.
set -eu
APP="$(cd "$1" && pwd)"
TEST="$(mktemp -d "${TMPDIR:-/tmp}/PrivacyFidelity Window.XXXXXXXX")"
cd "$TEST"
codesign --verify --deep --strict "$APP"
env -i HOME="$TEST" PATH=/usr/bin:/bin TMPDIR="${TMPDIR:-/tmp/}" LANG=en_US.UTF-8 \
    "$APP/Contents/MacOS/PrivacyFidelity" --smoke-test > window.log 2>&1
cat window.log
grep -q '^PASS Native' window.log
url=$(awk '/^Workspace URL /{print $3}' window.log)
case "$url" in
    http://127.0.0.1:[0-9]*/?mode=lab) ;;
    *) exit 1 ;;
esac
sleep 2
if curl --noproxy '*' -so /dev/null --max-time 2 "$url"; then
    echo "FAIL Local service still running"
    exit 1
fi
echo "PASS Local service stopped after quit."

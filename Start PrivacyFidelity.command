#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
for interpreter in python3.12 python3.13 python3; do
    if command -v "$interpreter" >/dev/null 2>&1; then
        exec "$interpreter" install.py "$@"
    fi
done
echo "Please install Python 3.12 or 3.13 from python.org and try again."
exit 1

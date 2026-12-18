#!/bin/sh
# Build a directory-based runtime. Use a new, empty build folder.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SRC/.." && pwd)"
ROOT="${PF_SOURCE:-$ROOT}"
BUILD="$(cd "$1" && pwd)"
export PYINSTALLER_CONFIG_DIR="$BUILD/cache" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$ROOT/packages/core:${PYTHONPATH:-}"
cd "$BUILD"
"${PYTHON:-python3}" -m PyInstaller --log-level WARN --noupx --onedir --target-arch arm64 \
  --name PFEngine --distpath "$BUILD/frozen" --workpath "$BUILD/work" \
  --specpath "$BUILD" --collect-data privacyfidelity --collect-data publicsuffixlist \
  --collect-data certifi --hidden-import anyio._backends._asyncio \
  --exclude-module pytest --exclude-module tkinter --exclude-module IPython \
  --exclude-module mypy --exclude-module librt --exclude-module idlelib \
  --exclude-module PIL --exclude-module readline --exclude-module matplotlib \
  --exclude-module numpy --exclude-module setuptools --exclude-module pip \
  "$SRC/server.py"

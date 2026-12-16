#!/bin/sh
set -u
export WINEPREFIX="${WINEPREFIX:-/state/wine}"
mkdir -p /state
if [ ! -d "$WINEPREFIX/drive_c" ]; then
  echo "[lab-windows] initializing wine prefix in $WINEPREFIX" >&2
  xvfb-run -a wineboot -i >/dev/null 2>&1 || true
fi
exec sleep infinity

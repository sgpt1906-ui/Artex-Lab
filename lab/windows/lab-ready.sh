#!/bin/sh
set -e
for b in wine wine64 xvfb-run strace python3; do
  command -v "$b" >/dev/null 2>&1 || { echo "lab-windows missing $b" >&2; exit 1; }
done
python3 -c "import pefile, capstone, unicorn, yara; print('python-tools ok')"
echo "lab-windows ready"
exit 0

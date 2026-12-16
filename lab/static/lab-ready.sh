#!/bin/sh
set -e
missing=""
for b in jadx apktool analyzeHeadless radare2 yara capa floss python3 unzip file strings; do
  command -v "$b" >/dev/null 2>&1 || missing="$missing $b"
done
[ -z "$missing" ] || { echo "lab-static missing:$missing" >&2; exit 1; }
python3 -c "import pefile, lief, capstone, unicorn, yara; print('python-tools ok')"
exit 0

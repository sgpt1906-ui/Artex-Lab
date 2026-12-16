#!/bin/sh
set -e
export ANDROID_SDK_ROOT=/opt/android-sdk
export PATH="/opt/android-sdk/platform-tools:/opt/android-sdk/emulator:${PATH}"
[ -x /usr/local/bin/frida-server ] || { echo "frida-server missing" >&2; exit 1; }
command -v adb >/dev/null || { echo "adb missing" >&2; exit 1; }
devices="$(adb devices 2>/dev/null | awk 'NR>1 && $2=="device" {print $1}')"
[ -n "$devices" ] || { echo "no android emulator device yet" >&2; exit 1; }
boot="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')"
[ "$boot" = "1" ] || { echo "android emulator not booted" >&2; exit 1; }
command -v frida >/dev/null || { echo "frida client missing" >&2; exit 1; }
command -v mitmdump >/dev/null || { echo "mitmproxy missing" >&2; exit 1; }
echo "lab-android ready: $devices"
exit 0

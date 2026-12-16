#!/bin/sh
set -u
export ANDROID_SDK_ROOT=/opt/android-sdk
export ANDROID_HOME=/opt/android-sdk
export ANDROID_AVD_HOME="${ANDROID_AVD_HOME:-/state/avd}"
export PATH="/opt/android-sdk/cmdline-tools/latest/bin:/opt/android-sdk/platform-tools:/opt/android-sdk/emulator:${PATH}"
mkdir -p "$ANDROID_AVD_HOME"
if [ ! -d "$ANDROID_AVD_HOME/lab.avd" ]; then
  cp -a /opt/avd_template/. "$ANDROID_AVD_HOME/"
fi
adb start-server >/dev/null 2>&1 || true
echo "[lab-android] starting emulator" >&2
if [ -e /dev/kvm ]; then
  ACCEL="-accel on"
else
  ACCEL="-accel off -no-accel"
fi
exec emulator -avd lab -no-window -no-audio -no-boot-anim -gpu swiftshader_indirect -no-snapshot $ACCEL

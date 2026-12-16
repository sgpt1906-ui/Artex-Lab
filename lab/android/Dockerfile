FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
ENV PATH="/opt/venv/bin:${PATH}"
ENV ANDROID_HOME=/opt/android-sdk
ENV ANDROID_SDK_ROOT=/opt/android-sdk
ENV ANDROID_AVD_HOME=/state/avd
ENV PATH="/opt/android-sdk/cmdline-tools/latest/bin:/opt/android-sdk/platform-tools:/opt/android-sdk/emulator:${PATH}"
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl wget git unzip xz-utils zstd jq file \
    python3 python3-venv python3-pip openjdk-17-jdk-headless \
    libpulse0 libnss3 libx11-6 libxcomposite1 libxcursor1 libxi6 libxrandr2 \
    libgl1 libglu1-mesa libasound2t64 libsdl2-2.0-0 xvfb && rm -rf /var/lib/apt/lists/*
RUN set -eux; \
    mkdir -p "$ANDROID_HOME/cmdline-tools"; \
    curl -fsSL -o /tmp/cmdline-tools.zip https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip; \
    unzip -q /tmp/cmdline-tools.zip -d /tmp/ct; \
    mv /tmp/ct/cmdline-tools "$ANDROID_HOME/cmdline-tools/latest"; \
    rm -rf /tmp/ct /tmp/cmdline-tools.zip
RUN set -eux; \
    yes | sdkmanager --licenses >/dev/null || true; \
    sdkmanager "platform-tools" "emulator" "platforms;android-34" "system-images;android-34;google_apis;x86_64"; \
    echo "no" | avdmanager create avd -n lab -k "system-images;android-34;google_apis;x86_64" -d pixel_5 --force; \
    mkdir -p /opt/avd_template && cp -a "$HOME/.android/avd/." /opt/avd_template/
RUN set -eux; \
    url="$(python3 -c 'import json,urllib.request; d=json.load(urllib.request.urlopen("https://api.github.com/repos/frida/frida/releases/latest")); print(next(a["browser_download_url"] for a in d["assets"] if "frida-server" in a["name"] and "android-x86_64" in a["name"] and a["name"].endswith(".xz")))')"; \
    curl -fsSL -o /tmp/frida-server.xz "$url"; \
    xz -d -c /tmp/frida-server.xz > /usr/local/bin/frida-server; chmod +x /usr/local/bin/frida-server; rm /tmp/frida-server.xz
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir \
    frida-tools mitmproxy androguard pyaxmlparser pefile
COPY lab-start.sh lab-ready.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/lab-start /usr/local/bin/lab-ready
WORKDIR /session
ENTRYPOINT ["/usr/local/bin/lab-start"]

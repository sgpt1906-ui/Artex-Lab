FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
ENV PATH="/opt/venv/bin:${PATH}"
ENV WINEPREFIX=/state/wine
ENV WINEDEBUG=-all
RUN dpkg --add-architecture i386 && apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl wget unzip xz-utils zstd jq file python3 python3-venv python3-pip \
    wine wine64 wine32:i386 xvfb x11-utils xdotool imagemagick strace \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir \
    pefile capstone unicorn yara-python
RUN set -eux; \
    curl -fsSL -o /tmp/floss.zip https://github.com/mandiant/flare-floss/releases/download/v3.2.0/floss-v3.2.0-linux.zip; \
    unzip -q /tmp/floss.zip -d /tmp/floss; \
    f=$(find /tmp/floss -type f -name floss | head -1); install -m 0755 "$f" /usr/local/bin/floss; \
    rm -rf /tmp/floss /tmp/floss.zip; \
    curl -fsSL -o /tmp/capa.zip https://github.com/mandiant/capa/releases/download/v10.0.0/capa-v10.0.0-linux.zip; \
    unzip -q /tmp/capa.zip -d /usr/local/bin; chmod +x /usr/local/bin/capa; rm /tmp/capa.zip
COPY lab-start.sh /usr/local/bin/lab-start
COPY lab-ready.sh /usr/local/bin/lab-ready
RUN chmod +x /usr/local/bin/lab-start /usr/local/bin/lab-ready
WORKDIR /session
ENTRYPOINT ["/usr/local/bin/lab-start"]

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
    pefile capstone unicorn yara-python flare-capa flare-floss
COPY lab-start.sh lab-ready.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/lab-start /usr/local/bin/lab-ready
WORKDIR /session
ENTRYPOINT ["/usr/local/bin/lab-start"]

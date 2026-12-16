FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
ENV PATH="/opt/venv/bin:${PATH}"
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl wget git unzip zip xz-utils zstd jq file binutils \
    python3 python3-venv python3-pip openjdk-21-jdk-headless \
    radare2 binwalk yara upx-ucl p7zip-full cabextract build-essential pkg-config \
    libmagic1 strace ltrace && rm -rf /var/lib/apt/lists/*
RUN set -eux; \
    curl -fsSL -o /tmp/jadx.zip https://github.com/skylot/jadx/releases/download/v1.5.7/jadx-1.5.7.zip; \
    mkdir -p /opt/jadx && unzip -q /tmp/jadx.zip -d /opt/jadx && rm /tmp/jadx.zip; \
    printf '#!/bin/sh\nexec /opt/jadx/bin/jadx "$@"\n' > /usr/local/bin/jadx; \
    chmod +x /usr/local/bin/jadx
RUN set -eux; \
    curl -fsSL -o /opt/apktool.jar https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar; \
    printf '#!/bin/sh\nexec java -jar /opt/apktool.jar "$@"\n' > /usr/local/bin/apktool; \
    chmod +x /usr/local/bin/apktool
RUN set -eux; \
    curl -fsSL -o /tmp/ghidra.zip https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip; \
    unzip -q /tmp/ghidra.zip -d /opt && rm /tmp/ghidra.zip; \
    printf '#!/bin/sh\nexec /opt/ghidra_12.2_PUBLIC/support/analyzeHeadless "$@"\n' > /usr/local/bin/analyzeHeadless; \
    chmod +x /usr/local/bin/analyzeHeadless
RUN set -eux; \
    curl -fsSL -o /tmp/capa.zip https://github.com/mandiant/capa/releases/download/v10.0.0/capa-v10.0.0-linux.zip; \
    unzip -q /tmp/capa.zip -d /usr/local/bin && rm /tmp/capa.zip; \
    chmod +x /usr/local/bin/capa
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir \
    pefile lief capstone unicorn yara-python androguard pyaxmlparser
RUN set -eux; \
    curl -fsSL -o /tmp/floss.zip https://github.com/mandiant/flare-floss/releases/download/v3.2.0/floss-v3.2.0-linux.zip; \
    unzip -q /tmp/floss.zip -d /tmp/floss; \
    f=$(find /tmp/floss -type f -name floss | head -1); install -m 0755 "$f" /usr/local/bin/floss; \
    rm -rf /tmp/floss /tmp/floss.zip
COPY lab-ready.sh /usr/local/bin/lab-ready
RUN chmod +x /usr/local/bin/lab-ready && lab-ready
WORKDIR /session
CMD ["sleep", "infinity"]

# auditcore-runner: ephemerer GitHub-Actions-Runner mit gepinnten Prüfwerkzeugen.
# Basis: offizielles Runner-Image (MIT). `auditcore-runner image aktualisieren`
# setzt BASE auf den Digest des neuesten Runner-Release (Pflicht: ≥ v2.329.0,
# neue Releases binnen 30 Tagen). Werkzeuge und Lizenzen: THIRD_PARTY.md.
ARG BASE=ghcr.io/actions/actions-runner@sha256:e5496277be5d09bc968b3d64911b74e219ac4a3f2edce956a3ecf9271bea1ef4
ARG UV_IMAGE=ghcr.io/astral-sh/uv@sha256:04d046b13e60d6bcec73cbc5e1cad25d680dea90c8573340950a0ac2d1aef424
ARG RUST_IMAGE=rust:1.98.1-slim-bookworm@sha256:ff521445a372125ed4f76e1453a1f8098f2d05332d1601d30db1c1f62757e730
FROM ${UV_IMAGE} AS uv
FROM ${RUST_IMAGE} AS rust
RUN rustup component add clippy rustfmt \
 && rm -rf /usr/local/rustup/toolchains/1.98.1-x86_64-unknown-linux-gnu/share/doc \
           /usr/local/rustup/toolchains/1.98.1-x86_64-unknown-linux-gnu/share/man \
           /usr/local/rustup/toolchains/1.98.1-x86_64-unknown-linux-gnu/share/zsh \
           /usr/local/rustup/toolchains/1.98.1-x86_64-unknown-linux-gnu/etc/bash_completion.d
FROM ${BASE}

USER root

# Systembibliotheken, die Tests auf ubuntu-latest vorfinden: Compiler, PDF-/Bild-
# Renderer (Pango, Cairo), XML, Schriften und deutsche Locale.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      build-essential pkg-config git curl ca-certificates jq unzip zstd xz-utils ffmpeg \
      libffi-dev libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev liblzma-dev \
      libxml2 libxslt1.1 \
      libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
      libharfbuzz0b libjpeg-turbo8 libopenjp2-7 shared-mime-info \
      libgtk-3-dev libwebkit2gtk-4.1-dev libsoup-3.0-dev libxdo-dev wget file libmagic1t64 \
      libayatana-appindicator3-dev librsvg2-dev libdbus-1-dev \
      fonts-dejavu-core fonts-liberation fonts-noto-core fonts-noto-color-emoji locales \
 && sed -i 's/^# *de_DE.UTF-8/de_DE.UTF-8/' /etc/locale.gen \
 && sed -i 's/^# *en_US.UTF-8/en_US.UTF-8/' /etc/locale.gen \
 && locale-gen \
 && rm -rf /var/lib/apt/lists/*

# Datenbank für CI-Jobs ohne Docker und ohne sudo: PostgreSQL 16 mit TimescaleDB,
# PostGIS und pgvector, dazu Redis, poppler-utils und tesseract-ocr (mit deu). Start im Job mit `auditcore-pg start` (Cluster unter $RUNNER_TEMP).
# Versionen fest; PGDG führt alte Fassungen nur im Archiv, daher beide Quellen.
# Die Signaturschlüssel liegen im Paket und werden vor der Nutzung gegen ihren
# Fingerabdruck geprüft. Kein automatisch angelegter Cluster, kein Dienst.
# Eigene Schicht vor den Werkzeugen, damit Werkzeug-Updates sie nicht neu bauen.
# Die Quellen werden danach entfernt: Spätere Schichten (ghostscript, Playwright)
# lösen nur gegen Ubuntu auf und hängen nicht von PGDG oder packagecloud ab.
ARG PG_VERSION=16.15-1.pgdg24.04+2
ARG POSTGIS_VERSION=3.6.4+dfsg-2.pgdg24.04+1
# pgvector-Build 1+1: spätere Builds verlangen postgresql-16 > 16.16.
ARG PGVECTOR_VERSION=0.8.7-1.pgdg24.04+1
ARG TIMESCALEDB_VERSION=2.30.1~ubuntu24.04-1615
# Abhängigkeiten aus PGDG, die Ergebnisse beeinflussen (GEOS/PROJ für PostGIS,
# libpq für Clients) oder zur Clusterverwaltung gehören. Alle Fassungen bleiben
# im PGDG-Archiv abrufbar.
ARG GEOS_VERSION=3.15.1-1.pgdg24.04+1
ARG PROJ_VERSION=9.9.0-1.pgdg24.04+1
ARG LIBPQ_VERSION=19.0-2.pgdg24.04+1
ARG PG_COMMON_VERSION=297.pgdg24.04+1
COPY werkzeuge/pgdg-ACCC4CF8.asc werkzeuge/timescaledb-47F24417.asc /tmp/apt-schluessel/
RUN set -eu; \
 pruefe_schluessel() { \
   pubs="$(gpg --show-keys --with-colons "$1" | awk -F: '$1 == "pub"' | wc -l)"; \
   [ "$pubs" = 1 ] || { echo "Schlüssel $1: $pubs Primärschlüssel statt genau einem" >&2; exit 1; }; \
   fpr="$(gpg --show-keys --with-colons "$1" | awk -F: '$1 == "fpr" { print $10; exit }')"; \
   [ "$fpr" = "$2" ] || { echo "Schlüssel $1: Fingerabdruck $fpr statt $2" >&2; exit 1; }; \
   install -m 0644 "$1" "/usr/share/keyrings/$(basename "$1")"; \
 }; \
 pruefe_schluessel /tmp/apt-schluessel/pgdg-ACCC4CF8.asc B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8; \
 pruefe_schluessel /tmp/apt-schluessel/timescaledb-47F24417.asc 1005FB68604CE9B8F6879CF759F18EDF47F24417; \
 echo "deb [signed-by=/usr/share/keyrings/pgdg-ACCC4CF8.asc] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
   > /etc/apt/sources.list.d/pgdg.list; \
 echo "deb [signed-by=/usr/share/keyrings/pgdg-ACCC4CF8.asc] https://apt-archive.postgresql.org/pub/repos/apt noble-pgdg-archive main" \
   > /etc/apt/sources.list.d/pgdg-archive.list; \
 echo "deb [signed-by=/usr/share/keyrings/timescaledb-47F24417.asc] https://packagecloud.io/timescale/timescaledb/ubuntu/ noble main" \
   > /etc/apt/sources.list.d/timescaledb.list; \
 mkdir -p /etc/postgresql-common/createcluster.d; \
 echo 'create_main_cluster = false' > /etc/postgresql-common/createcluster.d/auditcore.conf; \
 apt-get update; \
 DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
   "postgresql-16=${PG_VERSION}" "postgresql-client-16=${PG_VERSION}" \
   "postgresql-16-postgis-3=${POSTGIS_VERSION}" "postgresql-16-postgis-3-scripts=${POSTGIS_VERSION}" \
   "postgresql-16-pgvector=${PGVECTOR_VERSION}" \
   "timescaledb-2-postgresql-16=${TIMESCALEDB_VERSION}" "timescaledb-2-loader-postgresql-16=${TIMESCALEDB_VERSION}" \
   "libgeos-c1t64=${GEOS_VERSION}" "libgeos3.15.1=${GEOS_VERSION}" \
   "libproj25=${PROJ_VERSION}" "proj-data=${PROJ_VERSION}" "libpq5=${LIBPQ_VERSION}" \
   "postgresql-common=${PG_COMMON_VERSION}" "postgresql-client-common=${PG_COMMON_VERSION}" \
   redis-server poppler-utils tesseract-ocr tesseract-ocr-deu; \
 apt-mark hold postgresql-16 postgresql-client-16 postgresql-16-postgis-3 postgresql-16-postgis-3-scripts \
   postgresql-16-pgvector timescaledb-2-postgresql-16 timescaledb-2-loader-postgresql-16 \
   libgeos-c1t64 libgeos3.15.1 libproj25 proj-data libpq5 postgresql-common postgresql-client-common >/dev/null; \
 test -z "$(ls -A /var/lib/postgresql/16 2>/dev/null)"; \
 rm -f /etc/apt/sources.list.d/pgdg.list /etc/apt/sources.list.d/pgdg-archive.list \
       /etc/apt/sources.list.d/timescaledb.list; \
 tesseract --list-langs 2>/dev/null | grep -qx deu; \
 rm -rf /var/lib/apt/lists/* /tmp/apt-schluessel

# ghostscript samt Abhängigkeiten (libgs*, jbig2dec, URW-Schriften; AGPL-3.0)
# als einzige AGPL-Ausnahme: unveränderte Ubuntu-Pakete,
# nur als eigener Prozess aufgerufen (PDF-Rendertests). Eigene Schicht, damit es
# sich ohne Folgen für die Datenbank entfernen lässt. Siehe THIRD_PARTY.md.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ghostscript \
 && rm -rf /var/lib/apt/lists/*

# Werkzeug-Pins: werkzeuge/binaer.json (Binärdateien mit SHA-256), requirements*.txt
# (Python, Dependabot pip), package.json + package-lock.json (Node, Dependabot npm).
COPY werkzeuge/ /tmp/werkzeuge/
# Lizenztexte und Quellverweise der Copyleft-Programme (Opengrep, codespell, axe-core, lightningcss).
COPY LICENSES/ /usr/share/doc/auditcore-runner/LICENSES/

# Binärdateien und Node, jede Datei gegen ihre SHA-256 geprüft (trivy nur so, siehe binaer.json).
RUN bash /tmp/werkzeuge/installieren.sh /tmp/werkzeuge/binaer.json \
 && install -m 0755 /tmp/werkzeuge/auditcore-pg /usr/local/bin/auditcore-pg

# uv (MIT/Apache-2.0) und die Python-Werkzeuge, je in eigener Umgebung, versionsgenau.
COPY --from=uv /uv /uvx /usr/local/bin/
COPY --from=rust /usr/local/cargo/bin/ /usr/local/bin/
COPY --from=rust /usr/local/rustup/ /opt/rustup/
ENV UV_TOOL_DIR=/opt/tools UV_TOOL_BIN_DIR=/usr/local/bin UV_PYTHON_INSTALL_DIR=/opt/python \
    RUSTUP_HOME=/opt/rustup \
    RUSTUP_TOOLCHAIN=1.98.1-x86_64-unknown-linux-gnu \
    CARGO_HOME=/home/runner/.cargo
RUN grep -vE '^[[:space:]]*(#|$)' /tmp/werkzeuge/requirements.txt | xargs -n1 uv tool install \
 && uv venv /opt/libcst \
 && uv pip install --python /opt/libcst/bin/python -r /tmp/werkzeuge/requirements-libcst.txt \
 && printf '#!/bin/sh\nexec /opt/libcst/bin/python -m libcst.tool "$@"\n' > /usr/local/bin/libcst-tool \
 && chmod 0755 /usr/local/bin/libcst-tool

# Node-Werkzeuge aus dem Lockfile; Playwright-Chromium mit Systemabhängigkeiten und
# festen Schriften (stabile Screenshots). Lighthouse CI nutzt denselben Browser.
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
# The CFT object path in Playwright differs from the official GCS object path.
RUN set -eu; \
 mkdir -p /opt/node-tools \
 && cp /tmp/werkzeuge/package.json /tmp/werkzeuge/package-lock.json /opt/node-tools/ \
 && cd /opt/node-tools && npm ci --no-audit --no-fund \
 && (python3 /tmp/werkzeuge/playwright_download_proxy.py >/dev/null 2>&1 & proxy_pid=$!; \
     trap 'kill "$proxy_pid" 2>/dev/null || true' EXIT; \
     ready=0; for attempt in $(seq 1 50); do \
       if python3 -c 'import socket; socket.create_connection(("127.0.0.1", 8765), timeout=0.2).close()' 2>/dev/null; then ready=1; break; fi; \
       sleep 0.1; \
     done; test "$ready" -eq 1; \
     PLAYWRIGHT_DOWNLOAD_HOST=http://127.0.0.1:8765 PLAYWRIGHT_CHROMIUM_DOWNLOAD_HOST=http://127.0.0.1:8765 ./node_modules/.bin/playwright install --with-deps chromium) \
 && ln -sf "$(ls -d /opt/ms-playwright/chromium-*/chrome-linux*/chrome | head -n1)" /usr/local/bin/chromium \
 && chmod -R a+rX /opt/ms-playwright /opt/node-tools \
 && rm -rf /var/lib/apt/lists/* /root/.npm /tmp/werkzeuge
ENV PATH=/opt/node-tools/node_modules/.bin:$PATH \
    CHROME_PATH=/usr/local/bin/chromium \
    NODE_PATH=/opt/node-tools/node_modules

# Verzeichnisse für Werkzeug- und Paket-Cache vorab anlegen, damit Docker neue
# benannte Volumes mit den Rechten des Runner-Nutzers initialisiert. Der
# Runner-Nutzer verliert sudo und docker. Das Basis-Image lässt /home/runner
# auf 0777; platformdirs ab 4.14 lehnt ein für andere beschreibbares Home ab
# (pip-audit: „/home/runner, writable by another user“).
RUN mkdir -p /home/runner/_work/_tool /home/runner/.cache/uv /home/runner/.npm /home/runner/.cargo /cache \
 && chown -R runner:runner /home/runner/_work /home/runner/.cache /home/runner/.npm \
 && chown -R runner:runner /home/runner/.cargo \
 && chown runner:runner /home/runner && chmod 0755 /home/runner \
 && chmod 1777 /cache \
 && gpasswd -d runner sudo && gpasswd -d runner docker \
 && rm -f /etc/sudoers.d/runner

USER runner
ENV RUNNER_TOOL_CACHE=/home/runner/_work/_tool \
    AGENT_TOOLSDIRECTORY=/home/runner/_work/_tool

LABEL org.opencontainers.image.title="auditcore-runner" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/janpow77/auditcore"

# Die JIT-Konfiguration kommt als eingebundene Datei (nicht in `docker inspect`);
# die Umgebungsvariable bleibt als Rückfall für ältere Supervisoren.
ENTRYPOINT ["/bin/bash", "-c", "if [ -r /run/auditcore/jit ]; then jit=\"$(cat /run/auditcore/jit)\"; else jit=\"$AUDITCORE_JIT_CONFIG\"; fi; unset AUDITCORE_JIT_CONFIG; exec /home/runner/run.sh --jitconfig \"$jit\""]

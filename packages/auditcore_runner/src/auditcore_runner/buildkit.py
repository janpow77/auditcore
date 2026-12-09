"""BuildKit-Dienst für Docker-Builds der Runner, ohne Docker-Socket im Runner-Container.

Ein rootless ``buildkitd`` läuft als eigener Container im Runner-Netz und nimmt
Builds per TCP mit gegenseitiger TLS-Prüfung (mTLS) an. Das Paket erzeugt dafür
eine eigene kleine CA, ein Server- und ein Client-Zertifikat:

``<config>/buildkit/ca``      CA-Schlüssel, bleibt auf dem Host (0700)
``<config>/buildkit/server``  ``ca.pem``, ``cert.pem``, ``key.pem`` für buildkitd (read-only eingehängt)
``<config>/buildkit/client``  ``ca.pem``, ``cert.pem``, ``key.pem`` für Runner mit dem BuildKit-Label

Die Ordner ``server`` und ``client`` werden als Ganzes eingehängt; Dateien darin
sind lesbar, damit die Container-Nutzer (andere UID als der Host-Nutzer) sie
lesen können. Den Zugriff auf dem Host schützt der Elternordner (0700), wie bei
der JIT-Datei. Ein erneuertes Paar (Schlüssel, Zertifikat, CA) liegt in einem
neuen Ordner ``paar-…``; der Symlink ``aktuell`` wird atomar umgestellt. Laufende
Runner sehen es beim nächsten Job, buildkitd nach einem Neustart.

``<config>/buildkit/dienst``  ``buildkitd.toml`` sowie ``passwd``, ``group``,
``subuid``, ``subgid`` für die eigene UID des Dienstes (read-only eingehängt)
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from .buildkit_certs import (
    DNS_LABEL as DNS_LABEL,
)
from .buildkit_certs import (
    base_dir as base_dir,
)
from .buildkit_certs import (
    ca_dir as ca_dir,
)
from .buildkit_certs import (
    certificates_ready as certificates_ready,
)
from .buildkit_certs import (
    client_dir as client_dir,
)
from .buildkit_certs import (
    ensure_certificates as ensure_certificates,
)
from .buildkit_certs import (
    ensure_dirs,
    locked,
)
from .buildkit_certs import (
    san_entries as san_entries,
)
from .buildkit_certs import (
    server_dir as server_dir,
)
from .buildkit_certs import (
    server_names as server_names,
)
from .buildkit_certs import (
    service_dir as service_dir,
)
from .profile import Profile

UNIT = "auditcore-runner-buildkit.service"
CONTAINER_CERTS = "/run/auditcore/buildkit"
SERVER_CERTS = "/certs"
CACHE_VOLUME = "auditcore-runner-buildkit"
CACHE_PATH = "/home/user/.local/share/buildkit"
CONFIG_PATH = "/etc/buildkit/buildkitd.toml"
# Pfade aus dem Abbild (HOME, TMPDIR, XDG_RUNTIME_DIR sind dort auf UID 1000 festgelegt).
IMAGE_TMP = "/home/user/.local/tmp"
IMAGE_RUNTIME = "/run/user/1000"
# Der Cache-GC lässt mindestens so viel Platz auf dem Datenträger frei (MB).
MIN_FREE_MB = 20_000
# Build-Verlauf: keine neuen Einträge, damit ein Repo Logs, Build-Argumente und
# Ergebnisse anderer Repos nicht über die History-API abrufen kann.
HISTORY_MAX_AGE_S = 3600
HISTORY_MAX_ENTRIES = 0
# Docker-Resolver im Netz-Namensraum des Dienstes: DNS der Build-Schritte läuft
# wie bei den Runnern über den Host und nicht direkt nach außen (Netzsperre).
DOCKER_DNS = "127.0.0.11"
SUBUID_COUNT = 65536
DOCKER_TIMEOUT = 120


def seccomp_profile() -> Path:
    """Docker-Standardprofil plus die Aufrufe, die rootless BuildKit braucht (statt ``unconfined``)."""
    return Path(str(files("auditcore_runner").joinpath("data/buildkit/seccomp.json")))


def buildkitd_toml(profile: Profile) -> str:
    """Konfiguration für buildkitd: mTLS, kein Build-Verlauf, Cache-GC, DNS über Docker.

    GC in MB: 10 % immer behalten, Datenträger nie unter 20 GB frei, Obergrenze ``cache_gb``.
    """
    buildkit = profile.buildkit
    maximum = buildkit.cache_gb * 1000
    return f"""# Erzeugt von auditcore-runner; Änderungen im Profil (buildkit), nicht hier.
[grpc]
  address = [ "tcp://0.0.0.0:{buildkit.port}" ]
  [grpc.tls]
    cert = "{SERVER_CERTS}/cert.pem"
    key = "{SERVER_CERTS}/key.pem"
    ca = "{SERVER_CERTS}/ca.pem"

[history]
  maxAge = {HISTORY_MAX_AGE_S}
  maxEntries = {HISTORY_MAX_ENTRIES}

[worker.oci]
  enabled = true
  gc = true
  reservedSpace = "{maximum // 10}MB"
  maxUsedSpace = "{maximum}MB"
  minFreeSpace = "{MIN_FREE_MB}MB"

[worker.containerd]
  enabled = false

[dns]
  nameservers = [ "{DOCKER_DNS}" ]
"""


def service_files(profile: Profile) -> dict[str, str]:
    """Dateien in ``dienst/``: Konfiguration und Kennungen für die eigene UID statt 1000.

    Der Nutzername bleibt ``user`` (HOME aus dem Abbild); newuidmap liest den
    Subuid-Bereich unter diesem Namen.
    """
    uid, subuid = profile.buildkit.uid, profile.buildkit.subuid
    return {
        "buildkitd.toml": buildkitd_toml(profile),
        "passwd": f"root:x:0:0:root:/root:/sbin/nologin\nuser:x:{uid}:{uid}::/home/user:/bin/sh\n",
        "group": f"root:x:0:root\nuser:x:{uid}:\n",
        "subuid": f"user:{subuid}:{SUBUID_COUNT}\n",
        "subgid": f"user:{subuid}:{SUBUID_COUNT}\n",
    }


def write_service_files(profile: Profile) -> None:
    with locked():
        ensure_dirs()
        for name, text in service_files(profile).items():
            target = service_dir() / name
            if target.is_file() and target.read_text(encoding="utf-8") == text:
                continue
            handle, temporary = tempfile.mkstemp(dir=service_dir(), prefix=f".{name}.")
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as stream:
                    stream.write(text)
                os.chmod(temporary, 0o644)
                os.replace(temporary, target)
            finally:
                Path(temporary).unlink(missing_ok=True)


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=DOCKER_TIMEOUT, check=False)


def _volume_helper(profile: Profile, *command: str, caps: tuple[str, ...] = ()) -> list[str]:
    """Kurzlebiger Root-Container ohne Netz, nur mit den genannten Rechten, auf dem Cache-Volume."""
    args = ["run", "--rm", "--user", "0", "--network", "none", "--cap-drop", "ALL"]
    for cap in caps:
        args += ["--cap-add", cap]
    args += ["--volume", f"{CACHE_VOLUME}:{CACHE_PATH}:nocopy", "--entrypoint", command[0]]
    return [*args, profile.buildkit.image_ref(), *command[1:]]


def prepare_volume(profile: Profile) -> bool:
    """Cache-Volume der eigenen UID geben; gehört es einer anderen (alter Stand, UID 1000), neu anlegen.

    Der Cache ist verzichtbar. ``nocopy``: Docker kopiert den Abbild-Inhalt (Eigentümer 1000)
    sonst bei jedem Einhängen eines leeren Volumes erneut hinein. Gibt zurück, ob neu angelegt wurde.
    """
    uid = profile.buildkit.uid
    owner = _docker(*_volume_helper(profile, "stat", "-c", "%u:%g", CACHE_PATH))
    if owner.returncode == 0 and owner.stdout.strip() == f"{uid}:{uid}":
        return False
    if owner.returncode != 0:
        # Volume fehlt nicht (Docker legt es beim Einhängen an), also ist das Abbild oder Docker das Problem.
        raise RuntimeError(f"Cache-Volume prüfen: {owner.stderr.strip()[:300]}")
    listing = _docker(*_volume_helper(profile, "ls", "-A", CACHE_PATH))
    if listing.returncode != 0:
        raise RuntimeError(f"Cache-Volume lesen: {listing.stderr.strip()[:300]}")
    if listing.stdout.strip():
        print(f"BuildKit-Cache gehört {owner.stdout.strip()}, nicht {uid}: Volume wird neu angelegt.", file=sys.stderr)
        removed = _docker("volume", "rm", CACHE_VOLUME)
        if removed.returncode != 0:
            raise RuntimeError(f"docker volume rm {CACHE_VOLUME}: {removed.stderr.strip()[:300]}")
    chown = _docker(*_volume_helper(profile, "chown", f"{uid}:{uid}", CACHE_PATH, caps=("CHOWN",)))
    if chown.returncode != 0:
        raise RuntimeError(f"Cache-Volume vorbereiten: {chown.stderr.strip()[:300]}")
    return True


def run_args(profile: Profile) -> list[str]:
    """``docker run`` für buildkitd (Vordergrund, von der systemd-Unit gehalten).

    Rootless BuildKit braucht User-Namespaces: SETUID/SETGID für newuidmap, ein
    seccomp-Profil, das ``unshare``/``mount``/``pivot_root``/``keyctl`` ohne
    CAP_SYS_ADMIN erlaubt (Docker-Standard sonst unverändert), ein AppArmor-Profil
    mit ``userns`` (Ubuntu: rootlesskit) und unmaskierte /proc-Pfade, damit jeder
    RUN-Schritt eine eigene PID-Namensraum-Sandbox bekommt (statt
    ``--oci-worker-no-process-sandbox``, bei dem Build-Schritte buildkitd sehen).
    Der Dienst läuft unter einer eigenen, auf dem Host unbenutzten UID mit eigenem
    Subuid-Bereich, nicht als 1000 (oft der Host-Nutzer mit Docker-Zugriff).
    Sonst bleiben alle Rechte entzogen; der Docker-Dienst des Hosts ist nicht erreichbar.
    """
    buildkit = profile.buildkit
    uid = buildkit.uid
    security = [f"seccomp={seccomp_profile()}", "systempaths=unconfined"]
    security.append(f"apparmor={buildkit.apparmor}" if buildkit.apparmor else "apparmor=unconfined")
    args = [
        "docker", "run", "--rm", "--init", "--name", buildkit.name,
        "--network", profile.network.name, "--ip", profile.buildkit_address(),
        "--user", f"{uid}:{uid}",
        "--cap-drop", "ALL", "--cap-add", "SETUID", "--cap-add", "SETGID",
    ]  # fmt: skip
    for option in security:
        args += ["--security-opt", option]
    files_dir = service_dir()
    args += [
        "--cpus", str(buildkit.cpus), "--memory", f"{buildkit.memory_gb}g", "--pids-limit", "8192",
        "--cpu-shares", "512",
        "--label", "auditcore-runner.dienst=buildkit",
        "--volume", f"{server_dir()}:{SERVER_CERTS}:ro",
        "--volume", f"{CACHE_VOLUME}:{CACHE_PATH}:nocopy",
        "--tmpfs", f"{IMAGE_TMP}:uid={uid},gid={uid},mode=0700",
        "--tmpfs", f"{IMAGE_RUNTIME}:uid={uid},gid={uid},mode=0700",
        "--volume", f"{files_dir / 'buildkitd.toml'}:{CONFIG_PATH}:ro",
    ]  # fmt: skip
    for name in ("passwd", "group", "subuid", "subgid"):
        args += ["--volume", f"{files_dir / name}:/etc/{name}:ro"]
    args += [buildkit.image_ref(), "--config", CONFIG_PATH]
    return args


def runner_env(profile: Profile) -> dict[str, str]:
    """Umgebung in Runner-Containern mit Zugang (Workflows verdrahten nichts hart)."""
    return {
        "AUDITCORE_BUILDKIT_ENDPOINT": profile.buildkit.endpoint,
        "AUDITCORE_BUILDKIT_CERTS": CONTAINER_CERTS,
    }


def runner_args(profile: Profile, runner_class: str) -> list[str]:
    """Zusätzliche ``docker run``-Argumente eines Runner-Containers dieser Klasse.

    Leer, wenn der Dienst aus ist oder die Klasse das Label nicht trägt. Fehlen
    die Client-Zertifikate, gibt es eine Ausnahme; der Supervisor startet den
    Runner dann ohne BuildKit-Zugang und meldet das.
    """
    if runner_class not in profile.buildkit_classes():
        return []
    if not all((client_dir() / f).is_file() for f in ("ca.pem", "cert.pem", "key.pem")):
        raise FileNotFoundError(f"Client-Zertifikate fehlen in {client_dir()} (auditcore-runner buildkit zertifikate)")
    args = ["--volume", f"{client_dir()}:{CONTAINER_CERTS}:ro", "--label", "auditcore-runner.buildkit=1"]
    for key, value in runner_env(profile).items():
        args += ["--env", f"{key}={value}"]
    return args

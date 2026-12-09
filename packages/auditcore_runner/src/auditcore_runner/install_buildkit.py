"""Installationsteile des BuildKit-Dienstes: Werte für die Netzsperre, Hinweise, Startreihenfolge."""

from __future__ import annotations

import contextlib
import grp
import pwd
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from .profile import Profile

BUILDKIT_SET = "auditcore-ci-buildkit"


def buildkit_firewall(profile: Profile) -> dict[str, str]:
    """Feste Adresse, Port und eigene Egress-Liste des BuildKit-Dienstes (leer, wenn aus)."""
    buildkit = profile.buildkit
    enabled = buildkit.enabled
    return {
        "buildkit_ip": profile.buildkit_address() if enabled else "",
        "buildkit_port": str(buildkit.port),
        "buildkit_ipset": BUILDKIT_SET,
        "buildkit_hosts": " ".join(shlex.quote(host) for host in buildkit.egress_hosts) if enabled else "",
    }


APPARMOR_DIR = Path("/etc/apparmor.d")
USERNS_RESTRICTION = Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns")
SUBUID_FILES = (Path("/etc/subuid"), Path("/etc/subgid"))


def host_id_conflicts(uid: int, subuid: int, paths: tuple[Path, ...] = SUBUID_FILES) -> list[str]:
    """UID des Dienstes oder sein Subuid-Bereich überschneidet Kennungen des Hosts."""
    found: list[str] = []
    with contextlib.suppress(KeyError):
        found.append(f"UID {uid} gehört auf dem Host {pwd.getpwuid(uid).pw_name}")
    with contextlib.suppress(KeyError):
        found.append(f"GID {uid} gehört auf dem Host der Gruppe {grp.getgrgid(uid).gr_name}")
    wanted = range(subuid, subuid + 65536)
    users = sorted({u.pw_name for u in pwd.getpwall() if u.pw_uid in wanted})
    groups = sorted({g.gr_name for g in grp.getgrall() if g.gr_gid in wanted})
    if users or groups:
        names = ", ".join(users + [f"Gruppe {g}" for g in groups])
        found.append(f"Bereich {wanted.start}–{wanted.stop - 1} enthält Kennungen des Hosts ({names})")
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            parts = line.strip().split(":")
            if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
                continue
            other = range(int(parts[1]), int(parts[1]) + int(parts[2]))
            if uid in other or (other.start < wanted.stop and wanted.start < other.stop):
                found.append(f"{path}: Bereich von {parts[0]} überschneidet UID/Subuid des Dienstes")
    return found


def buildkit_hints(profile: Profile, ip_range: Callable[[str], str | None], firewall_command: str) -> list[str]:
    """Einmalige Voraussetzungen und Hinweise zum BuildKit-Dienst (nur Anzeige)."""
    buildkit = profile.buildkit
    if not buildkit.enabled:
        return []
    found = [
        f"BuildKit: Workflows auf Runnern mit Label {buildkit.label} bauen über {buildkit.endpoint} "
        "(Muster: docs/buildkit.md); Push nach GHCR mit docker/login-action im Job"
    ]
    restricted = USERNS_RESTRICTION.is_file() and USERNS_RESTRICTION.read_text(encoding="utf-8").strip() == "1"
    if restricted and not buildkit.apparmor:
        found.append("BuildKit: User-Namespaces sind per AppArmor beschränkt; buildkit.apparmor setzen (rootlesskit)")
    elif restricted and not (APPARMOR_DIR / buildkit.apparmor).is_file():
        found.append(
            f"BuildKit: AppArmor-Profil {buildkit.apparmor} fehlt in {APPARMOR_DIR}; es braucht die Regel "
            "„userns,“ (Ubuntu liefert „rootlesskit“ mit)"
        )
    found += [f"BuildKit: {c}; buildkit.uid/subuid ändern" for c in host_id_conflicts(buildkit.uid, buildkit.subuid)]
    existing = ip_range(profile.network.name) if profile.network.enabled else None
    if existing is not None and existing != profile.dynamic_range():
        found.append(
            f"BuildKit: Netz {profile.network.name} vergibt Adressen aus {existing or 'dem ganzen Subnetz'}; "
            f"ein Runner kann {profile.buildkit_address()} vorher belegen. Netz neu anlegen (Runner stoppen, "
            f"`docker network rm {profile.network.name}`, erneut installieren), dann gilt {profile.dynamic_range()}"
        )
    if profile.network.enabled:
        found.append(
            "BuildKit: Regeln des Dienstes (Zugang der Runner, eigene Egress-Liste) gelten erst, "
            f"wenn die Netzsperre erneut mit root installiert ist: {firewall_command}"
        )
    return found


def buildkit_start(profile: Profile, prefix: str) -> list[tuple[str, str]]:
    """Units, die vor den Runnern starten (der erste Build-Job findet den Dienst vor).

    Kein Neustart: er bräche laufende Builds ab (nach Versionswechsel: systemctl --user restart …-buildkit).
    """
    if not profile.buildkit.enabled:
        return []
    return [
        (f"{prefix}-buildkit.service", "BuildKit"),
        (f"{prefix}-buildkit-zertifikate.timer", "BuildKit-Zertifikate erneuern"),
    ]


def buildkit_units(
    profile: Profile, values: dict[str, str], render: Callable[..., str], timer: str
) -> list[tuple[str, str]]:
    """Dienst-Unit und Erneuerung der Zertifikate (Name, Inhalt)."""
    prefix = "auditcore-runner"
    service = {**values, "container": profile.buildkit.name, "endpunkt": profile.buildkit.endpoint}
    return [
        (f"{prefix}-buildkit.service", render("buildkit.service", **service)),
        (f"{prefix}-buildkit-zertifikate.service", render("buildkit-zertifikate.service", **values)),
        (f"{prefix}-buildkit-zertifikate.timer", timer),
    ]


def network_ip_range(name: str) -> str | None:
    """Dynamischer Bereich eines vorhandenen Netzes (leer: ganzes Subnetz); ``None``: Netz fehlt."""
    command = ["docker", "network", "inspect", "-f", "{{range .IPAM.Config}}{{.IPRange}}{{end}}", name]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None

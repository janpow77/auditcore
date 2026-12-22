"""Paketgröße eines schon vorhandenen Runner-Netzes prüfen; Docker ändert sie nachträglich nicht."""

from __future__ import annotations

import subprocess
from collections.abc import Callable

from .profile import Profile

DOCKER_MTU = 1500


def network_mtu(name: str) -> int | None:
    """MTU eines vorhandenen Netzes; ``None``: Netz fehlt oder Docker antwortet nicht."""
    option = '{{index .Options "com.docker.network.driver.mtu"}}'
    try:
        result = subprocess.run(
            ["docker", "network", "inspect", "-f", option, name],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return int(value) if value.isdecimal() else DOCKER_MTU


def mtu_hints(profile: Profile, read: Callable[[str], int | None] | None = None) -> list[str]:
    """Hinweis, wenn ``netz.mtu`` wegen eines vorhandenen Netzes ohne Wirkung bleibt."""
    network = profile.network
    if not network.enabled or not network.mtu:
        return []
    current = (read or network_mtu)(network.name)
    if current is None or current == network.mtu:
        return []
    return [
        f"Netz {network.name} hat MTU {current}, das Profil verlangt {network.mtu}. Netz neu anlegen: Runner-Units "
        f"und BuildKit-Dienst stoppen, `docker network rm {network.name}`, erneut installieren"
    ]

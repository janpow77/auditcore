"""Systempakete der ersten APT-Schicht im Runner-Image."""

from __future__ import annotations

import re
from pathlib import Path

DOCKERFILE = (Path(__file__).parents[1] / "src" / "auditcore_runner" / "data" / "Dockerfile").read_text(
    encoding="utf-8"
)


def _systemschicht() -> tuple[str, set[str]]:
    """Return the first ``RUN apt-get`` layer and the packages it installs."""
    schicht = DOCKERFILE.split("\nRUN apt-get update", 1)[1].split("\n\n", 1)[0]
    treffer = re.search(r"--no-install-recommends(.*?)&&", schicht, re.DOTALL)
    assert treffer, "keine apt-get-install-Zeile in der Systemschicht"
    return schicht, set(treffer.group(1).replace("\\", " ").split())


def test_gtk4_buildabhaengigkeiten_in_der_systemschicht() -> None:
    _, pakete = _systemschicht()
    for paket in ("libgtk-4-dev", "libadwaita-1-dev", "libasound2-dev", "cmake", "pkg-config"):
        assert paket in pakete, paket


def test_systemschicht_raeumt_listen_auf() -> None:
    schicht, _ = _systemschicht()
    assert schicht.rstrip().endswith("rm -rf /var/lib/apt/lists/*")

"""Die Zusatzpakete müssen zusammen installierbar sein."""

import re
import tomllib
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[1]


def _pins(requirements: list[str]) -> dict[str, str]:
    found = (re.match(r"(auditcore_\w+)(?:\[.*?\])?==([\w.]+)", entry) for entry in requirements)
    return {match[1]: match[2] for match in found if match}


def test_funding_extra_fits_the_other_packages() -> None:
    project = tomllib.loads((PACKAGE / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pins = _pins(project["optional-dependencies"]["funding"])
    other = PACKAGE.parent / "auditcore_funding_sources" / "pyproject.toml"
    if not other.exists():
        pytest.skip("Nur im gemeinsamen Repository prüfbar.")
    sources = tomllib.loads(other.read_text(encoding="utf-8"))["project"]
    assert pins["auditcore_funding_sources"] == sources["version"]
    wanted = _pins(sources.get("dependencies", []))
    assert wanted and wanted.items() <= {**wanted, **pins}.items()

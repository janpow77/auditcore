"""Licenses of the programs in the runner image: permissive, or copyleft with text and source reference."""

from __future__ import annotations

import json
import re
from pathlib import Path

PACKAGE = Path(__file__).parents[1]
DATA = PACKAGE / "src" / "auditcore_runner" / "data"
PERMISSIVE = {
    "MIT",
    "ISC",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "0BSD",
    "MIT-0",
    "BlueOak-1.0.0",
    "CC0-1.0",
    "Python-2.0",
    "PSF-2.0",
    "(BSD-2-Clause OR MIT OR Apache-2.0)",
    "Apache-2.0 OR MIT",
    "(MIT OR CC0-1.0)",
}
# Separate programs under weak or strong copyleft: only with license text in LICENSES/.
COPYLEFT = {"opengrep": "LGPL-2.1", "codespell": "GPL-2.0", "axe-core": "MPL-2.0", "lightningcss": "MPL-2.0"}
REVIEWED = {"parse-cache-control": "BSD-3-Clause", "svg-tags": "MIT"}
FORBIDDEN = re.compile(r"\bAGPL|SSPL|BUSL|Commons Clause", re.IGNORECASE)


def _copyleft_key(name: str) -> str | None:
    base = name.rsplit("/", 1)[-1]
    return next((k for k in COPYLEFT if base == k or base.startswith(f"{k}-") or name == f"@{k}/playwright"), None)


def test_node_lockfile_licenses() -> None:
    lock = json.loads((DATA / "werkzeuge" / "package-lock.json").read_text(encoding="utf-8"))
    problems = []
    for path, entry in lock["packages"].items():
        if not path:
            continue
        name = path.rsplit("node_modules/", 1)[-1]
        license_ = entry.get("license") or REVIEWED.get(name, "UNBEKANNT")
        key = _copyleft_key(name)
        if license_ in PERMISSIVE or (key and license_ == COPYLEFT[key]):
            continue
        problems.append(f"{name}: {license_}")
    assert not problems


def test_binaries_and_copyleft_texts() -> None:
    pins = json.loads((DATA / "werkzeuge" / "binaer.json").read_text(encoding="utf-8"))["werkzeuge"]
    for entry in pins:
        license_ = entry["lizenz"]
        assert not FORBIDDEN.search(license_), entry["name"]
        assert license_ in PERMISSIVE or COPYLEFT.get(entry["name"]) == license_, entry["name"]
    sources = (DATA / "LICENSES" / "QUELLEN.md").read_text(encoding="utf-8")
    for name, license_ in COPYLEFT.items():
        text = DATA / "LICENSES" / f"{name}-{license_}.txt"
        assert text.is_file() and text.stat().st_size > 10_000, name
        assert text.name in sources and "tree/v" in sources


def test_third_party_lists_every_pinned_tool() -> None:
    notice = (PACKAGE / "THIRD_PARTY.md").read_text(encoding="utf-8")
    pins = json.loads((DATA / "werkzeuge" / "binaer.json").read_text(encoding="utf-8"))["werkzeuge"]
    names = [e["name"] for e in pins if e["name"] != "node"]
    for file in ("requirements.txt", "requirements-libcst.txt"):
        lines = (DATA / "werkzeuge" / file).read_text(encoding="utf-8").splitlines()
        names += [line.split("==")[0] for line in lines if "==" in line]
    names += list(json.loads((DATA / "werkzeuge" / "package.json").read_text(encoding="utf-8"))["dependencies"])
    missing = [n for n in names if n.lower() not in notice.lower()]
    assert not missing
    assert "GHSA-69fq-xp46-6x23" in notice and "Semgrep-Regeln" in notice


def test_notice_versions_match_the_pins() -> None:
    notice = (PACKAGE / "THIRD_PARTY.md").read_text(encoding="utf-8")
    sources = (DATA / "LICENSES" / "QUELLEN.md").read_text(encoding="utf-8")
    tools = DATA / "werkzeuge"
    pins = json.loads((tools / "package.json").read_text(encoding="utf-8"))["dependencies"]
    for file in ("requirements.txt", "requirements-libcst.txt"):
        lines = (tools / file).read_text(encoding="utf-8").splitlines()
        pins |= dict(line.split("==") for line in lines if "==" in line and not line.startswith("#"))
    rows = [[c.strip().replace("*", "") for c in z.split("|")] for z in notice.splitlines() if z.startswith("|")]
    for name, version in pins.items():
        listed = [r[2] for r in rows if name in re.split(r", | \(", r[1])]
        assert listed == [version], f"{name}: THIRD_PARTY.md {listed}, gepinnt {version}"
    lock = json.loads((tools / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    for name in ("axe-core", "lightningcss"):
        version = lock[f"node_modules/{name}"]["version"]
        row = next(z for z in sources.splitlines() if z.startswith(f"| {name} "))
        assert f"| {version} |" in row and f"/tree/v{version} |" in row, name
    assert f"mit axe-core {lock['node_modules/axe-core']['version']})" in notice
    assert f"zu Playwright {pins['@playwright/test']} " in notice


# APT packages installed by name in the Dockerfile → row in THIRD_PARTY.md that
# names the program and its license. New APT packages need a row and an entry here.
APT_PACKAGES = {
    "postgresql-16": ("PostgreSQL (Server und Client)", "PostgreSQL License"),
    "postgresql-client-16": ("PostgreSQL (Server und Client)", "PostgreSQL License"),
    "postgresql-16-postgis-3": ("PostGIS", "GPL-2.0-or-later"),
    "postgresql-16-postgis-3-scripts": ("PostGIS", "GPL-2.0-or-later"),
    "postgresql-16-pgvector": ("pgvector", "PostgreSQL License"),
    "timescaledb-2-postgresql-16": ("TimescaleDB", "Timescale License (TSL, keine OSI-Lizenz)"),
    "timescaledb-2-loader-postgresql-16": ("TimescaleDB", "Apache-2.0"),
    "libgeos-c1t64": ("GEOS, PROJ", "LGPL-2.1-or-later"),
    "libgeos3.15.1": ("GEOS, PROJ", "LGPL-2.1-or-later"),
    "libproj25": ("GEOS, PROJ", "MIT"),
    "proj-data": ("GEOS, PROJ", "MIT"),
    "libpq5": ("libpq5, postgresql-common", "PostgreSQL License"),
    "postgresql-common": ("libpq5, postgresql-common", "GPL-2.0-or-later"),
    "postgresql-client-common": ("libpq5, postgresql-common", "GPL-2.0-or-later"),
    "redis-server": ("Redis", "BSD-3-Clause"),
    "poppler-utils": ("poppler-utils", "GPL-2.0-or-later"),
    "tesseract-ocr": ("tesseract-ocr, tesseract-ocr-deu", "Apache-2.0"),
    "tesseract-ocr-deu": ("tesseract-ocr, tesseract-ocr-deu", "Apache-2.0"),
    "ghostscript": ("ghostscript", "AGPL-3.0-or-later"),
}


def _apt_db_packages() -> set[str]:
    dockerfile = (DATA / "Dockerfile").read_text(encoding="utf-8")
    start = dockerfile.index("ARG PG_VERSION=")
    end = dockerfile.index("COPY werkzeuge/ /tmp/werkzeuge/")
    names = set()
    for block in re.findall(
        r"apt-get install -y --no-install-recommends(.*?)(?:;|&&)", dockerfile[start:end], re.DOTALL
    ):
        for token in block.replace("\\", " ").split():
            names.add(token.strip('"').split("=", 1)[0])
    return names


def test_apt_packages_listed_in_notice() -> None:
    notice = (PACKAGE / "THIRD_PARTY.md").read_text(encoding="utf-8")
    installed = _apt_db_packages()
    assert installed == set(APT_PACKAGES), installed ^ set(APT_PACKAGES)
    for package, (program, license_) in APT_PACKAGES.items():
        row = next((z for z in notice.splitlines() if z.startswith("|") and program in z), None)
        assert row is not None, package
        assert license_ in row, package

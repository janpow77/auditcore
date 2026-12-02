"""Datenbank im Runner-Image: feste Versionen, geprüfte Schlüssel, Startskript."""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

DATA = Path(__file__).parents[1] / "src" / "auditcore_runner" / "data"
DOCKERFILE = (DATA / "Dockerfile").read_text(encoding="utf-8")
SKRIPT = DATA / "werkzeuge" / "auditcore-pg"
SCHLUESSEL = {
    "pgdg-ACCC4CF8.asc": "B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8",
    "timescaledb-47F24417.asc": "1005FB68604CE9B8F6879CF759F18EDF47F24417",
}
INITDB = Path("/usr/lib/postgresql/16/bin/initdb")


def test_datenbankpakete_sind_fest_gepinnt() -> None:
    for arg in (
        "PG_VERSION",
        "POSTGIS_VERSION",
        "PGVECTOR_VERSION",
        "TIMESCALEDB_VERSION",
        "GEOS_VERSION",
        "PROJ_VERSION",
        "LIBPQ_VERSION",
        "PG_COMMON_VERSION",
    ):
        assert re.search(rf"^ARG {arg}=\S+$", DOCKERFILE, re.MULTILINE), arg
    for paket, arg in (
        ("postgresql-16", "PG_VERSION"),
        ("postgresql-client-16", "PG_VERSION"),
        ("postgresql-16-postgis-3", "POSTGIS_VERSION"),
        ("postgresql-16-postgis-3-scripts", "POSTGIS_VERSION"),
        ("postgresql-16-pgvector", "PGVECTOR_VERSION"),
        ("timescaledb-2-postgresql-16", "TIMESCALEDB_VERSION"),
        ("timescaledb-2-loader-postgresql-16", "TIMESCALEDB_VERSION"),
        ("libgeos-c1t64", "GEOS_VERSION"),
        ("libgeos3.15.1", "GEOS_VERSION"),
        ("libproj25", "PROJ_VERSION"),
        ("proj-data", "PROJ_VERSION"),
        ("libpq5", "LIBPQ_VERSION"),
        ("postgresql-common", "PG_COMMON_VERSION"),
        ("postgresql-client-common", "PG_COMMON_VERSION"),
    ):
        assert f'"{paket}=${{{arg}}}"' in DOCKERFILE, paket
        assert re.search(rf"apt-mark hold [^;]*\b{re.escape(paket)}\b", DOCKERFILE, re.DOTALL), paket
    assert "create_main_cluster = false" in DOCKERFILE


def test_texterkennung_mit_deutschen_sprachdaten() -> None:
    # Projekte (regulierung) erkennen Text in Einsichtskopien; der Bau bricht ohne deu ab.
    assert "tesseract-ocr tesseract-ocr-deu" in DOCKERFILE
    assert "tesseract --list-langs 2>/dev/null | grep -qx deu" in DOCKERFILE


def test_paketquellen_werden_nach_der_installation_entfernt() -> None:
    # Spätere Schichten dürfen nicht gegen PGDG oder packagecloud auflösen.
    db_schicht, rest = DOCKERFILE.split("apt-mark hold", 1)[1].split("\nRUN ", 1)
    for liste in ("pgdg.list", "pgdg-archive.list", "timescaledb.list"):
        assert f"/etc/apt/sources.list.d/{liste}" in db_schicht, liste
        assert liste not in rest, liste


def test_schluessel_liegen_bei_und_werden_geprueft() -> None:
    for datei, fingerabdruck in SCHLUESSEL.items():
        assert (DATA / "werkzeuge" / datei).is_file(), datei
        assert f"/tmp/apt-schluessel/{datei} {fingerabdruck}" in DOCKERFILE, datei
        assert f"signed-by=/usr/share/keyrings/{datei}" in DOCKERFILE, datei
    # signed-by vertraut jedem Schlüssel der Datei: genau ein Primärschlüssel.
    assert '$1 == "pub"' in DOCKERFILE and '[ "$pubs" = 1 ]' in DOCKERFILE


@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg fehlt")
def test_schluessel_fingerabdruecke_stimmen() -> None:
    for datei, fingerabdruck in SCHLUESSEL.items():
        ausgabe = subprocess.run(
            ["gpg", "--show-keys", "--with-colons", str(DATA / "werkzeuge" / datei)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        zeilen = ausgabe.splitlines()
        assert sum(z.startswith("pub:") for z in zeilen) == 1, datei
        erster = next(z.split(":")[9] for z in zeilen if z.startswith("fpr:"))
        assert erster == fingerabdruck, datei


def test_ghostscript_ist_die_einzige_agpl_ausnahme() -> None:
    # Nur als eigene, entfernbare Schicht und in THIRD_PARTY.md ausgewiesen.
    assert "apt-get install -y --no-install-recommends ghostscript" in DOCKERFILE
    notice = (DATA.parents[2] / "THIRD_PARTY.md").read_text(encoding="utf-8")
    assert "einzige AGPL-Ausnahme" in notice
    for abhaengigkeit in ("libgs10", "libjbig2dec0", "fonts-urw-base35"):
        assert abhaengigkeit in notice, abhaengigkeit


def test_startskript_syntax_und_installation() -> None:
    subprocess.run(["bash", "-n", str(SKRIPT)], check=True)
    assert "install -m 0755 /tmp/werkzeuge/auditcore-pg /usr/local/bin/auditcore-pg" in DOCKERFILE


def test_startskript_lehnt_ungueltige_namen_ab(tmp_path: Path) -> None:
    ergebnis = subprocess.run(
        ["bash", str(SKRIPT), "start", "--dir", str(tmp_path), "--ohne-passwort", "--user", "x; drop"],
        capture_output=True,
        text=True,
    )
    assert ergebnis.returncode == 2
    assert "ungültiger Nutzername" in ergebnis.stderr
    assert not (tmp_path / "daten").exists()


def _skript(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(SKRIPT), *args], capture_output=True, text=True)


@pytest.mark.parametrize(
    ("args", "meldung"),
    [
        (["--password"], "--password braucht einen Wert"),
        (["--password", ""], "--password braucht einen Wert"),
        ([], "--ohne-passwort"),
        (["--password", "x", "--ohne-passwort"], "schließen sich aus"),
        (["--ohne-passwort", "--port", "0"], "ungültiger Port"),
        (["--ohne-passwort", "--port", "70000"], "ungültiger Port"),
        (["--ohne-passwort", "--redis-port", "65536"], "ungültiger Port"),
        (["--ohne-passwort", "--locale", "de_DE.UTF-8; x"], "ungültige Locale"),
        (["--ohne-passwort", "--dir", "/tmp/a'b"], "darf weder"),
        (["--ohne-passwort", "--dir", "/tmp/a,b"], "darf weder"),
        (["--ohne-passwort", "--dir", "/tmp/" + "ä" * 50], "zu lang"),
    ],
)
def test_startskript_prueft_argumente(tmp_path: Path, args: list[str], meldung: str) -> None:
    ergebnis = _skript("start", *args) if "--dir" in args else _skript("start", "--dir", str(tmp_path / "pg"), *args)
    assert ergebnis.returncode == 2, ergebnis.stderr
    assert meldung in ergebnis.stderr
    assert not (tmp_path / "pg").exists()


def test_startskript_macht_relatives_verzeichnis_absolut(tmp_path: Path) -> None:
    # Bytes statt Zeichen: 60 Umlaute sind 120 Byte, auch relativ angegeben.
    ergebnis = subprocess.run(
        ["bash", str(SKRIPT), "start", "--ohne-passwort", "--dir", "ö" * 60],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert ergebnis.returncode == 2
    assert f"{tmp_path}/" in ergebnis.stderr and "zu lang" in ergebnis.stderr


def test_startskript_stop_ohne_cluster_und_mit_veralteter_redis_pid(tmp_path: Path) -> None:
    (tmp_path / "redis.pid").write_text("999999999\n")
    ergebnis = _skript("stop", "--dir", str(tmp_path))
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not (tmp_path / "redis.pid").exists()


def _freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.skipif(not INITDB.exists() or shutil.which("psql") is None, reason="PostgreSQL 16 fehlt (nur im Image)")
def test_startskript_im_image(tmp_path: Path) -> None:
    port = _freier_port()
    pfad = tmp_path / "pg"
    subprocess.run(
        [
            "bash",
            str(SKRIPT),
            "start",
            "--dir",
            str(pfad),
            "--port",
            str(port),
            "--user",
            "app",
            "--password",
            "geheim",
            "--db",
            "app_test",
        ],
        check=True,
    )
    try:
        sql = (
            "CREATE EXTENSION timescaledb; CREATE EXTENSION postgis; CREATE EXTENSION postgis_topology; "
            "CREATE EXTENSION vector; CREATE EXTENSION pg_trgm; CREATE EXTENSION unaccent; "
            "SELECT string_agg(extname, ',' ORDER BY extname) FROM pg_extension;"
        )
        ausgabe = subprocess.run(
            ["psql", "-h", str(pfad), "-p", str(port), "-U", "app", "-d", "app_test", "-Atc", sql],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        assert {"timescaledb", "postgis", "postgis_topology", "vector", "pg_trgm", "unaccent"} <= set(
            ausgabe.strip().splitlines()[-1].split(",")
        )
    finally:
        subprocess.run(["bash", str(SKRIPT), "stop", "--dir", str(pfad)], check=True)

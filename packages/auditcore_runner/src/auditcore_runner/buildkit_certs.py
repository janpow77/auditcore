"""Zertifikate des BuildKit-Dienstes: eigene CA, Server- und Client-Paar (Aufbau: ``buildkit``)."""

from __future__ import annotations

import contextlib
import fcntl
import ipaddress
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

from .profile import Profile, config_dir

CA_DAYS = 3650
# Kurze Laufzeit begrenzt den Schaden eines abgeflossenen Schlüssels; der Timer
# erneuert wöchentlich, sobald weniger als 14 Tage übrig sind (also zweimal im Fenster).
LEAF_DAYS = 30
RENEW_SECONDS = 14 * 24 * 3600
OPENSSL_TIMEOUT = 60
DNS_LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


def base_dir() -> Path:
    return config_dir() / "buildkit"


def client_dir() -> Path:
    return base_dir() / "client"


def server_dir() -> Path:
    return base_dir() / "server"


def ca_dir() -> Path:
    return base_dir() / "ca"


def service_dir() -> Path:
    return base_dir() / "dienst"


def server_names(profile: Profile) -> tuple[str, str]:
    """Name und Adresse für das Server-Zertifikat, streng geprüft (sie landen in der openssl-Erweiterung)."""
    name, address = profile.buildkit.name, profile.buildkit_address()
    if not DNS_LABEL.fullmatch(name):
        raise ValueError(f"buildkit.name {name!r}: Hostname-Label erwartet")
    try:
        parsed = ipaddress.IPv4Address(address)
    except ValueError:
        raise ValueError(f"buildkit.adresse {address!r}: IPv4-Adresse erwartet") from None
    if str(parsed) != address:
        raise ValueError(f"buildkit.adresse {address!r}: kanonische Form erwartet")
    return name, address


@contextlib.contextmanager
def locked() -> Iterator[None]:
    """Nur ein Prozess erneuert gleichzeitig (Timer, ExecStartPre, Hand)."""
    base_dir().mkdir(parents=True, exist_ok=True)
    os.chmod(base_dir(), 0o700)
    with open(base_dir() / ".lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _openssl(*args: str) -> str:
    result = subprocess.run(["openssl", *args], capture_output=True, text=True, timeout=OPENSSL_TIMEOUT, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"openssl {args[0]}: {result.stderr.strip()[:300]}")
    return result.stdout


def _valid(cert: Path, seconds: int = RENEW_SECONDS) -> bool:
    """Zertifikat vorhanden und noch länger als ``seconds`` gültig."""
    if not cert.is_file():
        return False
    try:
        _openssl("x509", "-in", str(cert), "-noout", "-checkend", str(seconds))
    except RuntimeError:
        return False
    return True


def san_entries(text: str) -> set[str]:
    """Einträge aus ``openssl x509 -ext subjectAltName`` (Kopfzeile übersprungen)."""
    entries: set[str] = set()
    for line in text.splitlines():
        if line.strip() and not line.lstrip().startswith("X509v3"):
            entries.update(part.strip() for part in line.split(",") if part.strip())
    return entries


def _san_matches(cert: Path, name: str, address: str) -> bool:
    """Genau diese beiden Einträge, kein Teilstring-Vergleich (``buildkit`` ≠ ``buildkit2``)."""
    try:
        text = _openssl("x509", "-in", str(cert), "-noout", "-ext", "subjectAltName")
    except RuntimeError:
        return False
    return san_entries(text) == {f"DNS:{name}", f"IP Address:{address}"}


def _signed_by_ca(cert: Path) -> bool:
    try:
        _openssl("verify", "-CAfile", str(ca_dir() / "ca.pem"), str(cert))
    except RuntimeError:
        return False
    return True


def _new_key_and_csr(work: Path, stem: str, subject: str) -> tuple[Path, Path]:
    key, csr = work / f"{stem}-key.pem", work / f"{stem}.csr"
    _openssl(
        "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
        "-keyout", str(key), "-out", str(csr), "-subj", subject,
    )  # fmt: skip
    return key, csr


def _sign(work: Path, csr: Path, stem: str, extensions: str) -> Path:
    ext, cert = work / f"{stem}.ext", work / f"{stem}.pem"
    ext.write_text(extensions, encoding="utf-8")
    _openssl(
        "x509", "-req", "-in", str(csr), "-CA", str(ca_dir() / "ca.pem"), "-CAkey", str(ca_dir() / "ca-key.pem"),
        "-set_serial", "0x" + os.urandom(16).hex(), "-days", str(LEAF_DAYS), "-sha256",
        "-extfile", str(ext), "-out", str(cert),
    )  # fmt: skip
    return cert


def _install(source: Path, target: Path, mode: int) -> None:
    """Atomar ersetzen: Leser sehen nie eine halbe Datei, eingehängte Ordner die neue sofort.

    Eindeutiger Zwischenname im Zielordner (gleiches Dateisystem für ``os.replace``).
    """
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    temporary = Path(name)
    try:
        os.close(handle)
        shutil.copyfile(source, temporary)
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def ensure_dirs() -> None:
    base_dir().mkdir(parents=True, exist_ok=True)
    os.chmod(base_dir(), 0o700)
    ca_dir().mkdir(exist_ok=True)
    os.chmod(ca_dir(), 0o700)
    for directory in (server_dir(), client_dir(), service_dir()):
        directory.mkdir(exist_ok=True)
        # Durchsuchbar für die Container-Nutzer; der Elternordner (0700) schützt auf dem Host.
        # Enthält auch den Leaf-Schlüssel, den der jeweilige Container lesen muss
        # (Server: buildkitd UID 61000, Client: Runner-Jobs); der CA-Schlüssel bleibt in ca/ (0700).
        os.chmod(directory, 0o755)  # noqa: S103  # nosec B103


def _new_ca(work: Path) -> None:
    key, cert = work / "ca-key.pem", work / "ca.pem"
    _openssl(
        "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
        "-keyout", str(key), "-out", str(cert), "-days", str(CA_DAYS), "-sha256",
        "-subj", "/CN=auditcore-runner BuildKit CA",
        "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign",
    )  # fmt: skip
    _install(key, ca_dir() / "ca-key.pem", 0o600)
    _install(cert, ca_dir() / "ca.pem", 0o644)


PAIR_FILES = ("ca.pem", "cert.pem", "key.pem")
CURRENT = "aktuell"


def _replace_symlink(target: Path, link: str) -> None:
    """Symlink atomar setzen (neuer Link unter eindeutigem Namen, dann ``os.replace``)."""
    temporary = target.with_name(f".{target.name}.{os.urandom(6).hex()}")
    os.symlink(link, temporary)
    try:
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def _install_pair(files: dict[str, Path], target: Path) -> None:
    """Schlüssel, Zertifikat und CA gemeinsam atomar tauschen.

    Die Dateien liegen in einem neuen Ordner ``paar-…``; ``aktuell`` zeigt per
    Symlink darauf und wird mit einem einzigen ``os.replace`` umgestellt.
    ``cert.pem`` usw. sind relative Links ``aktuell/cert.pem``: Leser (auch im
    Container, der den Ordner eingehängt hat) sehen ein Paar als Ganzes umgestellt.
    Wer ``cert.pem`` und ``key.pem`` getrennt über den Pfad öffnet, hat zwischen
    beiden Öffnungen ein sehr kleines Fenster für ein gemischtes Paar. Den Ordner selbst zu tauschen
    ginge nicht, weil eingehängte Container am alten Ordner hängen blieben.
    """
    pair = Path(tempfile.mkdtemp(dir=target, prefix="paar-"))
    # Wie der eingehängte Ordner, enthält auch den Leaf-Schlüssel; auf dem Host schützt der Elternordner (0700).
    os.chmod(pair, 0o755)  # noqa: S103  # nosec B103
    for name, source in files.items():
        shutil.copyfile(source, pair / name)
        os.chmod(pair / name, 0o644)
    current = target / CURRENT
    previous = os.readlink(current) if current.is_symlink() else ""
    _replace_symlink(current, pair.name)
    for name in files:
        link = target / name
        if not link.is_symlink() or os.readlink(link) != f"{CURRENT}/{name}":
            _replace_symlink(link, f"{CURRENT}/{name}")
    # Vorheriges Paar behalten (ein Leser kann es gerade öffnen), ältere entfernen.
    for old in target.glob("paar-*"):
        if old.name not in {pair.name, previous}:
            shutil.rmtree(old, ignore_errors=True)


def _leaf(work: Path, stem: str, subject: str, extensions: str, target: Path) -> None:
    key, csr = _new_key_and_csr(work, stem, subject)
    cert = _sign(work, csr, stem, extensions)
    _install_pair({"ca.pem": ca_dir() / "ca.pem", "cert.pem": cert, "key.pem": key}, target)


def ensure_certificates(profile: Profile, renew: bool = False, renew_ca: bool = False) -> list[str]:
    """Fehlende, bald ablaufende oder nicht mehr passende Zertifikate (neu) erzeugen.

    Gibt zurück, was erneuert wurde (``ca``, ``server``, ``client``). Eine neue CA
    zieht neue Server- und Client-Zertifikate nach sich.
    """
    name, address = server_names(profile)
    with locked():
        return _ensure_locked(name, address, renew, renew_ca)


def _ensure_locked(name: str, address: str, renew: bool, renew_ca: bool) -> list[str]:
    ensure_dirs()
    done: list[str] = []
    with tempfile.TemporaryDirectory(prefix="buildkit-", dir=base_dir()) as temporary:
        work = Path(temporary)
        if renew_ca or not _valid(ca_dir() / "ca.pem") or not (ca_dir() / "ca-key.pem").is_file():
            _new_ca(work)
            done.append("ca")
        server, client = server_dir() / "cert.pem", client_dir() / "cert.pem"
        if (
            renew
            or "ca" in done
            or not _valid(server)
            or not _signed_by_ca(server)
            or not _san_matches(server, name, address)
        ):
            extensions = (
                f"subjectAltName=DNS:{name},IP:{address}\n"
                "extendedKeyUsage=serverAuth\nkeyUsage=critical,digitalSignature\nbasicConstraints=CA:FALSE\n"
            )
            _leaf(work, "server", f"/CN={name}", extensions, server_dir())
            done.append("server")
        if renew or "ca" in done or not _valid(client) or not _signed_by_ca(client):
            extensions = "extendedKeyUsage=clientAuth\nkeyUsage=critical,digitalSignature\nbasicConstraints=CA:FALSE\n"
            _leaf(work, "client", "/CN=auditcore-runner", extensions, client_dir())
            done.append("client")
    return done


def certificates_ready() -> bool:
    return all((d / f).is_file() for d in (server_dir(), client_dir()) for f in ("ca.pem", "cert.pem", "key.pem"))

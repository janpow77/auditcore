"""HTTP zur Firmendatenbank: verschlüsselt, begrenzt und ohne Zugangsdaten in Meldungen."""

import json
import re
import socket
import ssl
from contextlib import closing, suppress
from dataclasses import dataclass
from html import unescape
from http.client import (
    HTTPConnection,
    HTTPException,
    HTTPResponse,
    HTTPSConnection,
    InvalidURL,
)
from ipaddress import ip_address
from pathlib import Path
from threading import Event, Timer
from time import monotonic
from typing import NoReturn
from urllib.parse import unquote, urlsplit

from .model import SourceError
from .text import host_name, visible

_SECRET = re.compile(r"[!-~]{8,4096}")
_CHUNK = 64 * 1024
_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|([\"\\/]))")
# So oft ineinander maskiert wird ein Geheimnis noch erkannt.
_ROUNDS = 5
# Der Vertrag braucht weniger als zehn Ebenen, der Rest ist Reserve für Zusatzfelder.
_DEPTH = 50
_STATUS = {
    401: ("anmeldung_abgelehnt", "Die Firmendatenbank hat die Anmeldung abgelehnt."),
    403: ("anmeldung_abgelehnt", "Die Firmendatenbank erlaubt diesen Zugriff nicht."),
    404: ("falsche_adresse", "Unter der Adresse antwortet keine passende Firmendatenbank."),
    429: ("ausgelastet", "Die Firmendatenbank ist ausgelastet."),
}


class Secret:
    """Zugangsgeheimnis des Aufrufers. Es erscheint weder in Ausgaben noch in Dateien."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        if not isinstance(value, str) or not _SECRET.fullmatch(value):
            raise ValueError(
                "Das Geheimnis braucht 8 bis 4096 druckbare ASCII-Zeichen ohne Leerzeichen."
            )
        self._value = value

    def reveal(self) -> str:
        """Klartext, nur für den Anmeldekopf."""
        return self._value

    def __repr__(self) -> str:
        return "Secret(***)"

    def __reduce__(self) -> NoReturn:
        raise TypeError("Ein Geheimnis wird nicht gespeichert.")


def is_local(host: str) -> bool:
    """Zeigt der Name auf denselben Rechner?"""
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class _Address:
    """Ergebnis der einzigen Zerlegung; daraus entstehen Prüfung und Verbindung."""

    secure: bool
    host: str
    port: int
    path: str


def _address(text: str) -> _Address:
    # Die Adresse steht nie in der Meldung, sie könnte Zugangsdaten enthalten.
    try:
        parts = urlsplit(text)
        host, port = host_name(parts.hostname or ""), parts.port
    except ValueError:
        raise ValueError("Die Adresse der Firmendatenbank ist ungültig.") from None
    if not host or port == 0 or not text.isascii() or not text.isprintable() or " " in text:
        raise ValueError("Die Adresse der Firmendatenbank ist ungültig.")
    if "@" in parts.netloc or parts.query or parts.fragment:
        raise ValueError("Die Adresse darf keine Zugangsdaten und keine Parameter enthalten.")
    if parts.scheme != "https" and not (parts.scheme == "http" and is_local(host)):
        raise ValueError("Unverschlüsselt ist nur localhost erlaubt, sonst https verwenden.")
    secure = parts.scheme == "https"
    return _Address(secure, host, port or (443 if secure else 80), parts.path.rstrip("/"))


@dataclass(frozen=True)
class Connection:
    """Verbindung zu einer Firmendatenbank. Zeiten in Sekunden, ``total`` je Aufruf."""

    address: str
    secret: Secret | None = None
    # Eigene Zertifizierungsstelle als PEM-Datei; die Prüfung lässt sich nicht abschalten.
    ca_file: Path | None = None
    connect_timeout: float = 5.0
    read_timeout: float = 15.0
    total: float = 60.0
    max_bytes: int = 5_000_000
    page_size: int = 100
    max_pages: int = 100

    def __post_init__(self) -> None:
        host = _address(self.address).host
        if self.secret is None and not is_local(host):
            raise ValueError("Eine Firmendatenbank im Netz braucht ein Geheimnis zur Anmeldung.")
        limits = (self.connect_timeout, self.read_timeout, self.total, self.max_bytes)
        if not all(0 < value < float("inf") for value in limits) or self.max_pages < 1:
            raise ValueError("Zeit- und Mengengrenzen müssen positiv und endlich sein.")
        if not 1 <= self.page_size <= 1000:
            raise ValueError("Die Seitengröße liegt zwischen 1 und 1000.")

    @property
    def local(self) -> bool:
        """Läuft die Firmendatenbank auf demselben Rechner?"""
        return is_local(_address(self.address).host)


def _failure(exc: Exception) -> SourceError:
    if isinstance(exc, ssl.SSLCertVerificationError):
        return SourceError(
            "zertifikat_ungueltig", "Das Zertifikat der Firmendatenbank ist nicht gültig."
        )
    if isinstance(exc, TimeoutError):
        return SourceError("zeitgrenze", "Die Firmendatenbank antwortet nicht rechtzeitig.")
    if isinstance(exc, (InvalidURL, UnicodeError)):
        return SourceError("falsche_adresse", "Die Adresse der Firmendatenbank ist ungültig.")
    if isinstance(exc, HTTPException):
        return SourceError("abbruch", "Die Antwort der Firmendatenbank brach ab.")
    return SourceError("nicht_erreichbar", "Die Firmendatenbank ist nicht erreichbar.")


def _constant(text: str) -> NoReturn:
    raise ValueError(f"{text} ist kein JSON.")


def decode(raw: bytes) -> object:
    """Liest JSON in UTF-8. NaN, Unendlich und übertiefe Schachtelung sind ungültig."""
    try:
        return json.loads(raw.decode("utf-8"), parse_constant=_constant)
    except (ValueError, RecursionError):
        raise SourceError(
            "antwort_ungueltig", "Die Antwort der Firmendatenbank ist kein gültiges JSON."
        ) from None


def _texts(value: object) -> list[str]:
    """Alle Texte einer Antwort, ebenenweise gelesen; zu tiefe Schachtelung ist ungültig."""
    found, level = [], [value]
    for _ in range(_DEPTH):
        deeper: list[object] = []
        for entry in level:
            if isinstance(entry, dict):
                deeper += [*entry, *entry.values()]
            elif isinstance(entry, list):
                deeper += entry
            elif isinstance(entry, str):
                found.append(entry)
        if not deeper:
            return found
        level = deeper
    raise SourceError(
        "antwort_ungueltig", "Die Antwort der Firmendatenbank ist zu tief geschachtelt."
    )


def _unmasked(text: str) -> str:
    """Hebt eine Ebene Prozentkodierung, HTML- und JSON-Maskierung auf."""

    def plain(match: re.Match[str]) -> str:
        code, char = match.groups()
        return chr(int(code, 16)) if code else str(char)

    text = unescape(unquote(text) if "%" in text else text)
    return _ESCAPE.sub(plain, text) if "\\" in text else text


def _reveals(texts: list[str], secret: str) -> bool:
    """Enthält ein Text der gelesenen Antwort das Geheimnis, auch maskiert?"""
    for entry in texts:
        for _ in range(_ROUNDS):
            if secret in entry or secret in visible(entry):
                return True
            entry, before = _unmasked(entry), entry
            if entry == before:
                break
    return False


class Transport:
    """Einzelne Anfragen mit Zeit-, Größen- und Zertifikatsprüfung, ohne Weiterleitungen."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self._address = _address(connection.address)
        self._context = self._tls() if self._address.secure else None

    def _tls(self) -> ssl.SSLContext:
        path = self._connection.ca_file
        try:
            context = ssl.create_default_context(cafile=str(path) if path else None)
        except (OSError, ssl.SSLError):
            raise ValueError("Die Datei der Zertifizierungsstelle ist nicht lesbar.") from None
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return context

    def _open(self, timeout: float) -> HTTPConnection:
        host, port = self._address.host, self._address.port
        if self._context is None:
            return HTTPConnection(host, port, timeout=timeout)
        return HTTPSConnection(host, port, timeout=timeout, context=self._context)

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "Content-Type": "application/json; charset=utf-8",
        }
        if self._connection.secret is not None:
            headers["Authorization"] = f"Bearer {self._connection.secret.reveal()}"
        return headers

    def request(self, method: str, path: str, body: object, deadline: float) -> object:
        """Schickt eine Anfrage und liefert den JSON-Inhalt oder wirft SourceError."""
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise _failure(TimeoutError())
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        expired = Event()
        try:
            with closing(self._open(min(self._connection.connect_timeout, remaining))) as link:
                link.connect()
                raw = self._exchange(link, method, path, data, deadline, expired)
        except (OSError, HTTPException, UnicodeError, SourceError) as exc:
            # Der Wächter trennt die Verbindung; das sieht sonst wie ein Abbruch aus.
            if expired.is_set():
                raise _failure(TimeoutError()) from None
            raise (exc if isinstance(exc, SourceError) else _failure(exc)) from None
        if expired.is_set():
            raise _failure(TimeoutError())
        value, secret = decode(raw), self._connection.secret
        texts = _texts(value)
        if secret is not None and (
            secret.reveal().encode() in raw or _reveals(texts, secret.reveal())
        ):
            raise SourceError(
                "antwort_ungueltig", "Die Antwort der Firmendatenbank enthält Zugangsdaten."
            )
        return value

    def _exchange(
        self,
        link: HTTPConnection,
        method: str,
        path: str,
        data: bytes | None,
        deadline: float,
        expired: Event,
    ) -> bytes:
        """Tauscht Anfrage und Antwort aus; ein Wächter beendet auch tröpfelnde Antworten."""
        sock: socket.socket = link.sock

        def stop() -> None:
            expired.set()
            # Die Gegenseite kann schon geschlossen haben.
            with suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)

        sock.settimeout(self._connection.read_timeout)
        guard = Timer(max(0.0, deadline - monotonic()), stop)
        guard.daemon = True
        guard.start()
        try:
            link.request(method, self._address.path + path, body=data, headers=self._headers())
            with link.getresponse() as response:
                return self._read(response)
        finally:
            guard.cancel()

    def _read(self, response: HTTPResponse) -> bytes:
        if response.status != 200:
            raise SourceError(*_STATUS.get(response.status, self._unexpected(response.status)))
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise SourceError(
                "antwort_ungueltig", "Die Antwort der Firmendatenbank ist unerwartet gepackt."
            )
        limit = self._connection.max_bytes
        chunks, size = [], 0
        while chunk := response.read(min(_CHUNK, limit + 1 - size)):
            chunks.append(chunk)
            size += len(chunk)
            if size > limit:
                raise SourceError(
                    "antwort_zu_gross",
                    f"Die Antwort der Firmendatenbank überschreitet {limit} Byte.",
                )
        if response.length:
            raise SourceError("abbruch", "Die Antwort der Firmendatenbank brach ab.")
        return b"".join(chunks)

    @staticmethod
    def _unexpected(status: int) -> tuple[str, str]:
        if 300 <= status < 400:
            return "weiterleitung", "Die Firmendatenbank leitet um; Weiterleitungen sind gesperrt."
        return "serverfehler", f"Die Firmendatenbank meldet den Fehler {status}."

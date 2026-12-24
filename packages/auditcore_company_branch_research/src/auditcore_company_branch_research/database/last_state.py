"""Letzter vollständig gelesener Stand der Firmendatenbank, falls sie später ausfällt."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from .file import now
from .messages import Reply, read_reply
from .model import LocalDatabaseError, SourceError

# Verweigert die Firmendatenbank den Zugriff, gilt das auch für ihren letzten Stand.
REFUSED = ("anmeldung_abgelehnt",)


class StateStore(Protocol):
    """Ablage der Antworten je Anfrage; nur die jüngste vollständige bleibt."""

    def save_state(self, request: str, pages: Sequence[object], at: str) -> None:
        """Ersetzt den gespeicherten Stand dieser Anfrage."""

    def load_state(self, request: str) -> tuple[str, list[object]] | None:
        """Zeitpunkt und Seiten, None ohne gespeicherten Stand."""


@dataclass(frozen=True)
class Saved:
    """Gespeicherte Antwort mit dem Zeitpunkt des Abrufs."""

    at: str
    replies: tuple[Reply, ...]

    def text(self) -> str:
        """Satz für die Anzeige mit dem Datum des verwendeten Stands."""
        return (
            "Verwendet wird der letzte gespeicherte Stand der Firmendatenbank vom "
            f"{_day(self.replies[0].data_as_of)}, abgerufen am {_day(self.at)}."
        )


def _day(value: str) -> str:
    year, month, day = value[:10].split("-")
    return f"{day}.{month}.{year}"


class LastState:
    """Speichert vollständige Antworten und gibt sie bei einem Ausfall wieder heraus.

    ``store`` öffnet die lokale Datenbank erst bei Bedarf. Lässt sie sich nicht nutzen, läuft
    die Suche ohne letzten Stand weiter; ``failure`` nennt den Grund.
    """

    def __init__(self, store: Callable[[], StateStore]) -> None:
        self._store = store
        self.failure = ""

    def save(self, request: str, pages: Sequence[object]) -> None:
        try:
            self._store().save_state(request, pages, now())
        except LocalDatabaseError as exc:
            self.failure = exc.text

    def load(self, request: str, definition: str, cause: SourceError) -> Saved | None:
        if cause.code in REFUSED:
            return None
        try:
            found = self._store().load_state(request)
            if found is None:
                return None
            # Eine neuere Fassung des Bausteins prüft den alten Stand wie eine neue Antwort.
            return Saved(found[0], tuple(read_reply(page, definition) for page in found[1]))
        except SourceError:
            return None

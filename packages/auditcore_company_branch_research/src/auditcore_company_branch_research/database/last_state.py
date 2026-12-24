"""Letzter Stand der Firmendatenbank, falls sie später ausfällt."""

from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import local
from typing import Protocol

from .file import now
from .marks import Numbers
from .messages import Reply, read_reply
from .model import LocalDatabaseError, SourceError

# Verweigert die Firmendatenbank den Zugriff, gilt das auch für ihren letzten Stand.
REFUSED = ("anmeldung_abgelehnt",)
# So viele Tage nach dem Abruf verfällt ein gespeicherter Stand ohne andere Einstellung.
KEPT_DAYS = 90
_NONE = "Ein früherer Stand ist nicht gespeichert."


class StateStore(Protocol):
    """Ablage der Antworten je Anfrage; nur eine bleibt."""

    def save_state(self, request: str, pages: Sequence[object], at: str) -> None:
        """Ersetzt den gespeicherten Stand dieser Anfrage."""

    def load_state(self, request: str) -> tuple[str, list[object]] | None:
        """Zeitpunkt und Seiten, None ohne gespeicherten Stand."""

    def expire_states(self, before: str) -> Mapping[str, str]:
        """Löscht Stände, die vor ``before`` abgerufen wurden; nennt Anfrage und Zeitpunkt."""

    def state_numbers(self, stock: str) -> Numbers:
        """Alle gespeicherten Firmen und Belege dieses Bestands."""

    def forget_numbers(self, stock: str, gone: Numbers) -> None:
        """Entfernt gelöschte Firmen und Belege."""

    def confirm_numbers(self, stock: str, gone: Numbers, at: str, before: str) -> Numbers:
        """Merkt fraglich Gelöschtes; nennt, was schon vor ``before`` ebenso fehlte."""


@dataclass(frozen=True)
class Saved:
    """Gespeicherte Antwort mit dem Zeitpunkt des Abrufs."""

    at: str
    replies: tuple[Reply, ...]

    def text(self) -> str:
        """Satz für die Anzeige mit dem Datum des verwendeten Stands."""
        return (
            "Verwendet wird der letzte gespeicherte Stand der Firmendatenbank vom "
            f"{day(self.replies[0].data_as_of)}, abgerufen am {day(self.at)}."
        )


def day(value: str) -> str:
    year, month, day = value[:10].split("-")
    return f"{day}.{month}.{year}"


class _Notes(local):
    """Meldungen zum jüngsten Zugriff, je Faden getrennt."""

    # Satz für die Anzeige, warum zuletzt kein Stand zu finden war.
    absence = _NONE


class LastState:
    """Speichert Antworten und gibt sie bei einem Ausfall wieder heraus.

    ``store`` öffnet die lokale Datenbank erst bei Bedarf. Lässt sie sich nicht nutzen, läuft
    die Suche ohne letzten Stand weiter; ``save`` meldet das. ``days`` Tage nach dem Abruf ist
    ein Stand verfallen und wird gelöscht; 0 speichert keinen.
    """

    def __init__(self, store: Callable[[], StateStore], days: int = KEPT_DAYS) -> None:
        self._store = store
        self.days = days
        self._expired: dict[str, str] = {}
        self.notes = _Notes()

    def _limit(self) -> str:
        """Ältester noch gültiger Zeitpunkt, geschrieben wie file.now."""
        oldest = datetime.now(UTC) - timedelta(days=self.days)
        return oldest.isoformat(timespec="microseconds")

    def _open(self) -> StateStore:
        """Lokale Datenbank; löscht bei jedem Zugriff die inzwischen verfallenen Stände."""
        store = self._store()
        # Eine schreibgeschützte Datei behält Verfallenes; load gibt es trotzdem nicht heraus.
        with suppress(LocalDatabaseError):
            self._expired.update(store.expire_states(self._limit()))
        return store

    def save(self, request: str, pages: Sequence[object]) -> bool:
        """Falsch, wenn die lokale Datenbank den Stand nicht aufnimmt."""
        try:
            store = self._open()
            if self.days:
                store.save_state(request, pages, now())
        except LocalDatabaseError:
            return False
        return True

    def load(self, request: str, definition: str, cause: SourceError | None = None) -> Saved | None:
        self.notes.absence = _NONE
        if cause and cause.code in REFUSED:
            return None
        try:
            found = self._open().load_state(request)
            at = found[0] if found else self._expired.get(request, "")
            if at and at < self._limit():
                # Auch eine schreibgeschützte Datei gibt keinen verfallenen Stand heraus.
                self.notes.absence = (
                    f"Der am {day(at)} abgerufene Stand ist nach {self.days} Tagen verfallen."
                )
                return None
            if found is None:
                return None
            # Eine neuere Fassung des Bausteins prüft den alten Stand wie eine neue Antwort.
            return Saved(found[0], tuple(read_reply(page, definition) for page in found[1]))
        except (SourceError, ValueError):
            # ValueError: Der gespeicherte Text ist kein JSON mehr.
            return None

    def numbers(self, stock: str) -> Numbers:
        """Was gespeichert ist und inzwischen gelöscht sein kann."""
        return self._open().state_numbers(stock)

    def forget(self, stock: str, gone: Numbers) -> None:
        self._open().forget_numbers(stock, gone)

    def confirm(self, stock: str, gone: Numbers, seconds: float) -> Numbers:
        """Fraglich Gelöschtes, das ein mindestens ``seconds`` älterer Abgleich schon nannte."""
        oldest = datetime.now(UTC) - timedelta(seconds=seconds)
        before = oldest.isoformat(timespec="microseconds")
        return self._open().confirm_numbers(stock, gone, now(), before)

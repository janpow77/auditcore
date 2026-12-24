"""Führt die Seiten einer Antwort der Firmendatenbank zusammen."""

from collections.abc import Sequence
from contextlib import suppress
from dataclasses import replace
from typing import TypeVar

from .forget import Numbers
from .last_state import LastState
from .messages import Reply, invalid
from .model import DATABASE, Answer, Limitation, Origin, SourceError, Withheld

T = TypeVar("T")


class Pages:
    """Sammelt Seiten und hält fest, warum sie unvollständig sind."""

    def __init__(self, first: Reply, key: str = "", last_state: LastState | None = None) -> None:
        self.first = self.last = first
        self.limitations: dict[Limitation, None] = dict.fromkeys(first.limitations)
        self.cursors: set[str] = set()
        self.withheld: dict[Withheld, None] = {}
        self._key, self._last_state = key, last_state
        self._withdraw(first)

    def note(self, code: str, text: str) -> None:
        self.limitations[Limitation(code, text)] = None

    def add(self, reply: Reply) -> None:
        if reply.stock != self.first.stock:
            raise invalid("der Bestand wechselt zwischen zwei Seiten")
        if reply.data_as_of != self.first.data_as_of:
            self.note(
                "datenstand_gewechselt",
                "Der Datenstand der Firmendatenbank hat sich während des Abrufs geändert.",
            )
        self.limitations.update(dict.fromkeys(reply.limitations))
        self._withdraw(reply)
        self.last = reply

    def _withdraw(self, reply: Reply) -> None:
        """Merkt untersagte Einträge; auch frühere Antworten verlieren ihre Belege."""
        named = (replace(entry, key=entry.key or self._key) for entry in reply.withheld)
        # Nur ein Schlüssel hieße: ganze Firma. Das meldet allein der Abgleich.
        found = [entry for entry in named if entry.key and (entry.source or entry.references)]
        self.withheld.update(dict.fromkeys(found))
        records = frozenset(entry.record for entry in found if entry.record)
        if records and self._last_state:
            # Eine nicht nutzbare lokale Datei meldet schon das Speichern der Antwort.
            with suppress(SourceError):
                self._last_state.forget(reply.stock, Numbers(records=records))

    def answer(self, data: T) -> Answer[T]:
        origin = Origin(DATABASE, self.first.stock, self.first.data_as_of)
        return Answer(data, (origin,), tuple(self.limitations), withheld=tuple(self.withheld))

    def next(self) -> str:
        """Marke der nächsten Seite; eine Wiederholung wäre eine Endlosschleife."""
        cursor = self.last.cursor
        if cursor in self.cursors:
            raise invalid("dieselbe Seite kommt mehrfach")
        if cursor:
            self.cursors.add(cursor)
        return cursor


def gathered(replies: Sequence[Reply]) -> Pages:
    """Gespeicherte Seiten mit allen Einschränkungen, die auch beim Abruf galten."""
    pages = Pages(replies[0])
    for reply in replies[1:]:
        pages.add(reply)
    return pages

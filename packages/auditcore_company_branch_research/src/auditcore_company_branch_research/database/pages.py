"""Führt die Seiten einer Antwort der Firmendatenbank zusammen."""

from collections import Counter
from collections.abc import Iterable, Sequence
from typing import TypeVar

from .marks import Numbers
from .messages import STANDING, Reply, invalid
from .model import DATABASE, Answer, Limitation, Origin

T = TypeVar("T")


class Pages:
    """Sammelt Seiten und hält fest, warum sie unvollständig sind."""

    def __init__(self, first: Reply) -> None:
        self.first = self.last = first
        self.limitations: dict[Limitation, None] = dict.fromkeys(first.limitations)
        self.cursors: set[str] = set()
        self.shown, self.forbidden = first.shown, first.forbidden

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
        self.shown |= reply.shown
        self.forbidden |= reply.forbidden
        self.last = reply

    def withdrawn(self, gone: Numbers) -> Numbers:
        """Zu Löschendes und Untersagtes, ohne alles, was dieselbe Antwort selbst ausgibt."""
        return (gone | self.forbidden) - self.shown

    def answer(self, data: T) -> Answer[T]:
        origin = Origin(DATABASE, self.first.stock, self.first.data_as_of)
        return Answer(data, (origin,), tuple(self.limitations))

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


def reduced(limitations: Iterable[Limitation]) -> Counter[str]:
    """Codes, die eine Antwort mindern; dauerhafte Regeln der Gegenstelle zählen nicht.

    Der Wortlaut bleibt außen vor, sonst wäre „3 Tage alt“ jeden Tag ein neuer Hinweis.
    """
    return Counter(e.code for e in limitations if e.reduces and e.code not in STANDING)

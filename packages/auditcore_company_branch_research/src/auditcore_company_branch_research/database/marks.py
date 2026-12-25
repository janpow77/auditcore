"""Kennungen von Firmen und Belegen, wie sie Antworten und gespeicherte Stände nennen."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .contract import ContractError, check

SEARCHES = ("suche", "branchensuche")


@dataclass(frozen=True)
class Numbers:
    """Kennungen von Firmen und Belegen eines Bestands."""

    firms: frozenset[str] = frozenset()
    records: frozenset[str] = frozenset()
    # Firma, Quelle und ob die Angabe eine Belegkennung trägt. Geht nie hinaus.
    sources: frozenset[tuple[str, str, bool]] = frozenset()

    def __or__(self, other: "Numbers") -> "Numbers":
        return Numbers(
            self.firms | other.firms, self.records | other.records, self.sources | other.sources
        )

    def __sub__(self, other: "Numbers") -> "Numbers":
        return Numbers(
            self.firms - other.firms, self.records - other.records, self.sources - other.sources
        )

    def __and__(self, other: "Numbers") -> "Numbers":
        return self - (self - other)

    def __bool__(self) -> bool:
        return bool(self.firms or self.records or self.sources)


def mark(value: object) -> str:
    """Kennung nach dem Vertrag oder leer; ein Name mit Leerzeichen ist keine."""
    try:
        check("kennung", value)
    except ContractError:
        return ""
    return str(value)


def firms_of(entry: Mapping[str, object], firm: str = "") -> set[str]:
    """Kennungen der Firmen eines Eintrags; in einer Belegliste die angefragte Firma."""
    others = entry.get("weitere_ids")
    numbers = [firm] if firm else [entry.get("id"), *(others if isinstance(others, list) else ())]
    return set(map(mark, numbers)) - {""}


def record_of(name: str, entry: Mapping[str, object]) -> str:
    return mark(entry.get("id" if name == "belege" else "beleg_id"))


def sources_of(
    name: str, entry: Mapping[str, object], firm: str = ""
) -> set[tuple[str, str, bool]]:
    source = entry.get("quelle")
    if not isinstance(source, str) or not source:
        return set()
    known = bool(record_of(name, entry))
    return {(number, source, known) for number in firms_of(entry, firm)}


def mentioned(name: str, firm: str, entries: Iterable[Mapping[str, object]]) -> Numbers:
    """Alles, was diese Einträge einer Antwort ausgeben."""
    firms: set[str] = set()
    records: set[str] = set()
    sources: set[tuple[str, str, bool]] = set()
    for entry in entries:
        firms |= firms_of(entry, firm)
        records.add(record_of(name, entry))
        sources |= sources_of(name, entry, firm)
    return Numbers(frozenset(firms), frozenset(records - {""}), frozenset(sources))


def forbidden(name: str, firm: str, entries: Iterable[Mapping[str, object]]) -> Numbers:
    """Was untersagte Einträge zurückziehen: ihren Beleg, ohne Kennung die Quelle der Firma."""
    records: set[str] = set()
    sources: set[tuple[str, str, bool]] = set()
    for entry in entries:
        if record := record_of(name, entry):
            records.add(record)
        else:
            # Betroffen sind auch frühere Treffer dieser Quelle mit Kennung; gibt dieselbe Antwort
            # solche noch aus, bleiben sie.
            for number, source, _ in sources_of(name, entry, firm):
                sources |= {(number, source, False), (number, source, True)}
    return Numbers(records=frozenset(records), sources=frozenset(sources))

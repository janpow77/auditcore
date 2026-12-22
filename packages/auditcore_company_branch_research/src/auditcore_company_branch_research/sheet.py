"""Steckbrief einer Einrichtung. Jede Angabe ist belegt oder ausdrücklich nicht belegt."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .candidates import Candidate
from .methods import NOT_PROVEN, Measure, Reference
from .organisations import field_text

_Row = Mapping[str, object]
SHEET_FIELDS = (
    "Name",
    "Webseite",
    "Ort",
    "Kreis",
    "Art der Einrichtung",
    "Kurzbeschreibung",
    "Schlagwörter",
    "Wirtschaftszweig",
    "Größenangabe",
)
KIND_LABELS = {
    "unternehmen": "Unternehmen",
    "forschung": "Forschungseinrichtung",
    "hochschule": "Hochschule",
    "behoerde": "Behörde",
    "verband": "Verband oder Stiftung",
    "klaerung": "zu klären",
}


@dataclass(frozen=True)
class Statement:
    """Eine belegte Angabe mit Quelle, Stand und Fundstelle."""

    value: str
    source: str
    date: str = ""
    reference: str = ""
    # Fassung der Klassifikation, etwa WZ 2025.
    edition: str = ""


@dataclass(frozen=True)
class SheetField:
    """Ein Feld des Steckbriefs; mehrere Angaben bleiben nebeneinander stehen."""

    name: str
    statements: tuple[Statement, ...] = ()
    note: str = ""

    @property
    def text(self) -> str:
        """Anzeigetext, bei fehlendem Beleg „nicht belegt“."""
        values = dict.fromkeys(
            f"{s.value} ({s.edition})" if s.edition else s.value for s in self.statements
        )
        return " | ".join(values) or NOT_PROVEN


@dataclass(frozen=True)
class Profile:
    """Steckbrief mit Feldern, Kennzahlen, Verflechtungen und Belegen."""

    key: str
    fields: tuple[SheetField, ...]
    measures: tuple[Measure, ...]
    links: tuple[Measure, ...]
    evidence: tuple[Reference, ...]
    notes: tuple[str, ...]


def _statement(row: _Row) -> tuple[str, Statement]:
    name, value = field_text(row, "Feld"), field_text(row, "Wert")
    source = field_text(row, "Quelle")
    if name not in SHEET_FIELDS or not value or not source:
        raise ValueError("Angabe braucht ein bekanntes Feld, Wert und Quelle.")
    edition = field_text(row, "Fassung")
    if name == "Wirtschaftszweig" and not edition:
        raise ValueError("Wirtschaftszweig braucht die Fassung der Klassifikation.")
    return name, Statement(
        value, source, field_text(row, "Stand"), field_text(row, "Fundstelle"), edition
    )


def _register(candidate: Candidate) -> list[tuple[str, Statement]]:
    source = ", ".join(candidate.sources)
    values = [("Name", candidate.name), ("Art der Einrichtung", KIND_LABELS[candidate.kind])]
    values += [("Ort", place) for place in candidate.places]
    return [(name, Statement(value, source)) for name, value in values]


def profile(
    candidate: Candidate,
    details: Iterable[_Row] = (),
    *,
    measures: Iterable[Measure] = (),
    links: Iterable[Measure] = (),
) -> Profile:
    """Stellt Registerangaben und belegte Einzelangaben zu einem Steckbrief zusammen.

    ``details`` sind Zeilen mit Feld, Wert, Quelle, Stand, Fundstelle und bei
    Wirtschaftszweigen Fassung. ``links`` stammt aus network_summary; übernommen werden
    nur Verbindungen dieser Einrichtung.
    """
    found: dict[str, dict[Statement, None]] = {name: {} for name in SHEET_FIELDS}
    for name, statement in [*_register(candidate), *map(_statement, details)]:
        found[name][statement] = None
    fields = []
    for name, statements in found.items():
        several = len({s.value.casefold() for s in statements}) > 1 and name != "Schlagwörter"
        fields.append(SheetField(name, tuple(statements), "Mehrere Angaben" if several else ""))
    return Profile(
        key=candidate.key,
        fields=tuple(fields),
        measures=tuple(measures),
        links=tuple(link for link in links if set(candidate.keys) & set(link.bezug)),
        evidence=tuple(Reference(url) for url in candidate.urls),
        notes=candidate.notes,
    )

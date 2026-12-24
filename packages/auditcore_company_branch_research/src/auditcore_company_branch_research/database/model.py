"""Gemeinsame Antworten aller Datenquellen: Herkunft, Stand und Einschränkungen sind Pflicht."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Generic, Protocol, TypeVar

# Fassung der Schnittstelle; gleich x-fassung in data/company_database_contract.json.
INTERFACE_VERSION = "1.1"
DATABASE = "firmendatenbank"
DIRECT = "direkter_abruf"
# Letzter gespeicherter Stand, während die Firmendatenbank ausfällt.
LAST_STATE = "letzter_stand"
LOCAL = "lokale_datenbank"
_ORIGINS = {DATABASE: "Firmendatenbank", DIRECT: "Direkter Abruf", LOCAL: "Eigene Funde"}
_ORIGINS[LAST_STATE] = "Letzter Stand der Firmendatenbank"
_MAX_TEXT = 200
MAX_LIMIT = 5000
_CERTAINTY = ("bestaetigt", "vermutet", "zu_bestaetigen", "hinweis")

T = TypeVar("T")


class SourceError(RuntimeError):
    """Eine Datenquelle kann nicht antworten. ``code`` ist maschinenlesbar."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code
        self.text = text


class LocalDatabaseError(SourceError):
    """Die lokale Datei ist nicht nutzbar oder nahm eine Änderung nicht an."""


@dataclass(frozen=True)
class Origin:
    """Woher eine Angabe stammt. ``data_as_of`` ist der Stand der Daten, nicht des Abrufs."""

    kind: str
    name: str = ""
    data_as_of: str = ""
    retrieved_at: str = ""

    def label(self) -> str:
        """Anzeigetext, etwa „Firmendatenbank, Stand 2026-12-01“."""
        parts = [_ORIGINS[self.kind]]
        if self.kind != DATABASE and self.name:
            parts.append(self.name)
        if self.data_as_of:
            parts.append(f"Stand {self.data_as_of}")
        elif self.kind == DATABASE:
            parts.append("Stand unbekannt")
        if self.retrieved_at:
            parts.append(f"abgerufen {self.retrieved_at[:10]}")
        return ", ".join(parts)


@dataclass(frozen=True)
class Limitation:
    """Einschränkung einer Antwort. ``reduces`` heißt: Es können Ergebnisse fehlen."""

    code: str
    text: str
    reduces: bool = True


@dataclass(frozen=True)
class Withheld:
    """Zurückgezogene Angabe der Firmendatenbank: Sie darf nirgends stehen bleiben.

    Gelöscht oder untersagt ist absichtlich nicht zu unterscheiden. Nur mit ``key`` betrifft es
    die ganze Firma, mit ``source`` ohne Kennung alle Angaben dieser Quelle zu ihr, die keine
    Kennung tragen.
    """

    key: str
    source: str = ""
    # Belegkennung der Firmendatenbank und Kennung bei der Quelle, wie bei BranchHit.
    record: str = ""
    reference: str = ""

    @property
    def references(self) -> tuple[str, ...]:
        """Alle vorhandenen Kennungen des Belegs."""
        return tuple(entry for entry in (self.reference, self.record) if entry)


@dataclass(frozen=True)
class Answer(Generic[T]):
    """Antwort einer Datenquelle mit Herkunft, Schnittstellenfassung und Einschränkungen."""

    data: T
    origins: tuple[Origin, ...]
    limitations: tuple[Limitation, ...] = ()
    interface_version: str = INTERFACE_VERSION
    # Was der Aufrufer aus eigenen Ablagen, Exporten und Berichten entfernen muss.
    withheld: tuple[Withheld, ...] = ()

    @property
    def complete(self) -> bool:
        """Nur dann bedeutet ein leeres Ergebnis, dass nichts gefunden wurde."""
        return not any(entry.reduces for entry in self.limitations)

    def summary(self) -> str:
        """Satz für die Anzeige. Ein Ausfall heißt nie „keine Firmen“."""
        found = len(self.data) if isinstance(self.data, Sequence) else int(self.data is not None)
        reasons = " ".join(entry.text for entry in self.limitations if entry.reduces)
        if found:
            text = f"{found} gefunden."
            return text if self.complete else f"{text} Unvollständig: {reasons}"
        return "Nichts gefunden." if self.complete else f"Keine Aussage möglich: {reasons}"


@dataclass(frozen=True)
class CompanyQuery:
    """Suchangaben. Mindestens Text, Ort, Region oder Kennung ist nötig."""

    text: str = ""
    place: str = ""
    # NUTS-Schlüssel oder dessen Anfang, etwa DE7.
    region: str = ""
    identifier: str = ""
    identifier_kind: str = ""
    limit: int = 200

    def __post_init__(self) -> None:
        values = (self.text, self.place, self.region, self.identifier, self.identifier_kind)
        if not all(isinstance(value, str) and len(value) <= _MAX_TEXT for value in values):
            raise ValueError(f"Suchangaben sind Texte mit höchstens {_MAX_TEXT} Zeichen.")
        if not any(value.strip() for value in values[:4]):
            raise ValueError("Text, Ort, Region oder Kennung angeben.")
        if type(self.limit) is not int or not 1 <= self.limit <= MAX_LIMIT:
            raise ValueError(f"Die Höchstzahl liegt zwischen 1 und {MAX_LIMIT}.")


@dataclass(frozen=True)
class CompanyHit:
    """Gefundene Firma. ``key`` gilt für alle weiteren Abfragen derselben Datenquelle."""

    key: str
    name: str
    origin: Origin
    names: tuple[str, ...] = ()
    places: tuple[str, ...] = ()
    regions: tuple[str, ...] = ()
    kind: str = ""
    # Stand der Sichtung wie Candidate.status, bei der Firmendatenbank siehe IN_DATABASE;
    # nicht_geprueft, wenn eigene Entscheidungen nicht lesbar waren.
    status: str = ""
    evidence_count: int = 0
    notes: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()
    # Belegkennungen aus Candidate.evidence; leer bei Funden der Firmendatenbank.
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class BranchQuery:
    """Branchensuche nach Alltagswort, Titel oder Code.

    ``state`` ist Pflicht: Name oder Schlüssel eines Bundeslands, „unbekannt“ für Einträge ohne
    Land oder leer für alle Länder. Einen stillen Vorgabewert gibt es nicht.
    """

    text: str
    state: str
    district: str = ""
    # bestaetigt, vermutet, zu_bestaetigen oder hinweis; leer überlässt die Wahl der Datenbank.
    minimum: str = ""
    limit: int = MAX_LIMIT

    def __post_init__(self) -> None:
        values = (self.text, self.state, self.district)
        if not all(isinstance(value, str) and len(value) <= _MAX_TEXT for value in values):
            raise ValueError(f"Suchangaben sind Texte mit höchstens {_MAX_TEXT} Zeichen.")
        if not self.text.strip():
            raise ValueError("Eine Branche oder einen Code angeben.")
        if self.minimum not in ("", *_CERTAINTY):
            raise ValueError("Der Mindeststand ist " + ", ".join(_CERTAINTY) + ".")
        if type(self.limit) is not int or not 1 <= self.limit <= MAX_LIMIT:
            raise ValueError(f"Die Höchstzahl liegt zwischen 1 und {MAX_LIMIT}.")


@dataclass(frozen=True)
class BranchHit:
    """Einrichtung einer Branche mit Einstufung und Begründung.

    ``group`` ist 1 Unternehmen, 2 Forschung, 3 Hochschule, 4 Netzwerk, 5 Förderung.
    ``basis`` ist a Angabe der Quelle, b und c KI aus der Webseite, d Hinweis, r Recherche.
    """

    key: str
    name: str
    origin: Origin
    group: int
    group_name: str
    certainty: str
    basis: str
    basis_name: str = ""
    unit: str = ""
    place: str = ""
    district: str = ""
    place_basis: str = ""
    segment: str = ""
    system: str = ""
    code: str = ""
    title: str = ""
    level: str = ""
    reason: str = ""
    excerpt: str = ""
    source: str = ""
    sharing: str = ""
    record: str = ""
    reference: str = ""
    url: str = ""
    url_kind: str = ""
    data_as_of: str = ""
    usage: str = ""
    website: str = ""
    status: str = ""
    kind: str = ""
    note: str = ""
    more_reasons: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class OtherValue:
    """Unterlegener oder widersprechender Wert; er bleibt mit Quelle sichtbar."""

    value: str
    source: str
    data_as_of: str = ""


@dataclass(frozen=True)
class FieldValue:
    """Maßgeblicher Wert eines Feldes. ``value`` None heißt: nichts gesichert."""

    field: str
    value: str | None
    result: str
    source: str = ""
    data_as_of: str = ""
    independent_sources: int | None = None
    others: tuple[OtherValue, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Company:
    """Firma mit maßgeblichen Werten je Feld."""

    key: str
    name: str
    fields: tuple[FieldValue, ...]
    candidate_only: bool = False


@dataclass(frozen=True)
class Amount:
    """Betrag eines Belegs. Verschiedene Arten nie zusammenzählen."""

    value: Decimal
    unit: str
    kind: str
    shared: bool = False


@dataclass(frozen=True)
class SourceRecord:
    """Beleg mit Herkunft und Stand."""

    key: str
    source: str
    reference: str = ""
    role: str = ""
    name: str = ""
    title: str = ""
    date: str = ""
    amount: Amount | None = None
    url: str = ""
    data_as_of: str = ""
    retrieved_at: str = ""
    usage: str = ""
    # einzelsatz öffnet genau diesen Satz, quellseite nur die Seite der Quelle; leer: unbekannt.
    url_kind: str = ""
    # erlaubt, mit_vermerk, ungeklaert oder untersagt wie bei BranchHit; leer: nicht angegeben.
    sharing: str = ""


@dataclass(frozen=True)
class CheckStep:
    """Eintrag der Laufkarte: was wurde nach welcher Regel mit welchem Ergebnis geprüft."""

    field: str
    result: str
    rule: str = ""
    value: str = ""
    source: str = ""
    reference: str = ""
    data_as_of: str = ""
    decision: str = ""
    at: str = ""
    rules_version: str = ""


@dataclass(frozen=True)
class SourceState:
    """Stand einer Quelle: ok, teilweise, veraltet, fehler oder nicht_geladen."""

    key: str
    name: str
    state: str
    data_as_of: str = ""
    retrieved_at: str = ""
    rows: int | None = None
    usage: str = ""
    note: str = ""


@dataclass(frozen=True)
class ProposalEvidence:
    """Öffentliche Fundstelle eines Vorschlags; ``url`` nennt meist nur den Rechnernamen."""

    source: str
    url: str
    reference: str = ""
    data_as_of: str = ""


@dataclass(frozen=True)
class Proposal:
    """Vorschlag an eine Datenbank. ``key`` folgt aus dem Inhalt und verhindert Doppel."""

    key: str
    name: str
    evidence: tuple[ProposalEvidence, ...]
    place: str = ""
    region: str = ""


@dataclass(frozen=True)
class Receipt:
    """Antwort auf einen Vorschlag: angenommen, bekannt oder abgelehnt."""

    key: str
    result: str
    note: str = ""


class CompanySource(Protocol):
    """Schnittstelle jeder Datenquelle. Suche und Oberfläche kennen den Speicherort nicht.

    Kann eine Quelle gar nicht antworten, wirft sie SourceError. Antwortet sie nur zum
    Teil, steht das als Einschränkung in der Antwort.
    """

    def search(self, query: CompanyQuery) -> Answer[tuple[CompanyHit, ...]]:
        """Firmen suchen."""

    def company(self, key: str) -> Answer[Company | None]:
        """Firma mit maßgeblichen Werten; None, wenn die Quelle sie nicht führt."""

    def records(self, key: str) -> Answer[tuple[SourceRecord, ...]]:
        """Belege mit Herkunft und Stand."""

    def checks(self, key: str) -> Answer[tuple[CheckStep, ...]]:
        """Laufkarte der Firma."""

    def source_states(self) -> Answer[tuple[SourceState, ...]]:
        """Stand der Quellen."""

    def propose(self, proposals: Sequence[Proposal]) -> Answer[tuple[Receipt, ...]]:
        """Vorschläge abgeben. Dieselbe Kennung noch einmal legt nichts neu an."""

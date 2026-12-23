"""Registerzeilen speicherfähig machen, zusammenfassen und zu Treffern umformen."""

import json
import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from functools import cached_property, lru_cache
from hashlib import sha256
from math import isfinite

from ..candidates import Candidate
from ..candidates import _group_items as group_items
from ..candidates import _Item as Item
from ..candidates import _item as read_item
from ..core import _words
from ..organisations import field_text, organisation
from ..places import compatible, place_key
from ..rules import Hit
from .model import CompanyHit, CompanyQuery, FieldValue, Origin, OtherValue, SourceState
from .text import storable

Row = Mapping[str, object]
_JSON = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"))
_HITS = "Treffer"
# Kennung des einzelnen Satzes bei der Quelle, anders als die Fundstelle nie mehrfach vergeben.
_RECORD = "Satz_ID"
# Angaben zum Abruf statt zum Inhalt, verglichen in der Form von _words.
_RETRIEVAL = re.compile(
    r"(web)?abruf ?(am|um|zeit|zeitpunkt|datum|hash|id|protokoll|hinweis)"
    r"|abgerufen (am|um)|(zuletzt|erst) gesehen( am)?|letzter abruf|heruntergeladen am"
    r"|(retrieved|fetched|downloaded|crawled|last seen) (at|on)|last seen|datenstand"
)
# Diese Wörter können auch Beträge benennen und zählen nur mit einem Datum.
_MAYBE_RETRIEVAL = ("abruf", "abgerufen", "webabruf", "retrieved", "fetched")
_DAY = re.compile(r"\d{4}-\d\d-\d\d.*|\d{1,2}\.\d{1,2}\.\d{2,4}.*", re.DOTALL)
VARIANT = "mögliche andere Fassung, Quelle nennt keine Satznummer"
_DATE = re.compile(r"\d{4}(-\d\d(-\d\d(T.*)?)?)?")
NOT_APPLIED = "Rangfolge der Quellen nicht hinterlegt, nur der Datenstand entscheidet"


def _plain(value: object, field: str) -> object:
    """Wert für JSON. NaN zählt wie in Tabellen üblich als leer, Unbekanntes wird gemeldet."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if isfinite(value) else None
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_plain(entry, field) for entry in value]
    raise TypeError(f"{field}: {type(value).__name__} lässt sich nicht speichern.")


@lru_cache(maxsize=4096)
def _role(field: str) -> str:
    """Beschreibt das Feld den Abruf (abruf), den Inhalt (inhalt) oder je nach Wert beides?"""
    words = _words(field)
    if words in _MAYBE_RETRIEVAL:
        return "offen"
    return "abruf" if _RETRIEVAL.fullmatch(words) else "inhalt"


def _is_content(field: str, value: object) -> bool:
    role = _role(field)
    if role == "offen":
        return not (isinstance(value, str) and _DAY.fullmatch(value.strip()))
    return role == "inhalt"


def _digest(*parts: str) -> str:
    return sha256("\x1f".join(parts).encode()).hexdigest()


def pack(value: object) -> str:
    """Einheitliche JSON-Schreibweise für Vergleich und Ablage."""
    return _JSON.encode(value)


def _texts(values: Iterable[object]) -> Iterator[str]:
    for value in values:
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            yield from _texts(value)


@dataclass(frozen=True)
class Finding:
    """Eine Originalzeile mit Kennungen zum Wiederfinden."""

    digest: str
    # Derselbe Satz der Quelle mit derselben Einrichtung; leer ohne Satz_ID.
    slot: str
    name_key: str
    organisation_key: str
    search_text: str
    content: str
    hits: str
    data_as_of: str
    # Gemeinsame Fundstelle (f|) oder, wenn sie fehlt, gemeinsamer Link (l|) der Quelle.
    origin_key: str = ""
    first_at: str = ""
    last_at: str = ""
    # Nur beim Einlesen gesetzt: Einzelne Zeichen waren nicht speicherbar.
    repaired: bool = False

    @classmethod
    def of(cls, row: Row, data_as_of: str = "") -> "Finding":
        """Prüft eine Zeile. Der Datenstand der Zeile geht dem der Quelle vor."""
        try:
            return cls._read(row, data_as_of)
        except RecursionError:
            raise ValueError("Die Zeile ist zu tief geschachtelt.") from None
        except UnicodeEncodeError:
            return replace(cls._read(storable(row), data_as_of), repaired=True)

    @classmethod
    def _read(cls, row: Row, data_as_of: str) -> "Finding":
        plain = {key: _plain(value, key) for key, value in row.items() if key != _HITS}
        values = {key: value for key, value in plain.items() if value is not None}
        # Aus denselben Werten wie später row(), damit beide Wege dasselbe ergeben.
        item = read_item({**values, _HITS: row.get(_HITS)})
        # Ein neuer Datenstand bei gleichem Inhalt ist eine Bestätigung, keine neue Zeile.
        stand = str(values.get("Datenstand") or "")
        if _DATE.fullmatch(stand):
            data_as_of = stand
            del values["Datenstand"]
        content = pack(values)
        hits = pack([[hit.kind, hit.term, hit.strength] for hit in item.hits])
        hits.encode()
        inner = {key: value for key, value in values.items() if _is_content(str(key), value)}
        reference = str(values.get("Fundstelle") or "").strip()
        place = f"f|{reference}" if reference else f"l|{item.url}" if item.url else ""
        record = str(values.get(_RECORD) or "").strip()
        slot = _digest(item.source, record, _words(item.original)) if record else ""
        found = cls(
            digest=_digest(content if len(inner) == len(values) else pack(inner)),
            slot=slot,
            name_key=item.name_key,
            organisation_key=item.organisation_id,
            search_text=_words("\n".join(_texts(inner.values()))),
            content=content,
            hits=hits,
            data_as_of=data_as_of if _DATE.fullmatch(data_as_of) else "",
            origin_key=f"{place[:2]}{_digest(item.source, place)}" if place else "",
        )
        return found.reuse(item)

    def reuse(self, item: Item) -> "Finding":
        """Übernimmt schon ausgelesene Angaben derselben Zeile."""
        vars(self)["item"] = item
        return self

    @cached_property
    def item(self) -> Item:
        """Angaben zum Zusammenfassen; das Auslesen ist teuer und geschieht nur einmal."""
        return read_item(self.row())

    def row(self) -> dict[str, object]:
        """Zeile mit ihren Treffergründen, wie group_candidates sie erwartet."""
        hits = tuple(Hit(*entry) for entry in json.loads(self.hits))
        stand = {"Datenstand": self.data_as_of} if self.data_as_of else {}
        return {**json.loads(self.content), **stand, _HITS: hits}


def stands(states: Iterable[SourceState]) -> dict[str, str]:
    """Datenstand je Quellsystem, über Schlüssel oder Namen der Quelle."""
    return {name: s.data_as_of for s in states for name in (s.key, s.name)}


def read_rows(rows: Iterable[Row], states: Iterable[SourceState]) -> tuple[list[Finding], int, int]:
    """Lesbare Zeilen ohne Wiederholungen, dazu die Zahl der unlesbaren und der bereinigten."""
    known, broken, repaired = stands(states), 0, 0
    found: dict[str, Finding] = {}
    for row in rows:
        try:
            entry = Finding.of(row, known.get(str(row.get("Quellsystem")), ""))
        except (TypeError, ValueError):
            broken += 1
        else:
            repaired += entry.repaired
            found[entry.digest] = entry
    return list(found.values()), broken, repaired


@dataclass(frozen=True)
class Group:
    """Eine Einrichtung mit den Zeilen, aus denen sie entstand."""

    candidate: Candidate
    findings: tuple[Finding, ...]
    notes: tuple[str, ...] = ()


def marked(entries: Iterable[Group], variants: Collection[str]) -> list[Group]:
    """Kennzeichnet Einrichtungen, zu deren Zeilen es eine andere Fassung geben kann."""
    return [
        replace(entry, notes=(VARIANT,))
        if any(finding.digest in variants for finding in entry.findings)
        else entry
        for entry in entries
    ]


def same_reference(findings: Iterable[Finding]) -> set[str]:
    """Zeilen eines Abrufs ohne Satz_ID, die sich eine Fundstelle teilen."""
    found: dict[str, list[Finding]] = defaultdict(list)
    for finding in findings:
        if finding.origin_key.startswith("f|"):
            found[finding.origin_key].append(finding)
    return {f.digest for group in found.values() if len(group) > 1 for f in group if not f.slot}


def group(
    findings: Sequence[Finding],
    *,
    inventory: Iterable[Row] = (),
    decisions: Mapping[str, Row] | None = None,
    previous: Iterable[tuple[str, ...]] = (),
) -> list[Group]:
    """Fasst Zeilen mit group_candidates zusammen und ordnet sie der Einrichtung zu."""
    items = [finding.item for finding in findings]
    # Gleiche Angaben kommen mehrfach vor, deshalb zählt das Objekt und nicht sein Inhalt.
    owner = {id(item): finding for item, finding in zip(items, findings, strict=True)}
    return [
        Group(candidate, tuple(owner[id(item)] for item in members))
        for candidate, members in group_items(items, inventory, decisions or {}, previous)
    ]


def to_hit(entry: Group, kind: str) -> CompanyHit:
    """Treffer mit Herkunft aus der eigenen Ablage oder einem direkten Abruf."""
    found = entry.candidate
    origin = Origin(
        kind,
        ", ".join(found.sources),
        max((f.data_as_of for f in entry.findings), default=""),
        max((f.last_at for f in entry.findings), default=""),
    )
    return CompanyHit(
        key=found.key,
        name=found.name,
        origin=origin,
        names=found.names,
        places=found.places,
        regions=found.regions,
        kind=found.kind,
        status=found.status,
        evidence_count=found.evidence_count,
        notes=(*found.notes, *entry.notes),
        keys=found.keys,
        evidence=found.evidence,
    )


def _region_fits(wanted: str, regions: Sequence[str]) -> bool | None:
    """None heißt: kein oder nur ein ungenaueres Gebiet angegeben."""
    if any(region.startswith(wanted) for region in regions):
        return True
    return None if not regions or any(wanted.startswith(r) for r in regions) else False


def _place_fits(wanted: str, places: Sequence[str]) -> bool | None:
    if not places:
        return None
    key = place_key(wanted)
    return any(compatible(key, place_key(place)) for place in places)


def matching(hit: CompanyHit, query: CompanyQuery) -> CompanyHit | None:
    """Prüft Ort und Gebiet. Fehlt die Angabe, bleibt der Treffer mit Hinweis."""
    notes = []
    region = query.region.strip().rstrip("*").upper()
    checks = (
        (region and _region_fits(region, hit.regions), "Gebiet nicht belegt"),
        (query.place.strip() and _place_fits(query.place, hit.places), "Ort nicht belegt"),
    )
    for fits, note in checks:
        if fits is False:
            return None
        if fits is None:
            notes.append(note)
    return replace(hit, notes=(*hit.notes, *notes)) if notes else hit


@dataclass(frozen=True)
class _Claim:
    value: str
    # Vergleichsform: Schreibweisen desselben Werts widersprechen sich nicht.
    form: str
    source: str
    data_as_of: str


def _claims(findings: Iterable[Finding], field: str) -> list[_Claim]:
    result = []
    for finding in findings:
        row = finding.row()
        body = organisation(row)
        value = {
            "firmenname": body.name,
            "ort": body.place,
            "region": field_text(row, "Ausführende_NUTS", "NUTS").upper(),
            "webseite": field_text(row, "Webseite"),
        }[field]
        if value:
            form = place_key(value) if field == "ort" else _words(value)
            source = field_text(row, "Quellsystem", "Quelle")
            result.append(_Claim(value, form, source, finding.data_as_of))
    return result


def _field(field: str, claims: list[_Claim], ranking: Sequence[str]) -> FieldValue:
    """Höchster Rang gilt, bei gleichem Rang der neuere Datenstand der Quelle.

    Sind gleichrangige Angaben gleichen Stands uneinig, ist kein Wert gesichert.
    """
    order = {source: position for position, source in enumerate(ranking)}

    def rank(claim: _Claim) -> int:
        return order.get(claim.source, len(order))

    best = min(map(rank, claims))
    leading = [claim for claim in claims if rank(claim) == best]
    newest = max(claim.data_as_of for claim in leading)
    leading = sorted(
        (claim for claim in leading if claim.data_as_of == newest),
        key=lambda claim: (claim.value, claim.source),
    )
    agreed = len({claim.form for claim in leading}) == 1
    top = leading[0]
    others = {
        OtherValue(claim.value, claim.source, claim.data_as_of): None
        for claim in claims
        if not agreed or claim.form != top.form
    }
    return FieldValue(
        field=field,
        value=top.value if agreed else None,
        result="ungeprueft" if agreed else "widerspruechlich",
        source=top.source if agreed else "",
        data_as_of=newest if agreed else "",
        others=tuple(others),
        note="" if ranking else NOT_APPLIED,
    )


def field_values(
    findings: Sequence[Finding], ranking: Mapping[str, Sequence[str]]
) -> tuple[FieldValue, ...]:
    """Maßgebliche Werte aus eigenen Funden; unterlegene Werte bleiben sichtbar."""
    result = []
    for field in ("firmenname", "ort", "region", "webseite"):
        claims = _claims(findings, field)
        result.append(
            _field(field, claims, ranking.get(field, ()))
            if claims
            else FieldValue(field, None, "nicht_gefunden")
        )
    return tuple(result)

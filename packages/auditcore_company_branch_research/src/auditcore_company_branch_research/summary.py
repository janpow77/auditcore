"""Auswertungen für Branche und Region aus Einrichtungen, Quellen und Verbindungen."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from statistics import quantiles

from .activity import WEBSITE_STATES
from .methods import NOT_PROVEN, Measure, Reference, measure, share, small_count
from .organisations import field_text
from .regions import SEAT, Population, density, smoothed

_Row = Mapping[str, object]
INVENTORY, CANDIDATE = "bestand", "kandidat"
TOTAL = "gesamt"
NO_AREA = "ohne Kreisangabe"
NO_FIELD = "ohne Angabe"
NOT_ADDABLE = "nicht addierbar"
ROLES = {
    "kern": "Kernunternehmen",
    "ausruester": "Ausrüster oder Dienstleister",
    "kern_und_ausruester": "Kernunternehmen und Ausrüster",
    "teilbereich": "Großunternehmen mit Teilbereich",
    "anwender": "Anwender",
    "finanzierung_beratung": "Finanzierung oder Beratung",
    "unklar": "unklar",
}
OWN_RESEARCH = {"ja": "ja", "nein": "nein", "nicht_belegt": NOT_PROVEN}
_LINKS = {"vorhaben": "gemeinsame_vorhaben", "webverweis": "webverweise"}


@dataclass(frozen=True)
class Unit:
    """Eine Einrichtung mit stabilem Schlüssel und allem, was die Auswertung braucht."""

    key: str
    status: str
    # NUTS-Kennungen der belegten Standorte; kürzere als fünfstellige zählen ohne Kreis.
    areas: tuple[str, ...] = ()
    activity_fields: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    measures: tuple[Measure, ...] = ()
    role: str = "unklar"
    own_research: str = "nicht_belegt"
    # Zustand aus WEBSITE_STATES; leer, wenn er nicht erhoben wurde.
    website: str = ""

    def __post_init__(self) -> None:
        if self.role not in ROLES or self.own_research not in OWN_RESEARCH:
            raise ValueError("Rolle oder Angabe zur eigenen Forschung ist unbekannt.")
        if self.website and self.website not in WEBSITE_STATES:
            raise ValueError("Zustand der Webseite ist unbekannt.")
        if not self.key.strip() or self.status not in (INVENTORY, CANDIDATE):
            raise ValueError("Einrichtung braucht Schlüssel und Status bestand oder kandidat.")


def _areas(units: Iterable[Unit]) -> dict[str, int]:
    found: dict[str, set[str]] = defaultdict(set)
    for unit in units:
        exact = {area.strip().upper() for area in unit.areas if len(area.strip()) == 5}
        for area in exact or {NO_AREA}:
            found[area].add(unit.key)
    return {area: len(keys) for area, keys in sorted(found.items())}


def _counts(key: str, units: list[Unit]) -> list[Measure]:
    rows = [*_areas(units).items(), (TOTAL, len(units))]
    return [
        measure(
            key,
            count,
            count=count,
            subject=(area,),
            notes=[small_count(count), "" if area == TOTAL else SEAT],
        )
        for area, count in rows
    ]


def _fields(stock: list[Unit]) -> list[Measure]:
    found: dict[str, int] = defaultdict(int)
    for unit in stock:
        for name in set(unit.activity_fields) or {NO_FIELD}:
            found[name] += 1
    several = any(len(set(unit.activity_fields)) > 1 for unit in stock)
    note = [NOT_ADDABLE if several else ""]
    return [
        share("taetigkeitsfelder", count, len(stock), subject=(name,), notes=note)
        for name, count in sorted(found.items(), key=lambda item: (-item[1], item[0]))
    ]


def _roles(stock: list[Unit]) -> list[Measure]:
    """Anteil je Rolle, danach innerhalb jeder Rolle die Angabe zur eigenen Forschung."""
    groups = {role: [unit for unit in stock if unit.role == role] for role in ROLES}
    used = {role: found for role, found in groups.items() if found}
    return [
        *(share("rollen", len(found), len(stock), subject=(role,)) for role, found in used.items()),
        *(
            share(
                "eigene_forschung",
                sum(unit.own_research == answer for unit in found),
                len(found),
                subject=(role, answer),
            )
            for role, found in used.items()
            for answer in OWN_RESEARCH
        ),
    ]


def _websites(stock: list[Unit]) -> list[Measure]:
    known = [unit for unit in stock if unit.website]
    missing = len(stock) - len(known)
    note = [f"{missing} ohne Angabe" if missing else ""]
    return [
        share(
            "sichtbarkeit_webseite",
            sum(unit.website == state for unit in known),
            len(known),
            subject=(state,),
            notes=note,
        )
        for state in WEBSITE_STATES
        if known
    ]


def _distributions(stock: list[Unit]) -> list[Measure]:
    """Je Kennzahl und Fassung getrennt, damit alte und neue Berechnung nicht vermischt sind."""
    values: dict[tuple[str, str], list[float]] = defaultdict(list)
    for unit in stock:
        for entry in unit.measures:
            if entry.wert is not None:
                values[entry.method_key, entry.method_version].append(float(entry.wert))
    result = []
    for subject, found in sorted(values.items()):
        points = quantiles(found, n=4, method="inclusive") if len(found) > 1 else found * 3
        names = ("kleinster", "unteres_viertel", "median", "oberes_viertel", "groesster")
        parts = zip(names, (min(found), *points, max(found)), strict=True)
        missing = len(stock) - len(found)
        result.append(
            measure(
                "verteilung",
                points[1],
                count=len(found),
                total=len(stock),
                subject=subject,
                parts=parts,
                notes=[small_count(len(found)), f"{missing} ohne Wert" if missing else ""],
            )
        )
    return result


def _source_shares(stock: list[Unit], sources: Mapping[str, bool]) -> list[Measure]:
    result = []
    for source, complete in sorted(sources.items()):
        count = sum(source in unit.sources for unit in stock)
        if complete:
            result.append(share("quellenabdeckung", count, len(stock), subject=(source,)))
        else:
            note = [NOT_PROVEN, "Quelle ausgefallen oder unvollständig gelesen"]
            result.append(measure("quellenabdeckung", None, subject=(source,), notes=note))
    return result


def sector_summary(
    units: Iterable[Unit],
    *,
    population: Mapping[str, Population] | None = None,
    sources: Mapping[str, bool] | None = None,
) -> tuple[Measure, ...]:
    """Bestand, Kandidaten, Dichte, Felder, Rollen, Webseiten, Verteilungen, Quellenabdeckung.

    ``bezug`` nennt Kreis, Feld, Quelle oder Kennzahl. ``population`` enthält amtliche
    Einwohnerzahlen je Kreis, ``sources`` je Quelle, ob sie vollständig gelesen wurde.
    """
    entries = list(units)
    if len({unit.key for unit in entries}) != len(entries):
        raise ValueError("Jede Einrichtung darf nur einmal vorkommen.")
    stock = [unit for unit in entries if unit.status == INVENTORY]
    open_units = [unit for unit in entries if unit.status == CANDIDATE]
    rates = density(
        {area: count for area, count in _areas(stock).items() if area != NO_AREA},
        population or {},
    )
    return (
        *_counts("bestand_je_gebiet", stock),
        *_counts("kandidaten_je_gebiet", open_units),
        *rates,
        *smoothed(rates),
        *_fields(stock),
        *_roles(stock),
        *_websites(stock),
        *_distributions(stock),
        *_source_shares(stock, sources or {}),
    )


def _pairs(rows: Iterable[_Row]) -> dict[tuple[str, str, str], dict[str, Reference]]:
    members: dict[tuple[str, str], dict[str, Reference]] = defaultdict(dict)
    found: dict[tuple[str, str, str], dict[str, Reference]] = defaultdict(dict)
    for i, row in enumerate(rows, 1):
        kind, key = field_text(row, "Art"), field_text(row, "Schlüssel")
        code, target = field_text(row, "Verbund"), field_text(row, "Ziel")
        url = field_text(row, "Quelle")
        if kind not in _LINKS or not key or not (code if kind == "vorhaben" else target and url):
            raise ValueError(f"Zeile {i}: Art, Schlüssel und Verbund oder Ziel mit Quelle nötig.")
        if kind == "vorhaben":
            members[field_text(row, "Quellsystem"), code].setdefault(key, Reference(url, code))
        elif target != key:
            found[kind, key, target][url] = Reference(url)
    for (system, code), group in members.items():
        for left in sorted(group):
            for right in (key for key in group if key > left):
                found["vorhaben", left, right][f"{system}|{code}"] = group[left]
    return found


def network_summary(links: Iterable[_Row]) -> tuple[Measure, ...]:
    """Verbindungen je Paar. Gemeinsame Vorhaben und Webverweise bleiben getrennt.

    Zeilen mit Art „vorhaben“ brauchen Schlüssel, Quellsystem und Verbund, Zeilen mit Art
    „webverweis“ Schlüssel, Ziel und Quelle (Adresse der gelesenen Seite).
    """
    result = [
        measure(
            _LINKS[kind],
            len(evidence),
            count=len(evidence),
            subject=(left, right),
            evidence=[evidence[key] for key in sorted(evidence)],
        )
        for (kind, left, right), evidence in _pairs(links).items()
    ]
    return tuple(sorted(result, key=lambda m: (m.method_key, -(m.zaehler or 0), m.bezug)))

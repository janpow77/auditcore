"""Auswertungen für Branche und Region aus Einrichtungen, Quellen und Verbindungen."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from statistics import quantiles

from .methods import NOT_PROVEN, SMALL_COUNT, Measure, Reference, measure, share
from .organisations import field_text

_Row = Mapping[str, object]
INVENTORY, CANDIDATE = "bestand", "kandidat"
TOTAL = "gesamt"
NO_AREA = "ohne Kreisangabe"
NO_FIELD = "ohne Angabe"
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

    def __post_init__(self) -> None:
        if not self.key.strip() or self.status not in (INVENTORY, CANDIDATE):
            raise ValueError("Einrichtung braucht Schlüssel und Status bestand oder kandidat.")


@dataclass(frozen=True)
class Population:
    """Amtliche Einwohnerzahl eines Kreises. Ohne Stand und Quelle unzulässig."""

    count: int
    date: str
    source: str

    def __post_init__(self) -> None:
        if self.count <= 0 or not self.date.strip() or not self.source.strip():
            raise ValueError("Einwohnerzahl braucht einen Wert über 0, Stand und Quelle.")


def _small(count: int) -> str:
    return f"kleine Fallzahl: {count}" if count < SMALL_COUNT else ""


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
        measure(key, count, count=count, subject=(area,), notes=[_small(count)])
        for area, count in rows
    ]


def _density(stock: list[Unit], population: Mapping[str, Population]) -> list[Measure]:
    result = []
    for area, count in _areas(stock).items():
        if area == NO_AREA:
            continue
        base = population.get(area)
        if base is None:
            note = [NOT_PROVEN, "keine amtliche Einwohnerzahl"]
            result.append(measure("dichte", None, count=count, subject=(area,), notes=note))
            continue
        result.append(
            measure(
                "dichte",
                count / base.count * 100_000,
                count=count,
                total=base.count,
                subject=(area,),
                evidence=[Reference(base.source, f"Stand {base.date}")],
                notes=[_small(count)],
            )
        )
    return result


def _fields(stock: list[Unit]) -> list[Measure]:
    found: dict[str, int] = defaultdict(int)
    for unit in stock:
        for name in set(unit.activity_fields) or {NO_FIELD}:
            found[name] += 1
    return [
        share("taetigkeitsfelder", count, len(stock), subject=(name,))
        for name, count in sorted(found.items(), key=lambda item: (-item[1], item[0]))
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
                notes=[_small(len(found)), f"{missing} ohne Wert" if missing else ""],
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
    """Bestand, Kandidaten, Dichte, Tätigkeitsfelder, Verteilungen und Quellenabdeckung.

    ``bezug`` nennt Kreis, Feld, Quelle oder Kennzahl. ``population`` enthält amtliche
    Einwohnerzahlen je Kreis, ``sources`` je Quelle, ob sie vollständig gelesen wurde.
    """
    entries = list(units)
    if len({unit.key for unit in entries}) != len(entries):
        raise ValueError("Jede Einrichtung darf nur einmal vorkommen.")
    stock = [unit for unit in entries if unit.status == INVENTORY]
    open_units = [unit for unit in entries if unit.status == CANDIDATE]
    return (
        *_counts("bestand_je_gebiet", stock),
        *_counts("kandidaten_je_gebiet", open_units),
        *_density(stock, population or {}),
        *_fields(stock),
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

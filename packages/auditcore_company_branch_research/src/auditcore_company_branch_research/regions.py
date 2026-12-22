"""Kreiswerte je Einwohner: Rohwert mit Vertrauensbereich und geglättete zweite Ansicht."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TypeVar

from .intervals import poisson_interval
from .methods import NOT_PROVEN, Measure, Reference, measure, small_count

_PER = 100_000
NOT_STRENGTH = "Dichte ist nicht Wirtschaftskraft"
SEAT = "Sitz ist nicht Betriebsstätte"
_MIN_AREAS = 2


@dataclass(frozen=True)
class Population:
    """Amtliche Einwohnerzahl eines Kreises. Ohne Stand und Quelle unzulässig."""

    count: int
    date: str
    source: str

    def __post_init__(self) -> None:
        if self.count <= 0 or not self.date.strip() or not self.source.strip():
            raise ValueError("Einwohnerzahl braucht einen Wert über 0, Stand und Quelle.")


_Value = TypeVar("_Value")


def _by_area(values: Mapping[str, _Value]) -> dict[str, _Value]:
    """Kennungen einheitlich in Großbuchstaben ohne Leerzeichen."""
    found = {"".join(key.split()).upper(): value for key, value in values.items()}
    if len(found) != len(values):
        raise ValueError("Ein Kreis kommt mehrfach vor.")
    return found


def density(counts: Mapping[str, int], population: Mapping[str, Population]) -> list[Measure]:
    """Bestand je 100.000 Einwohner nach Kreiskennung geordnet, nicht nach Größe."""
    result = []
    counts, population = _by_area(counts), _by_area(population)
    for area in sorted({*counts, *(key for key in population if len(key) == 5)}):
        count, base = counts.get(area, 0), population.get(area)
        if base is None:
            note = [NOT_PROVEN, "keine amtliche Einwohnerzahl"]
            result.append(measure("dichte", None, count=count, subject=(area,), notes=note))
            continue
        low, high = poisson_interval(count)
        factor = _PER / base.count
        result.append(
            measure(
                "dichte",
                count * factor,
                count=count,
                total=base.count,
                subject=(area,),
                evidence=[Reference(base.source, f"Stand {base.date}")],
                parts=[("untere_grenze", low * factor), ("obere_grenze", high * factor)],
                notes=[small_count(count), NOT_STRENGTH, SEAT],
            )
        )
    return result


def smoothed(rates: Iterable[Measure]) -> list[Measure]:
    """Zieht Kreiswerte mit wenig Einwohnern zum gemeinsamen Durchschnitt (Marshall 1991)."""
    rows = [(m, m.zaehler or 0, m.nenner) for m in rates if m.nenner]
    if len(rows) < _MIN_AREAS:
        note = "Glättung entfällt, nur ein Kreis mit Einwohnerzahl"
        return [
            measure("dichte_geglaettet", None, subject=m.bezug, notes=[NOT_PROVEN, note])
            for m, _, _ in rows
        ]
    people = sum(total for _, _, total in rows)
    mean = sum(count for _, count, _ in rows) / people
    spread = sum(total * (count / total - mean) ** 2 for _, count, total in rows) / people
    # Streuung zwischen den Kreisen abzüglich der bei diesen Größen zufällig zu erwartenden.
    between = max(0.0, spread - mean * len(rows) / people)
    note = "" if between else "Unterschiede nicht größer als bei zufälliger Streuung"
    result = []
    for source, count, total in rows:
        weight = between / (between + mean / total) if between else 0.0
        value = mean + weight * (count / total - mean)
        result.append(
            measure(
                "dichte_geglaettet",
                value * _PER,
                count=count,
                total=total,
                subject=source.bezug,
                evidence=source.belege,
                parts=[
                    ("rohwert", source.wert),
                    ("gewicht_eigener_wert", weight),
                    ("durchschnitt", mean * _PER),
                ],
                notes=[note, NOT_STRENGTH, SEAT],
            )
        )
    return result

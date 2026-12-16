"""Abdeckung gegen amtliche Zählungen und zufällige Prüfstichproben."""

import math
import random
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .core import _code, _region

_Row = Mapping[str, object]
# Destatis/Eurostat flags for suppressed or unavailable cells.
_SECRET = frozenset({".", "x", "-", "...", "/", "c", ":"})


@dataclass(frozen=True)
class CoverageRow:
    """Gefundene gegen amtliche Anzahl je Gebiet und Code; kein Vollständigkeitsnachweis."""

    region: str
    code: str
    found: int
    official: int | None
    ratio: float | None
    below: bool | None
    source: str
    reference_date: str


def _key(row: _Row, level: int, digits: int) -> tuple[str, str]:
    region = _region(str(row.get("NUTS", "")))
    code = _code(str(row.get("WZ", "")))
    if not region or not code:
        raise ValueError("NUTS und WZ erforderlich.")
    return region[:level], code.replace(".", "")[:digits]


def _official(value: object) -> int | None:
    if value is None or (isinstance(value, str) and value.strip().casefold() in _SECRET):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError("Amtliche Anzahl muss eine Ganzzahl oder ein Sperrzeichen sein.")
    number = int(str(value).replace(".", "").strip())
    if number < 0:
        raise ValueError("Amtliche Anzahl darf nicht negativ sein.")
    return number


def coverage(
    found: Iterable[_Row],
    official: Iterable[_Row],
    *,
    level: int,
    digits: int,
    min_ratio: float,
) -> list[CoverageRow]:
    """Vergleicht Zählungen; ``below`` ist None, wenn die amtliche Zahl fehlt oder gesperrt ist.

    ``min_ratio`` setzt der Aufrufer fachlich fest; das Paket nennt keinen Schwellenwert.
    Amtliche Zeilen brauchen ``Quelle`` und ``Stichtag``.
    """
    if not 0 < min_ratio <= 1:
        raise ValueError("min_ratio muss zwischen 0 und 1 liegen.")
    counts = Counter(_key(r, level, digits) for r in found)
    result = []
    for row in official:
        key = _key(row, level, digits)
        number = _official(row.get("Anzahl"))
        source, date = str(row.get("Quelle", "")).strip(), str(row.get("Stichtag", "")).strip()
        if not source or not date:
            raise ValueError("Amtliche Zeile ohne Quelle oder Stichtag.")
        ratio = counts[key] / number if number else None
        below = None if ratio is None else ratio < min_ratio
        result.append(CoverageRow(*key, counts.pop(key, 0), number, ratio, below, source, date))
    result.extend(
        CoverageRow(*key, n, None, None, None, "", "") for key, n in sorted(counts.items())
    )
    return result


@dataclass(frozen=True)
class ReviewSample:
    """Zufallsauswahl mit Seed; wiederholbar bei gleicher Grundgesamtheit."""

    ids: tuple[str, ...]
    seed: int
    population: int
    allocation: tuple[tuple[str, int], ...]


def review_sample(
    ids: Iterable[str],
    *,
    seed: int,
    size: int | None = None,
    strata: Mapping[str, str] | None = None,
    allocation: Mapping[str, int] | None = None,
) -> ReviewSample:
    """Einfache oder geschichtete Zufallsstichprobe ohne Zurücklegen.

    Für die geschichtete Auswahl ``strata`` (ID → Schicht) und eine fertige ``allocation``
    übergeben, etwa aus ``auditcore_sampling.stratified_allocation``.
    """
    population = sorted(dict.fromkeys(ids))
    rng = random.Random(seed)
    if strata is None:
        if size is None or allocation is not None:
            raise ValueError("Ohne Schichten ist genau size anzugeben.")
        if not 0 <= size <= len(population):
            raise ValueError("Stichprobe größer als Grundgesamtheit.")
        return ReviewSample(tuple(rng.sample(population, size)), seed, len(population), ())
    if allocation is None or size is not None:
        raise ValueError("Mit Schichten ist genau allocation anzugeben.")
    if missing := [i for i in population if i not in strata]:
        raise ValueError(f"Ohne Schicht: {missing[:5]}")
    chosen: list[str] = []
    for stratum, n in sorted(allocation.items()):
        members = [i for i in population if strata[i] == stratum]
        if not 0 <= n <= len(members):
            raise ValueError(f"Zuteilung für {stratum} passt nicht zur Schicht.")
        chosen.extend(rng.sample(members, n))
    return ReviewSample(tuple(chosen), seed, len(population), tuple(sorted(allocation.items())))


@dataclass(frozen=True)
class Agreement:
    """Übereinstimmung automatischer Einstufung mit manueller Prüfung in der Stichprobe."""

    reviewed: int
    agreed: int
    low: float
    high: float
    method: str = "Wilson-Intervall, 95 %, z = 1,96"


def agreement(automatic: Mapping[str, str], manual: Mapping[str, str]) -> Agreement:
    """Anteil gleicher Einstufungen mit Wilson-Intervall; nur für ungewichtete Zufallsauswahl."""
    shared = [i for i in manual if i in automatic]
    if not shared:
        raise ValueError("Keine gemeinsam geprüften Profile.")
    n, k, z = len(shared), sum(automatic[i] == manual[i] for i in shared), 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return Agreement(n, k, max(0.0, centre - half), min(1.0, centre + half))

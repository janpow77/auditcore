"""Abdeckung gegen amtliche Zählungen und zufällige Prüfstichproben."""

import math
import random
import re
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


def _key(row: _Row, level: int, digits: int, *, exact: bool = False) -> tuple[str, str]:
    nuts = row.get("NUTS")
    if not isinstance(nuts, str) or "*" in nuts:
        raise ValueError("Konkrete NUTS-Kennung erforderlich.")
    region = _region(nuts)
    code = _code(str(row.get("WZ", "")))
    if not region or not code.isdigit():
        raise ValueError("NUTS und WZ erforderlich.")
    if exact and (len(region), len(code)) != (level, digits):
        raise ValueError("Amtliche Kennungen müssen exakt der Zielebene entsprechen.")
    if len(region) < level or len(code) < digits:
        raise ValueError("Fund gröber als die Zielebene.")
    return region[:level], code[:digits]


def _official(value: object) -> int | None:
    if value is None or (isinstance(value, str) and value.strip().casefold() in _SECRET):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError("Amtliche Anzahl muss eine Ganzzahl oder ein Sperrzeichen sein.")
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+|[1-9][0-9]{0,2}(?:\.[0-9]{3})+", text):
        raise ValueError("Nichtnegative ganze Anzahl ohne Dezimalstellen erforderlich.")
    return int(text.replace(".", ""))


def _reference(row: _Row) -> tuple[str, str]:
    source, date = row.get("Quelle"), row.get("Stichtag")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Amtliche Zeile ohne Quelle.")
    if type(date) not in (str, int) or not str(date).strip():
        raise ValueError("Amtliche Zeile ohne Stichtag.")
    return source.strip(), str(date).strip()


def _dimensions(level: int, digits: int, min_ratio: float) -> None:
    if type(level) is not int or not 2 <= level <= 5:
        raise ValueError("NUTS-Präfixlänge muss zwischen 2 und 5 liegen.")
    if type(digits) is not int or not 2 <= digits <= 5:
        raise ValueError("WZ-Stellenzahl muss zwischen 2 und 5 liegen.")
    if isinstance(min_ratio, bool) or not 0 < min_ratio <= 1:
        raise ValueError("min_ratio muss zwischen 0 und 1 liegen.")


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
    _dimensions(level, digits, min_ratio)
    counts = Counter(_key(r, level, digits) for r in found)
    result = []
    seen: set[tuple[str, str]] = set()
    for row in official:
        key = _key(row, level, digits, exact=True)
        if key in seen:
            raise ValueError(f"Mehrere amtliche Zeilen für {key}. Zielgröße vorab klären.")
        seen.add(key)
        number = _official(row.get("Anzahl"))
        source, date = _reference(row)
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
    if set(allocation) != {strata[i] for i in population}:
        raise ValueError("Alle vorhandenen Schichten zuteilen, gegebenenfalls explizit mit 0.")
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
    for key in shared:
        for label in (automatic[key], manual[key]):
            if not isinstance(label, str) or not label.strip():
                raise ValueError("Leere Entscheidung in der Stichprobe.")
    n, k, z = len(shared), sum(automatic[i] == manual[i] for i in shared), 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return Agreement(n, k, max(0.0, centre - half), min(1.0, centre + half))

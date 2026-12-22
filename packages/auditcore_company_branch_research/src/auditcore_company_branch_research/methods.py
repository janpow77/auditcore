"""Methodenverzeichnis und Messwert. Eine Quelle für Baustein, Bericht und Export."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

NOT_PROVEN = "nicht belegt"
# Vereinbarte Kennzeichnung kleiner Fallzahlen, keine statistische Schwelle.
SMALL_COUNT = 5
SMALL_SHARE = 20


@dataclass(frozen=True)
class Method:
    """Beschreibung einer Kennzahl in verständlicher Sprache, mit Fassung und Grenzen."""

    key: str
    name: str
    version: str
    was_gemessen: str
    wie_gemessen: str
    formel: str
    eingaben: tuple[str, ...]
    wertebereich: str
    lesehilfe: str
    qualitaet: str
    grenzen: str
    vorgesehener_zweck: str
    nicht_geeignet_fuer: str
    geaendert_am: str


@dataclass(frozen=True)
class Reference:
    """Fundstelle eines Messwerts mit kurzem Auszug oder Kennung."""

    quelle: str
    fundstelle: str = ""
    auszug: str = ""


@dataclass(frozen=True)
class Measure:
    """Ein Messwert mit Methode und Belegen. ``wert`` None bedeutet nicht belegt, nie 0."""

    wert: float | int | None
    zaehler: int | None
    nenner: int | None
    method_key: str
    method_version: str
    belege: tuple[Reference, ...] = ()
    hinweis: str = ""
    # Worauf sich der Wert bezieht, etwa Kreis, Tätigkeitsfeld oder ein Paar von Einrichtungen.
    bezug: tuple[str, ...] = ()
    einzelwerte: tuple[tuple[str, float | int | None], ...] = ()

    def __post_init__(self) -> None:
        method(self.method_key)


@lru_cache(maxsize=1)
def methods() -> tuple[Method, ...]:
    """Alle Methoden in der Reihenfolge des Verzeichnisses."""
    path = files("auditcore_company_branch_research").joinpath("data").joinpath("methods.json")
    return tuple(
        Method(**{**raw, "eingaben": tuple(raw["eingaben"])})
        for raw in json.loads(path.read_text(encoding="utf-8"))
    )


def method(key: str) -> Method:
    """Methode zu einer Kennzahl. Ohne Eintrag gibt es keine Kennzahl."""
    for entry in methods():
        if entry.key == key:
            return entry
    raise ValueError(f"Keine Methode mit dem Schlüssel {key}.")


def measure(
    key: str,
    value: float | int | None,
    *,
    count: int | None = None,
    total: int | None = None,
    subject: tuple[str, ...] = (),
    evidence: Iterable[Reference] = (),
    parts: Iterable[tuple[str, float | int | None]] = (),
    notes: Iterable[str] = (),
) -> Measure:
    """Messwert in der geltenden Fassung seiner Methode."""
    return Measure(
        wert=value,
        zaehler=count,
        nenner=total,
        method_key=key,
        method_version=method(key).version,
        belege=tuple(dict.fromkeys(evidence)),
        hinweis="; ".join(note for note in notes if note),
        bezug=subject,
        einzelwerte=tuple(parts),
    )


def small_count(count: int) -> str:
    """Hinweis auf eine kleine Anzahl oder leer."""
    return f"kleine Fallzahl: {count}" if count < SMALL_COUNT else ""


def share(
    key: str,
    count: int,
    total: int,
    *,
    subject: tuple[str, ...] = (),
    evidence: Iterable[Reference] = (),
    parts: Iterable[tuple[str, float | int | None]] = (),
    notes: Iterable[str] = (),
) -> Measure:
    """Anteil mit Zähler und Nenner. Ohne Nenner bleibt der Wert offen."""
    note = f"kleine Fallzahl: {total}" if total < SMALL_SHARE else ""
    return measure(
        key,
        count / total if total else None,
        count=count,
        total=total,
        subject=subject,
        evidence=evidence,
        parts=parts,
        notes=[note if total else NOT_PROVEN, *notes],
    )

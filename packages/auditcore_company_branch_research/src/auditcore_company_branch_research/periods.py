"""Zeitvergleich zweier Bestände: neu entstanden ist etwas anderes als neu entdeckt."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date

from .methods import Measure, Reference, measure

_NEW = {"gruendung": "neu entstanden", "zuzug": "zugezogen"}
_GONE = {"schliessung": "geschlossen", "wegzug": "weggezogen"}
FOUND, UNCLEAR = "neu entdeckt", "Abgang ungeklärt"


@dataclass(frozen=True)
class Event:
    """Belegtes Ereignis einer Einrichtung mit Datum und Nachweis."""

    key: str
    kind: str
    day: date
    source: str

    def __post_init__(self) -> None:
        if self.kind not in {**_NEW, **_GONE} or not self.source.strip():
            raise ValueError(
                "Ereignis muss gruendung, zuzug, schliessung oder wegzug mit Nachweis sein."
            )


@dataclass(frozen=True)
class Snapshot:
    """Bestand an einem Stichtag, erhoben mit einer Fassung der Suchregeln."""

    day: date
    keys: frozenset[str]
    rules_version: str


def _reasons(
    keys: Iterable[str], events: Mapping[str, list[Event]], labels: Mapping[str, str], other: str
) -> dict[str, list[Reference]]:
    """Je Einrichtung genau ein Grund; ohne passendes Ereignis bleibt er offen."""
    found: dict[str, list[Reference]] = {label: [] for label in (*labels.values(), other)}
    for key in sorted(keys):
        event = next((e for e in events.get(key, []) if e.kind in labels), None)
        if event is None:
            found[other].append(Reference("", key))
        else:
            day = event.day.isoformat()
            found[labels[event.kind]].append(Reference(event.source, key, f"Ereignis am {day}"))
    return found


def period_compare(
    before: Snapshot, after: Snapshot, events: Iterable[Event] = ()
) -> tuple[Measure, ...]:
    """Bestandsrechnung zwischen zwei Stichtagen. Jede Zeile nennt die Schlüssel als Beleg.

    Ereignisse zählen nur, wenn sie nach dem ersten und bis zum zweiten Stichtag liegen.
    """
    if before.day >= after.day:
        raise ValueError("Der zweite Stichtag muss nach dem ersten liegen.")
    dated: dict[str, list[Event]] = defaultdict(list)
    for event in sorted(events, key=lambda e: (e.day, e.kind, e.source)):
        if before.day < event.day <= after.day:
            dated[event.key].append(event)
    changes = {
        **_reasons(after.keys - before.keys, dated, _NEW, FOUND),
        **_reasons(before.keys - after.keys, dated, _GONE, UNCLEAR),
    }
    same = before.rules_version == after.rules_version
    note = "" if same else f"Suchregeln geändert: {before.rules_version} → {after.rules_version}"
    rows: list[tuple[str, int, list[Reference]]] = [
        (f"Bestand am {before.day.isoformat()}", len(before.keys), []),
        *((label, len(found), found) for label, found in changes.items()),
        (f"Bestand am {after.day.isoformat()}", len(after.keys), []),
    ]
    return tuple(
        measure("zeitvergleich", n, count=n, subject=(label,), evidence=found, notes=[note])
        for label, n, found in rows
    )

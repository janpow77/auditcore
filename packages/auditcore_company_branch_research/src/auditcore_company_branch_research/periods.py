"""Zeitvergleich zweier Bestände: neu entstanden ist etwas anderes als neu entdeckt."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date

from .decisions import KeyIndex, split_name
from .methods import Measure, Reference, measure

# Reihenfolge ist Vorrang: Eine Gründung erklärt den Zugang besser als eine Regeländerung.
_NEW = {
    "gruendung": "gegründet",
    "zuzug": "zugezogen",
    "neu_im_fach": "neu im Fach",
    "regelaenderung": "Regeländerung, Zugang",
    "entdeckung": "neu entdeckt",
}
_GONE = {
    "schliessung": "beendet",
    "wegzug": "weggezogen",
    "fehlaufnahme": "Fehlaufnahme",
    "regelaenderung": "Regeländerung, Abgang",
}
FOUND, MISSING = "neu entdeckt", "nicht mehr gefunden"
NOT_CLOSED = "„nicht mehr gefunden“ ist keine Schließung"
REGROUPED = "Zuordnung geändert"


@dataclass(frozen=True)
class Event:
    """Belegtes Ereignis einer Einrichtung mit Datum und Nachweis."""

    key: str
    kind: str
    day: date
    source: str

    def __post_init__(self) -> None:
        if self.kind not in {**_NEW, **_GONE} or not self.source.strip():
            raise ValueError("Ereignis braucht eine bekannte Art und einen Nachweis.")


@dataclass(frozen=True)
class Proof:
    """Datum mit Nachweis."""

    day: date
    source: str


@dataclass(frozen=True)
class History:
    """Belegte Zeitangaben einer Einrichtung. Fehlende Angaben bleiben None."""

    key: str
    gegruendet_am: Proof | None = None
    erstmals_entdeckt_am: Proof | None = None
    fachlich_seit: Proof | None = None
    beendet_am: Proof | None = None

    def events(self) -> tuple[Event, ...]:
        """Ereignisse für period_compare."""
        dates = (
            ("gruendung", self.gegruendet_am),
            ("entdeckung", self.erstmals_entdeckt_am),
            ("neu_im_fach", self.fachlich_seit),
            ("schliessung", self.beendet_am),
        )
        return tuple(Event(self.key, kind, p.day, p.source) for kind, p in dates if p)


@dataclass(frozen=True)
class Snapshot:
    """Bestand an einem Stichtag. Je Einrichtung ein Eintrag mit allen Candidate.keys."""

    day: date
    entries: tuple[tuple[str, ...], ...]
    rules_version: str

    def __post_init__(self) -> None:
        if any(isinstance(entry, str) or not entry for entry in self.entries):
            raise ValueError("Je Einrichtung alle Schlüssel aus Candidate.keys angeben.")


def _index(entries: Iterable[tuple[str, ...]]) -> tuple[KeyIndex, dict[str, set[str]]]:
    index = KeyIndex()
    places: dict[str, set[str]] = defaultdict(set)
    for entry in entries:
        index.add(entry)
        for name, place in filter(None, map(split_name, entry)):
            places[name].add(place)
    return index, places


def _groups(before: Snapshot, after: Snapshot) -> list[tuple[list[int], list[int]]]:
    """Einträge beider Stände, die über irgendeinen Schlüssel zusammengehören."""
    index, _ = _index(after.entries)
    _, places = _index(before.entries)
    groups: list[tuple[set[int], set[int]]] = []
    for number, entry in enumerate(before.entries):
        found = set(index.find(entry, places))
        old = {number}
        for group in [group for group in groups if group[1] & found]:
            groups.remove(group)
            old |= group[0]
            found |= group[1]
        groups.append((old, found))
    known = set().union(*(found for _, found in groups))
    new: list[tuple[list[int], list[int]]] = [
        ([], [i]) for i in range(len(after.entries)) if i not in known
    ]
    return [(sorted(old), sorted(found)) for old, found in groups] + new


def _reasons(
    entries: Iterable[tuple[str, ...]],
    events: Mapping[str, list[Event]],
    labels: Mapping[str, str],
    other: str,
) -> dict[str, list[Reference]]:
    """Je Einrichtung genau ein Grund; ohne passendes Ereignis bleibt er offen."""
    found: dict[str, list[Reference]] = {label: [] for label in (*labels.values(), other)}
    order = list(labels)
    for keys in sorted(entries):
        matching = (e for key in keys for e in events.get(key, []) if e.kind in labels)
        event = min(matching, key=lambda e: (order.index(e.kind), e.day, e.source), default=None)
        if event is None:
            found[other].append(Reference("", keys[0]))
        else:
            day = event.day.isoformat()
            found[labels[event.kind]].append(Reference(event.source, keys[0], f"Ereignis am {day}"))
    return found


def period_compare(
    before: Snapshot, after: Snapshot, events: Iterable[Event] = ()
) -> tuple[Measure, ...]:
    """Bestandsrechnung zwischen zwei Stichtagen. Jede Zeile nennt die Schlüssel als Beleg.

    Verglichen wird über alle Schlüssel einer Einrichtung. Ereignisse zählen nur, wenn sie
    nach dem ersten und bis zum zweiten Stichtag liegen.
    """
    if before.day >= after.day:
        raise ValueError("Der zweite Stichtag muss nach dem ersten liegen.")
    dated: dict[str, list[Event]] = defaultdict(list)
    for event in events:
        if before.day < event.day <= after.day:
            dated[event.key].append(event)
    groups = _groups(before, after)
    added = [after.entries[i] for old, new in groups if not old for i in new]
    gone = [before.entries[i] for old, new in groups if not new for i in old]
    moved = [(o, n) for o, n in groups if o and n and len(o) != len(n)]
    changes = {**_reasons(added, dated, _NEW, FOUND), **_reasons(gone, dated, _GONE, MISSING)}
    same = before.rules_version == after.rules_version
    note = "" if same else f"Suchregeln geändert: {before.rules_version} → {after.rules_version}"
    regrouped = [Reference("", after.entries[i][0]) for _, new in moved for i in new]
    rows: list[tuple[str, int, list[Reference]]] = [
        (f"Bestand am {before.day.isoformat()}", len(before.entries), []),
        *((label, len(found), found) for label, found in changes.items()),
        (REGROUPED, sum(len(new) - len(old) for old, new in moved), regrouped),
        (f"Bestand am {after.day.isoformat()}", len(after.entries), []),
    ]
    return tuple(
        measure(
            "zeitvergleich",
            n,
            count=n,
            subject=(label,),
            evidence=found,
            notes=[note, NOT_CLOSED if label == MISSING and n else ""],
        )
        for label, n, found in rows
    )

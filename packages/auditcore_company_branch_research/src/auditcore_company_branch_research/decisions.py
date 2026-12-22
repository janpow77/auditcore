"""Frühere Entscheidungen wiederfinden und mit den heutigen Belegen vergleichen."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from .names import listed
from .places import best_gap, compatible, gap_note, place_gap, place_text, same_place
from .rules import NO_ACTIVITY_KINDS, STRENGTHS, Hit

_Row = Mapping[str, object]
DECIDED = ("abgelehnt", "zurueckgestellt")
NEW_RULES = "Neue Regelfassung: derselbe Beleg wird jetzt stärker bewertet"


def rank(strength: str) -> int:
    """Reihenfolge der Stärken; ohne Treffer der letzte Platz."""
    return STRENGTHS.index(strength) if strength in STRENGTHS else len(STRENGTHS)


def strongest(hits: Iterable[Hit]) -> str:
    """Stärkster Grund oder leer."""
    return min((hit.strength for hit in hits), key=rank, default="")


@dataclass(frozen=True, order=True)
class Mark:
    """Ein Beleg: Kennung der Fundstelle, Inhalt und Stärke ohne Name und Verzeichnis."""

    code: str
    content: str
    strength: str

    @classmethod
    def of(cls, code: str, content: str, hits: Iterable[Hit]) -> "Mark":
        """Name und Verzeichniseintrag belegen keine Tätigkeit und legen nicht erneut vor."""
        return cls(code, content, strongest(h for h in hits if h.kind not in NO_ACTIVITY_KINDS))

    @classmethod
    def read(cls, text: object) -> "Mark":
        """Liest einen gespeicherten Eintrag aus Candidate.evidence."""
        parts = text.split(":") if isinstance(text, str) else []
        if len(parts) != 3 or not parts[0] or parts[2] not in ("", *STRENGTHS):
            raise ValueError("Entscheidung braucht evidence aus Candidate.evidence.")
        return cls(*parts)

    def __str__(self) -> str:
        return f"{self.code}:{self.content}:{self.strength}"


@dataclass(frozen=True)
class Decision:
    """Geprüfte Entscheidung über einen Kandidaten."""

    status: str
    keys: tuple[str, ...]
    decided_at: datetime
    evidence: tuple[Mark, ...]
    names: tuple[str, ...]


def _strings(row: _Row, key: str) -> tuple[str, ...]:
    value = row.get(key)
    if (
        not isinstance(value, (tuple, list))
        or not value
        or not all(isinstance(entry, str) for entry in value)
    ):
        raise ValueError(f"Entscheidung braucht {key} aus dem Kandidaten.")
    return tuple(value)


def _moment(value: object) -> datetime:
    try:
        found = datetime.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError("Entscheidung braucht decided_at als ISO-Zeitpunkt.") from exc
    return found if found.tzinfo else found.replace(tzinfo=UTC)


def read_decisions(rows: Mapping[str, _Row]) -> tuple[Decision, ...]:
    """Prüft gespeicherte Entscheidungen. Unvollständige werden nie still übergangen."""
    result = []
    for key, row in rows.items():
        status = row.get("status")
        if status not in DECIDED:
            raise ValueError("Entscheidung muss abgelehnt oder zurueckgestellt sein.")
        result.append(
            Decision(
                status=str(status),
                keys=tuple(dict.fromkeys((key, *_strings(row, "keys")))),
                decided_at=_moment(row.get("decided_at")),
                evidence=tuple(map(Mark.read, _strings(row, "evidence"))),
                names=_strings(row, "names"),
            )
        )
    return tuple(result)


def split_name(key: str) -> tuple[str, str] | None:
    """Name und Ort eines Namensschlüssels, sonst None."""
    kind, _, rest = key.partition("|")
    name, _, place = rest.partition("|")
    return (name, place) if kind == "name" else None


def _systems(keys: Iterable[str]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)
    for key in keys:
        if key.startswith("id|"):
            found[key.rpartition("|")[0]].add(key)
    return found


def _conflict(left: Iterable[str], right: Iterable[str]) -> bool:
    """Dieselbe Quelle führt beide unter verschiedenen Kennungen."""
    first, second = _systems(left), _systems(right)
    return any(first[system].isdisjoint(second[system]) for system in first.keys() & second.keys())


@dataclass
class KeyIndex:
    """Findet Einträge über Kennung oder Name und Ort. Ungenaue Orte zählen nur eindeutig."""

    entries: list[tuple[str, ...]] = field(default_factory=list)
    _keys: dict[str, set[int]] = field(default_factory=lambda: defaultdict(set))
    _places: dict[str, dict[str, set[int]]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(set))
    )

    def add(self, keys: Iterable[str]) -> None:
        """Nimmt alle Schlüssel einer Einrichtung auf."""
        entry, position = tuple(keys), len(self.entries)
        self.entries.append(entry)
        for key in entry:
            self._keys[key].add(position)
            named = split_name(key)
            if named:
                self._places[named[0]][named[1]].add(position)

    def _by_place(self, name: str, place: str, current: Iterable[str]) -> set[int]:
        stored = self._places.get(name, {})
        return {
            position
            for other, positions in stored.items()
            if same_place(place, other, current, stored)
            for position in positions
        }

    def find(self, keys: tuple[str, ...], places: Mapping[str, Iterable[str]]) -> list[int]:
        """Positionen aller zutreffenden Einträge; ``places`` nennt die heutigen Orte je Name."""
        found: set[int] = set()
        for key in keys:
            found |= self._keys.get(key, set())
            named = split_name(key)
            if named:
                found |= self._by_place(*named, places[named[0]])
        return sorted(p for p in found if not _conflict(keys, self.entries[p]))

    def elsewhere(self, keys: tuple[str, ...]) -> dict[tuple[str, str], set[int]]:
        """Gleichnamige Einträge mit anderer Ortsangabe: Name und Ort mit den Positionen."""
        own = {named for key in keys if (named := split_name(key))}
        return {
            (name, place): positions
            for name in {name for name, _ in own}
            for place, positions in self._places.get(name, {}).items()
            if (name, place) not in own
        }


def key_gap(entry: Iterable[str], keys: tuple[str, ...]) -> int:
    """Wie place_gap für gespeicherte Schlüssel; ein gleicher Schlüssel ist immer genau."""
    stored = set(entry)
    if not stored.isdisjoint(keys):
        return 0
    names = [named for key in keys if (named := split_name(key))]
    old = [named for key in stored if (named := split_name(key))]
    return best_gap(
        place_gap([before], [place])
        for name, place in names
        for other, before in old
        if name == other and compatible(place, before)
    )


def latest(decisions: Iterable[Decision]) -> Decision:
    """Die jüngste Entscheidung gilt."""
    return max(decisions, key=lambda d: (d.decided_at, d.keys))


def verdict(decisions: list[Decision], marks: Iterable[Mark]) -> tuple[str, str]:
    """Stand und Hinweis. Die jüngste Entscheidung gilt, die Belege aller sind bekannt.

    Eine Ablehnung wird neu vorgelegt, wenn ein Beleg hinzukommt oder stärker wird und
    mindestens so stark ist wie der stärkste damals bekannte. Treffer im Namen und
    Verzeichniseinträge zählen nicht.
    """
    last = latest(decisions)
    if last.status != "abgelehnt":
        return last.status, ""
    known: dict[str, list[Mark]] = defaultdict(list)
    for decision in decisions:
        for mark in decision.evidence:
            known[mark.code].append(mark)
    floor = min((rank(m.strength) for found in known.values() for m in found), default=0)
    note = ""
    for mark in marks:
        before = known.get(mark.code, [])
        if not mark.strength or rank(mark.strength) > floor:
            continue
        if before and rank(mark.strength) >= min(rank(m.strength) for m in before):
            continue
        if mark.content not in {m.content for m in before}:
            return "neuer_beleg", ""
        note = NEW_RULES
    return ("neuer_beleg", note) if note else ("abgelehnt", "")


class History:
    """Entscheidungen und Schlüssel früherer Läufe."""

    def __init__(self, decisions: Mapping[str, _Row], previous: Iterable[tuple[str, ...]]) -> None:
        self.decisions = read_decisions(decisions)
        self.decided, self.seen = KeyIndex(), KeyIndex()
        for decision in self.decisions:
            self.decided.add(decision.keys)
        for keys in previous:
            self.seen.add(keys)

    def status(
        self,
        keys: tuple[str, ...],
        places: Mapping[str, Iterable[str]],
        marks: Iterable[Mark],
        names: set[str],
    ) -> tuple[str, list[str]]:
        """Stand eines Kandidaten außerhalb des Bestands und die Hinweise dazu."""
        found = [self.decisions[i] for i in self.decided.find(keys, places)]
        if not found:
            return self._undecided(keys, places)
        status, note = verdict(found, marks)
        decided = {name for decision in found for name in decision.names}
        other = "" if decided & names else "Entscheidung betraf: " + listed(decided)
        vague = gap_note("in der Entscheidung", key_gap(latest(found).keys, keys))
        return status, [text for text in (note, other, *vague) if text]

    def _undecided(
        self, keys: tuple[str, ...], places: Mapping[str, Iterable[str]]
    ) -> tuple[str, list[str]]:
        """Ohne Entscheidung, mit Hinweis auf gleichnamige Einträge mit anderem Ort."""
        before = [self.seen.entries[i] for i in self.seen.find(keys, places)]
        notes = gap_note("im früheren Lauf", best_gap(key_gap(entry, keys) for entry in before))
        decided = {
            f"{name} ({place_text(place)})"
            for (_, place), positions in self.decided.elsewhere(keys).items()
            for position in positions
            for name in self.decisions[position].names
        }
        text = "Klären, gleicher Name {} mit anderer Ortsangabe: "
        if decided:
            notes.append(text.format("in einer Entscheidung") + listed(decided))
        elif not before and (earlier := self.seen.elsewhere(keys)):
            found = (f"{name} ({place_text(place)})" for name, place in earlier)
            notes.append(text.format("im früheren Lauf") + listed(found))
        return ("bekannt_offen" if before else "neu"), notes

"""Eine Zeile je Einrichtung mit Belegen, Gründen und Stand der Entscheidung."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256

from .core import _words
from .decisions import KeyIndex, Mark, key_gap, latest, rank, read_decisions, strongest, verdict
from .names import company_key, entry_name, listed, name_notes, name_parts
from .organisations import _key, field_text, organisation
from .places import compatible, gap_note, has_town, one_place, place_gap, place_key, resolve
from .rules import PLACE_DIRECTORY, Hit, contributions

_Row = Mapping[str, object]
STATUSES = ("im_bestand", "neu", "bekannt_offen", "abgelehnt", "zurueckgestellt", "neuer_beleg")
_YEAR_FIELDS = ("Jahr", "Gewährt", "Bewilligungsdatum", "Laufzeit_von")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_CONTENT = ("Projekt", "Suchtext", "Projektziel", "LPS_Code", "Patentklassen", "Fachklassifikation")


@dataclass(frozen=True)
class Candidate:
    """Vorschlag zur Sichtung. ``points`` sortiert nur und schließt nichts aus."""

    key: str
    # Hauptschlüssel und weitere; Entscheidungen und frühere Läufe gelten für jeden davon.
    keys: tuple[str, ...]
    name: str
    names: tuple[str, ...]
    places: tuple[str, ...]
    regions: tuple[str, ...]
    kind: str
    sources: tuple[str, ...]
    urls: tuple[str, ...]
    evidence_count: int
    last_year: int | None
    hits: tuple[Hit, ...]
    strength: str
    points: int
    # Je Beleg Fundstelle, Inhalt und Stärke als Kennung; unverändert in die Entscheidung legen.
    evidence: tuple[str, ...]
    evidence_hash: str
    status: str
    inventory: tuple[str, ...]
    notes: tuple[str, ...]
    # Vor der Aufnahme zu klären, der Grund steht in notes.
    clarify: bool = False


@dataclass(frozen=True)
class _Item:
    """Eine Registerzeile mit den Angaben, die für das Zusammenfassen gebraucht werden."""

    original: str
    display: str
    place: str
    region: str
    kind: str
    source: str
    url: str
    year: int | None
    hits: tuple[Hit, ...]
    code: str
    content: str
    name_key: str
    place_key: str
    organisation_id: str


def _hits(value: object) -> tuple[Hit, ...]:
    if value is None:
        return ()
    if not isinstance(value, (tuple, list)) or not all(isinstance(hit, Hit) for hit in value):
        raise TypeError("Treffer erfordert die Ergebnisse von match_row.")
    return tuple(value)


def _year(row: _Row) -> int | None:
    for field in _YEAR_FIELDS:
        match = _YEAR.search(str(row.get(field)))
        if match:
            return int(match.group())
    return None


def _identifier(value: object) -> str:
    return str(value).strip() if type(value) in (str, int) else ""


def _digest(*parts: str) -> str:
    return sha256("\x1f".join(parts).encode()).hexdigest()[:24]


def _content(row: _Row) -> str:
    values = [row.get(field) for field in _CONTENT]
    texts = (" ".join(map(str, v)) if isinstance(v, (tuple, list)) else str(v) for v in values)
    return _digest(*("" if v is None else _words(t) for v, t in zip(values, texts, strict=True)))


def _item(row: _Row) -> _Item:
    recipient, executing = field_text(row, "Name"), field_text(row, "Ausführende_Stelle")
    original = executing or recipient
    if not _words(original):
        raise ValueError("Name fehlt.")
    body = organisation(row)
    url = field_text(row, "Quelle")
    source = field_text(row, "Quellsystem") or url
    content = _content(row)
    reference = _identifier(row.get("Fundstelle"))
    # Die Kennung gehört zum Empfänger, nicht zu einer abweichenden ausführenden Stelle.
    own = not executing or _key(executing) == _key(recipient)
    number = _identifier(row.get("Organisations_ID")) if own else ""
    return _Item(
        original=original,
        display=body.name,
        place=body.place,
        region=field_text(row, "Ausführende_NUTS", "NUTS").upper(),
        kind=body.kind,
        source=source,
        url=url,
        year=_year(row),
        hits=_hits(row.get("Treffer")),
        code=_digest(source, *((reference,) if reference else (url, _words(original), content))),
        content=content,
        name_key=company_key(body.name),
        place_key=place_key(body.place),
        organisation_id=f"id|{source}|{number}" if number else "",
    )


def _items(rows: Iterable[_Row]) -> list[_Item]:
    result = []
    for i, row in enumerate(rows, 1):
        try:
            result.append(_item(row))
        except ValueError as exc:
            raise ValueError(f"Zeile {i}: {exc}") from exc
    return result


_Places = Mapping[str, Mapping[str, str]]


def _node(item: _Item, places: _Places) -> str:
    return f"name|{item.name_key}|{places[item.name_key][item.place_key]}"


def _find(parents: dict[str, str], key: str) -> str:
    while parents.setdefault(key, key) != key:
        key = parents[key]
    return key


def _links(items: list[_Item], context: "_Context") -> dict[str, str]:
    """Verbindet Kennung und Name, solange der Name je Quelle nur eine Kennung trägt."""
    codes: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for item in items:
        # Eine mehrdeutige Ortsangabe darf zwei Kennungen nicht verbinden.
        if item.organisation_id and item.place_key not in context.unclear[item.name_key]:
            codes[_node(item, context.resolved)][item.source].add(item.organisation_id)
    parents: dict[str, str] = {}
    for node, systems in codes.items():
        if any(len(found) > 1 for found in systems.values()):
            continue
        for code in sorted(c for found in systems.values() for c in found):
            left, right = sorted((_find(parents, node), _find(parents, code)))
            parents[right] = left
    return parents


def _groups(items: list[_Item], context: "_Context") -> list[tuple[tuple[str, ...], list[_Item]]]:
    """Einrichtungen mit Hauptschlüssel und weiteren Schlüsseln."""
    parents = _links(items, context)
    groups: dict[str, list[_Item]] = defaultdict(list)
    for item in items:
        groups[_find(parents, item.organisation_id or _node(item, context.resolved))].append(item)
    keys: dict[str, set[str]] = defaultdict(set)
    for key in list(parents):
        keys[_find(parents, key)].add(key)
    return [((root, *sorted(keys[root] - {root})), found) for root, found in groups.items()]


def _marks(items: list[_Item]) -> tuple[Mark, ...]:
    found: dict[tuple[str, str], list[Hit]] = defaultdict(list)
    for item in items:
        found[item.code, item.content].extend(item.hits)
    return tuple(sorted(Mark.of(code, content, hits) for (code, content), hits in found.items()))


@dataclass(frozen=True)
class _Stock:
    """Eintrag des Bestands mit Name, Ort und, soweit vorhanden, Kennung einer Quelle."""

    name: str
    place: str
    code: str


class _Context:
    """Bestand, Entscheidungen, frühere Schlüssel und heutige Orte je Name."""

    def __init__(
        self,
        items: list[_Item],
        inventory: Iterable[str | _Row],
        decisions: Mapping[str, _Row],
        previous: Iterable[tuple[str, ...]],
    ) -> None:
        self.shown: dict[str, set[str]] = defaultdict(set)
        given: dict[str, set[str]] = defaultdict(set)
        for item in items:
            self.shown[item.name_key].add(item.place)
            given[item.name_key].add(item.place_key)
        self.resolved: dict[str, dict[str, str]] = {}
        self.unclear: dict[str, set[str]] = {}
        for name, found in given.items():
            self.resolved[name], self.unclear[name] = resolve(found)
        self.places = {name: set(found.values()) for name, found in self.resolved.items()}
        self.stock: dict[str, list[_Stock]] = defaultdict(list)
        self.stock_codes: dict[str, set[_Stock]] = defaultdict(set)
        for entry in inventory:
            self._add_stock(entry)
        self.decisions = read_decisions(decisions)
        self.decided, self.seen = KeyIndex(), KeyIndex()
        for decision in self.decisions:
            self.decided.add(decision.keys)
        for keys in previous:
            self.seen.add(keys)

    def _add_stock(self, entry: str | _Row) -> None:
        row: _Row = {"Name": entry} if isinstance(entry, str) else entry
        name = entry_name(entry)
        number = _identifier(row.get("Organisations_ID"))
        code = f"id|{field_text(row, 'Quellsystem')}|{number}" if number else ""
        found = _Stock(name, field_text(row, "Ort"), code)
        self.stock[company_key(name)].append(found)
        self.stock_codes[code].add(found)

    def known(self, items: list[_Item], keys: tuple[str, ...]) -> tuple[set[_Stock], set[_Stock]]:
        """Bestand mit passender Kennung oder passendem Ort und Bestand an anderem Ort."""
        names = {key for i in items for key in (i.name_key, company_key(i.original))}
        places = {self.resolved[item.name_key][item.place_key] for item in items}
        same = {entry for key in keys for entry in self.stock_codes.get(key, ())}
        named_stock = {entry for name in names for entry in self.stock.get(name, ())} - same
        for entry in set(named_stock):
            if any(compatible(place_key(entry.place), place) for place in places):
                same.add(entry)
        return same, named_stock - same


def _place_notes(items: list[_Item], context: _Context) -> list[str]:
    own = {context.resolved[i.name_key][i.place_key] for i in items}
    others = {
        place
        for name in {item.name_key for item in items}
        for place in context.shown[name]
        if has_town(place_key(place))
        and not any(compatible(place_key(place), key) for key in own if key)
    }
    notes = ["Gleicher Name an anderem Ort: " + listed(others)] if others else []
    if not all(has_town(item.place_key) for item in items):
        notes.append("Ort in einzelnen Belegen offen" if any(map(has_town, own)) else "Ort offen")
    if any(has_town(item.place_key) and item.place_key not in own for item in items):
        notes.append("Ort in einzelnen Belegen ohne Zusatz oder Land")
    return notes


def _shared(items: list[_Item], entry: _Stock, context: _Context) -> bool:
    """Passt der Bestandseintrag auch zu einem anderen Ort als dem dieser Einrichtung?"""
    known = {place for item in items for place in context.places[item.name_key]}
    return not one_place(p for p in known if p and compatible(place_key(entry.place), p))


def _stock_notes(
    items: list[_Item], keys: tuple[str, ...], stock: set[_Stock], context: _Context
) -> list[str]:
    """Hinweis, wenn ohne Kennung der Ort fehlt, ungenauer ist oder mehrfach passt."""
    if any(entry.code in keys for entry in stock):
        return []
    if not one_place(place_key(entry.place) for entry in stock):
        return ["Klären, mehrere gleichnamige Bestandseinträge kommen in Frage"]
    if any(_shared(items, entry, context) for entry in stock):
        return ["Klären, Bestandseintrag passt zu mehreren Einrichtungen gleichen Namens"]
    if any(has_town(item.place_key) for item in items):
        places = {context.resolved[item.name_key][item.place_key] for item in items}
        return gap_note("im Bestand", place_gap((place_key(e.place) for e in stock), places))
    entries = {(name_parts(e.name).legal_form, place_key(e.place), e.code) for e in stock}
    forms = {name_parts(item.original).legal_form for item in items}
    if len(entries) > 1:
        return ["Klären, mehrere gleichnamige Bestandseinträge kommen in Frage"]
    if forms != {form for form, _, _ in entries}:
        return ["Klären, Ort offen und andere Rechtsform als im Bestand"]
    return ["Nur über den Namen dem Bestand zugeordnet, Ort offen"]


def _status(
    marks: tuple[Mark, ...], names: set[str], keys: tuple[str, ...], context: _Context
) -> tuple[str, list[str]]:
    found = [context.decisions[i] for i in context.decided.find(keys, context.places)]
    if not found:
        seen = [context.seen.entries[i] for i in context.seen.find(keys, context.places)]
        gap = min((key_gap(entry, keys) for entry in seen), default=0)
        return ("bekannt_offen" if seen else "neu"), gap_note("im früheren Lauf", gap)
    status, note = verdict(found, marks)
    decided = {name for decision in found for name in decision.names}
    other = "" if decided & names else "Entscheidung betraf: " + listed(decided)
    vague = gap_note("in der Entscheidung", key_gap(latest(found).keys, keys))
    return status, [text for text in (note, other, *vague) if text]


def _common(values: Iterable[str]) -> str:
    """Häufigster Wert, bei Gleichstand der alphabetisch erste."""
    counts = Counter(values)
    return min(counts, key=lambda value: (-counts[value], value), default="")


def _candidate(items: list[_Item], keys: tuple[str, ...], context: _Context) -> Candidate:
    marks = _marks(items)
    count = len({mark.code for mark in marks})
    hits = {hit for item in items for hit in item.hits}
    sources = tuple(sorted({item.source for item in items} - {""}))
    names = {item.original for item in items}
    stock, elsewhere = context.known(items, keys)
    status, notes = (
        ("im_bestand", _stock_notes(items, keys, stock, context))
        if stock
        else _status(marks, names, keys, context)
    )
    if elsewhere and not stock:
        found = (f"{entry.name} ({entry.place})" for entry in elsewhere)
        notes.append("Klären, gleicher Name im Bestand an anderem Ort: " + listed(found))
    if all(PLACE_DIRECTORY in {hit.term for hit in item.hits} for item in items) and not stock:
        notes.append("Klären, nur im Ortsverzeichnis gefunden")
    if any(item.place_key in context.unclear[item.name_key] for item in items):
        notes.append("Klären, Ortsangabe passt zu mehreren Einrichtungen gleichen Namens")
    if len({item.name_key for item in items}) > 1:
        notes.append("Verschiedene Namen unter einer Kennung")
    return Candidate(
        key=keys[0],
        keys=keys,
        name=_common(item.display for item in items),
        names=tuple(sorted(names)),
        places=tuple(sorted({item.place for item in items} - {""})),
        regions=tuple(sorted({item.region for item in items} - {""})),
        kind=_common(i.kind for i in items if i.kind != "klaerung") or "klaerung",
        sources=sources,
        urls=tuple(sorted({item.url for item in items} - {""})),
        evidence_count=count,
        last_year=max((item.year for item in items if item.year), default=None),
        hits=tuple(sorted(hits, key=lambda h: (rank(h.strength), h.kind, h.term))),
        strength=strongest(hits),
        points=sum(points for _, points in contributions(hits, count, len(sources))),
        evidence=tuple(map(str, marks)),
        evidence_hash=_digest(*(part for mark in marks for part in (mark.code, mark.content))),
        status=status,
        inventory=tuple(sorted({entry.name for entry in stock})),
        notes=(
            *name_notes(names | {entry.name for entry in stock}),
            *_place_notes(items, context),
            *notes,
        ),
        clarify=any(note.startswith("Klären") for note in notes),
    )


def group_candidates(
    rows: Iterable[_Row],
    *,
    inventory: Iterable[str | _Row] = (),
    decisions: Mapping[str, _Row] | None = None,
    previous: Iterable[tuple[str, ...]] = (),
) -> list[Candidate]:
    """Fasst Registerzeilen je Einrichtung zusammen und ordnet den Stand zu.

    ``rows`` sind Registerzeilen; ``Treffer`` enthält das Ergebnis von match_row. Maßgeblich
    ist die Organisations_ID der Quelle, sonst company_key und Ort. Gleiche Namen an
    verschiedenen Orten bleiben getrennt und tragen einen Hinweis.

    ``inventory`` enthält Namen oder Zeilen mit Name, Ort und optional Quellsystem mit
    Organisations_ID. ``decisions`` ordnet Candidate.key die Angaben status (abgelehnt oder
    zurueckgestellt), decided_at (ISO-Zeitpunkt) sowie keys, names und evidence des Kandidaten
    zu. ``previous`` enthält je Kandidat früherer Läufe das Tupel Candidate.keys.
    """
    earlier = list(previous)
    if isinstance(inventory, str) or any(isinstance(keys, str) for keys in earlier):
        raise TypeError("Bestand als Liste, frühere Schlüssel je Kandidat als Tupel übergeben.")
    items = _items(rows)
    context = _Context(items, inventory, decisions or {}, earlier)
    result = [_candidate(found, keys, context) for keys, found in _groups(items, context)]
    return sorted(result, key=lambda c: (-c.points, -(c.last_year or 0), c.name, c.key))

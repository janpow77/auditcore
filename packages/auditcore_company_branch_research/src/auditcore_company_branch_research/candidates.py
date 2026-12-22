"""Eine Zeile je Einrichtung mit Belegen, Gründen und Stand der Entscheidung."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256

from .core import _words
from .names import company_key, entry_name, legal_form
from .organisations import _key, field_text, organisation
from .rules import STRENGTHS, Hit

_Row = Mapping[str, object]
STATUSES = ("im_bestand", "neu", "bekannt_offen", "abgelehnt", "zurueckgestellt", "neuer_beleg")
_DECIDED = ("abgelehnt", "zurueckgestellt")
# Nur zum Sortieren: Schwache Gründe überholen zusammen keinen mittleren.
_POINTS = {"stark": 20, "mittel": 8, "schwach": 1}
_YEAR_FIELDS = ("Jahr", "Gewährt", "Bewilligungsdatum", "Laufzeit_von")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_PLACE = re.compile(
    r"^(?:d )?\d{5} |(?<=\w) (?:am|im|an der|a d|a|vor der|v d|main|lahn|hessen)\b.*$"
)
# Der Name war bei der Ablehnung schon bekannt und belegt deshalb nichts Neues.
_NAME_KINDS = frozenset({"fachwort_name", "namensbestandteil"})


@dataclass(frozen=True)
class Candidate:
    """Vorschlag zur Sichtung. ``points`` sortiert nur und schließt nichts aus."""

    key: str
    # Alle Schlüssel der Einrichtung; Entscheidungen und frühere Läufe gelten für jeden davon.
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
    # Kennung je Beleg, damit spätere Läufe einen neuen von einem bekannten Beleg trennen.
    evidence: tuple[str, ...]
    evidence_hash: str
    status: str
    inventory: tuple[str, ...]
    notes: tuple[str, ...]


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
    evidence: str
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
        match = _YEAR.search(str(row.get(field) or ""))
        if match:
            return int(match.group())
    return None


def _identifier(value: object) -> str:
    return str(value).strip() if type(value) in (str, int) else ""


def _evidence_id(row: _Row, source: str) -> str:
    """Kennung aus Quellsystem und Fundstelle, sonst aus dem Inhalt des Belegs."""
    reference = _identifier(row.get("Fundstelle"))
    fields = ("Quelle", "Name", "Ausführende_Stelle", "Projekt", "Suchtext")
    parts = [reference] if reference else [_words(field_text(row, field)) for field in fields]
    return sha256("\x1f".join([source, *parts]).encode()).hexdigest()[:24]


def _item(row: _Row) -> _Item:
    recipient, executing = field_text(row, "Name"), field_text(row, "Ausführende_Stelle")
    original = executing or recipient
    if not _words(original):
        raise ValueError("Name fehlt.")
    body = organisation(row)
    url = field_text(row, "Quelle")
    source = field_text(row, "Quellsystem") or url
    # Die Kennung gehört zum Empfänger, nicht zu einer abweichenden ausführenden Stelle.
    own = not executing or _key(executing) == _key(recipient)
    code = _identifier(row.get("Organisations_ID")) if own else ""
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
        evidence=_evidence_id(row, source),
        name_key=company_key(body.name),
        place_key=_place_key(body.place),
        organisation_id=f"id|{source}|{code}" if code else "",
    )


def _place_key(place: str) -> str:
    """„Frankfurt am Main“, „Frankfurt/Main“ und „Frankfurt a. M.“ sind derselbe Ort."""
    return _PLACE.sub("", _key(place))


def _items(rows: Iterable[_Row]) -> list[_Item]:
    result = []
    for i, row in enumerate(rows, 1):
        try:
            result.append(_item(row))
        except ValueError as exc:
            raise ValueError(f"Zeile {i}: {exc}") from exc
    return result


def _node(item: _Item, places: Mapping[str, set[str]]) -> str:
    """Name und Ort. Ohne Ort zählt die Zeile zum einzigen bekannten Ort dieses Namens."""
    known = places[item.name_key]
    place = item.place_key or (next(iter(known)) if len(known) == 1 else "")
    return f"name|{item.name_key}|{place}"


def _find(parents: dict[str, str], key: str) -> str:
    while parents.setdefault(key, key) != key:
        key = parents[key]
    return key


def _links(items: list[_Item], places: Mapping[str, set[str]]) -> dict[str, str]:
    """Verbindet Kennung und Name, solange der Name je Quelle nur eine Kennung trägt."""
    codes: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for item in items:
        if item.organisation_id:
            codes[_node(item, places)][item.source].add(item.organisation_id)
    parents: dict[str, str] = {}
    for node, systems in codes.items():
        if any(len(found) > 1 for found in systems.values()):
            continue
        for code in sorted(c for found in systems.values() for c in found):
            left, right = sorted((_find(parents, node), _find(parents, code)))
            parents[right] = left
    return parents


def _name_keys(keys: Iterable[str]) -> list[tuple[str, str, str]]:
    parts = [key.split("|") for key in keys if key.startswith("name|")]
    return [(kind, name, place) for kind, name, place in parts]


def _groups(items: list[_Item]) -> tuple[list[list[_Item]], list[tuple[str, ...]]]:
    places: dict[str, set[str]] = defaultdict(set)
    for item in items:
        places[item.name_key] |= {item.place_key} - {""}
    parents = _links(items, places)
    groups: dict[str, list[_Item]] = defaultdict(list)
    for item in items:
        groups[_find(parents, item.organisation_id or _node(item, places))].append(item)
    aliases: dict[str, set[str]] = {root: {root} for root in groups}
    for key in list(parents):
        aliases.setdefault(_find(parents, key), set()).add(key)
    # Ist nur ein Ort bekannt, gilt eine frühere Entscheidung ohne Ortsangabe weiter.
    for keys in aliases.values():
        keys |= {f"name|{n}|" for _, n, _ in _name_keys(keys) if len(places[n]) == 1}
    return list(groups.values()), [tuple(sorted(aliases[root])) for root in groups]


def _strength(hits: Iterable[Hit]) -> str:
    found = {hit.strength for hit in hits}
    return next((strength for strength in STRENGTHS if strength in found), "")


def _rank(strength: str) -> int:
    return STRENGTHS.index(strength) if strength in STRENGTHS else len(STRENGTHS)


def _points(hits: Iterable[Hit], evidence: int, sources: int) -> int:
    kinds = {hit.kind: hit.strength for hit in hits}
    extra = min(evidence - 1, 2) + (sources > 1)
    return sum(_POINTS[strength] for strength in kinds.values()) + extra


def _texts(value: object) -> set[str]:
    return {v for v in value if isinstance(v, str)} if isinstance(value, (tuple, list)) else set()


def _is_new(items: list[_Item], decision: _Row, evidence_hash: str) -> bool:
    """Neuer Beleg, der mindestens so stark ist wie der stärkste Grund bei der Ablehnung."""
    known = _texts(decision.get("evidence"))
    if not known and decision.get("evidence_hash") in (None, "", evidence_hash):
        return False
    hits = [h for i in items if i.evidence not in known for h in i.hits]
    strength = _strength(h for h in hits if h.kind not in _NAME_KINDS)
    return bool(strength) and _rank(strength) <= _rank(str(decision.get("strength") or ""))


def _decision(keys: tuple[str, ...], decisions: Mapping[str, _Row]) -> _Row | None:
    return next((decisions[key] for key in keys if key in decisions), None)


def _status(
    items: list[_Item], keys: tuple[str, ...], evidence_hash: str, context: "_Context"
) -> str:
    decision = _decision(keys, context.decisions)
    if decision is None:
        return "bekannt_offen" if context.previous.intersection(keys) else "neu"
    status = str(decision["status"])
    if status == "abgelehnt" and _is_new(items, decision, evidence_hash):
        return "neuer_beleg"
    return status


@dataclass(frozen=True)
class _Context:
    """Bestand, Entscheidungen und Schlüssel des letzten Laufs."""

    inventory: Mapping[str, tuple[tuple[str, str], ...]]
    decisions: Mapping[str, _Row]
    previous: frozenset[str]
    places: Mapping[str, frozenset[str]]


def _notes(
    items: list[_Item], known: Iterable[tuple[str, str]], context: _Context
) -> tuple[str, ...]:
    notes = []
    names = {item.original for item in items}
    if len({legal_form(name) for name in names | {name for name, _ in known}}) > 1:
        notes.append("Abweichende Rechtsform")
    if len({item.name_key for item in items}) > 1:
        notes.append("Verschiedene Namen unter einer Kennung")
    places = {item.place for item in items if item.place}
    keys = {_place_key(place) for place in places}
    others = {
        place
        for item in items
        for place in context.places[item.name_key]
        if _place_key(place) not in keys
    }
    if others:
        notes.append("Gleicher Name an anderem Ort: " + ", ".join(sorted(others)))
    if any(not item.place for item in items):
        notes.append("Ort in einzelnen Belegen offen" if places else "Ort offen")
    stock = {place for _, place in known if place}
    if stock and keys and not keys & {_place_key(place) for place in stock}:
        notes.append("Bestand nennt anderen Ort: " + ", ".join(sorted(stock)))
    return tuple(notes)


def _common(values: Iterable[str]) -> str:
    """Häufigster Wert, bei Gleichstand der alphabetisch erste."""
    counts = Counter(values)
    return min(counts, key=lambda value: (-counts[value], value), default="")


def _candidate(items: list[_Item], keys: tuple[str, ...], context: _Context) -> Candidate:
    evidence = tuple(sorted({item.evidence for item in items}))
    evidence_hash = sha256("\n".join(evidence).encode()).hexdigest()
    hits = {hit for item in items for hit in item.hits}
    sources = tuple(sorted({item.source for item in items} - {""}))
    own = {key for item in items for key in (item.name_key, company_key(item.original))}
    known = sorted({entry for key in own for entry in context.inventory.get(key, ())})
    return Candidate(
        key=keys[0],
        keys=keys,
        name=_common(item.display for item in items),
        names=tuple(sorted({item.original for item in items})),
        places=tuple(sorted({item.place for item in items} - {""})),
        regions=tuple(sorted({item.region for item in items} - {""})),
        kind=_common(i.kind for i in items if i.kind != "klaerung") or "klaerung",
        sources=sources,
        urls=tuple(sorted({item.url for item in items} - {""})),
        evidence_count=len(evidence),
        last_year=max((item.year for item in items if item.year), default=None),
        hits=tuple(sorted(hits, key=lambda h: (_rank(h.strength), h.kind, h.term))),
        strength=_strength(hits),
        points=_points(hits, len(evidence), len(sources)),
        evidence=evidence,
        evidence_hash=evidence_hash,
        status="im_bestand" if known else _status(items, keys, evidence_hash, context),
        inventory=tuple(sorted({name for name, _ in known})),
        notes=_notes(items, known, context),
    )


def _inventory(entries: Iterable[str | _Row]) -> dict[str, tuple[tuple[str, str], ...]]:
    if isinstance(entries, str):
        raise TypeError("Bestand als Liste übergeben.")
    found: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for entry in entries:
        name = entry_name(entry)
        place = "" if isinstance(entry, str) else field_text(entry, "Ort")
        found[company_key(name)].add((name, place))
    return {key: tuple(sorted(values)) for key, values in found.items()}


def _decisions(decisions: Mapping[str, _Row]) -> dict[str, _Row]:
    """Entscheidungen je Schlüssel, auch unter den mitgespeicherten weiteren Schlüsseln."""
    result: dict[str, _Row] = {}
    for decision in decisions.values():
        if decision.get("status") not in _DECIDED:
            raise ValueError("Entscheidung muss abgelehnt oder zurueckgestellt sein.")
        for alias in _texts(decision.get("keys")):
            result.setdefault(alias, decision)
    return {**result, **decisions}


def group_candidates(
    rows: Iterable[_Row],
    *,
    inventory: Iterable[str | _Row] = (),
    decisions: Mapping[str, _Row] | None = None,
    previous: Iterable[str] = (),
) -> list[Candidate]:
    """Fasst Registerzeilen je Einrichtung zusammen und ordnet den Stand zu.

    ``rows`` sind Registerzeilen; ``Treffer`` enthält das Ergebnis von match_row. Maßgeblich
    ist die Organisations_ID der Quelle, sonst company_key und Ort. Gleiche Namen an
    verschiedenen Orten bleiben getrennt und tragen einen Hinweis.

    ``inventory`` enthält Namen oder Zeilen mit Name und Ort. ``decisions`` ordnet einem
    Schlüssel aus Candidate.key status (abgelehnt oder zurueckgestellt) sowie keys, strength
    und evidence des Kandidaten bei der Entscheidung zu. ``previous`` nennt alle Schlüssel
    aus Candidate.keys früherer Läufe.
    """
    if isinstance(previous, str):
        raise TypeError("Frühere Schlüssel als Liste übergeben.")
    items = _items(rows)
    places: dict[str, set[str]] = defaultdict(set)
    for item in items:
        places[item.name_key] |= {item.place} - {""}
    context = _Context(
        _inventory(inventory),
        _decisions(decisions or {}),
        frozenset(previous),
        {key: frozenset(values) for key, values in places.items()},
    )
    groups, keys = _groups(items)
    result = [_candidate(g, k, context) for g, k in zip(groups, keys, strict=True)]
    return sorted(result, key=lambda c: (-c.points, -(c.last_year or 0), c.name, c.key))

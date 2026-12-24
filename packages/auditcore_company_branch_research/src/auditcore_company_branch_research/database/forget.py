"""Nimmt gelöschte Firmen und Belege der Firmendatenbank aus dem letzten Stand heraus."""

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import unquote

from ..decisions import split_name
from ..names import company_key
from ..places import compatible, place_key
from .findings import pack
from .messages import database_key, is_database_key

_SEARCHES = ("suche", "branchensuche")
_GONE = "gelöscht"


@dataclass(frozen=True)
class Numbers:
    """Kennungen von Firmen und Belegen eines Bestands."""

    firms: frozenset[str] = frozenset()
    records: frozenset[str] = frozenset()

    def __or__(self, other: "Numbers") -> "Numbers":
        return Numbers(self.firms | other.firms, self.records | other.records)

    def __sub__(self, other: "Numbers") -> "Numbers":
        return Numbers(self.firms - other.firms, self.records - other.records)

    def __bool__(self) -> bool:
        return bool(self.firms or self.records)


def _request(request: str) -> tuple[str, str]:
    """Endpunkt und Firma einer Anfrage; Suchen gelten für keine einzelne Firma."""
    _, name, path, *_ = json.loads(request)
    parts = str(path).split("/")
    return str(name), unquote(parts[2]) if len(parts) > 2 else ""


def _entries(page: object) -> list[dict[str, object]]:
    data = page.get("daten") if isinstance(page, Mapping) else None
    return [e for e in data if isinstance(e, dict)] if isinstance(data, list) else []


def _strings(value: object) -> list[str]:
    return [str(entry) for entry in value] if isinstance(value, list) else []


def _of_stock(page: object, stock: str) -> bool:
    return isinstance(page, Mapping) and page.get("bestand") == stock


def _mentioned(request: str, pages: Sequence[object]) -> Numbers:
    name, firm = _request(request)
    firms, records = {firm} - {""}, set()
    for entry in (entry for page in pages for entry in _entries(page)):
        if name in _SEARCHES:
            firms |= {str(entry["id"]), *_strings(entry.get("weitere_ids"))}
            records |= {str(entry.get("beleg_id") or "")} - {""}
        elif name == "belege":
            records.add(str(entry["id"]))
    return Numbers(frozenset(firms), frozenset(records))


def _without(entry: dict[str, object], gone: Numbers) -> dict[str, object]:
    """Treffer ohne gebündelte Firmen, die es nicht mehr gibt."""
    others = _strings(entry.get("weitere_ids"))
    if not gone.firms.isdisjoint(others):
        # Welcher Name zu welcher Kennung gehört, steht nicht dabei; deshalb fallen alle weg.
        kept = [number for number in others if number not in gone.firms]
        entry = {**entry, "weitere_ids": kept, "weitere_namen": []}
    return entry


def _pruned(pages: Sequence[object], gone: Numbers) -> list[object]:
    """Seiten einer Suche ohne gelöschte Firmen."""
    return [
        {
            **page,
            "daten": [_without(e, gone) for e in _entries(page) if str(e["id"]) not in gone.firms],
        }
        if isinstance(page, dict)
        else page
        for page in pages
    ]


def _touched(request: str, pages: Sequence[object], gone: Numbers) -> set[str]:
    """Firmen, zu denen ein gelöschter Beleg gehörte."""
    if _mentioned(request, pages).records.isdisjoint(gone.records):
        return set()
    name, firm = _request(request)
    if name not in _SEARCHES:
        return {firm}
    entries = (entry for page in pages for entry in _entries(page))
    return {str(e["id"]) for e in entries if str(e.get("beleg_id") or "") in gone.records}


def _states(link: sqlite3.Connection, stock: str) -> Iterable[tuple[str, list[object]]]:
    for request, text in link.execute("SELECT request, pages FROM last_state").fetchall():
        try:
            pages = json.loads(text)
        except ValueError:
            # Unlesbar geworden: Der Verfall nimmt den Eintrag heraus.
            continue
        if pages and _of_stock(pages[0], stock):
            yield request, pages


def _own_keys(link: sqlite3.Connection) -> set[str]:
    """Schlüssel der Firmendatenbank in früheren Suchläufen und Entscheidungen."""
    found = link.execute("SELECT keys FROM run_hit UNION SELECT keys FROM decision").fetchall()
    return {key for (keys,) in found for key in json.loads(keys) if is_database_key(key)}


def stored_numbers(link: sqlite3.Connection, stock: str) -> Numbers:
    """Alles, was aus diesem Bestand gespeichert ist."""
    prefix = database_key(stock, "")
    own = {key.removeprefix(prefix) for key in _own_keys(link) if key.startswith(prefix)}
    found = Numbers(frozenset(own))
    for request, pages in _states(link, stock):
        found |= _mentioned(request, pages)
    return found


def _forget_states(link: sqlite3.Connection, stock: str, gone: Numbers) -> None:
    """Verwirft Antworten mit gelöschten Belegen ganz.

    Auch Einstufung, Begründung und maßgebliche Werte können aus dem Beleg stammen. Suchen ohne
    einen solchen Beleg verlieren nur die gelöschte Firma.
    """
    states = list(_states(link, stock))
    firms = gone.firms.union(*(_touched(request, pages, gone) for request, pages in states))
    for request, pages in states:
        mentioned, (_, firm) = _mentioned(request, pages), _request(request)
        if firm in firms or not mentioned.records.isdisjoint(gone.records):
            link.execute("DELETE FROM last_state WHERE request = ?", (request,))
        elif not mentioned.firms.isdisjoint(gone.firms):
            link.execute(
                "UPDATE last_state SET pages = ? WHERE request = ?",
                (pack(_pruned(pages, gone)), request),
            )


def _own_part(keys: Sequence[str], names: Sequence[str], places: Sequence[str]) -> tuple[str, str]:
    """Namen und Orte einer Entscheidung, die auch ein eigener Fund belegt."""
    own = [named for key in keys if (named := split_name(key))]
    kept = [name for name in names if company_key(name) in {name for name, _ in own}]
    if not kept:
        return pack([_GONE]), pack([])
    near = [p for p in places if any(compatible(place_key(p), place) for _, place in own)]
    return pack(kept), pack(near)


def forget(link: sqlite3.Connection, stock: str, gone: Numbers) -> None:
    """Löscht aus dem letzten Stand und aus Suchläufen.

    Entscheidungen bleiben. Sie verlieren Name und Ort, soweit kein eigener Fund sie belegt.
    """
    _forget_states(link, stock, gone)
    keys = {database_key(stock, number) for number in gone.firms}
    hits = link.execute("SELECT run_id, position, keys FROM run_hit").fetchall()
    link.executemany(
        "DELETE FROM run_hit WHERE run_id = ? AND position = ?",
        [(run, position) for run, position, own in hits if not keys.isdisjoint(json.loads(own))],
    )
    rows = link.execute("SELECT id, key, keys, names, places FROM decision").fetchall()
    link.executemany(
        "UPDATE decision SET names = ?, places = ? WHERE id = ?",
        [
            (*_own_part(*map(json.loads, lists)), number)
            for number, key, *lists in rows
            if key in keys
        ],
    )

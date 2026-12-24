"""Nimmt gelöschte Firmen und Belege der Firmendatenbank aus dem letzten Stand heraus."""

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import unquote

from .findings import pack
from .messages import database_key, is_database_key

_SEARCHES = ("suche", "branchensuche")
# Angaben eines Branchentreffers, die aus seinem Beleg stammen.
_FROM_RECORD = ("beleg_id", "original_id", "link", "link_art", "textstelle", "datenstand")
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
    """Treffer ohne gelöschte Belege und ohne gebündelte Firmen, die es nicht mehr gibt."""
    if str(entry.get("beleg_id") or "") in gone.records:
        entry = {key: value for key, value in entry.items() if key not in _FROM_RECORD}
    others = _strings(entry.get("weitere_ids"))
    if not gone.firms.isdisjoint(others):
        # Welcher Name zu welcher Kennung gehört, steht nicht dabei; deshalb fallen alle weg.
        kept = [number for number in others if number not in gone.firms]
        entry = {**entry, "weitere_ids": kept, "weitere_namen": []}
    return entry


def _pruned(request: str, pages: Sequence[object], gone: Numbers) -> list[object] | None:
    """Seiten ohne Gelöschtes; None, wenn die ganze Antwort zu einer gelöschten Firma gehört."""
    name, firm = _request(request)
    if firm in gone.firms:
        return None
    removed = gone.firms if name in _SEARCHES else gone.records if name == "belege" else frozenset()
    return [
        {
            **page,
            "daten": [_without(e, gone) for e in _entries(page) if str(e["id"]) not in removed],
        }
        if isinstance(page, dict) and isinstance(page.get("daten"), list) and name != "laufkarte"
        else page
        for page in pages
    ]


def _states(
    link: sqlite3.Connection, stock: str, before: str
) -> Iterable[tuple[str, list[object]]]:
    found = link.execute("SELECT request, pages FROM last_state WHERE saved_at < ?", (before,))
    for request, text in found.fetchall():
        pages = json.loads(text)
        if pages and _of_stock(pages[0], stock):
            yield request, pages


def _own_keys(link: sqlite3.Connection) -> set[str]:
    """Schlüssel der Firmendatenbank in früheren Suchläufen und Entscheidungen."""
    found = link.execute("SELECT keys FROM run_hit UNION SELECT keys FROM decision").fetchall()
    return {key for (keys,) in found for key in json.loads(keys) if is_database_key(key)}


def stored_numbers(link: sqlite3.Connection, stock: str, before: str) -> Numbers:
    """Alles, was vor ``before`` aus diesem Bestand gespeichert wurde."""
    prefix = database_key(stock, "")
    own = {key.removeprefix(prefix) for key in _own_keys(link) if key.startswith(prefix)}
    found = Numbers(frozenset(own))
    for request, pages in _states(link, stock, before):
        found |= _mentioned(request, pages)
    return found


def forget(link: sqlite3.Connection, stock: str, gone: Numbers) -> None:
    """Löscht aus dem letzten Stand und aus Suchläufen; Entscheidungen verlieren Name und Ort."""
    for request, pages in _states(link, stock, "9999"):
        if _mentioned(request, pages) - (_mentioned(request, pages) - gone):
            left = _pruned(request, pages, gone)
            if left is None:
                link.execute("DELETE FROM last_state WHERE request = ?", (request,))
            else:
                link.execute(
                    "UPDATE last_state SET pages = ? WHERE request = ?", (pack(left), request)
                )
    keys = {database_key(stock, number) for number in gone.firms}
    hits = link.execute("SELECT run_id, position, keys FROM run_hit").fetchall()
    link.executemany(
        "DELETE FROM run_hit WHERE run_id = ? AND position = ?",
        [(run, position) for run, position, own in hits if not keys.isdisjoint(json.loads(own))],
    )
    link.executemany(
        "UPDATE decision SET names = ?, places = '[]' WHERE key = ?",
        [(pack([_GONE]), key) for key in keys],
    )

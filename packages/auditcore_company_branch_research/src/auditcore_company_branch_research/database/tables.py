"""Lesen und Schreiben der Tabellen der lokalen Datenbank."""

import json
import sqlite3
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass

from ..core import _words
from ..decisions import DECIDED
from .findings import Finding, Group, Row, group, marked
from .model import CompanyQuery

ACCEPTED, OPEN = "aufgenommen", "offen"
DECISIONS = (*DECIDED, ACCEPTED, OPEN)
_COLUMNS = (
    "digest, slot, name_key, organisation_key, search_text, content, hits, data_as_of, "
    "origin_key, first_at, last_at"
)
_PLACEHOLDERS = 500
# Kürzere Begriffe stehen zufällig in anderen Wörtern: „NGS“ in „Dienstleistungsgesellschaft“.
SHORT_WORD = 4


@dataclass(frozen=True)
class Decision:
    """Jüngste Entscheidung des Nutzers zu einer Firma."""

    key: str
    status: str
    decided_at: str
    decided_by: str
    reason: str
    keys: tuple[str, ...]
    names: tuple[str, ...]
    places: tuple[str, ...]
    # Belegstände aller früheren Entscheidungen; verdict braucht sie zum Vergleich.
    evidence: tuple[str, ...]


def load(
    link: sqlite3.Connection, where: str = "1", values: Sequence[object] = ()
) -> list[Finding]:
    """Geltende Zeilen in der Reihenfolge der Aufnahme."""
    found = link.execute(
        # Spalten und Bedingung sind feste Texte dieses Moduls, Werte gehen als Parameter.
        f"SELECT {_COLUMNS} FROM finding "  # nosec B608
        f"WHERE replaced_at = '' AND {where} ORDER BY id",
        values,
    )
    return [Finding(*row) for row in found]


def without_words(query: CompanyQuery) -> bool:
    """Suchtext angegeben, aber nur aus Satzzeichen."""
    return bool(query.text.strip()) and not _words(query.text)


def conditions(query: CompanyQuery) -> tuple[str, list[object]]:
    """Bedingung für Suchtext und Kennung; Ort und Gebiet prüft findings.matching."""
    words = _words(query.text).split()
    values: list[object] = [f" {word} " if len(word) <= SHORT_WORD else word for word in words]
    if without_words(query):
        # Sonst fiele die Bedingung weg und jede Firma wäre ein Treffer.
        return "0", []
    clauses = ["instr(' ' || search_text || ' ', ?) > 0"] * len(values)
    if query.identifier.strip():
        kind, number = query.identifier_kind.strip(), query.identifier.strip()
        # Aufbau wie in group_candidates: id|Quellsystem|Nummer.
        clauses.append("organisation_key = ?" if kind else "substr(organisation_key, -?) = ?")
        values += [f"id|{kind}|{number}"] if kind else [len(number) + 1, f"|{number}"]
    return " AND ".join(clauses) or "1", values


def load_by(link: sqlite3.Connection, column: str, keys: Iterable[str]) -> list[Finding]:
    """Zeilen, deren Spalte einen der Werte hat, in Portionen wegen der Platzhaltergrenze."""
    values, found = sorted(keys), []
    for start in range(0, len(values), _PLACEHOLDERS):
        part = values[start : start + _PLACEHOLDERS]
        found += load(link, f"{column} IN ({', '.join('?' * len(part))})", part)
    return found


def related(link: sqlite3.Connection, found: Iterable[Finding]) -> list[Finding]:
    """Ergänzt alle Zeilen gleichen Namens oder gleicher Kennung, bis keine hinzukommt."""
    known = {entry.digest: entry for entry in found}
    done: dict[str, set[str]] = {"name_key": set(), "organisation_key": set()}
    while True:
        size = len(known)
        for column, seen in done.items():
            wanted = {getattr(entry, column) for entry in known.values()} - seen - {""}
            seen |= wanted
            for entry in load_by(link, column, wanted):
                known.setdefault(entry.digest, entry)
        if len(known) == size:
            return list(known.values())


def stored_keys(link: sqlite3.Connection) -> tuple[tuple[str, ...], ...]:
    """Schlüssel aller Treffer früherer Läufe."""
    found = link.execute("SELECT DISTINCT keys FROM run_hit ORDER BY keys")
    return tuple(tuple(json.loads(keys)) for (keys,) in found)


def decisions(link: sqlite3.Connection) -> dict[str, Decision]:
    """Geltende Entscheidung je Einrichtung. Die jüngste löst jede mit gleichem Schlüssel ab."""
    found: dict[str, Decision] = {}
    owners: dict[str, str] = {}
    rows = link.execute(
        "SELECT key, status, decided_at, decided_by, reason, keys, names, places, evidence "
        "FROM decision ORDER BY id"
    )
    for key, status, at, by, reason, *lists in rows:
        keys, names, places, evidence = (tuple(json.loads(text)) for text in lists)
        earlier = [
            found.pop(k) for k in dict.fromkeys(owners.get(k, "") for k in keys) if k in found
        ]
        # Nach „offen“ beginnt die Sichtung neu, sonst zählen alle bekannten Belege weiter.
        known = [mark for entry in earlier if entry.status != OPEN for mark in entry.evidence]
        evidence = tuple(dict.fromkeys((*evidence, *known)))
        found[key] = Decision(key, status, at, by, reason, keys, names, places, evidence)
        owners |= dict.fromkeys(keys, key)
    return found


def _stock(decisions: Iterable[Decision]) -> list[dict[str, object]]:
    """Aufgenommene Firmen als Bestand für group_candidates, je Name, Ort und Kennung."""
    rows: list[dict[str, object]] = []
    for entry in decisions:
        if entry.status != ACCEPTED:
            continue
        place = entry.places[0] if entry.places else ""
        rows += [{"Name": name, "Ort": place} for name in entry.names]
        for key in entry.keys:
            kind, _, rest = key.partition("|")
            source, _, number = rest.rpartition("|")
            if kind == "id":
                rows.append(
                    {
                        "Name": entry.names[0],
                        "Ort": place,
                        "Quellsystem": source,
                        "Organisations_ID": number,
                    }
                )
    return rows


def _rejections(decisions: Iterable[Decision]) -> dict[str, Row]:
    return {
        entry.key: {
            "status": entry.status,
            "decided_at": entry.decided_at,
            "keys": entry.keys,
            "names": entry.names,
            "evidence": entry.evidence,
        }
        for entry in decisions
        if entry.status in DECIDED and entry.evidence
    }


def groups(
    link: sqlite3.Connection,
    findings: list[Finding],
    previous: tuple[tuple[str, ...], ...] | None = None,
) -> list[Group]:
    """Einrichtungen mit Stand nach Bestand, Entscheidungen und früheren Läufen."""
    known = decisions(link).values()
    found = group(
        findings,
        inventory=_stock(known),
        decisions=_rejections(known),
        previous=stored_keys(link) if previous is None else previous,
    )
    return marked(found, _variants(link))


def _variants(link: sqlite3.Connection) -> set[str]:
    """Zeilen ohne Satz_ID, neben denen die Quelle an derselben Stelle anderes nennt.

    Nur ein gemeinsamer Link genügt nicht, wenn beide Zeilen gleichzeitig galten: Eine
    Übersichtsseite nennt viele Firmen.
    """
    found = link.execute(
        "SELECT digest FROM finding JOIN (SELECT origin_key, min(last_at) AS oldest, "
        "max(first_at) AS newest FROM finding WHERE replaced_at = '' AND origin_key <> '' "
        "GROUP BY origin_key HAVING count(*) > 1) USING (origin_key) WHERE replaced_at = '' "
        "AND slot = '' AND (origin_key LIKE 'f|%' OR oldest < first_at OR newest > last_at)"
    )
    return {digest for (digest,) in found}


def save_finding(link: sqlite3.Connection, entry: Finding, at: str) -> None:
    """Gleicher Inhalt erhält nur die Angaben des letzten Abrufs."""
    link.execute(
        # Feste Spaltenliste, Werte gehen als Parameter.
        f"INSERT INTO finding ({_COLUMNS}) "  # nosec B608
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (digest) DO UPDATE SET last_at = excluded.last_at, hits = excluded.hits, "
        "content = excluded.content, "
        "data_as_of = max(data_as_of, excluded.data_as_of), replaced_at = ''",
        (
            entry.digest,
            entry.slot,
            entry.name_key,
            entry.organisation_key,
            entry.search_text,
            entry.content,
            entry.hits,
            entry.data_as_of,
            entry.origin_key,
            at,
            at,
        ),
    )


def replace_earlier(link: sqlite3.Connection, entry: Finding, at: str) -> None:
    """Blendet frühere Fassungen desselben Satzes aus; gelöscht wird nichts.

    Nur eine gelieferte Fassung ersetzt eine andere. Trägt die gespeicherte einen neueren
    Datenstand, gilt sie weiter und die gelieferte ist die frühere.
    """
    found = link.execute(
        "SELECT max(data_as_of) FROM finding WHERE slot = ? AND digest <> ? AND replaced_at = ''",
        (entry.slot, entry.digest),
    ).fetchone()
    if entry.data_as_of and (found[0] or "") > entry.data_as_of:
        link.execute("UPDATE finding SET replaced_at = ? WHERE digest = ?", (at, entry.digest))
    else:
        link.execute(
            "UPDATE finding SET replaced_at = ? "
            "WHERE slot = ? AND digest <> ? AND replaced_at = ''",
            (at, entry.slot, entry.digest),
        )


def save_delivery(link: sqlite3.Connection, entries: Collection[Finding], at: str) -> None:
    """Speichert die Zeilen einer Lieferung und blendet frühere Fassungen aus."""
    # Mehrere Fassungen in einer Lieferung: Die Kennung ist nicht eindeutig, alles bleibt.
    slots = Counter(entry.slot for entry in entries)
    for entry in entries:
        save_finding(link, entry, at)
        if entry.slot and slots[entry.slot] == 1:
            replace_earlier(link, entry, at)


@contextmanager
def in_memory(
    link: sqlite3.Connection, entries: Collection[Finding], at: str
) -> Iterator[sqlite3.Connection]:
    """Kopie im Arbeitsspeicher mit der Lieferung, falls die Datei sie nicht aufnimmt."""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as copy:
        link.backup(copy)
        save_delivery(copy, entries, at)
        yield copy

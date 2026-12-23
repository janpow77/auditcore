"""Anbindung einer Firmendatenbank über HTTP. Jede Antwort wird gegen den Vertrag geprüft."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from time import monotonic
from typing import TypeVar
from urllib.parse import quote

from .contract import Fields, endpoint
from .messages import (
    Reply,
    database_key,
    invalid,
    path_of,
    proposal_message,
    read_field,
    read_hit,
    read_record,
    read_reply,
    read_state,
    read_step,
    same_stock,
    search_message,
    values_of,
)
from .model import (
    DATABASE,
    Answer,
    CheckStep,
    Company,
    CompanyHit,
    CompanyQuery,
    Limitation,
    Origin,
    Proposal,
    Receipt,
    SourceError,
    SourceRecord,
    SourceState,
)
from .transport import Connection, Transport

_PROPOSALS = 100
T = TypeVar("T")


def _entries(reply: Reply, build: Callable[[object, Reply], T]) -> list[T]:
    return [build(value, reply) for value in values_of(reply)]


@dataclass(frozen=True)
class DatabaseInfo:
    """Auskunft der Firmendatenbank. ``key`` bleibt gleich, auch wenn die Adresse wechselt."""

    key: str
    name: str
    data_as_of: str
    accepts_proposals: bool


class _Pages:
    """Sammelt Seiten und hält fest, warum sie unvollständig sind."""

    def __init__(self, first: Reply) -> None:
        self.first = self.last = first
        self.limitations: dict[Limitation, None] = dict.fromkeys(first.limitations)
        self.cursors: set[str] = set()

    def note(self, code: str, text: str) -> None:
        self.limitations[Limitation(code, text)] = None

    def add(self, reply: Reply) -> None:
        if reply.stock != self.first.stock:
            raise invalid("der Bestand wechselt zwischen zwei Seiten")
        if reply.data_as_of != self.first.data_as_of:
            self.note(
                "datenstand_gewechselt",
                "Der Datenstand der Firmendatenbank hat sich während des Abrufs geändert.",
            )
        self.limitations.update(dict.fromkeys(reply.limitations))
        self.last = reply

    def next(self) -> str:
        """Marke der nächsten Seite; eine Wiederholung wäre eine Endlosschleife."""
        cursor = self.last.cursor
        if cursor in self.cursors:
            raise invalid("dieselbe Seite kommt mehrfach")
        if cursor:
            self.cursors.add(cursor)
        return cursor


class RemoteDatabase:
    """Lesender Zugriff auf eine Firmendatenbank und Abgabe von Vorschlägen."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self._transport = Transport(connection)

    def _call(self, name: str, deadline: float, *, path: str = "", body: object = None) -> Reply:
        target = endpoint(name)
        raw = self._transport.request(
            str(target["methode"]), path or str(target["pfad"]), body, deadline
        )
        return read_reply(raw, str(target["daten"]).removeprefix("#/$defs/"))

    def _deadline(self) -> float:
        return monotonic() + self._connection.total

    def _pages(
        self,
        load: Callable[[str], Reply],
        build: Callable[[object, Reply], T],
        limit: int | None = None,
    ) -> Answer[tuple[T, ...]]:
        """Liest alle Seiten. Bricht eine spätere ab, bleibt das Gelesene mit Hinweis."""
        reply = load("")
        pages, found = _Pages(reply), _entries(reply, build)
        try:
            for _ in range(self._connection.max_pages - 1):
                cursor = pages.next()
                if not cursor or limit is not None and len(found) >= limit:
                    break
                reply = load(cursor)
                pages.add(reply)
                found.extend(_entries(reply, build))
        except SourceError as exc:
            pages.note(exc.code, f"{exc.text} Der Abruf ist nur zum Teil gelesen.")
        else:
            if pages.last.cursor or limit is not None and len(found) > limit:
                pages.note(
                    "treffer_begrenzt",
                    "Die Firmendatenbank hat weitere Einträge; die Höchstzahl ist erreicht.",
                )
        origin = Origin(DATABASE, pages.first.stock, pages.first.data_as_of)
        # Verschiebt sich der Bestand zwischen zwei Seiten, kommt eine Firma doppelt.
        unique: dict[object, T] = {}
        for entry in found:
            unique.setdefault(getattr(entry, "key", entry), entry)
        return Answer(tuple(unique.values())[:limit], (origin,), tuple(pages.limitations))

    def info(self) -> DatabaseInfo:
        """Fassung, Bestand und Datenstand; überträgt nichts außer der Anmeldung."""
        reply = self._call("auskunft", self._deadline())
        entry = Fields(reply.data)
        return DatabaseInfo(
            reply.stock, entry.text("name"), reply.data_as_of, entry.flag("vorschlag_erlaubt")
        )

    def search(self, query: CompanyQuery) -> Answer[tuple[CompanyHit, ...]]:
        """Firmen suchen. Übertragen werden nur die Suchangaben, keine Projektdaten."""
        body = {**search_message(query), "limit": min(query.limit, self._connection.page_size)}
        deadline = self._deadline()

        def load(cursor: str) -> Reply:
            following = {"weiter": cursor} if cursor else {}
            return self._call("suche", deadline, body={**body, **following})

        return self._pages(load, read_hit, query.limit)

    def _listing(
        self, name: str, build: Callable[[object, Reply], T], key: str = ""
    ) -> Answer[tuple[T, ...]]:
        path, stock = path_of(name, key) if key else (str(endpoint(name)["pfad"]), "")
        deadline = self._deadline()

        def load(cursor: str) -> Reply:
            suffix = f"?weiter={quote(cursor, safe='')}" if cursor else ""
            reply = self._call(name, deadline, path=path + suffix)
            same_stock(reply, stock)
            return reply

        return self._pages(load, build)

    def company(self, key: str) -> Answer[Company | None]:
        """Firma mit maßgeblichen Werten; None, wenn die Firmendatenbank sie nicht führt."""
        path, stock = path_of("firma", key)
        reply = self._call("firma", self._deadline(), path=path)
        same_stock(reply, stock)
        origin = (Origin(DATABASE, reply.stock, reply.data_as_of),)
        if reply.data is None:
            return Answer(None, origin, reply.limitations)
        entry = Fields(reply.data)
        if database_key(reply.stock, entry.text("id")) != key:
            raise invalid("andere Firma als angefragt")
        fields = tuple(read_field(value, reply) for value in entry.entries("felder"))
        found = Company(key, entry.text("name"), fields, entry.flag("nur_kandidat"))
        return Answer(found, origin, reply.limitations)

    def records(self, key: str) -> Answer[tuple[SourceRecord, ...]]:
        """Belege mit Herkunft und Stand."""
        return self._listing("belege", read_record, key)

    def checks(self, key: str) -> Answer[tuple[CheckStep, ...]]:
        """Laufkarte der Firma."""
        return self._listing("laufkarte", read_step, key)

    def source_states(self) -> Answer[tuple[SourceState, ...]]:
        """Stand der Quellen."""
        return self._listing("quellen", read_state)

    def propose(self, proposals: Sequence[Proposal]) -> Answer[tuple[Receipt, ...]]:
        """Überträgt Vorschläge. Der übliche Weg mit Vorschau ist transfer.send."""
        receipts: list[Receipt] = []
        origins: dict[Origin, None] = {}
        limitations: dict[Limitation, None] = {}
        for start in range(0, len(proposals), _PROPOSALS):
            batch = proposals[start : start + _PROPOSALS]
            reply = self._call(
                "vorschlag", self._deadline(), body=[proposal_message(p) for p in batch]
            )
            entries = [Fields(value) for value in values_of(reply)]
            if sorted(e.text("id") for e in entries) != sorted(p.key for p in batch):
                raise invalid("Quittungen passen nicht zu den Vorschlägen")
            receipts += [
                Receipt(e.text("id"), e.text("ergebnis"), e.text("hinweis")) for e in entries
            ]
            origins[Origin(DATABASE, reply.stock, reply.data_as_of)] = None
            limitations.update(dict.fromkeys(reply.limitations))
        return Answer(tuple(receipts), tuple(origins), tuple(limitations))
